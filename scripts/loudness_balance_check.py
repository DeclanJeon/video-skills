#!/usr/bin/env python3
"""Measure dialogue/music stem balance and loudness range (DES-52).

Integrated-LUFS verification of the final mix cannot catch music burying dialogue —
the mix can hit target while the balance inside it is wrong. When DX/MX stems exist,
measuring them directly is the honest proxy: EBU R128 gating already discards silent
regions, so stem integrated loudness is comparable even when music plays in only part
of the runtime.

Exit codes: 0 pass, 1 balance failure, 3 usage/environment error.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path


def measure(path: Path) -> dict:
    cmd = ["ffmpeg", "-hide_banner", "-nostdin", "-v", "info", "-xerror",
           "-protocol_whitelist", "file,pipe", "-i", str(path), "-map", "0:a:0",
           "-af", "ebur128=peak=true", "-f", "null", "-"]
    try:
        proc = subprocess.run(cmd, capture_output=True, check=True, timeout=300)
    except FileNotFoundError as exc:
        raise SystemExit("error: ffmpeg not on PATH — install it or measure nothing (see references/prerequisites.md)") from exc
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f"error: ffmpeg failed to decode {path}: {exc.stderr.decode(errors='replace')[:300]}") from exc
    summary = proc.stderr.decode(errors="replace").rpartition("Summary:")[2]
    integrated = re.search(r"\bI:\s*(-?\d+(?:\.\d+)?)\s*LUFS", summary)
    lra = re.search(r"\bLRA:\s*(-?\d+(?:\.\d+)?)\s*LU\b", summary)
    peak = re.search(r"\bPeak:\s*(-inf|-?\d+(?:\.\d+)?)\s*dBFS", summary)
    if integrated is None:
        raise SystemExit(f"error: ebur128 summary unavailable for {path} — cannot measure")
    return {"file": str(path),
            "integrated_lufs": float(integrated.group(1)),
            "lra_lu": None if lra is None else float(lra.group(1)),
            "true_peak_dbtp": None if peak is None or peak.group(1) == "-inf" else float(peak.group(1))}


FRAME_S = 0.05
MAX_SPEAKING_SHARE = 0.85       # starting value (hypothesis); found on a real DX+FX stem that read 90% active
PRESETS = Path(__file__).resolve().parents[1] / "references" / "mix-presets.yaml"


def load_preset(name: str, path: Path = PRESETS) -> dict:
    import yaml  # noqa: PLC0415
    presets = yaml.safe_load(path.read_text(encoding="utf-8"))["presets"]
    if name not in presets:
        raise SystemExit(f"error: unknown mix preset {name!r}; known: {sorted(presets)}")
    return presets[name]


def _frame_db(path: Path, sr: int = 16000):
    import numpy as np  # noqa: PLC0415
    cmd = ["ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-i", str(path), "-map", "0:a:0", "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True, timeout=300).stdout
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    n = int(sr * FRAME_S)
    k = len(x) // n
    if k == 0:
        return np.array([])
    rms = np.sqrt((x[: k * n].reshape(k, n) ** 2).mean(axis=1))
    return 20 * np.log10(np.maximum(rms, 1e-9))


def ducking_depth(dx: Path, mx: Path, active_db: float = -45.0, floor_db: float = -60.0) -> dict:
    """MX level while DX is silent minus MX level while DX speaks, in dB (positive = the music steps down under speech).

    Needs real stems. Returns {'depth_db': None, 'reason': ...} when either side has no usable frames (never an invented number).
    """
    import numpy as np  # noqa: PLC0415
    d, m = _frame_db(dx), _frame_db(mx)
    k = min(len(d), len(m))
    if k == 0:
        return {"depth_db": None, "reason": "no audio frames"}
    d, m = d[:k], m[:k]
    speaking, quiet = d > active_db, (d <= active_db) & (m > floor_db)
    if speaking.mean() > MAX_SPEAKING_SHARE:        # a dialogue stem that is "active" nearly all the time holds more than dialogue (DX+FX, room tone): the mask would be meaningless
        return {"depth_db": None, "reason": f"the DX stem is active in {speaking.mean():.0%} of frames (> {MAX_SPEAKING_SHARE:.0%}): it probably holds more than dialogue, so dialogue activity cannot be separated"}
    if speaking.sum() < 4 or quiet.sum() < 4:
        return {"depth_db": None, "reason": f"too few frames to compare (speaking {int(speaking.sum())}, music-only {int(quiet.sum())})"}
    level = lambda sel: float(10 * np.log10(np.mean(10 ** (m[sel] / 10))))      # power mean: loud frames weigh as the ear hears them
    return {"depth_db": round(level(quiet) - level(speaking), 2), "frames": {"speaking": int(speaking.sum()), "music_only": int(quiet.sum())}}


def preset_findings(preset: dict, dx_peak_dbtp: float | None, depth: dict | None) -> list[dict]:
    """MX01 no MX stem (cannot measure), MX02 ducking too shallow, MX03 DX peak outside the preset band. Warnings: a listening check is still required."""
    out: list[dict] = []
    if depth is None:
        return [{"code": "MX01", "severity": "warning", "message": "preset selected but there is no MX stem: ducking depth unmeasured (a finished mix is never split into stems)"}]
    want = preset["duck_depth_db"]
    if depth["depth_db"] is None:
        out.append({"code": "MX01", "severity": "warning", "message": f"ducking depth unmeasured: {depth['reason']}"})
    elif depth["depth_db"] < want["min"]:
        out.append({"code": "MX02", "severity": "warning", "message": f"music steps down {depth['depth_db']:.1f} dB under dialogue, less than the preset's {want['min']} dB (confidence {want['confidence']})"})
    pk = preset["dx_peak_dbfs"]
    if dx_peak_dbtp is None:
        out.append({"code": "MX03", "severity": "info", "message": "DX true peak unavailable: unmeasured"})
    elif abs(dx_peak_dbtp - pk["value"]) > pk["tolerance_db"]:
        out.append({"code": "MX03", "severity": "warning", "message": f"DX true peak {dx_peak_dbtp:.1f} dBTP is outside {pk['value']} +/- {pk['tolerance_db']} dB of the preset (confidence {pk['confidence']})"})
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dx", type=Path, required=True, help="dialogue stem (DX) — must be a real stem, never a re-split mix")
    ap.add_argument("--mx", type=Path, default=None, help="music stem (MX)")
    ap.add_argument("--mix", type=Path, default=None, help="final mix, for LRA reporting")
    ap.add_argument("--min-dialogue-headroom-lu", type=float, default=6.0,
                    help="engineering default, not a standard (DES-52 §3); a project-specified value wins")
    ap.add_argument("--max-lra-lu", type=float, default=None,
                    help="only judges LRA when a project explicitly sets it; otherwise LRA is report-only")
    ap.add_argument("--preset", default=None, help="opt-in mix preset from references/mix-presets.yaml (adds DX peak and ducking depth checks; warnings only)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    for label, path in (("--dx", args.dx), ("--mx", args.mx), ("--mix", args.mix)):
        if path is not None and not path.is_file():
            print(f"error: {label} file not found: {path}", file=sys.stderr)
            return 3

    report: dict = {"ok": True, "failures": [], "dx": measure(args.dx)}
    if args.mx is not None:
        report["mx"] = measure(args.mx)
        headroom = report["dx"]["integrated_lufs"] - report["mx"]["integrated_lufs"]
        report["dialogue_headroom_lu"] = round(headroom, 2)
        if headroom < args.min_dialogue_headroom_lu:
            report["ok"] = False
            report["failures"].append(
                f"music is {headroom:.1f} LU below dialogue, less than the {args.min_dialogue_headroom_lu:.1f} LU headroom — "
                "dialogue will be buried on small speakers")
    else:
        report["dialogue_headroom_lu"] = None
        report["note"] = "no --mx stem given — balance not measured; absence of a failure is not evidence of balance"
    if args.mix is not None:
        report["mix"] = measure(args.mix)
        if args.max_lra_lu is not None and report["mix"]["lra_lu"] is not None and report["mix"]["lra_lu"] > args.max_lra_lu:
            report["ok"] = False
            report["failures"].append(f"mix LRA {report['mix']['lra_lu']:.1f} LU exceeds project ceiling {args.max_lra_lu:.1f} LU")

    if args.preset:
        preset = load_preset(args.preset)
        depth = ducking_depth(args.dx, args.mx, preset["dx_active_threshold_db"]["value"]) if args.mx is not None else None
        report["preset"] = {"name": args.preset, "ducking": depth, "findings": preset_findings(preset, report["dx"]["true_peak_dbtp"], depth)}
    if args.json or not report["ok"]:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        headroom = report.get("dialogue_headroom_lu")
        head = f", headroom {headroom:.1f} LU" if headroom is not None else ""
        print(f"ok: dx {report['dx']['integrated_lufs']:.1f} LUFS{head}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
