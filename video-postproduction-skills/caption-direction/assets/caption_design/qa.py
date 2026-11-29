"""Exercise-specific verification states; metadata never impersonates listening."""
from __future__ import annotations
from .models import Bounds, DirectionPlan, Finding, QAReport,InputError
from .text_layout import prepare_text
from .motion import choose_motion,MotionRequest
from .color import validate_render_pairs,choose_color,ColorRequest
from .samples import event_samples
from .graphics import event_layout
from .typography import LayoutRequest
from .motion import ASS_RECIPES
from .values import NEW_RECIPES
from .motion_layout import MotionValidationRequest,validate_motion_plan

def check(plan: DirectionPlan) -> QAReport:
    if plan.schema_version!='2.1':
        return QAReport(structural='FAIL',findings=(Finding(code='plan_revision_required',severity='error'),))
    findings=list(plan.findings)
    canvas=Bounds(x=0,y=0,width=plan.analysis.width,height=plan.analysis.height)
    ids: list[str]=[]
    originals={event.id:event for event in plan.analysis.events}
    for item in plan.events:
        e=item.event
        ids.append(e.id)
        if originals.get(e.id)!=e:
            findings.append(Finding(code="source_event_mismatch",severity="error",event_id=e.id))
        try:
            _=prepare_text(e.text,item.layout.lines)
            validate_render_pairs(item.recipe,item.palette,item.backing)
            samples=event_samples(plan.analysis.samples,e)
            color=choose_color(ColorRequest(item.palette,samples,e.region or plan.profile.safe,item.recipe))
            if color.backing and not item.backing:
                raise InputError("required_backing_removed")
            expected=choose_motion(MotionRequest(e,samples,plan.renderer,plan.analysis.fps,plan.profile))
            if expected.schedule is not None:
                findings.extend(validate_motion_plan(MotionValidationRequest(plan,item)))
            else:
                measured=event_layout(e,LayoutRequest(text=e.text,font=plan.font,region=e.region or plan.profile.safe,font_px=plan.profile.font_px,max_lines=plan.profile.max_lines,max_scale=item.scale,protected=e.protected))
                if measured!=item.layout or item.motion_plan is not None:
                    raise InputError('layout_measurement_mismatch')
            if expected.recipe!=item.recipe or expected.phases!=item.phases or expected.scale!=item.scale:
                raise InputError("resolved_recipe_mismatch")
        except InputError as exc:
            findings.append(Finding(code="invalid_render_contract",severity="error",event_id=e.id,detail=str(exc)))
        region=e.region or plan.profile.safe
        if item.layout.text!=e.text:
            findings.append(Finding(code="text_changed",severity="error",event_id=e.id))
        if not region.contains(item.layout.animated_bounds) or not canvas.contains(item.layout.animated_bounds):
            findings.append(Finding(code="animated_bounds_overflow",severity="error",event_id=e.id))
        if e.end_frame>plan.analysis.duration_frames:
            findings.append(Finding(code="event_overrun",severity="error",event_id=e.id))
        if plan.renderer=="ass" and item.recipe not in (*ASS_RECIPES,*NEW_RECIPES):
            findings.append(Finding(code="unsupported_recipe",severity="error",event_id=e.id))
        for avoid in plan.analysis.avoid:
            if e.start_frame<avoid.end_frame and avoid.start_frame<e.end_frame and avoid.bounds.intersects(item.layout.animated_bounds):
                findings.append(Finding(code="occluded_region",severity="error",event_id=e.id,evidence_ref=avoid.reference))
        for span in e.protected:
            if not any(e.text[span.start:span.end] in line for line in item.layout.lines):
                findings.append(Finding(code="protected_span_split",severity="error",event_id=e.id))
    if len(ids)!=len(set(ids)) or set(ids)!={e.id for e in plan.analysis.events}:
        findings.append(Finding(code="event_coverage",severity="error"))
    speech=sorted((p for p in plan.events if p.event.role=="speech"),key=lambda p:p.event.start_frame)
    for a,b in zip(speech,speech[1:]):
        if a.event.end_frame>b.event.start_frame and a.layout.animated_bounds.intersects(b.layout.animated_bounds):
            findings.append(Finding(code="overlapping_speech",severity="error",event_id=b.event.id))
    return QAReport(findings=tuple(findings),structural="FAIL" if any(f.severity=="error" for f in findings) else "PASS")
