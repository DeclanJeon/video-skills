from pathlib import Path
import pytest
import numpy as np
from PIL import Image
from caption_design.models import TextEvent,ProgressData,Bounds,PreviewRequest
from caption_design.planner import design
from caption_design.cli import preview_approved
from test_export_safety import request

@pytest.mark.parametrize('renderer',['ass','effectcraft'])
@pytest.mark.parametrize('duration,frames,expected',[(1,(),(0,)),(2,(),(0,1)),(2,(1,0,1,0),(1,0))])
def test_short_or_duplicate_preview_frames_are_unique(renderer,duration,frames,expected,tmp_path):
    req=request([TextEvent(id='a',text='A',start_frame=0,end_frame=duration,recipe='hold')],renderer)
    req=req.model_copy(update={'analysis':req.analysis.model_copy(update={'duration_frames':duration})})
    p=design(req)
    out=preview_approved(PreviewRequest(plan=p,accepted_plan_hash=p.plan_hash,output_dir=tmp_path,frames=frames))
    assert tuple(a.source_frame for a in out.artifacts)==expected
    assert len(set(out.images))==len(expected)

def test_progress_pixels_stay_within_a_small_reserved_region(tmp_path):
    box=Bounds(x=30,y=200,width=480,height=18)
    e=TextEvent(id='a',text='G',role='explanation',recipe='progress_bar',data=ProgressData(start=0,end=1),region=box,start_frame=0,end_frame=30)
    p=design(request([e],'effectcraft',font_px=12))
    out=preview_approved(PreviewRequest(plan=p,accepted_plan_hash=p.plan_hash,output_dir=tmp_path,frames=(29,),scale=1))
    a=np.asarray(Image.open(out.images[0]).convert('RGB'))
    assert a[200:218].any()
    assert not a[:200].any() and not a[218:].any()
    assert box.contains(p.events[0].layout.animated_bounds)

def test_invisible_graphic_description_is_metadata_not_glyph_layout(tmp_path):
    box=Bounds(x=30,y=200,width=480,height=18)
    e=TextEvent(id='a',text='W'*1000,role='explanation',recipe='progress_bar',data=ProgressData(start=0,end=1),region=box,start_frame=0,end_frame=30)
    p=design(request([e],'effectcraft',font_px=12))
    assert p.events[0].layout.text=='W'*1000
    out=preview_approved(PreviewRequest(plan=p,accepted_plan_hash=p.plan_hash,output_dir=tmp_path,frames=(29,)))
    assert out.images[0].is_file()
