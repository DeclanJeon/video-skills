#!/usr/bin/env python3
"""Lighting technique dictionary checks (DES-62 §4.10). Warnings only; face-internal patterns are never measured.

  LT01  unknown technique_id
  LT02  the technique contradicts the cut's time-of-day row (E6 `time-of-day-light.csv`) via the technique's `tod_conflicts`
  LT03  adjacent cuts of one scene jump between hard and soft techniques with no `transition` declared
  LT04  the prompt language has no lighting phrase for the technique: the clause is left out, never machine-translated
  LT05  a measured key side / contrast / backlight disagrees with the technique's `signature` (needs DES-61 D4 measurements)

A technique is chosen explicitly (board column `technique_id`) or suggested from the emotion (`light-technique-map.csv`); a suggestion is
never written into a project by this tool.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

LD = Path(__file__).resolve().parents[1] / "lighting-director/references"
HARDNESS = {"soft": 0, "soft_pools": 0, "medium": 1, "medium_hard": 1.5, "hard": 2}
UNMEASURABLE = ("face_pattern",)


def _load(path: Path, key: str) -> dict[str, dict]:
    with path.open(newline="", encoding="utf-8") as f:
        return {r[key]: r for r in csv.DictReader(f)}


def load_techniques() -> dict[str, dict]:
    return _load(LD / "lighting-technique-matrix.csv", "technique_id")


def load_map() -> dict[str, dict]:
    return _load(LD / "light-technique-map.csv", "emotion_id")


def suggest(emotion_id: str, tmap: dict[str, dict] | None = None) -> dict | None:
    row = (tmap or load_map()).get(emotion_id)
    return {"technique_id": row["technique_id"], "role": row["role"], "basis": row["basis"], "confidence": row["confidence"]} if row else None


def signature(tech: dict) -> dict[str, str]:
    return dict(kv.split("=", 1) for kv in tech["signature"].split(";") if "=" in kv)


def phrase(tech: dict, language: str) -> str:
    return (tech.get(f"ai_phrase_{language}") or "").strip()


def check_cuts(rows: list[dict], tod_by_cut: dict[str, str] | None = None, language: str = "ko", techniques: dict[str, dict] | None = None) -> list[dict]:
    techniques = techniques or load_techniques()
    tod_by_cut = tod_by_cut or {}
    out: list[dict] = []
    prev: dict | None = None
    for r in rows:
        tid = (r.get("technique_id") or "").strip()
        cut = r.get("cut", "?")
        if not tid:
            prev = None
            continue
        tech = techniques.get(tid)
        if tech is None:
            out.append({"code": "LT01", "severity": "warning", "cut": cut, "message": f"{cut}: unknown technique_id {tid!r}"})
            prev = None
            continue
        tod = tod_by_cut.get(cut) or (r.get("tod_rule") or "").strip()
        ctp_id = (r.get("counterpoint") or "").strip().upper()
        if not ctp_id and (r.get("directing_stack") or "").strip().upper().startswith("CTP-"):
            ctp_id = (r.get("directing_stack") or "").strip().upper()
        exempt: set[str] = set()
        if ctp_id:
            try:
                import directing_stack_engine as _dse_lt  # noqa: PLC0415

                crec = _dse_lt.get_recipe(ctp_id)
                if crec:
                    exempt = {str(x).upper() for x in (crec.get("exempt_lint_codes") or [])}
            except Exception:
                exempt = set()
        if tod and tod in tech["tod_conflicts"].split("|") and "LT02" not in exempt:
            out.append({"code": "LT02", "severity": "warning", "cut": cut, "message": f"{cut}: {tid} ({tech['name']}) contradicts the time-of-day row {tod}"})
        if not phrase(tech, language):
            out.append({"code": "LT04", "severity": "warning", "cut": cut, "message": f"{cut}: no {language} lighting phrase for {tid}: the clause is omitted (no automatic translation)"})
        has_transition = any((r.get(k) or "").strip() for k in ("transition", "transition_in", "transition_out", "join_relation"))
        if prev is not None and prev["scene"] == r.get("scene", cut.split("-")[0]) and not has_transition and "LT03" not in exempt:
            jump = abs(HARDNESS.get(tech["shadow_hardness"], 1) - HARDNESS.get(prev["tech"]["shadow_hardness"], 1))
            if jump >= 2:
                out.append({"code": "LT03", "severity": "warning", "cut": cut, "message": f"{cut}: {prev['id']} -> {tid} jumps from {prev['tech']['shadow_hardness']} to {tech['shadow_hardness']} light inside one scene with no transition declared"})
        prev = {"id": tid, "tech": tech, "scene": r.get("scene", cut.split("-")[0])}
    return out


def _ratio_range(text: str) -> tuple[float, float] | None:
    try:
        lo, hi = text.replace(":1", "").split("-")
        return float(lo), float(hi)
    except ValueError:
        return None


def compare_signature(tech: dict, measured: dict) -> list[dict]:
    """measured: {key_side: 'left'|'right'|'front'|'back'|None, contrast_ratio: float|None, backlight: bool|None}. A missing value is unmeasured."""
    sig = signature(tech)
    out: list[dict] = []
    for k in UNMEASURABLE:
        if k in sig:
            out.append({"code": "LT05", "severity": "info", "message": f"{tech['technique_id']}: {k} is never measured automatically: a person reads it"})
    side = sig.get("key_side")
    got = measured.get("key_side")
    if side and got is not None:
        if side == "side" and got not in ("left", "right"):
            out.append({"code": "LT05", "severity": "warning", "message": f"{tech['technique_id']} expects a side key, measured {got}"})
        elif side in ("front", "back", "left", "right", "top", "bottom") and got != side:
            out.append({"code": "LT05", "severity": "warning", "message": f"{tech['technique_id']} expects a {side} key, measured {got}"})
    rng, ratio = _ratio_range(sig.get("contrast", "")), measured.get("contrast_ratio")
    if rng and ratio is not None and not rng[0] * 0.8 <= ratio <= rng[1] * 1.25:           # 20-25% tolerance: a starting value (hypothesis)
        out.append({"code": "LT05", "severity": "warning", "message": f"{tech['technique_id']} expects contrast {sig['contrast']}, measured {ratio:g}:1"})
    if "backlight" in sig and measured.get("backlight") is not None and (sig["backlight"] == "true") != bool(measured["backlight"]):
        out.append({"code": "LT05", "severity": "warning", "message": f"{tech['technique_id']} expects backlight={sig['backlight']}, measured {measured['backlight']}"})
    return out


def measured_from_observations(flat: dict[str, dict]) -> dict:
    """Map `direction_observe.flatten(...)` to the keys compare_signature reads. An unmeasured metric becomes None (nothing is claimed)."""
    def val(m):
        o = flat.get(m)
        return None if not o or o.get("status") == "unmeasured" else o.get("value")
    return {"key_side": val("key_side"), "contrast_ratio": val("contrast_ratio_est"), "backlight": val("backlight_est")}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("check"); p.add_argument("--board", type=Path, required=True); p.add_argument("--language", default="ko", choices=("ko", "en"))
    p = sub.add_parser("suggest"); p.add_argument("emotion_id")
    a = ap.parse_args(argv)
    if a.cmd == "suggest":
        print(json.dumps(suggest(a.emotion_id), ensure_ascii=False, indent=1))
        return 0
    with a.board.open(newline="", encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f) if (r.get("cut") or "").strip()]
    found = check_cuts(rows, language=a.language)
    print("\n".join(f"{f['severity']} {f['code']} {f['message']}" for f in found) or "OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
