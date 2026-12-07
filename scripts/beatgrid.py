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


def quantize_sheet(sheet: dict, bpm: float | None = None, offset_s: float = 0.0) -> dict:
    """Snap a RHYTHM_SHEET-shaped dict (beats[].start/end, sfx_events[].ts) to the grid.

    Picture timing and code-generated sound then share one beat table — the HyperFrames
    invariant. Returns a new sheet; bpm defaults to the sheet's own declared bpm.
    """
    use_bpm = float(bpm or sheet.get("bpm") or 0.0)
    if use_bpm <= 0:
        raise ValueError("quantize_sheet needs a positive bpm (argument or sheet['bpm'])")
    out = {**sheet, "bpm": use_bpm, "beats": []}
    for beat in sheet.get("beats") or []:
        b = dict(beat)
        for key in ("start", "end"):
            if key in b:
                b[key] = round(snap(float(b[key]), use_bpm, offset_s), 4)
        events = []
        for ev in b.get("sfx_events") or []:
            if isinstance(ev, dict):
                ev = dict(ev)
                if "ts" in ev:
                    ev["ts"] = round(snap(float(ev["ts"]), use_bpm, offset_s), 4)
            events.append(ev)
        if events:
            b["sfx_events"] = events
        out["beats"].append(b)
    return out
