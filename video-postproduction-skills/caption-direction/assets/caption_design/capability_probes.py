"""Actual editable-native primitive probe; does not promote recipe support."""
from __future__ import annotations
import json
from pathlib import Path
from pydantic import Field, JsonValue
from .values import Bounds, FontRef, Model, canonical_hash
from .output import reserve_output
from .adapters.native_commands import NativeCommand, Label, Rectangle, label, rectangle, key, prop
from .adapters.effectcraft import run_native

class NativeProbeRequest(Model):
    font: FontRef
    output_dir: Path
    blur_amount_px: float = Field(default=4,gt=0,le=32)

class NativeProbeResult(Model):
    project: Path
    images: tuple[Path,...]
    property_tree: Path


def run_native_probe(request: NativeProbeRequest) -> NativeProbeResult:
    """Exercise mask, color, blur, position, scale, opacity and drawn-line states."""
    out=reserve_output(request.output_dir,canonical_hash(request))
    project=out/'probe.ecproj'
    commands=[NativeCommand(command='comp.new',params={'name':'Probe','width':540,'height':960,
        'frameRate':30,'duration':1,'background':'#000000'})]
    commands+=label(Label('body','포켓몬 등에',Bounds(x=100,y=200,width=340,height=90),request.font,45,'#FFFFFF',0,1))
    commands+=rectangle(Rectangle('underline',Bounds(x=150,y=310,width=250,height=3),'#FFD400',0,1))
    commands += [NativeCommand(command='layer.addTextAnimator',params={'layer':'body','properties':['blur','fillColor'],'name':'probe'}),
        prop('body','text/animators/animator/properties/fillColor',[1,1,1,1]),
        prop('body','text/animators/animator/selectors/rangeSelector/advanced/smoothness',0),
        NativeCommand(command='layer.addMask',params={'layer':'body','shape':'rect','rect':[-270,-480,540,960]})]
    for frame in range(9):
        time=frame/30
        hidden=frame==0
        commands += [key('body','transform/opacity',(time,0 if hidden else 100)),
            key('underline','transform/opacity',(time,0 if hidden else 100)),
            key('body','transform/position',(time,[275 if frame in (5,6) else 270,245,0])),
            key('body','transform/scale',(time,[95 if frame==5 else 100,95 if frame==5 else 100,100])),
            key('body','text/animators/animator/properties/blur',(time,[request.blur_amount_px,request.blur_amount_px] if frame==1 else [0,0])),
            key('body','text/animators/animator/properties/fillColor',(time,[1,212/255,0,1] if frame>=3 else [1,1,1,1])),
            key('body','text/animators/animator/selectors/rangeSelector/start',(time,100*4/6 if frame>=4 else 0)),
            key('body','text/animators/animator/selectors/rangeSelector/end',(time,100 if frame>=4 else 50)),
            key('underline','transform/position',(time,[212.5 if frame==1 else 275,311.5,0])),
            key('underline','transform/scale',(time,[50 if frame==1 else 100,100,100]))]
    for frame,width in ((0,0),(1,540),(6,540),(7,270),(8,540)):
        vertices: list[JsonValue]=[[-270,-480],[-270+width,-480],[-270+width,480],[-270,480]]
        tangents: list[JsonValue]=[[0,0],[0,0],[0,0],[0,0]]
        path_data: dict[str,JsonValue]={'closed':True,'vertices':vertices,'in_tangents':tangents,'out_tangents':tangents}
        value: dict[str,JsonValue]={'t':'Path','v':path_data}
        commands.append(key('body','masks/mask/path',(frame/30,value)))
    payload=out/'commands.json'
    _=payload.write_text(json.dumps([c.model_dump() for c in commands],ensure_ascii=False,indent=2),encoding='utf-8')
    log=run_native(['--empty','--save-as',str(project),'run','--commands',str(payload)])
    _=(out/'compile.log').write_text(log,encoding='utf-8')
    tree=out/'properties.txt'
    _=tree.write_text(run_native(['--project',str(project),'props','-','body']),encoding='utf-8')
    images: list[Path]=[]
    for frame in range(9):
        image=out/f'frame-{frame:06}.png'
        _=run_native(['--project',str(project),'render-frame','--comp','Probe','--frame',str(frame),'--scale','1','--out',str(image)])
        images.append(image)
    return NativeProbeResult(project=project,images=tuple(images),property_tree=tree)
