"""Real CLI exercises: planning is non-rendering, execution is hash-gated."""
from __future__ import annotations
from pathlib import Path
import json,subprocess,sys
import pytest
from caption_design.models import AnalysisReport,DesignRequest,TextEvent,canonical_hash
from caption_design.typography import FontRequest,resolve_font

ASSETS=Path(__file__).resolve().parents[1]
from _font_helper import TEST_FONT as FONT

def call(*args):
    return subprocess.run([sys.executable,str(ASSETS/"orchestrator.py"),*map(str,args)],capture_output=True,text=True)

@pytest.fixture
def request_file(tmp_path):
    req=DesignRequest(analysis=AnalysisReport(width=540,height=960,duration_frames=30,events=(TextEvent(id="a",text="읽기 쉬운 자막",start_frame=0,end_frame=30),)),font=resolve_font(FontRequest(path=FONT,license_ref="OFL")))
    path=tmp_path/"request.json";path.write_text(req.model_dump_json())
    return path

def test_design_and_check_do_not_render(tmp_path,request_file):
    out=tmp_path/"direction.json"
    result=call("design","--request",request_file,"--out",out)
    assert result.returncode==0,result.stderr
    data=json.loads(out.read_text())
    assert data["schema_version"]=="2.1"
    assert not list(tmp_path.rglob("*.ass"))
    checked=call("check","--plan",out)
    assert checked.returncode==0
    assert json.loads(checked.stdout)["listening"]=="NOT_RUN"

def test_stale_cli_preview_and_unknown_renderer_fail(tmp_path,request_file):
    plan=tmp_path/"plan.json";assert call("design","--request",request_file,"--out",plan).returncode==0
    denied=call("preview","--plan",plan,"--accepted-plan-hash","wrong","--out",tmp_path/"preview")
    assert denied.returncode!=0
    assert not list(tmp_path.rglob("*.mp4"))
    data=json.loads(request_file.read_text());data["renderer"]="invented";request_file.write_text(json.dumps(data))
    result=call("design","--request",request_file,"--out",tmp_path/"invalid.json")
    assert result.returncode!=0

def test_actual_cli_preview_emits_files(tmp_path,request_file):
    from caption_design.models import DirectionPlan
    plan=tmp_path/"plan.json";assert call("design","--request",request_file,"--out",plan).returncode==0
    hashed=DirectionPlan.model_validate_json(plan.read_text()).plan_hash
    result=call("preview","--plan",plan,"--accepted-plan-hash",hashed,"--out",tmp_path/"preview","--frames","0,15,29")
    assert result.returncode==0,result.stderr+result.stdout
    output=json.loads(result.stdout)
    assert all(Path(path).is_file() for path in output["images"])
    assert output["qa"]["playback"]=="NOT_RUN"
