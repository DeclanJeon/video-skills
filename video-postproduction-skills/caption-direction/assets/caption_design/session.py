"""Immutable analysis-first controller. The agent executes returned instructions."""
from __future__ import annotations
from pathlib import Path
from typing import Literal
from pydantic import Field
from PIL import Image
from .models import DesignRequest, DirectionPlan, InputError, Model
from .planner import design
from .qa import check
from .routing import required_skills, validate_specialist
from .session_types import (AnalysisPacket, Artifact, DirectionDecision, NextAction,
    Skill, SpecialistResult, StepRecord, QualityFeedback, ExportReceipt, QARecord)
from .values import canonical_hash


class CaptionSession(Model):
    schema_version: Literal['1'] = '1'
    source: Artifact
    analysis: AnalysisPacket | None = None
    decision: DirectionDecision | None = None
    results: tuple[SpecialistResult,...] = ()
    plan: DirectionPlan | None = None
    approved_hash: str | None = None
    approval_reference: Artifact | None = None
    rendered_video: Artifact | None = None
    render_receipt: Artifact | None = None
    qa_complete: bool = False
    quality: QualityFeedback | None = None
    qa_history: tuple[QARecord,...] = ()
    pending_analysis_refresh: str | None = None
    correction_rounds: int = Field(default=0,ge=0,le=2)
    blocked_reason: str | None = None
    history: tuple[StepRecord,...] = ()

    @classmethod
    def start(cls, source: Path) -> CaptionSession:
        return cls(source=Artifact.capture(source))

    @staticmethod
    def skill_path(skill: Skill) -> Path:
        names={'typography':'subtitle-typography','color':'subtitle-color-design',
            'motion':'subtitle-motion-design','graphics':'subtitle-motion-design'}
        return Path(__file__).resolve().parents[2]/'skills'/names[skill]/'SKILL.md'

    @property
    def required_skills(self) -> tuple[Skill,...]:
        return required_skills(self.decision) if self.decision else ()

    @property
    def working_request(self) -> DesignRequest:
        if self.results:
            return self.results[-1].proposal
        if self.decision is None:
            raise InputError('decision_required')
        return self.decision.request

    def audit(self) -> None:
        """Recheck references and dependencies on every transition and disk resume."""
        self.source.check()
        if self.analysis is None:
            if self.decision or self.results or self.plan or self.approved_hash or self.rendered_video or self.qa_complete:
                raise InputError('analysis_required')
            return
        packet=self.analysis
        videos=tuple(s for s in packet.report.sources if s.kind=='video')
        if len(videos)!=1 or videos[0].path.resolve()!=self.source.path or videos[0].sha256!=self.source.sha256:
            raise InputError('analysis_source_mismatch')
        if not packet.frames or len(packet.report.samples)<2:
            raise InputError('frame_evidence_required')
        seen: set[int]=set()
        for frame in packet.frames:
            frame.artifact.check()
            if frame.frame in seen or frame.frame>=packet.report.duration_frames:
                raise InputError('invalid_frame_evidence')
            seen.add(frame.frame)
            with Image.open(frame.artifact.path) as image:
                if image.size!=(packet.report.width,packet.report.height):
                    raise InputError('frame_size_mismatch')
        if not packet.observations or any(o.frame not in seen for o in packet.observations):
            raise InputError('observation_frame_required')
        if self.decision is None:
            if self.results or self.plan or self.approved_hash or self.rendered_video or self.qa_complete:
                raise InputError('decision_required')
            return
        d=self.decision
        if d.analysis_hash!=canonical_hash(packet):
            raise InputError('analysis_changed')
        if d.request.analysis.model_copy(update={'events':packet.report.events})!=packet.report:
            raise InputError('analysis_changed')
        if any(f not in seen for j in d.judgments for f in j.scene_frames):
            raise InputError('decision_frame_required')
        if any(j.content_source=='transcript_reviewed' for j in d.judgments) and packet.audio_review!='listened':
            raise InputError('listening_review_required')
        selected=required_skills(d)
        if len(self.results)>len(selected):
            raise InputError('unexpected_specialist')
        request=d.request
        for expected,result in zip(selected,self.results):
            if result.skill!=expected:
                raise InputError('unexpected_specialist',result.skill)
            if result.input_hash!=canonical_hash(request):
                raise InputError('specialist_input_changed')
            result.document.check()
            if result.document.path!=self.skill_path(result.skill):
                raise InputError('specialist_document_mismatch')
            validate_specialist(request,result)
            request=result.proposal
            if required_skills(d.model_copy(update={'request':request}))!=selected:
                raise InputError('route_changed_resubmit_decision')
        if self.plan is not None:
            if len(self.results)!=len(selected):
                raise InputError('specialist_results_required')
            if self.plan!=self.integrated_plan():
                raise InputError('plan_changed')
        if self.approved_hash is not None:
            if self.plan is None or self.approved_hash!=self.plan.plan_hash or self.approval_reference is None:
                raise InputError('current_plan_approval_required')
            self.approval_reference.check()
        if self.rendered_video is not None:
            if self.approved_hash is None:
                raise InputError('current_plan_approval_required')
            self.rendered_video.check()
            if self.render_receipt is None:
                raise InputError('export_receipt_required')
            self.render_receipt.check()
            receipt=ExportReceipt.model_validate_json(self.render_receipt.path.read_text(encoding='utf-8'))
            from .artifacts import inventory
            if receipt.video!=self.rendered_video or receipt.plan_hash!=self.approved_hash or receipt.source_sha256!=self.source.sha256 or receipt.video_info!=inventory((),(),self.rendered_video.path)[0]:
                raise InputError('export_receipt_mismatch')
            if receipt.source_audio_hash!=receipt.output_audio_hash or receipt.has_audio!=(receipt.source_audio_hash is not None):
                raise InputError('audio_bitstream_changed')
        if self.qa_complete and (self.rendered_video is None or self.quality is None or self.quality.issues or self.quality.report.structural!='PASS' or self.quality.report.rendered!='PASS'):
            raise InputError('qa_evidence_required')
        if not 0<=self.correction_rounds<=2:
            raise InputError('invalid_correction_rounds')

    def next_action(self) -> NextAction:
        self.audit()
        previous_qa=self.qa_history[-1]if self.qa_history else None
        if self.blocked_reason:
            return NextAction(kind='blocked',detail=self.blocked_reason,previous_qa=previous_qa)
        if self.analysis is None:
            return NextAction(kind='analysis',instruction=Path(__file__).resolve().parents[2]/'skills/video-caption-analysis/SKILL.md',detail=self.pending_analysis_refresh or 'Prepare actual metrics/frames, inspect frames, submit AnalysisPacket.',previous_qa=previous_qa)
        if self.decision is None:
            return NextAction(kind='decision',detail='Use analysis evidence to supply DirectionDecision, explicit recipes and reasons.')
        if len(self.results)<len(self.required_skills):
            skill=self.required_skills[len(self.results)]
            return NextAction(kind='specialist',skill=skill,instruction=self.skill_path(skill),detail='Execute this instruction; submit a typed proposal bound to current working_request.',previous_qa=previous_qa)
        if self.plan is None:
            return NextAction(kind='plan')
        if self.approved_hash is None:
            return NextAction(kind='approval',detail=self.plan.plan_hash)
        if self.rendered_video is None:
            return NextAction(kind='render')
        if not self.qa_complete:
            return NextAction(kind='qa')
        return NextAction(kind='complete',detail='Pipeline completed; unperformed playback/listening/platform/rights remain NOT_RUN.')

    def recorded(self, result: CaptionSession, action: str, skill: Skill | None = None, detail: str = '') -> CaptionSession:
        result.audit()
        record=StepRecord(action=action,input_hash=canonical_hash(self),output_hash=canonical_hash(result),skill=skill,detail=detail)
        return result.model_copy(update={'history':(*self.history,record)})

    def request_analysis_refresh(self, reason: str) -> CaptionSession:
        """Re-analyze the same source without losing QA history or correction budget."""
        self.audit()
        if self.analysis is None:
            raise InputError('analysis_required')
        if len(reason.strip())<8:
            raise InputError('refresh_reason_required')
        result=self.model_copy(update={'analysis':None,'decision':None,'results':(),'plan':None,
            'approved_hash':None,'approval_reference':None,'rendered_video':None,'render_receipt':None,
            'qa_complete':False,'quality':None,'blocked_reason':None,'pending_analysis_refresh':reason})
        return self.recorded(result,'analysis_refresh_requested',detail=reason)

    def submit_analysis(self, packet: AnalysisPacket) -> CaptionSession:
        if self.next_action().kind!='analysis':
            raise InputError('unexpected_analysis')
        packet=AnalysisPacket.model_validate(packet.model_dump())
        return self.recorded(self.model_copy(update={'analysis':packet,'pending_analysis_refresh':None}),'analysis')

    def submit_decision(self, decision: DirectionDecision) -> CaptionSession:
        self.audit()
        if self.analysis is None:
            raise InputError('analysis_required')
        result=self.model_copy(update={'decision':DirectionDecision.model_validate(decision.model_dump()),'results':(),
            'plan':None,'approved_hash':None,'approval_reference':None,'rendered_video':None,'render_receipt':None,'qa_complete':False,'quality':None,'blocked_reason':None})
        return self.recorded(result,'decision')

    def submit_skill(self, result: SpecialistResult) -> CaptionSession:
        action=self.next_action()
        if action.kind!='specialist' or action.skill!=result.skill:
            raise InputError('unexpected_specialist',result.skill)
        result=SpecialistResult.model_validate(result.model_dump())
        return self.recorded(self.model_copy(update={'results':(*self.results,result)}),'specialist',result.skill)

    def integrated_plan(self) -> DirectionPlan:
        """Carry specialist caveats into the exact artifact presented for approval."""
        plan=design(self.working_request)
        findings=tuple(dict.fromkeys((*plan.findings,*(f for r in self.results for f in r.findings))))
        return plan.model_copy(update={'findings':findings})

    def build_plan(self) -> CaptionSession:
        self.audit()
        if self.decision is None or len(self.results)!=len(self.required_skills):
            raise InputError('specialist_results_required')
        if self.next_action().kind!='plan':
            raise InputError('unexpected_plan')
        plan=self.integrated_plan()
        if check(plan).structural=='FAIL':
            raise InputError('structural_qa_failed')
        return self.recorded(self.model_copy(update={'plan':plan}),'plan')

    def approve(self, plan_hash: str, reference: Artifact) -> CaptionSession:
        if self.next_action().kind!='approval' or self.plan is None or self.plan.plan_hash!=plan_hash:
            raise InputError('current_plan_approval_required')
        reference.check()
        return self.recorded(self.model_copy(update={'approved_hash':plan_hash,'approval_reference':reference}),'approval')
