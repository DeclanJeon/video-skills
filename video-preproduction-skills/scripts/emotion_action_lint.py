"""DES-92 static emotion/action continuity lint.

The linter reads only declared board and scene-lock fields. It never infers hidden visual
truth from missing metadata: absent physiology/protection evidence stays absent.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
from pathlib import Path
from typing import Any

import direction_matrix as dm
import emotion_action_data as ead

CONTINUITY_COLUMNS = ("continuity", "continuity_type", "connection", "link_type", "action_relation", "join_relation")
CONTINUOUS_TOKENS = ("continuous_action", "spatial_move", "reaction")
SPEECH_COLUMNS = ("dialogue", "line", "speech", "narration", "voiceover", "subtitle", "대사")
TEXT_COLUMNS = ("action", "description", "visual_action", "note", "scene_note", "emotion_tag")
ACTION_WORDS = ("추격", "도주", "탈출", "위협", "공격", "위기", "chase", "escape", "threat", "attack")
PROTECTION_RE = re.compile(r"보호|감싸|품에|주머니|shield|protect|pocket|cradl", re.I)
THREAT_RE = re.compile(r"위협|하운드|추격자|그림자|실루엣|파편|threat|hound|chaser|shadow|silhouette|debris", re.I)
PHYSIOLOGY_KEYS = ("sweat_level", "hair_disorder", "breathlessness", "eye_redness")


def mode() -> str:
    value = os.environ.get("CP2_EMOTION_ACTION", "warning").strip().lower()
    return value if value in ("off", "warning", "on") else "warning"


def _severity(code: str, current_mode: str) -> str:
    if code in ("EAL02", "EAL03", "EAL04") and current_mode == "on":
        return "error"
    return "warning"


def _finding(code: str, cut: str, message: str, current_mode: str) -> dict:
    return {"code": code, "severity": _severity(code, current_mode), "cut": cut, "message": message}


def _rows(project: Path) -> list[dict]:
    with (Path(project) / "04_board/index.csv").open(newline="", encoding="utf-8-sig") as fh:
        rows = [row for row in csv.DictReader(fh) if (row.get("cut") or "").strip()]
    def key(row: dict) -> tuple[float, str]:
        try:
            return (float(row.get("t_start") or 0), row.get("cut", ""))
        except (TypeError, ValueError):
            return (0.0, row.get("cut", ""))
    return sorted(rows, key=key)


def _scene(row: dict) -> str:
    text = " ".join(str(row.get(key) or "") for key in ("scene", "cut"))
    match = re.search(r"S\d{2}", text)
    return match.group(0) if match else ""


def _duration(row: dict) -> float:
    try:
        return float(row.get("t_end") or 0) - float(row.get("t_start") or 0)
    except (TypeError, ValueError):
        return 0.0


def _meaningful(value: Any) -> bool:
    text = str(value or "").strip()
    lower = text.lower()
    return bool(text) and lower not in ("none", "n/a", "tbd", "-", "—", "없음") and not lower.startswith("none(")


def _continuity_text(row: dict) -> str:
    return " ".join(str(row.get(key) or "") for key in CONTINUITY_COLUMNS).lower()


def _continuous(row: dict) -> bool:
    text = _continuity_text(row)
    return any(token in text for token in CONTINUOUS_TOKENS)


def _silent(row: dict) -> bool:
    if str(row.get("has_speech") or "").strip().lower() in ("true", "1", "yes"):
        return False
    return not any(_meaningful(row.get(key)) for key in SPEECH_COLUMNS)


def _text(row: dict) -> str:
    return " ".join(str(row.get(key) or "") for key in TEXT_COLUMNS)


def _action_like(row: dict) -> bool:
    segment = str(row.get("segment") or "").strip().lower()
    if segment in ("action", "crisis"):
        return True
    text = _text(row).lower()
    return any(word.lower() in text for word in ACTION_WORDS)


def _end_state(row: dict) -> dict:
    raw = row.get("end_state")
    if not _meaningful(raw):
        return {}
    try:
        data = json.loads(str(raw))
    except (TypeError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _end_text(row: dict) -> str:
    state = _end_state(row)
    parts = [str(state.get(key) or "") for key in ("position", "posture", "gaze", "hands", "props")]
    return " ".join(part for part in parts if part)


def _evidence_text(row: dict) -> str:
    return " ".join([_text(row), _end_text(row)]).strip()


def _physiology(row: dict) -> dict[str, float]:
    phys = _end_state(row).get("physiology")
    if not isinstance(phys, dict):
        return {}
    out: dict[str, float] = {}
    for key in PHYSIOLOGY_KEYS:
        try:
            out[key] = float(phys[key])
        except (KeyError, TypeError, ValueError):
            pass
    return out


def _has_recovery_exception(row: dict) -> bool:
    state = _end_state(row)
    return any(_meaningful(row.get(key)) for key in ("join_exception", "recovery_event", "reset_reason")) or \
        any(_meaningful(state.get(key)) for key in ("join_exception", "recovery_event", "reset_reason"))


def _eal01(rows: list[dict], current_mode: str) -> list[dict]:
    findings = []
    chain: list[dict] = []
    chain_scene = ""

    def flush() -> None:
        if len(chain) >= 3:
            findings.append(_finding(
                "EAL01", chain[2]["cut"],
                f"{len(chain)} consecutive silent continuous-action rows under 1.5s in {chain_scene}; merge into a continuous tracking shot",
                current_mode,
            ))

    for row in rows:
        eligible = _continuous(row) and _action_like(row) and _silent(row) and 0 < _duration(row) < 1.5
        scene = _scene(row)
        if eligible and (not chain or scene == chain_scene):
            chain.append(row)
            chain_scene = scene
        else:
            flush()
            chain = [row] if eligible else []
            chain_scene = scene if eligible else ""
    flush()
    return findings


def _eal02(rows: list[dict], current_mode: str) -> list[dict]:
    findings = []
    valid_ids = set(dm.load_direction_indexes().get("emotion", {}))
    for row in rows:
        if not _action_like(row):
            continue
        exact = str(row.get("emotion_id") or "").strip()
        if exact in valid_ids:
            continue
        tag = str(row.get("emotion_tag") or "").strip()
        if not exact:
            reason = "blank emotion_id"
        else:
            reason = f"unknown emotion_id {exact}"
        if tag:
            suggestion = dm.suggest_emotions(tag, top=1)
            matches = suggestion.get("matches") or []
            if not matches:
                reason += f"; emotion_tag {tag!r} has no matrix match"
            elif matches[0].get("confidence") == "low":
                reason += f"; emotion_tag {tag!r} only has low-confidence approximation {matches[0].get('emotion_id')}"
        findings.append(_finding("EAL02", row["cut"], f"action/crisis row requires an exact emotion_id ({reason})", current_mode))
    return findings


def _visible(row: dict, character: str) -> bool:
    return character in str(row.get("characters_visible") or "")


def _eal03(rows: list[dict], locks: list[dict], current_mode: str) -> list[dict]:
    findings = []
    for row in rows:
        lock = ead.scene_lock_for_row(locks, row)
        if not lock or not lock.get("protected_partner"):
            continue
        partner = str(lock["protected_partner"])
        visibility = str(lock.get("partner_visibility") or "required")
        if visibility == "required":
            if not _visible(row, partner):
                findings.append(_finding("EAL03", row["cut"], f"protected partner {partner} is required but absent from characters_visible", current_mode))
        elif visibility == "concealed_allowed" and not _visible(row, partner):
            evidence = _evidence_text(row)
            if not PROTECTION_RE.search(evidence):
                findings.append(_finding("EAL03", row["cut"], f"protected partner {partner} is concealed but no declared hand/prop/note protection action exists", current_mode))
    return findings


def _eal04(rows: list[dict], current_mode: str) -> list[dict]:
    findings = []
    for previous, current in zip(rows, rows[1:]):
        if _scene(previous) != _scene(current) or not (_continuous(previous) or _continuous(current)):
            continue
        before, after = _physiology(previous), _physiology(current)
        for key in sorted(set(before) & set(after)):
            if after[key] < before[key] and not _has_recovery_exception(current):
                findings.append(_finding(
                    "EAL04", current["cut"],
                    f"physiology ratchet {key} drops {before[key]:g} -> {after[key]:g} in a continuous chain without a recovery/reset exception",
                    current_mode,
                ))
    return findings


def _eal05(rows: list[dict], locks: list[dict], current_mode: str) -> list[dict]:
    findings = []
    for lock in locks:
        if not str(lock.get("threat_visibility") or "").strip():
            continue
        matched = [row for row in rows if ead.scene_lock_for_row([lock], row) is not None]
        chain: list[dict] = []
        emitted = False

        def inspect_chain() -> None:
            nonlocal emitted
            if emitted or len(chain) < 5:
                return
            for index in range(0, len(chain) - 4):
                window_rows = chain[index:index + 5]
                if all(not (THREAT_RE.search(_evidence_text(r)) or PROTECTION_RE.search(_evidence_text(r))) for r in window_rows):
                    findings.append(_finding(
                        "EAL05", window_rows[-1]["cut"],
                        "threat/protection evidence vanishes across five continuous action rows despite the scene lock threat_visibility rule",
                        current_mode,
                    ))
                    emitted = True
                    return

        for row in matched:
            if _continuous(row) and _action_like(row):
                chain.append(row)
            else:
                inspect_chain()
                chain = []
        inspect_chain()
    return findings


def _reaction_evidence_text(row: dict) -> str:
    state = _end_state(row)
    values = [row.get(key) for key in ("shot_size", "camera_motion", "camera", "performance", "note", "scene_note")]
    values.extend(state.get(key) for key in ("posture", "gaze", "hands"))
    return " ".join(str(value or "") for value in values).lower()


def _marker_matches(evidence: str, markers: list[str]) -> bool:
    for marker in markers:
        # ASCII markers like "CU" must match as whole tokens so "MCU"/"circuit"/"continuous"
        # do not satisfy the reaction requirement.
        if re.fullmatch(r"[a-z0-9_]+", marker):
            if re.search(rf"(?<![a-z0-9]){re.escape(marker)}(?![a-z0-9])", evidence):
                return True
        elif marker in evidence:
            return True
    return False


def _is_reaction_row(row: dict, character: str, markers: list[str]) -> bool:
    if not _visible(row, character):
        return False
    return _marker_matches(_reaction_evidence_text(row), markers)


def _eal06(rows: list[dict], locks: list[dict], current_mode: str) -> list[dict]:
    findings = []
    for lock in locks:
        req = lock.get("reaction_requirement")
        if not isinstance(req, dict):
            continue
        character = str(req.get("character") or "").strip()
        markers = [str(marker).lower() for marker in req.get("markers") or [] if str(marker).strip()]
        if not character or not markers:
            continue
        try:
            window = max(2, int(req.get("window") or 3))
        except (TypeError, ValueError):
            window = 3
        matched = [row for row in rows if ead.scene_lock_for_row([lock], row) is not None and _action_like(row)]
        emitted = False
        for index in range(0, len(matched) - window + 1):
            if emitted:
                break
            window_rows = matched[index:index + window]
            if not any(_is_reaction_row(row, character, markers) for row in window_rows):
                findings.append(_finding(
                    "EAL06", window_rows[-1]["cut"],
                    f"{window} action rows lack a declared {character} OTS/CU reaction beat; alternate impacts with protagonist reaction",
                    current_mode,
                ))
                emitted = True
    return findings


def evaluate(project: Path) -> dict:
    current_mode = mode()
    if current_mode == "off":
        return {"mode": current_mode, "findings": [], "summary": {"errors": 0, "warnings": 0}}
    rows = _rows(Path(project))
    locks = ead.load_scene_locks(Path(project))
    findings = []
    findings += _eal01(rows, current_mode)
    findings += _eal02(rows, current_mode)
    findings += _eal03(rows, locks, current_mode)
    findings += _eal04(rows, current_mode)
    findings += _eal05(rows, locks, current_mode)
    findings += _eal06(rows, locks, current_mode)
    return {
        "mode": current_mode,
        "findings": findings,
        "summary": {
            "errors": sum(1 for finding in findings if finding["severity"] == "error"),
            "warnings": sum(1 for finding in findings if finding["severity"] == "warning"),
        },
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--json", action="store_true", help="output JSON (kept for orchestrator command consistency)")
    args = parser.parse_args(argv)
    report = evaluate(args.project)
    print(json.dumps(report, ensure_ascii=False, indent=1, sort_keys=True))
    return 1 if mode() == "on" and report["summary"]["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
