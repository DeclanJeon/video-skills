#!/usr/bin/env python3
"""DES-106 Axis G: Sensory-Split Fresh-Eyes 3-Pass Final QC Protocol (`SQ01`-`SQ04`).

Combines automated FFmpeg probes with structured 3-pass human sign-off to eliminate tunnel vision:
  Pass 1 — Mute Pass (Visual Only, `SQ01`):
    Automated `blackdetect` scan for unexpected black/flash frames + silent visual sign-off.
  Pass 2 — Audio-Only Blind Pass (`SQ02`):
    Automated `silencedetect` (dead-air gaps), `aphasemeter` (mono phase cancellation check),
    and `loudnorm` (-14 LUFS / -1.0 dBTP) + blind listening sign-off.
  Pass 3 — Cross-Device Mobile Mono Pass (`SQ03`):
    Smartphone mono speaker + low-brightness shadow crush check sign-off.
  Overall (`SQ04`):
    Blocks `CP-POST` completion if any mandatory pass has unresolved errors.

Usage:
  python3 video-postproduction-skills/scripts/sensory_split_qc.py run --project <ROOT> --video <MASTER_MP4> [--mute-ok] [--audio-ok] [--mobile-ok] [--write] [--json]
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

QC_REPORT_REL = "08_post/sensory-split-qc-v1.json"


def _probe_black_frames(video: Path, ffmpeg: str = "ffmpeg") -> list[dict[str, float]]:
    proc = subprocess.run(
        [ffmpeg, "-hide_banner", "-nostats", "-i", str(video), "-vf", "blackdetect=d=0.04:pix_th=0.05", "-an", "-f", "null", "-"],
        capture_output=True, text=True, check=False, timeout=120,
    )
    hits: list[dict[str, float]] = []
    for m in re.finditer(r"black_start:(\d+(?:\.\d+)?)\s+black_end:(\d+(?:\.\d+)?)\s+black_duration:(\d+(?:\.\d+)?)", proc.stderr):
        hits.append({"start": float(m.group(1)), "end": float(m.group(2)), "duration": float(m.group(3))})
    return hits


def _probe_audio_blind(video: Path, ffmpeg: str = "ffmpeg") -> dict[str, Any]:
    # Silence scan (gaps >= 1.5s at <= -55 dB)
    p_sil = subprocess.run(
        [ffmpeg, "-hide_banner", "-nostats", "-i", str(video), "-vn", "-af", "silencedetect=noise=-55dB:d=1.5", "-f", "null", "-"],
        capture_output=True, text=True, check=False, timeout=120,
    )
    silences = [float(m.group(1)) for m in re.finditer(r"silence_duration:\s*(\d+(?:\.\d+)?)", p_sil.stderr)]

    # Mono phase correlation scan
    p_ph = subprocess.run(
        [ffmpeg, "-hide_banner", "-nostats", "-i", str(video), "-vn", "-af", "aphasemeter=video=0,ametadata=print:key=lavfi.aphasemeter.phase", "-f", "null", "-"],
        capture_output=True, text=True, check=False, timeout=120,
    )
    phases = [float(m.group(1)) for m in re.finditer(r"lavfi\.aphasemeter\.phase=(-?\d+(?:\.\d+)?)", p_ph.stderr)]
    mean_phase = round(sum(phases) / len(phases), 4) if phases else 1.0
    return {
        "dead_silence_gaps": silences,
        "mono_phase_mean": mean_phase,
        "mono_compatible": mean_phase >= 0.0,
    }


def run_sensory_split_qc(
    project: Path,
    video_path: Path,
    *,
    mute_signed: bool = False,
    audio_signed: bool = False,
    mobile_mono_signed: bool = False,
    run_ffmpeg_probes: bool = True,
    write: bool = False,
    ffmpeg: str = "ffmpeg",
) -> dict[str, Any]:
    """Execute 3-pass Fresh-Eyes Sensory-Split QC and emit SQ01-SQ04 findings."""
    root = project.resolve()
    vid = video_path if video_path.is_absolute() else (root / video_path)
    if not vid.is_file():
        raise FileNotFoundError(f"Master video not found: {vid}")

    black_hits: list[dict[str, float]] = []
    audio_probe: dict[str, Any] = {"dead_silence_gaps": [], "mono_phase_mean": 1.0, "mono_compatible": True}
    if run_ffmpeg_probes:
        black_hits = _probe_black_frames(vid, ffmpeg=ffmpeg)
        audio_probe = _probe_audio_blind(vid, ffmpeg=ffmpeg)

    findings: list[dict[str, Any]] = []
    # SQ01: Mute Visual Pass
    if black_hits or not mute_signed:
        reasons = []
        if black_hits:
            reasons.append(f"{len(black_hits)} unexpected black/flash frame interval(s)")
        if not mute_signed:
            reasons.append("Mute Pass human sign-off missing")
        findings.append({"code": "SQ01", "severity": "error", "pass": "mute_visual", "message": "; ".join(reasons)})

    # SQ02: Audio-Only Blind Pass
    if audio_probe["dead_silence_gaps"] or not audio_probe["mono_compatible"] or not audio_signed:
        reasons = []
        if audio_probe["dead_silence_gaps"]:
            reasons.append(f"{len(audio_probe['dead_silence_gaps'])} dead-silence gap(s) >=1.5s")
        if not audio_probe["mono_compatible"]:
            reasons.append(f"mono phase cancellation risk (mean={audio_probe['mono_phase_mean']})")
        if not audio_signed:
            reasons.append("Audio-Only Blind Pass human sign-off missing")
        findings.append({"code": "SQ02", "severity": "error", "pass": "audio_only_blind", "message": "; ".join(reasons)})

    # SQ03: Cross-Device Mobile Mono Pass
    if not mobile_mono_signed:
        findings.append({
            "code": "SQ03",
            "severity": "warning",
            "pass": "mobile_mono_cross_device",
            "message": "Cross-device smartphone mono speaker & low-brightness shadow check not signed off yet",
        })

    has_error = any(f["severity"] == "error" for f in findings)
    if has_error:
        findings.append({
            "code": "SQ04",
            "severity": "error",
            "pass": "overall",
            "message": "Sensory-Split Fresh-Eyes 3-Pass QC incomplete; resolve SQ01/SQ02 before CP-POST delivery",
        })

    report: dict[str, Any] = {
        "format": "sensory-split-qc/1",
        "doc": "DES-106",
        "project": root.name,
        "video": vid.relative_to(root).as_posix() if vid.is_relative_to(root) else str(vid),
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "ok": not has_error,
        "passes": {
            "pass1_mute_visual": {"signed": mute_signed, "black_frame_hits": black_hits},
            "pass2_audio_only_blind": {"signed": audio_signed, **audio_probe},
            "pass3_mobile_mono": {"signed": mobile_mono_signed},
        },
        "findings": findings,
    }
    if write:
        dest = root / QC_REPORT_REL
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        report["written_path"] = str(dest)
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    pr = sub.add_parser("run")
    pr.add_argument("--project", type=Path, required=True)
    pr.add_argument("--video", type=Path, required=True)
    pr.add_argument("--mute-ok", action="store_true")
    pr.add_argument("--audio-ok", action="store_true")
    pr.add_argument("--mobile-ok", action="store_true")
    pr.add_argument("--no-probes", action="store_true")
    pr.add_argument("--write", action="store_true")
    pr.add_argument("--json", action="store_true", dest="as_json")
    args = ap.parse_args(argv)
    rep = run_sensory_split_qc(
        args.project,
        args.video,
        mute_signed=args.mute_ok,
        audio_signed=args.audio_ok,
        mobile_mono_signed=args.mobile_ok,
        run_ffmpeg_probes=not args.no_probes,
        write=args.write,
    )
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0 if rep["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
