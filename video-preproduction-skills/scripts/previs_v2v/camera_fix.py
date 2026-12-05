"""Add the missing camera push-in in post (DES-39 §9.4).

A real run showed that V2V reproduces the camera move only loosely (2-22% growth where the spec
asked 30%, varying run to run) and that prompt wording, a larger stated move or 3D references did
not fix it. So the amount of movement is measured from the delivered clip and the shortfall is
added as a progressive zoom in post, where it is exact and free.

Read-only measurement, deterministic planning, and an explicit ffmpeg command. Never spends
credits and never writes the ledger.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Callable

PlanName = "camera_fix.json"
INLIER_MIN = 0.6
DEFAULT_MAX_SCALE = 1.6
Runner = Callable[[list], tuple]


def _json(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _growth(logscale_total: float) -> float:
    """Frame-to-frame similarity scales accumulate as logs; exp(total) is the picture's growth."""
    return math.exp(logscale_total) - 1.0


def required_scale(*, target_growth: float, measured_growth: float) -> float:
    """Post scale needed so the final growth reaches the target. Never below 1: a zoom-out would
    reveal the frame edge (the delivered clip is already cropped to the plate's framing)."""
    if measured_growth >= target_growth:
        return 1.0
    return (1.0 + target_growth) / (1.0 + measured_growth)


def plan_fix(*, target_growth: float, measured_growth: float | None, max_scale: float = DEFAULT_MAX_SCALE,
             confidence: str = "ok", source: str = "auto") -> dict:
    """`source="user"` means the operator measured the clip; the automatic ORB scale is advisory only
    (on moving-subject cuts it measured -19% to +89% for the same kind of clip)."""
    if measured_growth is None:
        return {"target_growth": target_growth, "measured_growth": None, "needed": None, "scale": 1.0,
                "clamped": False, "skipped": "no_measurement", "measurement": source}
    if source == "user" and measured_growth < 0:
        return {"target_growth": target_growth, "measured_growth": measured_growth, "needed": None, "scale": 1.0,
                "clamped": False, "skipped": "invalid_measurement", "measurement": source}
    needed = required_scale(target_growth=target_growth, measured_growth=measured_growth)
    if confidence != "ok" and source != "user":
        return {"target_growth": target_growth, "measured_growth": measured_growth, "needed": needed, "scale": 1.0,
                "clamped": False, "skipped": "low_confidence", "measurement": source}
    clamped = needed > max_scale
    scale = min(needed, max_scale)
    out = {"target_growth": round(target_growth, 4), "measured_growth": round(measured_growth, 4),
           "needed": round(needed, 4), "scale": round(scale, 4), "clamped": clamped, "skipped": None,
           "measurement": source}
    if measured_growth < target_growth:
        out["camera_instability"] = "growth_shortfall"
    if clamped:
        out["note"] = f"the clip fell short by more than max_scale={max_scale} allows; quality loss would outweigh the gain"
    return out


def measure(cut_dir: Path, *, shot_id: str | None = None) -> dict:
    """Measure the push-in/zoom growth of the plate and of the delivered clip (scale channel only)."""
    from previs_v2v import camera_match  # noqa: PLC0415

    cut_dir = Path(cut_dir)
    cut = cut_dir.name
    plate = next(iter(sorted(cut_dir.glob("plate_*.mp4"))), None)
    clip = cut_dir / f"v2v_{cut}.mp4"
    if plate is None or not clip.is_file():
        raise FileNotFoundError("plate or v2v clip is missing")
    a = camera_match.camera_trajectory(plate)
    b = camera_match.camera_trajectory(clip)
    plate_growth = _growth(a["logscale"][-1]) if a["logscale"] else 0.0
    clip_growth = _growth(b["logscale"][-1]) if b["logscale"] else 0.0
    inliers = (a.get("inlier_mean") or 0.0, b.get("inlier_mean") or 0.0)
    confidence = "ok" if min(inliers) >= INLIER_MIN and clip_growth >= 0.0 else "low"
    reason = None
    if confidence == "low":
        reason = "weak feature tracking" if min(inliers) < INLIER_MIN else "the clip does not push in"
    return {"plate_growth": round(plate_growth, 4), "clip_growth": round(clip_growth, 4),
            "inlier_mean": {"plate": round(inliers[0], 3), "clip": round(inliers[1], 3)},
            "confidence": confidence, "confidence_reason": reason}


def build_filter(*, scale: float, frames: int, width: int, height: int, fps: int) -> str:
    """Progressive centre zoom from 1.0 to `scale` over the clip.

    `scale(...)` oversamples first so `zoompan`'s integer cropping does not shimmer; `zoompan`
    keeps the output size fixed (a per-frame `scale` cannot change size); the last `scale`
    returns to the delivery size.
    """
    last = max(frames - 1, 1)
    return (
        f"scale={2 * width}:{2 * height}:flags=lanczos,"
        f"zoompan=z=1+({scale:.6f}-1)*on/{last}:x=iw/2-(iw/zoom)/2:y=ih/2-(ih/zoom)/2:d=1:s={width}x{height}:fps={fps},"
        f"scale={width}:{height}:flags=lanczos"
    )


def build_command(src: Path, out: Path, *, scale: float, frames: int, width: int, height: int, fps: int) -> list | None:
    """ffmpeg argv (no shell). None when there is nothing to do. Audio is dropped: post owns sound."""
    if abs(scale - 1.0) < 1e-6:
        return None
    return ["ffmpeg", "-y", "-i", str(src), "-vf", build_filter(scale=scale, frames=frames, width=width, height=height, fps=fps),
            "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(out)]


def target_growth_from_spec(shot: dict) -> float | None:
    """The spec's own push-in/zoom size as a growth fraction (dolly distance ratio, zoom lens ratio)."""
    from previs_v2v import bundle  # noqa: PLC0415

    mag = bundle.classify_motion(shot, None, fps=shot.get("fps") or 24).get("magnitude")
    if not mag or mag.get("kind") not in ("dolly", "zoom"):
        return None
    return mag["scale_pct"] / 100.0


def apply_fix(cut_dir: Path, plan: dict, *, run: Runner, frames: int, width: int, height: int, fps: int) -> Path | None:
    cut = Path(cut_dir).name
    src = Path(cut_dir) / f"v2v_{cut}.mp4"
    out = Path(cut_dir) / f"v2v_{cut}.fixed.mp4"
    cmd = build_command(src, out, scale=plan["scale"], frames=frames, width=width, height=height, fps=fps)
    if cmd is None:
        return None
    rc, _, err = run(cmd)
    if rc != 0:
        raise RuntimeError(f"ffmpeg post zoom failed: {err.strip()[-200:]}")
    return out


def main(argv: list[str] | None = None) -> int:
    import argparse  # noqa: PLC0415
    import sys  # noqa: PLC0415

    here = str(Path(__file__).resolve().parents[1])
    if here not in sys.path:
        sys.path.insert(0, here)
    ap = argparse.ArgumentParser(description="Measure the camera move of a delivered clip and plan a post zoom fix (DES-39 §9.4). Read-only unless --apply.")
    ap.add_argument("--cut-dir", type=Path, required=True, help="<project>/04_board/previs/<cut>")
    ap.add_argument("--target-growth", type=float, help="default: computed from the cut's camera spec")
    ap.add_argument("--max-scale", type=float, default=DEFAULT_MAX_SCALE)
    ap.add_argument("--measured-growth", type=float,
                    help="your own measurement of the clip's growth (fraction, e.g. 0.09). Use it when the automatic "
                         "feature-tracking value is not trustworthy, which is the case on cuts with a moving subject")
    ap.add_argument("--apply", action="store_true", help="render v2v_<cut>.fixed.mp4 with ffmpeg")
    ap.add_argument("--frames", type=int, default=0)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    cd = a.cut_dir
    target = a.target_growth
    if target is None:
        header = cd.parents[1] / "index-header.json"
        rows = {}
        try:
            import csv  # noqa: PLC0415
            with (cd.parents[1] / "index.csv").open(encoding="utf-8") as f:
                rows = {r["cut"]: r for r in csv.DictReader(f)}
        except OSError:
            rows = {}
        ref = (rows.get(cd.name, {}).get("previs_ref") or "").strip()
        spec = _json(cd.parent / "specs" / f"{ref}.json") if ref else None
        shot = next((s for s in (spec or {}).get("shots", []) if s.get("id") == cd.name), None)
        if shot is None or "fps" not in (spec or {}):
            print("no camera spec for this cut: pass --target-growth", file=sys.stderr)
            return 2
        target = target_growth_from_spec(shot)
        if target is None:
            print("this cut's camera move is not a push-in or zoom: nothing to fix", file=sys.stderr)
            return 2
    m = measure(cd)
    explicit = a.measured_growth is not None
    plan = {**m, **plan_fix(target_growth=target, measured_growth=a.measured_growth if explicit else m["clip_growth"],
                            max_scale=a.max_scale, confidence=m["confidence"],
                            source="user" if explicit else "auto")}
    plan["source"] = f"v2v_{cd.name}.mp4"
    if a.apply and plan["scale"] > 1.0:
        import subprocess  # noqa: PLC0415

        from previs_v2v.plate import probe_video  # noqa: PLC0415

        def run(cmd: list) -> tuple:
            done = subprocess.run(cmd, capture_output=True, text=True, shell=False)
            return done.returncode, done.stdout, done.stderr

        meta = _json(cd / "plate_meta.json")
        probed = probe_video(cd / f"v2v_{cd.name}.mp4", runner=run)
        out = apply_fix(cd, plan, run=run, frames=a.frames or int(meta.get("frames") or probed.frames),
                        width=probed.width, height=probed.height, fps=probed.fps)
        plan["fixed"] = out.name if out else None
    (cd / PlanName).write_text(json.dumps(plan, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(plan, ensure_ascii=False, indent=1) if a.json else
          f"measured {plan['measured_growth']:+.1%} of {plan['target_growth']:+.1%} -> post scale {plan['scale']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
