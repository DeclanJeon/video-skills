"""Typed orchestration artifacts; observations are attestations, not detectors."""
from __future__ import annotations
from pathlib import Path
from typing import Literal
from pydantic import Field
from .models import AnalysisReport, ArtifactInfo, DesignRequest, EventId, Finding, InputError, Model, QAReport
from .values import file_hash

Skill = Literal['typography','color','motion','graphics']
Intent = Literal['explain','hook','emphasize','compare','connect','steps','quantify']


class Artifact(Model):
    path: Path
    sha256: str = Field(pattern=r'^[0-9a-f]{64}$')

    @classmethod
    def capture(cls, path: Path) -> Artifact:
        path=path.resolve()
        if not path.is_file():
            raise InputError('artifact_missing',str(path))
        return cls(path=path,sha256=file_hash(path))

    def check(self) -> None:
        if not self.path.is_file() or file_hash(self.path)!=self.sha256:
            raise InputError('artifact_changed',str(self.path))


class FrameEvidence(Model):
    artifact: Artifact
    frame: int = Field(ge=0)


class Observation(Model):
    frame: int = Field(ge=0)
    description: str = Field(min_length=8)
    origin: Literal['observed','inferred','unknown'] = 'observed'


class AnalysisPacket(Model):
    report: AnalysisReport
    frames: tuple[FrameEvidence,...]
    observations: tuple[Observation,...] = Field(min_length=1)
    sampling_limit: str = Field(min_length=8)
    audio_review: Literal['unknown','candidate','listened'] = 'unknown'


class EventJudgment(Model):
    event_id: EventId
    intent: Intent
    content_source: Literal['provided','on_screen_translation','transcript_candidate','transcript_reviewed','editorial_proposal']
    text_reference: str = Field(min_length=3)
    data_reference: Artifact | None = None
    reason: str = Field(min_length=8)
    scene_frames: tuple[int,...] = Field(min_length=1)


class DirectionDecision(Model):
    analysis_hash: str = Field(pattern=r'^[0-9a-f]{64}$')
    request: DesignRequest
    style_rationale: str = Field(min_length=8)
    judgments: tuple[EventJudgment,...] = Field(min_length=1)


class SpecialistResult(Model):
    skill: Skill
    input_hash: str = Field(pattern=r'^[0-9a-f]{64}$')
    document: Artifact
    proposal: DesignRequest
    notes: tuple[str,...] = Field(min_length=1)
    findings: tuple[Finding,...] = ()


class ExportReceipt(Model):
    source_sha256: str
    plan_hash: str
    video: Artifact
    video_info: ArtifactInfo
    has_audio: bool
    source_audio_hash: str | None
    output_audio_hash: str | None
    strict_decode: Literal['PASS'] = 'PASS'


class QAProblem(Model):
    kind: Literal['layout','contrast','timing','source','content']
    detail: str = Field(min_length=8)


class QualityFeedback(Model):
    issues: tuple[QAProblem,...] = ()
    report: QAReport = QAReport()
    visual_samples: Literal['NOT_RUN','PASS','FAIL'] = 'NOT_RUN'


class QARecord(Model):
    plan_hash: str = Field(pattern=r'^[0-9a-f]{64}$')
    round_before: int = Field(ge=0,le=2)
    feedback: QualityFeedback


class AnalysisPreparation(Model):
    report: AnalysisReport
    frames: tuple[FrameEvidence,...]


class NextAction(Model):
    kind: Literal['analysis','decision','specialist','plan','approval','render','qa','complete','blocked']
    skill: Skill | None = None
    instruction: Path | None = None
    detail: str = ''
    previous_qa: QARecord | None = None


class StepRecord(Model):
    action: str
    input_hash: str
    output_hash: str
    skill: Skill | None = None
    detail: str = ''
