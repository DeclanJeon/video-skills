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
    internal_cuts  spikes verified as sustained scene changes (histogram
                   divergence after the event) — flashes and explosive motion
                   are filtered out as transient_spikes (CR-006); clusters the
                   clip ends inside of are unverified_spikes, never guessed
    burst_detected peak/median ratio signals burst-type action the mean
                   hides — never judge motion by the mean alone (CR-005)
    energy_class   low / medium / high against the calibration constants below
                   (sustained energy; burst-type action can read low here)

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
HIST_BINS = 16  # grayscale histogram resolution for cut verification
CUT_VERIFY_SETTLE = 3  # frames after a spike to test for sustained scene change
HIST_CUT_THRESHOLD = 0.4  # histogram distance above which a spike is a real cut —
# measured 2026-12-24 on production clips: continuous same-scene action incl. impact
# flashes reads 0.07-0.16 (anime-pilot v2v_D04_r5/D05_r6, testsrc2 motion); a hard
# scene change reads 2.0. Flashes/bursts are motion-within-scene events and stay low
# because histograms are position-invariant; cuts replace the scene and diverge.
VERIFY_WINDOW = 18  # frames (~0.75s at 24fps): flashes run 2-10 frames, so divergence outlasting this window cannot be a flash. Shorter windows also keep mid-clip cuts verifiable in short generated clips.
BURST_RATIO_MIN = 3.0  # max/median at or above this = spiky, burst-type motion
BURST_NOISE_FLOOR = 1.0  # but the peak itself must clear this to mean anything

EXPECTATIONS = ("low", "medium", "high")


def _histogram(frame: bytes, bins: int = HIST_BINS) -> list[float]:
    h = [0] * bins
    for px in frame:
        h[px * bins // 256] += 1
    n = len(frame)
    return [c / n for c in h]


def _hist_dist(a: list[float], b: list[float]) -> float:
    """Mean-absolute distance of normalized histograms, 0 (identical) to 2."""
    return sum(abs(x - y) for x, y in zip(a, b))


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

    # A diff spike is a cut candidate, not a cut. Impact flashes, speed lines and
    # explosive motion spike exactly like cuts (CR-006 — measured 16 false cuts in
    # one continuous 5s action take). Verification: compare the frame just before
    # the spike with the frame after the event settles — a real cut keeps a
    # divergent histogram, a transient returns to the same scene's histogram.
    histograms = [_histogram(f) for f in frames]
    internal_cuts = 0
    transient_spikes = 0
    spike_idx = [i for i, d in enumerate(diffs) if d >= cut_threshold]
    # Events, not spikes — and no calm-detection: a solid-color flash is perfectly
    # calm INSIDE, so event-end scanning cannot tell flash-interior from real calm.
    # The direct question instead: does the content after the spike RETURN to the
    # pre-spike scene? Scan a bounded window for a frame whose histogram matches
    # the pre-spike frame. Return found = transient (flash/burst). No return in a
    # full window = sustained change = cut. Window running off the clip end =
    # unverifiable — no return evidence is not cut evidence.
    unverified_spikes = 0
    consumed_until = -1
    for start in spike_idx:
        if start <= consumed_until:
            continue
        pre = histograms[start]
        returned = False
        scan_end = min(start + 2 + VERIFY_WINDOW, len(frames))
        hit_clip_end = start + 2 + VERIFY_WINDOW > len(frames)
        for k in range(start + 2, scan_end):
            if _hist_dist(pre, histograms[k]) < HIST_CUT_THRESHOLD:
                returned = True
                consumed_until = k
                break
        if returned:
            transient_spikes += 1
        elif hit_clip_end:
            unverified_spikes += 1
            consumed_until = len(frames)
        else:
            internal_cuts += 1
            consumed_until = scan_end

    # CR-005: mean alone hides burst-type action (a 1s dodge roll in a 4s clip
    # averages down to 'low'). Bursts are a separate measured fact.
    peak = max(diffs)
    burst_detected = peak >= BURST_NOISE_FLOOR and (
        median_diff == 0 or peak / median_diff >= BURST_RATIO_MIN
    )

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
        "transient_spikes": transient_spikes,
        "unverified_spikes": unverified_spikes,
        "burst_detected": burst_detected,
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
    mismatch = bool(args.expect) and report["energy_class"] != args.expect
    if args.expect == "high" and report["burst_detected"]:
        mismatch = False  # burst-type action satisfies an action expectation (CR-005)
    elif args.expect == "low" and report["burst_detected"]:
        mismatch = True  # a burst in a planned-static shot is a mismatch either way
    report["mismatch"] = mismatch
    print(json.dumps(report, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
