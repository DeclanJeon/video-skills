"""Declarative 10-stage non-generative postproduction pipeline runner (DES-85 / DES-86).

Enforces the canonical DES-84/86 ordering in code with 10-bit ProRes 422 HQ `.mov` intermediates:
  1. Per-clip edits (deflicker, camera_zoom_fix, apply_approved_trims, speed_ramp w/ bezier/optical flow)
  2. Conform & skin-safe quantile shot_match
  3. Sequence assembly (assemble_sequence OR handle-synced J/L-cut crossfade_join) + B-roll/PiP overlays
  4. Color balance look + optional 2x2 broadcast diagnostic scopes PNG
  5. Clean 1080p upscale (BEFORE overlays & captions!)
  6. Motion insert alpha compositing (w/ automatic caption bounding-box collision relocation)
  7. Caption burn-in / sidecar (caption_master)
  8. Multi-stem audio mastering (DX + optional room_tone/dialogue_chain, VO, FX, ducked MX, linear stem-sum verify, 2-pass loudnorm)
  9. Delivery encode (encode_delivery with locked PROFILES)
 10. Optional visual contact sheet & multi-track EDL / FCPXML v1.10 / OTIO interchange
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import RootModel

from postproduction.caption_master import caption_master
from postproduction.color_ops import MatchMethod, render_color_scopes, shot_match
from postproduction.common import Digest, Frozen, Nonempty
from postproduction.edit_ops import (
    PipLayout,
    RampCurve,
    SafeZonePreset,
    apply_approved_trims,
    camera_zoom_fix,
    color_balance_grade,
    duck_music,
    overlay_pip,
    render_contact_sheet,
    render_ducked_music_stem,
    speed_ramp,
)
from postproduction.errors import ContractError
from postproduction.files import confined_path
from postproduction.finish_ops import (
    PROFILES,
    OpResult,
    _duration,  # pyright: ignore[reportPrivateUsage]
    _has_audio,  # pyright: ignore[reportPrivateUsage]
    _run,  # pyright: ignore[reportPrivateUsage]
    _size,  # pyright: ignore[reportPrivateUsage]
    assemble_sequence,
    conform_clip,
    crossfade_join,
    deflicker_clip,
    dialogue_chain,
    encode_delivery,
    normalize_loudness,
    room_tone_fill,
    sha256_file,
    upscale_video,
    verify_stem_sum,
)
from postproduction.motion_inserts import InsertAnchor, InsertArchetype, composite_motion_insert, required_hold_s
from postproduction.otio_multitrack import (
    MultiTrackSpec,
    NleClip,
    NleMarker,
    NleTrack,
    NleTransition,
    export_edl,
    export_fcpxml,
    export_otio_multitrack,
)
from postproduction.speech_align import detect_insert_caption_collisions, extract_speech_ranges
from postproduction.subtitles import SubCue

TransitionKind = Literal[
    "hard_cut", "dissolve", "dip_black", "dip_white", "flash", "whip_left", "whip_right", "scale_punch_in"
]
JoinTransitionKind = Literal["fade", "dip_black", "dip_white", "flash", "whip_left", "whip_right"]


class _Cues(RootModel[tuple[SubCue, ...]]):
    pass


class ClipEditStep(Frozen):
    deflicker_size: int | None = None
    handle_in_frames: int = 0
    zoom_scale: float | None = None
    remove_ranges: tuple[tuple[float, float], ...] = ()
    protected_ranges: tuple[tuple[float, float], ...] = ()
    ramp_segments: tuple[tuple[float, float, float], ...] = ()
    ramp_curve: RampCurve = "step"
    ramp_optical_flow: bool = False


class JoinLeadStep(Frozen):
    after_clip_index: int
    overlap_frames: int = 0
    audio_lead_frames: int = 0
    transition: JoinTransitionKind = "fade"


class BrollOverlayStep(Frozen):
    media: Nonempty
    layout: PipLayout = "cutaway"
    start_s: float = 0.0
    end_s: float | None = None
    scale_ratio: float = 0.28
    margin_px: int = 36


class TimedAudioEvent(Frozen):
    media: Nonempty
    start_s: float = 0.0
    gain_db: float = 0.0


class InsertOverlayStep(Frozen):
    archetype: InsertArchetype
    title: Nonempty
    subtitle: str = ""
    items: tuple[str, ...] = ()
    start_s: float = 0.0
    duration_s: float | None = None
    accent_hex: str = "#38bdf8"
    anchor: InsertAnchor = "auto"
    allow_short_hold: bool = False


class ColorBalanceStep(Frozen):
    lift: tuple[float, float, float] = (0.0, 0.0, 0.0)
    gamma: tuple[float, float, float] = (1.0, 1.0, 1.0)
    gain: tuple[float, float, float] = (1.0, 1.0, 1.0)
    contrast: float = 1.0
    saturation: float = 1.0


class PostPipelineSpec(Frozen):
    clips: tuple[Nonempty, ...]
    work_dir: Nonempty
    output: Nonempty
    profile: Nonempty = "youtube_1080p"
    fps: int = 24
    clip_edits: dict[str, ClipEditStep] = {}
    transitions: tuple[TransitionKind, ...] = ()
    join_leads: tuple[JoinLeadStep, ...] = ()
    broll_overlays: tuple[BrollOverlayStep, ...] = ()
    shot_match_ref_index: int | None = None
    shot_match_method: MatchMethod = "quantile_skin_safe"
    color_balance: ColorBalanceStep | None = None
    scopes_png: Nonempty | None = None
    upscale_1080p: bool = True
    inserts: tuple[InsertOverlayStep, ...] = ()
    cues_json: Nonempty | None = None
    burn_captions: bool = False
    auto_avoid_caption_collision: bool = True
    polish_dialogue: bool = False
    room_tone: Nonempty | None = None
    room_tone_gaps: tuple[tuple[float, float], ...] = ()
    narration_cues: tuple[TimedAudioEvent, ...] = ()
    sfx_cues: tuple[TimedAudioEvent, ...] = ()
    music: Nonempty | None = None
    speech_ranges: tuple[tuple[float, float], ...] = ()
    auto_extract_speech_ranges: bool = False
    duck_depth_db: float = 10.0
    bed_gain_db: float = -6.0
    normalize_lufs: float | None = -14.0
    true_peak_dbtp: float = -1.0
    export_stems_dir: Nonempty | None = None
    contact_sheet_png: Nonempty | None = None
    safe_zone: SafeZonePreset = "none"
    edl_output: Nonempty | None = None
    fcpxml_output: Nonempty | None = None
    otio_output: Nonempty | None = None
    markers: tuple[NleMarker, ...] = ()


class PostPipelineReport(Frozen):
    output: Nonempty
    output_sha256: Digest
    stage_names: tuple[Nonempty, ...]
    evidence: tuple[OpResult, ...]
    stems: tuple[Nonempty, ...] = ()
    contact_sheet: str | None = None
    scopes: str | None = None
    edl: str | None = None
    fcpxml: str | None = None
    otio: str | None = None


def _extract_wav(src: Path, dst: Path, ffmpeg: str = "ffmpeg") -> OpResult:
    in_sha = sha256_file(src)
    cmd = [
        ffmpeg, "-hide_banner", "-nostats", "-y", "-i", str(src),
        "-vn", "-c:a", "pcm_s24le", "-ar", "48000", "-ac", "2", str(dst),
    ]
    _ = _run(cmd)
    return OpResult(
        op="extract_audio", input_sha256=in_sha, output_sha256=sha256_file(dst),
        command=tuple(cmd), measurements={"extracted": 1.0},
    )


def _mux_audio(video: Path, audio: Path, dst: Path, ffmpeg: str = "ffmpeg") -> OpResult:
    in_sha = sha256_file(video)
    cmd = [
        ffmpeg, "-hide_banner", "-nostats", "-y",
        "-i", str(video), "-i", str(audio),
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy", "-c:a", "pcm_s24le", "-ar", "48000", "-ac", "2",
        "-shortest", str(dst),
    ]
    _ = _run(cmd)
    return OpResult(
        op="mux_audio", input_sha256=in_sha, output_sha256=sha256_file(dst),
        command=tuple(cmd), measurements={"muxed": 1.0},
    )


def _render_timed_stem(
    root: Path,
    events: tuple[TimedAudioEvent, ...],
    dst: Path,
    *,
    duration_s: float,
    sample_rate: int = 48000,
    ffmpeg: str = "ffmpeg",
) -> OpResult:
    """Place timed mono/stereo audio cues onto a full-length 48kHz stereo PCM stem."""
    samples = max(1, round(duration_s * sample_rate))
    inputs: list[str] = []
    parts: list[str] = []
    labels: list[str] = []
    first_sha = sha256_file(confined_path(root, events[0].media))
    for idx, ev in enumerate(events):
        p = confined_path(root, ev.media)
        inputs.extend(["-i", str(p)])
        delay_ms = max(0, int(round(ev.start_s * 1000.0)))
        parts.append(
            f"[{idx}:a]aresample={sample_rate},aformat=channel_layouts=stereo,"
            + f"volume={ev.gain_db:.2f}dB,adelay={delay_ms}|{delay_ms}[e{idx}]"
        )
        labels.append(f"[e{idx}]")
    if len(labels) == 1:
        tail = f"{labels[0]}apad=whole_len={samples},atrim=end_sample={samples}[stem]"
    else:
        tail = (
            f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0:duration=longest,"
            + f"apad=whole_len={samples},atrim=end_sample={samples}[stem]"
        )
    graph = ";".join([*parts, tail])
    cmd = [
        ffmpeg, "-hide_banner", "-nostats", "-y", *inputs,
        "-filter_complex", graph, "-map", "[stem]",
        "-c:a", "pcm_s24le", "-ar", str(sample_rate), "-ac", "2", str(dst),
    ]
    _ = _run(cmd)
    return OpResult(
        op="render_stem", input_sha256=first_sha, output_sha256=sha256_file(dst),
        command=tuple(cmd), measurements={"events": float(len(events)), "duration_s": round(duration_s, 4)},
    )


def _sum_stems(stems: tuple[Path, ...], dst: Path, *, sample_rate: int = 48000, ffmpeg: str = "ffmpeg") -> OpResult:
    """Linearly sum full-length stems (`amix normalize=0`, 32-bit float PCM for exact residual verification)."""
    inputs: list[str] = []
    labels: list[str] = []
    for idx, sp in enumerate(stems):
        inputs.extend(["-i", str(sp)])
        labels.append(f"[{idx}:a]")
    if len(stems) == 1:
        cmd = [
            ffmpeg, "-hide_banner", "-nostats", "-y", *inputs,
            "-c:a", "pcm_f32le", "-ar", str(sample_rate), "-ac", "2", str(dst),
        ]
    else:
        graph = f"{''.join(labels)}amix=inputs={len(stems)}:normalize=0:duration=first[mix]"
        cmd = [
            ffmpeg, "-hide_banner", "-nostats", "-y", *inputs,
            "-filter_complex", graph, "-map", "[mix]",
            "-c:a", "pcm_f32le", "-ar", str(sample_rate), "-ac", "2", str(dst),
        ]
    _ = _run(cmd)
    return OpResult(
        op="sum_stems", input_sha256=sha256_file(stems[0]), output_sha256=sha256_file(dst),
        command=tuple(cmd), measurements={"stems": float(len(stems))},
    )


def _merge_speech_intervals(ranges: list[tuple[float, float]]) -> tuple[tuple[float, float], ...]:
    if not ranges:
        return ()
    ordered = sorted((a, b) for a, b in ranges if b > a)
    if not ordered:
        return ()
    merged: list[tuple[float, float]] = [ordered[0]]
    for a, b in ordered[1:]:
        pa, pb = merged[-1]
        if a <= pb + 0.15:
            merged[-1] = (pa, max(pb, b))
        else:
            merged.append((a, b))
    return tuple(merged)


def run_post_pipeline(root: Path, spec: PostPipelineSpec, *, ffmpeg: str = "ffmpeg") -> PostPipelineReport:
    if not spec.clips:
        raise ContractError("spec", "PostPipelineSpec requires at least one clip")
    profile = PROFILES.get(spec.profile)
    if profile is None:
        raise ContractError("spec", f"unknown profile {spec.profile!r}; choose one of {sorted(PROFILES)}")

    work = confined_path(root, spec.work_dir)
    work.mkdir(parents=True, exist_ok=True)
    out_path = confined_path(root, spec.output)
    if out_path.exists():
        raise ContractError("output", f"refusing to overwrite existing output: {out_path}")
    if not out_path.parent.is_dir():
        raise ContractError("output", f"output directory must exist: {out_path.parent}")

    evidence: list[OpResult] = []
    stages: list[str] = []
    seq_w = profile.width or 1920
    seq_h = profile.height or 1080

    # 1. Per-clip edits + 10-bit ProRes 422 HQ conform
    prepared: list[Path] = []
    clip_handles: list[int] = []
    v1_clips: list[NleClip] = []
    for idx, rel in enumerate(spec.clips):
        cur = confined_path(root, rel)
        edit = spec.clip_edits.get(rel) or spec.clip_edits.get(str(idx))
        clip_handles.append(edit.handle_in_frames if edit is not None else 0)
        if edit is not None:
            if edit.deflicker_size is not None:
                df_out = work / f"c{idx:02d}_deflicker.mov"
                evidence.append(deflicker_clip(cur, df_out, size=edit.deflicker_size, ffmpeg=ffmpeg))
                cur = df_out
                stages.append(f"deflicker:{idx}")
            if edit.zoom_scale is not None:
                z_out = work / f"c{idx:02d}_zoom.mov"
                evidence.append(camera_zoom_fix(cur, z_out, scale=edit.zoom_scale, fps=spec.fps, ffmpeg=ffmpeg))
                cur = z_out
                stages.append(f"zoom_fix:{idx}")
            if edit.remove_ranges:
                t_out = work / f"c{idx:02d}_trim.mov"
                evidence.append(apply_approved_trims(
                    cur, t_out, remove_ranges=edit.remove_ranges, fps=spec.fps,
                    protected_ranges=edit.protected_ranges, ffmpeg=ffmpeg,
                ))
                cur = t_out
                stages.append(f"trim:{idx}")
            if edit.ramp_segments:
                r_out = work / f"c{idx:02d}_ramp.mov"
                evidence.append(speed_ramp(
                    cur, r_out, segments=edit.ramp_segments, fps=spec.fps,
                    curve=edit.ramp_curve, optical_flow=edit.ramp_optical_flow, ffmpeg=ffmpeg,
                ))
                cur = r_out
                stages.append(f"speed_ramp:{idx}")

        frames = max(1, round(_duration(cur) * spec.fps))
        v1_clips.append(NleClip(name=Path(rel).stem, media=rel, media_frames=frames, start_frame=0, frames=frames))
        conf = work / f"c{idx:02d}_conf.mov"
        evidence.append(conform_clip(cur, conf, width=seq_w, height=seq_h, fps=spec.fps, ffmpeg=ffmpeg))
        prepared.append(conf)
    stages.append("conform")

    # 2. Optional skin-safe quantile shot_match before sequence assembly
    if spec.shot_match_ref_index is not None and len(prepared) >= 2:
        ref_idx = spec.shot_match_ref_index
        if not 0 <= ref_idx < len(prepared):
            raise ContractError("spec", f"shot_match_ref_index {ref_idx} out of range")
        ref_clip = prepared[ref_idx]
        matched: list[Path] = []
        for idx, cp in enumerate(prepared):
            if idx == ref_idx:
                matched.append(cp)
                continue
            m_out = work / f"c{idx:02d}_match.mov"
            m_lut = work / f"c{idx:02d}_match.cube"
            try:
                evidence.append(shot_match(ref_clip, cp, m_out, m_lut, method=spec.shot_match_method))
                matched.append(m_out)
            except ContractError:
                matched.append(cp)
        prepared = matched
        stages.append("shot_match")

    # 3. Sequence assembly (handle-synced J/L-cut crossfade_join when join_leads supplied)
    v1_transitions: list[NleTransition] = []
    if len(prepared) == 1:
        cur_vid = prepared[0]
    elif spec.join_leads:
        lead_map = {jl.after_clip_index: jl for jl in spec.join_leads}
        acc_vid = prepared[0]
        for idx in range(1, len(prepared)):
            jl = lead_map.get(idx - 1)
            j_out = work / f"join_{idx:02d}.mov"
            if jl is not None:
                b_handle = clip_handles[idx] if idx < len(clip_handles) else 0
                evidence.append(crossfade_join(
                    acc_vid, prepared[idx], j_out,
                    overlap_frames=jl.overlap_frames,
                    fps=spec.fps,
                    audio_lead_frames=jl.audio_lead_frames,
                    b_handle_in_frames=b_handle,
                    transition=jl.transition,
                    ffmpeg=ffmpeg,
                ))
                if jl.overlap_frames > 0:
                    half = max(1, jl.overlap_frames // 2)
                    v1_transitions.append(NleTransition(
                        after_clip_index=idx - 1,
                        name="Dip_To_Black" if jl.transition == "dip_black" else "SMPTE_Dissolve",
                        in_offset_frames=half,
                        out_offset_frames=max(1, jl.overlap_frames - half),
                    ))
            else:
                evidence.append(crossfade_join(
                    acc_vid, prepared[idx], j_out, overlap_frames=0, fps=spec.fps, audio_lead_frames=0, ffmpeg=ffmpeg,
                ))
            acc_vid = j_out
        cur_vid = acc_vid
        stages.append("join_leads")
    else:
        cur_vid = work / "assembled.mov"
        evidence.append(assemble_sequence(
            tuple(prepared), cur_vid, transitions=spec.transitions, fps=spec.fps, ffmpeg=ffmpeg,
        ))
        for t_idx, t_name in enumerate(spec.transitions):
            if t_name != "hard_cut" and t_name != "scale_punch_in" and t_idx < len(v1_clips) - 1:
                v1_transitions.append(NleTransition(
                    after_clip_index=t_idx,
                    name="Dip_To_Black" if t_name == "dip_black" else "SMPTE_Dissolve",
                    in_offset_frames=4,
                    out_offset_frames=4,
                ))
    stages.append("assemble")

    # 3b. B-roll cutaway / PiP overlays (V2)
    v2_clips: list[NleClip] = []
    main_dur_f = max(1, round(_duration(cur_vid) * spec.fps))
    for b_idx, br in enumerate(spec.broll_overlays):
        br_path = confined_path(root, br.media)
        br_out = work / f"broll_{b_idx:02d}.mov"
        evidence.append(overlay_pip(
            cur_vid, br_path, br_out,
            layout=br.layout, start_s=br.start_s, end_s=br.end_s,
            scale_ratio=br.scale_ratio, margin_px=br.margin_px, ffmpeg=ffmpeg,
        ))
        br_dur = _duration(br_path)
        br_frames = max(1, round(br_dur * spec.fps))
        start_f = max(0, round(br.start_s * spec.fps))
        end_f = min(main_dur_f, round((br.end_s if br.end_s is not None else br.start_s + br_dur) * spec.fps))
        use_frames = max(1, min(br_frames, end_f - start_f))
        v2_clips.append(NleClip(
            name=br_path.stem,
            media=br.media,
            media_frames=br_frames,
            start_frame=0,
            frames=use_frames,
            record_in_frame=start_f,
        ))
        cur_vid = br_out
        stages.append(f"broll:{b_idx}")

    # 4. Shared color balance look + optional diagnostic scopes PNG
    if spec.color_balance is not None:
        cb_out = work / "graded.mov"
        evidence.append(color_balance_grade(
            cur_vid, cb_out,
            lift=spec.color_balance.lift, gamma=spec.color_balance.gamma, gain=spec.color_balance.gain,
            contrast=spec.color_balance.contrast, saturation=spec.color_balance.saturation, ffmpeg=ffmpeg,
        ))
        cur_vid = cb_out
        stages.append("color_balance")

    scopes_rel: str | None = None
    if spec.scopes_png is not None:
        scopes_path = confined_path(root, spec.scopes_png)
        scopes_path.parent.mkdir(parents=True, exist_ok=True)
        evidence.append(render_color_scopes(cur_vid, scopes_path, ffmpeg=ffmpeg))
        scopes_rel = spec.scopes_png
        stages.append("color_scopes")

    # 5. Clean 1080p upscale BEFORE overlays and captions (skip no-op when already >= canvas)
    if spec.upscale_1080p and profile.width is not None and profile.height is not None:
        cur_w, cur_h = _size(cur_vid)
        if cur_w < profile.width or cur_h < profile.height:
            up_out = work / "upscaled_1080p.mov"
            evidence.append(upscale_video(
                cur_vid, up_out, canvas_width=profile.width, canvas_height=profile.height, ffmpeg=ffmpeg,
            ))
            cur_vid = up_out
            stages.append("upscale_1080p")

    # Load cues once if present (for collision guard + captions)
    loaded_cues: tuple[SubCue, ...] = ()
    if spec.cues_json is not None:
        loaded_cues = _Cues.model_validate_json(confined_path(root, spec.cues_json).read_bytes()).root

    # 6. Motion inserts (with automatic caption bounding-box collision relocation)
    relocated_anchors: dict[int, InsertAnchor] = {}
    if spec.inserts and loaded_cues and spec.auto_avoid_caption_collision:
        cw, ch = _size(cur_vid)
        ins_dicts = tuple(
            {
                "archetype": ins.archetype,
                "anchor": ins.anchor,
                "items": ins.items,
                "start_s": ins.start_s,
                "duration_s": (
                    ins.duration_s
                    if ins.duration_s is not None
                    else required_hold_s(ins.archetype, ins.title, ins.subtitle, ins.items)
                ),
            }
            for ins in spec.inserts
        )
        for col in detect_insert_caption_collisions(ins_dicts, loaded_cues, width=cw, height=ch, fps=spec.fps):
            i_idx = int(str(col["insert_index"]))
            if spec.inserts[i_idx].anchor in ("auto", "bottom"):
                relocated_anchors[i_idx] = "top"
                stages.append(f"collision_avoid:{i_idx}")

    for i_idx, ins in enumerate(spec.inserts):
        ins_out = work / f"ins_{i_idx:02d}.mov"
        eff_anchor = relocated_anchors.get(i_idx, ins.anchor)
        evidence.append(composite_motion_insert(
            cur_vid, ins_out,
            archetype=ins.archetype, title=ins.title, subtitle=ins.subtitle, items=ins.items,
            start_s=ins.start_s, duration_s=ins.duration_s, accent_hex=ins.accent_hex,
            anchor=eff_anchor, allow_short_hold=ins.allow_short_hold, ffmpeg=ffmpeg,
        ))
        cur_vid = ins_out
        stages.append(f"insert:{ins.archetype}")

    # 7. Captions (after upscale & inserts!) — caption_master exports format=h264 (.mp4).
    # When burn_captions is False, keep the 10-bit ProRes master untouched and publish only the .srt sidecar.
    if spec.cues_json is not None:
        cap_out = work / "captioned.mp4"
        cap_rep = caption_master(cur_vid, loaded_cues, cap_out, fps=spec.fps, sidecar="srt", burn=spec.burn_captions)
        evidence.append(OpResult(
            op="caption_master", input_sha256=cap_rep.input_sha256, output_sha256=cap_rep.output_sha256,
            command=cap_rep.command, measurements=cap_rep.measurements,
        ))
        if spec.burn_captions:
            cur_vid = cap_out
        else:
            side_src = cap_out.with_suffix(".srt")
            if side_src.is_file():
                _ = side_src.replace(out_path.with_suffix(".srt"))
        stages.append("captions")

    # 8. Multi-stem audio mastering (DX + VO + FX + ducked MX + verify_stem_sum + 2-pass loudnorm)
    exported_stems: list[str] = []
    dx_clips: list[NleClip] = []
    vo_clips: list[NleClip] = []
    fx_clips: list[NleClip] = []
    mx_clips: list[NleClip] = []
    use_multistem = bool(
        spec.narration_cues
        or spec.sfx_cues
        or spec.export_stems_dir is not None
        or spec.polish_dialogue
        or spec.room_tone is not None
    )
    need_audio = _has_audio(cur_vid) and (use_multistem or spec.music is not None or spec.normalize_lufs is not None)
    if need_audio:
        vid_dur = _duration(cur_vid)
        total_f = max(1, round(vid_dur * spec.fps))
        stems_dir = confined_path(root, spec.export_stems_dir) if spec.export_stems_dir is not None else work / "stems"
        stems_dir.mkdir(parents=True, exist_ok=True)
        dx_wav = stems_dir / "DX.wav"
        evidence.append(_extract_wav(cur_vid, dx_wav, ffmpeg=ffmpeg))

        if spec.room_tone is not None and spec.room_tone_gaps:
            rt_out = work / "dx_roomtone.wav"
            evidence.append(room_tone_fill(
                dx_wav, confined_path(root, spec.room_tone), rt_out, gaps=spec.room_tone_gaps, ffmpeg=ffmpeg,
            ))
            _ = rt_out.replace(dx_wav)
            stages.append("room_tone_fill")
        if spec.polish_dialogue:
            pol_out = work / "dx_polish.wav"
            evidence.append(dialogue_chain(dx_wav, pol_out, ffmpeg=ffmpeg))
            _ = pol_out.replace(dx_wav)
            stages.append("dialogue_chain")

        if use_multistem:
            active_stems: list[Path] = [dx_wav]
            dx_rel = (dx_wav.relative_to(root).as_posix() if dx_wav.is_relative_to(root) else str(dx_wav))
            exported_stems.append(dx_rel)
            dx_clips.append(NleClip(name="DX_STEM", media=dx_rel, media_frames=total_f, start_frame=0, frames=total_f))

            speech_pool: list[tuple[float, float]] = list(spec.speech_ranges)
            if spec.auto_extract_speech_ranges and not spec.speech_ranges:
                speech_pool.extend(extract_speech_ranges(dx_wav, ffmpeg=ffmpeg))

            if spec.narration_cues:
                vo_wav = stems_dir / "VO.wav"
                evidence.append(_render_timed_stem(root, spec.narration_cues, vo_wav, duration_s=vid_dur, ffmpeg=ffmpeg))
                if spec.polish_dialogue:
                    vo_pol = work / "vo_polish.wav"
                    evidence.append(dialogue_chain(vo_wav, vo_pol, ffmpeg=ffmpeg))
                    _ = vo_pol.replace(vo_wav)
                if spec.auto_extract_speech_ranges and not spec.speech_ranges:
                    speech_pool.extend(extract_speech_ranges(vo_wav, ffmpeg=ffmpeg))
                active_stems.append(vo_wav)
                vo_rel = (vo_wav.relative_to(root).as_posix() if vo_wav.is_relative_to(root) else str(vo_wav))
                exported_stems.append(vo_rel)
                vo_clips.append(NleClip(name="VO_STEM", media=vo_rel, media_frames=total_f, start_frame=0, frames=total_f))
                stages.append("vo_stem")

            if spec.sfx_cues:
                fx_wav = stems_dir / "FX.wav"
                evidence.append(_render_timed_stem(root, spec.sfx_cues, fx_wav, duration_s=vid_dur, ffmpeg=ffmpeg))
                active_stems.append(fx_wav)
                fx_rel = (fx_wav.relative_to(root).as_posix() if fx_wav.is_relative_to(root) else str(fx_wav))
                exported_stems.append(fx_rel)
                fx_clips.append(NleClip(name="FX_STEM", media=fx_rel, media_frames=total_f, start_frame=0, frames=total_f))
                stages.append("fx_stem")

            eff_speech = _merge_speech_intervals(speech_pool)
            if spec.music is not None:
                mx_wav = stems_dir / "MX.wav"
                evidence.append(render_ducked_music_stem(
                    confined_path(root, spec.music), mx_wav,
                    duration_s=vid_dur, speech_ranges=eff_speech,
                    depth_db=spec.duck_depth_db, bed_gain_db=spec.bed_gain_db, ffmpeg=ffmpeg,
                ))
                active_stems.append(mx_wav)
                mx_rel = (mx_wav.relative_to(root).as_posix() if mx_wav.is_relative_to(root) else str(mx_wav))
                exported_stems.append(mx_rel)
                mx_clips.append(NleClip(name="MX_STEM", media=mx_rel, media_frames=total_f, start_frame=0, frames=total_f))
                stages.append("mx_stem")

            sum_wav = work / "stems_sum.wav"
            evidence.append(_sum_stems(tuple(active_stems), sum_wav, ffmpeg=ffmpeg))
            evidence.append(verify_stem_sum(tuple(active_stems), sum_wav, ffmpeg=ffmpeg))
            stages.append("verify_stem_sum")
            cur_aud = sum_wav
        else:
            cur_aud = dx_wav
            eff_speech = spec.speech_ranges
            if spec.auto_extract_speech_ranges and not eff_speech:
                eff_speech = extract_speech_ranges(dx_wav, ffmpeg=ffmpeg)
            if spec.music is not None:
                duck_out = work / "audio_ducked.wav"
                evidence.append(duck_music(
                    cur_aud, confined_path(root, spec.music), duck_out,
                    speech_ranges=eff_speech, depth_db=spec.duck_depth_db,
                    bed_gain_db=spec.bed_gain_db, ffmpeg=ffmpeg,
                ))
                cur_aud = duck_out
                stages.append("duck_music")

        if spec.normalize_lufs is not None:
            norm_out = work / "audio_norm.wav"
            evidence.append(normalize_loudness(
                cur_aud, norm_out, target_lufs=spec.normalize_lufs, true_peak=spec.true_peak_dbtp, ffmpeg=ffmpeg,
            ))
            cur_aud = norm_out
            stages.append("loudnorm")
        mux_out = work / "muxed.mov"
        evidence.append(_mux_audio(cur_vid, cur_aud, mux_out, ffmpeg=ffmpeg))
        cur_vid = mux_out

    # 9. Final delivery encode (locked PROFILES)
    evidence.append(encode_delivery(cur_vid, out_path, profile, allow_upscale=True, ffmpeg=ffmpeg))
    stages.append(f"encode:{spec.profile}")

    # 10. Optional visual contact sheet & multi-track EDL / FCPXML / OTIO interchange
    sheet_rel: str | None = None
    if spec.contact_sheet_png is not None:
        sheet_path = confined_path(root, spec.contact_sheet_png)
        sheet_path.parent.mkdir(parents=True, exist_ok=True)
        evidence.append(render_contact_sheet(out_path, sheet_path, safe_zone=spec.safe_zone, ffmpeg=ffmpeg))
        sheet_rel = spec.contact_sheet_png
        stages.append("contact_sheet")

    edl_rel: str | None = None
    fcpxml_rel: str | None = None
    otio_rel: str | None = None
    if spec.edl_output is not None or spec.fcpxml_output is not None or spec.otio_output is not None:
        # Compute overlap- and handle-adjusted V1 record_in_frame positions matching rendered master
        ov_by_after = {t.after_clip_index: (t.in_offset_frames + t.out_offset_frames) for t in v1_transitions}
        adj_v1: list[NleClip] = []
        rec_cursor = 0
        for idx, vc in enumerate(v1_clips):
            eff_start = vc.start_frame
            eff_frames = vc.frames
            if idx > 0 and spec.join_leads:
                jl = next((j for j in spec.join_leads if j.after_clip_index == idx - 1), None)
                b_h = clip_handles[idx] if idx < len(clip_handles) else 0
                if jl is not None and jl.audio_lead_frames > 0 and b_h >= jl.audio_lead_frames and eff_frames > b_h:
                    eff_start += b_h
                    eff_frames -= b_h
            ov_prev = ov_by_after.get(idx - 1, 0) if idx > 0 else 0
            rec_in = max(0, rec_cursor - ov_prev)
            adj_v1.append(NleClip(
                name=vc.name,
                media=vc.media,
                media_frames=max(vc.media_frames, eff_start + eff_frames),
                start_frame=eff_start,
                frames=eff_frames,
                record_in_frame=rec_in,
            ))
            rec_cursor = rec_in + eff_frames
        tracks: list[NleTrack] = [
            NleTrack(name="V1", kind="video", clips=tuple(adj_v1), transitions=tuple(v1_transitions))
        ]
        if v2_clips:
            tracks.append(NleTrack(name="V2", kind="video", clips=tuple(v2_clips)))
        if dx_clips:
            tracks.append(NleTrack(name="DX", kind="audio", clips=tuple(dx_clips)))
        if vo_clips:
            tracks.append(NleTrack(name="VO", kind="audio", clips=tuple(vo_clips)))
        if fx_clips:
            tracks.append(NleTrack(name="FX", kind="audio", clips=tuple(fx_clips)))
        if mx_clips:
            tracks.append(NleTrack(name="MX", kind="audio", clips=tuple(mx_clips)))
        mt_spec_path = work / "multitrack_spec.json"
        mt = MultiTrackSpec(
            name=out_path.stem,
            fps=spec.fps,
            tracks=tuple(tracks),
            markers=spec.markers,
        )
        _ = mt_spec_path.write_text(json.dumps(mt.model_dump(mode="json"), indent=2) + "\n", encoding="utf-8")
        evidence.append(OpResult(
            op="build_multitrack_spec",
            input_sha256=sha256_file(out_path),
            output_sha256=sha256_file(mt_spec_path),
            command=("multitrack_spec", mt_spec_path.name),
            measurements={"tracks": float(len(tracks))},
        ))

        if spec.edl_output is not None:
            edl_path = confined_path(root, spec.edl_output)
            edl_path.parent.mkdir(parents=True, exist_ok=True)
            evidence.append(export_edl(mt_spec_path, edl_path))
            edl_rel = spec.edl_output
            stages.append("edl")
        if spec.fcpxml_output is not None:
            fx_path = confined_path(root, spec.fcpxml_output)
            fx_path.parent.mkdir(parents=True, exist_ok=True)
            evidence.append(export_fcpxml(mt_spec_path, fx_path, width=seq_w, height=seq_h))
            fcpxml_rel = spec.fcpxml_output
            stages.append("fcpxml")
        if spec.otio_output is not None:
            ot_path = confined_path(root, spec.otio_output)
            ot_path.parent.mkdir(parents=True, exist_ok=True)
            evidence.append(export_otio_multitrack(mt_spec_path, ot_path))
            otio_rel = spec.otio_output
            stages.append("otio")

    return PostPipelineReport(
        output=spec.output,
        output_sha256=sha256_file(out_path),
        stage_names=tuple(stages),
        evidence=tuple(evidence),
        stems=tuple(exported_stems),
        contact_sheet=sheet_rel,
        scopes=scopes_rel,
        edl=edl_rel,
        fcpxml=fcpxml_rel,
        otio=otio_rel,
    )
