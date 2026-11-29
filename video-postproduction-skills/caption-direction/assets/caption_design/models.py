"""Public shared contract; related primitive models are re-exported."""
from __future__ import annotations
from pathlib import Path
from typing import Literal
from typing_extensions import Self
from pydantic import Field, model_validator
from .values import (Bounds, ChannelProfile, Evidence, EventId, FPS, Finding,
    FontRef, FontResolutionError, FrameInterval, InputError, LayoutConflict,
    Model, Palette, RecipeId, Renderer, RenderFailure, SourceRef, StaleApproval,
    UnsupportedCapability, canonical_hash, file_hash)
from .motion_types import MotionPlan
from .events import (DisplayAlias,ArrowData, ComparisonData, CounterData, ProgressData,
    ProtectedSpan, Reveal, StepsData, TextEvent)

__all__ = ("Bounds","ChannelProfile","Evidence","EventId","FPS","Finding","FontRef","FontResolutionError","FrameInterval","InputError","LayoutConflict","Model","Palette","RecipeId","Renderer","RenderFailure","SourceRef","StaleApproval","UnsupportedCapability","canonical_hash","file_hash","ArrowData","ComparisonData","CounterData","ProgressData","ProtectedSpan","Reveal","StepsData","TextEvent","DisplayAlias","Sample","AvoidRegion","AnalysisRequest","AnalysisReport","PhraseLayout","PhasePolicy","EventPhases","MotionRecipe","PlannedEvent","DesignRequest","DirectionPlan","RecipeBinding","ExecutionBinding","QAReport","CompileRequest","CompileResult","PreviewRequest","PreviewResult","ArtifactInfo")

class Sample(Model):
    frame: int = Field(ge=0)
    region: Bounds
    luminance: float = Field(ge=0,le=1)
    edge_density: float = Field(ge=0,le=1)
    frame_difference: float = Field(ge=0,le=1)
    reference: str
    # Dominant screen colour, measured from the same decoded frame. Kept optional so reports
    # written before colour sampling existed still validate; 0 means "not measured here".
    hue: float = Field(default=0.0,ge=0,le=360)
    saturation: float = Field(default=0.0,ge=0,le=1)
    warmth: float = Field(default=0.0,ge=-1,le=1)

class AvoidRegion(FrameInterval):
    bounds: Bounds
    reference: str = Field(min_length=1)

class AnalysisRequest(Model):
    video: Path
    events: tuple[TextEvent,...] = ()
    roi: Bounds | None = None
    sample_count: int = Field(default=5,ge=2,le=60)
    annotations: tuple[Evidence,...] = ()
    avoid: tuple[AvoidRegion,...] = ()
    alignment: Literal["unknown","candidate","reviewed"] = "unknown"

class AnalysisReport(Model):
    schema_version: Literal["2.0"] = "2.0"
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    fps: FPS = FPS()
    duration_frames: int = Field(gt=0)
    sources: tuple[SourceRef,...] = ()
    events: tuple[TextEvent,...] = ()
    samples: tuple[Sample,...] = ()
    evidence: tuple[Evidence,...] = ()
    avoid: tuple[AvoidRegion,...] = ()
    alignment: Literal["unknown","candidate","reviewed"] = "unknown"
    @model_validator(mode="after")
    def links(self) -> Self:
        for ids in ([e.id for e in self.events],[s.id for s in self.sources]):
            if len(ids) != len(set(ids)):
                raise InputError("duplicate_id")
        canvas = Bounds(x=0,y=0,width=self.width,height=self.height)
        for event in self.events:
            if event.end_frame > self.duration_frames:
                raise InputError("event_overrun",event.id)
            if event.region and not canvas.contains(event.region):
                raise InputError("region_outside_canvas",event.id)
        for region in self.avoid:
            if region.end_frame > self.duration_frames or not canvas.contains(region.bounds):
                raise InputError("invalid_avoid_region")
        for evidence in self.evidence:
            if evidence.interval and evidence.interval.end_frame > self.duration_frames:
                raise InputError("evidence_overrun")
        for sample in self.samples:
            if sample.frame >= self.duration_frames or not canvas.contains(sample.region):
                raise InputError("invalid_sample")
        return self

class PhraseLayout(Model):
    text: str
    lines: tuple[str,...]
    bounds: Bounds
    animated_bounds: Bounds
    font_px: int
    line_height: float
    line_widths: tuple[float,...]

class PhasePolicy(Model):
    entrance_ms: int = Field(default=0,ge=0)
    emphasis_ms: int = Field(default=0,ge=0)
    hold_min_ms: int = Field(default=200,ge=0)
    exit_ms: int = Field(default=0,ge=0)

class EventPhases(Model):
    entrance_frames: int = Field(default=0,ge=0)
    emphasis_frames: int = Field(default=0,ge=0)
    hold_frames: int = Field(ge=0)
    exit_frames: int = Field(default=0,ge=0)

class RendererEvidence(Model):
    renderer: Renderer
    state: Literal['implemented','render_verified','blocked'] = 'implemented'
    evidence_refs: tuple[str,...] = ()

class MotionRecipe(Model):
    id: RecipeId
    version: str = "1"
    intent: str
    target_unit: str
    backend_evidence: tuple[RendererEvidence,...] = ()
    prerequisites: tuple[str,...] = ()
    renderers: tuple[Renderer,...]
    evidence_state: Literal["reference_only","implemented","render_verified"] = "implemented"
    evidence_refs: tuple[str,...] = ()
    phases: PhasePolicy = PhasePolicy()
    easing: Literal["linear","hold"] = "linear"
    max_scale: float = Field(default=1,ge=1,le=2)
    applicability: tuple[str,...] = ()
    avoid: tuple[str,...] = ()
    compatibility: tuple[str,...] = ()
    exclusivity: tuple[str,...] = ("one recipe per event",)
    bounds_policy: Literal["measured_phrase_peak","reserved_graphic_region","resolved_motion_envelope"]
    duration_policy: Literal["readable_phrase","supplied_graphic_interval","readable_motion"]

class PlannedEvent(Model):
    motion_plan: MotionPlan | None = None
    event: TextEvent
    layout: PhraseLayout
    recipe: RecipeId
    scale: float = Field(ge=1,le=2)
    phases: EventPhases
    backing: bool
    palette: Palette
    reasons: tuple[str,...]

class DesignRequest(Model):
    analysis: AnalysisReport
    font: FontRef
    profile: ChannelProfile = ChannelProfile()
    renderer: Renderer = "ass"
    font_px: int | None = Field(default=None,ge=12,le=400)
    accent: str | None = Field(default=None,pattern=r"^#[0-9a-fA-F]{6}$")
    allow_disclosures: bool = False

class RecipeBinding(Model):
    id: RecipeId
    version: str = Field(min_length=1)

class ExecutionBinding(Model):
    adapter_version: str = Field(min_length=1)
    fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    runtime_signature: str | None = None
    motion_format_version: Literal["1"] | None = None
    capability_signature: str | None = None
    recipes: tuple[RecipeBinding,...]

class DirectionPlan(Model):
    schema_version: Literal["2.0","2.1"] = "2.1"
    analysis: AnalysisReport
    font: FontRef
    profile: ChannelProfile
    renderer: Renderer
    events: tuple[PlannedEvent,...]
    execution: ExecutionBinding
    findings: tuple[Finding,...] = ()
    @property
    def plan_hash(self) -> str:
        return canonical_hash(self)

class QAReport(Model):
    findings: tuple[Finding,...] = ()
    structural: Literal["NOT_RUN","PASS","FAIL"] = "NOT_RUN"
    rendered: Literal["NOT_RUN","PASS","FAIL"] = "NOT_RUN"
    playback: Literal["NOT_RUN","PASS","FAIL"] = "NOT_RUN"
    listening: Literal["NOT_RUN","PASS","FAIL"] = "NOT_RUN"
    platform: Literal["NOT_RUN","PASS","FAIL"] = "NOT_RUN"
    rights: Literal["NOT_RUN","PASS","FAIL"] = "NOT_RUN"

class CompileRequest(Model):
    plan: DirectionPlan
    accepted_plan_hash: str
    output_dir: Path

class CompileResult(Model):
    renderer: Renderer
    project: Path
    manifest: Path
    plan_hash: str
    execution: ExecutionBinding
    approximations: tuple[str,...] = ()

class PreviewRequest(CompileRequest):
    frames: tuple[int,...] = ()
    scale: float = Field(default=0.5,gt=0,le=1)
    video: bool = False

class ArtifactInfo(Model):
    path: Path
    kind: Literal["image","video"]
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    source_frame: int | None = Field(default=None,ge=0)
    frame_count: int | None = Field(default=None,gt=0)
    duration_s: float | None = Field(default=None,gt=0)
    fps: FPS | None = None

class PreviewResult(Model):
    compiled: CompileResult
    images: tuple[Path,...]
    video: Path | None = None
    qa: QAReport
    artifacts: tuple[ArtifactInfo,...] = ()
