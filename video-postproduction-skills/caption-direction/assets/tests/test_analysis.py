"""Real local media metrics and honest unknown observations."""
from __future__ import annotations
import subprocess
from pathlib import Path
import pytest
from pydantic import ValidationError
from caption_design.models import AnalysisRequest, Bounds, Evidence, FrameInterval, TextEvent
from caption_design.analysis import analyze

@pytest.fixture
def clip(tmp_path: Path) -> Path:
    path=tmp_path/"scene.mp4"
    subprocess.run(["ffmpeg","-v","error","-y","-f","lavfi","-i","color=black:s=320x180:r=30:d=1","-f","lavfi","-i","color=white:s=320x180:r=30:d=1","-filter_complex","[0:v][1:v]concat=n=2:v=1:a=0","-c:v","libx264",str(path)],check=True)
    return path

def test_actual_dark_to_bright_roi_and_unknown_faces(clip):
    report=analyze(AnalysisRequest(video=clip,sample_count=3,roi=Bounds(x=30,y=90,width=200,height=60)))
    assert report.duration_frames==60
    assert report.samples[0].luminance<.01
    assert report.samples[-1].luminance>.95
    assert max(s.frame_difference for s in report.samples)>.9
    assert all(s.reference and s.region.x==30 for s in report.samples)
    assert next(e for e in report.evidence if e.property=="faces").value is None

def test_constant_motion_differs_from_cut(clip,tmp_path):
    constant=tmp_path/"constant.mp4"
    subprocess.run(["ffmpeg","-v","error","-y","-f","lavfi","-i","color=black:s=320x180:r=30:d=2","-c:v","libx264",str(constant)],check=True)
    quiet=analyze(AnalysisRequest(video=constant,sample_count=3))
    cut=analyze(AnalysisRequest(video=clip,sample_count=3))
    assert max(s.frame_difference for s in quiet.samples)==0
    assert max(s.frame_difference for s in cut.samples)>.9

def test_supplied_semantic_evidence_is_not_measurement(clip):
    note=Evidence(property="intent",value="contrast",origin="inferred",reference="human-frame0",interval=FrameInterval(start_frame=0,end_frame=30))
    report=analyze(AnalysisRequest(video=clip,annotations=(note,)))
    assert note in report.evidence and note.origin=="inferred"

def test_invalid_source_tail_and_roi(clip):
    with pytest.raises(ValidationError):
        analyze(AnalysisRequest(video=clip,events=(TextEvent(id="long",text="x",start_frame=0,end_frame=61),)))
    with pytest.raises(ValidationError):
        analyze(AnalysisRequest(video=clip,roi=Bounds(x=300,y=0,width=100,height=20)))

def test_event_overlap_preserved_as_explicit_warning(clip):
    events=(TextEvent(id="a",text="one",start_frame=0,end_frame=20),TextEvent(id="b",text="two",start_frame=10,end_frame=30))
    report=analyze(AnalysisRequest(video=clip,events=events,alignment="candidate"))
    assert report.alignment=="candidate"
    assert any(e.property=="overlapping_events" and e.value is True for e in report.evidence)
