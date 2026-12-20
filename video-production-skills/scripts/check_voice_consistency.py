#!/usr/bin/env python3
"""Acoustic QA5/PG gate: cross-cut F0 voice drift, cut-seam continuity, and no_bare_sine_ost.

Pure numpy/wave DSP + ffmpeg decode (zero paid APIs).
Exit codes:
  0  PASS
  1  FAIL (defects detected)
  2  invalid input
  3  unverified (ffmpeg unavailable for compressed media)
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Any
import wave

import numpy as np


def load_pcm_mono_16k(path: Path, *, start_s: float | None = None, duration_s: float | None = None) -> tuple[np.ndarray, int]:
    """Load audio as float64 mono 16kHz samples in [-1, 1]. Uses wave directly for 16-bit 16kHz mono WAV, else ffmpeg."""
    if path.suffix.lower() == ".wav" and start_s is None and duration_s is None:
        try:
            with wave.open(str(path), "rb") as wf:
                if wf.getnchannels() == 1 and wf.getframerate() == 16000 and wf.getsampwidth() == 2:
                    raw = wf.readframes(wf.getnframes())
                    samples = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
                    return samples, 16000
        except wave.Error:
            pass

    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise FileNotFoundError("ffmpeg_not_found")
    cmd = [ffmpeg, "-v", "error", "-y"]
    if start_s is not None:
        cmd.extend(["-ss", f"{start_s:.4f}"])
    cmd.extend(["-i", str(path)])
    if duration_s is not None:
        cmd.extend(["-t", f"{duration_s:.4f}"])
    cmd.extend(["-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"])
    proc = subprocess.run(cmd, capture_output=True, timeout=120)
    if proc.returncode != 0:
        raise ValueError(f"ffmpeg decode failed for {path}: {proc.stderr.decode('utf-8', errors='replace')[:200]}")
    samples = np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float64) / 32768.0
    return samples, 16000


def estimate_voiced_f0_hz(samples: np.ndarray, sr: int = 16000, fmin: float = 75.0, fmax: float = 420.0) -> list[float]:
    """Estimate frame-level fundamental frequency (Hz) via autocorrelation with octave-doubling guard."""
    frame_len = int(0.040 * sr)
    hop_len = int(0.010 * sr)
    if len(samples) < frame_len:
        return []

    overall_rms = float(np.sqrt(np.mean(samples ** 2)))
    if overall_rms < 1e-4:
        return []
    rms_gate = max(1e-4, overall_rms * 0.2)
    min_lag = max(1, int(sr / fmax))
    max_lag = min(frame_len // 2, int(sr / fmin))

    f0s: list[float] = []
    for start in range(0, len(samples) - frame_len + 1, hop_len):
        frame = samples[start:start + frame_len]
        frame = frame - np.mean(frame)
        rms = float(np.sqrt(np.mean(frame ** 2)))
        if rms < rms_gate:
            continue
        energy = float(np.dot(frame, frame))
        if energy <= 1e-9:
            continue
        corr = np.correlate(frame, frame, mode="full")[frame_len - 1:]
        ac = corr[min_lag:max_lag + 1] / energy
        if len(ac) < 3:
            continue
        max_val = float(np.max(ac))
        if max_val < 0.45:
            continue
        # Prefer the shortest lag (true fundamental, avoiding 2x/3x subharmonic multiples) among strong local peaks
        threshold = max(0.45, max_val * 0.85)
        chosen_idx: int | None = None
        for idx in range(1, len(ac) - 1):
            if ac[idx] >= threshold and ac[idx] >= ac[idx - 1] and ac[idx] >= ac[idx + 1]:
                chosen_idx = idx
                break
        if chosen_idx is None:
            chosen_idx = int(np.argmax(ac))
        lag = min_lag + chosen_idx
        f0s.append(float(sr / lag))
    return f0s


def _ledger_take_map(ledger_path: Path | None) -> dict[str, str]:
    if ledger_path is None or not ledger_path.is_file():
        return {}
    try:
        data = json.loads(ledger_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    prod = data.get("production") if isinstance(data, dict) else None
    if not isinstance(prod, dict):
        prod = data if isinstance(data, dict) else {}
    out: dict[str, str] = {}
    # Canonical production.models.State schema: selections[*].take + batch.clips[*].shots
    batch = prod.get("batch") if isinstance(prod.get("batch"), dict) else {}
    clip_shots: dict[str, list[str]] = {}
    for clip in batch.get("clips") or []:
        if not isinstance(clip, dict):
            continue
        cid = str(clip.get("id") or "").strip()
        if cid:
            clip_shots[cid] = [str(s).strip() for s in (clip.get("shots") or []) if str(s).strip()]
    for sel in prod.get("selections") or []:
        if not isinstance(sel, dict) or not sel.get("valid", True):
            continue
        rev = sel.get("review") if isinstance(sel.get("review"), dict) else {}
        if rev.get("verdict") not in ("accepted", "conditional"):
            continue
        take = sel.get("take") if isinstance(sel.get("take"), dict) else {}
        cid = str(take.get("clip_id") or "").strip()
        asset = take.get("asset") if isinstance(take.get("asset"), dict) else {}
        path_val = str(asset.get("path") or take.get("id") or "").strip()
        if cid and path_val:
            out[cid] = path_val
            for shot_id in clip_shots.get(cid, ()):
                out.setdefault(shot_id, path_val)
    # Legacy fallback keys
    for take in prod.get("takes") or []:
        if not isinstance(take, dict):
            continue
        clip_id = str(take.get("clip_id") or "").strip()
        asset = take.get("asset") if isinstance(take.get("asset"), dict) else {}
        path_val = str(asset.get("path") or take.get("path") or take.get("id") or "").strip()
        if clip_id and path_val:
            out.setdefault(clip_id, path_val)
    for clip in prod.get("clips") or []:
        if not isinstance(clip, dict):
            continue
        clip_id = str(clip.get("id") or "").strip()
        acc = str(clip.get("accepted_take_id") or clip.get("adopted_take") or "").strip()
        if clip_id and acc:
            out.setdefault(clip_id, acc)
    return out


def build_manifest_from_board(
    board_csv: Path,
    takes_dir: Path,
    ledger_path: Path | None = None,
) -> dict[str, Any]:
    """Build a single-speaker voice manifest from 04_board/index.csv and 07_takes/ (+ optional production-ledger.json)."""
    if not takes_dir.is_dir():
        raise ValueError(f"takes directory not found: {takes_dir}")
    media_by_stem: dict[str, Path] = {}
    for p in sorted(takes_dir.rglob("*")):
        if p.is_file() and p.suffix.lower() in {".mp4", ".mov", ".mkv", ".wav", ".mp3"}:
            media_by_stem.setdefault(p.stem, p)
            media_by_stem.setdefault(p.name, p)

    if ledger_path is None:
        candidate = board_csv.parent.parent / "production-ledger.json"
        if candidate.is_file():
            ledger_path = candidate
    ledger_takes = _ledger_take_map(ledger_path)

    with board_csv.open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))

    speakers: dict[str, list[dict[str, str]]] = defaultdict(list)
    skipped_multi: list[str] = []
    missing_takes: list[str] = []

    for row in rows:
        cut = (row.get("cut") or "").strip()
        dialogue = (row.get("dialogue") or "").strip()
        if not dialogue or dialogue.startswith("none"):
            continue
        onscreen = set(re.findall(r"CHR-[0-9]+|NAR", row.get("speakers_onscreen") or ""))
        offscreen = set(re.findall(r"CHR-[0-9]+|NAR", row.get("speakers_offscreen") or ""))
        spks = sorted(onscreen | offscreen)
        if len(spks) > 1:
            skipped_multi.append(cut)
            continue
        if len(spks) == 0:
            continue
        take_ref = (row.get("adopted_take") or "").strip().split("@")[0]
        if not take_ref:
            gen_id = (row.get("gen") or row.get("gen_id") or row.get("clip_id") or "").strip().split("@")[0]
            take_ref = (ledger_takes.get(cut) or (ledger_takes.get(gen_id) if gen_id else "") or "").split("@")[0]
        take_path = media_by_stem.get(take_ref) or media_by_stem.get(Path(take_ref).stem if take_ref else "")
        if take_path is None and take_ref:
            candidate_p = Path(take_ref)
            if not candidate_p.is_absolute():
                candidate_p = board_csv.parent.parent / take_ref
            if candidate_p.is_file():
                take_path = candidate_p
        if take_path is None:
            missing_takes.append(f"{cut}:{take_ref or 'unset'}")
            continue
        speakers[spks[0]].append({"cut_id": cut, "take_path": str(take_path)})

    return {
        "speakers": {spk: {"takes": items} for spk, items in sorted(speakers.items())},
        "skipped_multi_speaker_cuts": skipped_multi,
        "missing_takes": missing_takes,
    }


def check_voice_manifest(manifest: dict[str, Any], *, default_max_drift_hz: float = 25.0) -> dict[str, Any]:
    """Check cross-cut F0 median stability for each speaker in manifest."""
    speakers_report: dict[str, Any] = {}
    defects: list[dict[str, Any]] = []

    for speaker_id, spec in (manifest.get("speakers") or {}).items():
        takes = spec.get("takes") if isinstance(spec, dict) else spec
        expected_band = spec.get("expected_band_hz") if isinstance(spec, dict) else None
        max_drift = float(spec.get("max_drift_hz", default_max_drift_hz)) if isinstance(spec, dict) else default_max_drift_hz

        medians: list[float] = []
        take_details: list[dict[str, Any]] = []
        for item in takes or []:
            take_path = Path(item["take_path"])
            start_s = item.get("start_s")
            end_s = item.get("end_s")
            dur_s = (float(end_s) - float(start_s)) if (start_s is not None and end_s is not None) else None
            samples, sr = load_pcm_mono_16k(take_path, start_s=start_s, duration_s=dur_s)
            f0s = estimate_voiced_f0_hz(samples, sr=sr)
            med = float(np.median(f0s)) if f0s else None
            take_details.append({
                "cut_id": item.get("cut_id") or take_path.name,
                "voiced_frames": len(f0s),
                "f0_median_hz": round(med, 2) if med is not None else None,
            })
            if med is not None:
                medians.append(med)
                if expected_band and len(expected_band) == 2:
                    lo, hi = float(expected_band[0]), float(expected_band[1])
                    if not (lo <= med <= hi):
                        defects.append({
                            "defect": "voice_drift",
                            "speaker_id": speaker_id,
                            "cut_id": item.get("cut_id") or take_path.name,
                            "reason": f"F0 median {med:.1f}Hz outside expected band [{lo}, {hi}]Hz",
                        })

        f0_range = round(max(medians) - min(medians), 2) if len(medians) >= 2 else 0.0
        if len(medians) >= 2 and f0_range > max_drift:
            defects.append({
                "defect": "voice_drift",
                "speaker_id": speaker_id,
                "reason": f"cross-cut F0 range {f0_range:.1f}Hz > max {max_drift:.1f}Hz",
            })

        speakers_report[speaker_id] = {
            "cuts_measured": len(medians),
            "f0_min_hz": round(min(medians), 2) if medians else None,
            "f0_max_hz": round(max(medians), 2) if medians else None,
            "f0_range_hz": f0_range,
            "takes": take_details,
        }

    missing_takes = list(manifest.get("missing_takes") or [])
    total_measured = sum(int(r.get("cuts_measured") or 0) for r in speakers_report.values())
    max_measured = max((int(r.get("cuts_measured") or 0) for r in speakers_report.values()), default=0)
    if missing_takes and (total_measured == 0 or max_measured < 2):
        verdict = "UNVERIFIED"
        defects.append({
            "defect": "unverified_dialogue_takes",
            "reason": f"{total_measured} dialogue cuts measured (<2 comparable); missing takes: {', '.join(missing_takes[:10])}",
        })
    else:
        verdict = "PASS" if not defects else "FAIL"

    return {
        "verdict": verdict,
        "max_drift_hz": default_max_drift_hz,
        "skipped_multi_speaker_cuts": manifest.get("skipped_multi_speaker_cuts", []),
        "missing_takes": missing_takes,
        "speakers": speakers_report,
        "defects": defects,
    }


def _rms_dbfs(segment: np.ndarray) -> float:
    if len(segment) == 0:
        return -90.0
    rms = float(np.sqrt(np.mean(segment ** 2)))
    if rms <= 1e-9:
        return -90.0
    return 20.0 * math.log10(rms)


def check_cut_seam_continuity(
    media_path: Path,
    boundaries_s: list[float],
    *,
    dip_db: float = 6.0,
    max_dip_ratio: float = 0.10,
) -> dict[str, Any]:
    """Detect >6dB audio dips across active cut boundaries (room-tone pumping)."""
    samples, sr = load_pcm_mono_16k(media_path)
    total_s = len(samples) / sr
    checked: list[dict[str, Any]] = []
    dips: list[dict[str, Any]] = []

    for t in boundaries_s:
        if t <= 0.15 or t >= total_s - 0.15:
            continue
        left = samples[int((t - 0.12) * sr):int((t - 0.04) * sr)]
        seam = samples[int((t - 0.035) * sr):int((t + 0.035) * sr)]
        right = samples[int((t + 0.04) * sr):int((t + 0.12) * sr)]
        left_db = _rms_dbfs(left)
        seam_db = _rms_dbfs(seam)
        right_db = _rms_dbfs(right)
        flank_avg = (left_db + right_db) / 2.0
        drop = flank_avg - seam_db
        both_active = left_db > -45.0 and right_db > -45.0
        is_dip = both_active and drop >= dip_db
        entry = {
            "t_s": round(t, 3),
            "flank_dbfs": round(flank_avg, 2),
            "seam_dbfs": round(seam_db, 2),
            "drop_db": round(drop, 2),
            "dip": is_dip,
        }
        checked.append(entry)
        if is_dip:
            dips.append(entry)

    dip_ratio = (len(dips) / len(checked)) if checked else 0.0
    passed = dip_ratio <= max_dip_ratio
    return {
        "verdict": "PASS" if passed else "FAIL",
        "checked_boundaries": len(checked),
        "dip_count": len(dips),
        "dip_ratio": round(dip_ratio, 4),
        "max_dip_ratio": max_dip_ratio,
        "dips": dips,
        "defects": [] if passed else [{
            "defect": "cut_seam_pumping",
            "reason": f"{len(dips)}/{len(checked)} ({dip_ratio*100:.1f}%) boundaries dip >= {dip_db}dB (> {max_dip_ratio*100:.0f}%)",
        }],
    }


def check_ost_spectral_richness(ost_path: Path, *, max_top4_ratio: float = 0.85) -> dict[str, Any]:
    """Reject bare procedural sine-wave/drone OSTs whose energy is locked in narrow sinusoidal peaks."""
    samples, sr = load_pcm_mono_16k(ost_path)
    nz = np.flatnonzero(np.abs(samples) > 1e-4)
    if len(nz) < 2048:
        raise ValueError(f"OST audio is silent: {ost_path}")
    active = samples[int(nz[0]):int(nz[-1]) + 1]
    if len(active) > sr * 60:
        active = active[:sr * 60]
    window = np.hanning(len(active))
    spectrum = np.abs(np.fft.rfft(active * window)) ** 2
    freqs = np.fft.rfftfreq(len(active), 1.0 / sr)
    valid = freqs >= 20.0
    spec_v = spectrum[valid]
    freqs_v = freqs[valid]
    total_energy = float(np.sum(spec_v))
    if total_energy <= 1e-12:
        raise ValueError(f"OST audio is silent: {ost_path}")

    work = spec_v.copy()
    hz_per_bin = float(freqs_v[1] - freqs_v[0]) if len(freqs_v) > 1 else 1.0
    half_bins = max(3, int(round(3.0 / hz_per_bin)))
    peak_energies: list[float] = []
    for _ in range(8):
        idx = int(np.argmax(work))
        lo = max(0, idx - half_bins)
        hi = min(len(work), idx + half_bins + 1)
        peak_energies.append(float(np.sum(work[lo:hi])))
        work[lo:hi] = 0.0

    top4_ratio = sum(peak_energies[:4]) / total_energy
    top8_ratio = sum(peak_energies[:8]) / total_energy
    low_mid_mask = (freqs_v >= 120.0) & (freqs_v <= 500.0)
    low_mid_ratio = float(np.sum(spec_v[low_mid_mask])) / total_energy

    is_bare_sine = top4_ratio >= max_top4_ratio or (low_mid_ratio < 0.05 and top8_ratio >= 0.70)
    return {
        "verdict": "PASS" if not is_bare_sine else "FAIL",
        "top4_peak_energy_ratio": round(top4_ratio, 4),
        "top8_peak_energy_ratio": round(top8_ratio, 4),
        "max_top4_ratio": max_top4_ratio,
        "low_mid_120_500_ratio": round(low_mid_ratio, 4),
        "defects": [] if not is_bare_sine else [{
            "defect": "bare_sine_ost",
            "reason": (
                f"top-4={top4_ratio*100:.1f}%, top-8={top8_ratio*100:.1f}%, "
                f"120-500Hz={low_mid_ratio*100:.2f}%: bare procedural sine/sub-bass drone prohibited"
            ),
        }],
    }


def _boundaries_from_board(board_csv: Path) -> list[float]:
    with board_csv.open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    boundaries: list[float] = []
    for prev_row, next_row in zip(rows, rows[1:]):
        if (prev_row.get("cut_audio_path") or "").strip() == "silent":
            continue
        if (next_row.get("cut_audio_path") or "").strip() == "silent":
            continue
        try:
            boundaries.append(float(prev_row["t_end"]))
        except (KeyError, TypeError, ValueError):
            continue
    return boundaries


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, help="JSON manifest of per-speaker takes for F0 drift check")
    parser.add_argument("--takes-dir", type=Path, help="Takes directory to auto-build voice manifest with --board")
    parser.add_argument("--max-drift-hz", type=float, default=25.0)
    parser.add_argument("--media", type=Path, help="Combined master/rough-cut MP4/WAV for cut-seam continuity check")
    parser.add_argument("--cuts", help="Comma-separated boundary timestamps in seconds")
    parser.add_argument("--board", type=Path, help="04_board/index.csv to derive cuts or auto-build voice manifest")
    parser.add_argument("--ledger", type=Path, help="Optional production-ledger.json fallback when adopted_take is blank")
    parser.add_argument("--max-dip-ratio", type=float, default=0.10)
    parser.add_argument("--ost", type=Path, help="MUS stem WAV/MP3 for no_bare_sine_ost spectral check")
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args(argv)

    if not any((args.manifest, args.takes_dir, args.media, args.ost)):
        print(json.dumps({"error": "provide at least one of --manifest, --takes-dir, --media, or --ost"}), file=sys.stderr)
        return 2

    results: dict[str, Any] = {}
    all_defects: list[dict[str, Any]] = []
    try:
        if args.manifest:
            manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
            res = check_voice_manifest(manifest, default_max_drift_hz=args.max_drift_hz)
            results["voice_f0_drift"] = res
            all_defects.extend(res["defects"])
        elif args.takes_dir:
            if not args.board:
                raise ValueError("--takes-dir requires --board <04_board/index.csv>")
            manifest = build_manifest_from_board(args.board, args.takes_dir, ledger_path=args.ledger)
            res = check_voice_manifest(manifest, default_max_drift_hz=args.max_drift_hz)
            results["voice_f0_drift"] = res
            all_defects.extend(res["defects"])
        if args.media:
            if args.cuts:
                boundaries = [float(x.strip()) for x in args.cuts.split(",") if x.strip()]
            elif args.board:
                boundaries = _boundaries_from_board(args.board)
            else:
                raise ValueError("--media requires --cuts or --board")
            res = check_cut_seam_continuity(args.media, boundaries, max_dip_ratio=args.max_dip_ratio)
            results["cut_seam_continuity"] = res
            all_defects.extend(res["defects"])
        if args.ost:
            res = check_ost_spectral_richness(args.ost)
            results["ost_spectral_richness"] = res
            all_defects.extend(res["defects"])
    except FileNotFoundError as exc:
        if "ffmpeg" in str(exc).lower():
            print(json.dumps({"verdict": "UNVERIFIED", "error": str(exc)}), file=sys.stderr)
            return 3
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2

    if all_defects:
        verdict = "FAIL"
    elif any(isinstance(v, dict) and v.get("verdict") == "UNVERIFIED" for v in results.values()):
        verdict = "UNVERIFIED"
    else:
        verdict = "PASS"
    payload = {
        "verdict": verdict,
        "defects": all_defects,
        "checks": results,
    }
    if args.as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"Voice & Audio Consistency Check: {payload['verdict']}")
        for d in all_defects:
            print(f"  DEFECT [{d.get('defect')}]: {d.get('reason')}")
    if verdict == "PASS":
        return 0
    return 3 if verdict == "UNVERIFIED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
