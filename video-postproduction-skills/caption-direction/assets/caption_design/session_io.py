"""Exclusive checkpoints, actual analysis preparation and bounded QA routing."""
from __future__ import annotations
from pathlib import Path
from typing_extensions import assert_never
from .analysis import analyze, run_local
from .models import AnalysisRequest, Bounds, InputError
from .output import reserve_output
from .session import CaptionSession
from .session_types import (AnalysisPreparation, Artifact, FrameEvidence, QAProblem,
    QualityFeedback, Skill, QARecord)
from .values import canonical_hash

__all__=('save_session','load_session','prepare_analysis','apply_feedback','QAProblem','QualityFeedback')


def save_session(path: Path, session: CaptionSession) -> None:
    session.audit()
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x',encoding='utf-8') as stream:
        _=stream.write(session.model_dump_json(indent=2))


def load_session(path: Path) -> CaptionSession:
    session=CaptionSession.model_validate_json(path.read_text(encoding='utf-8'))
    session.audit()
    return session


def prepare_analysis(session: CaptionSession, output_dir: Path, samples: int = 5,
                     roi: Bounds | None = None) -> AnalysisPreparation:
    """Decode actual samples; semantic observations remain an agent task."""
    if session.next_action().kind!='analysis':
        raise InputError('unexpected_analysis')
    out=reserve_output(output_dir,canonical_hash(session))
    report=analyze(AnalysisRequest(video=session.source.path,sample_count=samples,roi=roi))
    frames: list[FrameEvidence]=[]
    for sample in report.samples:
        image=out/f'frame-{sample.frame:06}.png'
        _=run_local(['ffmpeg','-v','error','-n','-ss',str(report.fps.seconds(sample.frame)),
            '-i',str(session.source.path),'-frames:v','1',str(image)])
        frames.append(FrameEvidence(artifact=Artifact.capture(image),frame=sample.frame))
    session.source.check()
    result=AnalysisPreparation(report=report,frames=tuple(frames))
    with (out/'preparation.json').open('x',encoding='utf-8')as stream:
        _=stream.write(result.model_dump_json(indent=2))
    return result


def apply_feedback(session: CaptionSession, feedback: QualityFeedback) -> CaptionSession:
    """Revisit only the earliest affected specialist; every changed plan loses approval."""
    session.audit()
    feedback=QualityFeedback.model_validate(feedback.model_dump())
    if session.plan is None:
        raise InputError('plan_required')
    base=session.model_copy(update={'qa_history':(*session.qa_history,QARecord(plan_hash=session.plan.plan_hash,
        round_before=session.correction_rounds,feedback=feedback))})
    if not feedback.issues:
        report=feedback.report
        if session.rendered_video is None or report.structural!='PASS' or report.rendered!='PASS' or feedback.visual_samples=='FAIL' or any(f.severity=='error'for f in report.findings):
            raise InputError('qa_evidence_required')
        return session.recorded(base.model_copy(update={'qa_complete':True,'quality':feedback}),'qa')
    if session.correction_rounds>=2:
        return session.recorded(base.model_copy(update={'blocked_reason':'qa_retry_exhausted','approved_hash':None,'approval_reference':None,'rendered_video':None,'render_receipt':None,'qa_complete':False,'quality':None}),'qa_blocked')
    targets: list[Skill]=[]
    for issue in feedback.issues:
        match issue.kind:
            case 'layout': targets.append('typography')
            case 'contrast': targets.append('color')
            case 'timing': targets.append('motion')
            case 'source' | 'content':
                return session.recorded(base.model_copy(update={'blocked_reason':'analysis_or_user_revision_required: '+issue.detail,
                    'approved_hash':None,'approval_reference':None,'rendered_video':None,'render_receipt':None,'qa_complete':False,'quality':None}),'qa_blocked')
            case _: assert_never(issue.kind)
    if any(t not in session.required_skills for t in targets):
        result=base.model_copy(update={'decision':None,'results':(),'plan':None,'approved_hash':None,
            'approval_reference':None,'rendered_video':None,'render_receipt':None,'qa_complete':False,'quality':None,'correction_rounds':session.correction_rounds+1})
    else:
        earliest=min(session.required_skills.index(t)for t in targets)
        result=base.model_copy(update={'results':session.results[:earliest],'plan':None,'approved_hash':None,
            'approval_reference':None,'rendered_video':None,'render_receipt':None,'qa_complete':False,'quality':None,'correction_rounds':session.correction_rounds+1})
    return session.recorded(result,'qa_revision')
