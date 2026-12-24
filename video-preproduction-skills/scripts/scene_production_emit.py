"""Production sidecar emission for the DES-94 scene compiler.

The host-facing scene card and the production QA contract are related but not
interchangeable. This module converts the compiler's ledger-backed reference IR
and compact QA VPR metadata into the sidecar shape that production freeze,
``prompt_lint`` and ``refplan_check`` already understand. It performs no
provider calls and never registers artifacts in the ledger by itself.
"""
from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path
from typing import Any

IMAGE_VIDEO_KINDS = {"image", "video"}


def _sha_file(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def _load_artifacts(root: Path) -> dict[str, list[dict[str, Any]]]:
    path = Path(root) / "ledger.json"
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"ledger.json is unreadable: {exc}") from exc
    artifacts = data.get("artifacts")
    if data.get("schema_version") != 1 or not isinstance(artifacts, dict):
        raise ValueError("ledger.json is not schema_version=1 with an artifacts object")
    return artifacts


def _current_pin(root: Path, artifact: str) -> str | None:
    versions = _load_artifacts(root).get(artifact) or []
    current = next((v for v in reversed(versions) if isinstance(v, dict) and v.get("status") == "current"), None)
    if not current:
        return None
    rel = str(current.get("path") or "")
    path = Path(root) / rel
    if not rel or not path.is_file():
        raise ValueError(f"{artifact}@v{current.get('version')}: registered file missing at {rel or '<missing>'}")
    if str(current.get("sha256") or "").lower() != _sha_file(path):
        raise ValueError(f"{artifact}@v{current.get('version')}: registered bytes differ from {rel}")
    return f"{artifact}@v{current.get('version')}"


def _model_facts(root: Path, target_model: str) -> dict[str, Any] | None:
    path = Path(root) / "model-facts" / f"{target_model}.json"
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"{path}: model facts are unreadable: {exc}") from exc
    facts = data.get("facts") if isinstance(data, dict) else None
    return facts if isinstance(facts, dict) else None


def _ids(value: Any) -> list[str]:
    out: list[str] = []
    for item in str(value or "").split(";"):
        item = item.strip()
        if item:
            out.append(item.split("@", 1)[0])
    return out


def _lines(row: dict[str, Any]) -> dict[str, str]:
    raw = str(row.get("dialogue_text") or "").strip()
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    return {str(k): str(v) for k, v in data.items()} if isinstance(data, dict) else {}


def _number(value: Any) -> float:
    number = float(value)
    return int(number) if number.is_integer() else number


def _speaker_key(info: dict[str, Any], cast_labels: dict[str, str]) -> str:
    explicit = str(info.get("speaker_id") or "").strip()
    if explicit:
        return explicit
    spoken_name = str(info.get("speaker") or "").strip()
    for cid, label in cast_labels.items():
        if label and spoken_name and (label in spoken_name or spoken_name in label):
            return cid
    return spoken_name or "화자"


def _build_shots(clip: dict[str, Any], unit: dict[str, Any], dialogue_meta: dict[str, Any], audio_path: str) -> tuple[list[dict[str, Any]], dict[str, str]]:
    wanted = [str(c) for c in clip.get("cuts") or []]
    rows_by_cut = {str(r.get("cut")): r for r in unit.get("cuts") or []}
    missing = [cut for cut in wanted if cut not in rows_by_cut]
    if missing:
        raise ValueError(f"generation unit is missing board rows for {', '.join(missing)}")

    offset = float(clip.get("t0") or 0.0)
    duration = float(clip.get("duration_s") or 0.0)
    cast_labels = {str(cid): str(label) for cid, label, _desc in (clip.get("cast") or [])}
    labels = dict(cast_labels)
    shots: list[dict[str, Any]] = []
    seen_dialogue: set[str] = set()

    for index, cut in enumerate(wanted):
        row = rows_by_cut[cut]
        start = float(row.get("t_start") or 0.0) - offset
        end = float(row.get("t_end") or 0.0) - offset
        if index == len(wanted) - 1:
            if end > duration + 0.01:
                raise ValueError(f"{cut}: board interval extends past requested duration {duration}s")
            end = duration
        if start < -0.01 or end <= start:
            raise ValueError(f"{cut}: invalid local interval {start:.3f}-{end:.3f}s")

        dids: list[str] = []
        for did in _lines(row):
            if did in seen_dialogue:
                continue
            seen_dialogue.add(did)
            dids.append(did)
        characters = _ids(row.get("characters_visible"))
        segment: dict[str, Any] = {
            "seg": f"{cut}.b1",
            "t": [_number(start), _number(end)],
            "intensity": int(row.get("intensity") or 3),
            "characters": characters,
        }
        if dids:
            infos = [dialogue_meta.get(did) or {} for did in dids]
            speaker_keys = []
            for info in infos:
                key = _speaker_key(info if isinstance(info, dict) else {}, cast_labels)
                if key not in speaker_keys:
                    speaker_keys.append(key)
            first_info = infos[0] if infos and isinstance(infos[0], dict) else {}
            first_key = speaker_keys[0]
            for info, key in zip(infos, speaker_keys, strict=False):
                if not isinstance(info, dict):
                    continue
                label = str(info.get("speaker") or cast_labels.get(key) or key)
                labels.setdefault(key, label)
            segment.update({
                "dialogue": dids,
                "speaker": first_key,
                "speakers": speaker_keys,
                "onscreen": bool(first_info.get("onscreen")),
                "mode": "normal",
                "pauses": 0,
            })

        shot: dict[str, Any] = {
            "cut": cut,
            "t": [_number(start), _number(end)],
            "has_speech": bool(dids),
            "cut_audio_path": str(row.get("cut_audio_path") or audio_path),
            "characters_visible": characters,
            "segments": [segment],
        }
        if str(row.get("shot_size") or "").strip():
            shot["shot_size"] = str(row.get("shot_size")).strip()
        shots.append(shot)

    if shots:
        cursor = 0.0
        for shot in shots:
            left, right = map(float, shot["t"])
            if abs(left - cursor) > 0.001 or right <= left or right - duration > 0.001:
                raise ValueError(f"sidecar shots do not cover [0,{duration}] exactly")
            cursor = right
        if abs(cursor - duration) > 0.001:
            raise ValueError(f"sidecar shots end at {cursor}s, not requested duration {duration}s")
    return shots, labels


def build_sidecar(
    root: Path,
    clip: dict[str, Any],
    reference_ir: list[dict[str, Any]],
    qa_vpr: tuple[str, dict[str, Any]],
    unit: dict[str, Any],
) -> dict[str, Any]:
    """Build one production-compatible sidecar from shared scene compiler IR.

    ``qa_vpr`` is the ``(prompt_text, metadata)`` pair returned by the compact
    QA renderer; metadata may carry the structured ``dialogue`` facts used while
    compiling. The function raises ``ValueError`` for production-contract errors
    instead of silently degrading the emission.
    """
    root = Path(root)
    _qa_prompt, qa_meta = qa_vpr
    if not isinstance(qa_meta, dict):
        raise ValueError("qa_vpr metadata must be a dict")
    dialogue_meta = qa_meta.get("dialogue") or {}
    if not isinstance(dialogue_meta, dict):
        raise ValueError("qa_vpr dialogue metadata must be a dict")

    duration = float(clip.get("duration_s") or 0.0)
    if duration <= 0:
        raise ValueError(f"{clip.get('id', '<unknown>')}: duration_s must be positive")
    has_dialogue = bool(dialogue_meta)
    audio_path = str(clip.get("audio_path") or ("native" if has_dialogue else "separate"))
    shots, labels = _build_shots(clip, unit, dialogue_meta, audio_path)

    if has_dialogue:
        screenplay = _current_pin(root, "SCR")
        if not screenplay:
            raise ValueError("dialogue production emission requires a ledger-current SCR screenplay pin")
    else:
        screenplay = _current_pin(root, "SCR")

    references: list[dict[str, Any]] = []
    for item in reference_ir:
        if item.get("kind") not in IMAGE_VIDEO_KINDS:
            continue
        ref = {
            "ref": item["asset"],
            "asset": item["asset"],
            "label": item["label"],
            "role": item["role"],
            "imports": list(item.get("imports") or []),
            "excludes": list(item.get("excludes") or []),
            "slot_index": int(item.get("slot_index") or 0),
            "path": item.get("path"),
            "sha256": item.get("sha256"),
        }
        if item.get("design"):
            ref["design"] = item["design"]
        if item.get("subject"):
            ref["subject"] = item["subject"]
        references.append(ref)

    target_model = str(clip.get("target_model") or clip.get("model") or "").strip()
    if not target_model:
        raise ValueError(f"{clip.get('id', '<unknown>')}: target_model is required")
    target_host = str(clip.get("target_host") or clip.get("host") or "").strip()
    prompt_card = str(clip.get("prompt_card") or target_model).strip()

    generation_mode = str(clip.get("generation_mode") or "").strip()
    if not generation_mode:
        generation_mode = "video_edit" if unit.get("kind") == "previs" else ("r2v" if references else "t2v")

    side: dict[str, Any] = {
        "id": clip["id"],
        "version": 1,
        "gen": clip.get("gen") or unit.get("gen"),
        "prompt_profile": "multishot_compact",
        "provider_dialect": None,
        "target_model": target_model,
        "target_host": target_host,
        "host": target_host,
        "prompt_card": prompt_card,
        "binding_syntax": clip.get("binding_syntax"),
        "generation_mode": generation_mode,
        "duration_s": duration,
        "global_offset_s": float(clip.get("t0") or 0.0),
        "aspect": clip.get("aspect"),
        "audio_path": audio_path,
        "non_silent_enforced": bool(clip.get("non_silent_enforced", False)),
        "prompt_language": "ko",
        "dialogue_language": "ko",
        "block_markers": dict(qa_meta.get("block_markers") or {}),
        "fixed_block_hash": dict(qa_meta.get("fixed_block_hash") or {}),
        "labels": labels,
        "shots": shots,
        "references": references,
        "voice_references": dict(clip.get("voice_references") or {}),
        "diegetic_music": [],
    }
    if screenplay:
        side["screenplay"] = screenplay
    facts = _model_facts(root, target_model)
    if facts is not None:
        side["model_facts"] = facts

    baseline = _current_pin(root, "GEN-01")
    if baseline:
        versions = _load_artifacts(root).get("GEN-01") or []
        current = next((v for v in reversed(versions) if isinstance(v, dict) and v.get("status") == "current"), {})
        baseline_path = root / str(current.get("path") or "")
        try:
            baseline_data = json.loads(baseline_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            baseline_data = {}
        if isinstance(baseline_data, dict) and baseline_data.get("fixed_block_hash") == side["fixed_block_hash"]:
            side["fixed_block_baseline"] = baseline
    return side


def write_fixed_baseline(root: Path, fixed_block_hash: dict[str, str]) -> tuple[Path, str]:
    """Write the canonical GEN-01 baseline content without ledger registration.

    Registration is a ledger mutation and remains an explicit user/stage action.
    The returned action string is intended for compiler warnings so the required
    follow-up is visible instead of being silently assumed.
    """
    root = Path(root)
    out_dir = root / "06_prompt"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "GEN-01.json"
    payload = {"gen": "GEN-01", "fixed_block_hash": dict(fixed_block_hash)}
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    action = "register 06_prompt/GEN-01.json as ledger artifact GEN-01 before QA4; the compiler did not register it"
    return path, action
