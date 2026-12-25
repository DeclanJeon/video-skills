"""Immutable boundary contracts. Evidence is reported, never inferred by a model."""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Annotated, ClassVar, Literal, NewType, override

from pydantic import BaseModel, ConfigDict, Field, JsonValue, TypeAdapter, model_validator

ClipId = NewType("ClipId", str)
AttemptId = NewType("AttemptId", str)
Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Nonempty = Annotated[str, Field(min_length=1)]
Positive = Annotated[int, Field(gt=0)]
AudioPath = Literal["native", "separate", "hybrid"]
HybridStrategy = Literal["sfx_native", "cut_level"]
CutAudioPath = Literal["native", "separate", "silent"]
# Why a cut is silent. Silence is never an agent preference: native audio is generated in the video unless the user asked otherwise.
SilentBasis = Literal["user_request", "scripted_silence", "user_approved_fallback"]
JoinRelation = Literal["continuous_action", "angle_change", "reaction", "spatial_move",
                       "time_elision", "cross_cut", "flashback", "intentional_discontinuity"]
# Labels written by earlier projects (read-only compatibility). New batches must use the eight kinds above.
LegacyJoinRelation = Literal["continuous_scene_cut", "continuous_subclip", "hard_cut_scene_transition"]
StartSource = Literal["panel", "prev_tail", "prev_ref"]
EndSource = Literal["none", "end_panel", "shared_next_panel"]
# Relations that continue the same place/time: the following clip starts from the previous accepted take by default.
LEGACY_RELATIONS: frozenset[str] = frozenset({"continuous_scene_cut", "continuous_subclip", "hard_cut_scene_transition"})
CHAIN_RELATIONS: frozenset[str] = frozenset({"continuous_action", "angle_change", "reaction", "spatial_move"})


@dataclass
class ContractError(Exception):
    """Typed exception; mutable because contextlib must attach __traceback__."""
    code: str
    detail: str

    @override
    def __str__(self) -> str:
        return f"{self.code}: {self.detail}"


class Frozen(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)


class Pin(Frozen):
    id: Nonempty
    version: Nonempty
    sha256: Digest
    path: Nonempty


class SourceRange(Frozen):
    start: Annotated[int, Field(ge=0)]
    end: Positive

    @model_validator(mode="after")
    def ordered(self) -> SourceRange:
        if self.end <= self.start:
            raise ContractError("range", "end must exceed start")
        return self


class Requirement(Frozen):
    id: Nonempty
    shot: Nonempty
    panels: tuple[str, ...]
    modality: str = "video"
    locator: Nonempty


class Reference(Frozen):
    source_clip: ClipId
    role: Nonempty
    modality: Nonempty
    imports: tuple[str, ...]
    excludes: tuple[str, ...] = ()
    required: bool = True
    omission_evidence: str | None = None


class VoiceRefBinding(Frozen):
    character_id: Nonempty
    kind: Literal["voice_sample", "speech_video"]
    pin: Pin


class DeferredCue(Frozen):
    id: Nonempty
    cue_kind: Literal["bgm", "ost", "sfx", "ambience", "diegetic"] = "bgm"
    use_stage: Literal["post_only", "design_only", "generation_input"] = "post_only"
    pin: Pin | None = None
    shot_id: str | None = None


class ModeReferenceCap(Frozen):
    images: Annotated[int, Field(ge=0)] = 0
    videos: Annotated[int, Field(ge=0)] = 0
    audio: Annotated[int, Field(ge=0)] = 0
    entities: bool = False


class ModeReferenceCaps(Frozen):
    i2v: ModeReferenceCap = ModeReferenceCap()
    flf2v: ModeReferenceCap = ModeReferenceCap()
    keyframe_multi: ModeReferenceCap = ModeReferenceCap()
    r2v: ModeReferenceCap = ModeReferenceCap()
    video_edit: ModeReferenceCap = ModeReferenceCap()
    video_extend: ModeReferenceCap = ModeReferenceCap()


class AudioPolicyTransition(Frozen):
    clip_id: ClipId | None = None
    old_path: AudioPath
    new_path: AudioPath
    reason: Nonempty
    rule_pin: str | None = None
    evidence: Pin | None = None


class Clip(Frozen):
    id: ClipId
    shots: tuple[str, ...]
    requirements: tuple[str, ...]
    duration_s: Annotated[float, Field(gt=0)]
    prompt: Pin
    assets: tuple[Pin, ...] = ()
    dependencies: tuple[Pin, ...] = ()
    references: tuple[Reference, ...] = ()
    audio_required: bool = False
    audio_path: AudioPath = "separate"
    hybrid_strategy: HybridStrategy | None = None
    cut_audio_path: CutAudioPath | None = None
    has_speech: bool = False
    character_voice_refs: tuple[VoiceRefBinding, ...] = ()
    post_deferred_cues: tuple[DeferredCue, ...] = ()
    silent_basis: SilentBasis | None = None
    seed: int | None = None
    palette_lock: str | None = None
    negative_prompt: str | None = None
    provider_params: dict[str, JsonValue] = Field(default_factory=dict)


def clip_hash_payload(clip: Clip) -> dict[str, object]:
    """Serialize Clip while omitting default-valued new fields so existing authority/fingerprint hashes stay stable."""
    defaults: dict[str, object] = {
        "audio_path": "separate",
        "hybrid_strategy": None,
        "cut_audio_path": None,
        "has_speech": False,
        "character_voice_refs": [],
        "post_deferred_cues": [],
        "silent_basis": None,
        "seed": None,
        "palette_lock": None,
        "negative_prompt": None,
        "provider_params": {},
    }
    data: dict[str, object] = clip.model_dump(mode="json")
    for key, default in defaults.items():
        if key in data and data[key] == default:
            del data[key]
    return data


class JoinPlan(Frozen):
    id: Nonempty
    before: ClipId
    after: ClipId
    relation: JoinRelation | LegacyJoinRelation
    reveal_order: tuple[str, ...]
    allowed_changes: tuple[str, ...] = ()
    locator: Nonempty
    start_source: StartSource = "panel"
    end_source: EndSource = "none"
    exception: str | None = None


class Batch(Frozen):
    id: Nonempty
    revision: Positive = 1
    scope_revision: Nonempty
    coverage: tuple[Requirement, ...]
    clips: tuple[Clip, ...]
    edit_order: tuple[ClipId, ...]
    joins: tuple[JoinPlan, ...] = ()
    genre_context: dict[str, JsonValue] | None = None


class Playback(Frozen):
    asset_hash: Digest
    source_range: SourceRange
    reviewer: Nonempty
    evidence: Nonempty
    video_watched: bool
    audio_listened: bool = False
    silent_narrative_watched: bool = False


class Take(Frozen):
    id: Nonempty
    clip_id: ClipId
    attempt_id: AttemptId | None
    origin: Literal["generated", "approved_reuse"] = "generated"
    asset: Pin
    frame_count: Positive
    fps: Annotated[float, Field(gt=0)]
    cfr: bool = True
    pts_evidence: str | None = None
    width: Positive
    height: Positive
    has_audio: bool
    decode_evidence: Nonempty
    source_range: SourceRange
    range_revision: Positive = 1
    fingerprint: Digest
    audio_path: AudioPath = "separate"
    external_audio_stems: tuple[Pin, ...] = ()
    total_frames: Positive | None = None

    @model_validator(mode="after")
    def within_source(self) -> Take:
        if (self.origin == "generated") != (self.attempt_id is not None):
            raise ContractError("attempt", "generated takes need a real attempt; supplied takes must not invent one")
        if self.source_range.end > self.frame_count:
            raise ContractError("range", "selected range exceeds source")
        if not self.cfr and not self.pts_evidence:
            raise ContractError("timebase", "VFR needs explicit PTS/conform evidence")
        return self


class Verdict(StrEnum):
    ACCEPTED = "accepted"
    CONDITIONAL = "conditional"
    REJECTED = "rejected"


class PrevisQAReport(Frozen):
    """Hash-bound post-generation QA checklist for a previs-generated take (DES-94 W20)."""
    format: Literal["previs-generation-qa/1"]
    clip_id: ClipId
    take_id: Nonempty
    prepared_request_hash: Digest
    take_asset_sha256: Digest
    plate_asset_sha256: Digest
    duration_s: Annotated[float, Field(gt=0)]
    probe: dict[str, JsonValue]
    camera: dict[str, JsonValue]
    comparison: Pin
    visual_verdict: Literal["PASS", "REVIEW", "FAIL"]
    visual_evidence: Pin
    visual_checks: dict[str, bool]


class Review(Frozen):
    verdict: Verdict
    fulfilled: tuple[str, ...]
    playback: Playback
    defects: tuple[str, ...] = ()
    post_fix: str | None = None
    post_receiver: str | None = None
    conditional_policy: str | None = None
    previs_qa: Pin | None = None


class Selection(Frozen):
    take: Take
    review: Review
    reviewed_fingerprint: Digest
    approval: Authority
    acceptance_revision: Positive
    valid: bool = True


class Phase(StrEnum):
    SUBMITTING = "submitting"
    UNKNOWN = "unknown"
    SUBMITTED = "submitted"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "remote_failed"
    CANCELLED = "cancelled"
    NOT_RECEIVED = "not_received"
    DOWNLOADED = "downloaded"


class Capability(Frozen):
    account: Nonempty
    model: Nonempty
    transport: Nonempty
    mode: Nonempty
    roles: tuple[str, ...]
    modalities: tuple[str, ...]
    max_references: Annotated[int, Field(ge=0)]
    max_active: Positive
    durations: tuple[float, ...]
    width: Positive
    height: Positive
    audio: bool
    evidence: Pin
    observed_mode: Nonempty
    voice_reference: bool = False
    speech_video_reference: bool = False
    dialogue_languages: tuple[Nonempty, ...] = ()
    mode_reference_caps: ModeReferenceCaps | None = None


class ApprovedConfig(Frozen):
    clip_id: ClipId
    scope_revision: Nonempty
    coverage_hash: Digest
    clip_hash: Digest
    duration_s: Annotated[float, Field(gt=0)]
    width: Positive
    height: Positive
    audio_requested: bool
    audio_path: AudioPath = "separate"
    reuse_source: Pin | None = None
    reuse_range: SourceRange | None = None


class Authority(Frozen):
    id: Nonempty
    clips: tuple[ClipId, ...]
    allowed_hashes: tuple[str, ...]
    configurations: tuple[ApprovedConfig, ...]
    account: Nonempty
    model: Nonempty
    transport: Nonempty
    mode: Nonempty
    max_attempts: Positive = 1
    max_active: Positive = 1
    upload: bool = False
    generation: bool = False
    reuse: bool = False
    evidence: Pin


class DerivedAssetLineage(Frozen):
    source_asset_sha256: Digest
    source_range: SourceRange
    transform: Literal["extract_tail_frame", "extract_tail_slice"]
    selected_frame_index: int
    sharpness_score: float
    output_sha256: Digest


class Binding(Frozen):
    pin: Pin
    source_clip: ClipId | None = None
    source_range: SourceRange | None = None
    range_revision: int | None = None
    acceptance_revision: int | None = None
    role: Nonempty
    modality: Nonempty
    imports: tuple[str, ...]
    excludes: tuple[str, ...] = ()
    native_asset_id: Nonempty
    native_reference_id: Nonempty
    ready: bool
    derived_from: DerivedAssetLineage | None = None


class Prepared(Frozen):
    clip_id: ClipId
    fingerprint: Digest
    capability: Capability
    authority: Authority
    bindings: tuple[Binding, ...]
    prompt: Pin
    prompt_text: Nonempty
    audio_requested: bool
    audio_path: AudioPath = "separate"
    duration_s: Annotated[float, Field(gt=0)]
    request_hash: Digest
    seed: int | None = None
    palette_lock: str | None = None
    negative_prompt: str | None = None
    provider_params: dict[str, JsonValue] = Field(default_factory=dict)


class Attempt(Frozen):
    id: AttemptId
    prepared: Prepared
    phase: Phase
    job_id: str | None = None
    terminal_evidence: str | None = None
    # Round 18 time instrumentation (ISO-8601, optional): null = unrecorded,
    # never 0. reserved_at is the journal time before submission;
    # observed_at is the latest receipt observation; terminal_observed_at is
    # the first terminal (succeeded/failed/cancelled/not_received) observation
    # so failures keep a terminal time and a later download cannot stretch
    # the generation elapsed time. Old state without these fields still loads.
    reserved_at: str | None = None
    observed_at: str | None = None
    terminal_observed_at: str | None = None


class Receipt(Frozen):
    phase: Phase
    job_id: str | None = None
    evidence: Nonempty
    request_hash: Digest
    credits: float | None = None  # P2: real spend if the provider receipt shows it (null != 0)
    credits_source: str = "unknown"  # receipt_exact|derived|manual|refunded|unknown
    observed_at: str | None = None  # Round 18: when this phase was observed (null = unrecorded)


class JoinReview(Frozen):
    join_id: Nonempty
    before_take: Nonempty
    after_take: Nonempty
    before_revision: Positive
    after_revision: Positive
    before_range_revision: Positive
    after_range_revision: Positive
    reveal_order: tuple[str, ...]
    passed: bool
    evidence: Nonempty
    continuous_playback: bool
    observed_changes: tuple[str, ...] = ()


class ReviewRender(Frozen):
    artifact: Pin
    manifest: Pin
    selection_hash: Digest


class FlowReview(Frozen):
    review_render: ReviewRender
    selection_hash: Digest
    clip_order: tuple[ClipId, ...]
    passed: bool
    evidence: Nonempty
    continuous_playback: bool
    audio_listened: bool


class ScopeChangeRecord(Frozen):
    evidence: Pin
    old_source: Pin
    new_source: Pin
    old_scope_revision: Nonempty
    new_scope_revision: Nonempty
    removed: tuple[str, ...]
    added: tuple[str, ...]
    changed: tuple[str, ...]
    asset_changes: tuple[str, ...]


class State(Frozen):
    revision: Annotated[int, Field(ge=0)] = 0
    batch: Batch
    approved_coverage: tuple[Requirement, ...]
    coverage_source: Pin
    attempts: tuple[Attempt, ...] = ()
    selections: tuple[Selection, ...] = ()
    history: tuple[Selection, ...] = ()
    join_reviews: tuple[JoinReview, ...] = ()
    change_evidence: tuple[str, ...] = ()
    scope_history: tuple[ScopeChangeRecord, ...] = ()
    audio_history: tuple[AudioPolicyTransition, ...] = ()
    observed_input_issues: tuple[str, ...] = ()


class ClipAudioPath(Frozen):
    clip_id: Nonempty
    audio_path: CutAudioPath
    has_speech: bool = False


class Handoff(Frozen):
    batch_id: Nonempty
    scope_revision: Nonempty
    selection_hash: Digest
    selections: tuple[Selection, ...]
    joins: tuple[JoinReview, ...]
    flow: FlowReview
    receiver: Nonempty
    rights_evidence: Nonempty
    handles: tuple[tuple[str, int, int], ...]
    handle_policy: str = "No reviewed exterior handles supplied; zero certified. Raw margins remain available for separate post review."
    audio_path: AudioPath = "separate"
    clip_audio_paths: tuple[ClipAudioPath, ...] = ()
    post_deferred_cues: tuple[DeferredCue, ...] = ()
    delivery_aspect: str | tuple[str, ...] | None = None
    vertical_mode: str | None = None
    genre_context: dict[str, JsonValue] | None = None


class StateSnapshot(Frozen):
    production: State


def unwrap_state(raw: bytes | str) -> State:
    parsed = TypeAdapter(State | StateSnapshot).validate_json(raw)
    return parsed.production if isinstance(parsed, StateSnapshot) else parsed
