#!/usr/bin/env python3
"""DES-105 Axis 1: 12 Master Directing Stacking Recipes (STK-01..12) + 5 Counterpoint Recipes (CTP-01..05).

Compiles abstract emotional/narrative beats into concrete English optical, lens, shutter,
composition, lighting, catchlight, lookroom, blocking, and motion directives for AI video
and image generation, while checking board consistency (`DK01`-`DK03`).

Lint codes:
  DK01  warning  unknown directing_stack or counterpoint recipe ID
  DK02  warning  harmony recipe (STK-*) contradicts declared lighting or shot size without CTP override
  DK03  info     counterpoint recipe (CTP-*) declared without explicit counterpoint_rationale

Usage:
  python3 video-preproduction-skills/scripts/directing_stack_engine.py list [--json]
  python3 video-preproduction-skills/scripts/directing_stack_engine.py match --text "<beat>" [--mode auto|harmony|counterpoint] [--json]
  python3 video-preproduction-skills/scripts/directing_stack_engine.py check --project <ROOT> [--json]
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

import yaml

PRE_ROOT = Path(__file__).resolve().parents[1]
RECIPES_PATH = PRE_ROOT / "cinematographer" / "references" / "directing-stack-recipes.yaml"

_SHUTTER_EN = {
    "180deg": "cinematic 180-degree shutter with natural organic motion blur",
    "90deg": "crisp 90-degree staccato shutter freezing flying particles and razor-sharp kinetic texture",
    "45deg": "ultra-crisp 45-degree combat shutter with zero motion smear",
    "270deg": "dreamy 270-degree wide shutter leaving soft poetic motion trails",
    "360deg": "ethereal 360-degree slow shutter with lingering hallucinatory trails",
}

_CATCHLIGHT_EN = {
    "vivid": "vivid luminous catchlight sparkling in the eyes",
    "muted": "subtle restrained eye catchlight preserving shadowed tension",
    "dead_eyes": "zero catchlight in the eyes creating a hollow lifeless gaze",
}

_LOOKROOM_EN = {
    "normal": "",
    "short_sided": "short-sided framing pinning the subject close to the frame edge they face for psychological entrapment",
    "negative_space_dominant": "expansive empty negative space occupying over 60 percent of the frame",
}

_BLOCKING_EN = {
    "triangular_depth": "triangular foreground-midground-background depth blocking exposing unspoken power dynamics",
    "proxemics_step_in": "deliberate forward step closing physical proxemics as tension or intimacy escalates",
    "proxemics_step_back": "subtle backward withdrawal widening physical proxemics on recoil or betrayal",
}

_OFFSCREEN_EN = {
    "reaction_plus_sound": (
        "keep the massive crowd or threat strictly off-screen; focus tightly on the foreground character's "
        "reaction close-up with moving shadows and practical light flicker crossing their face, driven by "
        "resonant off-screen sound effects"
    ),
    "debris_shadow_insert": (
        "convey off-screen impact through tight tactile inserts of trembling liquid ripples, falling dust, "
        "or a looming shadow sweeping across the ground before cutting to the character's reaction"
    ),
    "foreground_occlusion": (
        "frame through a narrow foreground doorway or pillar occlusion masking half the lens to imply "
        "vast off-screen scale without rendering crowded background figures"
    ),
}


def load_recipes(path: Path | None = None) -> dict[str, Any]:
    target = path or RECIPES_PATH
    data = yaml.safe_load(target.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Invalid directing-stack-recipes YAML: {target}")
    harmony = {str(r["id"]): r for r in (data.get("harmony_recipes") or []) if isinstance(r, dict) and r.get("id")}
    counterpoint = {str(r["id"]): r for r in (data.get("counterpoint_recipes") or []) if isinstance(r, dict) and r.get("id")}
    return {"harmony": harmony, "counterpoint": counterpoint, "all": {**harmony, **counterpoint}, "raw": data}


def get_recipe(recipe_id: str, *, db: dict[str, Any] | None = None) -> dict[str, Any] | None:
    recipes = db or load_recipes()
    return recipes["all"].get(recipe_id.strip().upper())


def match_recipe(
    text: str,
    *,
    mode: str = "auto",
    recipe_id: str | None = None,
    db: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Resolve an explicit recipe ID or deterministically match the best STK/CTP recipe from text."""
    recipes = db or load_recipes()
    if recipe_id and recipe_id.strip():
        hit = get_recipe(recipe_id, db=recipes)
        if hit:
            kind = "counterpoint" if hit["id"].startswith("CTP-") else "harmony"
            return {"kind": kind, "matched_keywords": ["explicit_id"], **hit}
        return None

    low = (text or "").lower()
    pools: list[tuple[str, dict[str, dict[str, Any]]]] = []
    if mode in ("auto", "counterpoint"):
        pools.append(("counterpoint", recipes["counterpoint"]))
    if mode in ("auto", "harmony"):
        pools.append(("harmony", recipes["harmony"]))

    best_score = 0
    best_hit: dict[str, Any] | None = None
    for kind, pool in pools:
        for rec in pool.values():
            hits = [str(kw) for kw in (rec.get("keywords") or []) if str(kw).lower() in low]
            if not hits:
                continue
            # Prefer counterpoint on explicit match, else highest keyword overlap
            score = len(hits) * 10 + (5 if kind == "counterpoint" else 0)
            if score > best_score:
                best_score = score
                best_hit = {"kind": kind, "matched_keywords": hits, **rec}
    return best_hit


def build_optical_clause(cut_row: dict[str, Any], *, db: dict[str, Any] | None = None) -> dict[str, Any]:
    """Compile pure-English optical, stacking, counterpoint, shutter, catchlight, lookroom & offscreen clauses."""
    recipes = db or load_recipes()
    stack_id = str(cut_row.get("directing_stack") or "").strip().upper()
    ctp_id = str(cut_row.get("counterpoint") or "").strip().upper()
    if stack_id.startswith("CTP-") and not ctp_id:
        ctp_id, stack_id = stack_id, ""

    parts: list[str] = []
    recipe_used: list[str] = []
    exempt_codes: list[str] = []

    if stack_id and stack_id in recipes["harmony"]:
        rec = recipes["harmony"][stack_id]
        recipe_used.append(stack_id)
        if rec.get("ai_optical_en"):
            parts.append(str(rec["ai_optical_en"]).strip())

    if ctp_id and ctp_id in recipes["counterpoint"]:
        crec = recipes["counterpoint"][ctp_id]
        recipe_used.append(ctp_id)
        exempt_codes.extend(str(x) for x in (crec.get("exempt_lint_codes") or []))
        if crec.get("ai_optical_en"):
            parts.append(str(crec["ai_optical_en"]).strip())

    shutter = str(cut_row.get("shutter_angle") or "").strip().lower()
    if shutter in _SHUTTER_EN and _SHUTTER_EN[shutter] not in " ".join(parts).lower():
        parts.append(_SHUTTER_EN[shutter])

    catch = str(cut_row.get("catchlight_policy") or "").strip().lower()
    if catch in _CATCHLIGHT_EN:
        parts.append(_CATCHLIGHT_EN[catch])

    lookroom = str(cut_row.get("lookroom_policy") or "").strip().lower()
    if lookroom in _LOOKROOM_EN and _LOOKROOM_EN[lookroom]:
        parts.append(_LOOKROOM_EN[lookroom])

    blocking = str(cut_row.get("blocking_geometry") or "").strip().lower()
    if blocking in _BLOCKING_EN:
        parts.append(_BLOCKING_EN[blocking])

    offscreen = str(cut_row.get("offscreen_economy") or cut_row.get("offscreen_plan") or "").strip().lower()
    if offscreen in _OFFSCREEN_EN:
        parts.append(_OFFSCREEN_EN[offscreen])

    compiled = "; ".join(p.rstrip(".; ") for p in parts if p.strip())
    if compiled and not compiled.endswith("."):
        compiled += "."
    return {
        "recipes_used": recipe_used,
        "counterpoint_active": bool(ctp_id and ctp_id in recipes["counterpoint"]),
        "exempt_lint_codes": sorted(set(exempt_codes)),
        "compiled_optical_en": compiled,
    }


def _norm_size(val: str) -> str:
    s = (val or "").strip().upper()
    return {"ELS": "EWS", "LS": "WS", "WIDE": "WS", "CLOSE": "CU", "XCU": "ECU"}.get(s, s)


def lint_project(project: Path, *, db: dict[str, Any] | None = None) -> dict[str, Any]:
    """Validate directing_stack and counterpoint usage across 04_board/index.csv (DK01-DK03)."""
    root = project.resolve()
    recipes = db or load_recipes()
    board_path = root / "04_board" / "index.csv"
    if not board_path.is_file():
        return {"ok": True, "cut_count": 0, "stacked_cuts": 0, "counterpoint_cuts": 0, "findings": []}

    with board_path.open(newline="", encoding="utf-8-sig") as fh:
        rows = [r for r in csv.DictReader(fh) if (r.get("cut") or "").strip()]

    findings: list[dict[str, str]] = []
    stacked = 0
    ctp_cnt = 0

    for row in rows:
        cid = row["cut"].strip()
        stk_raw = str(row.get("directing_stack") or "").strip().upper()
        ctp_raw = str(row.get("counterpoint") or "").strip().upper()
        if stk_raw.startswith("CTP-") and not ctp_raw:
            ctp_raw, stk_raw = stk_raw, ""

        # Validate IDs (DK01)
        stk_rec = None
        if stk_raw:
            stk_rec = recipes["harmony"].get(stk_raw)
            if stk_rec is None:
                findings.append({
                    "code": "DK01",
                    "severity": "warning",
                    "target": cid,
                    "message": f"{cid}: unknown directing_stack recipe {stk_raw!r}",
                })
            else:
                stacked += 1

        ctp_rec = None
        if ctp_raw:
            ctp_rec = recipes["counterpoint"].get(ctp_raw)
            if ctp_rec is None:
                findings.append({
                    "code": "DK01",
                    "severity": "warning",
                    "target": cid,
                    "message": f"{cid}: unknown counterpoint recipe {ctp_raw!r}",
                })
            else:
                ctp_cnt += 1
                rationale = str(row.get("counterpoint_rationale") or row.get("note") or "").strip()
                if not rationale:
                    findings.append({
                        "code": "DK03",
                        "severity": "info",
                        "target": cid,
                        "message": f"{cid}: counterpoint {ctp_raw} declared without narrative counterpoint_rationale",
                    })

        # Check harmony contradiction (DK02) when no CTP override exempts it
        if stk_rec is not None and ctp_rec is None:
            tech = str(row.get("technique_id") or "").strip().upper()
            size = _norm_size(str(row.get("shot_size") or row.get("panel_scale") or ""))
            forb_lt = {str(x).upper() for x in (stk_rec.get("forbidden_lighting") or [])}
            forb_sz = {_norm_size(str(x)) for x in (stk_rec.get("forbidden_shots") or [])}
            if tech and tech in forb_lt:
                findings.append({
                    "code": "DK02",
                    "severity": "warning",
                    "target": cid,
                    "message": f"{cid}: harmony stack {stk_raw} contradicts lighting {tech} (add a CTP-* recipe if intentional counterpoint)",
                })
            if size and size in forb_sz:
                findings.append({
                    "code": "DK02",
                    "severity": "warning",
                    "target": cid,
                    "message": f"{cid}: harmony stack {stk_raw} contradicts shot_size {size} (add a CTP-* recipe if intentional counterpoint)",
                })

    return {
        "format": "directing-stack-audit/1",
        "ok": True,
        "cut_count": len(rows),
        "stacked_cuts": stacked,
        "counterpoint_cuts": ctp_cnt,
        "findings": findings,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    pl = sub.add_parser("list", help="List all 12 STK + 5 CTP recipes")
    pl.add_argument("--json", action="store_true", dest="as_json")

    pm = sub.add_parser("match", help="Match a text beat or explicit ID to a directing stack recipe")
    pm.add_argument("--text", default="")
    pm.add_argument("--id", dest="recipe_id", default=None)
    pm.add_argument("--mode", choices=("auto", "harmony", "counterpoint"), default="auto")
    pm.add_argument("--json", action="store_true", dest="as_json")

    pc = sub.add_parser("check", help="Check board directing_stack/counterpoint consistency (DK01-DK03)")
    pc.add_argument("--project", type=Path, required=True)
    pc.add_argument("--json", action="store_true", dest="as_json")

    args = ap.parse_args(argv)
    db = load_recipes()
    if args.cmd == "list":
        summary = {
            "harmony_count": len(db["harmony"]),
            "counterpoint_count": len(db["counterpoint"]),
            "harmony": [{"id": r["id"], "name_ko": r["name_ko"], "name_en": r["name_en"]} for r in db["harmony"].values()],
            "counterpoint": [{"id": r["id"], "name_ko": r["name_ko"], "name_en": r["name_en"]} for r in db["counterpoint"].values()],
        }
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "match":
        hit = match_recipe(args.text, mode=args.mode, recipe_id=args.recipe_id, db=db)
        print(json.dumps(hit or {"matched": False}, ensure_ascii=False, indent=2))
        return 0 if hit else 1
    res = lint_project(args.project, db=db)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
