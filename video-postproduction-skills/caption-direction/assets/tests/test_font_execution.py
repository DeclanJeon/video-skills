from pathlib import Path
import pytest
from caption_design.models import AnalysisReport,DesignRequest,TextEvent,CompileRequest,FontResolutionError
from caption_design.typography import FontRequest,resolve_font
from caption_design.planner import design
from caption_design.adapters.effectcraft import compile_plan
from _font_helper import TEST_FONT as FONT

def test_forged_family_is_not_used_for_font_fallback():
    font=resolve_font(FontRequest(path=FONT,license_ref='OFL')).model_copy(update={'family':'InventedFont'})
    with pytest.raises(FontResolutionError):
        design(DesignRequest(analysis=AnalysisReport(width=540,height=960,duration_frames=30,events=(TextEvent(id='a',text='실제 글꼴',start_frame=0,end_frame=30),)),font=font))

def test_native_system_font_hash_must_match_plan(tmp_path,monkeypatch):
    font=resolve_font(FontRequest(path=FONT,license_ref='OFL'))
    p=design(DesignRequest(analysis=AnalysisReport(width=540,height=960,duration_frames=30,events=(TextEvent(id='a',text='실제 글꼴',start_frame=0,end_frame=30),)),font=font,renderer='effectcraft'))
    other=tmp_path/'wrong.ttf';other.write_bytes(b'different font')
    monkeypatch.setattr('caption_design.adapters.native_fonts.system_font_path',lambda font:other)
    with pytest.raises(FontResolutionError):
        compile_plan(CompileRequest(plan=p,accepted_plan_hash=p.plan_hash,output_dir=tmp_path/'out'))
    assert not (tmp_path/'out').exists()
