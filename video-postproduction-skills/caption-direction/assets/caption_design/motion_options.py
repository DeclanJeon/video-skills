"""Finite recipe-specific options, not a caller animation DSL."""
from __future__ import annotations
from typing import Annotated, Literal
from pydantic import Field
from .values import Model

SlideDirection=Literal['up','down','left','right']
WipeDirection=Literal['left_to_right','right_to_left','top_to_bottom','bottom_to_top']
Frames=Annotated[int,Field(ge=0,le=9000,strict=True)]

class FadeOptions(Model):
    recipe: Literal['fade']='fade'
    entrance_frames: Frames | None=None
    exit_frames: Frames | None=None

class SlideOptions(Model):
    recipe: Literal['slide']='slide'
    direction: SlideDirection='up'
    distance_em: float=Field(default=.25,gt=0,le=.5,strict=True)
    entrance_frames: Frames | None=None
    exit_frames: Frames | None=None

class WipeOptions(Model):
    recipe: Literal['wipe_reveal']='wipe_reveal'
    direction: WipeDirection='left_to_right'
    entrance_frames: Frames | None=None

class BounceOptions(Model):
    recipe: Literal['bounce']='bounce'
    initial_scale: float | None=Field(default=None,ge=.9,le=1,strict=True)
    peak_scale: float | None=Field(default=None,ge=1,le=1.15,strict=True)
    entrance_frames: Frames | None=None
    settle_frames: Frames | None=None

class ShakeOptions(Model):
    recipe: Literal['shake']='shake'
    amplitude_em: float=Field(default=.04,gt=0,le=.08,strict=True)
    cycles: int | None=Field(default=None,ge=1,le=3,strict=True)
    shake_frames: Frames | None=None

class KaraokeOptions(Model):
    recipe: Literal['karaoke_highlight']='karaoke_highlight'

class UnderlineOptions(Model):
    recipe: Literal['underline_sweep']='underline_sweep'
    gap_em: float=Field(default=.06,ge=0,le=.25,strict=True)
    thickness_em: float=Field(default=.035,gt=0,le=.08,strict=True)
    entrance_frames: Frames | None=None

class BlurOptions(Model):
    recipe: Literal['blur_focus']='blur_focus'
    amount_em: float=Field(default=.04,gt=0,le=.08,strict=True)
    entrance_frames: Frames | None=None

MotionOptions=Annotated[FadeOptions|SlideOptions|WipeOptions|BounceOptions|ShakeOptions|KaraokeOptions|UnderlineOptions|BlurOptions,Field(discriminator='recipe')]
