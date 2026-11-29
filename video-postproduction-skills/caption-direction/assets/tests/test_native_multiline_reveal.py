import numpy as np
from PIL import Image
from caption_design.models import TextEvent,ProtectedSpan,Reveal,PreviewRequest
from caption_design.cli import preview_approved
from caption_design.planner import design
from test_export_safety import request

def test_inserted_line_break_preserves_logical_reveal_offsets_and_pixels(tmp_path):
    text='이건정말로 전설이 아니라 새로운'
    e=TextEvent(id='a',text=text,start_frame=0,end_frame=60,recipe='word_reveal',protected=(ProtectedSpan(start=6,end=13),),reveals=(Reveal(start=0,end=5,frame=0),Reveal(start=6,end=len(text),frame=30)))
    p=design(request([e],'effectcraft'))
    out=preview_approved(PreviewRequest(plan=p,accepted_plan_hash=p.plan_hash,output_dir=tmp_path,frames=(15,30),scale=1))
    a,b=[np.asarray(Image.open(path).convert('RGB')) for path in out.images]
    mask=(a[:,:,0]>170)&(a[:,:,1]>170)&(a[:,:,2]>170)
    assert mask.sum()>80
    assert np.max(np.abs(a[mask].astype(int)-b[mask].astype(int)))<8
    columns=np.where(mask.any(axis=0))[0]
    assert abs(columns[-1]-columns[0]+1-p.events[0].layout.line_widths[0])<20
    assert b.sum()>a.sum()
