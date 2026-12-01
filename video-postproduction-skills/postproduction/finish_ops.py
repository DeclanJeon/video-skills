"""Finishing operations that actually apply color/audio/encode work and leave hash-and-measurement evidence.

Evidence here is execution/technical fact for PG3/PG5; it never substitutes for PG4/PG6 viewing/listening.
"""
from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import re
import struct
import subprocess

from typing import Annotated, Self

from pydantic import Field, TypeAdapter, model_validator

from postproduction.common import ClockRate, Digest, Frozen, Nonempty
from postproduction.edit_models import DeliveryProfile as EditProfile
from postproduction.errors import ContractError
from postproduction.loudness_models import LoudnessPolicy


class OpResult(Frozen):
    """One executed operation: exact input/output bytes, command snapshot, measured values."""

    op: Nonempty
    input_sha256: Digest
    output_sha256: Digest
    command: tuple[str, ...]
    measurements: dict[str, float]


@dataclass(frozen=True, slots=True)
class DeliveryProfile:
    """Encoding defaults; None means unverified and is never judged as PASS."""

    id: str
    width: int | None
    height: int | None
    video_codec: str
    crf: int | None
    preset: str | None
    pix_fmt: str
    audio_codec: str
    audio_bitrate: str | None
    sample_rate: int
    target_lufs: float | None
    true_peak: float | None
    faststart: bool
    keyframe_seconds: float | None = None
    max_bitrate_kbps: int | None = None


def _vertical(pid: str, keyframe_seconds: float | None = None) -> DeliveryProfile:
    return DeliveryProfile(pid, 1080, 1920, "libx264", 18, "slow", "yuv420p", "aac", "192k",
                           48000, -14.0, -1.0, True, keyframe_seconds)


PROFILES: dict[str, DeliveryProfile] = {
    "youtube_1080p": DeliveryProfile("youtube_1080p", 1920, 1080, "libx264", 18, "slow", "yuv420p",
                                     "aac", "192k", 48000, -14.0, -1.0, True, 0.5),
    # YouTube upload guidance: closed GOP, GOP of half the frame rate (= 0.5 s), 2 B-frames, no required bitrate cap.
    "shorts_vertical": _vertical("shorts_vertical", 0.5),
    "reels_vertical": _vertical("reels_vertical"),
    "tiktok_vertical": _vertical("tiktok_vertical"),
    "master_prores": DeliveryProfile("master_prores", None, None, "prores_ks", None, None, "yuv422p10le",
                                     "pcm_s24le", None, 48000, None, None, False),
}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _run(command: list[str]) -> subprocess.CompletedProcess[str]:
    try:
        done = subprocess.run(command, capture_output=True, text=True, check=False, timeout=3600)  # noqa: S603
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ContractError("process", f"{command[0]} could not run: {exc}") from exc
    if done.returncode != 0:
        raise ContractError("process", f"{command[0]} failed ({done.returncode}): {done.stderr[-400:]}")
    return done


def _require_file(path: Path) -> None:
    if not path.is_file():
        raise ContractError("input", f"missing input file: {path}")


def _loudnorm_json(stderr: str) -> dict[str, str]:
    blocks: list[str] = re.findall(r"\{[^{}]*\}", stderr, flags=re.DOTALL)
    if not blocks:
        raise ContractError("measure", "loudnorm printed no measurement")
    return TypeAdapter(dict[str, str]).validate_json(blocks[-1])


def _measure(src: Path, ffmpeg: str, target: float, peak: float, lra: float) -> dict[str, str]:
    cmd = [ffmpeg, "-hide_banner", "-nostats", "-i", str(src), "-af",
           f"loudnorm=I={target}:TP={peak}:LRA={lra}:print_format=json", "-f", "null", "-"]
    return _loudnorm_json(_run(cmd).stderr)


def normalize_loudness(src: Path, dst: Path, *, target_lufs: float = -14.0, true_peak: float = -1.0,
                       lra: float = 11.0, ffmpeg: str = "ffmpeg") -> OpResult:
    """Two-pass loudnorm (measure, then apply linearly) and re-measure the written output."""
    _require_file(src)
    first = _measure(src, ffmpeg, target_lufs, true_peak, lra)
    af = (f"loudnorm=I={target_lufs}:TP={true_peak}:LRA={lra}:linear=true"
          f":measured_I={first['input_i']}:measured_TP={first['input_tp']}"
          f":measured_LRA={first['input_lra']}:measured_thresh={first['input_thresh']}"
          f":offset={first['target_offset']}")
    cmd = [ffmpeg, "-hide_banner", "-nostats", "-y", "-i", str(src), "-af", af, "-ar", "48000", str(dst)]
    _ = _run(cmd)
    after = _measure(dst, ffmpeg, target_lufs, true_peak, lra)
    return OpResult(
        op="normalize_loudness", input_sha256=sha256_file(src), output_sha256=sha256_file(dst),
        command=tuple(cmd),
        measurements={"input_i": float(first["input_i"]), "input_tp": float(first["input_tp"]),
                      "output_i": float(after["input_i"]), "output_tp": float(after["input_tp"]),
                      "target_i": target_lufs, "target_tp": true_peak},
    )


def _result(op: str, src: Path, dst: Path, cmd: list[str], measurements: dict[str, float]) -> OpResult:
    return OpResult(op=op, input_sha256=sha256_file(src), output_sha256=sha256_file(dst),
                    command=tuple(cmd), measurements=measurements)


def _probe_size(path: Path, ffprobe: str = "ffprobe") -> tuple[float, float]:
    out = _run([ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries",
                "stream=width,height", "-of", "csv=p=0", str(path)]).stdout.strip()
    w, h = out.split(",")
    return float(w), float(h)


def _duration(path: Path, ffprobe: str = "ffprobe") -> float:
    return float(_run([ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                       str(path)]).stdout.strip())


def measure_keyframes(path: Path, *, ffprobe: str = "ffprobe") -> float:
    """Largest gap in seconds between consecutive video keyframes, counting the tail up to the file end."""
    times = sorted(float(t) for t in _run([ffprobe, "-v", "error", "-select_streams", "v:0", "-skip_frame", "nokey",
                                           "-show_entries", "frame=pts_time", "-of", "csv=p=0",
                                           str(path)]).stdout.replace(",", " ").split() if t != "N/A")
    if not times:
        raise ContractError("measure", "no video keyframes found")
    edges = [*times, _duration(path, ffprobe)]
    return max(b - a for a, b in zip(edges, edges[1:], strict=False))


def measure_video_kbps(path: Path, *, ffprobe: str = "ffprobe") -> float:
    """Average video bitrate from actual packet sizes; informational, never a pass/fail by itself."""
    sizes = _run([ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=size",
                  "-of", "csv=p=0", str(path)]).stdout.replace(",", " ").split()
    return sum(int(n) for n in sizes) * 8 / _duration(path, ffprobe) / 1000


def verify_keyframes(result: OpResult, limit_seconds: float, *, frame_tolerance: float = 1 / 24) -> None:
    """Fail when the measured max keyframe gap exceeds the limit (plus one frame of rounding)."""
    gap = result.measurements.get("max_keyframe_interval")
    if gap is None:
        raise ContractError("keyframes", "keyframe interval not measured (unverified, not a pass)")
    if gap > limit_seconds + frame_tolerance:
        raise ContractError("keyframes", f"max keyframe gap {gap:.3f}s exceeds {limit_seconds}s")


def apply_lut(src: Path, lut: Path, dst: Path, *, ffmpeg: str = "ffmpeg") -> OpResult:
    """Apply a .cube/.3dl LUT with tetrahedral interpolation to ProRes 422 HQ or the dst container codec."""
    _require_file(src)
    _require_file(lut)
    if ":" in lut.name or "'" in lut.name or "," in lut.name:
        raise ContractError("input", "LUT filename must not contain filter metacharacters")
    codec = ["-c:v", "prores_ks", "-profile:v", "3"] if dst.suffix == ".mov" else ["-c:v", "libx264", "-crf", "16"]
    cmd = [ffmpeg, "-hide_banner", "-nostats", "-y", "-i", str(src), "-vf",
           f"lut3d=file={lut}:interp=tetrahedral", *codec, "-c:a", "copy", str(dst)]
    _ = _run(cmd)
    return LutResult(op="apply_lut", input_sha256=sha256_file(src), output_sha256=sha256_file(dst),
                     command=tuple(cmd), lut_sha256=sha256_file(lut),
                     measurements={"lut_bytes": float(lut.stat().st_size)})


class LutResult(OpResult):
    """apply_lut evidence plus the exact LUT bytes consumed."""

    lut_sha256: Digest


def clean_dialogue(src: Path, dst: Path, *, highpass_hz: int = 80, noise_floor_db: int = -25,
                   ffmpeg: str = "ffmpeg") -> OpResult:
    """Gentle hum/rumble and broadband noise reduction: highpass, afftdn, adeclip."""
    _require_file(src)
    af = f"highpass=f={highpass_hz},afftdn=nf={noise_floor_db},adeclip"
    cmd = [ffmpeg, "-hide_banner", "-nostats", "-y", "-i", str(src), "-af", af, str(dst)]
    _ = _run(cmd)
    return _result("clean_dialogue", src, dst, cmd,
                   {"highpass_hz": float(highpass_hz), "noise_floor_db": float(noise_floor_db)})


def interpolate_fps(src: Path, dst: Path, *, fps: int, crf: int = 16, ffmpeg: str = "ffmpeg") -> OpResult:
    """Motion-compensated frame-rate conversion (CPU minterpolate); audio is copied unchanged."""
    _require_file(src)
    vf = f"minterpolate=fps={fps}:mi_mode=mci:mc_mode=aobmc:vsbmc=1"
    cmd = [ffmpeg, "-hide_banner", "-nostats", "-y", "-i", str(src), "-vf", vf,
           "-c:v", "libx264", "-crf", str(crf), "-pix_fmt", "yuv420p", "-c:a", "copy", str(dst)]
    _ = _run(cmd)
    return _result("interpolate_fps", src, dst, cmd, {"target_fps": float(fps)})


def encode_delivery(src: Path, dst: Path, profile: DeliveryProfile, *, ffmpeg: str = "ffmpeg") -> OpResult:
    """Encode per profile. Letterbox (never crop) to the profile frame; unverified (None) fields are not set."""
    _require_file(src)
    vf: list[str] = []
    if profile.width and profile.height:
        w, h = profile.width, profile.height
        vf = ["-vf", f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:-1:-1,setsar=1"]
    video = ["-c:v", profile.video_codec, "-pix_fmt", profile.pix_fmt]
    if profile.video_codec == "prores_ks":
        video += ["-profile:v", "3"]
    elif profile.video_codec == "libx264":
        video += ["-profile:v", "high"]
        if profile.keyframe_seconds is not None:
            video += ["-bf", "2", "-flags", "+cgop"]
    if profile.crf is not None:
        video += ["-crf", str(profile.crf)]
    if profile.preset:
        video += ["-preset", profile.preset]
    if profile.keyframe_seconds is not None:
        video += ["-force_key_frames", f"expr:gte(t,n_forced*{profile.keyframe_seconds})"]
    if profile.max_bitrate_kbps is not None:
        video += ["-maxrate", f"{profile.max_bitrate_kbps}k", "-bufsize", f"{2 * profile.max_bitrate_kbps}k"]
    audio = ["-c:a", profile.audio_codec, "-ar", str(profile.sample_rate)]
    if profile.audio_bitrate:
        audio += ["-b:a", profile.audio_bitrate]
    tail = ["-movflags", "+faststart"] if profile.faststart else []
    cmd = [ffmpeg, "-hide_banner", "-nostats", "-y", "-i", str(src), *vf, *video, *audio, *tail, str(dst)]
    _ = _run(cmd)
    width, height = _probe_size(dst)
    measured = {"faststart": 1.0 if has_faststart(dst) else 0.0, "width": width, "height": height,
                "video_kbps": measure_video_kbps(dst)}
    if profile.keyframe_seconds is not None:
        measured["keyframe_seconds"] = profile.keyframe_seconds
        measured["max_keyframe_interval"] = measure_keyframes(dst)
    result = _result("encode_delivery", src, dst, cmd, measured)
    if profile.keyframe_seconds is not None:
        verify_keyframes(result, profile.keyframe_seconds)
    return result


def has_faststart(path: Path) -> bool:
    """True when the top-level ISO BMFF moov box precedes mdat (O(1) streaming header walk)."""
    _require_file(path)
    file_size = path.stat().st_size
    with path.open("rb") as f:
        pos = 0
        while pos + 8 <= file_size:
            _ = f.seek(pos)
            header = f.read(8)
            if len(header) < 8:
                break
            size, box_type = struct.unpack(">I4s", header)
            if box_type == b"moov":
                return True
            if box_type == b"mdat":
                return False
            if size == 1:
                ext = f.read(8)
                if len(ext) < 8:
                    break
                size = struct.unpack(">Q", ext)[0]
            elif size == 0:
                break
            if size < 8:
                break
            pos += size
    return False


_CONTAINERS = {"libx264": "mp4", "prores_ks": "mov"}
_CODEC_NAMES = {"libx264": "h264", "prores_ks": "prores"}


def to_edit_profile(profile: DeliveryProfile, *, fps: ClockRate, channels: int, tolerance_lu: float) -> EditProfile:
    """Draft the project-authoritative DeliveryProfile; fps/channels/tolerance are human inputs, never guessed.

    The result is only a proposal until the project's approved brief pins it; verification stays with
    verify_encoding/measure_loudness in the existing PG5.
    """
    if profile.width is None or profile.height is None:
        raise ContractError("profile", "source-following preset has no fixed size; project must supply a profile")
    loudness = None
    if profile.target_lufs is not None and profile.true_peak is not None:
        loudness = LoudnessPolicy(integrated_lufs=profile.target_lufs, tolerance_lu=tolerance_lu,
                                  max_true_peak_dbtp=profile.true_peak)
    return EditProfile(id=profile.id, width=profile.width, height=profile.height, fps=fps,
                       sample_rate=profile.sample_rate, channels=channels,
                       container=_CONTAINERS[profile.video_codec],  # pyright: ignore[reportArgumentType]
                       video_codec=_CODEC_NAMES[profile.video_codec], audio_codec=profile.audio_codec,
                       loudness=loudness)


def _filter_available(ffmpeg: str, name: str) -> bool:
    out = _run([ffmpeg, "-hide_banner", "-filters"]).stdout
    return re.search(rf"\s{name}\s", out) is not None


def _size(path: Path, ffprobe: str = "ffprobe") -> tuple[int, int]:
    w, h = _probe_size(path, ffprobe)
    return int(w), int(h)


def _last_float(pattern: str, text: str) -> float:
    found: list[str] = re.findall(pattern, text)
    if not found:
        raise ContractError("measure", f"filter printed no value for {pattern}")
    return float(found[-1])


DEFAULT_VMAF_FFMPEG = Path.home() / ".local/share/postproduction-ffmpeg/ffmpeg"


def _vmaf_ffmpeg(default: str) -> str:
    """ffmpeg used only for the VMAF pass: POSTPRODUCTION_VMAF_FFMPEG, else the user-local static build, else default."""
    chosen = os.environ.get("POSTPRODUCTION_VMAF_FFMPEG")
    if chosen:
        return chosen
    return str(DEFAULT_VMAF_FFMPEG) if DEFAULT_VMAF_FFMPEG.is_file() else default


def measure_quality(reference: Path, distorted: Path, *, ffmpeg: str = "ffmpeg") -> OpResult:
    """SSIM/PSNR (and VMAF only when libvmaf exists) of distorted vs reference; distorted is scaled to reference size.

    Letterboxed or cropped outputs are not comparable to the full-frame reference; thresholds, not this
    function, decide. A missing VMAF is omitted from measurements and never reported as a pass.
    """
    _require_file(reference)
    _require_file(distorted)
    w, h = _size(reference)
    prep = f"[0:v]scale={w}:{h}:flags=bicubic,setsar=1[d];[1:v]setsar=1[r]"
    base = [ffmpeg, "-hide_banner", "-nostats", "-i", str(distorted), "-i", str(reference)]
    measurements: dict[str, float] = {}
    cmd = [*base, "-filter_complex", f"{prep};[d]split=2[d1][d2];[r]split=2[r1][r2];[d1][r1]ssim;[d2][r2]psnr",
           "-f", "null", "-"]
    err = _run(cmd).stderr
    measurements["ssim"] = _last_float(r"SSIM[^\n]*All:([0-9.]+)", err)
    measurements["psnr"] = _last_float(r"PSNR[^\n]*average:([0-9.]+|inf)", err.replace("inf", "1000"))
    vmaf_ffmpeg = _vmaf_ffmpeg(ffmpeg)
    if _filter_available(vmaf_ffmpeg, "libvmaf"):
        vbase = [vmaf_ffmpeg, *base[1:]]
        vcmd = [*vbase, "-filter_complex", f"{prep};[d][r]libvmaf", "-f", "null", "-"]
        measurements["vmaf"] = _last_float(r"VMAF score: ([0-9.]+)", _run(vcmd).stderr)
    return _result("measure_quality", reference, distorted, cmd, measurements)


def verify_quality(result: OpResult, *, min_ssim: float | None = None, min_psnr: float | None = None,
                   min_vmaf: float | None = None) -> None:
    """Fail below a threshold; a requested VMAF that was not measured is unverified, so it also fails."""
    m = result.measurements
    for name, floor in (("ssim", min_ssim), ("psnr", min_psnr), ("vmaf", min_vmaf)):
        if floor is None:
            continue
        if name not in m:
            raise ContractError("quality", f"{name} requested but not measured (unverified, not a pass)")
        if m[name] < floor:
            raise ContractError("quality", f"{name} {m[name]:.4f} below required {floor}")


class Cut(Frozen):
    name: Nonempty
    media: Nonempty
    media_frames: Annotated[int, Field(strict=True, gt=0)]
    start_frame: Annotated[int, Field(strict=True, ge=0)]
    frames: Annotated[int, Field(strict=True, gt=0)]

    @model_validator(mode="after")
    def inside_media(self) -> Self:
        if self.start_frame + self.frames > self.media_frames:
            raise ValueError("cut extends past its media")
        return self


class CutList(Frozen):
    name: Nonempty
    fps: Annotated[int, Field(strict=True, gt=0)]
    clips: Annotated[tuple[Cut, ...], Field(min_length=1)]


DEFAULT_OTIO_PYTHON = Path.home() / ".local/share/postproduction-otio/bin/python"
_BRIDGE = Path(__file__).resolve().parents[1] / "scripts/otio_bridge.py"


def export_otio(cutlist: Path, dst: Path, *, python: Path | None = None) -> OpResult:
    """Write a single-video-track .otio with the real OpenTimelineIO, re-read it, and require an exact match.

    OTIO runs in a separate interpreter (override with POSTPRODUCTION_OTIO_PYTHON or `python`) because the
    package targets Python 3.14, which has no OTIO wheel. Source ranges only; no effects, audio or markers.
    """
    _require_file(cutlist)
    try:
        cuts = CutList.model_validate_json(cutlist.read_bytes())
    except ValueError as exc:
        raise ContractError("cutlist", f"invalid cut list: {exc}") from exc
    interpreter = python or Path(os.environ.get("POSTPRODUCTION_OTIO_PYTHON", str(DEFAULT_OTIO_PYTHON)))
    if not interpreter.is_file():
        raise ContractError("environment", f"OpenTimelineIO interpreter missing: {interpreter}")
    export_cmd = [str(interpreter), str(_BRIDGE), "export", str(cutlist), str(dst)]
    _ = _run(export_cmd)
    again = CutList.model_validate_json(_run([str(interpreter), str(_BRIDGE), "read", str(dst)]).stdout)
    if again != cuts:
        raise ContractError("roundtrip", "re-imported .otio differs from the exported cut list")
    return _result("export_otio", cutlist, dst, export_cmd,
                   {"clips": float(len(cuts.clips)), "total_frames": float(sum(c.frames for c in cuts.clips)),
                    "roundtrip_equal": 1.0})
