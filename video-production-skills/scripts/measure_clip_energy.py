#!/usr/bin/env python3
"""Measure the internal motion energy of a generated clip (catalog G2).

take-reviewer reviews what a take MEANS; nothing reviewed what a take's
internal motion energy IS. A cut planned as fast action that generations
return as near-static passes semantic review and breaks the board's rhythm
in the edit. This script is the machine first-pass: mean absolute frame
difference decoded at small grayscale, with ffmpeg only — no python video
dependencies. When measurement is impossible it says ``unmeasured`` instead
of guessing (the take-reviewer principle: no tool, no verdict).

Metrics:
    energy_curve   mean-abs-diff per consecutive frame pair (downscaled gray)
    still_ratio    fraction of frame pairs below STILL_DIFF_THRESHOLD
    energy_cv      coefficient of variation of the curve
    internal_cuts  count of diff spikes above the adaptive cut threshold —
                   generated clips sometimes insert their own internal cuts
    energy_class   low / medium / high against the calibration constants below

Calibration constants are measured, not guessed (2026-12-24, ffmpeg 8.0.1,
64x64 gray pipe): static color clip mean diff 0.0; testsrc2 motion clip mean
diff ~5.8 max ~7.6; a hard black->motion cut spikes to ~80, over 10x the
motion baseline. Tune CALIBRATION only with measurements, never by feel.

Exit codes: 0 report produced (mismatch or not), 2 invalid input,
3 measurement unavailable.
"""
from __future__ import annotations

import argparse
import json
import shutil
import statistics
import subprocess
import sys
from pathlib import Path

# --- CALIBRATION (measured 2026-12-24; see module docstring) ---
PROBE_SIZE = 64  # decode resolution for the diff pipe; small is deliberate
STILL_DIFF_THRESHOLD = 0.5  # frame-pair mean abs diff below this = still
LOW_ENERGY_MAX = 1.0  # mean energy below this -> class low
HIGH_ENERGY_MIN = 2.5  # mean energy at/above this -> class high
CUT_SPIKE_MIN = 15.0  # absolute floor for a cut spike
CUT_SPIKE_RATIO = 3.0  # or this multiple of the median diff, whichever is higher

EXPECTATIONS = ("low", "medium", "high")


def decode_frames(path: Path) -> tuple[list[bytes], int]:
    """Decode to small grayscale frames. Returns (frames, frame_size)."""
    vf = f"scale={PROBE_SIZE}:{PROBE_SIZE}"
    res = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-vf", vf, "-pix_fmt", "gray", "-f", "rawvideo", "-"],
        capture_output=True,
    )
    if res.returncode != 0:
        raise RuntimeError(f"ffmpeg decode failed: {res.stderr.decode(errors='replace')[-300:]}")
    frame_size = PROBE_SIZE * PROBE_SIZE
    raw = res.stdout
    frames = [raw[i : i + frame_size] for i in range(0, len(raw) - frame_size + 1, frame_size)]
    return frames, frame_size


def probe_duration(path: Path) -> float | None:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return None
    res = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
        capture_output=True,
        text=True,
    )
    if res.returncode != 0:
        return None
    try:
        return float(json.loads(res.stdout)["format"]["duration"])
    except (KeyError, ValueError, json.JSONDecodeError):
        return None


def analyze(path: Path) -> dict:
    frames, _ = decode_frames(path)
    if len(frames) < 2:
        raise RuntimeError(f"only {len(frames)} decodable frame(s) — clip too short or undecodable")
    diffs: list[float] = []
    for a, b in zip(frames, frames[1:]):
        total = sum(abs(x - y) for x, y in zip(a, b))
        diffs.append(total / len(a))

    mean_energy = statistics.mean(diffs)
    still_ratio = sum(1 for d in diffs if d < STILL_DIFF_THRESHOLD) / len(diffs)
    energy_cv = (statistics.stdev(diffs) / mean_energy) if mean_energy > 0 and len(diffs) > 1 else 0.0

    median_diff = statistics.median(diffs)
    cut_threshold = max(CUT_SPIKE_MIN, median_diff * CUT_SPIKE_RATIO)
    internal_cuts = sum(1 for d in diffs if d >= cut_threshold)

    if mean_energy < LOW_ENERGY_MAX:
        energy_class = "low"
    elif mean_energy >= HIGH_ENERGY_MIN:
        energy_class = "high"
    else:
        energy_class = "medium"

    return {
        "file": str(path),
        "duration_s": probe_duration(path),
        "frames_examined": len(frames),
        "mean_energy": round(mean_energy, 3),
        "energy_curve_summary": {
            "min": round(min(diffs), 3),
            "max": round(max(diffs), 3),
            "median": round(median_diff, 3),
        },
        "still_ratio": round(still_ratio, 3),
        "energy_cv": round(energy_cv, 3),
        "internal_cuts": internal_cuts,
        "energy_class": energy_class,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="measure clip-internal motion energy (catalog G2)")
    parser.add_argument("file", help="video file to measure")
    parser.add_argument("--expect", choices=EXPECTATIONS, help="planned energy class; mismatch is flagged")
    args = parser.parse_args(argv)

    if shutil.which("ffmpeg") is None:
        print(json.dumps({"unmeasured": True, "reason": "ffmpeg not on PATH"}, ensure_ascii=False))
        return 3
    path = Path(args.file)
    if not path.is_file():
        print(json.dumps({"unmeasured": True, "reason": f"cannot examine {path}: no such file"}, ensure_ascii=False))
        return 3

    try:
        report = analyze(path)
    except RuntimeError as exc:
        print(json.dumps({"unmeasured": True, "reason": str(exc)}, ensure_ascii=False))
        return 3

    report["expect"] = args.expect
    report["mismatch"] = bool(args.expect) and report["energy_class"] != args.expect
    print(json.dumps(report, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
