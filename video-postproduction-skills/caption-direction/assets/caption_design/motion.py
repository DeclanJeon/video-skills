"""Purpose/capability policy with an explicit readable-duration budget."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Final
from .values import NEW_RECIPES
from .motion_types import MotionSchedule
from .motion_builders import MotionBuildRequest,build_schedule
from .models import (ArrowData,ChannelProfile,ComparisonData,CounterData,EventPhases,FPS,InputError,MotionRecipe,PhasePolicy,
    ProgressData,RecipeId,Renderer,Sample,StepsData,TextEvent,UnsupportedCapability)

LEGACY_ASS_RECIPES: Final[tuple[RecipeId,...]] = ("hold","phrase_pop","word_reveal","color_emphasis","marker")
ASS_RECIPES: Final[tuple[RecipeId,...]] = (*LEGACY_ASS_RECIPES,*NEW_RECIPES)
LEGACY_ALL_RECIPES: Final[tuple[RecipeId,...]] = (*LEGACY_ASS_RECIPES,"comparison_panel","connector_arrow","step_card","count_up","progress_bar")
ALL_RECIPES: Final[tuple[RecipeId,...]] = (*LEGACY_ALL_RECIPES,*NEW_RECIPES)

def legacy_recipes() -> tuple[MotionRecipe,...]:
    intents=("read","attention","follow speech","emphasis","emphasis","compare","connect","accumulate","quantify","quantify")
    prerequisites={"comparison_panel":("data.left","data.right"),"connector_arrow":("data.start","data.end"),"step_card":("data.labels",),"count_up":("data.start","data.end"),"progress_bar":("data.start","data.end"),"word_reveal":("reveals",)}
    return tuple(MotionRecipe(id=name,intent=intent,target_unit="phrase" if name in ASS_RECIPES else "graphic",
        prerequisites=("exact_font","accepted_current_hash",*prerequisites.get(name,())),
        renderers=("ass","effectcraft") if name in ASS_RECIPES else ("effectcraft",),evidence_state="render_verified",
        evidence_refs=(("assets/tests/test_text_recipes.py::test_native_text_matrix",) if name in ASS_RECIPES else ("assets/tests/test_effectcraft_render.py::test_native_graphics_reopen_and_render",)),
        phases=PhasePolicy(entrance_ms=130,emphasis_ms=100) if name=="phrase_pop" else PhasePolicy(hold_min_ms=200 if name in ASS_RECIPES else 0),
        easing="hold" if name=="hold" else "linear",max_scale=1.06 if name=="phrase_pop" else 1,
        applicability=(intent,),avoid=("semantic/UI overlap","insufficient readable interval"),
        compatibility=("single stable phrase",) if name in ASS_RECIPES else ("native Text/Shape layers",),
        bounds_policy="measured_phrase_peak" if name in ASS_RECIPES else "reserved_graphic_region",
        duration_policy="readable_phrase" if name in ASS_RECIPES else "supplied_graphic_interval")
        for name,intent in zip(LEGACY_ALL_RECIPES,intents))

def recipes() -> tuple[MotionRecipe,...]:
    from .motion_catalog import expanded_recipes
    return (*legacy_recipes(),*expanded_recipes())

@dataclass(frozen=True,slots=True)
class MotionRequest:
    event: TextEvent
    samples: tuple[Sample,...]
    renderer: Renderer
    fps: FPS
    profile: ChannelProfile

@dataclass(frozen=True,slots=True)
class MotionDecision:
    recipe: RecipeId
    scale: float
    phases: EventPhases
    reasons: tuple[str,...]
    schedule: MotionSchedule | None = None

def choose_motion(request: MotionRequest) -> MotionDecision:
    event=request.event
    recipe=event.recipe
    busy=any(s.frame_difference>.25 or s.edge_density>.35 for s in request.samples)
    if recipe in NEW_RECIPES:
        schedule=build_schedule(MotionBuildRequest(event,request.profile,request.fps,busy))
        counts={p.phase:p.end_frame-p.start_frame for p in schedule.phases}
        from .motion_sample import sample_motion
        peak=max(sample_motion(schedule,f).scale for f in range(schedule.duration_frames))
        return MotionDecision(recipe=schedule.recipe,scale=peak,phases=EventPhases(entrance_frames=counts.get('entrance',0),
            emphasis_frames=counts.get('emphasis',0),hold_frames=counts.get('hold',0),exit_frames=counts.get('exit',0)),
            reasons=schedule.reasons,schedule=schedule)
    if recipe=="auto":
        recipe="hold" if busy else ("word_reveal" if event.reveals else "phrase_pop")
    if request.renderer=="ass" and recipe not in ASS_RECIPES:
        raise UnsupportedCapability("unsupported_recipe",recipe)
    pairs={"comparison_panel":ComparisonData,"connector_arrow":ArrowData,"step_card":StepsData,"count_up":CounterData,"progress_bar":ProgressData}
    expected=pairs.get(recipe)
    if expected is not None and not isinstance(event.data,expected):
        raise InputError("graphic_payload_required",recipe)
    if recipe=="word_reveal" and not event.reveals:
        raise InputError("reveal_timing_required",event.id)
    if recipe in ASS_RECIPES and event.data is not None:
        raise InputError("unexpected_graphic_payload",event.id)
    total=event.end_frame-event.start_frame
    phases=EventPhases(hold_frames=total)
    reasons=["high sampled source motion; reduce intensity" if busy else "quiet/unknown source; bounded entrance"]
    if recipe=="phrase_pop":
        enter=request.fps.frame(request.profile.entrance_ms/1000)
        settle=max(1,request.fps.frame(.1))
        budget=total-max(1,request.fps.frame(.2))
        if budget<(2 if enter else 1):
            if event.recipe!="auto":
                raise InputError("insufficient_readable_duration",event.id)
            recipe="hold";reasons.append("short readable interval; auto hold")
        else:
            allotted=min(enter+settle,budget)
            entering=min(allotted-1,max(1,round(allotted*enter/(enter+settle)))) if enter else 0
            phases=EventPhases(entrance_frames=entering,emphasis_frames=allotted-entering,hold_frames=total-allotted)
            if allotted<enter+settle:
                reasons.append("entrance shortened to reserve readable hold")
    scale=min(1.06,request.profile.max_scale) if recipe=="phrase_pop" and not busy else 1.
    return MotionDecision(recipe=recipe,scale=scale,phases=phases,reasons=tuple(reasons))
