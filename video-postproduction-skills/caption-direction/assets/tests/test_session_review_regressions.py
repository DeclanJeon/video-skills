from _font_helper import TEST_FONT
"""Independent findings: refresh, stream identity, resumed QA context and warnings."""
from pathlib import Path
import subprocess
import pytest
from caption_design.models import Bounds, Finding, InputError
from caption_design.session import CaptionSession
from caption_design.session_io import apply_feedback,load_session,save_session,prepare_analysis,QualityFeedback,QAProblem
from caption_design.session_types import SpecialistResult,Artifact
from caption_design.values import canonical_hash
from test_session import inputs,decision
from test_session_io import ready


def test_roi_refresh_preserves_round_budget_and_history_but_invalidates_dependents(tmp_path: Path):
    s=ready(tmp_path)
    s=apply_feedback(s,QualityFeedback(issues=(QAProblem(kind='contrast',detail='New text placement is outside the old sampled ROI.'),)))
    previous_history=s.history
    method=getattr(s,'request_analysis_refresh',None)
    assert method is not None, 'supported analysis refresh transition missing'
    refreshed=s.request_analysis_refresh('Typography moved outside sampled ROI; resample the top region.')
    assert refreshed.next_action().kind=='analysis'
    assert refreshed.correction_rounds==1
    assert refreshed.history[:len(previous_history)]==previous_history
    assert refreshed.decision is None and not refreshed.results
    assert refreshed.plan is None and refreshed.approved_hash is None
    fresh=tmp_path/'fresh';fresh.mkdir()
    source,packet,request=inputs(fresh)
    # Keep the original source identity; this is new analysis of the SAME source.
    original=s.source
    packet=packet.model_copy(update={'report':packet.report.model_copy(update={'sources':s.analysis.report.sources})})
    accepted=refreshed.submit_analysis(packet)
    assert accepted.source==original and accepted.next_action().kind=='decision'
    assert accepted.correction_rounds==1


def test_qa_reason_and_previous_status_survive_revision_and_disk_resume(tmp_path: Path):
    s=ready(tmp_path);reason='Backing needs adjustment because the late frame is bright.'
    feedback=QualityFeedback(issues=(QAProblem(kind='contrast',detail=reason),))
    revised=apply_feedback(s,feedback)
    path=tmp_path/'revised.json';save_session(path,revised)
    resumed=load_session(path)
    records=getattr(resumed,'qa_history',())
    assert records, 'QA feedback was discarded from the revision checkpoint'
    assert records[-1].feedback==feedback
    assert records[-1].plan_hash==s.plan.plan_hash
    assert resumed.next_action().previous_qa.feedback.issues[0].detail==reason
    assert resumed.next_action().skill=='color'
    assert resumed.quality is None, 'Old QA must not become current-plan approval'


def test_specialist_warning_is_part_of_the_approval_plan_and_check(tmp_path: Path):
    from caption_design.qa import check
    source,packet,request=inputs(tmp_path)
    s=CaptionSession.start(source).submit_analysis(packet).submit_decision(decision(packet,request))
    warning=Finding(code='sampled_subject_collision_unreviewed',severity='warning',detail='Subject motion between sampled frames still needs playback review.')
    for skill in s.required_skills:
        s=s.submit_skill(SpecialistResult(skill=skill,input_hash=canonical_hash(s.working_request),document=Artifact.capture(s.skill_path(skill)),proposal=s.working_request,notes=('Actual fixture contract review, caveat explicitly retained.',),findings=(warning,)if skill=='color'else()))
    s=s.build_plan();assert s.plan is not None
    assert warning in s.plan.findings
    assert warning in check(s.plan).findings
    s.audit()


def make_multistream(path: Path) -> None:
    subprocess.run(['ffmpeg','-v','error','-n','-f','lavfi','-i','color=c=red:s=320x180:r=30:d=1',
        '-f','lavfi','-i','color=c=blue:s=320x180:r=30:d=1','-map','0:v','-map','1:v',
        '-c:v','libx264','-pix_fmt','yuv420p','-disposition:v:0','0','-disposition:v:1','default',str(path)],check=True,capture_output=True)


def test_multivideo_source_is_explicitly_rejected_before_sampling(tmp_path: Path):
    source=tmp_path/'two-streams.mp4';make_multistream(source)
    out=tmp_path/'analysis'
    with pytest.raises(InputError,match='single_video_stream_required'):
        prepare_analysis(CaptionSession.start(source),out,samples=3,roi=Bounds(x=0,y=0,width=320,height=180))
    assert not tuple(out.glob('frame-*.png'))


def test_low_level_execution_also_rejects_multivideo_before_output(tmp_path: Path):
    from caption_design.models import AnalysisReport,SourceRef,DesignRequest,TextEvent,CompileRequest
    from caption_design.typography import FontRequest,resolve_font
    from caption_design.planner import design
    from caption_design.cli import compile_approved
    from caption_design.values import SourceId,EventId,file_hash
    source=tmp_path/'two-streams.mp4';make_multistream(source)
    font=resolve_font(FontRequest(path=TEST_FONT,license_ref='existing test font'))
    report=AnalysisReport(width=320,height=180,duration_frames=30,sources=(SourceRef(id=SourceId('video'),path=source,sha256=file_hash(source)),),events=(TextEvent(id=EventId('x'),text='함께',recipe='hold',start_frame=0,end_frame=30,region=Bounds(x=10,y=110,width=300,height=60)),))
    plan=design(DesignRequest(analysis=report,font=font,font_px=20));out=tmp_path/'forbidden-export'
    with pytest.raises(InputError,match='single_video_stream_required'):
        compile_approved(CompileRequest(plan=plan,accepted_plan_hash=plan.plan_hash,output_dir=out))
    assert not out.exists()
