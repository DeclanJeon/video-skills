"""DES-71 §2.7: story_mode is derived from the genre profile and pinned in 00_brief/index.json."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

PRE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PRE / "scripts"))

import genre_dir as gd  # noqa: E402
import genre_profile as gp  # noqa: E402
import story_doc as sd  # noqa: E402


@pytest.mark.parametrize("route,mode", [
    ("R-LIVE", "drama"), ("R-HYBRID", "drama"), ("R-ANIMATIC", "drama"), ("R-STILLS", "drama"), ("R-WEBTOON-SHORTS", "drama"),
    ("R-MOTION-COMIC", "drama"), ("R-ANIM-2D", "drama"), ("R-ANIM-3D", "drama"), (None, "drama"),
    ("R-NARRATION", "argument"), ("R-CODE-MOTION", "argument"), ("R-MV", "mv"),
    ("R-CAPTION-ONLY", "none"), ("R-BRANDED-SHORTS-EDIT", "none"), ("R-LONG-TO-SHORTS", "none"),
    ("R-DUB-LOCALIZE", "none"), ("R-REMIX-SHORTS", "none"),
])
def test_story_mode_by_route(route, mode):
    assert sd.story_mode_of(route, [], [])[0] == mode


def test_ad_overlay_or_cf_format_beats_the_route():
    assert sd.story_mode_of("R-LIVE", ["O-AD"], ["cf"])[0] == "ad"
    assert sd.story_mode_of("R-LIVE", [], ["cf"])[0] == "ad"
    assert sd.story_mode_of("R-REMIX-SHORTS", ["O-AD"], [])[0] == "ad"


def test_explainer_formats_are_argument_even_on_a_live_route():
    assert sd.story_mode_of("R-LIVE", [], ["short_doc"])[0] == "argument"
    assert sd.story_mode_of("R-LIVE", [], ["explainer"])[0] == "argument"


def test_rule_is_reported():
    mode, rule = sd.story_mode_of(None, [], [])
    assert (mode, rule) == ("drama", "default")
    assert sd.story_mode_of("R-MV", [], [])[1] == "route:R-MV"


def build(tmp_path: Path, request: str) -> dict:
    gd.build(gp.build(request), tmp_path)
    return json.loads((tmp_path / "index.json").read_text(encoding="utf-8"))


def test_build_pins_story_mode_with_basis(tmp_path):
    idx = build(tmp_path, "경제 설명 영상 3분")
    assert idx["story_mode"] == "argument"
    assert idx["story_mode_basis"]["route"] == "R-NARRATION" and idx["story_mode_basis"]["rule"].startswith("route:")


def test_build_drama_and_ad(tmp_path):
    assert build(tmp_path / "a", "로맨스 판타지 90초 세로 드라마")["story_mode"] == "drama"
    assert build(tmp_path / "b", "제품 광고 CF 30초")["story_mode"] == "ad"


def test_override_with_reason_survives_rebuild_and_wins(tmp_path):
    idx = build(tmp_path, "로맨스 판타지 90초 세로 드라마")
    idx["story_mode_override"] = {"story_mode": "argument", "reason": "해설형 드라마"}
    (tmp_path / "index.json").write_text(json.dumps(idx, ensure_ascii=False), encoding="utf-8")
    again = build(tmp_path, "로맨스 판타지 90초 세로 드라마")
    assert again["story_mode"] == "argument" and again["story_mode_override"]["reason"] == "해설형 드라마"


def test_override_without_reason_is_ignored_with_warning(tmp_path):
    idx = build(tmp_path, "로맨스 판타지 90초 세로 드라마")
    idx["story_mode_override"] = {"story_mode": "ad", "reason": " "}
    (tmp_path / "index.json").write_text(json.dumps(idx, ensure_ascii=False), encoding="utf-8")
    again = build(tmp_path, "로맨스 판타지 90초 세로 드라마")
    assert again["story_mode"] == "drama" and again["story_mode_warnings"]
