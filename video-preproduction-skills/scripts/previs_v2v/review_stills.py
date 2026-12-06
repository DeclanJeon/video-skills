"""W8-C: fixed-position review stills from a rendered plate (RAEA-derived).

Cheap visual review gate before the expensive V2V pass: pull evenly-spaced frames
so blocking/camera can be rejected at still cost instead of animation cost.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


def extract_review_stills(plate: Path, out_dir: Path, *, count: int = 6, runner=subprocess.run) -> list[Path]:
    """Extract `count` evenly spaced stills (fixed positions in time) from a plate render."""
    plate = Path(plate)
    if not plate.is_file():
        raise FileNotFoundError(f"plate missing: {plate}")
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    probe = runner(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(plate)],
        capture_output=True, text=True)
    duration = float(json.loads(probe.stdout)["format"]["duration"])
    if count < 2 or duration <= 0:
        raise ValueError("need count>=2 and a positive duration")
    written = []
    for i in range(count):
        # clamp inside the stream: seeking exactly to duration yields no frame
        t = min(duration * i / (count - 1), max(duration - 0.25, 0.0))
        out = out_dir / f"review_{i:02d}_{t:.2f}s.jpg"
        # output-side seek: slower but frame-accurate, and input-side -ss can land past EOF
        runner(["ffmpeg", "-y", "-v", "error", "-i", str(plate), "-ss", f"{t:.3f}",
                "-frames:v", "1", "-q:v", "3", str(out)], capture_output=True, check=True)
        written.append(out)
    return written


def main(argv: list[str] | None = None) -> int:
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plate", type=Path)
    parser.add_argument("out_dir", type=Path)
    parser.add_argument("--count", type=int, default=6)
    args = parser.parse_args(argv)
    stills = extract_review_stills(args.plate, args.out_dir, count=args.count)
    print(json.dumps({"stills": [str(s) for s in stills]}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
