"""Public round trips preserve option intent and historical payload bytes."""
from __future__ import annotations
import hashlib
from pathlib import Path
import pytest
from caption_design.models import TextEvent,DesignRequest,DirectionPlan,PreviewRequest,InputError
from caption_design.motion_options import BounceOptions
from caption_design.planner import design
from caption_design.qa import check
from caption_design.cli import preview_approved
from test_motion_ass import request_for


def test_zero_entrance_default_bounce_survives_public_design_and_round_trips() -> None:
    req=request_for('bounce')
    event=TextEvent(id='motion',text='포켓몬 등에 타자',recipe='bounce',start_frame=0,end_frame=60,
        motion_options=BounceOptions(entrance_frames=0))
    req=req.model_copy(update={'analysis':req.analysis.model_copy(update={'events':(event,)})})
    p=design(req)
    restored=DesignRequest.model_validate_json(req.model_dump_json())
    reloaded=DirectionPlan.model_validate_json(p.model_dump_json())
    assert design(restored)==p
    assert check(reloaded).structural=='PASS'
    assert reloaded.plan_hash==p.plan_hash
    assert p.events[0].phases.entrance_frames==0
    assert p.events[0].phases.emphasis_frames>0


def test_explicit_initial_pose_without_entrance_is_still_a_conflict() -> None:
    req=request_for('bounce')
    event=req.analysis.events[0].model_copy(update={'motion_options':BounceOptions(entrance_frames=0,initial_scale=.95)})
    req=req.model_copy(update={'analysis':req.analysis.model_copy(update={'events':(event,)})})
    with pytest.raises(InputError,match='motion_unrepresentable'):
        design(req)


@pytest.mark.parametrize('line_ending',[b'\n',b'\r\n'])
def test_historical_payload_reproduces_its_actual_byte_hash(tmp_path: Path,line_ending: bytes) -> None:
    from caption_design.compat import inspect_legacy_plan
    raw=b'{'+line_ending+b'  "schema_version":"2.0"'+line_ending+b'}'+line_ending
    path=tmp_path/'old.json';path.write_bytes(raw)
    result=inspect_legacy_plan(path)
    assert result.payload.encode('utf-8')==raw
    assert hashlib.sha256(result.payload.encode('utf-8')).hexdigest()==result.source_sha256


@pytest.mark.parametrize('renderer',['ass','effectcraft'])
def test_zero_entrance_bounce_really_renders_and_reopens(renderer,tmp_path: Path) -> None:
    req=request_for('bounce',renderer)
    event=req.analysis.events[0].model_copy(update={'motion_options':BounceOptions(entrance_frames=0)})
    req=DesignRequest.model_validate_json(req.model_copy(update={'analysis':req.analysis.model_copy(update={'events':(event,)})}).model_dump_json())
    p=design(req)
    out=preview_approved(PreviewRequest(plan=p,accepted_plan_hash=p.plan_hash,output_dir=tmp_path/'actual',frames=(0,3,20),scale=1,video=True))
    assert out.artifacts[-1].frame_count==60
    assert out.images[0].read_bytes()!=out.images[-1].read_bytes()
