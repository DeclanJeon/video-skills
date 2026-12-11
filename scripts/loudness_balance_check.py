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


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dx", type=Path, required=True, help="dialogue stem (DX) — must be a real stem, never a re-split mix")
    ap.add_argument("--mx", type=Path, default=None, help="music stem (MX)")
    ap.add_argument("--mix", type=Path, default=None, help="final mix, for LRA reporting")
    ap.add_argument("--min-dialogue-headroom-lu", type=float, default=6.0,
                    help="engineering default, not a standard (DES-52 §3); a project-specified value wins")
    ap.add_argument("--max-lra-lu", type=float, default=None,
                    help="only judges LRA when a project explicitly sets it; otherwise LRA is report-only")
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

    if args.json or not report["ok"]:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        headroom = report.get("dialogue_headroom_lu")
        head = f", headroom {headroom:.1f} LU" if headroom is not None else ""
        print(f"ok: dx {report['dx']['integrated_lufs']:.1f} LUFS{head}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
