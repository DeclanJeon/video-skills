"""Exact installed fonts and phrase shaping with ordinary whitespace."""
from __future__ import annotations
import math
import re
import subprocess
from pathlib import Path
from typing_extensions import Self
from PIL import ImageFont
from pydantic import Field, model_validator
from .models import (Bounds, FontRef, FontResolutionError, LayoutConflict, Model,
                     PhraseLayout, ProtectedSpan, file_hash)

class FontRequest(Model):
    path: Path
    license_ref: str = Field(min_length=1)
    family: str | None = None
    style: str | None = None

class LayoutRequest(Model):
    text: str = Field(min_length=1)
    font: FontRef
    region: Bounds
    font_px: int = Field(default=90,ge=12,le=400)
    max_lines: int = Field(default=2,ge=1,le=4)
    max_scale: float = Field(default=1.06,ge=1,le=2)
    protected: tuple[ProtectedSpan,...] = ()
    @model_validator(mode="after")
    def spans_fit(self) -> Self:
        if any(s.end > len(self.text) for s in self.protected):
            raise LayoutConflict("span_outside_text")
        return self

def resolve_font(request: FontRequest) -> FontRef:
    """Resolve a concrete file; fontconfig supplies its actual supported charset."""
    path = request.path.resolve()
    if not path.is_file():
        raise FontResolutionError("font_missing",str(path))
    try:
        font = ImageFont.truetype(str(path),90,layout_engine=ImageFont.Layout.RAQM)
        family,style = font.getname()
        coverage = subprocess.run(["fc-query","--format","%{charset}",str(path)],capture_output=True,text=True,check=True,timeout=10).stdout.strip()
    except (OSError,subprocess.SubprocessError) as exc:
        raise FontResolutionError("font_unreadable",str(exc)) from exc
    if not family or not style or not coverage or (request.family and request.family != family) or (request.style and request.style != style):
        raise FontResolutionError("font_identity_or_coverage",str(path))
    return FontRef(path=path,sha256=file_hash(path),family=family,style=style,
                   coverage=coverage,license_ref=request.license_ref)

def check_glyphs(text: str, font: FontRef) -> None:
    """Refuse missing glyphs rather than treating a fallback as the chosen font."""
    ranges: list[tuple[int,int]]=[]
    for item in font.coverage.split():
        ends=item.split("-")
        ranges.append((int(ends[0],16),int(ends[-1],16)))
    missing=[c for c in text if not c.isspace() and not any(a<=ord(c)<=b for a,b in ranges)]
    if missing:
        raise FontResolutionError("glyph_missing",repr(missing))

def fitting_rectangle(request: LayoutRequest) -> Bounds:
    """Largest rectangle centred in the region that the real phrase can occupy at max_scale.

    size_phrase measures the phrase itself, so callers that must reserve motion room do not
    have to guess the line count or re-subtract the stroke that layout_phrase already removes.
    """
    measured = layout_phrase(request.model_copy(update={'max_scale': 1.0}))
    # The rectangle is an inset region, so it must be the room the scaled phrase needs,
    # not the phrase size; content equal to the rectangle would leave no slack for motion.
    width = min(request.region.width, request.region.width / request.max_scale)
    # The rectangle is only an inset: it must be the *room* a phrase scaled by max_scale needs.
    # Line metrics round up per line and the stroke adds a flat margin, so an exact need() fit
    # was 4px short and rejected a three-line phrase.
    exact_need = request.max_lines * math.ceil(request.font_px * 1.25) + 2 * round(request.font_px * 0.09)
    height = min(request.region.height, max(measured.bounds.height, exact_need))
    cx = request.region.x + request.region.width / 2
    cy = request.region.y + request.region.height / 2
    return Bounds(x=cx - width / 2, y=cy - height / 2, width=width, height=height)


def layout_phrase(request: LayoutRequest) -> PhraseLayout:
    """Greedy native-width wrapping; protected spans are indivisible atoms."""
    if not request.font.path.is_file() or file_hash(request.font.path) != request.font.sha256:
        raise FontResolutionError("font_changed",str(request.font.path))
    check_glyphs(request.text,request.font)
    font=ImageFont.truetype(str(request.font.path),request.font_px,layout_engine=ImageFont.Layout.RAQM)
    if font.getname()!=(request.font.family,request.font.style):
        raise FontResolutionError("font_identity_changed",str(request.font.path))
    stroke=round(request.font_px*.09)
    available=request.region.width/request.max_scale-2*stroke
    # Break only at whitespace outside a protected range; never position words independently.
    breaks=[m.end() for m in re.finditer(r" +",request.text)
            if not any(s.start<m.end() and m.start()<s.end for s in request.protected)]
    chunks: list[str]=[]
    start=0
    for end in (*breaks,len(request.text)):
        if end>start:
            chunks.append(request.text[start:end]);start=end
    lines: list[str]=[]
    current=""
    for chunk in chunks:
        candidate=current+chunk
        if font.getlength(candidate.rstrip()) <= available:
            current=candidate
        else:
            if current.strip():
                lines.append(current.rstrip())
            current=chunk.lstrip()
            if font.getlength(current.rstrip())>available:
                raise LayoutConflict("protected_or_word_too_wide",current)
    if current.strip():
        lines.append(current.rstrip())
    line_height=request.font_px*1.25
    width=max((font.getlength(line) for line in lines),default=0)+2*stroke
    height=line_height*len(lines)+2*stroke
    if not lines or len(lines)>request.max_lines or height*request.max_scale>request.region.height:
        raise LayoutConflict("phrase_does_not_fit",request.text)
    center_x=request.region.x+request.region.width/2
    center_y=request.region.y+request.region.height/2
    bounds=Bounds(x=center_x-width/2,y=center_y-height/2,width=width,height=height)
    aw,ah=width*request.max_scale,height*request.max_scale
    animated=Bounds(x=center_x-aw/2,y=center_y-ah/2,width=aw,height=ah)
    return PhraseLayout(text=request.text,lines=tuple(lines),bounds=bounds,animated_bounds=animated,
                        font_px=request.font_px,line_height=line_height,
                        line_widths=tuple(font.getlength(line) for line in lines))
