"""Actual renderer/recipe matrix, not catalog assertions."""
from __future__ import annotations
from pathlib import Path
import pytest
import numpy as np
from PIL import Image
from caption_design.models import AnalysisReport,DesignRequest,TextEvent,Reveal,PreviewRequest
from caption_design.planner import design
from caption_design.typography import FontRequest,resolve_font
from caption_design.cli import preview_approved
from _font_helper import TEST_FONT as FONT

@pytest.mark.parametrize("renderer",["ass","effectcraft"])
@pytest.mark.parametrize("recipe",["hold","phrase_pop","word_reveal","color_emphasis","marker"])
def test_native_text_matrix(renderer,recipe,tmp_path):
    event=TextEvent(id="words",text="포켓몬 등에",recipe=recipe,start_frame=0,end_frame=60,
        reveals=(Reveal(start=0,end=3,frame=0),Reveal(start=4,end=6,frame=30)) if recipe=="word_reveal" else ())
    p=design(DesignRequest(analysis=AnalysisReport(width=540,height=960,duration_frames=60,events=(event,)),
        font=resolve_font(FontRequest(path=FONT,license_ref="OFL")),renderer=renderer))
    out=preview_approved(PreviewRequest(plan=p,accepted_plan_hash=p.plan_hash,output_dir=tmp_path,frames=(5,15,45,59),scale=1))
    arrays=[np.asarray(Image.open(path).convert("RGB")) for path in out.images]
    assert all(a.max()>150 for a in arrays)
    if recipe=="word_reveal":
        mask=(arrays[1][:,:,0]>170)&(arrays[1][:,:,1]>170)&(arrays[1][:,:,2]>170)
        assert mask.sum()>80
        assert np.max(np.abs(arrays[1][mask].astype(int)-arrays[2][mask].astype(int)))<8
        assert arrays[2].sum()>arrays[1].sum()
    assert out.qa.listening=="NOT_RUN"
