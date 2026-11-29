import pytest
from caption_design.models import CompileRequest,StaleApproval
from caption_design.cli import compile_approved
from test_ass_render import plan_for

def test_recipe_and_adapter_versions_are_in_the_approved_plan():
    p=plan_for(recipe='hold')
    assert p.execution.adapter_version
    assert len(p.execution.fingerprint)==64
    assert p.execution.recipes[0].id=='hold'
    assert p.execution.recipes[0].version

def test_changed_renderer_code_rejects_an_old_accepted_plan(tmp_path,monkeypatch):
    p=plan_for(recipe='hold')
    monkeypatch.setattr('caption_design.binding.renderer_fingerprint',lambda renderer:'0'*64)
    with pytest.raises(StaleApproval):
        compile_approved(CompileRequest(plan=p,accepted_plan_hash=p.plan_hash,output_dir=tmp_path/'out'))
    assert not (tmp_path/'out').exists()
