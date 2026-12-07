#!/usr/bin/env python3
"""Anti-Metronome Rhythm & SFX Density Linter (DES-30).

Validates a RHYTHM_SHEET.json to ensure human-like pacing variance, beat diversity,
intentional breathing/micro-silence beats, and non-spammy SFX placement.
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from pathlib import Path
from typing import Any

VALID_BEATS = {"hit", "proof", "expand", "breath"}


def lint_rhythm_sheet(
    sheet: dict[str, Any],
    *,
    min_cv: float = 0.22,
    max_consecutive_same: int = 2,
    max_sfx_per_5s: int = 2,
) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    beats = sheet.get("beats") or []
    fmt = str(sheet.get("format", "longform"))

    if not isinstance(beats, list) or not beats:
        return {"ok": False, "errors": ["beats list is empty or missing"], "warnings": [], "stats": {}}

    durations: list[float] = []
    beat_types: list[str] = []
    sfx_timestamps: list[float] = []
    silence_windows: list[tuple[float, float]] = []
    breath_count = 0

    for idx, b in enumerate(beats):
        bid = b.get("id", f"beat_{idx}")
        start = float(b.get("start", 0.0))
        end = float(b.get("end", 0.0))
        dur = end - start
        if dur <= 0:
            errors.append(f"{bid}: invalid duration ({start}..{end})")
            continue
        durations.append(dur)
        bt = str(b.get("beat_type", "")).strip()
        if bt not in VALID_BEATS:
            errors.append(f"{bid}: invalid beat_type {bt!r} (expected one of {sorted(VALID_BEATS)})")
        else:
            beat_types.append(bt)
            if bt == "breath":
                breath_count += 1

        sil_ms = float(b.get("silence_ms", 0.0))
        if sil_ms >= 250.0:
            breath_count += 1
            silence_windows.append((max(start, end - sil_ms / 1000.0), end))
        elif bt == "breath" and b.get("is_silence", False):
            silence_windows.append((start, end))

        for ev in b.get("sfx_events") or []:
            ts = float(ev.get("ts", start)) if isinstance(ev, dict) else float(ev)
            kind = str(ev.get("kind", "")) if isinstance(ev, dict) else ""
            if kind == "silence_duck":
                continue
            sfx_timestamps.append(ts)
            for s0, s1 in silence_windows:
                if s0 <= ts <= s1:
                    errors.append(f"{bid}: SFX at {ts:.2f}s violates intentional silence window [{s0:.2f}, {s1:.2f}]")

    # W8-2: sheets that declare bpm snap all beat boundaries and SFX to the b(n) grid —
    # picture and sound share one table, so sync is structural (HyperFrames-derived).
    bpm = sheet.get("bpm")
    if isinstance(bpm, (int, float)) and bpm > 0:
        import sys as _sys
        from pathlib import Path as _Path
        _root = _Path(__file__).resolve().parents[1]
        if str(_root) not in _sys.path:
            _sys.path.insert(0, str(_root))
        try:
            from beatgrid import snap as _snap  # noqa: PLC0415
        except ImportError:
            _snap = None
        if _snap is not None:
            offset = float(sheet.get("grid_offset_s", 0.0))
            for idx, b in enumerate(beats):
                bid = b.get("id", f"beat_{idx}")
                for key in ("start", "end"):
                    at = float(b.get(key, 0.0))
                    if abs(at - _snap(at, float(bpm), offset)) > 0.001:
                        errors.append(f"{bid}: {key} {at:.3f}s is off the {bpm}bpm grid (nearest {_snap(at, float(bpm), offset):.3f}s)")
                for ev in b.get("sfx_events") or []:
                    ts = float(ev.get("ts", 0.0)) if isinstance(ev, dict) else float(ev)
                    if abs(ts - _snap(ts, float(bpm), offset)) > 0.001:
                        errors.append(f"{bid}: sfx at {ts:.3f}s is off the {bpm}bpm grid")

    total_dur = max((float(b.get("end", 0.0)) for b in beats), default=0.0)
    mean_dur = statistics.mean(durations) if durations else 0.0
    std_dur = statistics.pstdev(durations) if len(durations) > 1 else 0.0
    cv = (std_dur / mean_dur) if mean_dur > 0 else 0.0

    if len(durations) >= 5 and cv < min_cv:
        errors.append(f"Robotic metronome pacing detected: cut-length CV={cv:.3f} < {min_cv:.2f}")

    # Consecutive identical beat types
    streak = 1
    for i in range(1, len(beat_types)):
        if beat_types[i] == beat_types[i - 1]:
            streak += 1
            if streak > max_consecutive_same:
                errors.append(
                    f"Consecutive identical beat_type '{beat_types[i]}' repeated {streak} times (max {max_consecutive_same})"
                )
                break
        else:
            streak = 1

    min_distinct = 2 if fmt == "shorts" else 3
    if len(beats) >= 4 and len(set(beat_types)) < min_distinct:
        errors.append(f"Insufficient beat_type diversity: {sorted(set(beat_types))} (need >= {min_distinct} for {fmt})")

    if fmt == "longform" and total_dur >= 120.0:
        required_breaths = max(1, int(math.floor(total_dur / 120.0)))
        if breath_count < required_breaths:
            errors.append(f"Insufficient breathing/silence beats: {breath_count} < {required_breaths} for {total_dur:.1f}s longform")

    # 5-second sliding window SFX density check
    sfx_sorted = sorted(sfx_timestamps)
    for i, ts in enumerate(sfx_sorted):
        count_5s = sum(1 for x in sfx_sorted[i:] if x - ts <= 5.0)
        if count_5s > max_sfx_per_5s:
            errors.append(f"SFX density budget exceeded at {ts:.2f}s: {count_5s} accents within 5.0s (max {max_sfx_per_5s})")
            break

    return {
        "ok": not errors,
        "errors": errors,
        "warnings": warnings,
        "stats": {
            "beat_count": len(beats),
            "total_duration_s": round(total_dur, 2),
            "mean_cut_s": round(mean_dur, 2),
            "cut_cv": round(cv, 3),
            "distinct_beats": sorted(set(beat_types)),
            "breath_or_silence_count": breath_count,
            "sfx_count": len(sfx_sorted),
        },
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=((__doc__ or " ").splitlines() or [""])[0])
    ap.add_argument("sheet", help="Path to RHYTHM_SHEET.json")
    ap.add_argument("--min-cv", type=float, default=0.22)
    args = ap.parse_args(argv)
    doc = json.loads(Path(args.sheet).read_text(encoding="utf-8"))
    res = lint_rhythm_sheet(doc, min_cv=args.min_cv)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
