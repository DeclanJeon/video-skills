"""Literal route cases complete the plan's graphic and QA branch coverage."""
from pathlib import Path
import pytest
from caption_design.events import CounterData,ComparisonData,ArrowData,StepsData,ProgressData
from caption_design.session import CaptionSession
from caption_design.session_io import apply_feedback,QualityFeedback,QAProblem
from caption_design.session_types import Artifact,EventJudgment
from caption_design.values import InputError,RecipeId
from test_session import inputs,decision
from test_session_io import ready


@pytest.mark.parametrize('recipe,intent,data',[
    ('comparison_panel','compare',ComparisonData(left='A',right='B')),
    ('connector_arrow','connect',ArrowData(start=(10,10),end=(100,50))),
    ('step_card','steps',StepsData(labels=('First','Second'))),
    ('count_up','quantify',CounterData(start=0,end=12)),
    ('progress_bar','quantify',ProgressData(start=0,end=1)),
])
def test_grounded_graphic_routes_to_graphics_not_text_motion(tmp_path: Path,recipe: RecipeId,intent,data):
    source,packet,request=inputs(tmp_path)
    event=request.analysis.events[0].model_copy(update={'recipe':recipe,'data':data})
    request=request.model_copy(update={'renderer':'effectcraft','analysis':request.analysis.model_copy(update={'events':(event,)})})
    reference=tmp_path/'provided-data.txt';reference.write_text('Controlled user-provided graphic fixture only.')
    d=decision(packet,request).model_copy(update={'judgments':(EventJudgment(event_id=event.id,intent=intent,content_source='provided',text_reference='Controlled supplied graphic data',data_reference=Artifact.capture(reference),reason='Show only the supplied structured data; no invented information.',scene_frames=(0,)),)})
    s=CaptionSession.start(source).submit_analysis(packet).submit_decision(d)
    assert s.required_skills==('typography','color','graphics')
    bad=d.model_copy(update={'judgments':(d.judgments[0].model_copy(update={'intent':'hook'}),)})
    with pytest.raises(InputError,match='graphic_evidence_required'):s.submit_decision(bad)


@pytest.mark.parametrize('kind,action,skill',[
    ('layout','specialist','typography'),
    ('contrast','specialist','color'),
    ('timing','decision',None),
    ('source','blocked',None),
    ('content','blocked',None),
])
def test_qa_issues_return_to_correct_owner_or_explicit_input_gate(tmp_path: Path,kind,action,skill):
    s=ready(tmp_path)
    revised=apply_feedback(s,QualityFeedback(issues=(QAProblem(kind=kind,detail='Concrete controlled fixture problem requiring the named owner.'),)))
    assert revised.next_action().kind==action
    assert revised.next_action().skill==skill
    assert revised.approved_hash is None
    if kind=='source':
        refreshed=revised.request_analysis_refresh('Source observations require a fresh same-source inspection.')
        assert refreshed.next_action().kind=='analysis'
        assert refreshed.next_action().previous_qa.feedback.issues[0].kind=='source'
