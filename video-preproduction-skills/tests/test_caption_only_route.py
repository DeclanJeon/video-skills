"""R-CAPTION-ONLY 라우팅: 완성 영상 + 자막 요청만 이 경로다. 다른 요청을 빨아들이면 안 된다.

2026-12-06 개정: 파일 경로가 없는 완성 영상 참조·"자막만"·단독 자막 요청도 이 경로로 오되,
단독(bare) 요청은 caption_scope 질문 1회를 동반한다(DES-34 §1, 3단계 판정)."""
from __future__ import annotations

from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import genre_profile as gp  # noqa: E402

ROUTE = "R-CAPTION-ONLY"


def route(request_text: str) -> str:
    return gp.route_of(gp.build(request_text))


@pytest.mark.parametrize("text", [
    "완성된 영상 out/final.mp4에 자막만 넣어줘",
    "완성본 clips/cut.mov 에 한국어 자막 얹어서 릴스용으로",
    "이미 만든 영상 out/final.mkv 에 캡션 번인해줘",
    "out/final.mp4 에 자막 넣고, 핫한 주제 짜집기로도 쇼츠 만들어줘",
])
def test_finished_video_with_caption_request_routes_here(text):
    assert route(text) == ROUTE


@pytest.mark.parametrize("text", [
    "유튜브 쇼츠 60초 호러 숏드라마 만들어줘",
    "out/final.mp4 색보정만 해줘",
    "out/final.mp4 에 자막 빼고 색만 만져줘",
])
def test_other_requests_do_not_enter_this_route(text):
    assert route(text) != ROUTE


@pytest.mark.parametrize("text", [
    "자막 넣어줘",                # bare: 파일·완성 영상 참조 없이 자막 작업만
    "out/final 에 자막 얹어줘",     # 확장자 없는 경로는 file 단계가 아니라 bare로 추정
])
def test_bare_caption_requests_route_here_with_question(text):
    g = gp.build(text)
    assert gp.route_of(g) == ROUTE
    assert g["question"] and g["question"]["axis"] == "caption_scope", "bare 요청은 한 번 묻는다"
    assert g["question"]["recommended"] == "caption_only"


def test_caption_only_note_outranks_remix():
    result = gp.build("out/final.mp4 에 자막 넣고, 핫한 주제 짜집기 쇼츠")
    assert "caption_only" in result["notes"]
    assert "remix_shorts" in result["notes"]
    assert gp.route_of(result) == ROUTE


def test_route_contract_points_at_a_real_implemented_document():
    doc, status = gp.ROUTE_CONTRACT[ROUTE]
    assert status == "implemented"
    assert (ROOT / doc).is_file(), doc
