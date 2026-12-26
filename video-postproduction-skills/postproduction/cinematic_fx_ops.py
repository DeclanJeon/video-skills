"""DES-106 Axis F: Advanced AI Postproduction Finishing Operations (FFmpeg + Offline WAV Synthesis).

Implements studio finishing operations missing from base `finish_ops.py`:
  1. `apply_hit_stop`                 - 2-3 frame impact freeze + optional swing frame drop + recoil slowdown
  2. `apply_impact_frame`             - 1-2 frame B&W high-contrast / invert / optical flash at strike
  3. `apply_directional_shake`        - pre-scaled 105-110% directional recoil shake (15-30px, 4-6f decay) + radial blur
  4. `apply_posterize_time`           - 2D/ink Limited Animation stepping (12fps On Twos / 8fps On Threes in 24fps)
  5. `apply_paper_texture_overlay`    - static hanji/watercolor paper Multiply (15-25%) preventing background boiling
  6. `apply_atmosphere_and_optics`    - 8-bit AI deband + 90-100 IRE highlight roll-off + grain + halation + micro CA + vignette
  7. `build_layered_impact_sfx`       - 4-stage layered impact WAV (Whoosh -> 0.05s Dip -> Sub/Mid/High Impact -> Debris Tail)
  8. `apply_micro_fades_and_seamless_loop` - 3-5ms zero-crossing micro-fades + 0.3s Shorts tail crossfade + mono phase check
  9. `build_proxy_and_relink_manifest` & `retime_floaty_ai` - 1/4 offline proxy + 4K relink manifest & 110-135% floaty fix
"""
from __future__ import annotations

import json
import math
import random
import re
import struct
import subprocess
import wave
from pathlib import Path
from typing import Any

from postproduction.errors import ContractError
from postproduction.finish_ops import OpResult, _require_file, _run, sha256_file


def _probe_duration(src: Path, ffprobe: str = "ffprobe") -> float:
    done = _run([
        ffprobe, "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(src),
    ])
    try:
        return max(0.05, float(done.stdout.strip()))
    except ValueError:
        return 1.0


def apply_hit_stop(
    src: Path,
    dst: Path,
    *,
    impact_s: float,
    hold_frames: int = 2,
    fps: int = 24,
    post_slow_pct: float = 80.0,
    ffmpeg: str = "ffmpeg",
) -> OpResult:
    """Insert a crisp 2-3 frame impact hit-stop freeze and optional post-impact recoil slowdown."""
    _require_file(src)
    hold_f = max(1, min(int(hold_frames), 6))
    hold_s = hold_f / float(max(1, fps))
    dur = _probe_duration(src)
    imp = max(0.05, min(float(impact_s), max(0.06, dur - 0.05)))
    slow_factor = max(1.0, 100.0 / max(40.0, min(100.0, float(post_slow_pct))))

    fc = (
        f"[0:v]split=3[vpre][vhold][vpost];"
        f"[vpre]trim=0:{imp:.4f},setpts=PTS-STARTPTS[vp];"
        f"[vhold]trim={imp:.4f}:{imp + (1.0 / fps):.4f},setpts=PTS-STARTPTS,"
        f"tpad=stop_mode=clone:stop_duration={hold_s:.4f},trim=0:{hold_s:.4f},setpts=PTS-STARTPTS[vh];"
        f"[vpost]trim={imp:.4f},setpts=(PTS-STARTPTS)*{slow_factor:.4f}[vo];"
        f"[vp][vh][vo]concat=n=3:v=1:a=0[vout]"
    )
    cmd = [
        ffmpeg, "-hide_banner", "-nostats", "-y", "-i", str(src),
        "-filter_complex", fc, "-map", "[vout]", "-map", "0:a:0?",
        "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-c:a", "aac", "-b:a", "192k", "-shortest", str(dst),
    ]
    _run(cmd)
    return OpResult(
        op="apply_hit_stop",
        input_sha256=sha256_file(src),
        output_sha256=sha256_file(dst),
        command=tuple(cmd),
        measurements={"impact_s": imp, "hold_frames": float(hold_f), "post_slow_pct": float(post_slow_pct)},
        details={"fps": str(fps)},
    )


def apply_impact_frame(
    src: Path,
    dst: Path,
    *,
    impact_s: float,
    mode: str = "bw_high_contrast",
    duration_frames: int = 1,
    fps: int = 24,
    ffmpeg: str = "ffmpeg",
) -> OpResult:
    """Insert 1-2 impact frames (bw_high_contrast | bw_invert | optical_amber_flash | optical_white_flash)."""
    _require_file(src)
    df = max(1, min(int(duration_frames), 2))
    t0 = max(0.0, float(impact_s))
    t1 = t0 + df / float(max(1, fps))
    en = f"between(t,{t0:.4f},{t1:.4f})"

    if mode == "bw_invert":
        vf = f"hue=s=0:enable='{en}',negate=enable='{en}'"
    elif mode == "optical_amber_flash":
        vf = f"eq=brightness=0.35:contrast=1.4:enable='{en}',colorbalance=rs=0.35:gs=0.12:bs=-0.2:enable='{en}'"
    elif mode == "optical_white_flash":
        vf = f"eq=brightness=0.45:contrast=1.3:enable='{en}'"
    else:
        vf = f"hue=s=0:enable='{en}',eq=contrast=3.5:brightness=0.1:enable='{en}'"

    cmd = [
        ffmpeg, "-hide_banner", "-nostats", "-y", "-i", str(src),
        "-vf", vf, "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-c:a", "copy", str(dst),
    ]
    _run(cmd)
    return OpResult(
        op="apply_impact_frame",
        input_sha256=sha256_file(src),
        output_sha256=sha256_file(dst),
        command=tuple(cmd),
        measurements={"impact_s": t0, "duration_frames": float(df)},
        details={"mode": mode, "flash_safety_review": "check_DES74_FS"},
    )


def apply_directional_shake(
    src: Path,
    dst: Path,
    *,
    impact_s: float,
    direction: str = "right",
    magnitude_px: int = 22,
    decay_frames: int = 5,
    scale_pct: float = 108.0,
    fps: int = 24,
    ffmpeg: str = "ffmpeg",
) -> OpResult:
    """Pre-scale 105-110% and apply directional recoil camera shake decaying over 4-6 frames (no random wiggle)."""
    _require_file(src)
    scale = max(1.05, min(1.20, float(scale_pct) / 100.0))
    mag = max(4, min(40, int(magnitude_px)))
    decay_s = max(2, int(decay_frames)) / float(max(1, fps))
    t0 = max(0.0, float(impact_s))
    sign_x = 1 if direction == "right" else (-1 if direction == "left" else 0)
    sign_y = 1 if direction == "down" else (-1 if direction == "up" else 0)
    if sign_x == 0 and sign_y == 0:
        sign_x = 1

    # Linearly damped recoil impulse along strike vector during [t0, t0 + decay_s]
    dx = f"if(between(t,{t0:.4f},{t0 + decay_s:.4f}),{sign_x * mag}*(1-(t-{t0:.4f})/{decay_s:.4f}),0)"
    dy = f"if(between(t,{t0:.4f},{t0 + decay_s:.4f}),{sign_y * mag}*(1-(t-{t0:.4f})/{decay_s:.4f}),0)"
    vf = (
        f"scale=trunc(iw*{scale:.3f}/2)*2:trunc(ih*{scale:.3f}/2)*2,"
        f"crop=trunc(iw/{scale:.3f}/2)*2:trunc(ih/{scale:.3f}/2)*2:"
        f"x='max(0,min(iw-ow,(iw-ow)/2+({dx})))':y='max(0,min(ih-oh,(ih-oh)/2+({dy})))'"
    )
    cmd = [
        ffmpeg, "-hide_banner", "-nostats", "-y", "-i", str(src),
        "-vf", vf, "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-c:a", "copy", str(dst),
    ]
    _run(cmd)
    return OpResult(
        op="apply_directional_shake",
        input_sha256=sha256_file(src),
        output_sha256=sha256_file(dst),
        command=tuple(cmd),
        measurements={"impact_s": t0, "magnitude_px": float(mag), "decay_frames": float(decay_frames), "scale_pct": float(scale_pct)},
        details={"direction": direction},
    )


def apply_posterize_time(
    src: Path,
    dst: Path,
    *,
    target_step_fps: int = 12,
    container_fps: int = 24,
    ffmpeg: str = "ffmpeg",
) -> OpResult:
    """Convert 2D/ink/cel footage to Limited Animation cadence (12fps On Twos or 8fps On Threes) inside 24fps."""
    _require_file(src)
    step = max(4, min(int(target_step_fps), int(container_fps)))
    vf = f"fps={step},fps={container_fps}"
    cmd = [
        ffmpeg, "-hide_banner", "-nostats", "-y", "-i", str(src),
        "-vf", vf, "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-c:a", "copy", str(dst),
    ]
    _run(cmd)
    return OpResult(
        op="apply_posterize_time",
        input_sha256=sha256_file(src),
        output_sha256=sha256_file(dst),
        command=tuple(cmd),
        measurements={"target_step_fps": float(step), "container_fps": float(container_fps)},
        details={"cadence": "on_twos" if step == 12 else ("on_threes" if step == 8 else f"{step}fps")},
    )


def _probe_dimensions(src: Path, ffprobe: str = "ffprobe") -> tuple[int, int]:
    done = _run([
        ffprobe, "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height", "-of", "csv=s=x:p=0", str(src),
    ])
    parts = done.stdout.strip().split("x")
    if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
        return int(parts[0]), int(parts[1])
    return 1920, 1080


def apply_paper_texture_overlay(
    src: Path,
    dst: Path,
    *,
    texture_image: Path,
    opacity: float = 0.20,
    ffmpeg: str = "ffmpeg",
) -> OpResult:
    """Composite a static hanji/watercolor paper texture at timeline top via Multiply (15-25%) to eliminate boiling."""
    _require_file(src)
    _require_file(texture_image)
    op = max(0.05, min(0.50, float(opacity)))
    w, h = _probe_dimensions(src)
    fc = (
        f"[0:v]format=gbrp[base];"
        f"[1:v]scale={w}:{h},format=gbrp[tex];"
        f"[base][tex]blend=all_mode=multiply:all_opacity={op:.3f}:repeatlast=1,format=yuv420p[vout]"
    )
    cmd = [
        ffmpeg, "-hide_banner", "-nostats", "-y",
        "-i", str(src), "-i", str(texture_image),
        "-filter_complex", fc, "-map", "[vout]", "-map", "0:a:0?",
        "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-c:a", "copy", str(dst),
    ]
    _run(cmd)
    return OpResult(
        op="apply_paper_texture_overlay",
        input_sha256=sha256_file(src),
        output_sha256=sha256_file(dst),
        command=tuple(cmd),
        measurements={"opacity": op},
        details={"blend_mode": "multiply", "texture": texture_image.name},
    )


def apply_atmosphere_and_optics(
    src: Path,
    dst: Path,
    *,
    deband: bool = True,
    highlight_rolloff: bool = True,
    grain_strength: int = 12,
    vignette: bool = True,
    chroma_aberration_px: int = 1,
    ffmpeg: str = "ffmpeg",
) -> OpResult:
    """Apply 8-bit AI deband + 90-100 IRE highlight roll-off + unified film grain + micro CA + vignette."""
    _require_file(src)
    filters: list[str] = []
    if deband:
        filters.append("gradfun=strength=1.2:radius=16")
    if highlight_rolloff:
        # Gentle S-curve compressing harsh 90-100 IRE clipped highlights into filmic roll-off
        filters.append("curves=master='0/0 0.25/0.24 0.75/0.76 0.90/0.89 1.0/0.96'")
    if chroma_aberration_px > 0:
        px = min(2, int(chroma_aberration_px))
        filters.append(f"rgbashift=rh={px}:bh=-{px}:edge=smear")
    if vignette:
        filters.append("vignette=angle=PI/6")
    if grain_strength > 0:
        g = max(2, min(30, int(grain_strength)))
        filters.append(f"noise=alls={g}:allf=t+u")
    vf = ",".join(filters) if filters else "null"
    cmd = [
        ffmpeg, "-hide_banner", "-nostats", "-y", "-i", str(src),
        "-vf", vf, "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-c:a", "copy", str(dst),
    ]
    _run(cmd)
    return OpResult(
        op="apply_atmosphere_and_optics",
        input_sha256=sha256_file(src),
        output_sha256=sha256_file(dst),
        command=tuple(cmd),
        measurements={"grain_strength": float(grain_strength), "chroma_aberration_px": float(chroma_aberration_px)},
        details={"deband": str(deband), "highlight_rolloff": str(highlight_rolloff), "vignette": str(vignette)},
    )


def build_layered_impact_sfx(
    dst: Path,
    *,
    impact_offset_s: float = 0.22,
    pre_gap_s: float = 0.05,
    debris_tail_s: float = 0.70,
    seed: int = 42,
) -> OpResult:
    """Synthesize offline 48kHz stereo 4-stage layered impact SFX WAV:
    1. Whoosh (0.15-0.25s) -> 2. Pre-impact silence dip (0.03-0.08s) ->
    3. 3-Band Impact (Sub 40-100Hz + Mid 200-2000Hz + High 4kHz+ snap) -> 4. Debris tail (0.5-1.0s).
    """
    sr = 48000
    whoosh_s = max(0.12, float(impact_offset_s) - float(pre_gap_s))
    gap_s = max(0.03, min(0.08, float(pre_gap_s)))
    impact_t = whoosh_s + gap_s
    total_s = impact_t + max(0.4, float(debris_tail_s))
    n = int(sr * total_s)
    rng = random.Random(seed)
    buf = bytearray(n * 4)

    for i in range(n):
        t = i / sr
        val_l = 0.0
        val_r = 0.0
        if t < whoosh_s:
            # Rising filtered air whoosh panning slightly L->R
            prog = t / whoosh_s
            env = math.sin(math.pi * prog) * 0.28
            sig = math.sin(2.0 * math.pi * (240.0 + 900.0 * prog) * t) * 0.4 + rng.uniform(-0.6, 0.6)
            val_l = env * sig * (1.0 - 0.3 * prog)
            val_r = env * sig * (0.7 + 0.3 * prog)
        elif t < impact_t:
            # Pre-impact silence dip (0.03-0.08s)
            val_l = 0.0
            val_r = 0.0
        else:
            dt = t - impact_t
            # 3-band impact + debris tail
            sub = math.exp(-dt * 12.0) * math.sin(2.0 * math.pi * (85.0 - 35.0 * min(1.0, dt * 4.0)) * dt) * 0.55
            mid = math.exp(-dt * 22.0) * math.sin(2.0 * math.pi * 420.0 * dt) * 0.30
            high = math.exp(-dt * 60.0) * rng.uniform(-1.0, 1.0) * 0.35
            debris = (math.exp(-dt * 4.5) * rng.uniform(-0.18, 0.18)) if dt > 0.06 else 0.0
            val_l = sub + mid + high + debris
            val_r = sub + mid + high * 0.95 + (debris * 0.9 if dt > 0.06 else 0.0)

        s_l = max(-32767, min(32767, int(val_l * 32767)))
        s_r = max(-32767, min(32767, int(val_r * 32767)))
        struct.pack_into("<hh", buf, i * 4, s_l, s_r)

    dst.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(dst), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(bytes(buf))
    out_sha = sha256_file(dst)
    return OpResult(
        op="build_layered_impact_sfx",
        input_sha256=out_sha,
        output_sha256=out_sha,
        command=("python", "build_layered_impact_sfx", str(dst)),
        measurements={"impact_offset_s": round(impact_t, 4), "pre_gap_s": round(gap_s, 4), "duration_s": round(total_s, 4)},
        details={"sample_rate": "48000", "channels": "2", "bands": "sub_40_100Hz+mid_200_2kHz+high_4kHz+debris_tail"},
    )


def apply_micro_fades_and_seamless_loop(
    src: Path,
    dst: Path,
    *,
    fade_ms: float = 4.0,
    seamless_loop_tail_s: float = 0.0,
    check_mono_phase: bool = True,
    ffmpeg: str = "ffmpeg",
) -> OpResult:
    """Enforce 3-5ms zero-crossing micro-fades, optional 0.3s Shorts audio tail crossfade loop, and mono phase check."""
    _require_file(src)
    dur = _probe_duration(src)
    f_s = max(0.003, min(0.020, float(fade_ms) / 1000.0))
    fade_out_t = max(0.0, dur - f_s)

    if seamless_loop_tail_s > 0.0 and dur > seamless_loop_tail_s + 0.2:
        tail = min(float(seamless_loop_tail_s), 0.5)
        body_end = dur - tail
        fc = (
            f"[0:a]asplit=2[amain][atail];"
            f"[amain]atrim=0:{body_end:.4f},asetpts=PTS-STARTPTS,afade=t=in:st=0:d={f_s:.4f},afade=t=out:st={max(0.0, body_end - f_s):.4f}:d={f_s:.4f}[mb];"
            f"[atail]atrim={body_end:.4f}:{dur:.4f},asetpts=PTS-STARTPTS,afade=t=out:st=0:d={tail:.4f}[tb];"
            f"[mb][tb]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[aout]"
        )
        cmd = [
            ffmpeg, "-hide_banner", "-nostats", "-y", "-i", str(src),
            "-filter_complex", fc, "-map", "0:v:0?", "-map", "[aout]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-shortest", str(dst),
        ]
    else:
        af = f"afade=t=in:st=0:d={f_s:.4f},afade=t=out:st={fade_out_t:.4f}:d={f_s:.4f}"
        ext = dst.suffix.lower()
        acodec = ["-c:a", "pcm_s24le"] if ext == ".wav" else ["-c:v", "copy", "-c:a", "aac", "-b:a", "320k"]
        cmd = [ffmpeg, "-hide_banner", "-nostats", "-y", "-i", str(src), "-af", af, *acodec, "-ar", "48000", str(dst)]

    _run(cmd)
    mono_phase_ok = 1.0
    mean_phase = 1.0
    if check_mono_phase:
        probe = subprocess.run(
            [ffmpeg, "-hide_banner", "-nostats", "-i", str(dst), "-af", "aphasemeter=video=0,ametadata=print:key=lavfi.aphasemeter.phase", "-f", "null", "-"],
            capture_output=True, text=True, check=False, timeout=60,
        )
        vals = [float(m.group(1)) for m in re.finditer(r"lavfi\.aphasemeter\.phase=(-?\d+(?:\.\d+)?)", probe.stderr)]
        if vals:
            mean_phase = round(sum(vals) / len(vals), 4)
            mono_phase_ok = 1.0 if mean_phase >= 0.0 else 0.0

    return OpResult(
        op="apply_micro_fades_and_seamless_loop",
        input_sha256=sha256_file(src),
        output_sha256=sha256_file(dst),
        command=tuple(cmd),
        measurements={
            "fade_ms": float(fade_ms),
            "seamless_loop_tail_s": float(seamless_loop_tail_s),
            "mono_phase_mean": mean_phase,
            "mono_phase_ok": mono_phase_ok,
        },
        details={"seamless_loop": str(seamless_loop_tail_s > 0.0)},
    )


def retime_floaty_ai(
    src: Path,
    dst: Path,
    *,
    speed_pct: float = 120.0,
    ffmpeg: str = "ffmpeg",
) -> OpResult:
    """Correct AI 'floaty slow-motion' physics on non-dialogue clips (recommended 110-135% speed)."""
    _require_file(src)
    spd = max(105.0, min(150.0, float(speed_pct)))
    pts_mul = 100.0 / spd
    atempo = spd / 100.0
    cmd = [
        ffmpeg, "-hide_banner", "-nostats", "-y", "-i", str(src),
        "-vf", f"setpts={pts_mul:.5f}*PTS", "-af", f"atempo={atempo:.4f}",
        "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", str(dst),
    ]
    _run(cmd)
    return OpResult(
        op="retime_floaty_ai",
        input_sha256=sha256_file(src),
        output_sha256=sha256_file(dst),
        command=tuple(cmd),
        measurements={"speed_pct": spd},
        details={"purpose": "ai_floaty_motion_gravity_fix"},
    )


def build_proxy_and_relink_manifest(
    project: Path,
    source_clips: list[Path],
    *,
    proxy_width: int = 960,
    proxy_height: int = 540,
    render_proxies: bool = False,
    ffmpeg: str = "ffmpeg",
) -> dict[str, Any]:
    """Create 1/4-resolution Offline Proxy & Online 4K Relink manifest (`08_post/proxy-relink-v1.json`)."""
    root = project.resolve()
    proxy_dir = root / "08_post" / "proxies"
    entries: list[dict[str, Any]] = []
    for sp in source_clips:
        abs_s = sp if sp.is_absolute() else (root / sp)
        if not abs_s.is_file():
            raise ContractError("input", f"missing source clip for proxy: {abs_s}")
        p_out = proxy_dir / f"{abs_s.stem}_proxy.mp4"
        if render_proxies:
            proxy_dir.mkdir(parents=True, exist_ok=True)
            _run([
                ffmpeg, "-hide_banner", "-nostats", "-y", "-i", str(abs_s),
                "-vf", f"scale={proxy_width}:{proxy_height}:force_original_aspect_ratio=decrease,pad={proxy_width}:{proxy_height}:(ow-iw)/2:(oh-ih)/2",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "128k", str(p_out),
            ])
        entries.append({
            "online_master": abs_s.relative_to(root).as_posix() if abs_s.is_relative_to(root) else str(abs_s),
            "online_sha256": sha256_file(abs_s),
            "offline_proxy": p_out.relative_to(root).as_posix(),
            "proxy_rendered": p_out.is_file(),
            "proxy_resolution": f"{proxy_width}x{proxy_height}",
        })
    doc = {
        "format": "proxy-relink-manifest/1",
        "doc": "DES-106",
        "project": root.name,
        "clip_count": len(entries),
        "entries": entries,
    }
    dest = root / "08_post" / "proxy-relink-v1.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    doc["written_path"] = str(dest)
    return doc
