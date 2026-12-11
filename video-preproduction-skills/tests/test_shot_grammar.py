"""Tests for shot_grammar.py and canonical shot-grammar-matrix.yaml/.csv."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

PRE_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = PRE_ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import shot_grammar  # noqa: E402


def test_validate_matrix_and_csv_sync() -> None:
    res = shot_grammar.validate_matrix(
        shot_grammar.DEFAULT_MATRIX,
        check_csv_path=shot_grammar.DEFAULT_CSV,
    )
    assert res["ok"] is True, res["errors"]
    assert res["rule_count"] == 22
    data = shot_grammar.load_matrix()
    codes = [s["code"] for s in data["shot_types"]]
    assert codes == ["ELS", "LS", "FS", "MFS", "MS", "MCU", "CU", "ECU", "OTS"]
    for r in data["rules"]:
        assert r["body_crop"]
        assert r["ai_prompt_prefix"]


def test_match_query_korean_beats() -> None:
    m1 = shot_grammar.match_query("호통 명령 분노")
    assert m1["matches"][0]["rule_id"] == "SG-01"

    m2 = shot_grammar.match_query("은밀한 속삭임")
    assert m2["matches"][0]["rule_id"] == "SG-02"

    m3 = shot_grammar.match_query("고립된 넓은 공간")
    assert m3["matches"][0]["rule_id"] == "SG-13"

    m4 = shot_grammar.match_query("소품 손 클로즈업 인서트")
    assert m4["matches"][0]["rule_id"] == "SG-17"

    m5 = shot_grammar.match_query("일상 대화 허리 위")
    assert m5["matches"][0]["rule_id"] == "SG-21"

    m6 = shot_grammar.match_query("전신 동작 풀샷 무릎 위")
    assert m6["matches"][0]["rule_id"] == "SG-22"


def test_check_board_flags_sg01_on_ws_shout_and_passes_on_mcu(tmp_path: Path) -> None:
    board_fail = tmp_path / "board_fail.csv"
    with board_fail.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=["cut", "shot_size", "camera_motion", "speakers_onscreen", "action", "dialogue_text", "scene"],
        )
        w.writeheader()
        w.writerow(
            {
                "cut": "S01-C01",
                "shot_size": "WS",
                "camera_motion": "static",
                "speakers_onscreen": "CHR-02",
                "action": "바네사가 호통치며 명령한다",
                "dialogue_text": '{"D001": "On your knees. Now."}',
                "scene": "S01",
            }
        )
    res_fail = shot_grammar.check_board(board_fail)
    assert res_fail["verdict"] == "FAIL"
    assert any(e["code"] == "SG01" and e["cut"] == "S01-C01" for e in res_fail["errors"])

    board_pass = tmp_path / "board_pass.csv"
    with board_pass.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=["cut", "shot_size", "camera_motion", "speakers_onscreen", "action", "dialogue_text", "scene"],
        )
        w.writeheader()
        w.writerow(
            {
                "cut": "S01-C01",
                "shot_size": "MCU",
                "camera_motion": "high-angle OTS push-in",
                "speakers_onscreen": "CHR-02",
                "action": "바네사가 호통치며 명령한다",
                "dialogue_text": '{"D001": "On your knees. Now."}',
                "scene": "S01",
            }
        )
    res_pass = shot_grammar.check_board(board_pass)
    assert res_pass["verdict"] == "PASS"
    assert res_pass["errors"] == []


def test_match_query_natural_language_beats() -> None:
    # 어미 변형: "떨며"는 키워드 "떨림"의 활용형 — 스템 매칭으로 잡아야 한다
    m1 = shot_grammar.match_query("두려움에 떨며 뒤돌아본다")
    assert m1["matches"], "natural-language fear beat must match something"
    assert m1["matches"][0]["rule_id"] == "SG-12"

    # 동의어: 겁/무서움도 SG-12 계열
    m2 = shot_grammar.match_query("무서움에 얼어붙는다")
    assert m2["matches"][0]["rule_id"] in {"SG-12", "SG-11"}

    # 활용형: "걸어 들어온다"는 SG-16(걸어,들어오 키워드)과 매칭돼야 한다
    m3 = shot_grammar.match_query("회장이 걸어 들어오며 모두가 숨죽인다")
    assert m3["matches"][0]["rule_id"] == "SG-16"

    # 사랑하는 연인의 재회 — 로맨스 규칙
    m4 = shot_grammar.match_query("연인이 마주보며 가까워진다")
    assert m4["matches"][0]["rule_id"] == "SG-10"


def test_match_query_confidence_field() -> None:
    strong = shot_grammar.match_query("호통 명령 분노")
    assert strong["matches"][0].get("confidence") == "high"
    # 아무 관련 없는 쿼리는 매칭이 없거나 low confidence여야 한다
    weak = shot_grammar.match_query("점심 메뉴를 고른다")
    if weak["matches"]:
        assert weak["matches"][0].get("confidence") == "low"


def _write_board(path, rows, fieldnames):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in rows:
            w.writerow(r)


def test_check_board_explicit_sg_rule_pin(tmp_path: Path) -> None:
    # sg_rule 핀이 있으면 텍스트 자동매칭 대신 그 규칙으로 검증하고 위반은 error
    board = tmp_path / "b.csv"
    _write_board(
        board,
        [
            {
                "cut": "S01-C01",
                "shot_size": "ELS",
                "camera_motion": "static",
                "speakers_onscreen": "",
                "action": "인물이 멀리 서 있다",
                "dialogue_text": "",
                "scene": "S01",
                "emotion_tag": "공포",
                "sg_rule": "SG-12",
            }
        ],
        ["cut", "shot_size", "camera_motion", "speakers_onscreen", "action", "dialogue_text", "scene", "emotion_tag", "sg_rule"],
    )
    res = shot_grammar.check_board(board)
    assert any(e["code"] == "SG01" and e.get("pinned") for e in res["errors"]), res["errors"]

    # 같은 규칙을 지키면 무오류
    board2 = tmp_path / "b2.csv"
    _write_board(
        board2,
        [
            {
                "cut": "S01-C01",
                "shot_size": "MCU",
                "camera_motion": "slow push-in",
                "speakers_onscreen": "",
                "action": "인물이 떨고 있다",
                "dialogue_text": "",
                "scene": "S01",
                "emotion_tag": "공포",
                "sg_rule": "SG-12",
            }
        ],
        ["cut", "shot_size", "camera_motion", "speakers_onscreen", "action", "dialogue_text", "scene", "emotion_tag", "sg_rule"],
    )
    res2 = shot_grammar.check_board(board2)
    assert not any(e.get("pinned") for e in res2["errors"])

    # 알 수 없는 sg_rule 핀은 error
    board3 = tmp_path / "b3.csv"
    _write_board(
        board3,
        [
            {
                "cut": "S01-C01",
                "shot_size": "MCU",
                "camera_motion": "static",
                "speakers_onscreen": "",
                "action": "",
                "dialogue_text": "",
                "scene": "S01",
                "emotion_tag": "",
                "sg_rule": "SG-99",
            }
        ],
        ["cut", "shot_size", "camera_motion", "speakers_onscreen", "action", "dialogue_text", "scene", "emotion_tag", "sg_rule"],
    )
    res3 = shot_grammar.check_board(board3)
    assert any("SG-99" in e["message"] for e in res3["errors"])


def test_check_board_emotion_tag_joins_match_corpus(tmp_path: Path) -> None:
    # emotion_tag만으로도 비트가 매칭돼야 한다(행동·대사 텍스트가 빈약해도)
    board = tmp_path / "b.csv"
    _write_board(
        board,
        [
            {
                "cut": "S01-C01",
                "shot_size": "WS",
                "camera_motion": "static",
                "speakers_onscreen": "CHR-01",
                "action": "그가 말한다",
                "dialogue_text": "",
                "scene": "S01",
                "emotion_tag": "호통 분노",
            }
        ],
        ["cut", "shot_size", "camera_motion", "speakers_onscreen", "action", "dialogue_text", "scene", "emotion_tag"],
    )
    res = shot_grammar.check_board(board)
    assert any(e["rule_id"] == "SG-01" for e in res["errors"] + res["warnings"]), res
