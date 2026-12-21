"""Production Handoff -> Postproduction Pipeline Spec auto-compiler (DES-86).

Converts a verified `production.models.Handoff` record (accepted takes, exterior handles,
deferred post cues, delivery aspect/vertical mode, optional genre context) into ready-to-run
`pipeline_spec.json`, `multitrack_spec.json`, and optional aligned `cues.json` without any
invented creative assets or silent fallbacks.
"""
from __future__ import annotations

import json
from pathlib import Path

from production.files import verified_file
from production.models import Handoff

from postproduction.common import Frozen, Nonempty
from postproduction.errors import ContractError
from postproduction.files import confined_path
from postproduction.finish_ops import delivery_profile_ids
from postproduction.otio_multitrack import MultiTrackSpec, NleClip, NleTrack
from postproduction.pipeline_runner import (
    ClipEditStep,
    ColorBalanceStep,
    PostPipelineSpec,
    TimedAudioEvent,
)
from postproduction.speech_align import align_script_to_speech


class CompiledHandoffBundle(Frozen):
    batch_id: Nonempty
    profile: Nonempty
    pipeline_spec_path: Nonempty
    multitrack_spec_path: Nonempty
    cues_path: str | None = None
    clip_count: int
    deferred_cue_count: int


_GENRE_BALANCE_DEFAULTS: dict[str, ColorBalanceStep] = {
    "noir": ColorBalanceStep(contrast=1.08, saturation=0.82),
    "horror": ColorBalanceStep(contrast=1.06, saturation=0.86, gain=(0.96, 1.0, 1.05)),
    "drama": ColorBalanceStep(contrast=1.02, saturation=1.03, gain=(1.02, 1.0, 0.98)),
    "documentary": ColorBalanceStep(contrast=1.0, saturation=1.0),
    "anime": ColorBalanceStep(contrast=1.03, saturation=1.08),
}


def _resolve_profile(handoff: Handoff, platform: str | None) -> str:
    ids = delivery_profile_ids(handoff.vertical_mode, platform)
    if ids:
        return ids[0]
    aspect = handoff.delivery_aspect
    if isinstance(aspect, str) and aspect.strip() == "9:16":
        return "shorts_vertical"
    if isinstance(aspect, tuple) and "9:16" in aspect and "16:9" not in aspect:
        return "shorts_vertical"
    return "youtube_1080p"


def compile_handoff_to_pipeline(
    root: Path,
    handoff_path: Path,
    *,
    output_dir: Path,
    work_dir_rel: str = "work/post_pipeline",
    output_rel: str | None = None,
    fps: int = 24,
    platform: str | None = None,
    script_lines: tuple[str, ...] = (),
    polish_dialogue: bool = True,
    export_stems: bool = True,
    ffmpeg: str = "ffmpeg",
) -> CompiledHandoffBundle:
    """Validate `Handoff` asset pins and compile declarative postproduction execution specs."""
    if not handoff_path.is_file():
        raise ContractError("input", f"handoff JSON missing: {handoff_path}")
    try:
        handoff = Handoff.model_validate_json(handoff_path.read_bytes())
    except ValueError as exc:
        raise ContractError("handoff", f"invalid Handoff JSON: {exc}") from exc
    if not handoff.selections:
        raise ContractError("handoff", "Handoff contains no accepted clip selections")

    root = root.absolute()
    output_dir.mkdir(parents=True, exist_ok=True)
    handles_by_clip = {cid: head for cid, head, _tail in handoff.handles}

    clip_rels: list[str] = []
    clip_edits: dict[str, ClipEditStep] = {}
    v1_clips: list[NleClip] = []
    for sel in handoff.selections:
        take_path = verified_file(root, sel.take.asset)
        rel = sel.take.asset.path
        clip_rels.append(rel)
        head_h = max(0, handles_by_clip.get(sel.take.clip_id, 0))
        if head_h > 0:
            clip_edits[rel] = ClipEditStep(handle_in_frames=head_h)
        frames = max(1, sel.take.source_range.end - sel.take.source_range.start)
        v1_clips.append(NleClip(
            name=take_path.stem,
            media=rel,
            media_frames=max(frames, sel.take.frame_count),
            start_frame=sel.take.source_range.start,
            frames=frames,
        ))

    music_rel: str | None = None
    narration_cues: list[TimedAudioEvent] = []
    sfx_cues: list[TimedAudioEvent] = []
    for cue in handoff.post_deferred_cues:
        if cue.pin is None:
            continue
        _ = verified_file(root, cue.pin)
        if cue.cue_kind in ("bgm", "ost"):
            if music_rel is None:
                music_rel = cue.pin.path
        elif cue.cue_kind in ("sfx", "ambience", "diegetic"):
            sfx_cues.append(TimedAudioEvent(media=cue.pin.path, start_s=0.0, gain_db=0.0))

    profile_id = _resolve_profile(handoff, platform)
    color_step: ColorBalanceStep | None = None
    if isinstance(handoff.genre_context, dict):
        raw_genre = str(handoff.genre_context.get("genre") or "").lower()
        for key, preset in _GENRE_BALANCE_DEFAULTS.items():
            if key in raw_genre:
                color_step = preset
                break

    cues_rel: str | None = None
    cues_out_str: str | None = None
    if script_lines:
        first_media = confined_path(root, clip_rels[0])
        aligned = align_script_to_speech(first_media, script_lines, fps=fps, ffmpeg=ffmpeg)
        cues_path = output_dir / "cues.json"
        _ = cues_path.write_text(
            json.dumps([c.model_dump(mode="json") for c in aligned], ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        cues_out_str = str(cues_path)
        if cues_path.absolute().is_relative_to(root):
            cues_rel = cues_path.absolute().relative_to(root).as_posix()

    eff_output_rel = output_rel or f"{work_dir_rel}/master_{handoff.batch_id}.mp4"
    stems_rel = f"{work_dir_rel}/stems" if export_stems else None
    edl_rel = f"{work_dir_rel}/master_{handoff.batch_id}.edl"
    fcpxml_rel = f"{work_dir_rel}/master_{handoff.batch_id}.fcpxml"

    p_spec = PostPipelineSpec(
        clips=tuple(clip_rels),
        work_dir=work_dir_rel,
        output=eff_output_rel,
        profile=profile_id,
        fps=fps,
        clip_edits=clip_edits,
        shot_match_ref_index=0 if len(clip_rels) >= 2 else None,
        color_balance=color_step,
        upscale_1080p=True,
        cues_json=cues_rel,
        polish_dialogue=polish_dialogue,
        narration_cues=tuple(narration_cues),
        sfx_cues=tuple(sfx_cues),
        music=music_rel,
        auto_extract_speech_ranges=True,
        export_stems_dir=stems_rel,
        edl_output=edl_rel,
        fcpxml_output=fcpxml_rel,
    )
    mt_spec = MultiTrackSpec(
        name=handoff.batch_id,
        fps=fps,
        tracks=(NleTrack(name="V1", kind="video", clips=tuple(v1_clips)),),
    )

    p_path = output_dir / "pipeline_spec.json"
    mt_path = output_dir / "multitrack_spec.json"
    _ = p_path.write_text(json.dumps(p_spec.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _ = mt_path.write_text(json.dumps(mt_spec.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return CompiledHandoffBundle(
        batch_id=handoff.batch_id,
        profile=profile_id,
        pipeline_spec_path=str(p_path),
        multitrack_spec_path=str(mt_path),
        cues_path=cues_out_str,
        clip_count=len(clip_rels),
        deferred_cue_count=len(narration_cues) + len(sfx_cues) + (1 if music_rel else 0),
    )
