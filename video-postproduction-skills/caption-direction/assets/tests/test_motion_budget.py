import pytest
from caption_design.models import TextEvent,InputError
from caption_design.motion import recipes
from caption_design.planner import design
from test_export_safety import request

def test_auto_motion_preserves_a_short_reading_window():
    p=design(request([TextEvent(id='a',text='짧은 말',start_frame=0,end_frame=3)]))
    assert p.events[0].recipe=='hold'
    assert p.events[0].phases.hold_frames==3

def test_explicit_motion_is_bounded_and_does_not_silently_fall_back():
    with pytest.raises(InputError):
        design(request([TextEvent(id='a',text='짧은 말',start_frame=0,end_frame=3,recipe='phrase_pop')]))
    p=design(request([TextEvent(id='a',text='읽는 시간',start_frame=0,end_frame=12,recipe='phrase_pop')]))
    phase=p.events[0].phases
    assert phase.entrance_frames+phase.emphasis_frames+phase.hold_frames+phase.exit_frames==12
    assert phase.hold_frames>=6

def test_recipe_describes_phases_easing_bounds_and_compatibility():
    for recipe in recipes():
        assert recipe.applicability and recipe.avoid and recipe.compatibility and recipe.exclusivity
        assert recipe.easing in ('hold','linear')
        assert recipe.bounds_policy
        assert recipe.phases.hold_min_ms>=0
