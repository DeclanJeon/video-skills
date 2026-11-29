"""One deterministic frame evaluator used by bounds and both backends."""
from __future__ import annotations
from bisect import bisect_right
from typing import TypeVar
from typing_extensions import assert_never
from .values import InputError, FrameInterval
from .motion_types import (TimedKey, UnitKey, ScaleKey, BlurKey, MotionSchedule, MotionFrame,
    OpacityTrack, TranslationTrack, ScaleTrack, ClipTrack, BlurTrack, AccentTrack, UnderlineTrack)

K=TypeVar('K',bound=TimedKey)
def neighbors(keys: tuple[K,...],frame: int,hold: bool=False) -> tuple[K,K,float]:
    index=bisect_right(keys,frame,key=lambda key:key.frame)-1
    left=keys[index]
    right=keys[min(index+1,len(keys)-1)]
    mix=0. if hold or left.frame==right.frame else (frame-left.frame)/(right.frame-left.frame)
    return left,right,mix


def scalar(keys: tuple[UnitKey,...]|tuple[ScaleKey,...]|tuple[BlurKey,...],frame: int,hold: bool) -> float:
    a,b,mix=neighbors(keys,frame,hold)
    return a.value+(b.value-a.value)*mix


def sample_motion(schedule: MotionSchedule,local_frame: int) -> MotionFrame:
    if not 0<=local_frame<schedule.duration_frames:
        raise InputError('motion_frame_outside')
    opacity,dx,dy,scale,clip,blur,underline=1.,0.,0.,1.,1.,0.,0.
    direction=MotionFrame().clip_direction
    active=MotionFrame().active_ranges
    for track in schedule.tracks:
        hold=track.interpolation=='hold'
        match track:
            case OpacityTrack(keys=keys):
                opacity=scalar(keys,local_frame,hold)
            case TranslationTrack(keys=keys):
                a,b,mix=neighbors(keys,local_frame,hold)
                dx=a.dx_em+(b.dx_em-a.dx_em)*mix
                dy=a.dy_em+(b.dy_em-a.dy_em)*mix
            case ScaleTrack(keys=keys):
                scale=scalar(keys,local_frame,hold)
            case ClipTrack(keys=keys):
                clip=scalar(keys,local_frame,hold)
                direction=track.direction
            case BlurTrack(keys=keys):
                blur=scalar(keys,local_frame,hold)
            case AccentTrack(keys=keys):
                active=neighbors(keys,local_frame,True)[0].ranges
            case UnderlineTrack(keys=keys):
                underline=scalar(keys,local_frame,hold)
            case _:
                assert_never(track)
    return MotionFrame(opacity=opacity,dx_em=dx,dy_em=dy,scale=scale,clip_fraction=clip,
        clip_direction=direction,blur_em=blur,active_ranges=active,underline_fraction=underline)


def readable_windows(schedule: MotionSchedule) -> tuple[FrameInterval,...]:
    """Check the body, not changes in cue color or an external decoration."""
    windows: list[FrameInterval]=[]
    beginning: int | None=None
    for frame in range(schedule.duration_frames):
        state=sample_motion(schedule,frame)
        stationary=abs(state.dx_em)+abs(state.dy_em)+abs(state.scale-1)+abs(state.opacity-1)+abs(state.blur_em)+abs(state.clip_fraction-1)<1e-10
        eligible=schedule.recipe in ('karaoke_highlight','underline_sweep') or any(p.phase=='hold' and p.start_frame<=frame<p.end_frame for p in schedule.phases)
        readable=stationary and eligible
        if readable and beginning is None:
            beginning=frame
        if not readable and beginning is not None:
            windows.append(FrameInterval(start_frame=beginning,end_frame=frame));beginning=None
    if beginning is not None:
        windows.append(FrameInterval(start_frame=beginning,end_frame=schedule.duration_frames))
    return tuple(windows)
