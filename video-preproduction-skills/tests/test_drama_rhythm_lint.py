"""Unit tests for DES-31 drama_rhythm_lint.py."""
from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import drama_rhythm_lint as lint  # noqa: E402


def _make_row(
    cut: str,
    t0: float,
    t1: float,
    *,
    dialogue: str = "D001",
    speakers: str = "CHR-01@v1",
    offscreen: str = "none",
    rel: str = "angle_change",
    src: str = "prev_tail",
    shot_size: str = "MCU",
    camera_motion: str = "moving",
    transition_in: str = "hardcut",
) -> dict[str, str]:
    return {
        "cut": cut,
        "t_start": str(t0),
        "t_end": str(t1),
        "dialogue": dialogue,
        "speakers_onscreen": speakers,
        "speakers_offscreen": offscreen,
        "join_relation": rel,
        "start_source": src,
        "shot_size": shot_size,
        "camera_motion": camera_motion,
        "transition_in": transition_in,
    }


def test_pass_fast_srs_drama_board() -> None:
    rows = [
        _make_row("S01-C01", 0.0, 2.0, dialogue="none", speakers="none", rel="", src="panel", shot_size="WS"),
        _make_row("S01-C02", 2.0, 4.2, dialogue="D001", speakers="CHR-01@v1", rel="angle_change", src="prev_tail", shot_size="MCU", transition_in="L-cut"),
        _make_row("S01-C03", 4.2, 5.6, dialogue="none", speakers="CHR-02@v1", rel="reaction", src="prev_ref", shot_size="CU"),
        _make_row("S01-C04", 5.6, 8.8, dialogue="D002", speakers="CHR-02@v1", rel="angle_change", src="prev_tail", shot_size="MCU"),
        _make_row("S01-C05", 8.8, 10.3, dialogue="none", speakers="none", rel="spatial_move", src="prev_ref", shot_size="ECU"),
        _make_row("S01-C06", 10.3, 14.5, dialogue="D003", speakers="CHR-01@v1", rel="reaction", src="prev_tail", shot_size="CU"),
    ]
    report = lint.lint_board(rows, profile_name="short_drama", strict_jl=True)
    assert report["verdict"] == "PASS", report["errors"]
    assert report["metrics"]["asl_s"] <= 3.2
    assert report["metrics"]["short_cut_ratio"] >= 0.35


def test_fail_slow_multi_speaker_static_jl_and_panel_bypasses() -> None:
    rows = [
        _make_row("S01-C01", 0.0, 6.5, dialogue="D001;D002", speakers="CHR-01@v1", offscreen="CHR-02@v1", rel="reaction", src="panel", shot_size="WS", camera_motion="static"),
        _make_row("S01-C02", 6.5, 13.0, dialogue="D003;D004", speakers="CHR-01@v1;CHR-02@v1", rel="continuous_action", src="panel", shot_size="WS", camera_motion="static"),
        _make_row("S01-C03", 13.0, 19.0, dialogue="none", speakers="none", rel="angle_change", src="panel", shot_size="WS", camera_motion="static"),
        _make_row("S01-C04", 19.0, 25.0, dialogue="D005", speakers="CHR-01@v1", rel="reaction", src="panel", shot_size="WS", camera_motion="static"),
    ]
    report = lint.lint_board(rows, profile_name="short_drama", strict_jl=True)
    assert report["verdict"] == "FAIL"
    codes = {e["code"] for e in report["errors"]}
    assert {"DR01", "DR02", "DR03", "DR04", "DR05", "DR06", "DR07", "DR08", "DR09"}.issubset(codes)


def test_multiline_korean_cnt_parser(tmp_path: Path) -> None:
    cnt = tmp_path / "CNT.md"
    cnt.write_text(
        "### S01-C01 · 0.0-2.0s\n- performance: test\n- camera (`CAM-01`): 28mm 와이드 깊이 샷, 핸드헬드\n"
        "### S01-C02 · 2.0-4.0s\n- camera (`CAM-02`): 85mm 클로즈업, 미세 푸시인\n"
        "### S01-C03 · 4.0-5.5s\n- camera (`CAM-04`): 85mm 매크로 인서트, 고정\n",
        encoding="utf-8",
    )
    scales, motions = lint.extract_camera_metadata(cnt)
    assert scales == {"S01-C01": "WS", "S01-C02": "CU", "S01-C03": "ECU"}
    assert motions == {"S01-C01": "moving", "S01-C02": "moving", "S01-C03": "static"}


def test_pov_mastery_profile_passes_face_free_hands_board():
    rows = [
        {"cut": "S01-C01", "t_start": "0.0", "t_end": "3.0", "shot_size": "CU", "camera_motion": "handheld",
         "dialogue": "none", "speakers_onscreen": "none", "speakers_offscreen": "none", "join_relation": "new_scene", "start_source": "panel"},
        {"cut": "S01-C02", "t_start": "3.0", "t_end": "9.8", "shot_size": "ECU", "camera_motion": "push-in",
         "dialogue": "none", "speakers_onscreen": "none", "speakers_offscreen": "none", "join_relation": "continuous_action", "start_source": "prev_tail"},
        {"cut": "S01-C03", "t_start": "9.8", "t_end": "13.3", "shot_size": "CU", "camera_motion": "tilt",
         "dialogue": "none", "speakers_onscreen": "none", "speakers_offscreen": "none", "join_relation": "continuous_action", "start_source": "prev_tail"},
        {"cut": "S01-C04", "t_start": "13.3", "t_end": "19.8", "shot_size": "MS", "camera_motion": "handheld",
         "dialogue": "none", "speakers_onscreen": "none", "speakers_offscreen": "none", "join_relation": "continuous_action", "start_source": "prev_tail"},
    ]
    res = lint.lint_board(rows, profile_name="pov_mastery")
    assert res["verdict"] == "PASS", res


def test_pov_mastery_profile_fails_overcut_and_wide_heavy():
    rows = [
        {"cut": "S01-C01", "t_start": "0.0", "t_end": "2.0", "shot_size": "WS", "camera_motion": "handheld",
         "dialogue": "none", "speakers_onscreen": "none", "speakers_offscreen": "none"},
        {"cut": "S01-C02", "t_start": "2.0", "t_end": "4.0", "shot_size": "WS", "camera_motion": "pan",
         "dialogue": "none", "speakers_onscreen": "none", "speakers_offscreen": "none"},
        {"cut": "S01-C03", "t_start": "4.0", "t_end": "6.0", "shot_size": "CU", "camera_motion": "tilt",
         "dialogue": "none", "speakers_onscreen": "none", "speakers_offscreen": "none"},
        {"cut": "S01-C04", "t_start": "6.0", "t_end": "8.0", "shot_size": "CU", "camera_motion": "push-in",
         "dialogue": "none", "speakers_onscreen": "none", "speakers_offscreen": "none"},
    ]
    res = lint.lint_board(rows, profile_name="pov_mastery")
    assert res["verdict"] == "FAIL"
    codes = {e["code"] for e in res["errors"]}
    assert {"DR01", "DR06"} <= codes


def test_historical_storybook_profile_passes_and_fails():
    ok_rows = [
        {"cut": "S01-C01", "t_start": "0.0", "t_end": "5.0", "shot_size": "WS", "camera_motion": "push-in",
         "dialogue": "D001", "speakers_onscreen": "none", "speakers_offscreen": "NAR", "join_relation": "new_scene", "start_source": "panel"},
        {"cut": "S01-C02", "t_start": "5.0", "t_end": "7.2", "shot_size": "MCU", "camera_motion": "push-in",
         "dialogue": "D002", "speakers_onscreen": "none", "speakers_offscreen": "NAR", "join_relation": "continuous_action", "start_source": "prev_tail"},
        {"cut": "S01-C03", "t_start": "7.2", "t_end": "12.0", "shot_size": "WS", "camera_motion": "pan",
         "dialogue": "D003", "speakers_onscreen": "none", "speakers_offscreen": "NAR", "join_relation": "continuous_action", "start_source": "prev_tail"},
        {"cut": "S01-C04", "t_start": "12.0", "t_end": "15.0", "shot_size": "ECU", "camera_motion": "push-in",
         "dialogue": "D004", "speakers_onscreen": "none", "speakers_offscreen": "NAR", "join_relation": "continuous_action", "start_source": "prev_tail"},
    ]
    res_ok = lint.lint_board(ok_rows, profile_name="historical_storybook")
    assert res_ok["verdict"] == "PASS", res_ok

    bad_rows = [
        {"cut": "S01-C01", "t_start": "0.0", "t_end": "4.0", "shot_size": "WS", "camera_motion": "pan",
         "dialogue": "D001", "speakers_onscreen": "none", "speakers_offscreen": "NAR", "join_relation": "continuous_action", "start_source": "panel"},
        {"cut": "S01-C02", "t_start": "4.0", "t_end": "8.0", "shot_size": "WS", "camera_motion": "pan",
         "dialogue": "D002", "speakers_onscreen": "none", "speakers_offscreen": "NAR", "join_relation": "continuous_action", "start_source": "panel"},
        {"cut": "S01-C03", "t_start": "8.0", "t_end": "12.0", "shot_size": "WS", "camera_motion": "pan",
         "dialogue": "D003", "speakers_onscreen": "none", "speakers_offscreen": "NAR", "join_relation": "continuous_action", "start_source": "panel"},
        {"cut": "S01-C04", "t_start": "12.0", "t_end": "16.0", "shot_size": "MCU", "camera_motion": "pan",
         "dialogue": "D004", "speakers_onscreen": "none", "speakers_offscreen": "NAR", "join_relation": "continuous_action", "start_source": "prev_tail"},
    ]
    res_bad = lint.lint_board(bad_rows, profile_name="historical_storybook")
    assert res_bad["verdict"] == "FAIL"
    assert {"DR06", "DR07"} <= {e["code"] for e in res_bad["errors"]}


def test_dr10_onscreen_dialogue_requires_speaker_closeup_or_ots() -> None:
    bad_rows = [
        _make_row("S01-C01", 0.0, 2.5, dialogue="D001", speakers="CHR-01@v1", rel="new_scene", src="panel", shot_size="WS", transition_in="L-cut"),
        _make_row("S01-C02", 2.5, 4.5, dialogue="none", speakers="CHR-02@v1", rel="reaction", src="prev_ref", shot_size="CU"),
        _make_row("S01-C03", 4.5, 6.7, dialogue="D002", speakers="CHR-02@v1", rel="angle_change", src="prev_tail", shot_size="MCU"),
        _make_row("S01-C04", 6.7, 8.2, dialogue="none", speakers="none", rel="spatial_move", src="prev_ref", shot_size="ECU"),
    ]
    res_bad = lint.lint_board(bad_rows, profile_name="short_drama")
    assert res_bad["verdict"] == "FAIL"
    dr10 = [e for e in res_bad["errors"] if e["code"] == "DR10"]
    assert len(dr10) == 1 and dr10[0]["target"] == "S01-C01"

    ok_rows = [dict(r) for r in bad_rows]
    ok_rows[0]["shot_size"] = "MCU"
    res_ok = lint.lint_board(ok_rows, profile_name="short_drama")
    assert not [e for e in res_ok["errors"] if e["code"] == "DR10"]
