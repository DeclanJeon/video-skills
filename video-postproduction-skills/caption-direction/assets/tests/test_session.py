from _font_helper import TEST_FONT
"""Catch skipped analysis, fabricated routes, stale artifacts and bypassed ownership."""
from pathlib import Path
import importlib.util
import pytest
from PIL import Image
from caption_design.models import AnalysisReport, Bounds, Sample, SourceRef, TextEvent, DesignRequest, FontRef, InputError
from caption_design.values import SourceId, EventId, file_hash, canonical_hash


def inputs(tmp_path: Path):
    from caption_design.session_types import AnalysisPacket, FrameEvidence, Observation, Artifact
    source=tmp_path/'source.mp4';source.write_bytes(b'unit-fixture-not-a-decoded-video')
    image=tmp_path/'frame.png';Image.new('RGB',(320,180),'white').save(image)
    report=AnalysisReport(width=320,height=180,duration_frames=60,sources=(SourceRef(id=SourceId('video'),path=source,sha256=file_hash(source)),),samples=tuple(Sample(frame=f,region=Bounds(x=0,y=0,width=320,height=180),luminance=.5,edge_density=0,frame_difference=0,reference='unit fixture')for f in (0,59)))
    packet=AnalysisPacket(report=report,frames=(FrameEvidence(artifact=Artifact.capture(image),frame=0),),observations=(Observation(frame=0,description='Unit-test synthetic white frame, not real-media evidence.'),),sampling_limit='One synthetic frame; no semantic/audio coverage claim.')
    font_path=TEST_FONT
    from caption_design.typography import resolve_font, FontRequest
    font=resolve_font(FontRequest(path=font_path,family='Wanted Sans',style='Black',license_ref='existing local font; license not re-audited'))
    event=TextEvent(id=EventId('a'),text='함께 떠나요',recipe='hold',start_frame=0,end_frame=60,role='explanation',region=Bounds(x=10,y=110,width=300,height=60))
    request=DesignRequest(analysis=report.model_copy(update={'events':(event,)}),font=font,font_px=20)
    return source,packet,request


def decision(packet,request):
    from caption_design.session_types import DirectionDecision, EventJudgment
    return DirectionDecision(analysis_hash=canonical_hash(packet),request=request,style_rationale='Quiet, readable whole-phrase caption.',judgments=(EventJudgment(event_id=EventId('a'),intent='explain',content_source='provided',text_reference='User-provided unit fixture',reason='Static source; no motion is needed.',scene_frames=(0,)),))


def test_analysis_must_precede_routing_and_no_evidence_shortcut(tmp_path: Path):
    assert importlib.util.find_spec('caption_design.session') is not None, 'analysis-first controller missing'
    from caption_design.session import CaptionSession
    source,packet,request=inputs(tmp_path);s=CaptionSession.start(source)
    assert s.next_action().kind=='analysis'
    with pytest.raises(InputError,match='analysis_required'):s.submit_decision(decision(packet,request))
    with pytest.raises(InputError,match='frame_evidence_required'):s.submit_analysis(packet.model_copy(update={'frames':()}))
    s=s.submit_analysis(packet)
    assert s.next_action().kind=='decision'
    s=s.submit_decision(decision(packet,request))
    assert s.required_skills==('typography','color')
    assert s.next_action().skill=='typography'
    with pytest.raises(InputError,match='specialist_results_required'):s.build_plan()


def test_selected_outputs_bind_inputs_and_disallow_silent_text_changes(tmp_path: Path):
    from caption_design.session import CaptionSession
    from caption_design.session_types import SpecialistResult, Artifact
    source,packet,request=inputs(tmp_path);s=CaptionSession.start(source).submit_analysis(packet).submit_decision(decision(packet,request))
    def result(skill,proposal,input_hash=None):
        return SpecialistResult(skill=skill,input_hash=input_hash or canonical_hash(s.working_request),document=Artifact.capture(s.skill_path(skill)),proposal=proposal,notes=('Reviewed supplied frame and caption constraints.',))
    with pytest.raises(InputError,match='unexpected_specialist'):s.submit_skill(result('color',request))
    changed=request.model_copy(update={'analysis':request.analysis.model_copy(update={'events':(request.analysis.events[0].model_copy(update={'text':'다른 문구'}),)})})
    with pytest.raises(InputError,match='specialist_changed_unowned'):s.submit_skill(result('typography',changed))
    s=s.submit_skill(result('typography',request))
    with pytest.raises(InputError,match='specialist_input_changed'):s.submit_skill(result('color',request,'0'*64))
    s=s.submit_skill(result('color',request))
    assert s.next_action().kind=='plan'
    image=packet.frames[0].artifact.path;image.write_bytes(b'tampered')
    with pytest.raises(InputError,match='artifact_changed'):s.next_action()


def test_plan_requires_new_approval_after_owned_correction(tmp_path: Path):
    from caption_design.session import CaptionSession
    from caption_design.session_types import SpecialistResult, Artifact
    from caption_design.session_io import apply_feedback, QualityFeedback, QAProblem, save_session, load_session
    source,packet,request=inputs(tmp_path);s=CaptionSession.start(source).submit_analysis(packet).submit_decision(decision(packet,request))
    for skill in ('typography','color'):
        s=s.submit_skill(SpecialistResult(skill=skill,input_hash=canonical_hash(s.working_request),document=Artifact.capture(s.skill_path(skill)),proposal=s.working_request,notes=('Reviewed the actual supplied fixture.',)))
    s=s.build_plan()
    assert s.next_action().kind=='approval'
    approval=tmp_path/'approval.txt';approval.write_text('Unit fixture approval only, not a real-media user approval.')
    with pytest.raises(InputError,match='current_plan_approval_required'):s.approve('0'*64,Artifact.capture(approval))
    s=s.approve(s.plan.plan_hash,Artifact.capture(approval))
    assert s.next_action().kind=='render'
    path=tmp_path/'checkpoint.json';save_session(path,s)
    assert load_session(path)==s
    revised=apply_feedback(s,QualityFeedback(issues=(QAProblem(kind='contrast',detail='Fixture contrast review requests backing adjustment.'),)))
    assert revised.approved_hash is None and revised.plan is None
    assert revised.next_action().skill=='color'
    assert len(revised.results)==1 and revised.correction_rounds==1


def test_graphics_need_grounded_data_and_matching_intent(tmp_path: Path):
    from caption_design.session import CaptionSession
    from caption_design.session_types import Artifact, EventJudgment
    from caption_design.events import CounterData
    source,packet,request=inputs(tmp_path);s=CaptionSession.start(source).submit_analysis(packet)
    event=request.analysis.events[0].model_copy(update={'recipe':'count_up','data':CounterData(start=0,end=12)})
    request=request.model_copy(update={'renderer':'effectcraft','analysis':request.analysis.model_copy(update={'events':(event,)})})
    d=decision(packet,request)
    with pytest.raises(InputError,match='graphic_evidence_required'):s.submit_decision(d)
    data=tmp_path/'data.txt';data.write_text('User-provided unit fixture: 0 to 12.')
    d=d.model_copy(update={'judgments':(EventJudgment(event_id=EventId('a'),intent='quantify',content_source='provided',text_reference='Provided number',data_reference=Artifact.capture(data),reason='Show the supplied count, no invented data.',scene_frames=(0,)),)})
    assert s.submit_decision(d).required_skills==('typography','color','graphics')


def test_motion_is_conditional_and_auto_is_not_a_direction_decision(tmp_path: Path):
    from caption_design.session import CaptionSession
    source,packet,request=inputs(tmp_path);s=CaptionSession.start(source).submit_analysis(packet)
    moving=request.model_copy(update={'analysis':request.analysis.model_copy(update={'events':(request.analysis.events[0].model_copy(update={'recipe':'fade'}),)})})
    assert s.submit_decision(decision(packet,moving)).required_skills==('typography','color','motion')
    auto=request.model_copy(update={'analysis':request.analysis.model_copy(update={'events':(request.analysis.events[0].model_copy(update={'recipe':'auto'}),)})})
    with pytest.raises(InputError,match='explicit_recipe_required'):s.submit_decision(decision(packet,auto))


def test_source_and_analysis_cannot_be_swapped(tmp_path: Path):
    from caption_design.session import CaptionSession
    source,packet,request=inputs(tmp_path);s=CaptionSession.start(source).submit_analysis(packet)
    tampered=request.model_copy(update={'analysis':request.analysis.model_copy(update={'width':640})})
    with pytest.raises(InputError,match='analysis_changed'):s.submit_decision(decision(packet,tampered))
    source.write_bytes(b'changed')
    with pytest.raises(InputError,match='artifact_changed'):s.next_action()
