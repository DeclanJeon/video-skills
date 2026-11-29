from _font_helper import TEST_FONT
"""Actual controlled-media acceptance; no production plan approval is implied."""
from pathlib import Path
import subprocess
from caption_design.session import CaptionSession
from caption_design.session_io import prepare_analysis, apply_feedback, QualityFeedback
from caption_design.session_render import render_session, audio_hash
from caption_design.session_types import AnalysisPacket, Artifact, DirectionDecision, EventJudgment, Observation, SpecialistResult, ExportReceipt, QAProblem
from caption_design.models import Bounds, DesignRequest, TextEvent, QAReport
from caption_design.typography import FontRequest,resolve_font
from caption_design.values import EventId,canonical_hash


def test_actual_pipeline_preserves_audio_and_full_video_extent(tmp_path: Path):
    source=tmp_path/'synthetic-test.mp4'
    subprocess.run(['ffmpeg','-v','error','-n','-f','lavfi','-i','color=c=blue:s=320x180:r=30:d=2',
        '-f','lavfi','-i','sine=frequency=220:duration=2','-c:v','libx264','-pix_fmt','yuv420p','-c:a','aac',str(source)],check=True,capture_output=True)
    s=CaptionSession.start(source)
    prep=prepare_analysis(s,tmp_path/'analysis',samples=3,roi=Bounds(x=10,y=110,width=300,height=60))
    packet=AnalysisPacket(report=prep.report,frames=prep.frames,observations=(Observation(frame=0,description='Controlled uniform blue test fixture, not a game or speech transcription.'),),sampling_limit='Three decoded fixture frames; no listening or real-media aesthetic claim.')
    s=s.submit_analysis(packet)
    font=resolve_font(FontRequest(path=TEST_FONT,license_ref='existing local test font'))
    event=TextEvent(id=EventId('fixture'),text='함께 떠나요',start_frame=0,end_frame=60,role='explanation',recipe='fade',region=Bounds(x=10,y=110,width=300,height=60))
    request=DesignRequest(analysis=prep.report.model_copy(update={'events':(event,)}),font=font,font_px=20)
    s=s.submit_decision(DirectionDecision(analysis_hash=canonical_hash(packet),request=request,style_rationale='Quiet whole-phrase fade on a controlled fixture.',judgments=(EventJudgment(event_id=event.id,intent='explain',content_source='provided',text_reference='Automated test fixture text only',reason='Bounded fade, no invented speech or per-word positions.',scene_frames=(0,)),)))
    assert s.required_skills==('typography','color','motion')
    for skill in s.required_skills:
        proposal=s.working_request
        if skill=='typography':proposal=proposal.model_copy(update={'font_px':24})
        s=s.submit_skill(SpecialistResult(skill=skill,input_hash=canonical_hash(s.working_request),document=Artifact.capture(s.skill_path(skill)),proposal=proposal,notes=('Controlled fixture input/output acceptance, not an agent behavior test.',)))
    s=s.build_plan()
    assert s.plan is not None
    approved=tmp_path/'fixture-approval.txt';approved.write_text('Automated controlled-fixture acceptance. NOT human approval for a real-media plan.')
    s=s.approve(s.plan.plan_hash,Artifact.capture(approved))
    s=render_session(s,tmp_path/'export')
    assert s.rendered_video is not None and s.render_receipt is not None
    receipt=ExportReceipt.model_validate_json(s.render_receipt.path.read_text())
    assert receipt.video_info.frame_count==60
    assert (receipt.video_info.width,receipt.video_info.height)==(320,180)
    assert audio_hash(source)==audio_hash(s.rendered_video.path)
    assert s.next_action().kind=='qa'
    revised=apply_feedback(s,QualityFeedback(issues=(QAProblem(kind='contrast',detail='Controlled post-render feedback: adjust backing for the next plan.'),)))
    assert revised.next_action().skill=='color'
    assert revised.next_action().previous_qa.feedback.issues[0].kind=='contrast'
    assert revised.approved_hash is None and revised.render_receipt is None
    assert revised.qa_history[-1].plan_hash==s.plan.plan_hash
    s=apply_feedback(s,QualityFeedback(report=QAReport(structural='PASS',rendered='PASS')))
    assert s.next_action().kind=='complete'
    assert s.quality is not None and s.quality.report.listening=='NOT_RUN'
    assert [h.action for h in s.history]==['analysis','decision','specialist','specialist','specialist','plan','approval','render','qa']
