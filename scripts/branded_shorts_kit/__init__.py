"""Branded shorts re-editing execution kit (R-BRANDED-SHORTS-EDIT / W11).

Implements quantitative clip forensics, 12-axis reference style component
extraction, Markdown/JSON human curation + style_lock freeze, 540x960 proxy ->
1080x1920 master rendering, delta patching, style regression verification, and
reusable style-pack export/apply (including R-LONG-TO-SHORTS handoff).
"""
from __future__ import annotations

import sys
from typing import NoReturn


def refuse(message: str) -> NoReturn:
    """Print gate refusal message to stderr and exit with code 2."""
    print(message, file=sys.stderr)
    raise SystemExit(2)


AXES_12: tuple[tuple[str, str, str], ...] = (
    ("LY", "layout", "화면 구성"),
    ("TY", "typography", "타이포그래피"),
    ("TM", "text_motion", "텍스트 움직임"),
    ("TR", "transition", "전환"),
    ("CM", "camera_motion", "카메라 움직임"),
    ("CL", "color", "색"),
    ("FR", "framing", "프레이밍"),
    ("RH", "cut_rhythm", "컷 리듬"),
    ("SP", "speech_pace", "말속도와 멈춤"),
    ("BR", "broll_structure", "B-roll 구조"),
    ("GR", "graphics", "그래픽 요소"),
    ("SD", "sound_intro_outro", "사운드와 인트로/엔딩"),
)

AXIS_BY_PREFIX: dict[str, tuple[str, str]] = {
    prefix: (axis, label) for prefix, axis, label in AXES_12
}

VALID_AXES: tuple[str, ...] = tuple(axis for _, axis, _ in AXES_12)
