"""Cross-backend/inspection regressions found after green fixture coverage."""
from pathlib import Path
import pytest
import numpy as np
from PIL import Image
from pydantic import ValidationError
from caption_design.models import AnalysisReport,DesignRequest,TextEvent,ProtectedSpan,PreviewRequest,InputError
from caption_design.typography import FontRequest,resolve_font
from caption_design.planner import design
from caption_design.cli import preview_approved
from caption_design.qa import check
from caption_design.adapters.ass_fonts import resolve_face
from _font_helper import TEST_FONT as FONT

def plan(renderer='ass',text='이건정말로 전설이 아니라 새로운',protected=True):
    e=TextEvent(id='a',text=text,start_frame=0,end_frame=60,recipe='hold',protected=(ProtectedSpan(start=6,end=13),) if protected else ())
    return design(DesignRequest(analysis=AnalysisReport(width=540,height=960,duration_frames=60,events=(e,)),font=resolve_font(FontRequest(path=FONT,license_ref='OFL')),renderer=renderer))

def test_ass_renderer_selects_the_exact_measured_black_face(tmp_path):
    p=plan()
    out=preview_approved(PreviewRequest(plan=p,accepted_plan_hash=p.plan_hash,output_dir=tmp_path,frames=(15,)))
    log=(out.compiled.project.parent/'render.log').read_text()
    selected=[line for line in log.splitlines() if 'fontselect:' in line]
    face=resolve_face(p.font)
    assert selected and all(face.postscript in line for line in selected)

def test_native_protected_wrap_uses_planned_first_line_geometry(tmp_path):
    p=plan('effectcraft')
    assert p.events[0].layout.lines[0]=='이건정말로'
    out=preview_approved(PreviewRequest(plan=p,accepted_plan_hash=p.plan_hash,output_dir=tmp_path,frames=(15,),scale=1))
    image=np.asarray(Image.open(out.images[0]).convert('RGB'))
    mask=(image[:,:,0]>170)&(image[:,:,1]>170)&(image[:,:,2]>170)
    rows=np.where(mask.any(axis=1))[0]
    first=rows[0];last=first
    while last+1<mask.shape[0] and mask[last+1].any():
        last+=1
    columns=np.where(mask[first:last+1].any(axis=0))[0]
    width=columns[-1]-columns[0]+1
    assert abs(width-p.events[0].layout.line_widths[0])<20

@pytest.mark.parametrize('control',['\n','\r','\t'])
def test_raw_caption_record_controls_fail_at_boundary(control):
    with pytest.raises((ValidationError,InputError)):
        TextEvent(id='a',text='Hi'+control+'Dialogue: fake record',start_frame=0,end_frame=30)

def test_structural_qa_rejects_omitted_render_line():
    p=plan(text='안녕 세계',protected=False)
    item=p.events[0]
    changed=item.model_copy(update={'layout':item.layout.model_copy(update={'lines':('안녕',)})})
    assert check(p.model_copy(update={'events':(changed,)})).structural=='FAIL'

def test_structural_qa_detects_changed_event_against_analysis():
    p=plan(text='원본 문구',protected=False)
    item=p.events[0]
    changed=item.model_copy(update={'event':item.event.model_copy(update={'text':'변조 문구'}),'layout':item.layout.model_copy(update={'text':'변조 문구','lines':('변조 문구',)})})
    altered=p.model_copy(update={'events':(changed,)})
    assert check(altered).structural=='FAIL'
