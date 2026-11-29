"""Observed EffectCraft command payloads, composed without scripts/eval."""
from __future__ import annotations
from dataclasses import dataclass
from pydantic import JsonValue
from ..models import Model, Bounds, FontRef
from ..typography import LayoutRequest,layout_phrase
from ..text_layout import prepare_text

class NativeCommand(Model):
    command: str
    params: dict[str,JsonValue]

@dataclass(frozen=True,slots=True)
class Label:
    name: str
    text: str
    box: Bounds
    font: FontRef
    size: int
    fill: str
    start: float
    end: float
    lines: tuple[str,...] = ()
    outline: str | None = None
    stroke_width: int = 0

@dataclass(frozen=True,slots=True)
class Rectangle:
    name: str
    box: Bounds
    fill: str
    start: float
    end: float

def timing(name: str, start: float, end: float) -> NativeCommand:
    return NativeCommand(command="layer.timing",params={"layers":[name],"in":start,"out":end})

def label_text(spec: Label) -> str:
    lines=spec.lines or layout_phrase(LayoutRequest(text=spec.text,font=spec.font,region=spec.box,font_px=spec.size,max_lines=4,max_scale=1)).lines
    return prepare_text(spec.text,lines).text

def label(spec: Label) -> list[NativeCommand]:
    b=spec.box
    return [NativeCommand(command="layer.newText",params={"name":spec.name,"text":label_text(spec),
        "font":spec.font.family,"style":spec.font.style,"size":spec.size,"fill":spec.fill,
        "justify":"center","box":[b.x,b.y,b.width,b.height],"leading":spec.size*1.25,
        "stroke":spec.outline or "#000000","applyStroke":spec.outline is not None and spec.stroke_width>0,
        "strokeWidth":spec.stroke_width,"applyFill":True,"strokeOverFill":False}),
        timing(spec.name,spec.start,spec.end)]

def rectangle(spec: Rectangle) -> list[NativeCommand]:
    b=spec.box
    return [NativeCommand(command="layer.newShape",params={"kind":"rect","name":spec.name,
        "position":[b.x+b.width/2,b.y+b.height/2],"size":[b.width,b.height],"fill":spec.fill}),
        timing(spec.name,spec.start,spec.end)]

def key(name: str, path: str, pair: tuple[float,JsonValue]) -> NativeCommand:
    return NativeCommand(command="prop.addKey",params={"layer":name,"path":path,"time":pair[0],"value":pair[1],"timeBase":"comp"})

def prop(name: str, path: str, value: JsonValue) -> NativeCommand:
    return NativeCommand(command="prop.set",params={"layer":name,"path":path,"value":value})

def bounds_tuple(box: Bounds) -> list[float]:
    return [box.x,box.y,box.width,box.height]
