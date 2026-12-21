"""Canonical P7 postproduction still-motion clip renderer for Tier M hybrid projects (DES-16 / DES-85).

Replaces preproduction-time still-motion baking with a pure non-generative postproduction operation
that renders an approved still panel into a non-silent 48kHz stereo BT.709 clip (satisfying NSV01/NSV02).
"""
from pathlib import Path
from typing import Literal

from postproduction.errors import ContractError
from postproduction.finish_ops import (
    OpResult,
    _BT709,  # pyright: ignore[reportPrivateUsage]
    _audio_codec,  # pyright: ignore[reportPrivateUsage]
    _even,  # pyright: ignore[reportPrivateUsage]
    _require_file,  # pyright: ignore[reportPrivateUsage]
    _result,  # pyright: ignore[reportPrivateUsage]
    _run,  # pyright: ignore[reportPrivateUsage]
    intermediate_pix_fmt,
    intermediate_video_codec,
)

StillMotionKind = Literal["hold", "push_in", "pull_out", "pan_left", "pan_right"]


def render_hybrid_still_clip(
    panel: Path,
    dst: Path,
    *,
    duration_s: float,
    fps: int = 24,
    width: int = 1920,
    height: int = 1080,
    motion: StillMotionKind = "push_in",
    ambient_bed: Path | None = None,
    room_tone_amp: float = 0.008,
    ink_contrast: bool = False,
    sample_rate: int = 48000,
    ffmpeg: str = "ffmpeg",
) -> OpResult:
    """Render a still panel to a non-silent 48kHz stereo BT.709 video clip with optional Ken Burns motion."""
    _require_file(panel)
    if duration_s <= 0 or fps <= 0:
        raise ContractError("spec", "duration_s and fps must be positive")
    out_w = _even(float(width))
    out_h = _even(float(height))
    frames = max(1, round(duration_s * fps))
    last = max(frames - 1, 1)
    if ambient_bed is not None:
        _require_file(ambient_bed)

    cover = (
        f"scale={2 * out_w}:{2 * out_h}:force_original_aspect_ratio=increase:flags=lanczos,"
        + f"crop={2 * out_w}:{2 * out_h},setsar=1"
    )
    if motion == "hold":
        zexpr = f"scale={out_w}:{out_h}:force_original_aspect_ratio=decrease:flags=lanczos,pad={out_w}:{out_h}:-1:-1,setsar=1"
        vf_base = f"{zexpr},fps={fps}"
    elif motion == "push_in":
        vf_base = (
            f"{cover},zoompan=z='1+0.08*on/{last}':x='iw/2-(iw/zoom)/2':y='ih/2-(ih/zoom)/2'"
            + f":d={frames}:s={out_w}x{out_h}:fps={fps}"
        )
    elif motion == "pull_out":
        vf_base = (
            f"{cover},zoompan=z='1.08-0.08*on/{last}':x='iw/2-(iw/zoom)/2':y='ih/2-(ih/zoom)/2'"
            + f":d={frames}:s={out_w}x{out_h}:fps={fps}"
        )
    elif motion == "pan_left":
        vf_base = (
            f"{cover},zoompan=z='1.10':x='(iw-iw/zoom)*(1-on/{last})':y='ih/2-(ih/zoom)/2'"
            + f":d={frames}:s={out_w}x{out_h}:fps={fps}"
        )
    else:
        vf_base = (
            f"{cover},zoompan=z='1.10':x='(iw-iw/zoom)*(on/{last})':y='ih/2-(ih/zoom)/2'"
            + f":d={frames}:s={out_w}x{out_h}:fps={fps}"
        )

    grade = ",eq=contrast=1.10:saturation=0.92" if ink_contrast else ""
    vf = f"{vf_base}{grade},{_BT709},format={intermediate_pix_fmt(dst)}"

    inputs: list[str] = [ffmpeg, "-hide_banner", "-nostats", "-y", "-i", str(panel)]
    if motion == "hold":
        inputs = [ffmpeg, "-hide_banner", "-nostats", "-y", "-loop", "1", "-t", f"{duration_s:.4f}", "-i", str(panel)]

    if ambient_bed is not None:
        inputs += ["-stream_loop", "-1", "-t", f"{duration_s:.4f}", "-i", str(ambient_bed)]
    else:
        amp = max(0.002, min(0.05, room_tone_amp))
        inputs += [
            "-f", "lavfi",
            "-i", f"anoisesrc=color=pink:amplitude={amp:.4f}:sample_rate={sample_rate}:duration={duration_s:.4f}",
        ]

    cmd = [
        *inputs,
        "-vf", vf,
        "-map", "0:v:0", "-map", "1:a:0",
        "-frames:v", str(frames),
        *intermediate_video_codec(dst, crf=16),
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv",
        *_audio_codec(dst), "-ar", str(sample_rate), "-ac", "2", "-shortest", str(dst),
    ]
    _ = _run(cmd)
    res = _result("hybrid_still_clip", panel, dst, cmd, {
        "duration_s": round(duration_s, 4),
        "frames": float(frames),
        "width": float(out_w),
        "height": float(out_h),
        "fps": float(fps),
        "ink_contrast": 1.0 if ink_contrast else 0.0,
    })
    return res.model_copy(update={"details": {"motion": motion, "audio_source": "ambient_bed" if ambient_bed else "pink_room_tone"}})
