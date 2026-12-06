"""W8-C: audio-first loudness precheck (RAEA-derived).

For sound-led work, render/measure the audio bed BEFORE picture render so loudness
failures cost seconds, not a full render. Measures integrated loudness with ffmpeg
loudnorm (print_format=json) and compares against target.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path


def measure_loudness(audio: Path, *, runner=subprocess.run) -> dict:
    audio = Path(audio)
    if not audio.is_file():
        raise FileNotFoundError(f"audio missing: {audio}")
    proc = runner(["ffmpeg", "-v", "info", "-i", str(audio), "-af", "loudnorm=print_format=json",
                   "-f", "null", "-"], capture_output=True, text=True)
    match = re.search(r"\{[^{}]*input_i[^{}]*\}", proc.stderr, re.DOTALL)
    if not match:
        raise ValueError("loudnorm output not found in ffmpeg stderr")
    return json.loads(match.group(0))


def check(audio: Path, *, target_i: float = -16.0, tolerance: float = 2.0, max_tp: float = -1.5) -> dict:
    stats = measure_loudness(audio)
    integrated = float(stats["input_i"])
    true_peak = float(stats["input_tp"])
    findings = []
    if abs(integrated - target_i) > tolerance:
        findings.append(f"integrated loudness {integrated} LUFS outside target {target_i}±{tolerance}")
    if true_peak > max_tp:
        findings.append(f"true peak {true_peak} dBTP exceeds ceiling {max_tp}")
    return {"input_i": integrated, "input_tp": true_peak, "ok": not findings, "findings": findings}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audio", type=Path)
    parser.add_argument("--target-i", type=float, default=-16.0)
    args = parser.parse_args(argv)
    report = check(args.audio, target_i=args.target_i)
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
