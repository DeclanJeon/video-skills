import json,subprocess
from caption_design.models import TextEvent,CounterData,StepsData,Bounds,PreviewRequest
from caption_design.planner import design
from caption_design.cli import preview_approved
from caption_design.typography import LayoutRequest,layout_phrase
from test_export_safety import request
import pytest

def test_counter_source_text_keys_keep_shared_line_layout(tmp_path):
    data=CounterData(start=0,end=10,unit=' 긴 단위 이름')
    box=Bounds(x=100,y=200,width=250,height=300)
    e=TextEvent(id='a',text='G',role='explanation',recipe='count_up',data=data,region=box,start_frame=0,end_frame=60)
    p=design(request([e],'effectcraft'))
    expected=layout_phrase(LayoutRequest(text=data.display(1),font=p.font,region=box,font_px=p.profile.font_px,max_scale=1,max_lines=p.profile.max_lines))
    assert len(expected.lines)>1
    out=preview_approved(PreviewRequest(plan=p,accepted_plan_hash=p.plan_hash,output_dir=tmp_path,frames=(59,)))
    value=json.loads(subprocess.run(['effectcraft-cli','--project',str(out.compiled.project),'get','-','a-value','text/sourceText','--time',str(59/30)],capture_output=True,text=True,check=True).stdout)['value']
    assert value=='\n'.join(expected.lines)

def test_every_step_has_a_visible_frame():
    e=TextEvent(id='a',text='G',recipe='step_card',role='explanation',data=StepsData(labels=('하나','둘','셋')),region=Bounds(x=30,y=200,width=480,height=500),start_frame=0,end_frame=2)
    with pytest.raises(ValueError):
        design(request([e],'effectcraft'))
