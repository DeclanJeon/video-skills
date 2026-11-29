from pathlib import Path
import pytest
from caption_design.models import PreviewRequest,file_hash
from caption_design.cli import preview_approved
from test_export_safety import request
from caption_design.models import TextEvent
from caption_design.planner import design

@pytest.mark.parametrize('renderer',['ass','effectcraft'])
def test_preview_artifacts_bind_actual_hash_dimensions_and_duration(renderer,tmp_path):
    p=design(request([TextEvent(id='a',text='실제 출력',start_frame=0,end_frame=60,recipe='hold')],renderer))
    out=preview_approved(PreviewRequest(plan=p,accepted_plan_hash=p.plan_hash,output_dir=tmp_path,frames=(0,30,59),video=True,scale=.5))
    assert len(out.artifacts)==4
    for artifact in out.artifacts:
        assert artifact.sha256==file_hash(artifact.path)
        assert (artifact.width,artifact.height)==(270,480)
    video=next(a for a in out.artifacts if a.kind=='video')
    assert video.frame_count==60
    assert abs(video.duration_s-2)<.04
    assert video.fps.num==30 and video.fps.den==1
