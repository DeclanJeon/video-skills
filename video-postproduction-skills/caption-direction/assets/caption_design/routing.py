"""Evidence-linked skill selection and bounded specialist field ownership."""
from __future__ import annotations
from typing import Final
from .models import DesignRequest, InputError, TextEvent
from .session_types import DirectionDecision, Skill, SpecialistResult
from typing_extensions import assert_never

GRAPHICS: Final = ('comparison_panel','connector_arrow','step_card','count_up','progress_bar')


def required_skills(decision: DirectionDecision) -> tuple[Skill,...]:
    events=decision.request.analysis.events
    if not events or set(e.id for e in events)!=set(j.event_id for j in decision.judgments) or len(events)!=len(decision.judgments):
        raise InputError('judgment_event_mismatch')
    graphic=False
    motion=False
    for event,judgment in ((e,next(j for j in decision.judgments if j.event_id==e.id))for e in events):
        if event.recipe=='auto':
            raise InputError('explicit_recipe_required',event.id)
        if event.recipe in GRAPHICS:
            graphic=True
            expected={'comparison_panel':'compare','connector_arrow':'connect','step_card':'steps','count_up':'quantify','progress_bar':'quantify'}
            if judgment.intent!=expected[event.recipe] or event.data is None or judgment.data_reference is None:
                raise InputError('graphic_evidence_required',event.id)
            judgment.data_reference.check()
            if decision.request.renderer!='effectcraft':
                raise InputError('graphic_backend_required',event.id)
        elif event.recipe!='hold':
            motion=True
    return ('typography','color',*(('motion',)if motion else ()),*(('graphics',)if graphic else ()))


def validate_specialist(before: DesignRequest, result: SpecialistResult) -> None:
    """Accept proposals only in fields owned by this specialist; content is frozen."""
    after=DesignRequest.model_validate(result.proposal.model_dump())
    if tuple(e.id for e in before.analysis.events)!=tuple(e.id for e in after.analysis.events):
        raise InputError('specialist_changed_unowned','event IDs/order')
    expected=before
    pairs=tuple(zip(before.analysis.events,after.analysis.events))
    changes: tuple[TextEvent,...]
    match result.skill:
        case 'typography':
            changes=tuple(a.model_copy(update={'protected':b.protected,'region':b.region})for a,b in pairs)
            expected=before.model_copy(update={'font':after.font,'font_px':after.font_px,
                'profile':before.profile.model_copy(update={'max_lines':after.profile.max_lines,'safe':after.profile.safe}),
                'analysis':before.analysis.model_copy(update={'events':changes})})
        case 'color':
            expected=before.model_copy(update={'accent':after.accent,'profile':before.profile.model_copy(update={'palette':after.profile.palette})})
        case 'motion':
            changes=tuple(a.model_copy(update={'recipe':b.recipe,'motion_options':b.motion_options})for a,b in pairs)
            expected=before.model_copy(update={'profile':before.profile.model_copy(update={'entrance_ms':after.profile.entrance_ms,'max_scale':after.profile.max_scale}),
                'analysis':before.analysis.model_copy(update={'events':changes})})
        case 'graphics':
            changes=tuple(a.model_copy(update={'region':b.region})for a,b in pairs)
            expected=before.model_copy(update={'analysis':before.analysis.model_copy(update={'events':changes})})
        case _: assert_never(result.skill)
    if expected!=after:
        raise InputError('specialist_changed_unowned',result.skill)
    if any(f.severity=='error' for f in result.findings) or any(not n.strip() for n in result.notes):
        raise InputError('specialist_unresolved',result.skill)
