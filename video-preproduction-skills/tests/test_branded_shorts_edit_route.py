"""R-BRANDED-SHORTS-EDIT 라우팅: 기존 클립의 브랜디드 쇼츠 재편집만 이 경로다."""
from __future__ import annotations

from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import genre_profile as gp  # noqa: E402

ROUTE = "R-BRANDED-SHORTS-EDIT"


def route(request_text: str) -> str:
    return gp.route_of(gp.build(request_text))


@pytest.mark.parametrize("text", [
    "out/source.mp4를 브랜딩된 쇼츠로 편집해줘",
    "이 인터뷰 클립 clips/interview.mov를 레퍼런스 스타일로 브랜디드 쇼츠로 만들어줘",
    "강의 영상 lecture/talk.mp4를 브랜드 스타일 쇼츠로 재편집해줘",
    "이 인터뷰 클립을 레퍼런스 스타일로 브랜디드 쇼츠로 만들어줘",
])
def test_existing_clip_branded_shorts_edit_routes_here(text):
    assert route(text) == ROUTE


def test_branded_edit_outranks_caption_only():
    result = gp.build("out/source.mp4를 브랜딩된 쇼츠로 편집하고 자막도 넣어줘")
    assert "branded_shorts_edit" in result["notes"]
    assert "caption_only" in result["notes"]
    assert gp.route_of(result) == ROUTE


@pytest.mark.parametrize("text", [
    "out/final.mp4에 자막만 넣어줘",
    "브랜디드 쇼츠 만들어줘",
    "out/final.mp4 색보정만 해줘",
    "토킹헤드 인터뷰 쇼츠를 처음부터 만들어줘",
])
def test_other_requests_do_not_enter_this_route(text):
    assert route(text) != ROUTE


def test_route_contract_points_at_a_real_implemented_document():
    doc, status = gp.ROUTE_CONTRACT[ROUTE]
    assert status == "implemented"
    assert (ROOT / doc).is_file(), doc


def test_emphasis_includes_editing_departments():
    result = gp.build("out/source.mp4를 브랜딩된 쇼츠로 편집해줘")
    assert "film-editor" in result["emphasis"]
    assert "sound-designer" in result["emphasis"]
    assert "color-finisher" in result["emphasis"]
    assert "colorist" not in result["emphasis"]
