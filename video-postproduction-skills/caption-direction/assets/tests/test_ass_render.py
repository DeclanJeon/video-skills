"""Exercise libass output, stable reveals and execution gates."""
from __future__ import annotations
from pathlib import Path
import subprocess
import pytest
import numpy as np
from PIL import Image
from caption_design.models import (AnalysisReport, DesignRequest, TextEvent, Reveal, CompileRequest,
    PreviewRequest, StaleApproval, UnsupportedCapability)
from caption_design.typography import FontRequest, resolve_font
from caption_design.planner import design
from caption_design.adapters.ass import compile_plan, render_preview

from _font_helper import TEST_FONT as FONT

def plan_for(text="포켓몬 등에",recipe="word_reveal"):
    event=TextEvent(id="a",text=text,start_frame=0,end_frame=60,recipe=recipe,
        reveals=(Reveal(start=0,end=3,frame=0),Reveal(start=4,end=6,frame=30)) if recipe=="word_reveal" else ())
    font=resolve_font(FontRequest(path=FONT,license_ref="OFL"))
    return design(DesignRequest(analysis=AnalysisReport(width=540,height=960,duration_frames=60,events=(event,)),font=font))

def test_unaccepted_plan_cannot_compile(tmp_path):
    with pytest.raises(StaleApproval):
        compile_plan(CompileRequest(plan=plan_for(),accepted_plan_hash="wrong",output_dir=tmp_path))

def test_phrase_compiles_without_wide_spaces_or_independent_positions(tmp_path):
    p=plan_for()
    result=compile_plan(CompileRequest(plan=p,accepted_plan_hash=p.plan_hash,output_dir=tmp_path))
    events=[s for s in result.project.read_text().splitlines() if s.startswith("Dialogue: 1")]
    assert len(events)==1
    assert events[0].count("\\pos(")==1 and "\\h" not in events[0]
    assert result.manifest.is_file()

@pytest.mark.parametrize("text",["literal {\\pos(1,1)}","literal \\N"])
def test_literal_control_syntax_is_never_interpreted(tmp_path,text):
    p=plan_for(text,recipe="hold")
    with pytest.raises(UnsupportedCapability):
        compile_plan(CompileRequest(plan=p,accepted_plan_hash=p.plan_hash,output_dir=tmp_path))

def test_real_reveal_preserves_earlier_pixels_and_has_no_footers(tmp_path):
    p=plan_for()
    out=render_preview(PreviewRequest(plan=p,accepted_plan_hash=p.plan_hash,output_dir=tmp_path,frames=(15,45),scale=1,video=True))
    a,b=[np.asarray(Image.open(f).convert("RGB")) for f in out.images]
    # First word's left-side glyphs must not move when the second word appears.
    mask=(a[:,:,0]>170)&(a[:,:,1]>170)&(a[:,:,2]>170)
    assert mask.sum()>80
    assert np.max(np.abs(a[mask].astype(int)-b[mask].astype(int)))<8
    assert b[:,:,0].sum()>a[:,:,0].sum()
    assert not np.any(b[800:,:,:])  # No unsolicited footer.
    assert out.video and out.video.is_file()
    assert out.qa.listening=="NOT_RUN"
    subprocess.run(["ffmpeg","-v","error","-err_detect","explode","-i",str(out.video),"-f","null","-"],check=True)

def test_ntsc_preview_has_exact_frame_count(tmp_path):
    from caption_design.models import FPS
    import json
    p=plan_for(recipe="hold")
    p=p.model_copy(update={"analysis":p.analysis.model_copy(update={"fps":FPS(num=30000,den=1001)})})
    out=render_preview(PreviewRequest(plan=p,accepted_plan_hash=p.plan_hash,output_dir=tmp_path,frames=(0,59),video=True))
    info=subprocess.run(["ffprobe","-v","error","-show_streams","-of","json",str(out.video)],capture_output=True,text=True,check=True)
    stream=json.loads(info.stdout)["streams"][0]
    assert stream["nb_frames"]=="60"
    assert stream["avg_frame_rate"]=="30000/1001"

def test_changed_source_is_not_exported(tmp_path):
    from caption_design.models import SourceRef, file_hash
    source=tmp_path/"source";source.write_bytes(b"original")
    p=plan_for(recipe="hold")
    a=p.analysis.model_copy(update={"sources":(SourceRef(id="v",path=source,sha256=file_hash(source)),)})
    p=p.model_copy(update={"analysis":a})
    source.write_bytes(b"changed")
    with pytest.raises(StaleApproval):
        compile_plan(CompileRequest(plan=p,accepted_plan_hash=p.plan_hash,output_dir=tmp_path/"out"))
