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
