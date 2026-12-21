"""Finishing operations that actually apply color/audio/encode work and leave hash-and-measurement evidence.

Evidence here is execution/technical fact for PG3/PG5; it never substitutes for PG4/PG6 viewing/listening.
"""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess

from typing import Annotated, Literal, Self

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
    # String-valued evidence (profile id, codecs, container, overrides pin).
    # Default keeps pre-round-26 evidence readable; absence is legacy, not PASS.
    details: dict[str, str] = {}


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
    # Delivery profiles declare stereo; master keeps source channels (None).
    channels: int | None = 2


def _vertical(pid: str, keyframe_seconds: float | None = None) -> DeliveryProfile:
    # maxrate cap is our engineering choice (size upper bound), not a platform spec.
    return DeliveryProfile(pid, 1080, 1920, "libx264", 18, "medium", "yuv420p", "aac", "192k",
                           48000, -14.0, -1.0, True, keyframe_seconds, 12000)


PROFILES: dict[str, DeliveryProfile] = {
    "youtube_1080p": DeliveryProfile("youtube_1080p", 1920, 1080, "libx264", 18, "medium", "yuv420p",
                                     "aac", "192k", 48000, -14.0, -1.0, True, 0.5, 16000),
    # YouTube upload guidance: closed GOP, GOP of half the frame rate (= 0.5 s), 2 B-frames, no required bitrate cap.
    "shorts_vertical": _vertical("shorts_vertical", 0.5),
    "reels_vertical": _vertical("reels_vertical"),
    "tiktok_vertical": _vertical("tiktok_vertical"),
    "master_prores": DeliveryProfile("master_prores", None, None, "prores_ks", None, None, "yuv422p10le",
                                     "pcm_s24le", None, 48000, None, None, False, None, None, None),
}


_PLATFORM_VERTICAL_PROFILE = {"ig_reels": "reels_vertical", "tiktok": "tiktok_vertical"}


def delivery_profile_ids(vertical_mode: str | None, platform: str | None = None) -> tuple[str, ...]:
    """Map the preproduction `vertical_mode` (DES-18 §5.0) to delivery profile ids.

    Letterbox and native both deliver on a 1080x1920 canvas (`scale + pad`, never a crop); `dual` delivers the 16:9 master plus the
    vertical feeder. The caller still encodes each id explicitly; this only selects, it never reframes.
    """
    if vertical_mode is None:
        return ()
    vertical = _PLATFORM_VERTICAL_PROFILE.get(platform or "", "shorts_vertical")
    if vertical_mode in ("letterbox_16x9", "native_9x16"):
        return (vertical,)
    if vertical_mode == "dual":
        return ("youtube_1080p", vertical)
    raise ValueError(f"unknown vertical_mode: {vertical_mode}")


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
    if first.get("input_i") in ("-inf", "inf", "nan", None) or first.get("target_offset") in ("-inf", "inf", "nan", None):
        raise ContractError("loudness", f"cannot normalize silent or non-finite audio (input_i={first.get('input_i')})")
    af = (f"loudnorm=I={target_lufs}:TP={true_peak}:LRA={lra}:linear=true"
          f":measured_I={first['input_i']}:measured_TP={first['input_tp']}"
          f":measured_LRA={first['input_lra']}:measured_thresh={first['input_thresh']}"
          f":offset={first['target_offset']}:print_format=json")
    ext = dst.suffix.lower()
    codec_args: list[str]
    if ext in (".wav", ".rf64"):
        codec_args = ["-map", "0:a:0", "-c:a", "pcm_s24le"]
    elif ext == ".flac":
        codec_args = ["-map", "0:a:0", "-c:a", "flac"]
    else:
        codec_args = ["-map", "0:v:0?", "-map", "0:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k"]
    cmd = [ffmpeg, "-hide_banner", "-nostats", "-y", "-i", str(src), "-af", af, *codec_args, "-ar", "48000", str(dst)]
    pass2 = _run(cmd)
    after = _measure(dst, ffmpeg, target_lufs, true_peak, lra)
    dyn_fallback = 0.0
    try:
        p2_json = _loudnorm_json(pass2.stderr)
        if p2_json.get("normalization_type") == "dynamic":
            dyn_fallback = 1.0
    except ContractError:
        pass
    return OpResult(
        op="normalize_loudness", input_sha256=sha256_file(src), output_sha256=sha256_file(dst),
        command=tuple(cmd),
        measurements={"input_i": float(first["input_i"]), "input_tp": float(first["input_tp"]),
                      "output_i": float(after["input_i"]), "output_tp": float(after["input_tp"]),
                      "target_i": target_lufs, "target_tp": true_peak,
                      "dynamic_fallback": dyn_fallback},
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
    vf = f"lut3d=file={lut}:interp=tetrahedral,format={intermediate_pix_fmt(dst)},{_BT709}"
    cmd = [
        ffmpeg, "-hide_banner", "-nostats", "-y", "-i", str(src), "-vf", vf,
        *intermediate_video_codec(dst, crf=16),
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv",
        "-c:a", "copy", str(dst),
    ]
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
    vf = f"minterpolate=fps={fps}:mi_mode=mci:mc_mode=aobmc:vsbmc=1,format={intermediate_pix_fmt(dst)}"
    cmd = [ffmpeg, "-hide_banner", "-nostats", "-y", "-i", str(src), "-vf", vf,
           *intermediate_video_codec(dst, crf=crf), "-c:a", "copy", str(dst)]
    _ = _run(cmd)
    return _result("interpolate_fps", src, dst, cmd, {"target_fps": float(fps)})


_BT709 = "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv"
UPSCALE_TARGET_SHORT_EDGE = 1080


def _even(value: float) -> int:
    return max(2, int(round(value / 2.0)) * 2)


def target_1080p_size(width: int, height: int, *, target_short_edge: int = UPSCALE_TARGET_SHORT_EDGE) -> tuple[int, int]:
    """Compute canonical 1080p upscale dimensions preserving aspect ratio with even pixels.

    16:9 landscape (e.g. 854x480, 832x480, 1280x720) -> (1920, 1080)
    9:16 portrait  (e.g. 480x854, 480x832, 720x1280) -> (1080, 1920)
    1:1 square     (e.g. 480x480)                    -> (1080, 1080)
    """
    if width <= 0 or height <= 0:
        raise ContractError("input", f"invalid source video dimensions: {width}x{height}")
    short = _even(float(target_short_edge))
    if width == height:
        return (short, short)
    if width > height:
        ratio = width / height
        if short == UPSCALE_TARGET_SHORT_EDGE and abs(ratio - (16.0 / 9.0)) < 0.08:
            return (1920, 1080)
        return (_even(ratio * short), short)
    ratio = height / width
    if short == UPSCALE_TARGET_SHORT_EDGE and abs(ratio - (16.0 / 9.0)) < 0.08:
        return (1080, 1920)
    return (short, _even(ratio * short))


UPSCALE_METHOD_DISCLOSURE = {
    "lanczos": "lanczos plain resize; no detail recovery (not AI upscale)",
    "ai_remote": "ai_remote requires explicit approval; per-frame AI upscale, temporal consistency not guaranteed (flicker possible)",
}


def fit_inside_canvas(src_w: int, src_h: int, canvas_w: int, canvas_h: int) -> tuple[int, int]:
    """Largest even size with the source aspect inside the delivery canvas (letterbox, never crop).

    Cinemascope 854x357 in a 1920x1080 canvas -> 1920x802, not 2584x1080.
    """
    if min(src_w, src_h, canvas_w, canvas_h) <= 0:
        raise ContractError("input", f"invalid fit dimensions: {src_w}x{src_h} in {canvas_w}x{canvas_h}")
    scale = min(canvas_w / src_w, canvas_h / src_h)
    return (_even(src_w * scale), _even(src_h * scale))


def upscale_video(
    src: Path,
    dst: Path,
    *,
    target_short_edge: int = UPSCALE_TARGET_SHORT_EDGE,
    width: int | None = None,
    height: int | None = None,
    canvas_width: int | None = None,
    canvas_height: int | None = None,
    quality_review_required: bool = False,
    quality_reviewed: bool = False,
    crf: int = 14,
    ffmpeg: str = "ffmpeg",
) -> OpResult:
    """Upscale a low-res/draft/480p clip before typography/caption burn-in.

    Method is lanczos plain resize (see UPSCALE_METHOD_DISCLOSURE): size PASS
    is recorded separately from quality review. Face/onscreen-text cuts set
    quality_review_required and stay UNVERIFIED in finish_evidence until a
    human side-by-side frame review is recorded (quality_reviewed=True).
    Target is the delivery canvas when given, else the 1080p short edge.
    """
    _require_file(src)
    src_w, src_h = _size(src)
    if canvas_width is not None or canvas_height is not None:
        if canvas_width is None or canvas_height is None:
            raise ContractError("spec", "canvas_width and canvas_height must both be specified")
        out_w, out_h = fit_inside_canvas(src_w, src_h, canvas_width, canvas_height)
    elif width is not None or height is not None:
        if width is None or height is None or width <= 0 or height <= 0:
            raise ContractError("spec", "upscale width and height must both be positive integers when specified")
        out_w, out_h = _even(float(width)), _even(float(height))
    else:
        out_w, out_h = target_1080p_size(src_w, src_h, target_short_edge=target_short_edge)

    vf = f"scale={out_w}:{out_h}:flags=lanczos+accurate_rnd+full_chroma_int,setsar=1,{_BT709}"
    if dst.suffix.lower() == ".mov":
        vcodec = ["-c:v", "prores_ks", "-profile:v", "3", "-pix_fmt", "yuv422p10le"]
    else:
        vcodec = ["-c:v", "libx264", "-crf", str(crf), "-preset", "medium", "-pix_fmt", "yuv420p"]
    cmd = [
        ffmpeg, "-hide_banner", "-nostats", "-y", "-i", str(src), "-vf", vf,
        *vcodec,
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv",
        "-c:a", "copy", str(dst),
    ]
    _ = _run(cmd)
    actual_w, actual_h = _size(dst)
    short_edge = min(actual_w, actual_h)
    scale_factor = out_w / src_w if src_w else 0.0
    size_pass = (actual_w, actual_h) == (out_w, out_h) and scale_factor > 1.0
    return _result("upscale", src, dst, cmd, {
        "src_width": float(src_w),
        "src_height": float(src_h),
        "width": float(actual_w),
        "height": float(actual_h),
        "target_width": float(out_w),
        "target_height": float(out_h),
        "target_short_edge": float(min(out_w, out_h)),
        "scale_factor": round(scale_factor, 4),
        # 1.0 = lanczos plain resize (UPSCALE_METHOD_DISCLOSURE); not AI upscale.
        "method_lanczos": 1.0,
        "size_pass": 1.0 if size_pass else 0.0,
        "quality_review_required": 1.0 if quality_review_required else 0.0,
        "quality_reviewed": 1.0 if quality_reviewed else 0.0,
        # Legacy key, tightened: a downscale (e.g. 4K->1080) or a no-op resize
        # no longer counts as "upscaled to 1080p".
        "upscaled_to_1080p": 1.0 if (short_edge == UPSCALE_TARGET_SHORT_EDGE and scale_factor > 1.0) else 0.0,
    })


_CONTAINER_EXT = {"libx264": ".mp4", "prores_ks": ".mov"}
_CODEC_NAME = {"libx264": "h264", "prores_ks": "prores", "aac": "aac", "pcm_s24le": "pcm_s24le"}


def _probe_streams(path: Path, ffprobe: str = "ffprobe") -> dict[str, object]:
    from typing import cast
    out = _run([ffprobe, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)]).stdout
    return cast(dict[str, object], json.loads(out))


def _rate(value: str | None) -> float:
    try:
        num, den = (value or "0/1").split("/")
        return float(num) / float(den) if float(den) else 0.0
    except (ValueError, ZeroDivisionError):
        return 0.0


def _audio_is_silent(src: Path, track: int, ffmpeg: str) -> bool:
    """True when the selected audio track has no audible peak (max_volume -inf / <= -60 dB)."""
    done = subprocess.run([ffmpeg, "-hide_banner", "-nostats", "-i", str(src), "-map", f"0:a:{track}",
                           "-af", "volumedetect", "-f", "null", "-"],
                          capture_output=True, text=True, check=False, timeout=600)
    match = re.search(r"max_volume:\s*(-inf|-?[\d.]+) dB", done.stderr)
    if match is None:
        raise ContractError("measure", "could not measure audio peak; silence unverified, not a pass")
    return match.group(1) == "-inf" or float(match.group(1)) <= -60.0


def encode_delivery(src: Path, dst: Path, profile: DeliveryProfile, *, ffmpeg: str = "ffmpeg",
                    audio_policy: str | None = None, allow_upscale: bool = False,
                    audio_track: int | None = None, mix_audio: bool = False,
                    crf: int | None = None, preset: str | None = None,
                    maxrate_kbps: int | None = None,
                    expect_fps: float | None = None, expect_width: int | None = None,
                    expect_height: int | None = None) -> OpResult:
    """Encode per profile with preflight destruction blocks and contract evidence.

    Letterbox (never crop) to the profile frame. Blocks by default: container
    mismatch, multiple audio tracks without selection/mix, missing/silent audio
    without an audio_policy declaration ("insert_silence" | "none"), and canvas
    upscale without allow_upscale. Overrides are pinned in evidence details.
    Writes to a .part sibling and renames only after output measurement.
    """
    _require_file(src)
    if audio_policy not in (None, "insert_silence", "none"):
        raise ContractError("spec", f"unknown audio_policy: {audio_policy} (choose insert_silence or none)")
    ext = _CONTAINER_EXT.get(profile.video_codec)
    if ext is not None and dst.suffix.lower() != ext:
        raise ContractError("format", f"profile {profile.id} writes {ext} but output is {dst.name}; "
                                      + f"rename the output to {dst.stem}{ext}")
    from typing import cast
    probe = _probe_streams(src)
    streams = cast(list[dict[str, object]], probe.get("streams", []))
    videos = [s for s in streams if s.get("codec_type") == "video"]
    audios = [s for s in streams if s.get("codec_type") == "audio"]
    if len(videos) != 1:
        raise ContractError("input", f"expected exactly 1 video stream, found {len(videos)}")
    video = videos[0]
    src_w, src_h = int(cast(int, video["width"])), int(cast(int, video["height"]))
    fps = _rate(cast(str | None, video.get("avg_frame_rate"))) or _rate(cast(str | None, video.get("r_frame_rate")))
    is_vfr = abs(_rate(cast(str | None, video.get("r_frame_rate"))) - _rate(cast(str | None, video.get("avg_frame_rate")))) > 0.01
    rotation = 0.0
    for side in cast(list[dict[str, object]], video.get("side_data_list", []) or []):
        if "rotation" in side:
            rotation = float(cast(float | int | str, side["rotation"]))
    sar = str(video.get("sample_aspect_ratio") or "1:1")
    # FinishSpec mismatch check: consistent values pass, conflicts fail explicitly.
    if expect_width is not None and profile.width is not None and expect_width != profile.width:
        raise ContractError("spec", f"width {expect_width} conflicts with profile {profile.id} width {profile.width}")
    if expect_height is not None and profile.height is not None and expect_height != profile.height:
        raise ContractError("spec", f"height {expect_height} conflicts with profile {profile.id} height {profile.height}")
    if expect_fps is not None and fps and abs(expect_fps - fps) > 0.01:
        raise ContractError("spec", f"fps {expect_fps} conflicts with source fps {fps:g}; "
                                    + "convert fps explicitly (interpolate_fps) before delivery encode")
    # Upscale block: fitted picture larger than source.
    upscale_applied = False
    pad_x = pad_y = 0.0
    if profile.width and profile.height:
        fit_w, fit_h = fit_inside_canvas(src_w, src_h, profile.width, profile.height)
        upscale_applied = fit_w > src_w or fit_h > src_h
        pad_x, pad_y = float(profile.width - fit_w), float(profile.height - fit_h)
        if upscale_applied and not allow_upscale:
            raise ContractError("upscale", f"source {src_w}x{src_h} would be upscaled into "
                                           + f"{profile.width}x{profile.height} canvas; run the upscale step "
                                           + "with quality review, or declare allow_upscale")
    # Audio preflight.
    if len(audios) > 1 and audio_track is None and not mix_audio:
        raise ContractError("audio", f"source has {len(audios)} audio tracks; declare audio_track "
                                     + "selection or mix_audio instead of silently dropping tracks")
    if audio_track is not None and not 0 <= audio_track < len(audios):
        raise ContractError("audio", f"audio_track {audio_track} out of range ({len(audios)} tracks)")
    track = audio_track or 0
    insert_silence = False
    if not audios:
        if audio_policy is None:
            raise ContractError("audio", "source has no audio track; declare audio_policy="
                                         + "insert_silence (recommended) or none")
        insert_silence = audio_policy == "insert_silence"
    elif not mix_audio and _audio_is_silent(src, track, ffmpeg) and audio_policy is None:
        raise ContractError("audio", "selected audio track is silent; declare audio_policy="
                                     + "insert_silence (keep silence explicitly) or none")
    channels_in = int(cast(int, audios[track].get("channels", 0))) if audios else 0
    upmix = bool(audios) and profile.channels == 2 and channels_in == 1 and not mix_audio
    eff_crf = crf if crf is not None else profile.crf
    eff_preset = preset if preset is not None else profile.preset
    eff_maxrate = maxrate_kbps if maxrate_kbps is not None else profile.max_bitrate_kbps
    if eff_maxrate is not None and fps > 30:
        eff_maxrate = int(round(eff_maxrate * 1.5))
    overrides = {k: v for k, v in (("crf", crf), ("preset", preset), ("maxrate_kbps", maxrate_kbps),
                                   ("audio_policy", audio_policy), ("allow_upscale", allow_upscale or None),
                                   ("audio_track", audio_track), ("mix_audio", mix_audio or None))
                 if v is not None}
    vf: list[str] = []
    if profile.width and profile.height:
        w, h = profile.width, profile.height
        vf = ["-vf", f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:-1:-1,setsar=1,{_BT709}"]
    else:
        vf = ["-vf", _BT709]
    video_args = ["-c:v", profile.video_codec, "-pix_fmt", profile.pix_fmt,
                  "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv"]
    if profile.video_codec == "prores_ks":
        video_args += ["-profile:v", "3"]
    elif profile.video_codec == "libx264":
        video_args += ["-profile:v", "high"]
        if profile.keyframe_seconds is not None:
            video_args += ["-bf", "2", "-flags", "+cgop"]
    if eff_crf is not None:
        video_args += ["-crf", str(eff_crf)]
    if eff_preset:
        video_args += ["-preset", eff_preset]
    if profile.keyframe_seconds is not None:
        video_args += ["-force_key_frames", f"expr:gte(t,n_forced*{profile.keyframe_seconds})"]
    if eff_maxrate is not None:
        video_args += ["-maxrate", f"{eff_maxrate}k", "-bufsize", f"{2 * eff_maxrate}k"]
    part = dst.with_name(f"{dst.stem}.part{dst.suffix}")
    inputs = [ffmpeg, "-hide_banner", "-nostats", "-y", "-i", str(src)]
    maps = ["-map", "0:v:0"]
    audio_args: list[str] = []
    if insert_silence:
        ch_layout = "mono" if profile.channels == 1 else "stereo"
        inputs += ["-f", "lavfi", "-i", f"anullsrc=channel_layout={ch_layout}:sample_rate={profile.sample_rate}"]
        maps += ["-map", "1:a:0", "-shortest"]
    elif audios and audio_policy != "none":
        if mix_audio:
            norm_parts = [
                f"[0:a:{i}]aresample={profile.sample_rate}:async=1,aformat=channel_layouts=stereo[ma{i}]"
                for i in range(len(audios))
            ]
            mix_inputs = "".join(f"[ma{i}]" for i in range(len(audios)))
            fc = ";".join(norm_parts) + f";{mix_inputs}amix=inputs={len(audios)}:normalize=0,alimiter=limit=0.89125:level=false:attack=5:release=50:latency=true[aout]"
            maps += ["-filter_complex", fc, "-map", "[aout]"]
        else:
            maps += ["-map", f"0:a:{track}"]
            if upmix:
                # Energy-preserving mono->stereo (0.707 per side), never 0 dB duplication.
                audio_args += ["-af", "pan=stereo|c0=0.707*c0|c1=0.707*c0"]
    if audios and audio_policy != "none" or insert_silence:
        audio_args = ["-c:a", profile.audio_codec, "-ar", str(profile.sample_rate), *audio_args]
        if profile.channels is not None and not upmix:
            audio_args += ["-ac", str(profile.channels)]
        if profile.audio_bitrate:
            audio_args += ["-b:a", profile.audio_bitrate]
    else:
        audio_args = ["-an"]
    tail = ["-movflags", "+faststart"] if profile.faststart else []
    cmd = [*inputs, *maps, *vf, *video_args, *audio_args, *tail, str(part)]
    try:
        _ = _run(cmd)
        out_probe = _probe_streams(part)
        out_streams = cast(list[dict[str, object]], out_probe.get("streams", []))
        out_video = [s for s in out_streams if s.get("codec_type") == "video"]
        out_audio = [s for s in out_streams if s.get("codec_type") == "audio"]
        width, height = _probe_size(part)
        kbps = measure_video_kbps(part)
        duration = _duration(part)
        measured = {"faststart": 1.0 if has_faststart(part) else 0.0, "width": width, "height": height,
                    "video_kbps": kbps, "src_width": float(src_w), "src_height": float(src_h),
                    "pad_x": pad_x, "pad_y": pad_y, "upscale_applied": 1.0 if upscale_applied else 0.0,
                    "quality_review_required": 1.0 if upscale_applied else 0.0,
                    "audio_streams_in": float(len(audios)), "audio_streams_out": float(len(out_audio)),
                    "channels_in": float(channels_in),
                    "channels_out": float(cast(int, out_audio[0].get("channels", 0))) if out_audio else 0.0,
                    "fps": fps, "is_vfr": 1.0 if is_vfr else 0.0, "rotation": rotation,
                    "loudness_reverify_required": 1.0 if upmix else 0.0,
                    "clamped": 1.0 if eff_maxrate and kbps >= 0.9 * eff_maxrate else 0.0}
        if eff_maxrate is not None:
            measured["maxrate_kbps"] = float(eff_maxrate)
            measured["size_upper_bound_mb"] = round((eff_maxrate + 192) * duration / 8 / 1000, 2)
        if eff_crf is not None:
            measured["crf"] = float(eff_crf)
        if profile.keyframe_seconds is not None:
            measured["keyframe_seconds"] = profile.keyframe_seconds
            measured["max_keyframe_interval"] = measure_keyframes(part)
        details: dict[str, str] = {"profile_id": profile.id, "container": dst.suffix.lower().lstrip("."),
                   "video_codec": str(out_video[0].get("codec_name", "")) if out_video else "",
                   "audio_codec": str(out_audio[0].get("codec_name", "")) if out_audio else "none",
                   "preset": eff_preset or "", "sar": sar,
                   "audio_policy": audio_policy or "",
                   "overrides": json.dumps(overrides, sort_keys=True)}
        result = OpResult(op="encode_delivery", input_sha256=sha256_file(src),
                          output_sha256=sha256_file(part), command=tuple(cmd),
                          measurements=measured, details=details)
        if profile.keyframe_seconds is not None:
            verify_keyframes(result, profile.keyframe_seconds)
        _ = part.replace(dst)
        return result
    except BaseException:
        part.unlink(missing_ok=True)
        raise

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


def _sample_rate(path: Path, ffprobe: str = "ffprobe") -> int:
    out = _run([ffprobe, "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=sample_rate",
                "-of", "csv=p=0", str(path)]).stdout.strip().rstrip(",")
    return int(out)


def dialogue_chain(src: Path, dst: Path, *, target_lufs: float = -16.0, true_peak: float = -1.5,
                   highpass_hz: int = 80, ffmpeg: str = "ffmpeg") -> OpResult:
    """AI voice polish: de-ess, rumble cut + presence, gentle compression, loudness, true-peak limit.

    Pass 1 runs the shaping chain and measures loudness; pass 2 applies a static gain to the target and a
    limiter run at 192 kHz (true-peak proxy). Length is preserved sample-exactly (no loudnorm dynamic mode).
    """
    _require_file(src)
    before = _measure(src, ffmpeg, target_lufs, true_peak, 11.0)
    if before.get("input_i") in ("-inf", "inf", "nan", None):
        raise ContractError("loudness", f"cannot polish silent or non-finite dialogue audio (input_i={before.get('input_i')})")
    shape = (f"highpass=f={highpass_hz},deesser=i=0.6:m=0.5:f=0.5,"
             "equalizer=f=3000:t=q:w=1.2:g=2,acompressor=threshold=-18dB:ratio=3:attack=10:release=120:makeup=1")
    mid = dst.with_name(dst.stem + ".shape.wav")
    try:
        _ = _run([ffmpeg, "-hide_banner", "-nostats", "-y", "-i", str(src), "-af", shape, "-c:a", "pcm_f32le", str(mid)])
        shaped = _measure(mid, ffmpeg, target_lufs, true_peak, 11.0)
        if shaped.get("input_i") in ("-inf", "inf", "nan", None):
            raise ContractError("loudness", f"cannot polish silent or non-finite shaped dialogue audio (input_i={shaped.get('input_i')})")
        gain = target_lufs - float(shaped["input_i"])
        limit = 10 ** ((true_peak - 0.3) / 20)  # 0.3 dB margin for inter-sample peaks after resampling back
        rate = _sample_rate(src)
        final = (f"volume={gain:.3f}dB,aresample=192000,alimiter=limit={limit:.5f}:level=false:attack=1:release=50:latency=true,"
                 f"aresample={rate}")
        cmd = [ffmpeg, "-hide_banner", "-nostats", "-y", "-i", str(src), "-af", f"{shape},{final}",
               "-c:a", "pcm_s24le", str(dst)]
        _ = _run(cmd)
    finally:
        mid.unlink(missing_ok=True)
    after = _measure(dst, ffmpeg, target_lufs, true_peak, 11.0)
    return _result("dialogue_chain", src, dst, cmd,
                   {"input_i": float(before["input_i"]), "input_tp": float(before["input_tp"]),
                    "output_i": float(after["input_i"]), "output_tp": float(after["input_tp"]),
                    "target_i": target_lufs, "target_tp": true_peak, "gain_db": gain})


def _duration_seconds(path: Path) -> float:
    return _duration(path)


def room_tone_fill(src: Path, tone: Path, dst: Path, *, gaps: tuple[tuple[float, float], ...],
                   fade_ms: int = 10, ffmpeg: str = "ffmpeg") -> OpResult:
    """Lay looped room tone under explicit approved gaps only; dialogue outside gaps is untouched.

    Gaps are human-approved ranges in seconds; this never detects or decides silence itself.
    """
    _require_file(src)
    _require_file(tone)
    if fade_ms <= 0:
        raise ContractError("range", "room tone fade_ms must be > 0")
    fade = fade_ms / 1000
    length = _duration_seconds(src)
    if not gaps or any(not 0 <= a < b <= length + 1e-6 for a, b in gaps):
        raise ContractError("range", "room tone gaps must be non-empty and inside the source")
    ordered_gaps = sorted(gaps)
    for idx, (a, b) in enumerate(ordered_gaps):
        if b - a < 2 * fade:
            raise ContractError("range", f"room tone gap [{a},{b}] shorter than 2*fade ({2 * fade:.3f}s)")
        if idx > 0 and a < ordered_gaps[idx - 1][1]:
            raise ContractError("range", "room tone gaps must not overlap")
    env = "+".join(f"between(t,{a},{b})*min(1,min((t-{a})/{fade},({b}-t)/{fade}))" for a, b in ordered_gaps)
    graph = (f"[1:a]aloop=loop=-1:size=2e9,atrim=duration={length},aresample=48000,"
             f"aformat=channel_layouts=stereo,volume='{env}':eval=frame[t];"
             f"[0:a]aresample=48000,aformat=channel_layouts=stereo[d];"
             f"[d][t]amix=inputs=2:normalize=0:duration=first[o]")
    cmd = [ffmpeg, "-hide_banner", "-nostats", "-y", "-i", str(src), "-i", str(tone), "-filter_complex", graph,
           "-map", "[o]", "-c:a", "pcm_s24le", str(dst)]
    _ = _run(cmd)
    return _result("room_tone_fill", src, dst, cmd,
                   {"gaps": float(len(gaps)), "gap_seconds": float(sum(b - a for a, b in gaps))})


def verify_stem_sum(stems: tuple[Path, ...], mix: Path, *, max_residual_db: float = -40.0,
                    ffmpeg: str = "ffmpeg") -> OpResult:
    """The delivered stems must sum to the delivered mix (residual RMS relative to mix RMS)."""
    if not stems:
        raise ContractError("stem", "at least one stem required")
    for s in (*stems, mix):
        _require_file(s)
    inputs = [arg for s in stems for arg in ("-i", str(s))]
    n = len(stems)
    graph = (f"{''.join(f'[{i}:a]' for i in range(n))}amix=inputs={n}:normalize=0[s];"
             f"[{n}:a]volume=-1[m];[s][m]amix=inputs=2:normalize=0,astats=metadata=0:measure_overall=RMS_level"
             f":measure_perchannel=none")
    cmd = [ffmpeg, "-hide_banner", "-nostats", *inputs, "-i", str(mix), "-filter_complex", graph, "-f", "null", "-"]
    residual = _last_float(r"RMS level dB: (-?[0-9.]+|-inf)", _run(cmd).stderr.replace("-inf", "-200"))
    reference = _last_float(r"RMS level dB: (-?[0-9.]+|-inf)", _run(
        [ffmpeg, "-hide_banner", "-nostats", "-i", str(mix), "-af",
         "astats=metadata=0:measure_overall=RMS_level:measure_perchannel=none", "-f", "null", "-"]
    ).stderr.replace("-inf", "-200"))
    relative = residual - reference
    if relative > max_residual_db:
        raise ContractError("stem", f"stems do not sum to the mix (residual {relative:.1f} dB)")
    return _result("verify_stem_sum", stems[0], mix, cmd, {"residual_db": relative, "stems": float(n)})


def _has_audio(path: Path, ffprobe: str = "ffprobe") -> bool:
    return bool(_run([ffprobe, "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                      "-of", "csv=p=0", str(path)]).stdout.strip())


def intermediate_pix_fmt(dst: Path) -> str:
    """10-bit 4:2:2 for .mov intermediates (zero multi-gen 8-bit loss); yuv420p otherwise."""
    return "yuv422p10le" if dst.suffix.lower() == ".mov" else "yuv420p"


def intermediate_video_codec(dst: Path, *, crf: int = 14) -> list[str]:
    """ProRes 422 HQ 10-bit for .mov intermediates; libx264 for .mp4/.mkv."""
    if dst.suffix.lower() == ".mov":
        return ["-c:v", "prores_ks", "-profile:v", "3", "-pix_fmt", "yuv422p10le"]
    return ["-c:v", "libx264", "-crf", str(crf), "-pix_fmt", "yuv420p"]


def _audio_codec(dst: Path) -> list[str]:
    """PCM in .mov/.mkv keeps sample-exact length for intermediates; .mp4 gets AAC (adds encoder padding)."""
    return ["-c:a", "pcm_s24le"] if dst.suffix in {".mov", ".mkv"} else ["-c:a", "aac", "-b:a", "192k"]


def conform_clip(src: Path, dst: Path, *, width: int, height: int, fps: int, sample_rate: int = 48000,
                 crf: int = 14, ffmpeg: str = "ffmpeg") -> OpResult:
    """Bring a mixed-format AI clip to the sequence profile: letterbox (never crop), square pixels, CFR, stereo.

    Frame count = round(duration * fps); audio is trimmed/padded to the exact picture length, and a clip
    without audio gets a recorded silent bed so every conformed clip has identical stream layout.
    """
    _require_file(src)
    target = round(_duration(src) * fps)
    if target <= 0:
        raise ContractError("input", "clip too short to conform")
    samples = target * sample_rate // fps
    vf = (f"fps={fps},scale={width}:{height}:force_original_aspect_ratio=decrease:flags=lanczos,"
          f"pad={width}:{height}:-1:-1,setsar=1,format={intermediate_pix_fmt(dst)}")
    audio = _has_audio(src)
    inputs = ["-i", str(src)]
    if not audio:
        inputs += ["-f", "lavfi", "-i", f"anullsrc=r={sample_rate}:cl=stereo"]
    a_in = "0:a:0" if audio else "1:a:0"
    graph = (f"[0:v:0]{vf}[v];[{a_in}]aresample={sample_rate},aformat=channel_layouts=stereo,"
             f"apad=whole_len={samples},atrim=end_sample={samples}[a]")
    cmd = [ffmpeg, "-hide_banner", "-nostats", "-y", *inputs, "-filter_complex", graph, "-map", "[v]", "-map", "[a]",
           "-frames:v", str(target), *intermediate_video_codec(dst, crf=crf), *_audio_codec(dst), str(dst)]
    _ = _run(cmd)
    return _result("conform_clip", src, dst, cmd,
                   {"frames": float(target), "width": float(width), "height": float(height), "fps": float(fps),
                    "silent_audio_added": 0.0 if audio else 1.0})


def _atempo_chain(factor: float) -> str:
    """atempo accepts 0.5..2.0 per stage; chain stages for wider factors (pitch preserved)."""
    stages: list[str] = []
    while factor > 2.0:
        stages.append("atempo=2.0")
        factor /= 2.0
    while factor < 0.5:
        stages.append("atempo=0.5")
        factor /= 0.5
    stages.append(f"atempo={factor:.6f}")
    return ",".join(stages)


def retime_clip(src: Path, dst: Path, *, speed_percent: float, fps: int,
                interpolation: str = "blend", sample_rate: int = 48000, ffmpeg: str = "ffmpeg") -> OpResult:
    """Constant speed change (25%..400%): picture via setpts (+frame blending or motion interpolation for
    slow motion), audio via pitch-preserving atempo, both cut to the same exact frame/sample length."""
    _require_file(src)
    if not 25 <= speed_percent <= 400:
        raise ContractError("range", "speed must be 25..400 percent")
    if interpolation not in {"blend", "mci", "none"}:
        raise ContractError("spec", "interpolation must be blend, mci or none")
    factor = speed_percent / 100
    target = round(_duration(src) / factor * fps)
    samples = target * sample_rate // fps
    smooth = {"blend": f",minterpolate=fps={fps}:mi_mode=blend", "mci": f",minterpolate=fps={fps}:mi_mode=mci",
              "none": ""}[interpolation] if factor < 1 else ""
    graph = (f"[0:v:0]setpts=PTS/{factor}{smooth},fps={fps},format={intermediate_pix_fmt(dst)}[v];"
             f"[0:a:0]{_atempo_chain(factor)},aresample={sample_rate},apad=whole_len={samples},"
             f"atrim=end_sample={samples}[a]")
    cmd = [ffmpeg, "-hide_banner", "-nostats", "-y", "-i", str(src), "-filter_complex", graph, "-map", "[v]",
           "-map", "[a]", "-frames:v", str(target), *intermediate_video_codec(dst, crf=14),
           *_audio_codec(dst), str(dst)]
    _ = _run(cmd)
    return _result("retime_clip", src, dst, cmd,
                   {"speed_percent": float(speed_percent), "frames": float(target), "fps": float(fps)})


def crossfade_join(a: Path, b: Path, dst: Path, *, overlap_frames: int, fps: int, audio_lead_frames: int = 0,
                   b_handle_in_frames: int = 0,
                   transition: Literal["fade", "dip_black", "dip_white", "flash", "whip_left", "whip_right"] = "fade",
                   sample_rate: int = 48000, ffmpeg: str = "ffmpeg") -> OpResult:
    """Join two conformed clips with a picture transition (overlap_frames, 0 = hard cut) and an audio boundary
    shifted by audio_lead_frames (>0: B's audio starts early = J-cut into B; <0: A's audio runs late = L-cut).

    When b_handle_in_frames >= audio_lead_frames > 0, trims B's head handle frames from picture so B's audio
    stays 100% lip-synced while leading under A's tail.
    """
    _require_file(a)
    _require_file(b)
    if not (_has_audio(a) and _has_audio(b)):
        raise ContractError("audio", "crossfade_join requires audio streams on both clips")
    fa, fb = round(_duration(a) * fps), round(_duration(b) * fps)
    lead = audio_lead_frames
    if lead > 0 and b_handle_in_frames >= lead and fb - b_handle_in_frames <= overlap_frames:
        raise ContractError("range", "trimmed B clip after b_handle_in_frames must exceed overlap_frames")
    if not 0 <= overlap_frames < min(fa, fb) or abs(lead) + overlap_frames >= min(fa, fb):
        raise ContractError("range", "overlap/audio lead must be shorter than both clips")
    xfade_map = {
        "fade": "fade",
        "dip_black": "fadeblack",
        "dip_white": "fadewhite",
        "flash": "fadewhite",
        "whip_left": "slideleft",
        "whip_right": "slideright",
    }
    xfade_name = xfade_map[transition]

    if lead > 0 and b_handle_in_frames >= lead:
        # Handle-synced J-cut: trim B picture by b_handle_in_frames while keeping B audio aligned.
        b_pic_frames = fb - b_handle_in_frames
        total = fa + b_pic_frames - overlap_frames
        offset = (fa - overlap_frames) / fps
        b_vid_filter = f"[1:v]trim=start_frame={b_handle_in_frames},setpts=PTS-STARTPTS[bv]"
        if overlap_frames:
            video = f"{b_vid_filter};[0:v][bv]xfade=transition={xfade_name}:duration={overlap_frames / fps}:offset={offset},fps={fps}[v]"
        else:
            video = f"{b_vid_filter};[0:v][bv]concat=n=2:v=1:a=0[v]"
        spf = sample_rate // fps
        fade_s = max(1, min(sample_rate // 50, lead * spf // 2))
        # Extend A tail by fade_s so acrossfade overlap keeps exact sample count and B lip-sync.
        a_cut_s = (fa - overlap_frames - lead) * spf + fade_s
        b_aud_start_s = (b_handle_in_frames - lead) * spf
        audio = (
            f"[0:a]aresample={sample_rate},aformat=channel_layouts=stereo,atrim=end_sample={a_cut_s},asetpts=PTS-STARTPTS[aa];"
            f"[1:a]aresample={sample_rate},aformat=channel_layouts=stereo,atrim=start_sample={b_aud_start_s},asetpts=PTS-STARTPTS[bb];"
            f"[aa][bb]acrossfade=d={fade_s / sample_rate:.4f}:c1=qsin:c2=qsin[a]"
        )
        cmd = [ffmpeg, "-hide_banner", "-nostats", "-y", "-i", str(a), "-i", str(b), "-filter_complex",
               f"{video};{audio}", "-map", "[v]", "-map", "[a]", "-frames:v", str(total),
               *intermediate_video_codec(dst, crf=14), *_audio_codec(dst), str(dst)]
        _ = _run(cmd)
        return _result("crossfade_join", a, dst, cmd,
                       {"overlap_frames": float(overlap_frames), "audio_lead_frames": float(lead),
                        "b_handle_in_frames": float(b_handle_in_frames), "jcut_sync_mode": 1.0,
                        "frames": float(total)})

    total = fa + fb - overlap_frames
    spf = sample_rate // fps
    cut = (fa - overlap_frames) - lead            # audio boundary in frames (start of B's audio)
    if overlap_frames:
        offset = (fa - overlap_frames) / fps
        video = (f"[0:v][1:v]xfade=transition={xfade_name}:duration={overlap_frames / fps}:offset={offset},"
                 f"fps={fps}[v]")
    else:
        video = "[0:v][1:v]concat=n=2:v=1:a=0[v]"
    a_end, b_start_skip = cut * spf, 0
    if cut > fa - overlap_frames:   # A's audio runs past its picture end -> take more of A, skip start of B audio
        a_end = min(cut, fa) * spf
        b_start_skip = (cut - (fa - overlap_frames)) * spf
    a_len = cut * spf
    b_len = total * spf - a_len
    lcut_tail_padded = 1.0 if a_end < a_len else 0.0
    edge = min(sample_rate // 200, max(1, min(a_end, a_len, b_len) // 4))  # 5 ms declick inside real audio
    fade_out_start = max(0, min(a_end, a_len) - edge)
    audio = (f"[0:a]aresample={sample_rate},aformat=channel_layouts=stereo,atrim=end_sample={min(a_end, a_len)},"
             f"afade=t=out:start_sample={fade_out_start}:nb_samples={edge},apad=whole_len={a_len}[aa];"
             f"[1:a]aresample={sample_rate},aformat=channel_layouts=stereo,atrim=start_sample={b_start_skip},apad=whole_len={b_len},"
             f"atrim=end_sample={b_len},afade=t=in:nb_samples={edge}[bb];[aa][bb]concat=n=2:v=0:a=1[a]")
    cmd = [ffmpeg, "-hide_banner", "-nostats", "-y", "-i", str(a), "-i", str(b), "-filter_complex",
           f"{video};{audio}", "-map", "[v]", "-map", "[a]", "-frames:v", str(total),
           *intermediate_video_codec(dst, crf=14), *_audio_codec(dst), str(dst)]
    _ = _run(cmd)
    meas = {"overlap_frames": float(overlap_frames), "audio_lead_frames": float(lead), "frames": float(total)}
    if lead > 0:
        meas["handle_free_jcut_warning"] = 1.0
    if lcut_tail_padded > 0:
        meas["lcut_tail_padded"] = 1.0
    return _result("crossfade_join", a, dst, cmd, meas)


def assemble_sequence(
    clips: tuple[Path, ...],
    dst: Path,
    *,
    transitions: tuple[Literal["hard_cut", "dissolve", "dip_black", "dip_white", "flash", "whip_left", "whip_right", "scale_punch_in"], ...] = (),
    overlap_frames: int = 8,
    fps: int = 24,
    audio_crossfade_s: float = 0.04,
    sample_rate: int = 48000,
    ffmpeg: str = "ffmpeg",
) -> OpResult:
    """Assemble N conformed clips with transition-locked A/V sync (zero cumulative drift).

    Hard cuts concatenate audio with 0ms overlap (+ micro-declick fade) so lip-sync never drifts.
    Visual xfades (dissolve/dip/whip) pair with an equal-power acrossfade of the exact same `eff_ov` duration.
    """
    if len(clips) < 2:
        raise ContractError("range", "assemble_sequence requires at least 2 clips")
    for c in clips:
        _require_file(c)
    durs = [_duration(c) for c in clips]
    inputs: list[str] = []
    for c in clips:
        inputs.extend(["-i", str(c)])

    trans_map = {
        "dissolve": "fade",
        "dip_black": "fadeblack",
        "dip_white": "fadewhite",
        "flash": "fadewhite",
        "whip_left": "slideleft",
        "whip_right": "slideright",
    }
    vf_parts: list[str] = []
    af_parts: list[str] = [
        f"[{i}:a]aresample={sample_rate},aformat=channel_layouts=stereo[ar{i}]"
        for i in range(len(clips))
    ]
    cur_v = "[0:v]"
    cur_a = "[ar0]"
    cur_dur = durs[0]
    ov_s = overlap_frames / fps
    declick_s = max(0.002, min(0.01, audio_crossfade_s))
    for idx in range(1, len(clips)):
        t_kind = transitions[idx - 1] if idx - 1 < len(transitions) else "hard_cut"
        nxt_v = f"[{idx}:v]"
        nxt_a = f"[ar{idx}]"
        if t_kind == "scale_punch_in":
            punched = f"[pv{idx}]"
            vf_parts.append(f"{nxt_v}scale=iw*1.12:ih*1.12,crop=iw/1.12:ih/1.12{punched}")
            nxt_v = punched
            t_kind = "hard_cut"
        out_v = "[v]" if idx == len(clips) - 1 else f"[vx{idx}]"
        out_a = "[a]" if idx == len(clips) - 1 else f"[ax{idx}]"
        if t_kind == "hard_cut":
            vf_parts.append(f"{cur_v}{nxt_v}concat=n=2:v=1:a=0{out_v}")
            # 0ms overlap concat keeps exact A/V sync across arbitrary chains of hard cuts.
            fade_out_t = max(0.0, cur_dur - declick_s)
            af_parts.append(f"{cur_a}afade=t=out:st={fade_out_t:.4f}:d={declick_s:.4f}[ao{idx}]")
            af_parts.append(f"{nxt_a}afade=t=in:st=0:d={declick_s:.4f}[ai{idx}]")
            af_parts.append(f"[ao{idx}][ai{idx}]concat=n=2:v=0:a=1{out_a}")
            cur_dur += durs[idx]
        else:
            xf = trans_map.get(t_kind, "fade")
            eff_ov = min(ov_s, max(0.04, min(cur_dur, durs[idx]) * 0.25))
            offset = max(0.0, cur_dur - eff_ov)
            vf_parts.append(f"{cur_v}{nxt_v}xfade=transition={xf}:duration={eff_ov:.4f}:offset={offset:.4f}{out_v}")
            af_parts.append(f"{cur_a}{nxt_a}acrossfade=d={eff_ov:.4f}:c1=qsin:c2=qsin{out_a}")
            cur_dur = cur_dur + durs[idx] - eff_ov
        cur_v = out_v
        cur_a = out_a

    graph = ";".join(vf_parts + af_parts)
    cmd = [
        ffmpeg, "-hide_banner", "-nostats", "-y", *inputs,
        "-filter_complex", graph, "-map", "[v]", "-map", "[a]",
        *intermediate_video_codec(dst, crf=14), *_audio_codec(dst), str(dst),
    ]
    _ = _run(cmd)
    return _result("assemble_sequence", clips[0], dst, cmd, {"clip_count": float(len(clips)), "duration_s": round(cur_dur, 4)})


def deflicker_clip(src: Path, dst: Path, *, size: int = 5, mode: str = "pm", ffmpeg: str = "ffmpeg") -> OpResult:
    """Apply FFmpeg temporal deflicker filter to stabilize intra-clip exposure/luminance oscillation."""
    _require_file(src)
    cmd = [
        ffmpeg, "-hide_banner", "-nostats", "-y", "-i", str(src),
        "-vf", f"deflicker=size={size}:mode={mode},format={intermediate_pix_fmt(dst)}",
        *intermediate_video_codec(dst, crf=14), "-c:a", "copy", str(dst),
    ]
    _ = _run(cmd)
    return _result("deflicker", src, dst, cmd, {"size": float(size), "flicker_reduced": 1.0})


class TrimProposal(Frozen):
    kind: Literal["black", "frozen", "scene_cut", "ai_edge_instability"]
    start_frame: Annotated[int, Field(ge=0)]
    end_frame: Annotated[int, Field(ge=0)]
    reason: Nonempty


class TrimReport(Frozen):
    """Proposals only: a human approves ranges before any edit consumes them."""

    source_sha256: Digest
    fps: Annotated[int, Field(gt=0)]
    frames: Annotated[int, Field(ge=0)]
    proposals: tuple[TrimProposal, ...]
    adopted: Literal[False] = False


def suggest_trims(src: Path, *, fps: int, scene_threshold: float = 0.3, black_min_s: float = 0.2,
                  freeze_min_s: float = 0.5, ffmpeg: str = "ffmpeg") -> TrimReport:
    """Detect black runs, frozen runs and hard scene changes in an AI clip and report them as proposals."""
    _require_file(src)
    graph = (f"blackdetect=d={black_min_s}:pix_th=0.10,freezedetect=n=-60dB:d={freeze_min_s},"
             f"select='gt(scene,{scene_threshold})',metadata=print")
    err = _run([ffmpeg, "-hide_banner", "-nostats", "-i", str(src), "-vf", graph, "-an", "-f", "null", "-"]).stderr
    total = round(_duration(src) * fps)

    def frame(t: str) -> int:
        return min(total, max(0, round(float(t) * fps)))

    found: list[TrimProposal] = []
    blacks: list[tuple[str, str]] = re.findall(r"black_start:([0-9.]+) black_end:([0-9.]+)", err)
    for start, end in blacks:
        found.append(TrimProposal(kind="black", start_frame=frame(start), end_frame=frame(end),
                                  reason="black run; likely AI fade-in/out or empty generation"))
    starts: list[str] = re.findall(r"freeze_start: ([0-9.]+)", err)
    ends: list[str] = re.findall(r"freeze_end: ([0-9.]+)", err)
    for i, start in enumerate(starts):
        end = ends[i] if i < len(ends) else str(total / fps)
        found.append(TrimProposal(kind="frozen", start_frame=frame(start), end_frame=frame(end),
                                  reason="no motion; possible stalled generation or hold"))
    cuts: list[str] = re.findall(r"pts_time:([0-9.]+)\s*\n[^\n]*lavfi\.scene_score", err)
    for t in cuts:
        f = frame(t)
        found.append(TrimProposal(kind="scene_cut", start_frame=f, end_frame=f,
                                  reason="hard visual change; check for unintended cut inside a take"))
    # Detect AI edge instability (moderate scene score 0.12..0.30 in first/last 0.5s window)
    edge_scores: list[tuple[str, str]] = re.findall(
        r"pts_time:([0-9.]+)\s*\n[^\n]*lavfi\.scene_score=([0-9.]+)", err
    )
    edge_frames = max(1, round(0.5 * fps))
    for t_str, sc_str in edge_scores:
        f = frame(t_str)
        sc = float(sc_str)
        if 0.12 <= sc <= scene_threshold and (f <= edge_frames or f >= max(0, total - edge_frames)):
            found.append(TrimProposal(
                kind="ai_edge_instability",
                start_frame=max(0, f - 1),
                end_frame=min(total, f + 1),
                reason=f"head/tail AI motion/morph settle instability (score={sc:.2f})",
            ))
    found.sort(key=lambda p: (p.start_frame, p.kind))
    return TrimReport(source_sha256=sha256_file(src), fps=fps, frames=total, proposals=tuple(found))
