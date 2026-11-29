"""Catch stale checkpoint and render/QA approval bypasses through real interfaces."""
from pathlib import Path
import importlib.util
import json
import subprocess
import sys
import pytest
from caption_design.session import CaptionSession
from caption_design.session_io import load_session,save_session,apply_feedback,QualityFeedback,QAProblem
from caption_design.session_types import Artifact,SpecialistResult
from caption_design.values import canonical_hash, InputError
from test_session import inputs,decision


def ready(tmp_path: Path) -> CaptionSession:
    source,packet,request=inputs(tmp_path)
    s=CaptionSession.start(source).submit_analysis(packet).submit_decision(decision(packet,request))
    for skill in s.required_skills:
        s=s.submit_skill(SpecialistResult(skill=skill,input_hash=canonical_hash(s.working_request),document=Artifact.capture(s.skill_path(skill)),proposal=s.working_request,notes=('Checked the supplied frame and whole-phrase proposal.',)))
    return s.build_plan()


def test_checkpoints_are_exclusive_and_cannot_skip_qa(tmp_path: Path):
    s=ready(tmp_path);path=tmp_path/'session.json';save_session(path,s)
    with pytest.raises(FileExistsError):save_session(path,s)
    data=json.loads(path.read_text());data['qa_complete']=True
    bad=tmp_path/'bad.json';bad.write_text(json.dumps(data))
    with pytest.raises(InputError,match='qa_evidence_required'):load_session(bad)


def test_qa_budget_stops_instead_of_looping_forever(tmp_path: Path):
    s=ready(tmp_path)
    for _ in range(2):
        s=apply_feedback(s,QualityFeedback(issues=(QAProblem(kind='contrast',detail='Actual contrast is still below the readable target.'),)))
        assert s.next_action().skill=='color'
        s=s.submit_skill(SpecialistResult(skill='color',input_hash=canonical_hash(s.working_request),document=Artifact.capture(s.skill_path('color')),proposal=s.working_request,notes=('Rechecked backing and full-phrase contrast.',)))
        s=s.build_plan()
    blocked=apply_feedback(s,QualityFeedback(issues=(QAProblem(kind='contrast',detail='Actual contrast issue remains unresolved after two corrections.'),)))
    assert blocked.next_action().kind=='blocked'
    assert blocked.blocked_reason=='qa_retry_exhausted'
    assert len(blocked.qa_history)==3
    assert 'unresolved' in blocked.next_action().previous_qa.feedback.issues[0].detail


def test_render_requires_approved_current_plan_before_creating_output(tmp_path: Path):
    assert importlib.util.find_spec('caption_design.session_render') is not None, 'approved final export missing'
    from caption_design.session_render import render_session
    s=ready(tmp_path);out=tmp_path/'must-not-exist'
    with pytest.raises(InputError,match='current_plan_approval_required'):render_session(s,out)
    assert not out.exists()


def test_cli_starts_at_analysis_and_surfaces_next_action(tmp_path: Path):
    assert importlib.util.find_spec('caption_design.session_cli') is not None, 'session CLI missing'
    source=tmp_path/'source.mp4';source.write_bytes(b'unit CLI fixture')
    checkpoint=tmp_path/'start.json'
    done=subprocess.run([sys.executable,'-m','caption_design.session_cli','start','--video',str(source),'--out',str(checkpoint)],capture_output=True,text=True,env={**__import__('os').environ,'PYTHONPATH':str(Path(__file__).resolve().parents[1])})
    assert done.returncode==0,done.stderr
    assert json.loads(done.stdout)['next_action']['kind']=='analysis'
    assert load_session(checkpoint).analysis is None
