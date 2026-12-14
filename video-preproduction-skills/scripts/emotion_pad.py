#!/usr/bin/env python3
"""PAD-based approximation for emotions the matrices have no exact row for (DES-61 §4.2).

`nearest` finds the closest emotion rows in PAD space; `approximate` blends numeric direction parameters from
`references/pad-mappings.yaml` and takes categorical rule ids from the nearest row. A result is always marked
`approximated: true` with the rows and distances used, so a person can see how it was derived.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

import yaml

PRE = Path(__file__).resolve().parents[1]
FAMILY_MAP = "performance-director/references/emotion-family-map.csv"
EMOTIONS = "performance-director/references/emotion-direction-matrix.csv"
MAPPINGS = "references/pad-mappings.yaml"      # lives in the repository-level references/ directory
AXES = ("pad_v", "pad_a", "pad_d")


def _repo(root: Path) -> Path:
    return root.parent if root.name == "video-preproduction-skills" else root


def load_points(root: Path = PRE) -> list[dict]:
    with (root / FAMILY_MAP).open(newline="", encoding="utf-8") as f:
        fam = {r["emotion_id"]: r for r in csv.DictReader(f)}
    with (root / EMOTIONS).open(newline="", encoding="utf-8") as f:
        emo = {r["emotion_id"]: r for r in csv.DictReader(f)}
    return [{"emotion_id": k, "pad": tuple(float(fam[k][a]) for a in AXES), "row": emo[k], "family": fam[k]["family"]} for k in emo if k in fam]


def _check(pad) -> tuple[float, float, float]:
    if len(pad) != 3 or any(not isinstance(x, (int, float)) or isinstance(x, bool) or not -1.0 <= x <= 1.0 for x in pad):
        raise ValueError(f"pad must be three numbers in [-1, 1], got {pad!r}")
    return tuple(float(x) for x in pad)  # type: ignore[return-value]


def nearest(pad, k: int = 2, points: list[dict] | None = None) -> list[dict]:
    pad = _check(pad)
    pts = points if points is not None else load_points()
    ranked = sorted(((math.dist(pad, p["pad"]), p["emotion_id"], p) for p in pts), key=lambda t: (t[0], t[1]))[: max(1, k)]
    if ranked[0][0] == 0.0:
        return [{"emotion_id": ranked[0][1], "distance": 0.0, "weight": 1.0, "family": ranked[0][2]["family"]}]
    inv = [1.0 / d for d, _, _ in ranked]
    total = sum(inv)
    return [{"emotion_id": eid, "distance": round(d, 4), "weight": round(w / total, 4), "family": p["family"]} for (d, eid, p), w in zip(ranked, inv)]


def load_mappings(root: Path = PRE) -> dict:
    return yaml.safe_load((_repo(root) / MAPPINGS).read_text(encoding="utf-8"))


def map_params(pad, mappings: dict | None = None) -> dict:
    pad = _check(pad)
    m = mappings or load_mappings()
    axis_value = {"valence": pad[0], "arousal": pad[1], "dominance": pad[2]}
    out: dict = {}
    for name, spec in m["params"].items():
        lo, hi = spec["range"]
        t = (axis_value[spec["axis"]] + 1.0) / 2.0
        out[name] = round(lo + t * (hi - lo), 3)
    for name, bands in m.get("categorical", {}).items():
        out[name] = next(b["value"] for b in bands if pad[2] < b["below"])
    return out


def approximate(pad, k: int = 2, root: Path = PRE) -> dict:
    pts = load_points(root)
    near = nearest(pad, k, pts)
    by_id = {p["emotion_id"]: p for p in pts}
    best = by_id[near[0]["emotion_id"]]["row"]
    return {"approximated": True, "pad": list(_check(pad)), "nearest": near, "params": map_params(pad, load_mappings(root)),
            "rules": {f: best[f] for f in ("sg_rule", "sound_rule", "light_color_rule", "makeup_rule", "extras_rule") if best.get(f)},
            "confidence": "I", "note": "derived from PAD distance; confirm before relying on it"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pad", nargs=3, type=float, required=True, metavar=("V", "A", "D"))
    ap.add_argument("--k", type=int, default=2)
    a = ap.parse_args(argv)
    print(json.dumps(approximate(a.pad, a.k), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
