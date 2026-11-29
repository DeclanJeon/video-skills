"""Frame-stepped whole-phrase ASS motion from the shared evaluated plan."""
from __future__ import annotations
from dataclasses import dataclass
from ..models import CompileRequest, PlannedEvent, Bounds, Model, InputError, UnsupportedCapability
from ..motion_types import MotionFrame
from ..motion_sample import sample_motion
from ..motion_layout import transform_bounds,clip_bounds
from .ass_syntax import stamp,bgr

@dataclass(frozen=True,slots=True)
class AssMotionRequest:
    item: PlannedEvent
    request: CompileRequest

class AssMotionEvents(Model):
    lines: tuple[str,...]


def phrase_body(item: PlannedEvent,state: MotionFrame) -> str:
    event=item.event
    if any(c in event.text for c in '{}\\'):
        raise UnsupportedCapability('literal_ass_syntax_use_effectcraft',event.id)
    pieces: list[str]=[]
    offset=0
    for index,line in enumerate(item.layout.lines):
        start=event.text.index(line,offset)
        if index:
            pieces.append('\\N')
        edges=sorted({start,start+len(line),*(point for cue in event.reveals for point in (cue.start,cue.end) if start<point<start+len(line))})
        for left,right in zip(edges,edges[1:]):
            fill=item.palette.accent if any(span.start<=left<span.end for span in state.active_ranges) else item.palette.base
            pieces.append('{\\1c'+bgr(fill)+'}'+event.text[left:right])
        offset=start+len(line)
    return ''.join(pieces)


def drawing(box: Bounds,color: str,tags: str) -> str:
    return f'{{\\an7\\pos({box.x:.4f},{box.y:.4f})\\bord0\\shad0\\1c{bgr(color)}{tags}\\p1}}m 0 0 l {box.width:.4f} 0 l {box.width:.4f} {box.height:.4f} l 0 {box.height:.4f}{{\\p0}}'


def compile_motion_ass(request: AssMotionRequest) -> AssMotionEvents:
    item=request.item
    motion=item.motion_plan
    if motion is None:
        raise InputError('missing_motion_plan')
    body=motion.body
    size=item.layout.font_px
    records: list[str]=[]
    for frame in range(motion.schedule.duration_frames):
        state=sample_motion(motion.schedule,frame)
        start=stamp(item.event.start_frame+frame,request.request)
        end=stamp(item.event.start_frame+frame+1,request.request)
        alpha=255 if state.clip_fraction==0 else round(255*(1-state.opacity))
        common=f'\\alpha&H{alpha:02X}&'
        clip=clip_bounds(motion,state,size)
        if clip is not None and state.clip_fraction<1:
            common+=f'\\clip({clip.x:.4f},{clip.y:.4f},{clip.x+clip.width:.4f},{clip.y+clip.height:.4f})'
        if motion.backing is not None:
            box=transform_bounds(motion.backing,body,state,size)
            records.append(f'Dialogue: 0,{start},{end},Caption,,0,0,0,,{drawing(box,item.palette.backing,common)}\n')
        if motion.underline is not None and state.underline_fraction>0:
            line=motion.underline.model_copy(update={'width':motion.underline.width*state.underline_fraction})
            box=transform_bounds(line,body,state,size)
            records.append(f'Dialogue: 1,{start},{end},Caption,,0,0,0,,{drawing(box,item.palette.accent,common)}\n')
        cx=body.x+body.width/2+state.dx_em*size
        cy=body.y+body.height/2+state.dy_em*size
        tags=f'\\an5\\pos({cx:.4f},{cy:.4f})\\fs{size}\\fscx{state.scale*100:.5f}\\fscy{state.scale*100:.5f}'
        tags+=f'\\3c{bgr(item.palette.outline)}\\bord{round(size*.09)}\\blur{state.blur_em*size:.5f}'+common
        records.append(f'Dialogue: 2,{start},{end},Caption,,0,0,0,,{{{tags}}}{phrase_body(item,state)}\n')
    return AssMotionEvents(lines=tuple(records))
