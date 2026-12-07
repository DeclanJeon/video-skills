"""R-LONG-TO-SHORTS 라우팅: 기존 롱폼에서 복수 쇼츠 후보를 뽑는 요청만 이 경로다."""
from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import genre_profile as gp  # noqa: E402

ROUTE = "R-LONG-TO-SHORTS"


def route(request_text: str) -> str:
    return gp.route_of(gp.build(request_text))


def test_longform_highlight_shorts_routes_here():
    assert route("source/lecture.mp4에서 하이라이트 쇼츠 3개 뽑아줘") == ROUTE


def test_podcast_repurpose_routes_here():
    assert route("팟캐스트 원본 input/podcast.mov를 여러 쇼츠로 클리핑해줘") == ROUTE


def test_branded_reference_style_still_uses_branded_route():
    assert route("out/source.mp4를 레퍼런스 스타일의 브랜디드 쇼츠로 재편집해줘") == "R-BRANDED-SHORTS-EDIT"


def test_caption_only_does_not_enter_this_route():
    assert route("out/final.mp4에 자막만 넣어줘") != ROUTE


def test_route_contract_is_registered():
    doc, status = gp.ROUTE_CONTRACT[ROUTE]
    assert status == "implemented"
    assert (ROOT / doc).is_file(), doc
