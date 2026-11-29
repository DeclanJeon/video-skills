"""Native projects reopened and real frames checked per 2D recipe."""
from __future__ import annotations
from pathlib import Path
import subprocess,json
import numpy as np
from PIL import Image
import pytest
from caption_design.models import (AnalysisReport,Bounds,DesignRequest,TextEvent,CompileRequest,PreviewRequest,
    ComparisonData,ArrowData,StepsData,CounterData,ProgressData)
from caption_design.typography import FontRequest,resolve_font
from caption_design.planner import design
from caption_design.adapters.effectcraft import render_preview
from caption_design.models import LayoutConflict

from _font_helper import TEST_FONT as FONT

@pytest.mark.parametrize(("recipe","data","layers"),[
    ("comparison_panel",ComparisonData(left="Before",right="After"),4),
    ("connector_arrow",ArrowData(start=(100,300),end=(430,500)),2),
    ("step_card",StepsData(labels=("Step 1","Step 2","Step 3")),6),
    ("count_up",CounterData(start=0,end=10,unit="%"),1),
    ("progress_bar",ProgressData(start=0,end=1),2),
])
def test_native_graphics_reopen_and_render(tmp_path,recipe,data,layers):
    font=resolve_font(FontRequest(path=FONT,license_ref="OFL"))
    event=TextEvent(id="a",text="Graphic",start_frame=0,end_frame=60,role="explanation",recipe=recipe,data=data,region=Bounds(x=30,y=200,width=480,height=500))
    plan=design(DesignRequest(analysis=AnalysisReport(width=540,height=960,duration_frames=60,events=(event,)),font=font,renderer="effectcraft"))
    output=render_preview(PreviewRequest(plan=plan,accepted_plan_hash=plan.plan_hash,output_dir=tmp_path,frames=(0,30,59),scale=1))
    result=subprocess.run(["effectcraft-cli","--project",str(output.compiled.project),"exec","comp.info"],capture_output=True,text=True,check=True)
    info=json.loads(result.stdout)
    assert len(info["layers"])>=layers
    assert all(layer["type"] in ("Text","Shape") for layer in info["layers"])
    frames=[np.asarray(Image.open(f).convert("RGB")) for f in output.images]
    assert frames[0].shape==(960,540,3)
    if recipe in ("step_card","count_up","progress_bar"):
        assert np.abs(frames[-1].astype(float)-frames[0].astype(float)).sum()>1000
    assert output.qa.playback=="NOT_RUN"
    if recipe=="count_up":
        for t,want in ((0,"0%"),(1,"5%"),(59/30,"10%")):
            value=subprocess.run(["effectcraft-cli","--project",str(output.compiled.project),"get","-","a-value","text/sourceText","--time",str(t)],capture_output=True,text=True,check=True)
            assert want in value.stdout
