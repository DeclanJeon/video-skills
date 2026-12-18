"""DES-70 §3.1-3.3: SYN story_core, PLT beat fields and SCR scene heads are read by one shared parser."""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest

PRE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PRE / "scripts"))

import story_doc as sd  # noqa: E402

PLT = """# PLT
## B01
function: hook
scene: S01
t: 0-3
## B02
function：reveal
scene: S02
value: 신뢰 + -> -
conflict: CHR-01 >< CHR-02 (장부)
turn: revelation — 서랍 속 장부
link: but
setup_payoff: pays SP-01
## setups
| SP | 종류 | 심는 비트 | 회수 비트 | 회수 방식 | thr |
|---|---|---|---|---|---|
| SP-01 | prop | B01 | B02 | 장부 공개 | |
"""


@pytest.mark.parametrize("raw,expected", [
    ("신뢰 + → -", ("신뢰", "+", "-")),
    ("신뢰 +->-", ("신뢰", "+", "-")),
    ("신뢰   +   →   -  ", ("신뢰", "+", "-")),
    ("정의 ± → +", ("정의", "±", "+")),
    ("정의 +- → +", ("정의", "±", "+")),
    ("정의 +/- → +", ("정의", "±", "+")),
    ("정의 높음", None),
    ("", None),
])
def test_parse_value_variants(raw, expected):
    v = sd.parse_value(raw)
    if expected is None:
        assert v is None
    else:
        assert (v.axis, v.start, v.end) == expected


def test_parse_plt_fields_and_setups():
    beats, dups = sd.parse_plt(PLT)
    assert [b.id for b in beats] == ["B01", "B02"] and dups == []
    assert beats[1].function == "reveal" and beats[1].link == "but"
    assert beats[1].value == sd.ValueShift("신뢰", "+", "-")
    assert beats[1].scene == "S02"
    assert beats[0].t == (0.0, 3.0)
    assert beats[1].setup_refs == (("pays", "SP-01"),)
    assert beats[1].fields["conflict"].startswith("CHR-01 >< CHR-02")
    assert sd.parse_setups(PLT)[0] == {"id": "SP-01", "kind": "prop", "plant": "B01", "payoff": "B02", "method": "장부 공개", "thr": ""}


def test_last_beat_does_not_swallow_following_sections():
    beats, _ = sd.parse_plt(PLT)
    assert "SP-01 | prop" not in str(beats[1].fields)


def test_duplicate_beat_keeps_first_and_reports():
    beats, dups = sd.parse_plt("## B01\nfunction: hook\n## B01\nfunction: button\n## B02\nfunction: turn\n")
    assert [b.id for b in beats] == ["B01", "B02"] and beats[0].function == "hook" and dups == ["B01"]


def test_beat_order_is_document_order():
    beats, _ = sd.parse_plt("## B03\nfunction: turn\n## B01\nfunction: hook\n")
    assert [(b.id, b.order) for b in beats] == [("B03", 0), ("B01", 1)]


def test_story_core_parse_ok_and_error():
    ok = "## story_core\n```json\n{\"story_contract\": 2, \"logline\": \"x\"}\n```\n"
    assert sd.parse_story_core(ok) == ({"story_contract": 2, "logline": "x"}, None)
    data, err = sd.parse_story_core("## story_core\n```json\n{bad\n```\n")
    assert data is None and "JSON" in err
    assert sd.parse_story_core("## 로그라인\nx\n") == (None, None)


def test_story_core_ignores_other_json_blocks():
    text = "## target_emotion\n```json\n{\"audience_label\": \"x\"}\n```\n## story_core\n```json\n{\"story_contract\": 2}\n```\n"
    assert sd.parse_story_core(text)[0] == {"story_contract": 2}


def test_scr_scene_heads_and_intents():
    scr = (
        "## S03 — 실내\n목표: 장부를 가져간다\n장애: 팀장이 남아 있다\n전환: B04 (신뢰 + → -)\n"
        "- D012: 아직 안 갔어?\n전달 메타: CHR-01 / 보통\n의도: 표면=안부, 속뜻=빨리 나가라 / 전술: 떠보다\n"
    )
    scenes, intents = sd.parse_scr(scr)
    assert scenes["S03"] == sd.SceneHead("S03", "장부를 가져간다", "팀장이 남아 있다", "B04")
    assert intents["D012"].startswith("표면=안부")


def test_scene_without_head_lines_has_none_fields():
    scenes, _ = sd.parse_scr("## S01\n지문\n- D001: 안녕\n")
    assert scenes["S01"] == sd.SceneHead("S01", None, None, None)


def test_templates_parse_as_contract_2(tmp_path):
    story = tmp_path / "01_story"
    story.mkdir()
    for name in ("SYN", "PLT", "SCR"):
        shutil.copy(PRE / "story-writer/assets" / f"{name}-template.md", story / f"{name}.md")
    docs = sd.load_story(tmp_path)
    assert docs.story_core is not None and docs.story_core["story_contract"] == 2
    assert docs.story_core_error is None
    assert docs.beats and docs.beats[0].function in sd.load_beat_registry()
    assert docs.scenes and docs.duplicate_beats == []


def test_load_story_without_files(tmp_path):
    docs = sd.load_story(tmp_path)
    assert docs.syn_path is None and docs.beats == [] and docs.story_core is None


def test_scene_dialogue_lists_lines_per_scene():
    got = sd.scene_dialogue("## S01\n- D001: 안녕\n지문\n## S02\n- D002: 잘 가\n- D003: 응\n")
    assert got == {"S01": [("D001", "안녕")], "S02": [("D002", "잘 가"), ("D003", "응")]}
