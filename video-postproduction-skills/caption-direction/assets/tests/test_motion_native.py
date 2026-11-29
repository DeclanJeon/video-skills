"""Editable native recipes must match actual zero/hold/cue/exit semantics."""
from __future__ import annotations
from pathlib import Path
import numpy as np
import pytest
from PIL import Image
from caption_design.values import NEW_RECIPES
from caption_design.models import PreviewRequest
from caption_design.planner import design
from caption_design.cli import preview_approved
from test_motion_ass import request_for


@pytest.mark.parametrize('recipe',NEW_RECIPES)
def test_actual_native_motion_matrix(recipe,tmp_path: Path) -> None:
    p=design(request_for(recipe,'effectcraft'))
    out=preview_approved(PreviewRequest(plan=p,accepted_plan_hash=p.plan_hash,output_dir=tmp_path/'native',
        frames=(0,1,2,4,8,20,29,30,59),scale=1,video=True))
    arrays=[np.asarray(Image.open(image).convert('RGB')) for image in out.images]
    assert arrays[5].max()>180
    assert out.compiled.project.is_file() and (out.compiled.project.parent/'native-info.json').is_file()
    assert out.video.is_file() and out.artifacts[-1].frame_count==60
    if recipe in ('fade','slide','wipe_reveal'):
        assert arrays[0].max()==0
    if recipe in ('fade','slide'):
        assert arrays[-1].max()==0
    if recipe=='karaoke_highlight':
        a,b=arrays[6][:,:,0]>100,arrays[7][:,:,0]>100
        assert np.count_nonzero(a!=b)/np.count_nonzero(a|b)<.002
        assert np.any(arrays[6]!=arrays[7])
    else:
        assert np.any(arrays[1 if recipe=='shake' else 0]!=arrays[5])
    assert (out.compiled.project.parent/'native-motion-alignment.json').is_file()
    assert out.qa.listening=='NOT_RUN' and out.qa.playback=='NOT_RUN'
