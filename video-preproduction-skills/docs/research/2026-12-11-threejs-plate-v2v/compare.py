"""Side-by-side strip comparison: Three.js-plate V2V output vs BoneDry control.

Usage: python3 compare.py <candidate.mp4> <out_prefix>
Samples 6 evenly spaced frames from each, tiles control (top) vs candidate (bottom).
"""
import subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONTROL = HERE.parent / "2026-12-08-b4-motion-transfer" / "results" / "v2v_B4-WALK.mp4"

def strip(video: Path, out: Path, frames: int = 6) -> None:
    dur = float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)]
    ).strip())
    # sample at 8%..92% of duration
    times = [dur * (0.08 + 0.84 * i / (frames - 1)) for i in range(frames)]
    tmp = []
    for i, t in enumerate(times):
        f = out.parent / f"_cmp_{out.stem}_{i}.png"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", str(video),
                        "-frames:v", "1", str(f)], check=True)
        tmp.append(f)
    subprocess.run(["ffmpeg", "-y", "-v", "error"] +
                   [x for f in tmp for x in ("-i", str(f))] +
                   ["-filter_complex", f"concat=n={frames}:v=1:a=0", "-frames:v", "1", str(out)],
                   check=True)
    for f in tmp:
        f.unlink()

def main() -> None:
    cand = Path(sys.argv[1])
    prefix = sys.argv[2] if len(sys.argv) > 2 else "compare"
    strip(CONTROL, HERE / f"{prefix}_control_bonedry.png")
    strip(cand, HERE / f"{prefix}_candidate_threejs.png")
    print(f"wrote {prefix}_control_bonedry.png + {prefix}_candidate_threejs.png")

if __name__ == "__main__":
    main()
