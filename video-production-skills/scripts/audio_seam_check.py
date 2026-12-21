#!/usr/bin/env python3
"""Cut-seam spectral continuity and sustained-drone check for a combined master or mix.

Why: `check_voice_consistency.py --media` only sees level dips at a seam. Clips generated per cut
with native audio carry different ambience beds (and, observed, a sustained ~110 Hz drone) that jump
in timbre at every join without a level dip. This check compares the band profile on both sides of
each seam and looks for a sustained narrowband tone inside each cut.

Grade: `warn` (DES-28 section 2). The default verdict is PASS or WARN; `--strict` turns WARN into
exit 1. A pass does not replace listening. Thresholds are hypotheses calibrated on ONE 15 s project
(see docs/superpowers/specs/2026-12-06-native-audio-continuity-cue-coverage-design.md).

Exit codes: 0 PASS/WARN/UNJUDGED, 1 WARN with --strict, 2 invalid input, 3 unverified (ffmpeg needed but missing).
A seam is judged only when both sides are active; a bed-to-silence cut is listed as `silence_edge` and is NOT judged.
A run where no seam could be judged reports UNJUDGED, never PASS. A boundary far past the media end (more than
OUT_OF_RANGE_SLACK_S) means the board and the media are probably not the same cut list: it is listed in
`out_of_range_s` and the verdict is WARN, not PASS.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys
from typing import Any
import wave

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_voice_consistency import _boundaries_from_board, load_pcm_mono_16k  # noqa: E402

SR = 16000
BANDS_HZ = ((0, 150), (150, 500), (500, 1500), (1500, 3000), (3000, 6000), (6000, 8000))
ACTIVE_DBFS = -45.0
SEAM_SIDE_S = 0.45  # each side of the seam
SEAM_GUARD_S = 0.05
DEFAULT_BAND_DISTANCE_DB = 6.0   # hypothesis: mean |dB-shape difference| across six bands
DEFAULT_LEVEL_STEP_DB = 6.0      # same figure the existing seam dip check uses
DEFAULT_TRANSIENT_SPIKE_RATIO = 8.0
TRANSIENT_WINDOW_S = 0.02
DRONE_WINDOW_S = 1.0
DRONE_HOP_S = 0.5
DRONE_BAND_HZ = (60.0, 400.0)
DRONE_PEAK_HALF_WIDTH_HZ = 3.0
# Calibrated on wolf-knight-romance-15s: seven native clips carried a 107-120 Hz drone in 70-100% of 1 s windows
# (peak share 0.08-0.24); speech vowels reach share 0.3-0.6 but their F0 wanders more than +-8 Hz and rarely lasts 3.5 s;
# a 55-60 Hz heartbeat SFX lasts about 2 s.
DEFAULT_DRONE_SHARE = 0.08       # share of total power inside +-3 Hz of the peak
DRONE_FREQ_TOLERANCE_HZ = 8.0    # distance from the run median
DRONE_MIN_WINDOWS = 6            # about 3.5 s with a 1 s window and 0.5 s hop


def _rms_dbfs(x: np.ndarray) -> float:
    if len(x) == 0:
        return -90.0
    rms = float(np.sqrt(np.mean(x ** 2)))
    return -90.0 if rms <= 1e-9 else 20.0 * math.log10(rms)


def _power(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    n = len(x)
    spec = np.abs(np.fft.rfft(x * np.hanning(n))) ** 2
    return np.fft.rfftfreq(n, 1.0 / SR), spec


BED_FRAME_S = 0.05
BED_PERCENTILE = 20.0  # the quiet floor under events: transient SFX or a voice start do not move it


def _bed_profile(x: np.ndarray) -> tuple[np.ndarray, float]:
    """Band profile (dB) and level of the 'bed': a low percentile of per-frame band energies on one side of a seam."""
    frame = int(BED_FRAME_S * SR)
    hop = frame // 2
    rows, levels = [], []
    for start in range(0, max(len(x) - frame + 1, 1), hop):
        chunk = x[start:start + frame]
        if len(chunk) < frame // 2:
            continue
        freqs, spec = _power(chunk)
        rows.append([10.0 * math.log10(float(spec[(freqs >= lo) & (freqs < hi)].sum()) + 1e-12) for lo, hi in BANDS_HZ])
        levels.append(_rms_dbfs(chunk))
    if not rows:
        return np.zeros(len(BANDS_HZ)), -90.0
    return np.percentile(np.array(rows), BED_PERCENTILE, axis=0), float(np.percentile(levels, BED_PERCENTILE))


EVENT_TOLERANCE_S = 0.35  # a planned cue (SFX/voice) starting or ending this close to a seam explains a timbre change there
OUT_OF_RANGE_SLACK_S = 0.5  # a boundary this far past the media end is not a last-cut edge: the board and the media do not match


def check_seams(media: Path, boundaries_s: list[float], *, band_distance_db: float = DEFAULT_BAND_DISTANCE_DB,
                level_step_db: float = DEFAULT_LEVEL_STEP_DB, events_s: list[float] | None = None) -> dict[str, Any]:
    samples, _ = load_pcm_mono_16k(Path(media))
    total = len(samples) / SR
    seams: list[dict[str, Any]] = []
    unjudged: list[dict[str, Any]] = []
    out_of_range: list[float] = []
    reach = SEAM_SIDE_S + SEAM_GUARD_S
    for t in boundaries_s:
        if t > total + OUT_OF_RANGE_SLACK_S or t < 0:
            # A boundary far past the end means the board and the media are not the same cut list. Silently
            # dropping it let a mismatched pair report PASS, so it is listed and it warns.
            out_of_range.append(round(float(t), 3))
            unjudged.append({"t_s": round(float(t), 3), "reason": "beyond_media_end"})
            continue
        if t - reach < 0 or t + reach > total:
            unjudged.append({"t_s": round(float(t), 3), "reason": "no_left_side" if t - reach < 0 else "no_right_side"})
            continue
        left = samples[int((t - SEAM_GUARD_S - SEAM_SIDE_S) * SR):int((t - SEAM_GUARD_S) * SR)]
        right = samples[int((t + SEAM_GUARD_S) * SR):int((t + SEAM_GUARD_S + SEAM_SIDE_S) * SR)]
        left_db, right_db = _rms_dbfs(left), _rms_dbfs(right)
        judged = left_db > ACTIVE_DBFS and right_db > ACTIVE_DBFS
        entry: dict[str, Any] = {"t_s": round(float(t), 3), "left_dbfs": round(left_db, 1), "right_dbfs": round(right_db, 1), "judged": judged}
        if judged:
            (lp, ll), (rp, rl) = _bed_profile(left), _bed_profile(right)
            shape_l, shape_r = lp - lp.mean(), rp - rp.mean()
            distance = float(np.mean(np.abs(shape_l - shape_r)))
            step = abs(ll - rl)
            raw_jump = bool(distance >= band_distance_db or step >= level_step_db)
            excused = bool(raw_jump and events_s and any(abs(t - e) <= EVENT_TOLERANCE_S for e in events_s))
            # Click/pop transient check across [t - 20ms, t + 20ms] (not masked by SEAM_GUARD_S)
            w_samples = int(TRANSIENT_WINDOW_S * SR)
            c_idx = int(t * SR)
            seam_win = samples[max(0, c_idx - w_samples):min(len(samples), c_idx + w_samples)]
            transient_ratio = 0.0
            click_detected = False
            if len(seam_win) >= 8:
                diffs = np.abs(np.diff(seam_win))
                med = float(np.median(diffs)) + 1e-6
                transient_ratio = float(np.max(diffs) / med)
                click_detected = bool(transient_ratio >= DEFAULT_TRANSIENT_SPIKE_RATIO and float(np.max(diffs)) > 0.05)
            entry.update(band_distance=round(distance, 2), level_step=round(step, 2),
                         transient_ratio=round(transient_ratio, 2), click_detected=click_detected,
                         # Flag clicks even under planned events for human listening review without breaking cue-excuse contract.
                         click_under_planned_event=bool(click_detected and excused),
                         jump=(raw_jump or click_detected) and not excused,
                         excused_by_planned_event=excused)
        else:
            entry.update(band_distance=None, level_step=None, jump=False, excused_by_planned_event=False)
        seams.append(entry)
    jumps = [s for s in seams if s["jump"]]
    for sm in seams:
        sm["silence_edge"] = bool(not sm["judged"] and (sm["left_dbfs"] > ACTIVE_DBFS) != (sm["right_dbfs"] > ACTIVE_DBFS))
    judged = sum(1 for s in seams if s["judged"])
    verdict = "WARN" if (jumps or out_of_range) else ("UNJUDGED" if (boundaries_s and judged == 0) else "PASS")
    return {"seams": seams, "boundaries_given": len(boundaries_s), "judged": judged, "jump_count": len(jumps),
            "out_of_range_s": out_of_range, "unjudged_boundaries": unjudged, "mix_duration_s": round(total, 2),
            "silence_edges": [s["t_s"] for s in seams if s["silence_edge"]],
            "verdict": verdict,
            "thresholds": {"band_distance_db": band_distance_db, "level_step_db": level_step_db, "basis": f"p{BED_PERCENTILE:.0f} of {BED_FRAME_S*1000:.0f} ms frames per side"}}


def find_drones(media: Path, *, min_share: float = DEFAULT_DRONE_SHARE) -> list[dict[str, Any]]:
    """Sustained narrowband tones. The file is analysed as one continuous signal (cut boundaries do not matter:
    a drone keeps going across cuts, and most cuts are shorter than the 3.5 s a drone needs to be told from speech or SFX)."""
    samples, _ = load_pcm_mono_16k(Path(media))
    found: list[dict[str, Any]] = []
    win, hop = int(DRONE_WINDOW_S * SR), int(DRONE_HOP_S * SR)
    run: list[tuple[float, float, float]] = []  # (t, freq, share)

    def flush() -> None:
        if len(run) >= DRONE_MIN_WINDOWS:
            found.append({"start_s": round(run[0][0], 2), "duration_s": round(run[-1][0] - run[0][0] + DRONE_WINDOW_S, 2),
                          "freq_hz": round(float(np.median([r[1] for r in run])), 1),
                          "share": round(float(np.mean([r[2] for r in run])), 3)})

    for start in range(0, max(len(samples) - win + 1, 0), hop):
        chunk = samples[start:start + win]
        t = start / SR
        if _rms_dbfs(chunk) <= ACTIVE_DBFS:
            flush(); run = []; continue
        freqs, spec = _power(chunk)
        band = (freqs >= DRONE_BAND_HZ[0]) & (freqs <= DRONE_BAND_HZ[1])
        peak = float(freqs[band][int(np.argmax(spec[band]))])
        share = float(spec[np.abs(freqs - peak) <= DRONE_PEAK_HALF_WIDTH_HZ].sum() / (spec.sum() + 1e-12))
        hit = share >= min_share
        if hit and (not run or abs(peak - float(np.median([r[1] for r in run]))) <= DRONE_FREQ_TOLERANCE_HZ):
            run.append((t, peak, share))
        else:
            flush(); run = [(t, peak, share)] if hit else []
    flush()
    return found


def run(media: Path, boundaries_s: list[float], *, strict: bool = False, band_distance_db: float = DEFAULT_BAND_DISTANCE_DB,
        level_step_db: float = DEFAULT_LEVEL_STEP_DB, drone_share: float = DEFAULT_DRONE_SHARE,
        events_s: list[float] | None = None) -> dict[str, Any]:
    seams = check_seams(media, boundaries_s, band_distance_db=band_distance_db, level_step_db=level_step_db, events_s=events_s)
    drones = find_drones(media, min_share=drone_share)
    warn = bool(seams["jump_count"] or drones)
    verdict = "WARN" if warn else seams["verdict"]
    failed_seams = int(seams["jump_count"]) + len(drones) + (1 if seams.get("out_of_range_s") else 0)
    return {**seams, "drone_suspects": drones, "failed_seams": failed_seams, "verdict": verdict, "strict": strict,
            "grade": "warn", "note": "WARN is a listening prompt, not a proof; PASS does not replace listening."}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--media", type=Path, required=True, help="combined master or mix (wav/mp4)")
    p.add_argument("--cuts", help="comma-separated boundary timestamps in seconds")
    p.add_argument("--board", type=Path, help="04_board/index.csv to derive cut boundaries")
    p.add_argument("--events", help="comma-separated planned cue start/end times (s); a timbre change within 0.35 s of one is reported as excused, not as a jump")
    p.add_argument("--placement", type=Path, help="cue-placement.json: every placed_at start/end is used as a planned event")
    p.add_argument("--strict", action="store_true", help="exit 1 on WARN")
    p.add_argument("--band-distance-db", type=float, default=DEFAULT_BAND_DISTANCE_DB)
    p.add_argument("--level-step-db", type=float, default=DEFAULT_LEVEL_STEP_DB)
    p.add_argument("--drone-share", type=float, default=DEFAULT_DRONE_SHARE)
    p.add_argument("--json", action="store_true", dest="as_json")
    args = p.parse_args(argv)
    try:
        if args.cuts:
            cuts = [float(x) for x in args.cuts.split(",") if x.strip()]
        elif args.board:
            cuts = _boundaries_from_board(args.board)
        else:
            cuts = []
        events: list[float] = [float(x) for x in args.events.split(",") if x.strip()] if args.events else []
        if args.placement:
            for entry in json.loads(args.placement.read_text(encoding="utf-8")).values():
                if isinstance(entry, dict) and isinstance(entry.get("placed_at"), list):
                    placed = entry["placed_at"]
                    for span in (placed if placed and isinstance(placed[0], list) else [placed]):
                        events.extend(float(v) for v in span[:2])
        result = run(args.media, cuts, strict=args.strict, events_s=events or None, band_distance_db=args.band_distance_db,
                     level_step_db=args.level_step_db, drone_share=args.drone_share)
    except FileNotFoundError as error:
        if "ffmpeg" in str(error):
            print(f"unverified: {error}", file=sys.stderr)
            return 3
        print(f"error: {error}", file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError, TypeError, AttributeError, EOFError, wave.Error) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    if args.as_json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"verdict: {result['verdict']} (grade warn) boundaries {result['boundaries_given']}, judged {result['judged']}, jumps {result['jump_count']}, drone suspects {len(result['drone_suspects'])}")
        if result.get("out_of_range_s"):
            print(f"  out of range: {result['out_of_range_s']} lies past the media end ({result.get('mix_duration_s', 'n/a')}s)"
                  " - the board and the media may not be the same cut list")
        if result["silence_edges"]:
            print(f"  not judged (one side silent): {result['silence_edges']} - a bed-to-silence cut is not covered by this check")
        for s in result["seams"]:
            if s.get("excused_by_planned_event"):
                print(f"  seam {s['t_s']}s changed (band_distance {s['band_distance']} dB) but a planned cue starts or ends there: excused")
            if s["jump"]:
                print(f"  seam {s['t_s']}s band_distance {s['band_distance']} dB, level_step {s['level_step']} dB")
        for d in result["drone_suspects"]:
            print(f"  drone ~{d['freq_hz']} Hz for {d['duration_s']} s from {d['start_s']}s (share {d['share']})")
        print(f"  {result['note']}")
    return 1 if (args.strict and result["verdict"] == "WARN") else 0


if __name__ == "__main__":
    raise SystemExit(main())
