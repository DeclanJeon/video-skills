"""Native whitespace, font identity, semantic and animation bounds."""
from __future__ import annotations
from pathlib import Path
import pytest
from PIL import ImageFont
from caption_design.models import Bounds, ChannelProfile, FontResolutionError, LayoutConflict, ProtectedSpan
from caption_design.typography import FontRequest, LayoutRequest, resolve_font, layout_phrase

from _font_helper import TEST_FONT as FONT

def font_ref():
    return resolve_font(FontRequest(path=FONT,license_ref="SIL-OFL; references/폰트선택.md"))

def test_exact_font_identity_and_missing_font(tmp_path):
    ref = font_ref()
    pillow = ImageFont.truetype(str(FONT), 20)
    assert ref.family == pillow.getname()[0] and ref.style == pillow.getname()[1]
    assert len(ref.sha256) == 64
    with pytest.raises(FontResolutionError):
        resolve_font(FontRequest(path=tmp_path/"absent.ttf",license_ref="none"))

def test_native_space_and_mixed_text():
    text = "포켓몬 등에 AI 3D 42"
    layout = layout_phrase(LayoutRequest(text=text,font=font_ref(),region=Bounds(x=0,y=0,width=1800,height=300),font_px=90))
    font = ImageFont.truetype(str(FONT),90)
    assert layout.text == text and layout.lines == (text,)
    assert abs(layout.line_widths[0]-font.getlength(text)) < .01
    assert layout.line_widths[0] < sum(font.getlength(w) for w in text.split())+32*4

def test_unfit_protected_negation_is_conflict():
    text="절대로 단정하면 안 돼요"
    with pytest.raises(LayoutConflict):
        layout_phrase(LayoutRequest(text=text,font=font_ref(),protected=(ProtectedSpan(start=0,end=len(text)),),region=Bounds(x=0,y=0,width=180,height=400),font_px=90))

def test_animated_bounds_stay_inside_region():
    region=Bounds(x=90,y=1240,width=900,height=280)
    layout=layout_phrase(LayoutRequest(text="여행하고 싶나요",font=font_ref(),region=region,font_px=90,max_scale=1.15))
    assert region.contains(layout.animated_bounds)
    assert layout.animated_bounds.width > layout.bounds.width
    assert layout.lines == ("여행하고 싶나요",)

def test_unknown_glyph_and_wrong_family_are_not_silent():
    with pytest.raises(FontResolutionError):
        resolve_font(FontRequest(path=FONT,license_ref="OFL",family="Unrelated Font"))
    with pytest.raises(FontResolutionError):
        layout_phrase(LayoutRequest(text="hello \U0010ffff",font=font_ref(),region=Bounds(x=0,y=0,width=900,height=300)))

def test_multiline_preserves_protected_phrase():
    text="이 영상만 보고 단정하면 안 돼요"
    layout=layout_phrase(LayoutRequest(text=text,font=font_ref(),protected=(ProtectedSpan(start=9,end=len(text)),),region=Bounds(x=0,y=0,width=900,height=500),max_lines=3))
    assert " ".join(layout.lines) == text
    assert any("단정하면 안 돼요" in line for line in layout.lines)
