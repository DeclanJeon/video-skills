#!/usr/bin/env python3
"""Aggregate corpus structure measurements into quantile tables (DES-62 E2-3). Descriptive only.

Inputs: measure JSONs (shorts_structure_measure.py), relevance labels (relevance_label.py) and the selection manifest. Videos labelled `non_drama` are dropped before
anything is counted. Length bins are the *measured* duration (15-25 / 25-45 / 45-60 s), not the metadata duration used for sampling. A bin with fewer than
MIN_N videos is reported with its n and flagged `thin`: it can never carry confidence P (see short_structure_check.validate_profiles).

What the numbers are: how the sampled videos are built. What they are not: evidence that this construction retains viewers or that a deviation is a defect.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

BINS = (("15-25", 15, 25), ("25-45", 25, 45), ("45-60", 45, 60))
MIN_N = 30
QUANTILES = (0.1, 0.25, 0.5, 0.75, 0.9)


def bin_of(duration: float | None) -> str | None:
    if duration is None:
        return None
    for name, lo, hi in BINS:
        if lo <= duration < hi or (name == "45-60" and duration == hi):
            return name
    return None


def _q(values: list[float]) -> dict | None:
    v = [x for x in values if x is not None]
    if not v:
        return None
    return {"n": len(v), **{f"p{int(q * 100)}": round(float(np.quantile(v, q)), 3) for q in QUANTILES}}


def _share(values: list, pred) -> dict | None:
    v = [x for x in values if x is not None]
    return {"n": len(v), "share": round(sum(1 for x in v if pred(x)) / len(v), 3)} if v else None


def summarize(rows: list[dict]) -> dict:
    wins = ["0-3", "3-10", "10-20", "20-30", "30-end"]
    return {
        "n": len(rows), "thin": len(rows) < MIN_N,
        "duration_s": _q([r.get("duration") for r in rows]),
        "asl_s": _q([r.get("asl_s") for r in rows]),
        "first_cut_s": _q([r.get("first_cut_s") for r in rows]),
        "no_cut_in_0_3s": _share([(r.get("cuts_by_window") or {}).get("0-3") for r in rows], lambda c: c == 0),
        "cuts_per_window": {w: _q([(r.get("cuts_by_window") or {}).get(w) for r in rows]) for w in wins},
        "first_sound_s": _q([(r.get("audio") or {}).get("first_sound_s") for r in rows]),
        "sound_within_0_3s": _share([(r.get("audio") or {}).get("first_sound_s") for r in rows], lambda s: s <= 0.3),
        "loudness_lufs": _q([r.get("loudness_lufs") for r in rows]),
        "hue_clusters_le_3": _share([(r.get("palette") or {}).get("hue_bins_over_12pct") for r in rows], lambda h: h <= 3),
        "loop_ssim": _q([(r.get("loop_v2") or {}).get("ssim") for r in rows]),
        "internal_pause_s": _q([p for r in rows for p in ((r.get("audio") or {}).get("internal_pauses_s") or [])]),
    }


def aggregate(measures: list[dict], labels: list[dict], manifest: list[dict]) -> dict:
    label = {l["id"]: l["label"] for l in labels}
    route = {s["id"]: s.get("tag") for s in manifest}
    kept, dropped = [], 0
    for m in measures:
        vid = Path(m["file"]).stem
        if label.get(vid, "unlabelled") in ("non_drama", "unlabelled"):
            dropped += 1
            continue
        kept.append({**m, "_id": vid, "_route": route.get(vid), "_label": label[vid], "_bin": bin_of(m.get("duration"))})
    out = {"kept": len(kept), "dropped_non_drama_or_unlabelled": dropped, "outside_bins": sum(1 for r in kept if r["_bin"] is None),
           "by_bin": {}, "all": summarize(kept), "route_by_bin_n": {}}
    for name, _, _ in BINS:
        out["by_bin"][name] = summarize([r for r in kept if r["_bin"] == name])
    for r in kept:
        key = f"{r['_route']}|{r['_bin']}"
        out["route_by_bin_n"][key] = out["route_by_bin_n"].get(key, 0) + 1
    out["label_counts"] = {k: sum(1 for r in kept if r["_label"] == k) for k in sorted({r["_label"] for r in kept})}
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--measures", type=Path, nargs="+", required=True)
    ap.add_argument("--labels", type=Path, required=True)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    measures = [m for p in a.measures for m in json.loads(p.read_text(encoding="utf-8"))]
    res = aggregate(measures, json.loads(a.labels.read_text(encoding="utf-8")), json.loads(a.manifest.read_text(encoding="utf-8"))["selected"])
    text = json.dumps(res, ensure_ascii=False, indent=1)
    if a.out:
        a.out.write_text(text, encoding="utf-8")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
