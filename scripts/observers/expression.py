"""Facial expression polarity, amplitude and freeze (DES-61 §6). Backend-plugin only: no face tool is installed or approved (plan D4-0), so by default
every metric is `unmeasured`.

A backend is `callable(frame_bgr) -> dict | None` returning blendshape-like scores in 0..1 (`smile`, `brow_down`, `mouth_frown`, `eye_wide`) or None
when no usable face is found. Polarity = smile - max(brow_down, mouth_frown); amplitude = the largest absolute activation; `frozen` = very low
variance of the polarity curve. `FROZEN_VAR` is an advisory starting value until D6 calibrates it. No accuracy is claimed: live-action, frontal faces only.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from . import observation, sample_frames, unmeasured

METRICS = ("expression_polarity", "expression_amplitude", "expression_frozen")
BACKENDS: dict = {}          # name -> callable(frame_bgr) -> dict | None
FROZEN_VAR = 0.002           # starting value (hypothesis), advisory until calibrated
MIN_FACE_FRAMES = 3


def score(b: dict) -> tuple[float, float]:
    pol = float(b.get("smile", 0.0)) - max(float(b.get("brow_down", 0.0)), float(b.get("mouth_frown", 0.0)))
    amp = max(abs(float(v)) for v in b.values()) if b else 0.0
    return pol, amp


def run(video: Path, ctx: dict) -> list[dict]:
    if not BACKENDS:
        return [unmeasured(m, "no expression backend registered (face tool not installed or approved: plan D4-0)") for m in METRICS]
    name, backend = next(iter(BACKENDS.items()))
    frames = sample_frames(video, n=12)
    got = [b for b in (backend(f) for f in frames) if b]
    if len(got) < MIN_FACE_FRAMES:
        return [unmeasured(m, f"face found in {len(got)} of {len(frames)} frames (need {MIN_FACE_FRAMES}): profile, occluded or non-photographic faces fail here") for m in METRICS]
    pols, amps = zip(*(score(b) for b in got))
    method = f"backend {name}: blendshape approximation, advisory, no accuracy claim"
    return [observation("expression_polarity", round(float(np.mean(pols)), 3), "-1..1", method, "low", len(got)),
            observation("expression_amplitude", round(float(np.max(amps)), 3), "0-1", method, "low", len(got)),
            observation("expression_frozen", bool(np.var(pols) < FROZEN_VAR), "bool", method + "; threshold uncalibrated", "low", len(got))]
