#!/usr/bin/env python3
"""DES-106 Axis D: 6-Genre AI Action Choreography Planner & Safety Linter (`AC01`-`AC05`).

Loads `action-genre-grammar.yaml` (Marvel, Wuxia, John Wick, Bourne, Anime Sakuga, Car Chase)
and validates action boards for:
  AC01  warning  action cut packs multiple exchanges or starts from static standing pose instead of kinetic anticipation
  AC02  warning  direct melee entanglement or >=3 simultaneous fighters; use OTS separation, off-screen strike, or 1vN sequential framing
  AC03  warning  repeated full-body giant boss + tiny human framing; switch to partial-scale contrast
  AC04  warning  long fight (>=20s) lacks 3-stage wear-and-tear states, combo-reset breath cut, or attempts full beam/VFX generation instead of interactive light only
  AC05  info     action sequence missing spatial geography establishing shot or 3-act setup/reversal/climax fight structure

Usage:
  python3 video-preproduction-skills/scripts/action_choreography.py plan --genre wuxia_martial [--json]
  python3 video-preproduction-skills/scripts/action_choreography.py check --project <ROOT> [--json]
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path
from typing import Any

import yaml

PRE_ROOT = Path(__file__).resolve().parents[1]
GRAMMAR_PATH = PRE_ROOT / "cinematographer" / "references" / "action-genre-grammar.yaml"

_ACTION_CUT_RE = re.compile(r"(?:fight|action|combat|strike|punch|kick|slash|sword|shoot|chase|dodge|block|parry|impact|격투|전투|공격|타격|베기|추격|액션)", re.I)
_MULTI_EXCHANGE_RE = re.compile(r"(?:runs?\s+and\s+jumps?\s+and\s+kicks?|slashes?\s+and\s+parries?\s+and\s+kicks?|달려가서.*점프.*발차기|베고.*돌아.*차)", re.I)
_STATIC_START_RE = re.compile(r"(?:standing\s+still|idle\s+standing|가만히\s*서|정지\s*자세에서\s*시작)", re.I)
_ENTANGLE_RE = re.compile(r"(?:grappl|wrestl|collar\s+grab|fists?\s+collid|멱살|뒤엉켜|팔다리가?\s*엉|난투|5~6명|five\s+enemies\s+swarm)", re.I)
_BOSS_FULL_RE = re.compile(r"(?:giant\s+(?:dragon|monster|robot|boss).*full\s+body|거대\s*(?:괴수|용|로봇)\s*전신)", re.I)
_AI_BEAM_VFX_RE = re.compile(r"(?:energy\s+beam|laser\s+beam|lightning\s+bolt|sword\s+aura\s+beam|에너지\s*빔|검기\s*발사|번개\s*생성)", re.I)
_INTERACTIVE_LIGHT_RE = re.compile(r"(?:interactive\s+light|light\s+reflect|post\s+vfx|후반\s*합성|반사광만)", re.I)
_WEAR_RE = re.compile(r"(?:dusty|sweaty|torn|damaged|blood|bruise|grime|땀|흙먼지|찢어|상처)", re.I)
_RESET_RE = re.compile(r"(?:reset|breath|standoff|pause|landing\s+gap|숨\s*고르기|거리.*벌|대치|정적)", re.I)


def load_grammar(path: Path | None = None) -> dict[str, Any]:
    target = path or GRAMMAR_PATH
    data = yaml.safe_load(target.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Invalid action-genre-grammar YAML: {target}")
    return data


def plan_action_sequence(genre: str, *, grammar: dict[str, Any] | None = None) -> dict[str, Any]:
    """Emit a deterministic One-Beat-One-Shot 4-cut plan, 3-stage wear-and-tear & post impact preset for a genre."""
    db = grammar or load_grammar()
    genres = db.get("genres") or {}
    key = genre.strip().lower()
    if key not in genres:
        raise ValueError(f"Unknown action genre {genre!r}; supported: {sorted(genres)}")
    g = genres[key]
    return {
        "format": "action-choreography-plan/1",
        "doc": "DES-106",
        "genre": key,
        "name_ko": g["name_ko"],
        "lens_mm": g["lens_mm"],
        "shutter_angle": g["shutter_angle"],
        "ai_prompt_keywords_en": g["ai_prompt_keywords_en"],
        "vfx_handoff_rule": g["vfx_handoff_rule"],
        "one_beat_four_cuts": db.get("one_beat_four_cut_template") or [],
        "wear_and_tear_stages": db.get("wear_and_tear_stages") or [],
        "three_act_fight_structure": ["1. Setup (styles & battlefield spatial geography WS)", "2. Reversal (hero disarmed or cornered)", "3. Climax (environmental payoff & decisive finish)"],
        "post_impact_preset": g["post_impact_preset"],
    }


def lint_project(project: Path) -> dict[str, Any]:
    """Validate action cuts in 04_board/index.csv against AC01-AC05."""
    root = project.resolve()
    board_path = root / "04_board" / "index.csv"
    if not board_path.is_file():
        return {"format": "action-choreography-audit/1", "ok": True, "action_cut_count": 0, "findings": []}

    with board_path.open(newline="", encoding="utf-8-sig") as fh:
        rows = [r for r in csv.DictReader(fh) if (r.get("cut") or "").strip()]

    action_rows: list[dict[str, str]] = []
    findings: list[dict[str, str]] = []
    boss_full_count = 0
    fast_combo_streak = 0
    total_action_s = 0.0
    has_wear = False
    has_reset = False
    has_geo_ws = False

    for row in rows:
        cid = row["cut"].strip()
        blob = " ".join(str(row.get(k) or "") for k in ("action", "note", "vfx", "props", "end_state", "start_pose"))
        if not _ACTION_CUT_RE.search(blob):
            fast_combo_streak = 0
            continue
        action_rows.append(row)
        size = (row.get("shot_size") or row.get("panel_scale") or "").strip().upper()
        try:
            dur = max(0.0, float(row["t_end"]) - float(row["t_start"])) if row.get("t_start") and row.get("t_end") else 2.0
        except ValueError:
            dur = 2.0
        total_action_s += dur

        if size in ("WS", "EWS"):
            has_geo_ws = True
        if _WEAR_RE.search(blob):
            has_wear = True
        if _RESET_RE.search(blob):
            has_reset = True
            fast_combo_streak = 0
        elif dur <= 2.0:
            fast_combo_streak += 1

        # AC01: multi-exchange single cut or static standing start pose
        if _MULTI_EXCHANGE_RE.search(blob) or _STATIC_START_RE.search(blob):
            findings.append({
                "code": "AC01",
                "severity": "warning",
                "target": cid,
                "message": f"{cid}: split multi-exchange combat into One-Beat-One-Shot (1-2s) and seed Start Frame with kinetic anticipation pose",
            })

        # AC02: direct melee entanglement or >=3 fighters in one frame
        chars = [c.strip() for c in re.split(r"[;,|]", str(row.get("characters_visible") or "")) if c.strip()]
        if _ENTANGLE_RE.search(blob) or len(chars) >= 3:
            findings.append({
                "code": "AC02",
                "severity": "warning",
                "target": cid,
                "message": f"{cid}: direct melee entanglement or {len(chars)} simultaneous fighters risks limb fusion; use OTS separation, off-screen strike, or 1vN sequential framing",
            })

        # AC03: repeated giant boss full-body + tiny human shots
        if _BOSS_FULL_RE.search(blob) and size in ("WS", "EWS", "FS"):
            boss_full_count += 1
            if boss_full_count >= 2:
                findings.append({
                    "code": "AC03",
                    "severity": "warning",
                    "target": cid,
                    "message": f"{cid}: repeated full-body giant boss + tiny human framing; switch to partial-scale contrast (giant claw/eye/fang + foreground human)",
                })

        # AC04: AI full beam/VFX without interactive-light-only post separation
        if _AI_BEAM_VFX_RE.search(blob) and not _INTERACTIVE_LIGHT_RE.search(blob):
            findings.append({
                "code": "AC04",
                "severity": "warning",
                "target": cid,
                "message": f"{cid}: avoid generating inconsistent energy beams/sword-qi directly in AI video; generate interactive light bounce only and composite VFX in Post",
            })

        if fast_combo_streak == 5:
            findings.append({
                "code": "AC04",
                "severity": "warning",
                "target": cid,
                "message": f"{cid}: 5+ consecutive fast strike cuts with no Combo-Reset breathing beat (insert 1.5s standoff/breath cut)",
            })

    if total_action_s >= 20.0 and not has_wear:
        findings.append({
            "code": "AC04",
            "severity": "warning",
            "target": "sequence",
            "message": f"Long fight ({total_action_s:.1f}s >= 20s) lacks 3-stage Wear & Tear progression (Clean -> Dusty/Sweaty -> Damaged/Torn)",
        })
    if len(action_rows) >= 4 and not has_geo_ws:
        findings.append({
            "code": "AC05",
            "severity": "info",
            "target": "sequence",
            "message": "Action sequence lacks a wide spatial-geography establishing shot anchoring battlefield hazards/exits",
        })

    return {
        "format": "action-choreography-audit/1",
        "doc": "DES-106",
        "ok": True,
        "action_cut_count": len(action_rows),
        "total_action_s": round(total_action_s, 2),
        "finding_count": len(findings),
        "findings": findings,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    pp = sub.add_parser("plan")
    pp.add_argument("--genre", required=True)
    pp.add_argument("--json", action="store_true", dest="as_json")
    pc = sub.add_parser("check")
    pc.add_argument("--project", type=Path, required=True)
    pc.add_argument("--json", action="store_true", dest="as_json")
    args = ap.parse_args(argv)
    res = plan_action_sequence(args.genre) if args.cmd == "plan" else lint_project(args.project)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
