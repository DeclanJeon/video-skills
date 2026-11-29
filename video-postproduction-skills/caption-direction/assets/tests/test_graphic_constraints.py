"""Graphics reserve actual area and retain noninteger endpoint meaning."""
from __future__ import annotations
from pathlib import Path
import json, subprocess
import pytest
from caption_design.models import (AnalysisReport, Bounds, DesignRequest, TextEvent,
    ComparisonData,CounterData,LayoutConflict,PreviewRequest)
from caption_design.typography import FontRequest,resolve_font
from caption_design.planner import design
from caption_design.adapters.effectcraft import render_preview
from _font_helper import TEST_FONT as FONT

def make_plan(data,recipe):
    event=TextEvent(id="a",text="Graphic",start_frame=0,end_frame=30,recipe=recipe,role="explanation",data=data,region=Bounds(x=30,y=200,width=480,height=500))
    return design(DesignRequest(analysis=AnalysisReport(width=540,height=960,duration_frames=30,events=(event,)),font=resolve_font(FontRequest(path=FONT,license_ref="OFL")),renderer="effectcraft"))

def test_graphics_reserve_panel_bounds_not_placeholder_text():
    p=make_plan(ComparisonData(left="Before",right="After"),"comparison_panel")
    assert p.events[0].layout.animated_bounds==Bounds(x=30,y=200,width=480,height=500)

def test_long_comparison_label_is_not_clipped():
    with pytest.raises(LayoutConflict):
        make_plan(ComparisonData(left="W"*60,right="After"),"comparison_panel")

def test_fractional_counter_is_not_rounded_to_integer(tmp_path):
    p=make_plan(CounterData(start=.5,end=2.5,unit="kg"),"count_up")
    out=render_preview(PreviewRequest(plan=p,accepted_plan_hash=p.plan_hash,output_dir=tmp_path,frames=(29,)))
    result=subprocess.run(["effectcraft-cli","--project",str(out.compiled.project),"get","-","a-value","text/sourceText","--time",str(29/30)],check=True,capture_output=True,text=True)
    assert json.loads(result.stdout)["value"]=="2.5kg"
