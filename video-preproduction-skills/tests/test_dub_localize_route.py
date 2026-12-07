"""R-DUB-LOCALIZE 라우팅: 권리 확인된 영상의 번역·더빙 요청."""
from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import genre_profile as gp  # noqa: E402

ROUTE = "R-DUB-LOCALIZE"


def route(text: str) -> str:
    return gp.route_of(gp.build(text))


def test_dubbing_request_routes_here():
    assert route("input/interview.mp4를 영어로 더빙해줘") == ROUTE


def test_voice_localization_request_routes_here():
    assert route("이 강의 영상 lecture.mp4를 일본어 음성으로 로컬라이즈해줘") == ROUTE


def test_caption_only_stays_caption_route():
    assert route("input/interview.mp4에 영어 자막만 넣어줘") != ROUTE


def test_contract_document_exists():
    doc, status = gp.ROUTE_CONTRACT[ROUTE]
    assert status == "implemented"
    assert (ROOT / doc).is_file()
