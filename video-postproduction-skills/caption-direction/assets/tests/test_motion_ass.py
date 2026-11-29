"""Actual ASS pixels: no alpha reset, glyph movement on color, or zero-mask flash."""
from __future__ import annotations
from pathlib import Path
import numpy as np
import pytest
from PIL import Image
from caption_design.values import NEW_RECIPES
from caption_design.models import AnalysisReport,DesignRequest,TextEvent,Reveal,PreviewRequest,FPS,UnsupportedCapability
from caption_design.typography import FontRequest,resolve_font
from caption_design.planner import design
from caption_design.cli import preview_approved

from _font_helper import TEST_FONT as FONT


def request_for(recipe,renderer='ass',fps=FPS()):
    event=TextEvent(id='motion',text='포켓몬 등에 타자',recipe=recipe,start_frame=0,end_frame=60,
        reveals=(Reveal(start=0,end=3,frame=5),Reveal(start=4,end=6,frame=5),Reveal(start=7,end=9,frame=30)) if recipe=='karaoke_highlight' else ())
    return DesignRequest(analysis=AnalysisReport(width=540,height=960,fps=fps,duration_frames=60,events=(event,)),
        font=resolve_font(FontRequest(path=FONT,license_ref='OFL')),renderer=renderer)


@pytest.mark.parametrize('recipe',NEW_RECIPES)
def test_actual_ass_motion_matrix(recipe,tmp_path: Path) -> None:
    p=design(request_for(recipe))
    result=preview_approved(PreviewRequest(plan=p,accepted_plan_hash=p.plan_hash,output_dir=tmp_path/'actual',
        frames=(0,1,2,4,8,20,29,30,59),scale=1,video=True))
    arrays=[np.asarray(Image.open(image).convert('RGB')) for image in result.images]
    assert arrays[5].max()>180
    assert result.video.is_file() and result.artifacts[-1].frame_count==60
    if recipe in ('fade','slide','wipe_reveal'):
        assert arrays[0].max()==0
    if recipe in ('fade','slide'):
        assert arrays[-1].max()==0
    if recipe=='karaoke_highlight':
        a,b=arrays[6][:,:,0]>100,arrays[7][:,:,0]>100
        # Color-dependent raster blending may change an edge pixel, not glyph positions.
        assert np.count_nonzero(a!=b)/np.count_nonzero(a|b)<.002
        ay,ax=np.nonzero(a);by,bx=np.nonzero(b)
        assert (ax.min(),ax.max(),ay.min(),ay.max())==(bx.min(),bx.max(),by.min(),by.max())
        assert np.any(arrays[6]!=arrays[7])
    else:
        assert np.any(arrays[1 if recipe=='shake' else 0]!=arrays[5])
    assert result.qa.playback=='NOT_RUN' and result.qa.listening=='NOT_RUN'


@pytest.mark.parametrize('renderer',['ass','effectcraft'])
def test_ntsc_motion_samples_exact_source_frame_endpoints(renderer,tmp_path: Path) -> None:
    p=design(request_for('wipe_reveal',renderer,fps=FPS(num=30000,den=1001)))
    result=preview_approved(PreviewRequest(plan=p,accepted_plan_hash=p.plan_hash,output_dir=tmp_path/'ntsc',frames=(0,20,59),scale=1))
    arrays=[np.asarray(Image.open(image).convert('RGB')) for image in result.images]
    assert arrays[0].max()==0
    assert arrays[-1].max()>180
    assert [artifact.source_frame for artifact in result.artifacts]==[0,20,59]


def test_dense_ass_unrepresentable_boundaries_fail_before_output(tmp_path: Path) -> None:
    p=design(request_for('fade',fps=FPS(num=120)))
    with pytest.raises(UnsupportedCapability,match='ass_time_boundary_unrepresentable'):
        preview_approved(PreviewRequest(plan=p,accepted_plan_hash=p.plan_hash,output_dir=tmp_path/'forbidden'))
    assert not (tmp_path/'forbidden').exists()
