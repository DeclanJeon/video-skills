"""Acceptance gaps: peak pixels, stale evidence and safe native identities."""
from __future__ import annotations
import hashlib
from pathlib import Path
import numpy as np
import pytest
from PIL import Image
from caption_design.models import PreviewRequest,TextEvent,InputError
from caption_design.planner import design
from caption_design.cli import preview_approved
from test_motion_ass import request_for


@pytest.mark.parametrize('renderer',['ass','effectcraft'])
@pytest.mark.parametrize('recipe',['slide','bounce','shake','blur_focus','underline_sweep'])
def test_actual_pixels_stay_inside_the_resolved_envelope(renderer,recipe,tmp_path: Path) -> None:
    p=design(request_for(recipe,renderer))
    out=preview_approved(PreviewRequest(plan=p,accepted_plan_hash=p.plan_hash,output_dir=tmp_path/'bounds',frames=(0,1,3,4,6,8,20),scale=1))
    box=p.events[0].motion_plan.animated_bounds
    for image in out.images:
        pixels=np.asarray(Image.open(image).convert('RGB'))
        ys,xs=np.nonzero(pixels.max(2)>2)
        if not len(xs):
            continue  # intentional fully transparent entrance/exit frame
        assert xs.min()>=int(box.x)-2 and xs.max()<=int(np.ceil(box.x+box.width))+2
        assert ys.min()>=int(box.y)-2 and ys.max()<=int(np.ceil(box.y+box.height))+2


def test_native_layer_name_collision_is_rejected_before_output(tmp_path: Path) -> None:
    req=request_for('fade','effectcraft')
    duplicate='caption-motion-'+hashlib.sha256(b'motion').hexdigest()+'-body'
    other=TextEvent(id=duplicate,text='다른 문장',role='hook',recipe='hold',start_frame=0,end_frame=60)
    first=req.analysis.events[0].model_copy(update={'role':'hook'})
    req=req.model_copy(update={'analysis':req.analysis.model_copy(update={'events':(first,other)})})
    p=design(req)
    with pytest.raises(InputError,match='native_layer_name_collision'):
        preview_approved(PreviewRequest(plan=p,accepted_plan_hash=p.plan_hash,output_dir=tmp_path/'collision'))
    assert not (tmp_path/'collision').exists()


def test_evidence_is_downgraded_when_runtime_changes(monkeypatch,tmp_path: Path) -> None:
    from caption_design import motion_catalog
    from caption_design.motion_catalog import RenderReceipt,RendererReceipt,expanded_recipes
    from caption_design.implementation import renderer_fingerprint
    from caption_design.capabilities import runtime_signature
    from caption_design.values import NEW_RECIPES
    receipt=RenderReceipt(renderers=tuple(RendererReceipt(renderer=r,fingerprint=renderer_fingerprint(r),runtime_signature=runtime_signature(r),recipes=NEW_RECIPES,evidence_refs=('test-run',)) for r in ('ass','effectcraft')))
    path=tmp_path/'receipt.json';path.write_text(receipt.model_dump_json())
    monkeypatch.setattr(motion_catalog,'receipt_path',lambda:path)
    assert all(r.evidence_state=='render_verified' for r in expanded_recipes())
    monkeypatch.setattr(motion_catalog,'runtime_signature',lambda renderer:'changed')
    assert all(r.evidence_state=='implemented' for r in expanded_recipes())


def test_ass_planning_does_not_require_the_other_renderer(monkeypatch) -> None:
    from caption_design import motion_catalog
    from caption_design.capabilities import runtime_signature
    from caption_design.values import UnsupportedCapability
    def available(renderer):
        if renderer=='effectcraft':
            raise UnsupportedCapability('renderer_missing','effectcraft-cli')
        return runtime_signature(renderer)
    monkeypatch.setattr(motion_catalog,'runtime_signature',available)
    assert design(request_for('hold','ass')).renderer=='ass'
    new={entry.id:entry for entry in motion_catalog.expanded_recipes()}
    assert next(e for e in new['fade'].backend_evidence if e.renderer=='effectcraft').state=='blocked'


def test_catalog_has_eight_new_backend_evidence_records() -> None:
    from caption_design.motion import recipes
    from caption_design.values import NEW_RECIPES
    entries={entry.id:entry for entry in recipes()}
    assert len(entries)==18
    for name in NEW_RECIPES:
        assert {item.renderer for item in entries[name].backend_evidence}=={'ass','effectcraft'}
