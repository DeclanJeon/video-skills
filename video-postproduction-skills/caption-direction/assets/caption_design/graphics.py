"""Validate actual graphic text/geometry, not the event's descriptive label."""
from __future__ import annotations
from .models import ArrowData,Bounds,ComparisonData,CounterData,InputError,LayoutConflict,ProgressData,StepsData,TextEvent,PhraseLayout
from .typography import LayoutRequest,layout_phrase

def progress_geometry(region: Bounds) -> Bounds:
    height=min(region.height,max(12.,region.height*.12))
    return Bounds(x=region.x,y=region.y+(region.height-height)/2,width=region.width,height=height)

def event_layout(event: TextEvent,typography: LayoutRequest) -> PhraseLayout:
    if event.data is None:
        return layout_phrase(typography)
    geometry=validate_graphic(event,typography)
    # Descriptions are metadata; only typed payload strings/geometry are rendered.
    return PhraseLayout(text=event.text,lines=(event.text,),bounds=geometry,animated_bounds=geometry,
        font_px=typography.font_px,line_height=typography.font_px*1.25,line_widths=())

def validate_graphic(event: TextEvent, typography: LayoutRequest) -> Bounds:
    b=typography.region
    checks: list[tuple[str,Bounds]]=[]
    if isinstance(event.data,(CounterData,ProgressData)) and event.data.start!=event.data.end and event.end_frame-event.start_frame<2:
        raise LayoutConflict("changing_graphic_needs_two_frames")
    match event.data:
        case ComparisonData(left=left,right=right):
            width=(b.width-20)/2
            if width<=0:
                raise LayoutConflict("comparison_region_too_small")
            checks=[(text,Bounds(x=b.x+i*(width+20),y=b.y,width=width,height=b.height)) for i,text in enumerate((left,right))]
        case StepsData(labels=labels):
            if event.end_frame-event.start_frame<len(labels):
                raise LayoutConflict("step_interval_too_short")
            height=b.height/len(labels)-8
            if height<=0:
                raise LayoutConflict("step_region_too_small")
            checks=[(text,Bounds(x=b.x,y=b.y+i*(height+8),width=b.width,height=height)) for i,text in enumerate(labels)]
        case CounterData() as counter:
            total=event.end_frame-event.start_frame
            if total>9000:
                raise InputError("counter_interval_too_long")
            values={counter.display(i/max(1,total-1)) for i in range(total)}
            checks=[(text,b) for text in sorted(values)]
        case ArrowData(start=start,end=end):
            x,y=min(start[0],end[0])-25,min(start[1],end[1])-25
            if x<0 or y<0:
                raise LayoutConflict("arrow_head_outside_region")
            bounds=Bounds(x=x,y=y,width=abs(end[0]-start[0])+50,height=abs(end[1]-start[1])+50)
            if not b.contains(bounds):
                raise LayoutConflict("arrow_outside_reserved_region")
            return bounds
        case ProgressData():
            return progress_geometry(b)
        case None:
            raise InputError("graphic_payload_required",event.id)
    for text,box in checks:
        _=layout_phrase(typography.model_copy(update={"text":text,"region":box,"max_scale":1.,"protected":()}))
    return b
