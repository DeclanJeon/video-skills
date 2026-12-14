"""Colour temperature and saturation (DES-61 §6). Relative comparison between adjacent cuts is the intended use.

`temp_rb` is the repository's existing definition (scripts/color_grade.py measure: mean R - mean B). `temp_K_est` is a gray-world CCT estimate (McCamy 1992 on
the mean colour): an estimate with a known gray-world error, never reported as a measured Kelvin value.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from . import luma, observation, sample_frames, unmeasured

METRICS = ("temp_rb", "temp_K_est", "meanY", "saturation_pct")


def _srgb_to_linear(c: np.ndarray) -> np.ndarray:
    c = c / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def cct_mccamy(r: float, g: float, b: float) -> float | None:
    """CCT (K) of an sRGB mean colour via XYZ -> xy -> McCamy's cubic. None for a black frame."""
    rl, gl, bl = (float(_srgb_to_linear(np.array(v))) for v in (r, g, b))
    X = 0.4124 * rl + 0.3576 * gl + 0.1805 * bl
    Y = 0.2126 * rl + 0.7152 * gl + 0.0722 * bl
    Z = 0.0193 * rl + 0.1192 * gl + 0.9505 * bl
    s = X + Y + Z
    if s <= 1e-9:
        return None
    x, y = X / s, Y / s
    n = (x - 0.3320) / (0.1858 - y)
    return 449 * n ** 3 + 3525 * n ** 2 + 6823.3 * n + 5520.33


def measure_frame(frame_bgr: np.ndarray) -> dict:
    b, g, r = (float(frame_bgr[..., i].mean()) for i in range(3))
    mx, mn = frame_bgr.max(axis=2).astype(float), frame_bgr.min(axis=2).astype(float)
    return {"temp_rb": r - b, "temp_K": cct_mccamy(r, g, b), "meanY": float(luma(frame_bgr).mean()), "sat": float(((mx - mn) / (mx + 1e-9)).mean() * 100)}


def run(video: Path, ctx: dict) -> list[dict]:
    frames = sample_frames(video)
    if not frames:
        return [unmeasured(m, "no decodable video frames") for m in METRICS]
    ms = [measure_frame(f) for f in frames]
    n = len(ms)
    ks = [m["temp_K"] for m in ms if m["temp_K"] is not None]
    out = [observation("temp_rb", round(float(np.mean([m["temp_rb"] for m in ms])), 2), "R-B", "mean R minus mean B (same definition as color_grade measure)", "medium", n)]
    out.append(observation("temp_K_est", round(float(np.mean(ks)), 0), "K", "gray-world McCamy CCT estimate: compare cuts relatively, not as an absolute Kelvin", "low", n, kind="estimate")
               if ks else unmeasured("temp_K_est", "black frames"))
    out.append(observation("meanY", round(float(np.mean([m["meanY"] for m in ms])), 1), "0-255", "BT.601 luma mean", "medium", n))
    out.append(observation("saturation_pct", round(float(np.mean([m["sat"] for m in ms])), 1), "%", "mean (max-min)/max over pixels", "medium", n))
    return out


def compare_adjacent(a: list[dict], b: list[dict]) -> dict:
    """Relative temperature step from cut a to cut b: 'warmer' | 'cooler' | 'same' (by temp_rb) or None when either is unmeasured. SAME_BAND is a starting value."""
    ga = next((o for o in a if o["metric"] == "temp_rb" and o.get("value") is not None), None)
    gb = next((o for o in b if o["metric"] == "temp_rb" and o.get("value") is not None), None)
    if ga is None or gb is None:
        return {"step": None, "reason": "temperature unmeasured in one of the cuts"}
    d = gb["value"] - ga["value"]
    return {"step": "warmer" if d > SAME_BAND else "cooler" if d < -SAME_BAND else "same", "delta_rb": round(d, 2)}


SAME_BAND = 4.0     # starting value (hypothesis): |delta R-B| under which two cuts count as the same temperature
