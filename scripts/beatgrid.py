"""W8-2: beat-grid timing (HyperFrames-derived).

b(n) = beat n's time in seconds. All visual and sound events snap to the grid so
sync is structural, not tuned by ear. Grid is integer beats at a fixed bpm with an
optional offset; `snap` rounds times to the nearest beat.
"""
from __future__ import annotations


def beat_s(n: float, bpm: float, offset_s: float = 0.0) -> float:
    if bpm <= 0:
        raise ValueError("bpm must be positive")
    return offset_s + n * 60.0 / bpm


def snap(time_s: float, bpm: float, offset_s: float = 0.0) -> float:
    beat_len = 60.0 / bpm
    n = round((time_s - offset_s) / beat_len)
    return beat_s(n, bpm, offset_s)


def quantize_events(events: list[dict], bpm: float, offset_s: float = 0.0) -> list[dict]:
    """Snap each event's 'at_s' to the grid; returns new dicts with the beat index attached."""
    out = []
    for event in events:
        at = float(event["at_s"])
        beat_len = 60.0 / bpm
        n = round((at - offset_s) / beat_len)
        out.append({**event, "at_s": beat_s(n, bpm, offset_s), "beat": n})
    return out


def grid_aligned(events: list[dict], bpm: float, offset_s: float = 0.0, tolerance_s: float = 0.001) -> bool:
    return all(abs(float(e["at_s"]) - snap(float(e["at_s"]), bpm, offset_s)) <= tolerance_s for e in events)
