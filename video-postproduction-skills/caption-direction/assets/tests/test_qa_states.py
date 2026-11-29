from caption_design.models import QAReport,PreviewRequest
from caption_design.cli import preview_approved
from test_ass_render import plan_for

def test_unexercised_structural_check_is_not_a_default_pass():
    assert QAReport().structural=="NOT_RUN"

def test_render_retains_structural_warnings(tmp_path):
    p=plan_for(recipe="hold")
    out=preview_approved(PreviewRequest(plan=p,accepted_plan_hash=p.plan_hash,output_dir=tmp_path,frames=(15,)))
    assert out.qa.structural=="PASS"
    assert out.qa.rendered=="PASS"
    assert any(f.code=="alignment_unreviewed" for f in out.qa.findings)
    assert out.qa.listening=="NOT_RUN"
