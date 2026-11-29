"""Immutable serialized motion meaning, with property-specific value types."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Annotated, Generic, Literal, TypeVar
from typing_extensions import Self
from pydantic import Field, model_validator
from .values import Model, InputError, NewRecipeId, FrameInterval, Bounds
from .events import ProtectedSpan
from .motion_options import WipeDirection

class TimedKey(Model):
    frame: int=Field(ge=0,le=8999,strict=True)

class UnitKey(TimedKey):
    value: float=Field(ge=0,le=1,strict=True)

class ScaleKey(TimedKey):
    value: float=Field(gt=0,le=2,strict=True)

class BlurKey(TimedKey):
    value: float=Field(ge=0,le=.08,strict=True)

class PointKey(TimedKey):
    dx_em: float=Field(ge=-.5,le=.5,strict=True)
    dy_em: float=Field(ge=-.5,le=.5,strict=True)

class RangeKey(TimedKey):
    ranges: tuple[ProtectedSpan,...]=()

K=TypeVar('K',bound=TimedKey)
class KeyTrack(Model,Generic[K]):
    keys: tuple[K,...]=Field(min_length=1,max_length=9000)
    @model_validator(mode='after')
    def ordered(self) -> Self:
        if self.keys[0].frame!=0 or any(a.frame>=b.frame for a,b in zip(self.keys,self.keys[1:])):
            raise InputError('motion_key_order')
        return self

class OpacityTrack(KeyTrack[UnitKey]):
    kind: Literal['opacity']='opacity'
    target: Literal['group']='group'
    interpolation: Literal['linear','hold']='linear'

class TranslationTrack(KeyTrack[PointKey]):
    kind: Literal['translation']='translation'
    target: Literal['group']='group'
    interpolation: Literal['linear','hold']='linear'

class ScaleTrack(KeyTrack[ScaleKey]):
    kind: Literal['scale']='scale'
    target: Literal['group']='group'
    interpolation: Literal['linear','hold']='linear'

class ClipTrack(KeyTrack[UnitKey]):
    kind: Literal['clip']='clip'
    target: Literal['group']='group'
    direction: WipeDirection='left_to_right'
    interpolation: Literal['linear','hold']='linear'

class BlurTrack(KeyTrack[BlurKey]):
    kind: Literal['blur']='blur'
    target: Literal['body']='body'
    interpolation: Literal['linear','hold']='linear'

class AccentTrack(KeyTrack[RangeKey]):
    kind: Literal['accent']='accent'
    target: Literal['body']='body'
    interpolation: Literal['hold']='hold'

class UnderlineTrack(KeyTrack[UnitKey]):
    kind: Literal['underline']='underline'
    target: Literal['decoration']='decoration'
    gap_em: float=Field(ge=0,le=.25)
    thickness_em: float=Field(gt=0,le=.08)
    interpolation: Literal['linear','hold']='linear'

MotionTrack=Annotated[OpacityTrack|TranslationTrack|ScaleTrack|ClipTrack|BlurTrack|AccentTrack|UnderlineTrack,Field(discriminator='kind')]

class PhaseWindow(FrameInterval):
    phase: Literal['entrance','emphasis','hold','exit']

class MotionSchedule(Model):
    format_version: Literal['1']='1'
    recipe: NewRecipeId
    duration_frames: int=Field(ge=1,le=9000,strict=True)
    tracks: tuple[MotionTrack,...]=Field(min_length=1,max_length=7)
    phases: tuple[PhaseWindow,...]=Field(min_length=1,max_length=4)
    reasons: tuple[str,...]=()
    @model_validator(mode='after')
    def bounded(self) -> Self:
        if len({track.kind for track in self.tracks})!=len(self.tracks):
            raise InputError('duplicate_motion_track')
        if any(track.keys[-1].frame>=self.duration_frames for track in self.tracks):
            raise InputError('motion_key_outside')
        if self.phases[0].start_frame!=0 or self.phases[-1].end_frame!=self.duration_frames or any(a.end_frame!=b.start_frame for a,b in zip(self.phases,self.phases[1:])):
            raise InputError('motion_phase_coverage')
        return self

class MotionPlan(Model):
    schedule: MotionSchedule
    body: Bounds
    backing: Bounds | None=None
    underline: Bounds | None=None
    animated_bounds: Bounds
    readable: tuple[FrameInterval,...]

@dataclass(frozen=True,slots=True)
class MotionFrame:
    opacity: float=1
    dx_em: float=0
    dy_em: float=0
    scale: float=1
    clip_fraction: float=1
    clip_direction: WipeDirection='left_to_right'
    blur_em: float=0
    active_ranges: tuple[ProtectedSpan,...]=()
    underline_fraction: float=0
