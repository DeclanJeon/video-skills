#!/usr/bin/env python3
"""DES-106 Axis E: BPM-Locked Music Video (MV) Cut Math & Timeline Marker Planner.

Computes exact beat/bar durations and editorial cut grids BEFORE video generation so
every clip is generated to musical bar math (e.g., 120 BPM -> 0.5s beat, 2.0s bar;
Verse = 2 bars 4.0s, Pre-Chorus accelerating 1 bar 2.0s -> 0.5 bar 1.0s, Chorus Drop on exact beat).

Usage:
  python3 video-preproduction-skills/scripts/bpm_timeline_planner.py build --bpm 120 [--fps 24] [--write <OUT_JSON>] [--json]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

DEFAULT_SECTIONS: list[dict[str, Any]] = [
    {"name": "Intro", "bars": 4, "pattern": "hold_2bar"},
    {"name": "Verse", "bars": 8, "pattern": "verse_2bar"},
    {"name": "Pre-Chorus", "bars": 4, "pattern": "prechorus_accel"},
    {"name": "Chorus", "bars": 8, "pattern": "chorus_drop_1bar"},
    {"name": "Bridge", "bars": 4, "pattern": "bridge_2bar"},
    {"name": "Outro", "bars": 4, "pattern": "hold_2bar"},
]


def build_bpm_grid(
    bpm: float,
    *,
    beats_per_bar: int = 4,
    fps: int = 24,
    sections: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Build exact beat-locked cut grid and timeline markers from BPM and song sections."""
    if bpm <= 0:
        raise ValueError(f"bpm must be positive, got {bpm}")
    beat_s = 60.0 / float(bpm)
    bar_s = beat_s * int(beats_per_bar)
    secs = sections if sections is not None else DEFAULT_SECTIONS

    cuts: list[dict[str, Any]] = []
    markers: list[dict[str, Any]] = []
    cursor_s = 0.0
    cut_idx = 0

    for sec in secs:
        name = str(sec.get("name") or "Section")
        bars = int(sec.get("bars") or 4)
        pat = str(sec.get("pattern") or "verse_2bar").lower()
        markers.append({
            "label": name,
            "t_start": round(cursor_s, 4),
            "frame_start": int(round(cursor_s * fps)),
            "bars": bars,
            "is_drop": "chorus" in name.lower() or "drop" in pat,
        })

        bar_chunks: list[float] = []
        if pat == "prechorus_accel":
            # First half in 1-bar cuts, second half accelerating into 0.5-bar cuts
            half = max(1, bars // 2)
            bar_chunks.extend([1.0] * half)
            rem = bars - half
            bar_chunks.extend([0.5] * (rem * 2))
        elif pat in ("chorus_drop_1bar", "chorus"):
            bar_chunks.extend([1.0] * bars)
        elif pat in ("fast_half_bar",):
            bar_chunks.extend([0.5] * (bars * 2))
        else:
            # 2-bar steady breathing cuts (Verse/Intro/Bridge/Outro)
            full_pairs = bars // 2
            bar_chunks.extend([2.0] * full_pairs)
            if bars % 2:
                bar_chunks.append(1.0)

        for local_i, b_len in enumerate(bar_chunks):
            cut_idx += 1
            dur_s = b_len * bar_s
            t0 = cursor_s
            t1 = cursor_s + dur_s
            cuts.append({
                "cut": f"MV-C{cut_idx:02d}",
                "section": name,
                "bars": b_len,
                "beats": round(b_len * beats_per_bar, 2),
                "t_start": round(t0, 4),
                "t_end": round(t1, 4),
                "duration_s": round(dur_s, 4),
                "frames": int(round(dur_s * fps)),
                "energy_cue": "chorus_drop_peak" if ("chorus" in name.lower() and local_i == 0) else ("accelerating" if pat == "prechorus_accel" else "steady"),
            })
            cursor_s = t1

    return {
        "format": "bpm-timeline-grid/1",
        "doc": "DES-106",
        "bpm": float(bpm),
        "beats_per_bar": int(beats_per_bar),
        "fps": int(fps),
        "beat_duration_s": round(beat_s, 4),
        "bar_duration_s": round(bar_s, 4),
        "total_duration_s": round(cursor_s, 4),
        "cut_count": len(cuts),
        "section_markers": markers,
        "cuts": cuts,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    pb = sub.add_parser("build")
    pb.add_argument("--bpm", type=float, required=True)
    pb.add_argument("--beats-per-bar", type=int, default=4)
    pb.add_argument("--fps", type=int, default=24)
    pb.add_argument("--write", type=Path, default=None)
    pb.add_argument("--json", action="store_true", dest="as_json")
    args = ap.parse_args(argv)
    res = build_bpm_grid(args.bpm, beats_per_bar=args.beats_per_bar, fps=args.fps)
    if args.write:
        args.write.parent.mkdir(parents=True, exist_ok=True)
        args.write.write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        res["written_path"] = str(args.write)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
