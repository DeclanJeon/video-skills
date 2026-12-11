#!/usr/bin/env python3
"""Measure how far edit cuts deviate from the beat grid of the confirmed music (DES-51).

The grid (bpm/offset) is measured from the actual music file — never the requested
MPR tempo, since generators do not honor it (DES-38 §2). Estimation uses spectral-flux
onset autocorrelation; when confidence is low the tool stops instead of guessing, and
a human-confirmed bpm/offset must be passed explicitly.

Exit codes: 0 pass, 1 off-grid failure, 2 estimation/low-confidence stop, 3 usage/environment error.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

SR = 22050
FRAME = 1024
HOP = 512
FPS = SR / HOP  # frames per second of the onset envelope (~43.07)


def decode_mono(path: Path) -> np.ndarray:
    cmd = ["ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-xerror",
           "-protocol_whitelist", "file,pipe", "-i", str(path),
           "-map", "0:a:0", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]
    try:
        proc = subprocess.run(cmd, capture_output=True, check=True, timeout=300)
    except FileNotFoundError as exc:
        raise SystemExit("error: ffmpeg not on PATH — install it or measure nothing (see references/prerequisites.md)") from exc
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f"error: ffmpeg failed to decode {path}: {exc.stderr.decode(errors='replace')[:300]}") from exc
    samples = np.frombuffer(proc.stdout, dtype=np.float32)
    if samples.size < SR:
        raise SystemExit("error: decoded audio is shorter than one second — no beat grid can be measured")
    return samples


def onset_envelope(samples: np.ndarray) -> np.ndarray:
    n_frames = 1 + max(0, (samples.size - FRAME) // HOP)
    if n_frames < 8:
        raise SystemExit("error: audio too short for onset analysis")
    idx = np.arange(FRAME)[None, :] + HOP * np.arange(n_frames)[:, None]
    frames = samples[idx] * np.hanning(FRAME)[None, :]
    mags = np.abs(np.fft.rfft(frames, axis=1))
    logmags = np.log1p(1e4 * mags)
    flux = np.maximum(np.diff(logmags, axis=0), 0.0).sum(axis=1)
    flux = flux - flux.mean()
    return flux


ENV_SHIFT_FRAMES = (FRAME / 2.0 + HOP / 2.0) / HOP  # flux[i]'s effective centre, in envelope frames


def _env_index(time_s: float) -> float:
    return time_s * FPS - ENV_SHIFT_FRAMES


def _comb_score(env: np.ndarray, bpm: float, phase_s: float) -> tuple[float, int]:
    """Mean rectified onset energy per beat when a grid of `bpm` at `phase_s` is laid over
    the file. Fractional positions are interpolated, so non-integer-frame periods score
    correctly (autocorrelation lag space cannot). Per-beat normalization keeps dense
    high-bpm grids from scoring noise higher just by sampling more positions."""
    beat_len = 60.0 / bpm
    dur_s = env.size / FPS
    n_beats = int((dur_s - phase_s) / beat_len)
    if n_beats < 4:
        return 0.0, 0
    positions = phase_s + beat_len * np.arange(n_beats)
    vals = np.interp(np.array([_env_index(t) for t in positions]), np.arange(env.size), env)
    return float(vals.sum()), n_beats


def estimate_bpm(flux: np.ndarray, lo: float = 60.0, hi: float = 200.0) -> tuple[float, float]:
    """Comb-filterbank tempo scan. Returns (bpm, confidence 0..1).

    Confidence is the share of total rectified onset energy that the best grid captures:
    percussive periodic music concentrates energy on its grid, noise spreads it everywhere.
    Total capture (not per-beat mean) is what separates the true tempo from its octave-down —
    a half-tempo grid only captures every other onset. Ties resolve toward the faster grid:
    a too-dense grid only weakens validation (false passes), a too-sparse one false-fails
    legitimate on-beat cuts (DES-51 §6)."""
    env = np.maximum(flux, 0.0)
    total = float(env.sum())
    if total <= 0.0:
        return 0.0, 0.0
    phases = 16

    def capture(bpm: float) -> float:
        beat_len = 60.0 / bpm
        score = max((_comb_score(env, bpm, beat_len * k / phases) for k in range(phases)),
                    key=lambda sc: sc[0], default=(0.0, 0))
        return score[0]

    scores = {}
    for bpm in np.arange(lo, hi + 0.25, 0.5):
        scores[float(bpm)] = capture(float(bpm))
    best_score = max(scores.values())
    if best_score <= 0.0:
        return 0.0, 0.0
    tied = [b for b, sc in scores.items() if sc >= 0.98 * best_score]
    best_bpm = max(tied)  # fastest of the near-best (see docstring)
    for bpm in np.arange(max(lo, best_bpm - 0.5), min(hi, best_bpm + 0.5) + 0.05, 0.1):
        sc = capture(round(float(bpm), 2))
        if sc > best_score:
            best_bpm, best_score = round(float(bpm), 2), sc
    confidence = min(1.0, best_score / total)
    return best_bpm, max(0.0, confidence)


def estimate_offset(flux: np.ndarray, bpm: float) -> float:
    """Fine phase sweep at the chosen tempo, fractional interpolation like the comb scan."""
    env = np.maximum(flux, 0.0)
    beat_len = 60.0 / bpm
    steps = 128
    best_off, best_score = 0.0, -1.0
    for k in range(steps):
        off = beat_len * k / steps
        score, n_beats = _comb_score(env, bpm, off)
        if n_beats >= 4 and score > best_score:
            best_score, best_off = score, off
    return best_off


def measure_cuts(cuts_s: list[float], bpm: float, offset_s: float) -> list[dict]:
    beat_len = 60.0 / bpm
    rows = []
    for cut in cuts_s:
        n = round((cut - offset_s) / beat_len)
        nearest = offset_s + n * beat_len
        rows.append({"cut_s": round(cut, 4), "nearest_beat_s": round(nearest, 4),
                     "beat": int(n), "deviation_ms": round((cut - nearest) * 1000.0, 1)})
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--music", required=True, type=Path, help="confirmed music file (music-only stem, not a mix)")
    ap.add_argument("--cuts", required=True, type=Path, help="JSON array of cut transition times in seconds (exclude t=0)")
    ap.add_argument("--bpm", type=float, default=None, help="human-confirmed bpm; bypasses estimation")
    ap.add_argument("--offset-s", type=float, default=None, help="human-confirmed grid offset in seconds")
    ap.add_argument("--tolerance-ms", type=float, default=80.0)
    ap.add_argument("--min-on-grid", type=float, default=0.7)
    ap.add_argument("--max-consecutive-off", type=int, default=2)
    ap.add_argument("--min-confidence", type=float, default=0.5)
    ap.add_argument("--json", action="store_true", help="print the full measurement JSON to stdout")
    args = ap.parse_args(argv)

    if not args.music.is_file():
        print(f"error: music file not found: {args.music}", file=sys.stderr)
        return 3
    try:
        cuts = json.loads(args.cuts.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: cuts JSON unreadable: {exc}", file=sys.stderr)
        return 3
    if not isinstance(cuts, list) or not all(isinstance(c, (int, float)) for c in cuts):
        print("error: cuts must be a JSON array of numbers (seconds)", file=sys.stderr)
        return 3
    if not cuts:
        print("error: cuts array is empty — nothing to measure", file=sys.stderr)
        return 3
    if len(cuts) != len(set(cuts)) or cuts != sorted(cuts):
        print("error: cuts must be strictly ascending without duplicates", file=sys.stderr)
        return 3

    samples = decode_mono(args.music)
    flux = onset_envelope(samples)

    estimated = None
    bpm, offset = args.bpm, args.offset_s
    if bpm is None:
        bpm, confidence = estimate_bpm(flux)
        estimated = {"bpm": round(bpm, 2), "confidence": round(confidence, 3)}
        if confidence < args.min_confidence:
            report = {"ok": False, "reason": "low_confidence",
                      "estimated": estimated,
                      "detail": "beat estimation confidence below threshold — confirm bpm/offset by ear and pass --bpm/--offset-s"}
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return 2
    else:
        confidence = None
    if bpm <= 0:
        print("error: bpm must be positive", file=sys.stderr)
        return 3
    if offset is None:
        offset = estimate_offset(flux, bpm)

    rows = measure_cuts([float(c) for c in cuts], bpm, offset)
    tol = args.tolerance_ms
    for row in rows:
        row["on_grid"] = abs(row["deviation_ms"]) <= tol
    on = sum(1 for r in rows if r["on_grid"])
    ratio = on / len(rows)
    worst_streak = cur = 0
    for r in rows:
        cur = 0 if r["on_grid"] else cur + 1
        worst_streak = max(worst_streak, cur)
    failures = []
    if ratio < args.min_on_grid:
        failures.append(f"on-grid ratio {ratio:.2f} < {args.min_on_grid}")
    if worst_streak > args.max_consecutive_off:
        failures.append(f"consecutive off-grid cuts {worst_streak} > {args.max_consecutive_off}")
    report = {"ok": not failures, "bpm": round(bpm, 3), "offset_s": round(offset, 4),
              "tolerance_ms": tol, "on_grid_ratio": round(ratio, 3),
              "max_consecutive_off_grid": worst_streak, "estimated": estimated,
              "grid_source": "measured" if args.bpm is None else "human_confirmed",
              "cuts": rows, "failures": failures}
    if args.json or failures:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"ok: {on}/{len(rows)} cuts on grid (bpm {bpm:.1f}, offset {offset:.3f}s, tolerance ±{tol:.0f}ms)")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
