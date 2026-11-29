"""Contract tests: reject corrupt time/provenance and broken references."""
from __future__ import annotations
import pytest
from pydantic import ValidationError
from caption_design.models import FPS, Evidence, TextEvent, AnalysisReport, ChannelProfile, SourceRef, canonical_hash

def test_fractional_frame_conversion():
    # Given NTSC FPS, when mapping one second, then shared boundaries round once.
    fps = FPS(num=30000, den=1001)
    assert fps.frame(1.0) == 30
    assert fps.seconds(30000) == 1001

@pytest.mark.parametrize("kwargs", [{"num":0}, {"den":0}, {"num":-1}])
def test_invalid_fps(kwargs):
    with pytest.raises(ValidationError):
        FPS(**kwargs)

@pytest.mark.parametrize("kwargs", [
    {"start_frame":2,"end_frame":1},
    {"start_frame":0,"end_frame":0},
    {"start_frame":-1,"end_frame":1},
    {"start_frame":0,"end_frame":4,"protected":[{"start":0,"end":50}]},
    {"start_frame":0,"end_frame":4,"reveals":[{"start":0,"end":2,"frame":5}]},
])
def test_invalid_events(kwargs):
    with pytest.raises(ValidationError):
        TextEvent(id="a", text="안 돼요", **kwargs)

def test_nonfinite_evidence_rejected():
    with pytest.raises(ValidationError):
        Evidence(property="luminance", value=float("nan"), origin="measured", reference="frame0")

def test_unknown_roundtrip_and_evidence_required():
    e = Evidence(property="faces", value=None, origin="observed")
    assert Evidence.model_validate_json(e.model_dump_json()).value is None
    with pytest.raises(ValidationError):
        Evidence(property="faces", value="none", origin="observed")

def test_duplicate_ids_and_overrun_rejected():
    e = TextEvent(id="a",text="안 돼요",start_frame=0,end_frame=10)
    for events in [(e,e), (e.model_copy(update={"end_frame":31}),)]:
        with pytest.raises(ValidationError):
            AnalysisReport(width=1080,height=1920,duration_frames=30,events=events)

def test_profile_hash_changes_and_extra_fields_rejected():
    p = ChannelProfile()
    assert canonical_hash(p) != canonical_hash(p.model_copy(update={"font_px":91}))
    with pytest.raises(ValidationError):
        ChannelProfile(unknown="ignored")

def test_bad_source_hash_rejected():
    with pytest.raises(ValidationError):
        SourceRef(id="v",path="x",sha256="oops")
