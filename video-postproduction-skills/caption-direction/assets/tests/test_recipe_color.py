from caption_design.models import TextEvent,Palette,ChannelProfile,Sample,Bounds
from caption_design.planner import design
from test_export_safety import request
def test_unused_accent_does_not_force_an_invisible_backing():
    e=TextEvent(id='a',text='검정 본문',start_frame=0,end_frame=60,recipe='hold')
    req=request([e],profile=ChannelProfile(palette=Palette(base='#000000',accent='#FFFF00',backing='#000000'),locked_palette=True))
    sample=Sample(frame=0,region=Bounds(x=0,y=0,width=540,height=960),luminance=1,edge_density=0,frame_difference=0,reference='synthetic white')
    p=design(req.model_copy(update={'analysis':req.analysis.model_copy(update={'samples':(sample,)})}))
    assert not p.events[0].backing
    assert p.events[0].palette.base=='#000000'
