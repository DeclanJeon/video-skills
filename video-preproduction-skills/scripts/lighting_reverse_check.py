#!/usr/bin/env python3
"""Validate lighting 4-axis reverse-analysis records (catalog G4).

When a reference video is reverse-decomposed, its lighting must be read on
the same axes the production side composes with — otherwise the analysis
cannot constrain generation. The four axes (rea-video derivation):

    key_direction      where the key light comes from
    shadow_hardness    hard / medium / medium_hard / soft / soft_pools —
                       the production vocabulary, read live from
                       lighting-director/references/lighting-technique-matrix.csv
    contrast_ratio     key:fill ratio or range ("4:1", "4:1-8:1")
    color_temperature  warm / neutral / cool / mixed
    rim                absent / present / strong

Every field carries an evidence label (the epistemic system of
flucto-shot-analysis.md): OBSERVED (measured), INFERRED (visual read —
the floor for lighting), SOURCE_CONFIRMED. ``unclear`` is an honest value,
never an error: a vague label beats a fabricated precise one (the reanimate
principle — an unmarked guess is what corrupts the analysis).

Usage: lighting_reverse_check.py ANALYSIS.json [--json]
Exit codes: 0 clean, 1 findings, 2 input unexaminable.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TECHNIQUE_MATRIX = ROOT / "lighting-director" / "references" / "lighting-technique-matrix.csv"

KEY_DIRECTIONS = (
    "front", "front_left", "front_right", "three_quarter_front",
    "side_left", "side_right", "back", "top", "low", "multi", "unclear",
)
COLOR_TEMPERATURES = ("warm", "neutral", "cool", "mixed", "unclear")
RIM_VALUES = ("absent", "present", "strong", "unclear")
EVIDENCE_LABELS = ("observed", "inferred", "source_confirmed")
CONTRAST_RE = re.compile(r"^\d+(\.\d+)?:1(-\d+(\.\d+)?:1)?$|^unclear$")
REQUIRED_AXES = ("key_direction", "shadow_hardness", "contrast_ratio", "color_temperature", "rim")


def load_hardness_vocabulary() -> frozenset:
    """Production vocabulary is the single source — never duplicate it here."""
    try:
        with open(TECHNIQUE_MATRIX, encoding="utf-8") as f:
            values = {row["shadow_hardness"] for row in csv.DictReader(f) if row.get("shadow_hardness")}
    except OSError:
        values = set()
    values.discard("")
    values.add("unclear")  # honesty escape is valid even though not a technique
    return frozenset(values) if values else frozenset(
        ("hard", "medium", "medium_hard", "soft", "soft_pools", "unclear")
    )


def _finding(code: str, target: str, message: str) -> dict:
    return {"code": code, "target": target, "message": message}


def check(data: dict, hardness_vocab: frozenset) -> list[dict]:
    findings: list[dict] = []
    target = str(data.get("shot_id") or "lighting")
    lighting = data.get("lighting")
    if not isinstance(lighting, dict):
        return [_finding("LRA-01", target, "lighting object is required")]

    for axis in REQUIRED_AXES:
        if axis not in lighting:
            findings.append(_finding("LRA-01", target, f"required axis {axis} is missing"))

    for axis, spec in lighting.items():
        if axis not in REQUIRED_AXES:
            continue
        if not isinstance(spec, dict) or "value" not in spec:
            findings.append(_finding("LRA-01", target, f"{axis} must be {{value, evidence}}"))
            continue
        if "evidence" not in spec:
            findings.append(_finding("LRA-01", target, f"{axis}.evidence is required — an unlabeled read has no epistemic status"))
            continue
        value, evidence = spec.get("value"), spec.get("evidence", "inferred")
        if evidence not in EVIDENCE_LABELS:
            findings.append(_finding("LRA-07", target, f"{axis}.evidence must be one of {list(EVIDENCE_LABELS)}"))
        if axis == "key_direction" and value not in KEY_DIRECTIONS:
            findings.append(_finding("LRA-02", target, f"key_direction must be one of {list(KEY_DIRECTIONS)}"))
        elif axis == "shadow_hardness" and value not in hardness_vocab:
            findings.append(_finding("LRA-03", target, f"shadow_hardness must use the production vocabulary {sorted(hardness_vocab)}"))
        elif axis == "contrast_ratio" and not (isinstance(value, str) and CONTRAST_RE.match(value)):
            findings.append(_finding("LRA-04", target, "contrast_ratio must be N:1, N:1-M:1, or unclear"))
        elif axis == "color_temperature" and value not in COLOR_TEMPERATURES:
            findings.append(_finding("LRA-05", target, f"color_temperature must be one of {list(COLOR_TEMPERATURES)}"))
        elif axis == "rim" and value not in RIM_VALUES:
            findings.append(_finding("LRA-06", target, f"rim must be one of {list(RIM_VALUES)}"))
    return findings


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="lighting 4-axis reverse-analysis check (catalog G4)")
    parser.add_argument("file", help="analysis JSON with a lighting object")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    try:
        data = json.loads(Path(args.file).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"cannot examine {args.file}: {exc}", file=sys.stderr)
        return 2
    if not isinstance(data, dict):
        print("cannot examine: top level must be an object", file=sys.stderr)
        return 2

    findings = check(data, load_hardness_vocabulary())
    if args.json:
        print(json.dumps({"findings": findings, "count": len(findings)}, ensure_ascii=False, indent=1))
    else:
        for f in findings:
            print(f"{f['code']} {f['target']}: {f['message']}")
        unclear = [
            axis for axis in REQUIRED_AXES
            if isinstance(data.get("lighting"), dict)
            and isinstance(data["lighting"].get(axis), dict)
            and data["lighting"][axis].get("value") == "unclear"
        ]
        if unclear and not findings:
            print(f"note: honest unclear reads on {', '.join(unclear)} — analysis incomplete there, not wrong")
        if not findings:
            print("lighting reverse check: ok")
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
