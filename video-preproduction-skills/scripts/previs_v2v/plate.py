"""Plate render wrapper and validation (DES-35 §4 R1-R8, PV03/PV04). External calls via injected runner."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

Runner = Callable[[list], tuple]  # cmd -> (returncode, stdout, stderr)
MIN_W, MIN_H = 1280, 720
ENGINES = ("bonedry", "threejs", "blender")


MIN_CLIP_S = 3.0  # omni-class models accept 3-15 s; shorter plates never passed the host's submit step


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
    """The requested plate renderer is not installed: report BLOCKED, never silently substitute another one."""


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


_PLATEFORGE = Path(__file__).resolve().parents[2] / "vendor" / "bonedry" / "target" / "release" / "plateforge"
_THREEJS = Path(__file__).resolve().parent / "threejs"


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


def find_chrome() -> str | None:
    """Chrome/Chromium for the Three.js renderer: CHROME_BIN first, then PATH (browsers have no vendored build)."""
    if os.environ.get("CHROME_BIN") and Path(os.environ["CHROME_BIN"]).is_file():
        return os.environ["CHROME_BIN"]
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        if shutil.which(name):
            return shutil.which(name)
    return None


def threejs_status() -> dict:
    """What the Three.js engine still needs (used by preflight): node, installed npm deps, a Chrome."""
    return {"node": bool(shutil.which("node")),
            "deps": (_THREEJS / "node_modules" / "three").is_dir() and (_THREEJS / "node_modules" / "puppeteer-core").is_dir(),
            "chrome": bool(find_chrome())}


def find_threejs() -> Path:
    status = threejs_status()
    missing = [k for k, ok in status.items() if not ok]
    if missing:
        hint = {"node": "install Node.js", "deps": f"run `npm ci` in {_THREEJS}", "chrome": "install Chrome/Chromium or set CHROME_BIN"}
        raise PlateRenderUnavailable("threejs plate engine unavailable: " + "; ".join(hint[m] for m in missing))
    return _THREEJS / "render.mjs"


def threejs_provenance() -> str:
    """Pinned three version + hash of the scene/renderer sources (plate provenance, PV03)."""
    pkg = json.loads((_THREEJS / "package.json").read_text(encoding="utf-8"))
    digest = hashlib.sha256()
    for name in ("scene.js", "render.mjs", "render.html"):
        digest.update((_THREEJS / name).read_bytes())
    return f"three@{pkg['dependencies']['three']} src:{digest.hexdigest()[:16]}"


def resolve_engine(engine: str, extras: Path | None = None, *, plateforge_bin: Path | None = None) -> tuple[str, str | None]:
    """Pick the engine to run. `auto` = BoneDry, falling back to Three.js when BoneDry is not installed.

    Returns (engine, fallback_reason). M4 complex motion is BoneDry-only: it is never degraded to the Three.js
    stick mannequin, the cut stays BLOCKED instead (DES-46 §6).
    """
    if engine in ENGINES:
        return engine, None
    if engine != "auto":
        raise ValueError(f"unknown engine {engine!r}")
    if extras and Path(extras).is_file():
        from previs_v2v import extras_schema
        try:
            xdata = json.loads(Path(extras).read_text(encoding="utf-8"))
        except ValueError:
            xdata = {}
        if extras_schema.has_fbx_mocap(xdata) and not shutil.which("blender"):
            raise PlateRenderUnavailable("FBX mocap requires Blender (--plate-engine blender), which is not installed")
        if (extras_schema.has_fbx_mocap(xdata) or bool(xdata.get("glb_assets"))) and shutil.which("blender"):
            return "blender", None
        has_bvh = any(
            isinstance(c, dict) and isinstance(c.get("mocap"), dict) and str(c["mocap"].get("path") or "").lower().endswith(".bvh")
            for c in (xdata.get("mannequins") or {}).values()
        )
        if has_bvh and shutil.which("blender"):
            try:
                find_plateforge(plateforge_bin)
                return "bonedry", None
            except PlateRenderUnavailable:
                return "blender", "bonedry unavailable; routing .bvh mocap to blender"
    try:
        find_plateforge(plateforge_bin)
        return "bonedry", None
    except PlateRenderUnavailable as exc:
        reason = str(exc)
    if extras and Path(extras).is_file():
        from previs_v2v import extras_schema
        data = json.loads(Path(extras).read_text(encoding="utf-8"))
        if any(extras_schema.is_complex_motion(c) for c in (data.get("mannequins") or {}).values()):
            raise PlateRenderUnavailable(f"{reason}; the cut has M4 complex motion, which the threejs fallback cannot render")
    find_threejs()
    return "threejs", reason


def render_plate(spec_path: Path, out_dir: Path, *, shot_id: str, runner: Runner, host: str = "local",
                 engine: str = "bonedry", extras: Path | None = None, plateforge_bin: Path | None = None) -> Path:
    """engine="bonedry" (default, DES-46) or "threejs" (DES-50 fallback + viewer scene). `auto` is resolved
    by the caller through `resolve_engine` so the engine that actually ran can be recorded."""
    if host != "local":
        raise NotImplementedError("remote render is a later task (DES-35 §13: Colab T4 is optional)")
    if engine not in ENGINES:
        raise ValueError(f"unknown engine {engine!r}")
    spec = json.loads(Path(spec_path).read_text(encoding="utf-8"))
    if shot_id not in {s.get("id") for s in spec.get("shots", [])}:
        raise ValueError(f"{shot_id}: not a spec shot")
    out_dir = Path(out_dir)
    frames_dir = out_dir / "previs"  # adapter requires a fresh output folder
    if engine == "blender":
        from previs_v2v import external_3d  # noqa: PLC0415
        xdata: dict | None = None
        if extras and Path(extras).is_file():
            xdata = json.loads(Path(extras).read_text(encoding="utf-8"))
        base_dir = Path(extras).parent if (extras and Path(extras).is_file()) else Path(spec_path).parent
        plate = out_dir / f"plate_{shot_id}.mp4"
        external_3d.render_blender_plate(
            spec_path, shot_id, plate, extras=xdata, base_dir=base_dir, runner=runner,
        )
        return plate
    if engine == "bonedry":
        cmd = [str(find_plateforge(plateforge_bin)), "--spec", str(spec_path), "--shot", shot_id, "--output", str(frames_dir)]
        if extras:
            cmd += ["--extras", str(extras)]
    else:
        from previs_v2v import frame_script
        script_path = out_dir / f"frame-script_{shot_id}.json"
        out_dir.mkdir(parents=True, exist_ok=True)
        try:
            frame_script.write_frame_script(spec_path, shot_id, script_path, extras)
        except frame_script.FrameScriptError as exc:
            raise ValueError(str(exc)) from exc
        cmd = ["node", str(find_threejs()), "--script", str(script_path), "--output", str(frames_dir)]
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
