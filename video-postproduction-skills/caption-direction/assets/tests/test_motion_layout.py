"""Resolved envelopes, not the hold pose, are the authoritative render contract."""
from __future__ import annotations
from pathlib import Path
import pytest
from caption_design.models import AnalysisReport, DesignRequest, TextEvent, Bounds, LayoutConflict, CompileRequest, StaleApproval
from caption_design.typography import resolve_font, FontRequest
from caption_design.planner import design, validate_execution
from caption_design.qa import check

from _font_helper import TEST_FONT as FONT


def make_plan(recipe: str='slide',region: Bounds|None=None):
    event=TextEvent(id='a',text='포켓몬 등에 타자',recipe=recipe,start_frame=0,end_frame=60,region=region)
    return design(DesignRequest(analysis=AnalysisReport(width=540,height=960,duration_frames=60,events=(event,)),
        font=resolve_font(FontRequest(path=FONT,license_ref='OFL'))))


@pytest.mark.parametrize('recipe',['fade','slide','wipe_reveal','bounce','shake','underline_sweep','blur_focus'])
def test_new_plans_bind_resolved_motion_and_pass_authoritative_check(recipe: str) -> None:
    p=make_plan(recipe)
    assert p.schema_version=='2.1'
    item=p.events[0]
    assert item.motion_plan is not None
    assert p.profile.safe.contains(item.motion_plan.animated_bounds)
    assert item.motion_plan.animated_bounds==item.layout.animated_bounds
    assert check(p).structural=='PASS'


def test_motion_reserves_insets_instead_of_overflowing_small_region() -> None:
    with pytest.raises(LayoutConflict):
        make_plan('slide',Bounds(x=100,y=100,width=400,height=65))


def test_tampered_motion_envelope_is_rederived_not_trusted() -> None:
    p=make_plan()
    item=p.events[0]
    bad=item.motion_plan.model_copy(update={'animated_bounds':Bounds(x=1,y=1,width=2,height=2)})
    forged=p.model_copy(update={'events':(item.model_copy(update={'motion_plan':bad}),)})
    assert check(forged).structural=='FAIL'


def test_direct_legacy_execution_rejected_before_output(tmp_path: Path) -> None:
    p=make_plan('hold').model_copy(update={'schema_version':'2.0'})
    with pytest.raises(StaleApproval,match='plan_revision_required'):
        validate_execution(CompileRequest(plan=p,accepted_plan_hash=p.plan_hash,output_dir=tmp_path/'forbidden'))
    assert not (tmp_path/'forbidden').exists()


def test_avoid_intersection_is_detected_at_the_moving_edge() -> None:
    from caption_design.models import AvoidRegion
    p=make_plan('slide')
    avoid=AvoidRegion(start_frame=1,end_frame=2,bounds=Bounds(x=250,y=730,width=40,height=3),reference='explicit-ui')
    assert not p.events[0].motion_plan.backing.intersects(avoid.bounds)
    p=p.model_copy(update={'analysis':p.analysis.model_copy(update={'avoid':(avoid,)})})
    assert any(f.code=='occluded_region' for f in check(p).findings)


def test_underlined_backing_covers_the_decorations_real_background() -> None:
    p=make_plan('underline_sweep')
    motion=p.events[0].motion_plan
    assert motion.backing is not None and motion.underline is not None
    assert motion.backing.contains(motion.underline)
    assert motion.underline.y>=motion.body.y+motion.body.height
