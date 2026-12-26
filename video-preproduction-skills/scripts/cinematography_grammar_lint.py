#!/usr/bin/env python3
"""DES-105 Axes 2-4: Cinematography Grammar & Off-Screen Space Economy Linter (`CG01`-`CG04`, `OS01`-`OS02`).

Checks `04_board/index.csv` (and optional `02_bible/scene-breakdown-v1.json`) for:
  CG01  warning  30-degree jump-cut risk (consecutive same-subject cuts with identical shot size, angle & static camera)
  CG02  warning  unmotivated screen_direction reversal (L2R <-> R2L) across consecutive action/travel cuts
  CG03  warning  rapid cut (<=2.0s) Eye-Trace 3x3 focal zone jump >= 3 Manhattan steps without intentional_jolt
  CG04  warning  optical/lighting contradiction (dead_eyes + High-Key/Butterfly, or 90deg shutter on dreamy/romance) without CTP
  OS01  warning  high AI-slop risk wide crowd/monster/destruction shot without offscreen_economy substitution plan
  OS02  info     offscreen_economy cut missing explicit offscreen sound or foreground reaction/shadow/debris cue

Usage:
  python3 video-preproduction-skills/scripts/cinematography_grammar_lint.py check --project <ROOT> [--json]
  python3 video-preproduction-skills/scripts/cinematography_grammar_lint.py advise-offscreen --project <ROOT> [--json]
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path
from typing import Any

_GRID_3X3: dict[str, tuple[int, int]] = {
    "TL": (0, 0), "TC": (1, 0), "TR": (2, 0),
    "ML": (0, 1), "MC": (1, 1), "MR": (2, 1),
    "BL": (0, 2), "BC": (1, 2), "BR": (2, 2),
}

_SIZE_NORM = {
    "ELS": "EWS", "EWS": "EWS", "LS": "WS", "WS": "WS", "WIDE": "WS",
    "FS": "FS", "FULL": "FS", "MFS": "MFS", "COWBOY": "MFS",
    "MS": "MS", "MID": "MS", "MCU": "MCU", "CU": "CU", "CLOSE": "CU",
    "ECU": "ECU", "XCU": "ECU", "OTS": "OTS", "POV": "POV",
}

_STATIC_MOVES = {"", "static", "locked", "fixed", "tripod", "tripod_lock", "hold", "none"}

_AI_SLOP_WIDE_RE = re.compile(
    r"(?:군중|엑스트라|병사들|군대|수십\s*명|수백\s*명|대규모\s*폭발|건물\s*붕괴|거대\s*괴수|대혼전|"
    r"\bcrowd\b|\barmy\b|\bsoldiers\b|\bdozens\s+of\b|\bhundreds\s+of\b|\bmass\s+destruction\b|"
    r"\bgiant\s+monster\b|\bbuilding\s+collapse\b|\bmassive\s+battle\b|\briot\b)",
    re.I,
)

_OFFSCREEN_VISUAL_RE = re.compile(
    r"(?:reaction|리액션|shadow|그림자|debris|파편|ripple|진동|flicker|반사|doorway|문틈|silhouette|실루엣|closeup|close-up|cu\b)",
    re.I,
)

_OFFSCREEN_SOUND_RE = re.compile(
    r"(?:offscreen|off-screen|오프스크린|distant|멀리서|outside|밖에서|footstep|발소리|roar|함성|boom|붕괴|sfx-|amb-)",
    re.I,
)


def _norm_size(val: str) -> str:
    return _SIZE_NORM.get((val or "").strip().upper(), (val or "").strip().upper())


def _cut_duration(row: dict[str, str]) -> float | None:
    try:
        if row.get("t_start") not in (None, "") and row.get("t_end") not in (None, ""):
            return max(0.0, float(row["t_end"]) - float(row["t_start"]))
        if row.get("duration_s") not in (None, ""):
            return max(0.0, float(row["duration_s"]))
    except ValueError:
        return None
    return None


def _primary_subject(row: dict[str, str]) -> str:
    chars = [c.strip() for c in re.split(r"[;,|]", str(row.get("characters_visible") or "")) if c.strip()]
    return chars[0] if chars else ""


def _manhattan(z1: str, z2: str) -> int | None:
    p1 = _GRID_3X3.get(z1.strip().upper())
    p2 = _GRID_3X3.get(z2.strip().upper())
    if not p1 or not p2:
        return None
    return abs(p1[0] - p2[0]) + abs(p1[1] - p2[1])


def _recommend_offscreen(blob: str, size: str) -> dict[str, Any]:
    low = blob.lower()
    if any(k in low for k in ("monster", "괴수", "collapse", "붕괴", "explosion", "폭발")):
        strategy = "debris_shadow_insert"
        recipe = "Replace wide CGI-prone spectacle with (1) tight ECU of falling dust/trembling water/looming shadow + (2) foreground lead reaction CU + heavy off-screen SFX."
    elif any(k in low for k in ("crowd", "군중", "army", "군대", "병사들", "soldiers", "riot", "엑스트라")):
        strategy = "reaction_plus_sound"
        recipe = "Replace AI-slop crowd wide shot with foreground lead MCU/CU + foreground occlusion (pillar/doorframe) + off-screen crowd clamor and moving light/shadows."
    else:
        strategy = "foreground_occlusion"
        recipe = "Mask half the frame with foreground doorway/pillar occlusion to imply off-screen scale with zero background face morphing."
    return {"recommended_strategy": strategy, "original_shot_size": size, "advice": recipe}


def check_project(project: Path) -> dict[str, Any]:
    """Run CG01-CG04 and OS01-OS02 checks across 04_board/index.csv."""
    root = project.resolve()
    board_path = root / "04_board" / "index.csv"
    if not board_path.is_file():
        return {"format": "cinematography-grammar-audit/1", "ok": True, "cut_count": 0, "findings": [], "offscreen_recommendations": []}

    with board_path.open(newline="", encoding="utf-8-sig") as fh:
        rows = [r for r in csv.DictReader(fh) if (r.get("cut") or "").strip()]

    breakdown_extras_by_scene: dict[str, list[str]] = {}
    sb_path = root / "02_bible" / "scene-breakdown-v1.json"
    if sb_path.is_file():
        try:
            sb = json.loads(sb_path.read_text(encoding="utf-8"))
            for sc in sb.get("scenes") or []:
                if isinstance(sc, dict) and sc.get("scene_id"):
                    breakdown_extras_by_scene[str(sc["scene_id"])] = list(sc.get("extras") or [])
        except (OSError, json.JSONDecodeError):
            pass

    findings: list[dict[str, Any]] = []
    offscreen_recs: list[dict[str, Any]] = []
    prev: dict[str, str] | None = None

    for row in rows:
        cid = row["cut"].strip()
        scene = (row.get("scene") or cid.split("-")[0]).strip()
        size = _norm_size(row.get("shot_size") or row.get("panel_scale") or "")
        angle = (row.get("camera_angle") or "eye_level").strip().lower()
        move = (row.get("camera_move") or "").strip().lower()
        subj = _primary_subject(row)
        ctp = (row.get("counterpoint") or "").strip().upper()
        stk = (row.get("directing_stack") or "").strip().upper()
        if stk.startswith("CTP-") and not ctp:
            ctp = stk
        trans = " ".join(str(row.get(k) or "") for k in ("transition", "transition_in", "note")).lower()
        dur = _cut_duration(row)

        if prev is not None and (prev.get("scene") or prev["cut"].split("-")[0]).strip() == scene:
            p_cid = prev["cut"].strip()
            p_size = _norm_size(prev.get("shot_size") or prev.get("panel_scale") or "")
            p_angle = (prev.get("camera_angle") or "eye_level").strip().lower()
            p_move = (prev.get("camera_move") or "").strip().lower()
            p_subj = _primary_subject(prev)

            # CG01: 30-degree jump-cut risk
            if (
                subj and subj == p_subj
                and size and size == p_size
                and angle == p_angle
                and move in _STATIC_MOVES and p_move in _STATIC_MOVES
                and "jump_cut" not in trans and "jump cut" not in trans
                and (row.get("start_source") or "").strip().lower() != "prev_tail"
            ):
                findings.append({
                    "code": "CG01",
                    "severity": "warning",
                    "target": cid,
                    "message": (
                        f"{p_cid} -> {cid}: 30-degree jump-cut risk on {subj} "
                        f"(identical {size}/{angle} static framing; change shot size, shift angle >=30deg, or mark jump_cut)"
                    ),
                })

            # CG02: Unmotivated screen_direction reversal (L2R <-> R2L)
            p_dir = (prev.get("screen_direction") or "").strip().upper()
            c_dir = (row.get("screen_direction") or "").strip().upper()
            if (
                {p_dir, c_dir} == {"L2R", "R2L"}
                and ctp != "CTP-05"
                and "reverse" not in trans and "turn" not in trans and "방향 전환" not in trans
            ):
                findings.append({
                    "code": "CG02",
                    "severity": "warning",
                    "target": cid,
                    "message": (
                        f"{p_cid} ({p_dir}) -> {cid} ({c_dir}): unmotivated screen_direction reversal; "
                        "insert neutral toward_cam/away_cam bridge cut or document turn/CTP-05"
                    ),
                })

            # CG03: Eye-Trace rapid jump >= 3 Manhattan steps on fast cut (<=2.0s)
            p_exit = (prev.get("focal_zone_end") or prev.get("focal_zone") or "").strip().upper()
            c_entry = (row.get("focal_zone_start") or row.get("focal_zone") or "").strip().upper()
            jolt = str(row.get("intentional_jolt") or "").strip().lower() in ("1", "true", "yes")
            if p_exit and c_entry and dur is not None and dur <= 2.0 and not jolt:
                dist = _manhattan(p_exit, c_entry)
                if dist is not None and dist >= 3:
                    findings.append({
                        "code": "CG03",
                        "severity": "warning",
                        "target": cid,
                        "message": (
                            f"{p_cid} ({p_exit}) -> {cid} ({c_entry}, {dur}s): rapid Eye-Trace focal jump "
                            f"(Manhattan distance={dist} >= 3); align focal zones or set intentional_jolt=true"
                        ),
                    })

        # CG04: Optical / lighting contradiction (unless Counterpoint CTP-* active)
        if not ctp:
            catch = (row.get("catchlight_policy") or "").strip().lower()
            tech = (row.get("technique_id") or "").strip().upper()
            shutter = (row.get("shutter_angle") or "").strip().lower()
            if catch == "dead_eyes" and tech in ("LT-HIGHKEY", "LT-BUTTERFLY"):
                findings.append({
                    "code": "CG04",
                    "severity": "warning",
                    "target": cid,
                    "message": f"{cid}: catchlight_policy='dead_eyes' contradicts bright {tech} without CTP-* counterpoint override",
                })
            if shutter in ("90deg", "45deg") and stk in ("STK-06", "STK-12"):
                findings.append({
                    "code": "CG04",
                    "severity": "warning",
                    "target": cid,
                    "message": f"{cid}: crisp staccato shutter_angle={shutter} contradicts soft/dreamy stack {stk} without CTP-* override",
                })

        # OS01 & OS02: Off-Screen Space Economy (AI Slop guard)
        offscreen_val = (row.get("offscreen_economy") or row.get("offscreen_plan") or "").strip().lower()
        blob = " ".join(str(row.get(k) or "") for k in ("note", "action", "vfx", "sfx", "ambience", "props"))
        scene_has_extras = bool(breakdown_extras_by_scene.get(scene))
        is_wide_slop_risk = size in ("EWS", "WS", "FS") and (bool(_AI_SLOP_WIDE_RE.search(blob)) or (scene_has_extras and size in ("WS", "FS") and "crowd" in blob.lower()))

        if is_wide_slop_risk and not offscreen_val:
            rec = {"cut": cid, "scene": scene, **_recommend_offscreen(blob, size)}
            offscreen_recs.append(rec)
            findings.append({
                "code": "OS01",
                "severity": "warning",
                "target": cid,
                "message": f"{cid}: high AI-slop risk {size} crowd/monster/destruction shot; consider offscreen_economy='{rec['recommended_strategy']}'",
            })
        elif offscreen_val:
            has_vis = bool(_OFFSCREEN_VISUAL_RE.search(f"{size} {blob}"))
            has_snd = bool(_OFFSCREEN_SOUND_RE.search(blob))
            if not (has_vis and has_snd):
                findings.append({
                    "code": "OS02",
                    "severity": "info",
                    "target": cid,
                    "message": (
                        f"{cid}: offscreen_economy='{offscreen_val}' should pair an explicit off-screen sound cue "
                        f"(present={has_snd}) with a foreground reaction/shadow/debris visual cue (present={has_vis})"
                    ),
                })

        prev = row

    return {
        "format": "cinematography-grammar-audit/1",
        "ok": True,
        "cut_count": len(rows),
        "finding_count": len(findings),
        "findings": findings,
        "offscreen_recommendations": offscreen_recs,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("check", "advise-offscreen"):
        p = sub.add_parser(name)
        p.add_argument("--project", type=Path, required=True)
        p.add_argument("--json", action="store_true", dest="as_json")
    args = ap.parse_args(argv)
    res = check_project(args.project)
    if args.cmd == "advise-offscreen":
        out = {"project": args.project.name, "recommendations": res["offscreen_recommendations"]}
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
