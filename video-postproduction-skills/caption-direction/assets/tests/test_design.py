"""Selection and gating behavior, not prose/constant snapshots."""
from __future__ import annotations
from pathlib import Path
import pytest
from caption_design.models import (AnalysisReport, Bounds, ChannelProfile, DesignRequest, TextEvent, Sample,
    CounterData, ArrowData, InputError, UnsupportedCapability, StaleApproval, CompileRequest)
from caption_design.typography import FontRequest, resolve_font
from caption_design.planner import design, validate_execution
from caption_design.qa import check

from _font_helper import TEST_FONT as FONT

def request(**overrides):
    font=resolve_font(FontRequest(path=FONT,license_ref="OFL"))
    report=AnalysisReport(width=1080,height=1920,duration_frames=90,events=(TextEvent(id="a",text="단정하면 안 돼요",start_frame=0,end_frame=90),))
    return DesignRequest(analysis=report,font=font,**overrides)

def test_explicit_font_and_color_beat_profile():
    plan=design(request(font_px=95,accent="#00FFFF"))
    assert plan.events[0].layout.font_px==95
    assert plan.events[0].palette.accent=="#00FFFF"
    assert check(plan).listening=="NOT_RUN"

def test_later_bright_background_adds_backing_without_palette_change():
    # Brightness must decide the backing plate, not the colour. Both samples carry the same hue,
    # so the derived palette has to come out identical while the bright frame still forces a plate.
    req=request()
    samples=(Sample(frame=0,region=req.profile.safe,luminance=0,edge_density=0,frame_difference=0,reference="f0",hue=210.0,saturation=.4),
             Sample(frame=60,region=req.profile.safe,luminance=.95,edge_density=.2,frame_difference=.8,reference="f60",hue=210.0,saturation=.4))
    req=req.model_copy(update={"analysis":req.analysis.model_copy(update={"samples":samples})})
    plan=design(req)
    assert plan.events[0].backing
    assert plan.events[0].palette==design(req.model_copy(update={"analysis":req.analysis.model_copy(update={"samples":samples[:1]})})).events[0].palette

def test_source_motion_reduces_intensity():
    req=request()
    def with_diff(diff):
        s=Sample(frame=0,region=req.profile.safe,luminance=0,edge_density=0,frame_difference=diff,reference="frame")
        return design(req.model_copy(update={"analysis":req.analysis.model_copy(update={"samples":(s,)})}))
    quiet,busy=with_diff(0),with_diff(.8)
    assert quiet.events[0].scale>busy.events[0].scale
    assert busy.events[0].recipe=="hold"

@pytest.mark.parametrize("recipe",["count_up","connector_arrow","comparison_panel","step_card","progress_bar"])
def test_graphics_require_supplied_payload(recipe):
    req=request(renderer="effectcraft")
    e=req.analysis.events[0].model_copy(update={"recipe":recipe})
    with pytest.raises(InputError):
        design(req.model_copy(update={"analysis":req.analysis.model_copy(update={"events":(e,)})}))

def test_unsupported_renderer_and_no_silent_disclosure():
    req=request()
    for event in [TextEvent(id="x",text="x",start_frame=0,end_frame=30,recipe="count_up",data=CounterData(start=1,end=4)), TextEvent(id="x",text="x",start_frame=0,end_frame=30,role="disclosure")]:
        with pytest.raises(InputError):
            design(req.model_copy(update={"analysis":req.analysis.model_copy(update={"events":(event,)})}))

def test_changed_profile_rejects_stale_approval(tmp_path):
    plan=design(request())
    with pytest.raises(StaleApproval):
        validate_execution(CompileRequest(plan=plan,accepted_plan_hash="0"*64,output_dir=tmp_path))
    changed=plan.model_copy(update={"profile":plan.profile.model_copy(update={"font_px":91})})
    with pytest.raises(StaleApproval):
        validate_execution(CompileRequest(plan=changed,accepted_plan_hash=plan.plan_hash,output_dir=tmp_path))

def test_overlapping_speech_and_avoid_region_are_blocking():
    from caption_design.models import AvoidRegion
    req=request()
    avoid=AvoidRegion(start_frame=0,end_frame=90,bounds=req.profile.safe,reference="actual-f0")
    plan=design(req.model_copy(update={"analysis":req.analysis.model_copy(update={"avoid":(avoid,)})}))
    assert check(plan).structural=="FAIL"
    assert any(f.code=="occluded_region" for f in check(plan).findings)

def test_arrow_coordinates_must_fit_canvas():
    req=request(renderer="effectcraft")
    e=req.analysis.events[0].model_copy(update={"recipe":"connector_arrow","data":ArrowData(start=(100,100),end=(2000,100))})
    with pytest.raises(InputError):
        design(req.model_copy(update={"analysis":req.analysis.model_copy(update={"events":(e,)})}))
