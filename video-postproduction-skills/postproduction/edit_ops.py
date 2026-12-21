"""Non-generative local editing operations distilled from open-source video-editing workflows (DES-84).

Covers dead-air silence cut proposals, speech-timed/sidechain music ducking, piecewise speed ramps,
PiP/split-screen/B-roll cutaway compositing, 3-way Lift/Gamma/Gain color grading, HDR-to-SDR
tone-mapping, and safe-zone visual QA contact sheets. All operations preserve DES-76/77 pure
postproduction boundaries (zero external generative AI calls) and return hash-pinned evidence.
"""
import math
from pathlib import Path
import re
import subprocess
import tempfile
from typing import Annotated, Literal, cast

from pydantic import Field

from postproduction.color_ops import color_stats
from postproduction.common import Digest, Frozen, Nonempty
from postproduction.errors import ContractError
from postproduction.finish_ops import (
    OpResult,
    _BT709,  # pyright: ignore[reportPrivateUsage]
    _atempo_chain,  # pyright: ignore[reportPrivateUsage]
    _audio_codec,  # pyright: ignore[reportPrivateUsage]
    _duration,  # pyright: ignore[reportPrivateUsage]
    _even,  # pyright: ignore[reportPrivateUsage]
    _filter_available,  # pyright: ignore[reportPrivateUsage]
    _has_audio,  # pyright: ignore[reportPrivateUsage]
    _probe_streams,  # pyright: ignore[reportPrivateUsage]
    _require_file,  # pyright: ignore[reportPrivateUsage]
    _result,  # pyright: ignore[reportPrivateUsage]
    _run,  # pyright: ignore[reportPrivateUsage]
    _size,  # pyright: ignore[reportPrivateUsage]
    sha256_file,
)

PauseStyle = Literal["youtube", "tight", "podcast"]
PipLayout = Literal["pip_br", "pip_tr", "pip_bl", "pip_tl", "split_v", "split_h", "cutaway"]
TonemapMethod = Literal["hable", "mobius", "reinhard"]
SafeZonePreset = Literal["none", "shorts_9x16", "title_safe_16x9"]

# (min_pause_s, keep_beat_s, min_cut_s) — [craft-convention] defaults from social-media-skills (MIT)
PAUSE_STYLES: dict[str, tuple[float, float, float]] = {
    "youtube": (0.50, 0.30, 0.40),
    "tight": (0.30, 0.22, 0.25),
    "podcast": (0.80, 0.40, 0.60),
}


class SilenceCutProposal(Frozen):
    start_s: float
    end_s: float
    start_frame: Annotated[int, Field(ge=0)]
    end_frame: Annotated[int, Field(ge=0)]
    saved_s: float
    reason: Nonempty


class SilenceReport(Frozen):
    """Dead-air cut proposals only; a human approves ranges and never cuts inside protected speech."""

    source_sha256: Digest
    fps: Annotated[int, Field(gt=0)]
    style: PauseStyle
    noise_db: float
    duration_s: float
    proposals: tuple[SilenceCutProposal, ...]
    total_saved_s: float
    adopted: Literal[False] = False


def _subtract_ranges(
    span: tuple[float, float],
    protected: tuple[tuple[float, float], ...],
) -> list[tuple[float, float]]:
    """Return sub-intervals of `span` that do not intersect any protected range."""
    pieces: list[tuple[float, float]] = [span]
    for pa, pb in sorted(protected):
        if pb <= pa:
            continue
        nxt: list[tuple[float, float]] = []
        for sa, sb in pieces:
            if pb <= sa or pa >= sb:
                nxt.append((sa, sb))
                continue
            if sa < pa:
                nxt.append((sa, pa))
            if sb > pb:
                nxt.append((pb, sb))
        pieces = nxt
    return pieces


def detect_silences(
    src: Path,
    *,
    fps: int,
    style: PauseStyle = "youtube",
    noise_db: float = -38.0,
    protected_ranges: tuple[tuple[float, float], ...] = (),
    ffmpeg: str = "ffmpeg",
) -> SilenceReport:
    """Detect dead-air silence spans via FFmpeg silencedetect and return breath-padded cut proposals."""
    _require_file(src)
    if fps <= 0:
        raise ContractError("spec", "fps must be positive")
    if not _has_audio(src):
        raise ContractError("audio", "detect_silences requires an audio stream")
    min_pause_s, keep_beat_s, min_cut_s = PAUSE_STYLES[style]
    duration = _duration(src)
    total_frames = round(duration * fps)
    err = _run([
        ffmpeg, "-hide_banner", "-nostats", "-i", str(src),
        "-af", f"silencedetect=noise={noise_db:.1f}dB:d={min_pause_s:.3f}",
        "-vn", "-f", "null", "-",
    ]).stderr

    events: list[tuple[str, float]] = []
    for match in re.finditer(r"silence_(start|end):\s*([0-9.]+)", err):
        events.append((match.group(1), float(match.group(2))))

    raw_spans: list[tuple[float, float]] = []
    open_start: float | None = None
    for kind, ts in events:
        if kind == "start" and open_start is None:
            open_start = ts
        elif kind == "end" and open_start is not None:
            raw_spans.append((open_start, min(duration, ts)))
            open_start = None
    if open_start is not None and duration > open_start:
        raw_spans.append((open_start, duration))

    half_beat = keep_beat_s / 2.0
    proposals: list[SilenceCutProposal] = []
    for s_start, s_end in raw_spans:
        cut_a = s_start + half_beat
        cut_b = s_end - half_beat
        if cut_b <= cut_a:
            continue
        for pa, pb in _subtract_ranges((cut_a, cut_b), protected_ranges):
            saved = pb - pa
            if saved < min_cut_s:
                continue
            f_a = min(total_frames, max(0, round(pa * fps)))
            f_b = min(total_frames, max(0, round(pb * fps)))
            proposals.append(SilenceCutProposal(
                start_s=round(pa, 4),
                end_s=round(pb, 4),
                start_frame=f_a,
                end_frame=f_b,
                saved_s=round(saved, 4),
                reason=f"silence >= {min_pause_s:.2f}s at {noise_db:.1f}dB ({style} style, {keep_beat_s:.2f}s beat kept)",
            ))

    total_saved = round(sum(p.saved_s for p in proposals), 4)
    return SilenceReport(
        source_sha256=sha256_file(src),
        fps=fps,
        style=style,
        noise_db=noise_db,
        duration_s=round(duration, 4),
        proposals=tuple(proposals),
        total_saved_s=total_saved,
    )


def _merge_intervals(
    intervals: tuple[tuple[float, float], ...],
    max_s: float,
    merge_gap_s: float,
) -> list[tuple[float, float]]:
    valid: list[tuple[float, float]] = []
    for a, b in intervals:
        ca = max(0.0, a)
        cb = min(max_s, b)
        if cb > ca:
            valid.append((ca, cb))
    if not valid:
        return []
    valid.sort()
    merged: list[tuple[float, float]] = [valid[0]]
    for a, b in valid[1:]:
        pa, pb = merged[-1]
        if a <= pb + merge_gap_s:
            merged[-1] = (pa, max(pb, b))
        else:
            merged.append((a, b))
    return merged


def _audio_out_codec(dst: Path) -> list[str]:
    ext = dst.suffix.lower()
    if ext in (".wav", ".rf64"):
        return ["-c:a", "pcm_s24le"]
    if ext == ".flac":
        return ["-c:a", "flac"]
    return ["-c:a", "aac", "-b:a", "192k"]


def _measure_max_volume_db(path: Path, ffmpeg: str) -> float:
    done = subprocess.run(
        [ffmpeg, "-hide_banner", "-nostats", "-i", str(path), "-af", "volumedetect", "-vn", "-f", "null", "-"],
        capture_output=True, text=True, check=False, timeout=600,
    )
    match = re.search(r"max_volume:\s*(-inf|-?[\d.]+) dB", done.stderr)
    if match is None or match.group(1) == "-inf":
        raise ContractError("audio", f"cannot compute sidechain threshold from silent/unmeasurable voice: {path}")
    return float(match.group(1))


def duck_music(
    voice: Path,
    music: Path,
    dst: Path,
    *,
    speech_ranges: tuple[tuple[float, float], ...] = (),
    depth_db: float = 10.0,
    bed_gain_db: float = -6.0,
    attack_s: float = 0.12,
    release_s: float = 0.70,
    merge_gap_s: float = 0.60,
    sample_rate: int = 48000,
    ffmpeg: str = "ffmpeg",
) -> OpResult:
    """Mix voice over looped 48kHz stereo music using speech-timed envelope ducking (or sidechain fallback)."""
    _require_file(voice)
    _require_file(music)
    if depth_db <= 0 or attack_s <= 0 or release_s <= 0 or merge_gap_s < 0:
        raise ContractError("spec", "ducking depth_db/attack_s/release_s must be > 0 and merge_gap_s >= 0")
    if not _has_audio(voice) or not _has_audio(music):
        raise ContractError("audio", "duck_music requires audio streams in both voice and music")

    voice_dur = _duration(voice)
    eff_merge = max(merge_gap_s, attack_s + release_s)
    merged = _merge_intervals(speech_ranges, voice_dur, eff_merge)
    codec_args = _audio_out_codec(dst)

    if merged:
        drop_frac = 1.0 - math.pow(10.0, -depth_db / 20.0)
        terms = [
            f"between(t,{max(0.0, a - attack_s):.4f},{min(voice_dur, b + release_s):.4f})"
            + f"*min(1,min((t-{a - attack_s:.4f})/{attack_s:.4f},({b + release_s:.4f}-t)/{release_s:.4f}))"
            for a, b in merged
        ]
        env = "+".join(terms)
        vol_expr = f"max(0.01,1-{drop_frac:.6f}*min(1,{env}))"
        graph = (
            f"[0:a]aresample={sample_rate},aformat=channel_layouts=stereo[vo];"
            f"[1:a]aloop=loop=-1:size=2000000000,atrim=duration={voice_dur:.6f},"
            f"aresample={sample_rate},aformat=channel_layouts=stereo,"
            f"volume={bed_gain_db:.2f}dB,volume='{vol_expr}':eval=frame[bed];"
            f"[vo][bed]amix=inputs=2:duration=first:normalize=0,"
            f"alimiter=limit=0.89125:level=false:attack=5:release=50:latency=true[mix]"
        )
        cmd = [
            ffmpeg, "-hide_banner", "-nostats", "-y",
            "-i", str(voice), "-i", str(music),
            "-filter_complex", graph, "-map", "[mix]",
            *codec_args, "-ar", str(sample_rate), str(dst),
        ]
        _ = _run(cmd)
        return _result("duck_music", voice, dst, cmd, {
            "mode_envelope": 1.0,
            "merged_regions": float(len(merged)),
            "depth_db": float(depth_db),
            "bed_gain_db": float(bed_gain_db),
            "duration_s": round(voice_dur, 4),
        })

    peak_db = _measure_max_volume_db(voice, ffmpeg)
    threshold = min(0.5, max(0.005, math.pow(10.0, (peak_db - 13.0) / 20.0)))
    graph = (
        f"[0:a]aresample={sample_rate},aformat=channel_layouts=stereo,asplit=2[vo][sc];"
        f"[1:a]aloop=loop=-1:size=2000000000,atrim=duration={voice_dur:.6f},"
        f"aresample={sample_rate},aformat=channel_layouts=stereo,volume={bed_gain_db:.2f}dB[bed];"
        f"[bed][sc]sidechaincompress=threshold={threshold:.5f}:ratio=4:attack=40:release=500[ducked];"
        f"[vo][ducked]amix=inputs=2:duration=first:normalize=0,"
        f"alimiter=limit=0.89125:level=false:attack=5:release=50:latency=true[mix]"
    )
    cmd = [
        ffmpeg, "-hide_banner", "-nostats", "-y",
        "-i", str(voice), "-i", str(music),
        "-filter_complex", graph, "-map", "[mix]",
        *codec_args, "-ar", str(sample_rate), str(dst),
    ]
    _ = _run(cmd)
    return _result("duck_music", voice, dst, cmd, {
        "mode_envelope": 0.0,
        "sidechain_threshold": round(threshold, 5),
        "depth_db": float(depth_db),
        "bed_gain_db": float(bed_gain_db),
        "duration_s": round(voice_dur, 4),
    })


def speed_ramp(
    src: Path,
    dst: Path,
    *,
    segments: tuple[tuple[float, float, float], ...],
    fps: int,
    sample_rate: int = 48000,
    ffmpeg: str = "ffmpeg",
) -> OpResult:
    """Piecewise speed ramp (start_s, end_s, speed_percent) with pitch-preserved audio locked to CFR frames."""
    _require_file(src)
    if fps <= 0:
        raise ContractError("spec", "fps must be positive")
    if not segments:
        raise ContractError("spec", "speed_ramp requires at least one segment")
    duration = _duration(src)
    prev_end = 0.0
    for start_s, end_s, pct in segments:
        if start_s < -1e-6 or end_s <= start_s or end_s > duration + 0.05:
            raise ContractError("range", f"invalid speed_ramp segment ({start_s}, {end_s}) for duration {duration:.3f}s")
        if start_s < prev_end - 1e-6:
            raise ContractError("range", "speed_ramp segments must be sorted and non-overlapping")
        if not 25.0 <= pct <= 400.0:
            raise ContractError("range", f"speed_ramp percent must be 25..400, got {pct}")
        prev_end = end_s

    has_aud = _has_audio(src)
    v_parts: list[str] = []
    a_parts: list[str] = []
    v_labels: list[str] = []
    a_labels: list[str] = []
    total_frames = 0
    source_span_s = 0.0
    for idx, (start_s, end_s, pct) in enumerate(segments):
        eff_end = min(duration, end_s)
        span = eff_end - start_s
        factor = pct / 100.0
        seg_frames = max(1, round((span / factor) * fps))
        seg_samples = seg_frames * sample_rate // fps
        seg_out_dur = seg_frames / fps
        declick = min(0.004, seg_out_dur / 4.0)
        fade_out_st = max(0.0, seg_out_dur - declick)
        v_parts.append(
            f"[0:v:0]trim=start={start_s:.6f}:end={eff_end:.6f},setpts=(PTS-STARTPTS)/{factor:.6f},"
            + f"fps={fps},trim=end_frame={seg_frames},setpts=PTS-STARTPTS[v{idx}]"
        )
        if has_aud:
            a_parts.append(
                f"[0:a:0]atrim=start={start_s:.6f}:end={eff_end:.6f},asetpts=PTS-STARTPTS,"
                + f"{_atempo_chain(factor)},aresample={sample_rate},aformat=channel_layouts=stereo,"
                + f"apad=whole_len={seg_samples},atrim=end_sample={seg_samples},"
                + f"afade=t=in:st=0:d={declick:.5f},afade=t=out:st={fade_out_st:.5f}:d={declick:.5f},"
                + f"asetpts=PTS-STARTPTS[a{idx}]"
            )
        else:
            a_parts.append(
                f"anullsrc=r={sample_rate}:cl=stereo,atrim=end_sample={seg_samples},asetpts=PTS-STARTPTS[a{idx}]"
            )
        v_labels.append(f"[v{idx}]")
        a_labels.append(f"[a{idx}]")
        total_frames += seg_frames
        source_span_s += span

    n = len(segments)
    graph = ";".join([
        *v_parts,
        *a_parts,
        f"{''.join(v_labels)}concat=n={n}:v=1:a=0,{_BT709},format=yuv420p[v]",
        f"{''.join(a_labels)}concat=n={n}:v=0:a=1[a]",
    ])
    cmd = [
        ffmpeg, "-hide_banner", "-nostats", "-y", "-i", str(src),
        "-filter_complex", graph, "-map", "[v]", "-map", "[a]",
        "-frames:v", str(total_frames),
        "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv",
        *_audio_codec(dst), str(dst),
    ]
    _ = _run(cmd)
    return _result("speed_ramp", src, dst, cmd, {
        "segment_count": float(n),
        "source_span_s": round(source_span_s, 4),
        "frames": float(total_frames),
        "fps": float(fps),
        "output_duration_s": round(total_frames / fps, 4),
    })


def overlay_pip(
    main_src: Path,
    overlay_src: Path,
    dst: Path,
    *,
    layout: PipLayout = "pip_br",
    start_s: float = 0.0,
    end_s: float | None = None,
    scale_ratio: float = 0.28,
    margin_px: int = 36,
    ffmpeg: str = "ffmpeg",
) -> OpResult:
    """Composite secondary visual source onto main A-roll via PiP, split-screen, or full cutaway."""
    _require_file(main_src)
    _require_file(overlay_src)
    if not 0.05 <= scale_ratio <= 0.90:
        raise ContractError("spec", "scale_ratio must be between 0.05 and 0.90")
    main_w, main_h = _size(main_src)
    main_dur = _duration(main_src)
    eff_end = main_dur if end_s is None else min(end_s, main_dur)
    if start_s < 0.0 or eff_end <= start_s:
        raise ContractError("range", f"invalid overlay window [{start_s}, {eff_end}] for duration {main_dur:.3f}s")

    if layout in ("pip_br", "pip_tr", "pip_bl", "pip_tl"):
        ov_w = _even(main_w * scale_ratio)
        coords = {
            "pip_br": f"W-w-{margin_px}:H-h-{margin_px}",
            "pip_tr": f"W-w-{margin_px}:{margin_px}",
            "pip_bl": f"{margin_px}:H-h-{margin_px}",
            "pip_tl": f"{margin_px}:{margin_px}",
        }[layout]
        graph = (
            f"[0:v:0]setsar=1[base];"
            f"[1:v:0]scale={ov_w}:-2:flags=lanczos,setsar=1,setpts=PTS-STARTPTS+{start_s:.6f}/TB[ov];"
            f"[base][ov]overlay={coords}:enable='between(t,{start_s:.6f},{eff_end:.6f})':eof_action=pass,"
            f"{_BT709},format=yuv420p[v]"
        )
    elif layout == "cutaway":
        graph = (
            f"[0:v:0]setsar=1[base];"
            f"[1:v:0]scale={main_w}:{main_h}:force_original_aspect_ratio=decrease:flags=lanczos,"
            f"pad={main_w}:{main_h}:-1:-1,setsar=1,setpts=PTS-STARTPTS+{start_s:.6f}/TB[ov];"
            f"[base][ov]overlay=0:0:enable='between(t,{start_s:.6f},{eff_end:.6f})':eof_action=pass,"
            f"{_BT709},format=yuv420p[v]"
        )
    elif layout == "split_v":
        half_h = _even(main_h / 2.0)
        graph = (
            f"[0:v:0]scale={main_w}:{half_h}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={main_w}:{half_h},setsar=1[top];"
            f"[1:v:0]scale={main_w}:{half_h}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={main_w}:{half_h},setsar=1[bot];"
            f"[top][bot]vstack=inputs=2,{_BT709},format=yuv420p[v]"
        )
    else:
        half_w = _even(main_w / 2.0)
        graph = (
            f"[0:v:0]scale={half_w}:{main_h}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={half_w}:{main_h},setsar=1[lft];"
            f"[1:v:0]scale={half_w}:{main_h}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={half_w}:{main_h},setsar=1[rgt];"
            f"[lft][rgt]hstack=inputs=2,{_BT709},format=yuv420p[v]"
        )

    has_aud = _has_audio(main_src)
    maps = ["-map", "[v]", *(["-map", "0:a:0"] if has_aud else [])]
    audio_args = _audio_codec(dst) if has_aud else ["-an"]
    cmd = [
        ffmpeg, "-hide_banner", "-nostats", "-y",
        "-i", str(main_src), "-i", str(overlay_src),
        "-filter_complex", graph, *maps,
        "-t", f"{main_dur:.6f}",
        "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv",
        *audio_args, str(dst),
    ]
    _ = _run(cmd)
    out_w, out_h = _size(dst)
    return _result("overlay_pip", main_src, dst, cmd, {
        "width": float(out_w),
        "height": float(out_h),
        "start_s": round(start_s, 4),
        "end_s": round(eff_end, 4),
        "scale_ratio": float(scale_ratio),
        "has_audio": 1.0 if has_aud else 0.0,
    })


def color_balance_grade(
    src: Path,
    dst: Path,
    *,
    lift: tuple[float, float, float] = (0.0, 0.0, 0.0),
    gamma: tuple[float, float, float] = (1.0, 1.0, 1.0),
    gain: tuple[float, float, float] = (1.0, 1.0, 1.0),
    contrast: float = 1.0,
    saturation: float = 1.0,
    size: int = 17,
    ffmpeg: str = "ffmpeg",
) -> OpResult:
    """Apply ASC/DaVinci-style 3-way Lift/Gamma/Gain via a 3D .cube LUT plus contrast/saturation."""
    _require_file(src)
    if any(not -0.5 <= v <= 0.5 for v in lift):
        raise ContractError("spec", "lift channels must be within -0.5..0.5")
    if any(not 0.2 <= v <= 3.0 for v in gamma):
        raise ContractError("spec", "gamma channels must be within 0.2..3.0")
    if any(not 0.2 <= v <= 3.0 for v in gain):
        raise ContractError("spec", "gain channels must be within 0.2..3.0")
    if not 0.2 <= contrast <= 2.5 or not 0.0 <= saturation <= 2.5:
        raise ContractError("spec", "contrast must be 0.2..2.5 and saturation must be 0.0..2.5")

    before = color_stats(src)
    rows = ['TITLE "color_balance"', f"LUT_3D_SIZE {size}"]
    denom = float(size - 1)
    for b_idx in range(size):
        for g_idx in range(size):
            for r_idx in range(size):
                vals = (r_idx / denom, g_idx / denom, b_idx / denom)
                out = [
                    math.pow(min(1.0, max(0.0, vals[c] * gain[c] + lift[c] * (1.0 - vals[c]))), 1.0 / gamma[c])
                    for c in range(3)
                ]
                rows.append(f"{out[0]:.6f} {out[1]:.6f} {out[2]:.6f}")

    codec = ["-c:v", "prores_ks", "-profile:v", "3", "-pix_fmt", "yuv422p10le"] if dst.suffix == ".mov" else [
        "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p"
    ]
    with tempfile.TemporaryDirectory() as tmpdir:
        cube = Path(tmpdir) / "grade.cube"
        _ = cube.write_text("\n".join(rows) + "\n", encoding="utf-8")
        vf = f"lut3d=file={cube}:interp=tetrahedral,eq=contrast={contrast:.4f}:saturation={saturation:.4f},{_BT709}"
        cmd = [
            ffmpeg, "-hide_banner", "-nostats", "-y", "-i", str(src), "-vf", vf,
            *codec,
            "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv",
            "-c:a", "copy", str(dst),
        ]
        _ = _run(cmd)
    after = color_stats(dst)
    return _result("color_balance", src, dst, cmd, {
        "luma_before": round(before.lab[0], 3),
        "luma_after": round(after.lab[0], 3),
        "clip_low_pct": round(after.clip_low_pct, 3),
        "clip_high_pct": round(after.clip_high_pct, 3),
        "contrast": float(contrast),
        "saturation": float(saturation),
    })


def tonemap_hdr_to_sdr(
    src: Path,
    dst: Path,
    *,
    method: TonemapMethod = "hable",
    ffmpeg: str = "ffmpeg",
) -> OpResult:
    """Tone-map HDR (PQ/HLG BT.2020) footage to BT.709 SDR; fails honestly if zscale/tonemap is absent."""
    _require_file(src)
    if not (_filter_available(ffmpeg, "zscale") and _filter_available(ffmpeg, "tonemap")):
        raise ContractError("environment", "ffmpeg build lacks zscale/tonemap filters required for HDR-to-SDR")
    probe = _probe_streams(src)
    streams = cast(list[dict[str, object]], probe.get("streams", []))
    videos = [s for s in streams if s.get("codec_type") == "video"]
    if not videos:
        raise ContractError("input", "tonemap_hdr requires a video stream")
    transfer = str(videos[0].get("color_transfer") or "unknown")
    primaries = str(videos[0].get("color_primaries") or "")
    matrix = str(videos[0].get("color_space") or "")
    if transfer not in ("smpte2084", "arib-std-b67"):
        raise ContractError("color", f"tonemap_hdr requires HDR transfer tag (smpte2084 or arib-std-b67), got {transfer!r}")
    pin = primaries if primaries and primaries != "unknown" else "bt2020"
    min_cs = matrix if matrix and matrix != "unknown" else "bt2020nc"
    vf = (
        f"zscale=pin={pin}:tin={transfer}:min={min_cs}:t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,"
        f"tonemap={method}:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p,{_BT709}"
    )
    cmd = [
        ffmpeg, "-hide_banner", "-nostats", "-y", "-i", str(src), "-vf", vf,
        "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv",
        "-c:a", "copy", str(dst),
    ]
    _ = _run(cmd)
    out_w, out_h = _size(dst)
    res = _result("tonemap_hdr", src, dst, cmd, {
        "tonemapped": 1.0,
        "width": float(out_w),
        "height": float(out_h),
    })
    return res.model_copy(update={"details": {"method": method, "source_transfer": transfer}})


def render_contact_sheet(
    src: Path,
    dst: Path,
    *,
    cols: int = 3,
    rows: int = 2,
    tile_width: int = 480,
    safe_zone: SafeZonePreset = "none",
    ffmpeg: str = "ffmpeg",
) -> OpResult:
    """Render a tiled PNG visual QA contact sheet with optional social/broadcast safe-zone overlays."""
    _require_file(src)
    if dst.suffix.lower() != ".png":
        raise ContractError("format", "contact_sheet output must be a .png file")
    if not (1 <= cols <= 8 and 1 <= rows <= 8) or tile_width < 120:
        raise ContractError("spec", "cols/rows must be 1..8 and tile_width >= 120")
    duration = _duration(src)
    tiles = cols * rows
    sample_fps = tiles / max(duration, 0.1)
    safe_filters: list[str] = []
    if safe_zone == "shorts_9x16":
        safe_filters = [
            "drawbox=x=0:y=0:w=iw:h=ih*0.125:color=red@0.25:t=fill",
            "drawbox=x=0:y=ih*0.80:w=iw:h=ih*0.20:color=red@0.25:t=fill",
            "drawbox=x=iw*0.82:y=ih*0.125:w=iw*0.18:h=ih*0.675:color=orange@0.22:t=fill",
        ]
    elif safe_zone == "title_safe_16x9":
        safe_filters = [
            "drawbox=x=iw*0.10:y=ih*0.10:w=iw*0.80:h=ih*0.80:color=lime@0.8:t=2",
        ]
    chain = [f"fps={sample_fps:.6f}", f"scale={tile_width}:-2:flags=lanczos", *safe_filters, f"tile={cols}x{rows}"]
    cmd = [
        ffmpeg, "-hide_banner", "-nostats", "-y", "-i", str(src),
        "-vf", ",".join(chain), "-frames:v", "1", str(dst),
    ]
    _ = _run(cmd)
    sheet_w, sheet_h = _size(dst)
    res = _result("contact_sheet", src, dst, cmd, {
        "tiles": float(tiles),
        "cols": float(cols),
        "rows": float(rows),
        "sheet_width": float(sheet_w),
        "sheet_height": float(sheet_h),
    })
    return res.model_copy(update={"details": {"safe_zone": safe_zone}})
