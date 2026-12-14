"""Room-tone continuity across a cut (DES-61 §6): distance between the quiet-frame spectral envelopes on each side of a boundary.

Dialogue overlap is excluded by construction: only the quietest frames of each side (lowest 20% by RMS) are used, which is where room tone lives.
Needs `ctx['cut_times']`; without it the metric is unmeasured.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from . import decode_audio, observation, unmeasured

METRICS = ("roomtone_distance",)
SR = 16000
FRAME = 1024
WINDOW_S = 1.0            # seconds each side of the boundary (starting value, hypothesis)
QUIET_FRACTION = 0.2
BANDS = 16


def envelope(x: np.ndarray) -> np.ndarray | None:
    n = len(x) // FRAME
    if n < 5:
        return None
    fr = x[: n * FRAME].reshape(n, FRAME)
    rms = np.sqrt((fr ** 2).mean(axis=1))
    quiet = fr[np.argsort(rms)[: max(2, int(n * QUIET_FRACTION))]]
    spec = (np.abs(np.fft.rfft(quiet * np.hanning(FRAME), axis=1)) ** 2).mean(axis=0)
    edges = np.unique(np.geomspace(2, len(spec) - 1, BANDS + 1).astype(int))
    bands = np.array([spec[a:b].mean() for a, b in zip(edges[:-1], edges[1:])])
    return 10 * np.log10(np.maximum(bands, 1e-12))


def distance(x: np.ndarray, t: float, sr: int = SR) -> float | None:
    a, b = envelope(x[max(0, int((t - WINDOW_S) * sr)): int(t * sr)]), envelope(x[int(t * sr): int((t + WINDOW_S) * sr)])
    if a is None or b is None:
        return None
    k = min(len(a), len(b))
    return float(np.sqrt(np.mean((a[:k] - b[:k]) ** 2)))


def run(video: Path, ctx: dict) -> list[dict]:
    times = ctx.get("cut_times")
    if not times:
        return [unmeasured("roomtone_distance", "needs cut_times (boundaries in seconds)")]
    try:
        x = decode_audio(video, SR)
    except RuntimeError as exc:
        return [unmeasured("roomtone_distance", str(exc))]
    out = []
    for t in times:
        d = distance(x, float(t))
        out.append(observation("roomtone_distance", None if d is None else round(d, 2), "dB rms", "quiet-frame spectral envelope distance across the boundary", "low", None, boundary_s=float(t))
                   if d is not None else {**unmeasured("roomtone_distance", "too little audio around the boundary"), "boundary_s": float(t)})
    return out
