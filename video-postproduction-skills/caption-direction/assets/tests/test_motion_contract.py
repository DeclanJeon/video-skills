"""Requests may not smuggle unrelated options or arbitrary track expressions."""
from __future__ import annotations
import pytest
from pydantic import ValidationError, TypeAdapter
from caption_design.models import TextEvent, InputError


@pytest.mark.parametrize('payload',[
 {'recipe':'slide','distance_em':-1}, {'recipe':'shake','amplitude_em':float('nan')},
 {'recipe':'bounce','peak_scale':1.5}, {'recipe':'blur_focus','amount_em':float('inf')},
 {'recipe':'karaoke_highlight','entrance_frames':3}, {'recipe':'fade','entrance_frames':-1},
 {'recipe':'underline_sweep','thickness_em':0}, {'recipe':'wipe_reveal','direction':'random'},
])
def test_bad_options_fail_at_request_boundary(payload) -> None:
    from caption_design.motion_options import MotionOptions
    with pytest.raises((ValidationError,InputError)):
        TypeAdapter(MotionOptions).validate_python(payload)


def test_mismatched_or_ignored_options_are_not_accepted() -> None:
    from caption_design.motion_options import FadeOptions
    for recipe in ('slide','hold','auto'):
        with pytest.raises((ValidationError,InputError),match='motion_options_mismatch'):
            TextEvent(id='bad',text='안 됩니다',recipe=recipe,start_frame=0,end_frame=60,motion_options=FadeOptions())


def test_unused_reveals_rejected_for_new_non_karaoke_recipe() -> None:
    from caption_design.models import Reveal
    with pytest.raises((ValidationError,InputError),match='unused_reveal'):
        TextEvent(id='unused',text='전부',recipe='fade',start_frame=0,end_frame=60,reveals=(Reveal(start=0,end=2,frame=0),))


def test_unsorted_track_keys_do_not_acquire_accidental_meaning() -> None:
    from caption_design.motion_types import OpacityTrack, UnitKey
    with pytest.raises((ValidationError,InputError),match='motion_key_order'):
        OpacityTrack(keys=(UnitKey(frame=1,value=0),UnitKey(frame=0,value=1)))
