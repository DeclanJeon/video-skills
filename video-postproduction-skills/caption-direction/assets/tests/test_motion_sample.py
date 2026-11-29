"""Catch frame-budget, cue batching and body-readable-window regressions."""
from __future__ import annotations
from pathlib import Path
import pytest
from caption_design.models import TextEvent, FPS, ChannelProfile, Reveal, InputError


def schedule(recipe: str, total: int=60):
    from caption_design.motion_builders import MotionBuildRequest, build_schedule
    cues=(Reveal(start=0,end=3,frame=5),Reveal(start=4,end=6,frame=5),Reveal(start=7,end=9,frame=30)) if recipe=='karaoke_highlight' else ()
    event=TextEvent(id='motion',text='포켓몬 등에 타자',recipe=recipe,start_frame=0,end_frame=total,reveals=cues)
    return build_schedule(MotionBuildRequest(event=event,profile=ChannelProfile(),fps=FPS(),busy=False))


@pytest.mark.parametrize('recipe',['fade','slide','wipe_reveal','bounce','shake','karaoke_highlight','underline_sweep','blur_focus'])
def test_every_schedule_has_contiguous_readable_body_and_bounded_states(recipe: str) -> None:
    from caption_design.motion_sample import sample_motion, readable_windows
    result=schedule(recipe)
    windows=readable_windows(result)
    assert any(w.end_frame-w.start_frame>=6 for w in windows)
    assert sample_motion(result,59).scale==1
    assert result.duration_frames==60
    with pytest.raises(InputError,match='motion_frame_outside'):
        sample_motion(result,60)


def test_karaoke_same_frame_batch_resets_previous_ranges() -> None:
    from caption_design.motion_sample import sample_motion, readable_windows
    result=schedule('karaoke_highlight')
    assert sample_motion(result,4).active_ranges==()
    assert [(s.start,s.end) for s in sample_motion(result,5).active_ranges]==[(0,3),(4,6)]
    assert [(s.start,s.end) for s in sample_motion(result,30).active_ranges]==[(7,9)]
    assert sample_motion(result,59).active_ranges==sample_motion(result,30).active_ranges
    assert [(w.start_frame,w.end_frame) for w in readable_windows(result)]==[(0,60)]


def test_underline_is_readable_while_the_decoration_draws() -> None:
    from caption_design.motion_sample import sample_motion, readable_windows
    result=schedule('underline_sweep',6)
    assert sample_motion(result,0).underline_fraction==0
    assert sample_motion(result,5).underline_fraction==1
    assert [(w.start_frame,w.end_frame) for w in readable_windows(result)]==[(0,6)]


@pytest.mark.parametrize('recipe',['fade','slide','wipe_reveal','bounce','shake','blur_focus'])
@pytest.mark.parametrize('total',[1,2])
def test_short_explicit_animation_fails_instead_of_static_fallback(recipe: str,total: int) -> None:
    with pytest.raises(InputError,match='insufficient|unrepresentable'):
        schedule(recipe,total)


def test_readable_minimum_never_rounds_below_200ms() -> None:
    from caption_design.motion_builders import MotionBuildRequest, build_schedule
    from caption_design.motion_sample import readable_windows
    event=TextEvent(id='n',text='읽을 시간',recipe='blur_focus',start_frame=0,end_frame=9)
    result=build_schedule(MotionBuildRequest(event=event,profile=ChannelProfile(),fps=FPS(num=27),busy=False))
    assert max(w.end_frame-w.start_frame for w in readable_windows(result))>=6


def test_state_cap_rejects_before_allocating_dense_keys() -> None:
    with pytest.raises(InputError,match='motion_state_limit'):
        schedule('fade',9001)
