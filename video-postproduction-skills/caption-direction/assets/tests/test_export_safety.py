from pathlib import Path
import subprocess
import pytest
import numpy as np
from PIL import Image
from caption_design.models import (AnalysisReport,DesignRequest,TextEvent,Reveal,FPS,PreviewRequest,
    CompileRequest,UnsupportedCapability,RenderFailure,LayoutConflict,ChannelProfile,Palette,Bounds,
    CounterData,ProgressData,ArrowData,SourceRef,Sample,file_hash)
from caption_design.typography import FontRequest,resolve_font
from caption_design.planner import design
from caption_design.cli import preview_approved,compile_approved
from _font_helper import TEST_FONT as FONT

def request(events,renderer='ass',**kwargs):
    return DesignRequest(analysis=AnalysisReport(width=540,height=960,duration_frames=60,events=tuple(events)),font=resolve_font(FontRequest(path=FONT,license_ref='OFL')),renderer=renderer,**kwargs)

@pytest.mark.parametrize('renderer',['ass','effectcraft'])
def test_pixels_change_at_the_half_open_frame_boundary(renderer,tmp_path):
    events=[TextEvent(id='a',text='AAAA',start_frame=0,end_frame=2,recipe='hold'),TextEvent(id='b',text='BBBB',start_frame=2,end_frame=4,recipe='hold')]
    p=design(request(events,renderer))
    out=preview_approved(PreviewRequest(plan=p,accepted_plan_hash=p.plan_hash,output_dir=tmp_path,frames=(1,2,3,4),scale=1))
    a,b,c,d=[np.asarray(Image.open(path)) for path in out.images]
    assert not np.array_equal(a,b)
    assert np.array_equal(b,c)
    assert not d.any()

def test_ass_reveal_is_visible_on_the_declared_frame(tmp_path):
    e=TextEvent(id='a',text='AAA BBB',start_frame=0,end_frame=60,recipe='word_reveal',reveals=(Reveal(start=0,end=3,frame=0),Reveal(start=4,end=7,frame=30)))
    p=design(request([e]));out=preview_approved(PreviewRequest(plan=p,accepted_plan_hash=p.plan_hash,output_dir=tmp_path,frames=(29,30,31),scale=1))
    arrays=[np.asarray(Image.open(path)) for path in out.images]
    assert arrays[1].sum()>arrays[0].sum()
    assert np.array_equal(arrays[1],arrays[2])

def test_unrepresentable_ass_boundary_is_explicitly_unsupported(tmp_path):
    req=request([TextEvent(id='a',text='A',start_frame=1,end_frame=2,recipe='hold')])
    req=req.model_copy(update={'analysis':req.analysis.model_copy(update={'fps':FPS(num=120)})})
    p=design(req)
    with pytest.raises(UnsupportedCapability):
        compile_approved(CompileRequest(plan=p,accepted_plan_hash=p.plan_hash,output_dir=tmp_path))

@pytest.mark.parametrize('renderer',['ass','effectcraft'])
def test_existing_unrelated_media_is_never_overwritten(renderer,tmp_path):
    out=tmp_path/'occupied';out.mkdir();media=out/'preview.mp4';media.write_bytes(b'irreplaceable')
    p=design(request([TextEvent(id='a',text='A',start_frame=0,end_frame=30,recipe='hold')],renderer))
    with pytest.raises(RenderFailure):
        preview_approved(PreviewRequest(plan=p,accepted_plan_hash=p.plan_hash,output_dir=out,frames=(0,),video=True))
    assert media.read_bytes()==b'irreplaceable'
    assert set(out.iterdir())=={media}

@pytest.mark.parametrize('recipe,data',[('count_up',CounterData(start=0,end=10)),('connector_arrow',ArrowData(start=(100,300),end=(400,500)))])
def test_native_contrast_backing_is_actually_drawn(recipe,data,tmp_path):
    source=tmp_path/'white.mp4'
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=white:s=540x960:r=30:d=2','-c:v','libx264','-pix_fmt','yuv420p',str(source)],check=True)
    e=TextEvent(id='a',text='Graphic',role='explanation',recipe=recipe,data=data,region=Bounds(x=30,y=200,width=480,height=500),start_frame=0,end_frame=60)
    req=request([e],'effectcraft',accent='#FFFFFF')
    a=req.analysis.model_copy(update={'sources':(SourceRef(id='v',path=source,sha256=file_hash(source)),),'samples':(Sample(frame=0,region=Bounds(x=0,y=0,width=540,height=960),luminance=1,edge_density=0,frame_difference=0,reference='synthetic white'),)})
    p=design(req.model_copy(update={'analysis':a}));assert p.events[0].backing
    out=preview_approved(PreviewRequest(plan=p,accepted_plan_hash=p.plan_hash,output_dir=tmp_path/'out',frames=(30,),scale=1))
    image=np.asarray(Image.open(out.images[0]))
    assert image[300:500,100:400,:3].min()<50

@pytest.mark.parametrize('kwargs',[{'accent':'#000000'},{'profile':ChannelProfile(palette=Palette(backing='#FFFFFF'),locked_palette=True)}])
def test_actual_locked_opaque_pairs_cannot_be_invisible(kwargs):
    recipe='marker' if 'accent' in kwargs else 'hold'
    with pytest.raises(LayoutConflict):
        design(request([TextEvent(id='a',text='Readable',start_frame=0,end_frame=60,recipe=recipe)],**kwargs))

@pytest.mark.parametrize('recipe,data',[('count_up',CounterData(start=0,end=10)),('progress_bar',ProgressData(start=0,end=1))])
def test_changing_graphic_needs_two_distinct_visible_frames(recipe,data):
    with pytest.raises((LayoutConflict,ValueError)):
        design(request([TextEvent(id='a',text='Graphic',start_frame=0,end_frame=1,recipe=recipe,data=data)],'effectcraft'))
