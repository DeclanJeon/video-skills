"""Actual session sample mapping and independent waveform oracle, not meters or a listening certificate."""
from pathlib import Path

from postproduction.audio import AudioFacts, probe_audio
from postproduction.backends.base import AudioMapping
from postproduction.backends.sound_models import (
    NativeAudioImport, SoundCue, SoundPlan, SoundSummary, effective_cue_length,
)
from postproduction.backends.sound_native import format_frame_rate
from postproduction.common import SourceRange
from postproduction.errors import ContractError


def check_session(plan: SoundPlan, session: SoundSummary, imported: tuple[NativeAudioImport, ...]) -> tuple[AudioMapping, ...]:
    """Check actual channels/source frames/tracks/sample positions, including non-recording private session."""
    recipe = plan.recipe
    if ((session.sample_rate, session.frame_rate, session.main_format) != (recipe.sample_rate, format_frame_rate(recipe.picture_fps), "Stereo")
        or session.transport.playing or session.transport.recording or len(imported) != len(recipe.cues)):
        raise ContractError("readback", "native session rate/timecode/layout/cue inventory differs")
    audio = tuple(t for t in session.tracks if t.kind == "audio")
    if len(audio) != len(recipe.cues) or any(t.record_arm or t.mute or t.inactive for t in session.tracks):
        raise ContractError("readback", "unexpected/armed/muted/inactive actual native track")
    result: list[AudioMapping] = []
    for cue, item in zip(recipe.cues, imported):
        stem = next(s for s in plan.stems if s.id == cue.stem_id)
        track = next((t for t in audio if t.id == item.track), None)
        source = next((s for s in session.sources if s.id == item.source), None)
        if (track is None or source is None or not source.loaded or not track.clips
            or (source.channels, source.frames, item.channels, item.frames)
            != (stem.channels, stem.sample_count, stem.channels, stem.sample_count)):
            raise ContractError("readback", "actual source/channel/track inventory differs from supplied stems")
        effective_len = effective_cue_length(cue, stem)
        unit_len = min(effective_len, stem.sample_count - cue.source_in_sample)
        if not cue.loop and (len(track.clips) != 1 or track.clips[0].id != item.clip):
            raise ContractError("readback", "native clip inventory differs for non-looped cue")
        cursor = cue.at_sample
        for clip in track.clips:
            if (clip.source, clip.start, clip.offset, clip.end, clip.muted, clip.gain_db) != (
                item.source, cursor, cue.source_in_sample, cursor + clip.length, False, 0
            ):
                raise ContractError("readback", "native clip/sample offset/channel/gain map differs")
            cursor += clip.length
        if cursor - cue.at_sample != effective_len:
            raise ContractError("readback", "native clip length differs from planned cue duration")
        if (track.clips[0].fade_in, track.clips[-1].fade_out) != (cue.fade_in_samples, cue.fade_out_samples):
            raise ContractError("readback", "native clip fade durations differ from planned cue")
        if track.pan != ((-1, 1) if stem.channels == 2 else (0,)):
            raise ContractError("readback", "native track pan differs from channel layout")
        if cue.gain_envelope:
            vol_auto = next((a for a in track.automation if a.param == "volume"), None)
            if vol_auto is None or vol_auto.points != len(cue.gain_envelope):
                raise ContractError("readback", "native track volume automation points differ from gain_envelope")
        elif track.volume_db != cue.gain_db:
            raise ContractError("readback", "native track volume differs from cue gain_db")
        result.append(AudioMapping(
            stem_id=stem.id,
            native_source=item.source,
            native_track=item.track,
            native_clip=item.clip,
            source_samples=SourceRange(start=cue.source_in_sample, end=cue.source_in_sample + unit_len),
            mix_samples=SourceRange(start=cue.at_sample, end=cue.at_sample + effective_len),
        ))
    return tuple(result)


def _cue_gain_db(cue: SoundCue, timeline_sample: int) -> float:
    envelope = cue.gain_envelope
    if not envelope:
        return cue.gain_db
    if timeline_sample <= envelope[0].at_sample:
        return envelope[0].gain_db
    for prev_kf, next_kf in zip(envelope, envelope[1:]):
        if timeline_sample <= next_kf.at_sample:
            span = next_kf.at_sample - prev_kf.at_sample
            if span <= 0:
                return next_kf.gain_db
            frac = (timeline_sample - prev_kf.at_sample) / span
            return prev_kf.gain_db + (next_kf.gain_db - prev_kf.gain_db) * frac
    return envelope[-1].gain_db


def compare_waveform(plan: SoundPlan, actual: AudioFacts, root: Path) -> None:
    """Every decoded sample must match explicitly planned gain/offset/layout; no normalize/dither/stem invention."""
    recipe = plan.recipe
    if (actual.sample_rate, actual.channels, actual.sample_count) != (
        recipe.sample_rate, recipe.channels, recipe.sample_count
    ):
        raise ContractError("audio", "actual bounce rate/channel/sample duration differs")
    expected = [0.0] * (recipe.sample_count * 2)
    decoded_cache: dict[str, AudioFacts] = {}
    for cue in recipe.cues:
        stem = next(s for s in plan.stems if s.id == cue.stem_id)
        if stem.id not in decoded_cache:
            decoded_cache[stem.id] = probe_audio(root, stem.asset)
        source = decoded_cache[stem.id]
        effective_len = effective_cue_length(cue, stem)
        unit_len = min(effective_len, stem.sample_count - cue.source_in_sample)
        for frame in range(effective_len):
            src_frame = cue.source_in_sample + (frame % unit_len)
            fade = 1.0
            if cue.fade_in_samples > 0 and frame < cue.fade_in_samples:
                fade *= frame / cue.fade_in_samples
            if cue.fade_out_samples > 0 and frame >= effective_len - cue.fade_out_samples:
                fade *= (effective_len - frame) / cue.fade_out_samples
            gain = 10 ** (_cue_gain_db(cue, cue.at_sample + frame) / 20)
            for channel in range(2):
                value = source.samples[src_frame * source.channels + (channel if source.channels == 2 else 0)]
                coefficient = 1.0 if source.channels == 2 else 10 ** (recipe.mono_center_db / 20)
                expected[(cue.at_sample + frame) * 2 + channel] += value * gain * fade * coefficient
    if max(abs(a - b) for a, b in zip(actual.samples, expected)) > 0.00002:
        raise ContractError("audio", "independent full waveform differs from actual supplied cue/gain/sample plan")
