"""Integration tests for the 4-layer composable genre directing system (2026-12-07)."""
from __future__ import annotations

import csv
import subprocess
import sys
from pathlib import Path

import pytest

PRE_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = PRE_ROOT.parent
sys.path.insert(0, str(PRE_ROOT / "scripts"))
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import catalog_menu as cm  # noqa: E402
import catalog_sync as cs  # noqa: E402
import drama_rhythm_lint as drl  # noqa: E402
import gdk_build as gb  # noqa: E402
import gdk_query as gq  # noqa: E402
import genre_dir as gd  # noqa: E402
import genre_profile as gp  # noqa: E402


def test_catalog_sync_matches_xlsx():
    assert cs.main(["--check"]) == 0
    data = cm.load_catalog()
    assert data["counts"] == {"categories": 11, "items": 139, "styles": 28, "devices": 24}


def test_catalog_menu_match_and_lookup():
    data = cm.load_catalog()
    hits = cm.match_items(data, "스테인드글라스 신화", top=3)
    assert hits and hits[0]["id"] == "C02-06"
    hits_fooh = cm.match_items(data, "FOOH 가짜 옥외광고", top=3)
    assert hits_fooh and hits_fooh[0]["id"] == "C07-01"


def test_gdk_validates_all_134_cards_cleanly():
    cards = gb.load_cards()
    errs = gb.validate(cards)
    assert errs == [], errs
    assert len(cards) >= 134


@pytest.mark.parametrize(
    "req,expected_facets",
    [
        ("설화 그림동화 스테인드글라스 지연 제목 공개 60초 쇼츠",
         {"subgenre:folklore_storybook", "visual_aesthetic:stained_glass", "device:delayed_reveal"}),
        ("아날로그 호러 vhs 화질 cctv 화면 60초 쇼츠",
         {"subgenre:analog_horror", "visual_aesthetic:analog_vhs_crt", "device:found_cctv"}),
        ("fooh 가짜 옥외광고 원테이크 15초 릴스",
         {"content_kind:fooh_viral_cgi", "device:one_take"}),
        ("수면 역사 심리스 루프 30분 롱폼",
         {"subgenre:sleep_ambient_liminal", "device:seamless_loop"}),
    ],
)
def test_four_layer_gdk_composition(req, expected_facets):
    gpr = gp.build(req)
    res = gq.query_all(gpr)
    got_facets = {d["facet"] for r in res.values() for d in r["selected"]}
    missing = expected_facets - got_facets
    assert not missing, f"Missing facets {missing} in {sorted(got_facets)}"


def test_genre_dir_lint_catches_visual_aesthetic_forbidden_term(tmp_path):
    gpr = gp.build("점토 스톱모션 동화 60초 쇼츠")
    idx = gd.build(gpr, tmp_path)
    info = idx["depts"]["image-prompt-engineer"]
    dlv = {
        "genre_pin": info["pin"],
        "genre_conformance": {hid: {"status": "followed"} for hid in info["hard_ids"]},
    }
    bad_text = [("IPR.md", "Render with 60fps smooth interpolation and shiny plastic")]
    report = gd.lint(idx, tmp_path, "image-prompt-engineer", dlv, texts=bad_text)
    assert not report["ok"]
    assert any("60fps smooth interpolation" in str(e) for e in report["errors"])


def _make_rows(durations: list[float], scales: list[str], motion: str = "pan") -> list[dict[str, str]]:
    t = 0.0
    rows = []
    for i, (dur, sc) in enumerate(zip(durations, scales), 1):
        rows.append({
            "cut": f"C{i:02d}",
            "t_start": f"{t:.2f}",
            "t_end": f"{t + dur:.2f}",
            "dialogue": "",
            "speakers_onscreen": "",
            "speakers_offscreen": "",
            "join_relation": "scene_cut",
            "start_source": "panel",
            "shot_size": sc,
            "camera_motion": motion,
            "cut_audio_path": "narration",
        })
        t += dur
    return rows


def test_new_rhythm_lint_profiles_pass_and_reject():
    # 1. microdrama_fast passes fast varied cuts
    b_fast = _make_rows([1.2, 1.8, 2.5, 1.5, 2.2, 1.4], ["CU", "MCU", "CU", "MS", "CU", "MCU"])
    assert drl.lint_board(b_fast, profile_name="microdrama_fast")["verdict"] == "PASS"
    # fails slow cuts
    b_slow = _make_rows([4.0, 5.0, 4.5, 5.5], ["WS", "WS", "MS", "WS"])
    assert drl.lint_board(b_slow, profile_name="microdrama_fast")["verdict"] == "FAIL"

    # 2. ambient_sleep allows long static cuts
    b_sleep = _make_rows([12.0, 15.0, 14.0, 18.0], ["WS", "WS", "WS", "WS"], motion="static")
    assert drl.lint_board(b_sleep, profile_name="ambient_sleep")["verdict"] == "PASS"

    # 3. analog_horror allows static runs + medium-long cuts
    b_ah = _make_rows([3.0, 6.5, 4.0, 5.5], ["WS", "MS", "CU", "WS"], motion="static")
    assert drl.lint_board(b_ah, profile_name="analog_horror")["verdict"] == "PASS"

    # 4. doc_essay_slow passes 3.5-5.5s varied documentary cuts
    b_doc = _make_rows([3.2, 5.8, 4.0, 6.2], ["WS", "MS", "CU", "WS"])
    assert drl.lint_board(b_doc, profile_name="doc_essay_slow")["verdict"] == "PASS"

    # 5. quiz_loop passes 2-4s cuts with static UI frames
    b_quiz = _make_rows([2.0, 4.0, 2.5, 3.5], ["MS", "MS", "MS", "MS"], motion="static")
    assert drl.lint_board(b_quiz, profile_name="quiz_loop")["verdict"] == "PASS"


def test_catalog_menu_cli_exits_zero():
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "catalog_menu.py"), "--categories", "--json"],
        capture_output=True, text=True, check=False,
    )
    assert proc.returncode == 0
    assert "C11" in proc.stdout


def test_caption_build_ass_size_presets():
    sys.path.insert(0, str(REPO_ROOT / "video-postproduction-skills" / "caption-direction" / "scripts"))
    import build_ass as ba  # noqa: E402

    base = ba.load_profile("shorts-ko-storybook-singleline")
    p_large = ba.apply_size_override(base, size_preset="large")
    p_ko = ba.apply_size_override(base, size_preset="크게")
    p_xl = ba.apply_size_override(base, size_preset="xlarge")
    p_custom = ba.apply_size_override(base, font_size=104)
    assert p_large.font_px == 96
    assert p_ko.font_px == 96
    assert p_xl.font_px == 112
    assert p_custom.font_px == 104
    assert p_large.outline_px >= base.outline_px


def test_fairy_tale_has_zero_coverage_gap():
    gpr = gp.build("고대 그리스 신화 이카로스 스테인드글라스 15초 쇼츠")
    res = gq.query_all(gpr)
    gaps = {g for r in res.values() for g in r["coverage_gaps"]}
    assert "subgenre:fairy_tale" not in gaps
