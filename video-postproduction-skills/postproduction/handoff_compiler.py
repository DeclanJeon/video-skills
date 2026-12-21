"""Production Handoff -> Postproduction Pipeline Spec auto-compiler (DES-86 / DES-87).

Converts a verified `production.models.Handoff` record (accepted takes, source_range trims,
exterior handles, deferred post cues, Wave 2 generated audio stems, delivery aspect/vertical mode,
optional genre context) into ready-to-run `pipeline_spec.json`, `multitrack_spec.json`, and
optional speech-aligned `cues.json` without invented creative assets or silent fallbacks.
"""
from __future__ import annotations

import json
import re
import subprocess
import tempfile
from pathlib import Path
from typing import cast

from production.files import verified_file
from production.models import Handoff

from postproduction.common import Frozen, Nonempty
from postproduction.errors import ContractError
from postproduction.files import confined_path
from postproduction.finish_ops import delivery_profile_ids, sha256_file
from postproduction.otio_multitrack import MultiTrackSpec, NleClip, NleTrack
from postproduction.pipeline_runner import (
    ClipEditStep,
    ColorBalanceStep,
    PostPipelineSpec,
    TimedAudioEvent,
)
from postproduction.speech_align import align_script_to_speech
from postproduction.subtitles import SubCue


class CompiledHandoffBundle(Frozen):
    batch_id: Nonempty
    profile: Nonempty
    pipeline_spec_path: Nonempty
    multitrack_spec_path: Nonempty
    cues_path: str | None = None
    clip_count: int
    deferred_cue_count: int
    wave2_stem_count: int = 0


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


def _read_optional_json(path: Path) -> dict[str, object]:
    if not path.is_file():
        return {}
    try:
        raw = cast(object, json.loads(path.read_text(encoding="utf-8")))
        return cast(dict[str, object], raw) if isinstance(raw, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _confine_output_dir(root: Path, output_dir: Path) -> Path:
    abs_root = root.absolute()
    abs_out = output_dir if output_dir.is_absolute() else (abs_root / output_dir)
    try:
        rel = abs_out.relative_to(abs_root)
    except ValueError as exc:
        raise ContractError("path", f"output_dir must stay inside project root: {output_dir}") from exc
    if not rel.parts:
        return abs_root
    return confined_path(abs_root, rel.as_posix())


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
    """Validate `Handoff` asset pins, Wave 2 stems, and compile declarative postproduction specs."""
    if not handoff_path.is_file():
        raise ContractError("input", f"handoff JSON missing: {handoff_path}")
    try:
        handoff = Handoff.model_validate_json(handoff_path.read_bytes())
    except ValueError as exc:
        raise ContractError("handoff", f"invalid Handoff JSON: {exc}") from exc
    if not handoff.selections:
        raise ContractError("handoff", "Handoff contains no accepted clip selections")

    root = root.absolute()
    h_rel = handoff_path.relative_to(root).as_posix() if handoff_path.is_absolute() and handoff_path.is_relative_to(root) else handoff_path.as_posix()
    handoff_path = confined_path(root, h_rel)
    safe_out_dir = _confine_output_dir(root, output_dir)
    safe_out_dir.mkdir(parents=True, exist_ok=True)
    handles_by_clip = {cid: head for cid, head, _tail in handoff.handles}

    clip_rels: list[str] = []
    clip_edits: dict[str, ClipEditStep] = {}
    v1_clips: list[NleClip] = []
    clip_start_s: dict[str, float] = {}
    cursor_s = 0.0
    for idx, sel in enumerate(handoff.selections):
        take_path = verified_file(root, sel.take.asset)
        rel = sel.take.asset.path
        clip_rels.append(rel)
        clip_start_s[sel.take.clip_id] = cursor_s
        for key_src in (sel.take.clip_id, take_path.stem):
            m_cut = re.search(r"S\d+-C\d+", key_src)
            if m_cut:
                _ = clip_start_s.setdefault(m_cut.group(0), cursor_s)
        head_h = max(0, handles_by_clip.get(sel.take.clip_id, 0))
        sr = sel.take.source_range
        take_fps = float(sel.take.fps) if sel.take.fps > 0 else float(fps)
        remove_ranges: list[tuple[float, float]] = []
        if sr.start > 0:
            remove_ranges.append((0.0, round(sr.start / take_fps, 6)))
        if sr.end < sel.take.frame_count:
            remove_ranges.append((round(sr.end / take_fps, 6), round(sel.take.frame_count / take_fps, 6)))
        # DES-88: never double-trim head handles; remove_ranges already strips 0..sr.start
        eff_head_h = 0 if sr.start > 0 else head_h
        if eff_head_h > 0 or remove_ranges:
            clip_edits[str(idx)] = ClipEditStep(
                handle_in_frames=eff_head_h,
                remove_ranges=tuple(remove_ranges),
            )
        frames = max(1, sr.end - sr.start)
        v1_clips.append(NleClip(
            name=take_path.stem,
            media=rel,
            media_frames=max(frames, sel.take.frame_count),
            start_frame=sr.start,
            frames=frames,
            record_in_frame=max(0, round(cursor_s * fps)),
        ))
        cursor_s += frames / take_fps

    # Optional shot->time offset lookup from Wave 2 / narration plan
    nar_doc = _read_optional_json(root / "09_delivery/narration-plan-v1.json")
    if not nar_doc:
        nar_doc = _read_optional_json(root / "06_prompt/narration-plan-v1.json")
    nar_offsets: dict[str, float] = {}
    raw_segs = nar_doc.get("segments")
    if isinstance(raw_segs, list):
        for seg_obj in cast(list[object], raw_segs):
            if not isinstance(seg_obj, dict):
                continue
            seg = cast(dict[str, object], seg_obj)
            ts = seg.get("t_start")
            if not isinstance(ts, (int, float)):
                continue
            for key in ("stem_id", "unit_id", "id", "dialogue_id", "cut"):
                val = seg.get(key)
                if isinstance(val, str) and val.strip():
                    vs = val.strip()
                    nar_offsets[vs] = max(0.0, float(ts))
                    if key == "dialogue_id":
                        nar_offsets[f"VO-{vs}"] = max(0.0, float(ts))
                        nar_offsets[f"DX-{vs}"] = max(0.0, float(ts))

    music_rel: str | None = None
    dialogue_cues: list[TimedAudioEvent] = []
    narration_cues: list[TimedAudioEvent] = []
    sfx_cues: list[TimedAudioEvent] = []
    seen_audio_paths: set[str] = set()
    for cue in handoff.post_deferred_cues:
        if cue.pin is None:
            continue
        _ = verified_file(root, cue.pin)
        start_at = 0.0
        if cue.shot_id and cue.shot_id in clip_start_s:
            start_at = clip_start_s[cue.shot_id]
        elif cue.shot_id and cue.shot_id in nar_offsets:
            start_at = nar_offsets[cue.shot_id]
        if cue.cue_kind in ("bgm", "ost"):
            if music_rel is None:
                music_rel = cue.pin.path
                seen_audio_paths.add(cue.pin.path)
        elif cue.cue_kind in ("sfx", "ambience", "diegetic"):
            sfx_cues.append(TimedAudioEvent(media=cue.pin.path, start_s=round(start_at, 4), gain_db=0.0))
            seen_audio_paths.add(cue.pin.path)

    # Auto-discover Wave 2 generated audio stems (DES-77)
    wave2_count = 0
    gen_doc = _read_optional_json(root / "07_takes/audio_stems/generated-audio-stems-v1.json")
    raw_gen_stems = gen_doc.get("stems")
    gen_stems: dict[str, object] = cast(dict[str, object], raw_gen_stems) if isinstance(raw_gen_stems, dict) else {}
    for sid, info_obj in sorted(gen_stems.items()):
        if not isinstance(info_obj, dict):
            continue
        info = cast(dict[str, object], info_obj)
        rel = str(info.get("path") or "").strip()
        if not rel or rel in seen_audio_paths:
            continue
        stem_file = confined_path(root, rel)
        if not stem_file.is_file():
            raise ContractError("stem", f"Wave 2 stem file missing on disk for {sid}: {rel}")
        expected_sha = str(info.get("sha256") or "").strip().lower()
        if expected_sha and sha256_file(stem_file) != expected_sha:
            raise ContractError("stem", f"Wave 2 stem SHA-256 mismatch for {sid}: {rel}")
        role = str(info.get("role") or "").strip().upper()
        raw_start = info.get("start_s")
        start_at = float(raw_start) if isinstance(raw_start, (int, float)) else 0.0
        if start_at == 0.0:
            did_val = str(info.get("dialogue_id") or "")
            for key in (
                str(info.get("stem_id") or sid),
                str(info.get("unit_id") or ""),
                did_val,
                f"VO-{did_val}" if did_val else "",
                f"DX-{did_val}" if did_val else "",
                str(info.get("cut") or ""),
                str(info.get("shot_id") or ""),
            ):
                if key and key in nar_offsets:
                    start_at = nar_offsets[key]
                    break
                if key and key in clip_start_s:
                    start_at = clip_start_s[key]
                    break
        if role in ("DX", "DIALOGUE"):
            dialogue_cues.append(TimedAudioEvent(media=rel, start_s=round(max(0.0, start_at), 4), gain_db=0.0))
            seen_audio_paths.add(rel)
            wave2_count += 1
        elif role in ("VO", "NARRATION", "VOICEOVER"):
            narration_cues.append(TimedAudioEvent(media=rel, start_s=round(max(0.0, start_at), 4), gain_db=0.0))
            seen_audio_paths.add(rel)
            wave2_count += 1
        elif role in ("MX", "BGM", "OST", "MUSIC"):
            if music_rel is None:
                music_rel = rel
                seen_audio_paths.add(rel)
                wave2_count += 1
        elif role in ("FX", "SFX", "AMBIENCE", "AMB", "FOLEY"):
            sfx_cues.append(TimedAudioEvent(media=rel, start_s=round(max(0.0, start_at), 4), gain_db=0.0))
            seen_audio_paths.add(rel)
            wave2_count += 1

    # Non-silent handoff guard (DES-76 / DES-88): applies across native, separate, and hybrid modes
    silent_exempt = {e.clip_id for e in handoff.clip_audio_paths if e.audio_path == "silent"}
    has_post_audio = bool(music_rel or dialogue_cues or narration_cues or sfx_cues)
    if not has_post_audio:
        for sel in handoff.selections:
            if sel.take.clip_id not in silent_exempt and not sel.take.has_audio:
                raise ContractError(
                    "audio",
                    f"{handoff.audio_path} handoff clip {sel.take.clip_id!r} lacks audio stream with no post stems (DES-76)",
                )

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
        aligned_all: list[SubCue] = []
        with tempfile.TemporaryDirectory() as td_align:
            t_align = Path(td_align)

            def _clip_audio_for_align(c_idx: int, rel_p: str) -> Path:
                src_p = confined_path(root, rel_p)
                sel_c = handoff.selections[c_idx]
                sr_c = sel_c.take.source_range
                tfps = float(sel_c.take.fps) if sel_c.take.fps > 0 else float(fps)
                if sr_c.start > 0 or sr_c.end < sel_c.take.frame_count:
                    tw = t_align / f"trim_{c_idx:02d}.wav"
                    t0 = sr_c.start / tfps
                    t1 = sr_c.end / tfps
                    pr = subprocess.run([
                        ffmpeg, "-hide_banner", "-v", "error", "-y", "-i", str(src_p),
                        "-ss", f"{t0:.6f}", "-to", f"{t1:.6f}", "-vn", "-ar", "48000", "-ac", "2", str(tw),
                    ], capture_output=True, text=True, check=False)
                    if pr.returncode == 0 and tw.is_file():
                        return tw
                return src_p

            if len(clip_rels) == 1:
                aligned_all.extend(align_script_to_speech(_clip_audio_for_align(0, clip_rels[0]), script_lines, fps=fps, ffmpeg=ffmpeg))
            else:
                n_clips = len(clip_rels)
                n_lines = len(script_lines)
                for c_idx, rel in enumerate(clip_rels):
                    lo = (c_idx * n_lines) // n_clips
                    hi = ((c_idx + 1) * n_lines) // n_clips
                    chunk = script_lines[lo:hi]
                    if not chunk:
                        continue
                    sel = handoff.selections[c_idx]
                    offset_f = max(0, round(clip_start_s[sel.take.clip_id] * fps))
                    local_cues = align_script_to_speech(_clip_audio_for_align(c_idx, rel), chunk, fps=fps, ffmpeg=ffmpeg)
                    for lc in local_cues:
                        aligned_all.append(SubCue(
                            start_frame=lc.start_frame + offset_f,
                            end_frame=lc.end_frame + offset_f,
                            text=lc.text,
                            speaker=lc.speaker,
                        ))
        cues_path = safe_out_dir / "cues.json"
        _ = cues_path.write_text(
            json.dumps([c.model_dump(mode="json") for c in aligned_all], ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        cues_out_str = str(cues_path)
        cues_rel = cues_path.relative_to(root).as_posix()

    eff_output_rel = output_rel or f"{work_dir_rel}/master_{handoff.batch_id}.mp4"
    confined_path(root, eff_output_rel).parent.mkdir(parents=True, exist_ok=True)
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
        dialogue_cues=tuple(dialogue_cues),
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

    p_path = safe_out_dir / "pipeline_spec.json"
    mt_path = safe_out_dir / "multitrack_spec.json"
    _ = p_path.write_text(json.dumps(p_spec.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _ = mt_path.write_text(json.dumps(mt_spec.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return CompiledHandoffBundle(
        batch_id=handoff.batch_id,
        profile=profile_id,
        pipeline_spec_path=str(p_path),
        multitrack_spec_path=str(mt_path),
        cues_path=cues_out_str,
        clip_count=len(clip_rels),
        deferred_cue_count=len(dialogue_cues) + len(narration_cues) + len(sfx_cues) + (1 if music_rel else 0),
        wave2_stem_count=wave2_count,
    )
