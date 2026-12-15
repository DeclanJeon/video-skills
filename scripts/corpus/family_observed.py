#!/usr/bin/env python3
"""Per emotion-family descriptive measurements and their position against the matrix expectations (DES-61 D6-5). Descriptive only.

Inputs: measures (shorts_structure_measure), observations (direction_observe light/color/sound per video), family labels (agent-read, `genuine`/`mismatch`).
Only `genuine` videos count. A family with fewer than MIN_N genuine videos is flagged `thin` and can never carry confidence P (see short_structure_check.MIN_N_FOR_P).
`in_band` shares use the same expectation rows and slack as direction_compare, so "does the matrix describe what popular videos of this feeling look like" is asked
with the instrument that would later judge a take. The answer is a description of popular videos, not a statement that the matrix is right or wrong.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "video-preproduction-skills" / "scripts"))
MIN_N = 30
FAMILY_EMOTION = {"comedy": "EMO-23", "horror": "EMO-25", "awe": "EMO-24", "nostalgia": "EMO-27"}


def q(v: list[float]) -> dict | None:
    v = [x for x in v if x is not None]
    return {"n": len(v), "p25": round(float(np.quantile(v, .25)), 3), "p50": round(float(np.quantile(v, .5)), 3), "p75": round(float(np.quantile(v, .75)), 3)} if v else None


def in_band(value, lo, hi, slack=1.0) -> bool | None:
    return None if value is None else (lo / slack <= value <= hi * slack)


def summarize(family: str, ids: list[str], measures: dict, observed: dict, expect: dict) -> dict:
    ex = expect.get("light", {})
    out = {"n": len(ids), "thin": len(ids) < MIN_N, "emotion_row": FAMILY_EMOTION.get(family), "expected": expect}
    ms = [measures[i] for i in ids if i in measures]
    ob = [observed[i] for i in ids if i in observed]
    out["asl_s"] = q([m.get("asl_s") for m in ms])
    out["cuts_per_video"] = q([m.get("n_shots") for m in ms])
    out["first_cut_s"] = q([m.get("first_cut_s") for m in ms])
    out["loudness_lufs"] = q([m.get("loudness_lufs") for m in ms])
    out["hue_clusters"] = q([(m.get("palette") or {}).get("hue_bins_over_12pct") for m in ms])
    for k in ("contrast_ratio_est", "temp_K_est", "arousal_proxy", "meanY", "saturation_pct"):
        out[k] = q([o.get(k) for o in ob])
    shares = {}
    if "contrast_ratio" in ex:
        lo, hi = ex["contrast_ratio"]
        vals = [in_band(o.get("contrast_ratio_est"), lo, hi, 1.5) for o in ob]
        shares["contrast_in_band_slack1.5"] = _share(vals)
    if "temp_K" in ex:
        lo, hi = ex["temp_K"]
        vals = [None if o.get("temp_K_est") is None else (lo - 300 <= o["temp_K_est"] <= hi + 300) for o in ob]
        shares["temp_in_band_pm300K"] = _share(vals)
    sd = expect.get("sound", {}).get("arousal_proxy")
    if sd:
        shares["arousal_in_band"] = _share([in_band(o.get("arousal_proxy"), sd[0], sd[1]) if o.get("arousal_proxy") is not None else None for o in ob])
    out["in_band_share"] = shares
    return out


def _share(vals: list) -> dict | None:
    v = [x for x in vals if x is not None]
    return {"n": len(v), "share": round(sum(1 for x in v if x) / len(v), 3)} if v else None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--measures", type=Path, required=True)
    ap.add_argument("--observed", type=Path, required=True)
    ap.add_argument("--labels", type=Path, required=True)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    import direction_compare as dc  # noqa: PLC0415
    import direction_matrix as dm  # noqa: PLC0415
    indexes = dm.load_direction_indexes()
    measures = {m["file"][:-4]: m for m in json.loads(a.measures.read_text(encoding="utf-8"))}
    observed = json.loads(a.observed.read_text(encoding="utf-8"))
    labels = json.loads(a.labels.read_text(encoding="utf-8"))
    res = {"label_counts": {}, "families": {}}
    for fam, emo in FAMILY_EMOTION.items():
        allf = [l for l in labels if l["family"] == fam]
        gen = [l["id"] for l in allf if l["label"] == "genuine"]
        res["label_counts"][fam] = {"genuine": len(gen), "mismatch": len(allf) - len(gen), "tag_precision": round(len(gen) / len(allf), 3) if allf else None}
        exp = dc.build_expectation({"cut": "X", "emotion_id": emo}, indexes)["expect"]
        res["families"][fam] = summarize(fam, gen, measures, observed, exp)
    text = json.dumps(res, ensure_ascii=False, indent=1)
    a.out.write_text(text, encoding="utf-8") if a.out else print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
