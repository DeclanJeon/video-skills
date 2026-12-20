#!/usr/bin/env python3
"""Visual cut-seam continuity & AI edge stability checker (DES-48).

Inspects adjacent clip boundaries (last 3 frames of clip N vs first 3 frames of clip N+1)
for CIE76 Lab ΔE jumps, luma histogram divergence, boundary SSIM, intra-clip flicker variance,
and head/tail AI edge wobble/morph instability.
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

# Calibrated thresholds per join_relation
RELATION_THRESHOLDS: dict[str, dict[str, float]] = {
    "continuous_action": {"max_delta_e": 8.0, "min_hist_corr": 0.65, "min_ssim": 0.35},
    "angle_change": {"max_delta_e": 10.0, "min_hist_corr": 0.45, "min_ssim": 0.15},
    "reaction": {"max_delta_e": 10.0, "min_hist_corr": 0.40, "min_ssim": 0.10},
    "spatial_move": {"max_delta_e": 12.0, "min_hist_corr": 0.30, "min_ssim": 0.05},
    "time_elision": {"max_delta_e": 18.0, "min_hist_corr": 0.0, "min_ssim": 0.0},
    "cross_cut": {"max_delta_e": 18.0, "min_hist_corr": 0.0, "min_ssim": 0.0},
    "flashback": {"max_delta_e": 25.0, "min_hist_corr": 0.0, "min_ssim": 0.0},
    "intentional_discontinuity": {"max_delta_e": 100.0, "min_hist_corr": -1.0, "min_ssim": -1.0},
}


def _extract_frames(clip: Path, out_dir: Path, *, tail: bool, count: int = 3) -> list[np.ndarray]:
    """Extract head or tail frames as small 128x72 RGB numpy arrays."""
    out_dir.mkdir(parents=True, exist_ok=True)
    pattern = str(out_dir / ("tail_%03d.png" if tail else "head_%03d.png"))
    if tail:
        cmd = ["ffmpeg", "-v", "error", "-sseof", "-0.6", "-i", str(clip), "-vf", "scale=128:72", pattern]
    else:
        cmd = ["ffmpeg", "-v", "error", "-i", str(clip), "-t", "0.6", "-vf", "scale=128:72", pattern]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30, check=False)
    if proc.returncode != 0:
        return []
    files = sorted(out_dir.glob("*.png"))
    selected = files[-count:] if tail else files[:count]
    arrays: list[np.ndarray] = []
    for f in selected:
        with Image.open(f) as im:
            arrays.append(np.asarray(im.convert("RGB"), dtype=np.float32) / 255.0)
    return arrays


def _rgb_to_lab_mean(rgb: np.ndarray) -> tuple[float, float, float]:
    """Convert sRGB -> linear -> XYZ -> CIE Lab per pixel, then average (avoids Jensen/gamma bias)."""
    arr = rgb.astype(np.float32)
    if np.issubdtype(rgb.dtype, np.integer) or (arr.size > 0 and float(arr.max()) > 1.0):
        arr = arr / 255.0
    lin = np.where(arr <= 0.04045, arr / 12.92, ((arr + 0.055) / 1.055) ** 2.4)
    r, g, b = lin[..., 0], lin[..., 1], lin[..., 2]
    x = (0.4124564 * r + 0.3575761 * g + 0.1804375 * b) / 0.95047
    y = (0.2126729 * r + 0.7151522 * g + 0.0721750 * b) / 1.00000
    z = (0.0193339 * r + 0.1191920 * g + 0.9503041 * b) / 1.08883
    fx = np.where(x > 0.008856, np.cbrt(np.maximum(x, 0.0)), 7.787 * x + 16.0 / 116.0)
    fy = np.where(y > 0.008856, np.cbrt(np.maximum(y, 0.0)), 7.787 * y + 16.0 / 116.0)
    fz = np.where(z > 0.008856, np.cbrt(np.maximum(z, 0.0)), 7.787 * z + 16.0 / 116.0)
    l_ch = 116.0 * fy - 16.0
    a_ch = 500.0 * (fx - fy)
    b_ch = 200.0 * (fy - fz)
    return (float(l_ch.mean()), float(a_ch.mean()), float(b_ch.mean()))


def _luma_hist_corr(a: np.ndarray, b: np.ndarray) -> float:
    ya = 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]
    yb = 0.2126 * b[..., 0] + 0.7152 * b[..., 1] + 0.0722 * b[..., 2]
    ha, _ = np.histogram(ya, bins=32, range=(0.0, 1.0))
    hb, _ = np.histogram(yb, bins=32, range=(0.0, 1.0))
    ha = ha.astype(np.float64) - ha.mean()
    hb = hb.astype(np.float64) - hb.mean()
    denom = float(np.linalg.norm(ha) * np.linalg.norm(hb))
    return float(np.dot(ha, hb) / denom) if denom > 1e-12 else 1.0


def _simple_ssim(a: np.ndarray, b: np.ndarray) -> float:
    ya = 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]
    yb = 0.2126 * b[..., 0] + 0.7152 * b[..., 1] + 0.0722 * b[..., 2]
    mu_x, mu_y = float(ya.mean()), float(yb.mean())
    var_x, var_y = float(ya.var()), float(yb.var())
    cov = float(((ya - mu_x) * (yb - mu_y)).mean())
    c1, c2 = 0.01 ** 2, 0.03 ** 2
    num = (2 * mu_x * mu_y + c1) * (2 * cov + c2)
    den = (mu_x ** 2 + mu_y ** 2 + c1) * (var_x + var_y + c2)
    return float(num / den) if den > 1e-12 else 1.0


def _edge_wobble_score(frames: list[np.ndarray]) -> float:
    """Measure head/tail instability: catches both variance spikes and severe uniform frame jumps."""
    if len(frames) < 2:
        return 0.0
    diffs = [float(np.abs(frames[i] - frames[i - 1]).mean()) for i in range(1, len(frames))]
    if len(diffs) == 1:
        return round(diffs[0], 5)
    return round(max(float(np.std(diffs)), float(np.mean(diffs))), 5)


def check_visual_seams(
    clips: list[Path],
    *,
    join_relations: list[str] | None = None,
) -> dict[str, Any]:
    if len(clips) < 2:
        return {"seams": [], "failed_seams": 0, "verdict": "PASS", "clip_count": len(clips)}

    seams: list[dict[str, Any]] = []
    failed = 0
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for idx in range(len(clips) - 1):
            a_path, b_path = clips[idx], clips[idx + 1]
            rel = (join_relations[idx] if join_relations and idx < len(join_relations) else "angle_change")
            thresh = RELATION_THRESHOLDS.get(rel, RELATION_THRESHOLDS["angle_change"])

            tail_a = _extract_frames(a_path, tmp / f"a_{idx}", tail=True, count=3)
            head_b = _extract_frames(b_path, tmp / f"b_{idx}", tail=False, count=3)
            if not tail_a or not head_b:
                seams.append({"index": idx + 1, "relation": rel, "passed": False, "reason": "frame_extraction_failed"})
                failed += 1
                continue

            fa, fb = tail_a[-1], head_b[0]
            de = math.dist(_rgb_to_lab_mean(fa), _rgb_to_lab_mean(fb))
            hcorr = _luma_hist_corr(fa, fb)
            ssim = _simple_ssim(fa, fb)
            wobble = max(_edge_wobble_score(tail_a), _edge_wobble_score(head_b))

            recs: list[str] = []
            if de > thresh["max_delta_e"]:
                recs.append("shot_match")
            if hcorr < thresh["min_hist_corr"]:
                recs.append("dissolve_or_cutaway")
            if ssim < thresh["min_ssim"]:
                recs.append("scale_punch_in_or_whip_pan")
            if wobble > 0.08:
                recs.append("trim_ai_edge_or_deflicker")

            passed = len(recs) == 0
            if not passed:
                failed += 1
            seams.append({
                "index": idx + 1,
                "before": a_path.name,
                "after": b_path.name,
                "relation": rel,
                "delta_e": round(de, 3),
                "hist_corr": round(hcorr, 4),
                "ssim": round(ssim, 4),
                "edge_wobble": wobble,
                "passed": passed,
                "recommendations": recs,
            })
    return {
        "clip_count": len(clips),
        "seam_count": len(seams),
        "failed_seams": failed,
        "verdict": "PASS" if failed == 0 else "FAIL",
        "seams": seams,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("clips", nargs="+", type=Path)
    ap.add_argument("--relations", nargs="*", default=None)
    ap.add_argument("--json", action="store_true", dest="as_json")
    args = ap.parse_args(argv)
    rep = check_visual_seams(args.clips, join_relations=args.relations)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0 if rep["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
