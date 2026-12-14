"""Key-light direction, contrast estimate and backlight estimate from scene luminance (DES-61 §6).

Without a face detector the key side comes from the left/right luminance gradient of the whole frame, which is a scene proxy, not the key on a face:
`confidence_of_measure` is `low` and the method says so. `front` means "no left/right asymmetry", which also covers a back or top key.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from . import luma, observation, sample_frames, unmeasured

METRICS = ("key_side", "contrast_ratio_est", "backlight_est")
SIDE_MIN_ASYMMETRY = 0.06        # starting value (hypothesis): (L-R)/(L+R) beyond which a side is named
BACKLIGHT_CENTRE_RATIO = 0.75    # starting value (hypothesis): centre luminance / border luminance below which the subject reads as backlit
FLARE_OFFSET = 0.01              # a camera black floor so contrast ratios stay finite: an estimate, never a photometric measurement


def run(video: Path, ctx: dict) -> list[dict]:
    frames = sample_frames(video)
    if not frames:
        return [unmeasured(m, "no decodable video frames") for m in METRICS]
    ys = [luma(f) for f in frames]
    h, w = ys[0].shape
    left = float(np.mean([y[:, : w // 2].mean() for y in ys]))
    right = float(np.mean([y[:, w - w // 2:].mean() for y in ys]))
    asym = (left - right) / max(left + right, 1e-6)
    side = "left" if asym > SIDE_MIN_ASYMMETRY else "right" if asym < -SIDE_MIN_ASYMMETRY else "front"
    n = len(ys)
    method = "scene left/right luminance gradient (no face detector): a proxy, not the key on a face"
    lin = np.concatenate([((y / 255.0) ** 2.2).ravel() for y in ys])
    p95, p5 = np.percentile(lin, 95), np.percentile(lin, 5)
    ratio = float((p95 + FLARE_OFFSET) / (p5 + FLARE_OFFSET))
    centre = np.mean([y[h // 3: 2 * h // 3, w // 3: 2 * w // 3].mean() for y in ys])
    border = np.mean([(y.sum() - y[h // 3: 2 * h // 3, w // 3: 2 * w // 3].sum()) / (y.size - y[h // 3: 2 * h // 3, w // 3: 2 * w // 3].size) for y in ys])
    return [observation("key_side", side, "label", method, "low", n, asymmetry=round(asym, 3)),
            observation("contrast_ratio_est", round(ratio, 2), "ratio", "p95/p5 of linearised luma with a fixed black floor: an estimate", "low", n),
            observation("backlight_est", bool(centre / max(border, 1e-6) < BACKLIGHT_CENTRE_RATIO), "bool", "centre vs border luminance: a proxy for a backlit subject", "low", n)]
