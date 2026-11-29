"""Fit once inside a reserved envelope, then share exact target geometry."""
from __future__ import annotations
from dataclasses import dataclass
from typing_extensions import assert_never
from .values import Bounds, FontRef, ChannelProfile, LayoutConflict, Finding
from .events import TextEvent
from .models import PhraseLayout, DirectionPlan, PlannedEvent
from .motion_types import MotionSchedule, MotionPlan, MotionFrame, UnderlineTrack
from .motion_sample import sample_motion, readable_windows
from .samples import event_samples
from .typography import LayoutRequest, fitting_rectangle, layout_phrase

@dataclass(frozen=True,slots=True)
class MotionLayoutRequest:
    schedule: MotionSchedule
    event: TextEvent
    font: FontRef
    profile: ChannelProfile
    region: Bounds
    backing: bool

@dataclass(frozen=True,slots=True)
class ResolvedMotionLayout:
    layout: PhraseLayout
    motion_plan: MotionPlan

@dataclass(frozen=True,slots=True)
class MotionValidationRequest:
    plan: DirectionPlan
    item: PlannedEvent


def union_bounds(boxes: tuple[Bounds,...]) -> Bounds:
    x=min(b.x for b in boxes);y=min(b.y for b in boxes)
    return Bounds(x=x,y=y,width=max(b.x+b.width for b in boxes)-x,height=max(b.y+b.height for b in boxes)-y)


def expand(box: Bounds,margin: float) -> Bounds:
    if box.x<margin or box.y<margin:
        raise LayoutConflict('motion_margin_outside_canvas')
    return Bounds(x=box.x-margin,y=box.y-margin,width=box.width+2*margin,height=box.height+2*margin)


def transform_bounds(box: Bounds,body: Bounds,state: MotionFrame,font_px: int) -> Bounds:
    cx,cy=body.x+body.width/2,body.y+body.height/2
    x=cx+(box.x-cx)*state.scale+state.dx_em*font_px
    y=cy+(box.y-cy)*state.scale+state.dy_em*font_px
    if x<0 or y<0:
        raise LayoutConflict('motion_outside_canvas')
    return Bounds(x=x,y=y,width=box.width*state.scale,height=box.height*state.scale)


def layout_motion(request: MotionLayoutRequest) -> ResolvedMotionLayout:
    states=tuple(sample_motion(request.schedule,f) for f in range(request.schedule.duration_frames))
    font_px=request.profile.font_px
    peak=max(s.scale for s in states)
    dx0,dx1=min(s.dx_em for s in states)*font_px,max(s.dx_em for s in states)*font_px
    dy0,dy1=min(s.dy_em for s in states)*font_px,max(s.dy_em for s in states)*font_px
    halo=4*max(s.blur_em for s in states)*font_px+2
    decoration=next((t for t in request.schedule.tracks if isinstance(t,UnderlineTrack)),None)
    extra=decoration.gap_em*font_px+max(1,decoration.thickness_em*font_px) if decoration else 0
    region=request.region
    # Size the inset from the measured phrase, not a guessed line count, without
    # re-subtracting the stroke that layout_phrase already reserves.
    probe=fitting_rectangle(LayoutRequest(text=request.event.text,font=request.font,region=region,
        font_px=font_px,max_lines=request.profile.max_lines,max_scale=1.0,protected=request.event.protected))
    # The inset must hold the peak-scaled body. A three-line body needs
    # 3*ceil(1.25*px)+2*stroke, slightly fatter than the probe, so the probe gets a line of
    # slack. The rectangle then stays inside the canvas with halo to spare, because the
    # backing grows out of the body by halo and expand() fails at the canvas edge.
    width=min(region.width,probe.width+2*halo)-(dx1-dx0)/peak
    height=min(region.height,probe.height+2*halo)-(dy1-dy0)/peak-extra
    width=min(width,region.width-2*halo)
    height=min(height,region.height-2*halo)
    # The transform scales the body and its halo about the body centre, so a peak>1 recipe
    # inflates the final envelope by (peak-1) of the body size. On a 608px-wide canvas a
    # full-width three-line body then overran the region even though every static inset was
    # legal. Shrink the inset so the peak-scaled envelope still fits, and only give up when
    # the shrinking itself would stop the phrase from laying out.
    factor=1.0
    while factor>0.5:
        shrunk_w=width*factor
        shrunk_h=height*factor
        if min(shrunk_w,shrunk_h)<=0:
            break
        # The envelope is the drawn body grown by halo and then scaled, so the space the
        # recipe really needs is bounded by the *phrase*, not by the roomy probe rectangle.
        # Laying the phrase out first would recurse, so probe once at the shrunk width.
        try:
            inner=layout_phrase(LayoutRequest(text=request.event.text,font=request.font,
                region=Bounds(x=region.x,y=region.y,width=shrunk_w,height=shrunk_h),
                font_px=font_px,max_lines=request.profile.max_lines,max_scale=1,
                protected=request.event.protected))
        except LayoutConflict:
            factor-=0.01
            continue
        need_w=inner.bounds.width+2*halo
        need_h=inner.bounds.height+2*halo+extra
        scaled_w=need_w*peak
        scaled_h=need_h*peak
        if scaled_w<=region.width and scaled_h<=region.height:
            width,height=shrunk_w,shrunk_h
            break
        factor-=0.01
    if min(width,height)<=0:
        raise LayoutConflict('motion_insets_do_not_fit')
    cx=region.x+region.width/2-(dx0+dx1)/2
    cy=region.y+region.height/2-(dy0+dy1)/2-extra*peak/2
    # The stored rectangle is the *unscaled* inset, but the transform grows it about its own
    # centre by up to peak, so each side moves outwards by (peak-1)/2 of the inset size on top
    # of the halo. Clamping the rectangle only by halo left the top-left corner of a large
    # three-line body at a negative coordinate and rejected a legal bounce. Reserve the growth.
    grow_x=width*(peak-1)/2
    grow_y=height*(peak-1)/2
    low_x=min(max(region.x+halo+grow_x,halo),region.x+region.width-halo)
    low_y=min(max(region.y+halo+grow_y,halo),region.y+region.height-halo)
    high_x=max(low_x,region.x+region.width-width-halo-grow_x)
    high_y=max(low_y,region.y+region.height-height-halo-grow_y)
    ox=min(max(cx-width/2,low_x),high_x)
    oy=min(max(cy-height/2,low_y),high_y)
    fitting=Bounds(x=ox,y=oy,width=width,height=height)
    layout=layout_phrase(LayoutRequest(text=request.event.text,font=request.font,region=fitting,font_px=font_px,
        max_lines=request.profile.max_lines,max_scale=1,protected=request.event.protected))
    body=layout.bounds
    underline=Bounds(x=body.x,y=body.y+body.height+decoration.gap_em*font_px,width=body.width,
        height=max(1,decoration.thickness_em*font_px)) if decoration else None
    bases=(body,underline) if underline else (body,)
    backing=expand(union_bounds(bases),halo) if request.backing else None
    extents=(*bases,backing) if backing else (expand(body,halo),*bases[1:])
    envelope=union_bounds(tuple(transform_bounds(box,body,state,font_px) for state in states for box in extents))
    if not region.contains(envelope):
        raise LayoutConflict('motion_envelope_overflow')
    motion=MotionPlan(schedule=request.schedule,body=body,backing=backing,underline=underline,
        animated_bounds=envelope,readable=readable_windows(request.schedule))
    return ResolvedMotionLayout(layout=layout.model_copy(update={'animated_bounds':envelope}),motion_plan=motion)


def clip_bounds(motion: MotionPlan,state: MotionFrame,font_px: int) -> Bounds | None:
    if state.clip_fraction<=0:
        return None
    box=motion.backing or union_bounds((motion.body,motion.underline) if motion.underline else (motion.body,))
    box=transform_bounds(box,motion.body,state,font_px)
    x,y,w,h=box.x,box.y,box.width,box.height
    match state.clip_direction:
        case 'left_to_right': w*=state.clip_fraction
        case 'right_to_left': x+=w*(1-state.clip_fraction);w*=state.clip_fraction
        case 'top_to_bottom': h*=state.clip_fraction
        case 'bottom_to_top': y+=h*(1-state.clip_fraction);h*=state.clip_fraction
        case _:
            assert_never(state.clip_direction)
    return Bounds(x=x,y=y,width=w,height=h)


def validate_motion_plan(request: MotionValidationRequest) -> tuple[Finding,...]:
    """Rebuild from event/options/profile, never from editable resolved tracks."""
    from .motion_builders import MotionBuildRequest, build_schedule
    from .color import choose_color, ColorRequest
    p,item=request.plan,request.item
    event=item.event
    region=event.region or p.profile.safe
    samples=event_samples(p.analysis.samples,event)
    if item.palette!=p.profile.palette:
        return (Finding(code='motion_palette_mismatch',severity='error',event_id=event.id),)
    color=choose_color(ColorRequest(p.profile.palette,samples,region,item.recipe))
    schedule=build_schedule(MotionBuildRequest(event,p.profile,p.analysis.fps,any(s.frame_difference>.25 or s.edge_density>.35 for s in samples)))
    expected=layout_motion(MotionLayoutRequest(schedule,event,p.font,p.profile,region,color.backing))
    if expected.layout!=item.layout or expected.motion_plan!=item.motion_plan or item.backing!=color.backing:
        return (Finding(code='resolved_motion_mismatch',severity='error',event_id=event.id),)
    return ()
