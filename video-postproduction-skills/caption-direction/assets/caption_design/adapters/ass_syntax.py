"""Shared exact ASS clock/color syntax; no adapter-specific timing curves."""
from __future__ import annotations
from fractions import Fraction
from ..models import CompileRequest, FPS, UnsupportedCapability


def grid_time(frame: int,fps: FPS,units: int=100) -> int:
    point=frame*fps.den*units//fps.num
    if frame and Fraction(point,units)<=Fraction((frame-1)*fps.den,fps.num):
        raise UnsupportedCapability('ass_time_boundary_unrepresentable',str(frame))
    return point


def stamp(frame: int,request: CompileRequest) -> str:
    centiseconds=grid_time(frame,request.plan.analysis.fps)
    return f'{centiseconds//360000}:{centiseconds//6000%60:02}:{centiseconds//100%60:02}.{centiseconds%100:02}'


def bgr(color: str) -> str:
    return f'&H00{color[5:7]}{color[3:5]}{color[1:3]}&'
