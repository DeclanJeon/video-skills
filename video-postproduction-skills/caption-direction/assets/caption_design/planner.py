"""One integrated plan, no rendering side effects or silent substitutions."""
from __future__ import annotations
from .models import (ArrowData, Bounds, ChannelProfile, CompileRequest, DesignRequest,
    DirectionPlan, Finding, InputError, PlannedEvent, StaleApproval, file_hash)
from .typography import LayoutRequest
from .motion import choose_motion,MotionRequest
from .color import choose_color,validate_render_pairs,ColorRequest
from .samples import event_samples
from .look import palette_for, read_look
from .graphics import event_layout
from .binding import bind_execution
from .motion_layout import MotionLayoutRequest,layout_motion

def scaled_profile(request: DesignRequest) -> ChannelProfile:
    profile=request.profile
    a=request.analysis
    sx,sy=a.width/profile.reference_width,a.height/profile.reference_height
    safe=profile.safe
    # An unlocked palette belongs to the footage, not to a default. Deriving it here is what
    # makes two clips of different tone stop receiving identical captions; a locked palette is
    # an explicit channel decision and is left alone.
    if profile.locked_palette:
        palette=profile.palette
    else:
        palette=palette_for(read_look(a.samples))
    if request.accent:
        palette=palette.model_copy(update={"accent":request.accent})
    # Region sizes follow the canvas, but never so far that the region is smaller than the text it
    # has to hold: on narrow sources the width scale alone left a 315px band for 56px glyphs.
    font_px=request.font_px or max(12,round(profile.font_px*sy))
    glyph_px=font_px*sy
    # 720 source px of room per line at the reference size keeps ordinary sentences intact
    # on narrow canvases; the 608x1080 canvas previously got a 315px band for 56px glyphs.
    width=max(safe.width*sx,glyph_px*profile.max_lines*(720/90))
    # A band that already fits inside the real canvas was measured on that canvas, so it must
    # not be shrunk by the 1080x1920 reference: a 230px bottom band on a 608x1080 source came
    # back as 129px and a legal 52px two-line phrase was rejected. The default band (y=1240 on
    # a 1080-high canvas) does not fit, so it still goes through the reference scaling.
    local_band = safe.y + safe.height <= a.height and safe.x + safe.width <= a.width
    glyph_need = glyph_px*profile.max_lines*1.25*profile.max_scale
    height = max(safe.height, glyph_need) if local_band else max(safe.height*sy, glyph_need)
    x_origin=safe.x if local_band else safe.x*sx
    y_origin=safe.y if local_band else safe.y*sy
    x=min(x_origin,a.width-width)if width<a.width else 0.0
    y=min(y_origin,a.height-height)if height<a.height else 0.0
    return profile.model_copy(update={"font_px":font_px,
        "safe":Bounds(x=x,y=y,width=min(width,a.width),height=min(height,a.height)),"palette":palette})

def design(request: DesignRequest) -> DirectionPlan:
    request=DesignRequest.model_validate(request.model_dump())
    a=request.analysis
    profile=scaled_profile(request)
    events: list[PlannedEvent]=[]
    findings: list[Finding]=[]
    canvas=Bounds(x=0,y=0,width=a.width,height=a.height)
    for event in a.events:
        if event.role=="disclosure" and not request.allow_disclosures:
            raise InputError("disclosure_not_requested",event.id)
        region=event.region or profile.safe
        if not canvas.contains(region):
            raise InputError("region_outside_canvas",event.id)
        if isinstance(event.data,ArrowData) and any(x>a.width or y>a.height for x,y in (event.data.start,event.data.end)):
            raise InputError("arrow_outside_canvas",event.id)
        samples=event_samples(a.samples,event)
        motion=choose_motion(MotionRequest(event,samples,request.renderer,a.fps,profile))
        scale=min(motion.scale,profile.max_scale)
        color=choose_color(ColorRequest(profile.palette,samples,region,motion.recipe))
        resolved=layout_motion(MotionLayoutRequest(motion.schedule,event,request.font,profile,region,color.backing)) if motion.schedule else None
        layout=resolved.layout if resolved else event_layout(event,LayoutRequest(text=event.text,font=request.font,region=region,
            font_px=profile.font_px,max_lines=profile.max_lines,max_scale=scale,protected=event.protected))
        validate_render_pairs(motion.recipe,profile.palette,color.backing)
        if not color.measured:
            findings.append(Finding(code="contrast_unverified",severity="warning",event_id=event.id))
        events.append(PlannedEvent(event=event,layout=layout,recipe=motion.recipe,scale=scale,phases=motion.phases,
            motion_plan=resolved.motion_plan if resolved else None,backing=color.backing,palette=profile.palette,reasons=(*motion.reasons,*color.reasons)))
    if a.alignment!="reviewed":
        findings.append(Finding(code="alignment_unreviewed",severity="warning"))
    return DirectionPlan(analysis=a,font=request.font,profile=profile,renderer=request.renderer,events=tuple(events),execution=bind_execution(request.renderer,tuple(e.recipe for e in events)),findings=tuple(findings))

def validate_execution(request: CompileRequest) -> None:
    """Require current acceptance, source hashes, font and structural checks."""
    from .qa import check
    if request.plan.schema_version!='2.1':
        raise StaleApproval('plan_revision_required')
    plan=DirectionPlan.model_validate(request.plan.model_dump())
    if request.accepted_plan_hash!=plan.plan_hash:
        raise StaleApproval("plan_hash_mismatch")
    if plan.execution!=bind_execution(plan.renderer,tuple(e.recipe for e in plan.events)):
        raise StaleApproval("implementation_changed")
    for source in plan.analysis.sources:
        if not source.path.is_file() or file_hash(source.path)!=source.sha256:
            raise StaleApproval("source_changed",str(source.path))
        if source.kind=="video":
            from .analysis import probe_source
            _=probe_source(source.path)
    if not plan.font.path.is_file() or file_hash(plan.font.path)!=plan.font.sha256:
        raise StaleApproval("font_changed")
    if check(plan).structural=="FAIL":
        raise InputError("qa_blocks_compile",str(check(plan).findings))
