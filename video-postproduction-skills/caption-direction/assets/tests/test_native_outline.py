from _font_helper import TEST_FONT
from pathlib import Path
import numpy as np
from PIL import Image
from caption_design.models import AnalysisReport,DesignRequest,TextEvent,ChannelProfile,Palette,PreviewRequest
from caption_design.typography import FontRequest,resolve_font
from caption_design.planner import design
from caption_design.cli import preview_approved
def test_native_outline_role_is_rendered(tmp_path):
    font=resolve_font(FontRequest(path=TEST_FONT,license_ref='OFL'))
    event=TextEvent(id='a',text='실제 테두리',start_frame=0,end_frame=30,recipe='hold')
    p=design(DesignRequest(analysis=AnalysisReport(width=540,height=960,duration_frames=30,events=(event,)),font=font,renderer='effectcraft',profile=ChannelProfile(palette=Palette(outline='#FF0000'),locked_palette=True)))
    out=preview_approved(PreviewRequest(plan=p,accepted_plan_hash=p.plan_hash,output_dir=tmp_path,frames=(15,),scale=1))
    a=np.asarray(Image.open(out.images[0]).convert('RGB'))
    assert ((a[:,:,0]>150)&(a[:,:,1]<80)&(a[:,:,2]<80)).sum()>80
