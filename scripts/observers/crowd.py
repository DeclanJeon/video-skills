"""Crowd density (optional, DES-61 §6): people per frame from a registered person counter. Unmeasured by default (no detector installed or approved)."""
from __future__ import annotations

from pathlib import Path

from . import observation, sample_frames, unmeasured

METRICS = ("person_count_curve",)
COUNTERS: dict = {}      # name -> callable(frame_bgr) -> int


def run(video: Path, ctx: dict) -> list[dict]:
    if not COUNTERS:
        return [unmeasured("person_count_curve", "no person counter registered (tool not installed or approved)")]
    name, counter = next(iter(COUNTERS.items()))
    frames = sample_frames(video, n=12)
    if not frames:
        return [unmeasured("person_count_curve", "no decodable video frames")]
    return [observation("person_count_curve", [int(counter(f)) for f in frames], "count", f"counter {name}", "low", len(frames))]
