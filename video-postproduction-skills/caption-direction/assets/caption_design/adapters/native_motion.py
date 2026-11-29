"""Editable native targets driven by the shared sampled motion meaning."""
from __future__ import annotations
import hashlib
from dataclasses import dataclass, replace
from typing import Literal
from typing_extensions import assert_never
from pydantic import JsonValue
from ..values import Bounds, FontRef, FPS, InputError
from ..models import PlannedEvent
from ..motion_types import MotionPlan
from ..motion_sample import sample_motion
from ..motion_layout import transform_bounds,clip_bounds
from ..text_layout import prepare_text
from .native_commands import NativeCommand, Label, Rectangle, label, rectangle, key, prop

@dataclass(frozen=True,slots=True)
class NativeMotionRequest:
    item: PlannedEvent
    font: FontRef
    fps: FPS

@dataclass(frozen=True,slots=True)
class NativeTarget:
    name: str
    kind: Literal['body','backing','underline']
    box: Bounds

@dataclass(frozen=True,slots=True)
class NativeMotionCommands:
    commands: tuple[NativeCommand,...]
    targets: tuple[NativeTarget,...]
    request: NativeMotionRequest


def mask_commands(target: NativeTarget,motion: MotionPlan,fps: FPS,start: int,size: int,
                  anchor: tuple[float,float]=(0,0)) -> list[NativeCommand]:
    commands=[NativeCommand(command='layer.addMask',params={'layer':target.name,'shape':'rect','rect':[-1,-1,2,2]})]
    for frame in range(motion.schedule.duration_frames):
        state=sample_motion(motion.schedule,frame)
        clip=clip_bounds(motion,state,size)
        full=clip_bounds(motion,replace(state,clip_fraction=1),size)
        if full is None:
            raise InputError('missing_full_clip_geometry')
        x,y,w,h=full.x,full.y,full.width,full.height
        if clip is not None:
            x,y,w,h=clip.x,clip.y,clip.width,clip.height
        else:
            match state.clip_direction:
                case 'left_to_right': w=0
                case 'right_to_left': x+=w;w=0
                case 'top_to_bottom': h=0
                case 'bottom_to_top': y+=h;h=0
                case _: assert_never(state.clip_direction)
        world=transform_bounds(target.box,motion.body,state,size)
        cx,cy=world.x+world.width/2,world.y+world.height/2
        vertices: list[JsonValue]=[[(px-cx)/state.scale+anchor[0],(py-cy)/state.scale+anchor[1]] for px,py in ((x,y),(x+w,y),(x+w,y+h),(x,y+h))]
        zeros: list[JsonValue]=[[0,0],[0,0],[0,0],[0,0]]
        data: dict[str,JsonValue]={'vertices':vertices,'closed':True,'in_tangents':zeros,'out_tangents':zeros}
        value: dict[str,JsonValue]={'t':'Path','v':data}
        commands.append(key(target.name,'masks/mask/path',(fps.seconds(start+frame),value)))
    return commands


def compile_native_motion(request: NativeMotionRequest) -> NativeMotionCommands:
    item=request.item
    motion=item.motion_plan
    if motion is None:
        raise InputError('missing_motion_plan')
    size=item.layout.font_px
    start,end=request.fps.seconds(item.event.start_frame),request.fps.seconds(item.event.end_frame)
    prefix='caption-motion-'+hashlib.sha256(item.event.id.encode()).hexdigest()
    body=NativeTarget(prefix+'-body','body',motion.body)
    targets=[body]
    commands: list[NativeCommand]=[]
    if motion.backing is not None:
        target=NativeTarget(prefix+'-backing','backing',motion.backing);targets.append(target)
        commands+=rectangle(Rectangle(target.name,target.box,item.palette.backing,start,end))
    if motion.underline is not None:
        target=NativeTarget(prefix+'-underline','underline',motion.underline);targets.append(target)
        commands+=rectangle(Rectangle(target.name,target.box,item.palette.accent,start,end))
    commands+=label(Label(body.name,item.event.text,body.box,request.font,size,item.palette.base,start,end,
        lines=item.layout.lines,outline=item.palette.outline,stroke_width=round(size*.09)))
    is_karaoke=motion.schedule.recipe=='karaoke_highlight'
    is_blur=motion.schedule.recipe=='blur_focus'
    if is_karaoke or is_blur:
        properties: list[JsonValue]=['fillColor'] if is_karaoke else ['blur']
        commands.append(NativeCommand(command='layer.addTextAnimator',params={'layer':body.name,'properties':properties,'name':'caption-motion'}))
        commands.append(prop(body.name,'text/animators/animator/selectors/rangeSelector/advanced/smoothness',0))
        if is_karaoke:
            color: list[JsonValue]=[int(item.palette.accent[1:3],16)/255,int(item.palette.accent[3:5],16)/255,int(item.palette.accent[5:7],16)/255,1]
            commands.append(prop(body.name,'text/animators/animator/properties/fillColor',color))
    prepared=prepare_text(item.event.text,item.layout.lines)
    held: list[JsonValue]=[]
    for frame in range(motion.schedule.duration_frames):
        state=sample_motion(motion.schedule,frame)
        time=request.fps.seconds(item.event.start_frame+frame)
        for target in targets:
            base=target.box
            opacity=state.opacity if state.clip_fraction>0 else 0.
            sx=sy=state.scale*100
            if target.kind=='underline':
                fraction=state.underline_fraction
                if fraction<=0:
                    opacity=0
                base=base.model_copy(update={'width':max(1e-9,base.width*fraction)})
                sx*=fraction
            world=transform_bounds(base,motion.body,state,size)
            commands += [key(target.name,'transform/opacity',(time,opacity*100)),
                key(target.name,'transform/position',(time,[world.x+world.width/2,world.y+world.height/2,0])),
                key(target.name,'transform/scale',(time,[sx,sy,100]))]
        if is_blur:
            amount=state.blur_em*size
            commands.append(key(body.name,'text/animators/animator/properties/blur',(time,[amount,amount])))
        if is_karaoke:
            active=state.active_ranges
            left=100*prepared.end_offset(min(r.start for r in active))/len(prepared.text) if active else 0
            right=100*prepared.end_offset(max(r.end for r in active))/len(prepared.text) if active else 0
            for suffix,value in (('start',left),('end',right),('advanced/amount',100 if active else 0)):
                path='text/animators/animator/selectors/rangeSelector/'+suffix
                commands.append(key(body.name,path,(time,value)))
                held.append({'layer':body.name,'path':path,'time':time})
    if held:
        commands += [NativeCommand(command='keys.select',params={'keys':held,'timeBase':'comp'}),
            NativeCommand(command='keys.interpolation',params={'interpolation':'hold'})]
    if motion.schedule.recipe=='wipe_reveal':
        for target in targets[1:]:
            commands+=mask_commands(target,motion,request.fps,item.event.start_frame,size)
    return NativeMotionCommands(commands=tuple(commands),targets=tuple(targets),request=request)
