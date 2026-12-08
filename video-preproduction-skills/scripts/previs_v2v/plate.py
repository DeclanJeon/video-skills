"""Plate render wrapper and validation (DES-35 §4 R1-R8, PV03/PV04). External calls via injected runner."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

Runner = Callable[[list], tuple]  # cmd -> (returncode, stdout, stderr)
MIN_W, MIN_H = 1280, 720
_DEFAULT_ADAPTER = (Path("~/.local/share/contents-production-skills/blender-previsualization/scripts/build_previs.py"))


MIN_CLIP_S = 3.0  # omni models accept 3-15 s (gflow models); shorter plates never passed Flow's submit step


def plan_segments(total_frames: int, fps: int, *, max_s: float, min_s: float = MIN_CLIP_S) -> list[tuple[int, int]]:
    """Split a cut into the fewest equal-length clips of at most `max_s` seconds (frame ranges, end exclusive).

    The remainder is spread over the first clips so no clip is left too short; raises when even one clip
    would be shorter than `min_s`. Boundary state between clips is carried by DES-10 continuity, not here.
    """
    if total_frames <= 0 or fps <= 0:
        raise ValueError("total_frames and fps must be positive")
    count = -(-total_frames // int(max_s * fps))
    base, extra = divmod(total_frames, count)
    ranges, start = [], 0
    for i in range(count):
        size = base + (1 if i < extra else 0)
        ranges.append((start, start + size))
        start += size
    if min(b - a for a, b in ranges) < min_s * fps:
        raise ValueError(f"cut is {total_frames / fps:.1f}s; each clip needs at least {min_s}s")
    return ranges


class PlateRenderUnavailable(RuntimeError):
    """Blender adapter not found: report BLOCKED, never substitute another renderer."""


class PlateRenderError(RuntimeError):
    pass


@dataclass(frozen=True)
class PlateSpec:
    fps: int
    frames: int
    width: int
    height: int
    has_audio: bool = False


def probe_video(path: Path, *, runner: Runner) -> PlateSpec:
    cmd = ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,r_frame_rate,nb_frames",
           "-of", "json", str(path)]
    rc, out, err = runner(cmd)
    if rc != 0:
        raise PlateRenderError(f"ffprobe failed: {err.strip()[:200]}")
    streams = json.loads(out).get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    if video is None:
        raise PlateRenderError("no video stream")
    num, _, den = str(video.get("r_frame_rate", "0/1")).partition("/")
    fps = round(int(num) / int(den or 1))
    nb = video.get("nb_frames", "0")
    return PlateSpec(fps=fps, frames=int(nb) if str(nb).isdigit() else 0, width=int(video["width"]),
                     height=int(video["height"]), has_audio=any(s.get("codec_type") == "audio" for s in streams))


def check_plate(path: Path, target: PlateSpec, *, max_clip_s: float, runner: Runner) -> list[dict]:
    actual = probe_video(path, runner=runner)
    found: list[dict] = []

    def add(code: str, message: str) -> None:
        found.append({"code": code, "message": message})

    if actual.fps != target.fps or actual.width * target.height != actual.height * target.width:
        add("PLT01", f"fps/aspect mismatch: {actual.fps}fps {actual.width}x{actual.height} vs "
                     f"{target.fps}fps {target.width}x{target.height}")
    if actual.fps and actual.frames / actual.fps > max_clip_s:
        add("PLT02", f"clip {actual.frames / actual.fps:.1f}s exceeds model max {max_clip_s}s; split the cut")
    if max(actual.width, actual.height) < MIN_W or min(actual.width, actual.height) < MIN_H:
        add("PLT03", f"resolution {actual.width}x{actual.height} below {MIN_W}x{MIN_H}")
    if actual.has_audio:
        add("PLT04", "plate must have no audio stream")
    return found


def _find_adapter(adapter: Path | None) -> Path:
    candidates = [adapter] if adapter else []
    if os.environ.get("BLENDER_PREVIS_SCRIPT"):
        candidates.append(Path(os.environ["BLENDER_PREVIS_SCRIPT"]))
    candidates.append(_DEFAULT_ADAPTER.expanduser())
    for cand in candidates:
        if cand and Path(cand).is_file():
            return Path(cand)
    raise PlateRenderUnavailable("blender-previsualization adapter build_previs.py not found "
                                 "(set BLENDER_PREVIS_SCRIPT)")


_WORKBENCH = Path(__file__).resolve().parent / "assets" / "workbench_plate.py"
_PLATEFORGE = Path(__file__).resolve().parents[2] / "vendor" / "bonedry" / "target" / "release" / "plateforge"


def find_plateforge(binary: Path | None = None) -> Path:
    """plateforge binary resolution (DES-46 PL01): vendored build output or PLATEFORGE_BIN, never a PATH lookup."""
    candidates = [binary] if binary else []
    if os.environ.get("PLATEFORGE_BIN"):
        candidates.append(Path(os.environ["PLATEFORGE_BIN"]))
    candidates.append(_PLATEFORGE)
    for cand in candidates:
        if cand and Path(cand).is_file():
            return Path(cand)
    raise PlateRenderUnavailable("plateforge binary not found; build it with scripts/previs_v2v/build_plateforge.sh "
                                 "(vendored bonedry, pinned commit — see vendor/bonedry/VENDORED.md)")


def render_plate(spec_path: Path, out_dir: Path, *, shot_id: str, runner: Runner, host: str = "local",
                 adapter: Path | None = None, engine: str = "bonedry", extras: Path | None = None,
                 plateforge_bin: Path | None = None) -> Path:
    """engine="bonedry" (default, DES-46) or "workbench"/"adapter" (Blender paths, kept as fallback/comparison)."""
    if host != "local":
        raise NotImplementedError("remote render is a later task (DES-35 §13: Colab T4 is optional)")
    if engine not in ("bonedry", "workbench", "adapter"):
        raise ValueError(f"unknown engine {engine!r}")
    spec = json.loads(Path(spec_path).read_text(encoding="utf-8"))
    if shot_id not in {s.get("id") for s in spec.get("shots", [])}:
        raise ValueError(f"{shot_id}: not a spec shot")
    out_dir = Path(out_dir)
    frames_dir = out_dir / "previs"  # adapter requires a fresh output folder
    if engine == "bonedry":
        cmd = [str(find_plateforge(plateforge_bin)), "--spec", str(spec_path), "--shot", shot_id, "--output", str(frames_dir)]
        if extras:
            cmd += ["--extras", str(extras)]
    elif engine == "workbench":
        cmd = ["blender", "--background", "--factory-startup", "--python-exit-code", "1", "--python", str(_WORKBENCH), "--",
               "--spec", str(spec_path), "--shot", shot_id, "--output", str(frames_dir)]
        if extras:
            cmd += ["--extras", str(extras)]
    else:
        cmd = ["blender", "--background", "--factory-startup", "--python-exit-code", "1", "--python", str(_find_adapter(adapter)), "--",
               "--spec", str(spec_path), "--output", str(frames_dir), "--mode", "sequence"]
    rc, _, err = runner(cmd)
    if rc != 0:
        raise PlateRenderError(f"{engine} render failed: {err.strip()[-300:]}")
    plate = out_dir / f"plate_{shot_id}.mp4"
    rc, _, err = runner(["ffmpeg", "-y", "-framerate", str(spec["fps"]), "-i",
                         str(frames_dir / shot_id / "frame_%06d.png"), "-an", "-c:v", "libx264",
                         "-pix_fmt", "yuv420p", str(plate)])
    if rc != 0:
        raise PlateRenderError(f"ffmpeg failed: {err.strip()[-300:]}")
    return plate
