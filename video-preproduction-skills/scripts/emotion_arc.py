#!/usr/bin/env python3
"""Emotion arc checks across the cuts of a scene (DES-61 §4.3).

  DA01  consecutive cuts jump by >= 2 intensity levels or flip valence (positive <-> negative) with no `transition_rule`
  DA02  the scene's declared `arc_shape` is not compatible with its intensity curve

Both are warnings. Intensity and valence come from the unified emotion matrix; cuts without an `emotion_id` are skipped.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import direction_matrix as dm  # noqa: E402

SIGN = {"positive": 1, "negative": -1, "neutral": 0, "mixed": 0}


def scene_of(row: dict) -> str:
    s = (row.get("scene") or "").strip()
    if s:
        return s
    m = re.match(r"^(S\d+)-", row.get("cut", ""))
    return m.group(1) if m else "?"


def compatible_shapes(seq: list[int]) -> set[str]:
    """All shape names the intensity sequence satisfies (a sequence may fit several, e.g. [2,2,5,5] is rise and snap)."""
    if len(seq) < 3:
        return set()
    steps = [b - a for a, b in zip(seq, seq[1:])]
    shapes: set[str] = set()
    if max(seq) - min(seq) <= 1:
        shapes.add("plateau")
    big = [i for i, d in enumerate(steps) if abs(d) >= 2]
    if len(big) == 1 and all(abs(d) <= 1 for i, d in enumerate(steps) if i != big[0]) and abs(seq[-1] - seq[0]) >= 2:
        shapes.add("snap")
    if all(d >= 0 for d in steps) and seq[-1] - seq[0] >= 2:
        shapes.add("rise")
    if all(d <= 0 for d in steps) and seq[0] - seq[-1] >= 2:
        shapes.add("fall")
    signs = [d for d in steps if d != 0]
    reversals = sum(1 for a, b in zip(signs, signs[1:]) if (a > 0) != (b > 0))
    if reversals >= 2 and max(seq) - min(seq) >= 2:
        shapes.add("wave")
    return shapes


def check_board(rows: list[dict], emotions: dict[str, dict]) -> list[dict]:
    findings: list[dict] = []
    scenes: dict[str, list[dict]] = {}
    for r in rows:
        if (r.get("cut") or "").strip():
            scenes.setdefault(scene_of(r), []).append(r)
    for scene, cuts in scenes.items():
        seq, prev = [], None
        declared = sorted({(c.get("arc_shape") or "").strip() for c in cuts} - {""})
        if len(declared) > 1:
            findings.append({"code": "DA02", "severity": "warning", "scene": scene, "message": f"scene declares several arc shapes {declared}; use one"})
        for c in cuts:
            e = emotions.get((c.get("emotion_id") or "").strip())
            if not e:
                continue
            inten, val = int(e["intensity"]), SIGN.get(e["valence"], 0)
            seq.append(inten)
            if prev is not None and not (c.get("transition_rule") or "").strip():
                why = []
                if abs(inten - prev[0]) >= 2:
                    why.append(f"intensity {prev[0]} -> {inten}")
                if prev[1] * val == -1:
                    why.append("valence flips")
                if why:
                    findings.append({"code": "DA01", "severity": "warning", "scene": scene, "cut": c["cut"],
                                     "message": f"{prev[2]} -> {c['cut']}: {', '.join(why)} without a transition_rule"})
            prev = (inten, val, c["cut"])
        if len(declared) == 1:
            have = compatible_shapes(seq)
            if len(seq) >= 3 and declared[0] not in have:
                findings.append({"code": "DA02", "severity": "warning", "scene": scene,
                                 "message": f"declared arc_shape {declared[0]!r} but the intensity curve {seq} fits {sorted(have) or 'no named shape'}"})
    return findings


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--board", type=Path, required=True)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    with a.board.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    found = check_board(rows, dm.load_direction_indexes()["emotion"])
    print(json.dumps(found, ensure_ascii=False, indent=1) if a.json else "\n".join(f"{x['severity']} {x['code']} {x['scene']}: {x['message']}" for x in found) or "OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
