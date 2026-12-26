"""`finish` runs one finishing operation inside the project root and prints its OpResult.

It never mutates project state: the printed evidence is pasted into QualitySubmission.finish_evidence
and reaches the ledger only through the normal `review` command.
"""
from pathlib import Path
import time
from typing import Annotated, Literal

from pydantic import RootModel
import typer

from postproduction.cli_support import emit, input_model
from postproduction.color import probe_color
from postproduction.common import Frozen, Nonempty, Pin
from postproduction.errors import ContractError
from postproduction.files import confined_path
from postproduction.edit_ops import (
    PauseStyle, PipLayout, RampCurve, SafeZonePreset, SilenceReport, TonemapMethod,
    apply_approved_trims, camera_zoom_fix,
    color_balance_grade, detect_silences, duck_music, overlay_pip,
    render_contact_sheet, smart_reframe_vertical, speed_ramp, tonemap_hdr_to_sdr,
)
from postproduction.handoff_compiler import compile_handoff_to_pipeline
from postproduction.hybrid_stills import StillMotionKind, render_hybrid_still_clip
from postproduction.motion_inserts import InsertAnchor, InsertArchetype, composite_motion_insert, render_motion_insert
from postproduction.otio_multitrack import export_edl, export_fcpxml, export_otio_multitrack
from postproduction.pipeline_runner import PostPipelineSpec, run_post_pipeline
from postproduction.speech_align import export_active_word_ass
from postproduction.finish_ops import (
    PROFILES, OpResult, TrimReport, apply_lut, assemble_sequence, clean_dialogue, conform_clip, crossfade_join,
    deflicker_clip, dialogue_chain, encode_delivery, export_otio, retime_clip, room_tone_fill, suggest_trims,
    upscale_video, verify_stem_sum, interpolate_fps, measure_quality, normalize_loudness, verify_quality,
)
from postproduction.cinematic_fx_ops import (
    apply_atmosphere_and_optics, apply_directional_shake, apply_hit_stop, apply_impact_frame,
    apply_micro_fades_and_seamless_loop, apply_paper_texture_overlay, apply_posterize_time,
    build_layered_impact_sfx, retime_floaty_ai,
)
from postproduction.caption_master import caption_master
from postproduction.color_ops import color_qa, render_color_scopes, shot_match
from postproduction.quality_models import QualitySubmission
from postproduction.subtitles import SubCue


class _Cues(RootModel[tuple[SubCue, ...]]):
    pass


class FinishSpec(Frozen):
    op: Literal["apply_lut", "normalize_loudness", "clean_dialogue", "interpolate_fps", "encode_delivery", "measure_quality", "export_otio",
                "dialogue_chain", "room_tone_fill", "verify_stem_sum", "conform_clip", "retime_clip",
                "crossfade_join", "assemble_sequence", "deflicker", "suggest_trims", "shot_match", "color_qa", "caption_master", "upscale",
                "detect_silences", "duck_music", "speed_ramp", "overlay_pip", "color_balance", "tonemap_hdr", "contact_sheet",
                "camera_zoom_fix", "apply_trims", "hybrid_still_clip", "render_insert", "composite_insert", "export_otio_multitrack", "export_edl",
                "smart_reframe", "color_scopes", "export_active_ass", "export_fcpxml",
                "apply_hit_stop", "apply_impact_frame", "apply_directional_shake", "apply_posterize_time",
                "apply_paper_texture_overlay", "apply_atmosphere_and_optics", "build_layered_impact_sfx",
                "apply_micro_fades_and_seamless_loop", "retime_floaty_ai"]
    source: Nonempty
    output: Nonempty | None = None
    lut: Nonempty | None = None
    profile: Nonempty | None = None
    fps: int | None = None
    target_lufs: float = -14.0
    true_peak: float = -1.0
    min_ssim: float | None = None
    min_psnr: float | None = None
    min_vmaf: float | None = None
    tone: Nonempty | None = None
    gaps: tuple[tuple[float, float], ...] = ()
    stems: tuple[Nonempty, ...] = ()
    second: Nonempty | None = None
    width: int | None = None
    height: int | None = None
    canvas_width: int | None = None
    canvas_height: int | None = None
    quality_review_required: bool = False
    quality_reviewed: bool = False
    speed_percent: float | None = None
    interpolation: Literal["blend", "mci", "none"] = "blend"
    overlap_frames: int = 0
    audio_lead_frames: int = 0
    b_handle_in_frames: int = 0
    join_transition: Literal["fade", "dip_black", "dip_white", "flash", "whip_left", "whip_right"] = "fade"
    clips: tuple[Nonempty, ...] = ()
    max_delta_e: float = 8.0
    max_clip_pct: float = 5.0
    cues: Nonempty | None = None
    sidecar: Literal["srt", "vtt"] = "srt"
    burn: bool = False
    crf: int | None = None
    preset: Nonempty | None = None
    maxrate_kbps: int | None = None
    audio_policy: Literal["insert_silence", "none"] | None = None
    allow_upscale: bool = False
    audio_track: int | None = None
    mix_audio: bool = False
    pause_style: PauseStyle = "youtube"
    noise_db: float = -38.0
    protected_ranges: tuple[tuple[float, float], ...] = ()
    speech_ranges: tuple[tuple[float, float], ...] = ()
    duck_depth_db: float = 10.0
    bed_gain_db: float = -6.0
    ramp_segments: tuple[tuple[float, float, float], ...] = ()
    pip_layout: PipLayout = "pip_br"
    start_s: float = 0.0
    end_s: float | None = None
    impact_s: float = 0.5
    hold_frames: int = 2
    impact_mode: str = "bw_high_contrast"
    shake_direction: str = "right"
    shake_px: int = 20
    decay_frames: int = 5
    step_fps: int = 12
    texture_image: Nonempty | None = None
    overlay_opacity: float = 0.20
    grain_strength: int = 12
    fade_ms: float = 4.0
    seamless_loop_tail_s: float = 0.0
    scale_ratio: float = 0.28
    margin_px: int = 36
    lift: tuple[float, float, float] = (0.0, 0.0, 0.0)
    gamma: tuple[float, float, float] = (1.0, 1.0, 1.0)
    gain: tuple[float, float, float] = (1.0, 1.0, 1.0)
    contrast: float = 1.0
    saturation: float = 1.0
    tonemap_method: TonemapMethod = "hable"
    cols: int = 3
    rows: int = 2
    tile_width: int = 480
    safe_zone: SafeZonePreset = "none"
    zoom_scale: float | None = None
    remove_ranges: tuple[tuple[float, float], ...] = ()
    declick_ms: int = 8
    duration_s: float | None = None
    still_motion: StillMotionKind = "push_in"
    ambient_bed: Nonempty | None = None
    ink_contrast: bool = False
    archetype: InsertArchetype = "keyword"
    anchor: InsertAnchor = "auto"
    title: str = ""
    subtitle: str = ""
    items: tuple[str, ...] = ()
    accent_hex: str = "#38bdf8"
    allow_short_hold: bool = False
    ramp_curve: RampCurve = "step"
    ramp_optical_flow: bool = False
    sample_time_s: float | None = None
    highlight_hex: str = "#38BDF8"
    base_hex: str = "#FFFFFF"
    smoothing: float = 0.80


def _run_op(root: Path, value: FinishSpec) -> OpResult:
    if value.output is None:
        raise ContractError("spec", f"{value.op} requires output")
    src, dst = confined_path(root, value.source), confined_path(root, value.output)
    if value.op == "measure_quality":
        result = measure_quality(src, dst)  # output names the existing encoded file under test
        verify_quality(result, min_ssim=value.min_ssim, min_psnr=value.min_psnr, min_vmaf=value.min_vmaf)
        floors = {f"min_{k}": v for k, v in (("ssim", value.min_ssim), ("psnr", value.min_psnr),
                                             ("vmaf", value.min_vmaf)) if v is not None}
        if not floors:
            return result
        return result.model_copy(update={"measurements": {**result.measurements, **floors, "verified": 1.0}})
    if value.op == "verify_stem_sum":  # output names the existing mix under test
        return verify_stem_sum(tuple(confined_path(root, s) for s in value.stems), dst)
    if dst.exists():
        raise ContractError("output", "refusing to overwrite an existing file; choose a new output path")
    if not dst.parent.is_dir():
        raise ContractError("output", "output directory must already exist inside the project")
    match value.op:
        case "apply_lut":
            if value.lut is None:
                raise ContractError("spec", "apply_lut requires lut")
            return apply_lut(src, confined_path(root, value.lut), dst)
        case "normalize_loudness":
            return normalize_loudness(src, dst, target_lufs=value.target_lufs, true_peak=value.true_peak)
        case "clean_dialogue":
            return clean_dialogue(src, dst)
        case "interpolate_fps":
            if value.fps is None:
                raise ContractError("spec", "interpolate_fps requires fps")
            return interpolate_fps(src, dst, fps=value.fps)
        case "export_otio":
            return export_otio(src, dst)
        case "dialogue_chain":
            return dialogue_chain(src, dst, target_lufs=value.target_lufs, true_peak=value.true_peak)
        case "room_tone_fill":
            if value.tone is None:
                raise ContractError("spec", "room_tone_fill requires tone and gaps")
            return room_tone_fill(src, confined_path(root, value.tone), dst, gaps=value.gaps)
        case "conform_clip":
            if value.width is None or value.height is None or value.fps is None:
                raise ContractError("spec", "conform_clip requires width, height and fps")
            return conform_clip(src, dst, width=value.width, height=value.height, fps=value.fps)
        case "retime_clip":
            if value.speed_percent is None or value.fps is None:
                raise ContractError("spec", "retime_clip requires speed_percent and fps")
            return retime_clip(src, dst, speed_percent=value.speed_percent, fps=value.fps,
                               interpolation=value.interpolation)
        case "crossfade_join":
            if value.second is None or value.fps is None:
                raise ContractError("spec", "crossfade_join requires second and fps")
            return crossfade_join(src, confined_path(root, value.second), dst, overlap_frames=value.overlap_frames,
                                  fps=value.fps, audio_lead_frames=value.audio_lead_frames,
                                  b_handle_in_frames=value.b_handle_in_frames, transition=value.join_transition)
        case "shot_match":
            if value.second is None or value.lut is None:
                raise ContractError("spec", "shot_match requires second (reference) and lut (new .cube path)")
            cube = confined_path(root, value.lut)
            if cube.exists():
                raise ContractError("output", "refusing to overwrite an existing LUT")
            return shot_match(confined_path(root, value.second), src, dst, cube)
        case "caption_master":
            if value.cues is None or value.fps is None:
                raise ContractError("spec", "caption_master requires cues (JSON list) and fps")
            cues = _Cues.model_validate_json(confined_path(root, value.cues).read_bytes()).root
            report = caption_master(src, cues, dst, fps=value.fps, sidecar=value.sidecar, burn=value.burn)
            return OpResult(op="caption_master", input_sha256=report.input_sha256,
                            output_sha256=report.output_sha256, command=report.command,
                            measurements=report.measurements)
        case "deflicker":
            return deflicker_clip(src, dst)
        case "upscale":
            return upscale_video(src, dst, width=value.width, height=value.height, canvas_width=value.canvas_width, canvas_height=value.canvas_height, quality_review_required=value.quality_review_required, quality_reviewed=value.quality_reviewed)
        case "assemble_sequence":
            if len(value.clips) < 2:
                raise ContractError("spec", "assemble_sequence requires at least 2 clips")
            return assemble_sequence(
                tuple(confined_path(root, c) for c in value.clips),
                dst,
                fps=value.fps or 24,
            )
        case "duck_music":
            if value.second is None:
                raise ContractError("spec", "duck_music requires second (music file)")
            return duck_music(src, confined_path(root, value.second), dst, speech_ranges=value.speech_ranges,
                              depth_db=value.duck_depth_db, bed_gain_db=value.bed_gain_db)
        case "speed_ramp":
            if value.fps is None or not value.ramp_segments:
                raise ContractError("spec", "speed_ramp requires fps and ramp_segments")
            return speed_ramp(src, dst, segments=value.ramp_segments, fps=value.fps,
                              curve=value.ramp_curve, optical_flow=value.ramp_optical_flow)
        case "overlay_pip":
            if value.second is None:
                raise ContractError("spec", "overlay_pip requires second (overlay/B-roll file)")
            return overlay_pip(src, confined_path(root, value.second), dst, layout=value.pip_layout,
                               start_s=value.start_s, end_s=value.end_s, scale_ratio=value.scale_ratio,
                               margin_px=value.margin_px)
        case "color_balance":
            return color_balance_grade(src, dst, lift=value.lift, gamma=value.gamma, gain=value.gain,
                                       contrast=value.contrast, saturation=value.saturation)
        case "tonemap_hdr":
            return tonemap_hdr_to_sdr(src, dst, method=value.tonemap_method)
        case "contact_sheet":
            return render_contact_sheet(src, dst, cols=value.cols, rows=value.rows,
                                        tile_width=value.tile_width, safe_zone=value.safe_zone)
        case "camera_zoom_fix":
            if value.zoom_scale is None:
                raise ContractError("spec", "camera_zoom_fix requires zoom_scale")
            return camera_zoom_fix(src, dst, scale=value.zoom_scale, fps=value.fps)
        case "apply_trims":
            if value.fps is None or not value.remove_ranges:
                raise ContractError("spec", "apply_trims requires fps and remove_ranges")
            return apply_approved_trims(src, dst, remove_ranges=value.remove_ranges, fps=value.fps,
                                        protected_ranges=value.protected_ranges, declick_ms=value.declick_ms)
        case "hybrid_still_clip":
            if value.duration_s is None:
                raise ContractError("spec", "hybrid_still_clip requires duration_s")
            bed = confined_path(root, value.ambient_bed) if value.ambient_bed is not None else None
            return render_hybrid_still_clip(src, dst, duration_s=value.duration_s, fps=value.fps or 24,
                                            width=value.width or 1920, height=value.height or 1080,
                                            motion=value.still_motion, ambient_bed=bed, ink_contrast=value.ink_contrast)
        case "render_insert":
            return render_motion_insert(dst, archetype=value.archetype, title=value.title, subtitle=value.subtitle,
                                        items=value.items, width=value.width or 1080, height=value.height or 1920,
                                        fps=value.fps or 30, duration_s=value.duration_s,
                                        accent_hex=value.accent_hex, anchor=value.anchor,
                                        allow_short_hold=value.allow_short_hold)
        case "composite_insert":
            return composite_motion_insert(src, dst, archetype=value.archetype, title=value.title, subtitle=value.subtitle,
                                           items=value.items, start_s=value.start_s, duration_s=value.duration_s,
                                           accent_hex=value.accent_hex, anchor=value.anchor,
                                           allow_short_hold=value.allow_short_hold)
        case "export_otio_multitrack":
            return export_otio_multitrack(src, dst)
        case "export_edl":
            return export_edl(src, dst)
        case "export_fcpxml":
            return export_fcpxml(src, dst, width=value.width or 1920, height=value.height or 1080, project_root=root)
        case "smart_reframe":
            return smart_reframe_vertical(src, dst, target_w=value.width or 1080, target_h=value.height or 1920,
                                          smoothing=value.smoothing)
        case "color_scopes":
            return render_color_scopes(src, dst, sample_time_s=value.sample_time_s)
        case "export_active_ass":
            from postproduction.finish_ops import sha256_file
            cues = _Cues.model_validate_json(src.read_bytes()).root
            return export_active_word_ass(cues, dst, width=value.width or 1080, height=value.height or 1920,
                                          fps=value.fps or 30, highlight_hex=value.highlight_hex,
                                          base_hex=value.base_hex, source_sha256=sha256_file(src))
        case "apply_hit_stop":
            return apply_hit_stop(src, dst, impact_s=value.impact_s, hold_frames=value.hold_frames, fps=value.fps or 24)
        case "apply_impact_frame":
            return apply_impact_frame(src, dst, impact_s=value.impact_s, mode=value.impact_mode, fps=value.fps or 24)
        case "apply_directional_shake":
            return apply_directional_shake(src, dst, impact_s=value.impact_s, direction=value.shake_direction,
                                           magnitude_px=value.shake_px, decay_frames=value.decay_frames, fps=value.fps or 24)
        case "apply_posterize_time":
            return apply_posterize_time(src, dst, target_step_fps=value.step_fps, container_fps=value.fps or 24)
        case "apply_paper_texture_overlay":
            if value.texture_image is None:
                raise ContractError("spec", "apply_paper_texture_overlay requires texture_image")
            return apply_paper_texture_overlay(src, dst, texture_image=confined_path(root, value.texture_image), opacity=value.overlay_opacity)
        case "apply_atmosphere_and_optics":
            return apply_atmosphere_and_optics(src, dst, grain_strength=value.grain_strength)
        case "build_layered_impact_sfx":
            return build_layered_impact_sfx(dst, impact_offset_s=value.impact_s)
        case "apply_micro_fades_and_seamless_loop":
            return apply_micro_fades_and_seamless_loop(src, dst, fade_ms=value.fade_ms, seamless_loop_tail_s=value.seamless_loop_tail_s)
        case "retime_floaty_ai":
            return retime_floaty_ai(src, dst, speed_pct=value.speed_percent or 120.0)
        case "suggest_trims" | "color_qa" | "detect_silences":
            raise ContractError("spec", f"{value.op} returns a report, not an OpResult")
        case "encode_delivery":
            profile = PROFILES.get(value.profile or "")
            if profile is None:
                raise ContractError("spec", f"unknown profile; choose one of {sorted(PROFILES)}")
            return encode_delivery(src, dst, profile, audio_policy=value.audio_policy,
                                   allow_upscale=value.allow_upscale, audio_track=value.audio_track,
                                   mix_audio=value.mix_audio, crf=value.crf, preset=value.preset,
                                   maxrate_kbps=value.maxrate_kbps, expect_fps=value.fps,
                                   expect_width=value.width, expect_height=value.height)


def _attach(root: Path, submission: Path, result: OpResult) -> None:
    _attach_many(root, submission, (result,))


def _attach_many(root: Path, submission: Path, results: tuple[OpResult, ...]) -> None:
    if not results:
        return
    path = confined_path(root, submission.as_posix())
    current = QualitySubmission.model_validate_json(path.read_bytes())
    updated = current.model_copy(update={"finish_evidence": (*current.finish_evidence, *results)})
    temp = path.with_suffix(path.suffix + ".tmp")
    _ = temp.write_text(QualitySubmission.model_validate(updated.model_dump()).model_dump_json(indent=2, by_alias=True))
    _ = temp.replace(path)


def finish(project: Path, spec: Path,
           attach: Annotated[Path | None, typer.Option(help="QualitySubmission JSON (project-relative) to append the evidence to")] = None) -> None:
    root = project.absolute().parent
    value = input_model(spec, root, FinishSpec)
    if value.op == "color_qa":
        if len(value.clips) < 1:
            raise ContractError("spec", "color_qa needs clips")
        clip_paths = tuple(confined_path(root, c) for c in value.clips)
        qa = color_qa(clip_paths, max_delta_e=value.max_delta_e, max_clip_pct=value.max_clip_pct)
        if attach is not None:
            from postproduction.finish_ops import sha256_file
            first_sha = sha256_file(clip_paths[0])
            ev = OpResult(
                op="color_qa",
                input_sha256=first_sha,
                output_sha256=first_sha,
                command=("color_qa", *(str(p) for p in clip_paths)),
                measurements={"issue_count": float(len(qa.issues)), "max_delta_e": float(value.max_delta_e)},
            )
            _attach(root, attach, ev)
        emit(qa)
        if not qa.ok:
            raise ContractError("color", f"{len(qa.issues)} color QA issue(s)")
        return
    if value.op == "suggest_trims":
        if attach is not None or value.fps is None:
            raise ContractError("spec", "suggest_trims needs fps and returns proposals only (no --attach)")
        report: TrimReport = suggest_trims(confined_path(root, value.source), fps=value.fps)
        emit(report)
        return
    if value.op == "detect_silences":
        if attach is not None or value.fps is None:
            raise ContractError("spec", "detect_silences needs fps and returns proposals only (no --attach)")
        s_report: SilenceReport = detect_silences(confined_path(root, value.source), fps=value.fps,
                                                  style=value.pause_style, noise_db=value.noise_db,
                                                  protected_ranges=value.protected_ranges)
        emit(s_report)
        return
    started = time.monotonic()
    result = _run_op(root, value)
    # Round 18: measured elapsed rides in the evidence so the next render
    # estimate can calibrate from a real previous run (never a constant).
    result = result.model_copy(update={"measurements": {
        **result.measurements, "elapsed_s": round(time.monotonic() - started, 3)}})
    if attach is not None:
        _attach(root, attach, result)
    emit(result)


def color_probe(project: Path, pin_file: Path) -> None:
    root = project.absolute().parent
    emit(probe_color(root, input_model(pin_file, root, Pin)))


def run_pipeline_cmd(project: Path, spec: Path,
                     attach: Annotated[Path | None, typer.Option(help="QualitySubmission JSON to append all stage evidence to")] = None) -> None:
    root = project.absolute().parent
    value = input_model(spec, root, PostPipelineSpec)
    report = run_post_pipeline(root, value)
    if attach is not None:
        _attach_many(root, attach, report.evidence)
    emit(report)


def compile_handoff_cmd(
    project: Path,
    handoff: Path,
    out_dir: Annotated[str, typer.Option("--out-dir", help="Project-relative directory for compiled specs")],
    fps: Annotated[int, typer.Option(help="Sequence frame rate")] = 24,
    platform: Annotated[str | None, typer.Option(help="Optional vertical platform override")] = None,
) -> None:
    root = project.absolute().parent
    h_rel = handoff.relative_to(root).as_posix() if handoff.is_absolute() and handoff.is_relative_to(root) else handoff.as_posix()
    h_path = confined_path(root, h_rel)
    dest = confined_path(root, out_dir)
    emit(compile_handoff_to_pipeline(root, h_path, output_dir=dest, fps=fps, platform=platform))


def register(app: typer.Typer) -> None:
    _ = app.command("finish")(finish)
    _ = app.command("run-pipeline")(run_pipeline_cmd)
    _ = app.command("compile-handoff")(compile_handoff_cmd)
    _ = app.command("color-probe")(color_probe)
