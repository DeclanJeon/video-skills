"""Typed immutable production→post boundary, retaining original production identities."""
from typing import Literal

from pydantic import Field
from production.models import Handoff, State

from postproduction.audio_models import StemAsset
from postproduction.common import ClockRate, Digest, Frame, Frozen, Nonempty, Pin, Positive, SourceRange
from postproduction.edit_models import DeliveryProfile, EditAuthority, EditBrief


type AudioPath = Literal["native", "separate", "hybrid"]
type CutAudioPath = Literal["native", "separate", "silent"]


class ClipAudioPathEntry(Frozen):
    clip_id: Nonempty
    audio_path: CutAudioPath
    has_speech: bool = False


class DeferredCue(Frozen):
    id: Nonempty
    cue_kind: Literal["bgm", "ost", "sfx", "ambience", "diegetic"] = "bgm"
    use_stage: Literal["post_only", "design_only", "generation_input"] = "post_only"
    pin: Pin | None = None
    shot_id: str | None = None


class SourceRef(Frozen):
    clip_id: Nonempty
    take_id: Nonempty


class SourceCaps(Frozen):
    source: SourceRef
    asset: Pin
    approved_range: SourceRange
    frame_count: Positive
    rate: ClockRate
    timebase: ClockRate
    width: Positive
    height: Positive
    has_audio: bool
    start_pts: int
    timecode: str | None
    acceptance_revision: Positive
    range_revision: Positive
    approval: Pin
    exterior_before: Frame = 0
    exterior_after: Frame = 0


class ProtectedSpeechRange(Frozen):
    dialogue_id: Nonempty
    source: SourceRef
    source_range: SourceRange


class EventAnchor(Frozen):
    requirement_id: Nonempty
    source: SourceRef
    source_range: SourceRange
    asset_hash: Digest
    range_revision: Positive
    acceptance_revision: Positive
    observer: Nonempty
    evidence: Pin
    video_observed: bool
    audio_observed: bool = False
    protected_speech_ranges: tuple[SourceRange, ...] = ()


type UpscaleMethod = Literal["lanczos", "ai_remote"]
type ResolutionException = Literal["face_closeup", "onscreen_text", "hero", "product_detail", "none"]


class UpscalePlanClip(Frozen):
    """One clip's pinned post-upscale instruction (DES-63 round 6).

    method disclosure: ``lanczos`` is a plain resize (no detail recovery);
    ``ai_remote`` needs explicit approval and may flicker temporally.
    """

    clip_id: Nonempty
    src_w: Positive
    src_h: Positive
    target_w: Positive | None = None
    target_h: Positive | None = None
    method: UpscaleMethod = "lanczos"
    resolution_exception: ResolutionException = "none"
    quality_review_required: bool = False


class UpscalePlan(Frozen):
    """Production->post upscale handoff pinned inside IntakeRequest, not console-only.

    ``unknown_resolution_clips`` are clips whose take width/height was missing:
    unknown is never read as "no upscale needed" (warning mode).
    """

    required: bool = False
    clips: tuple[UpscalePlanClip, ...] = ()
    unknown_resolution_clips: tuple[Nonempty, ...] = ()
    canvas_width: Positive | None = None
    canvas_height: Positive | None = None
    warnings: tuple[str, ...] = ()


class IntakeRequest(Frozen):
    project_id: Nonempty
    snapshot: Pin
    handoff: Pin
    schema_pin: Pin = Field(alias="schema")
    brief: Pin
    authority: Pin
    profile: Pin
    upstream: tuple[Pin, ...] = ()
    anchors: tuple[EventAnchor, ...] = ()
    stems: tuple[StemAsset, ...] = ()
    audio_path: AudioPath = "separate"
    clip_audio_paths: tuple[ClipAudioPathEntry, ...] = ()
    post_deferred_cues: tuple[DeferredCue, ...] = ()
    protected_speech_ranges: tuple[ProtectedSpeechRange, ...] = ()
    delivery_aspect: str | tuple[str, ...] | None = None
    vertical_mode: str | None = None
    upscale_plan: UpscalePlan | None = None


class PostIntake(Frozen):
    request: IntakeRequest
    snapshot: State
    handoff: Handoff
    brief: EditBrief
    authority: EditAuthority
    profile: DeliveryProfile
    sources: tuple[SourceCaps, ...]
