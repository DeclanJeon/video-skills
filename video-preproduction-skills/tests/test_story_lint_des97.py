"""DES-97: story craft hardening — voice profiles, cliché guard, tone cards, breather, subplot weave, SL13-SL18 & QA1 R14-R16."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest
import yaml

PRE = Path(__file__).resolve().parents[1]
ROOT = PRE.parent
sys.path.insert(0, str(PRE / "scripts"))

import story_doc as sd  # noqa: E402
import story_lint as sl  # noqa: E402

BASE_CORE = {
    "story_contract": 2,
    "logline": "막내가 회의록 한 장으로 공을 가로채는 팀장의 판을 뒤집는다",
    "logline_check": {"irony": "가장 약한 사람의 종이 한 장", "picture": "회의실의 회의록", "audience": "직장인"},
    "controlling_idea": {"value": "존엄", "charge": "+", "cause": "증거를 스스로 내밀 때"},
    "protagonist": {"id": "CHR-01", "want": "공을 되찾는다", "need": "스스로를 믿기", "flaw": "참기만 한다", "decision_rule": "증거가 없으면 말하지 않는다"},
    "opposition": {
        "kind": "person", "ref": "CHR-02", "wants_same": "같은 성과를 원한다", "on_screen": "회의실의 팀장",
        "self_justification": "실적 없이는 팀 자체가 해체된다", "blind_spot": "막내가 원본을 쥔 줄 모른다", "cost_if_loses": "본부장 자리",
    },
    "stakes": {"STK": "팀에서의 자리", "visible_as": "CHR-01의 빈 책상"},
    "ending": {"type": "up", "value_shift": "존엄: - → +"},
    "tone_card": "sharp-webnovel",
    "bookends": {"opening_image": "넘겨지는 보고서", "final_image": "빈 회의실의 막내", "relation": "opposite"},
}

BASE_PLT = """# PLT
## B01
function: hook
scene: S01
t: 0-4
## B02
function: escalation
scene: S01
t: 4-25
value: 신뢰 + → ±
conflict: CHR-01 >< CHR-02 (보고서)
link: therefore
## B03
function: turn
scene: S02
t: 25-40
value: 신뢰 ± → -
conflict: CHR-01 >< CHR-02 (회의록)
turn: action — 회의록을 꺼낸다
link: but
## B04
function: climax
scene: S03
t: 40-54
value: 존엄 - → +
conflict: CHR-01 >< CHR-02 (결판)
choice: 이름을 걸고 읽는다
link: therefore
## B05
function: button
scene: S03
t: 54-58
"""

BASE_SCR = """# SCR
## S01
목표: 공을 지킨다
장애: 팀장이 보고서를 가져간다
전환: B02 (신뢰 + → ±)
[행동 2.50s] `S01-C01` (0.00–2.50s) 서연이 보고서를 내려놓는다.
- D001: 서명란이 비었습니다.
전달 메타: CHR-01 / 보통 / "비었습니다" / 0.2s / 온
## S02
목표: 증거를 낸다
장애: 침묵
전환: B03 (신뢰 ± → -)
[행동 3.00s] `S02-C01` (25.00–28.00s) 회의록을 펼친다.
- D002: 회의록입니다.
전달 메타: CHR-01 / 낮음 / "회의록" / 0.2s / 온
## S03
목표: 끝까지 읽는다
장애: 압박
전환: B04 (존엄 - → +)
[행동 3.00s] `S03-C01` (40.00–43.00s) 마지막 줄을 가리킨다.
- D003: 여기 날짜만 보세요.
전달 메타: CHR-01 / 침착 / "날짜" / 0.2s / 온
"""


def make_proj(tmp: Path, core: dict | None = None, plt: str = BASE_PLT, scr: str = BASE_SCR,
              duration: float = 120, voice_profiles: dict | None = None, serial: bool = False) -> Path:
    (tmp / "01_story").mkdir(parents=True, exist_ok=True)
    (tmp / "00_brief").mkdir(exist_ok=True)
    syn = "# SYN\n\n## story_core\n\n```json\n" + json.dumps(core or copy.deepcopy(BASE_CORE), ensure_ascii=False, indent=1) + "\n```\n"
    if voice_profiles is not None:
        syn += "\n## voice_profiles\n\n```json\n" + json.dumps(voice_profiles, ensure_ascii=False, indent=1) + "\n```\n"
    (tmp / "01_story/SYN.md").write_text(syn, encoding="utf-8")
    (tmp / "01_story/PLT.md").write_text(plt, encoding="utf-8")
    (tmp / "01_story/SCR.md").write_text(scr, encoding="utf-8")
    (tmp / "00_brief/index.json").write_text(json.dumps({"story_mode": "drama", "serial": serial}), encoding="utf-8")
    (tmp / "00_brief/GPR.json").write_text(json.dumps({"axes": {"duration_s": {"value": duration}}}), encoding="utf-8")
    return tmp


def test_cliche_guard_and_tone_cards_exist():
    data = yaml.safe_load((ROOT / "references/cliche-guard.yaml").read_text(encoding="utf-8"))
    assert data["schema"] == "cliche-guard-v1" and len(data["global_patterns"]) >= 5
    tone_dir = PRE / "story-writer/references/tone-cards"
    for name in ("dry-thriller.md", "warm-everyday.md", "sharp-webnovel.md", "dark-irony.md"):
        assert (tone_dir / name).is_file(), name


def test_qa1_documents_include_des97_rubric_and_inline_rule():
    des04 = (PRE / "docs/design/04-qa1-audience-reaction.md").read_text(encoding="utf-8")
    qar1 = (PRE / "audience-reaction-qa/assets/QAR-1-template.md").read_text(encoding="utf-8")
    skill = (PRE / "audience-reaction-qa/SKILL.md").read_text(encoding="utf-8")
    for text in (des04, qar1, skill):
        assert "R14" in text and "R15" in text and "R16" in text
        assert "draft_review" in text
    assert "| 3d |" in des04


def test_clean_des97_project_has_no_warnings(tmp_path):
    res = sl.lint(make_proj(tmp_path))
    assert [f for f in res["findings"] if f["severity"] in ("warning", "error")] == [], res["findings"]


def test_sl13_flags_overpacked_short_cut_and_speech_timing(tmp_path):
    scr = BASE_SCR.replace(
        "[행동 2.50s] `S01-C01` (0.00–2.50s) 서연이 보고서를 내려놓는다.",
        "[행동 0.40s] `S01-C01` (0.00–0.40s) 서연이 문으로 달려가 창문을 열고 서류를 집어 계단을 내려오며 전화한다.",
    ) + "\n```speech-timing\n[{\"id\":\"D099\",\"duration_s\":0.5,\"text\":\"지금 당장 모든 자료를 내려놓고 회의실로 올라오세요\"}]\n```\n"
    got = [f for f in sl.lint(make_proj(tmp_path, scr=scr))["findings"] if f["code"] == "SL13"]
    assert len(got) == 2


def test_sl14_flags_reversed_beat_and_cut_timecodes(tmp_path):
    plt = BASE_PLT.replace("t: 25-40", "t: 20-18")
    scr = BASE_SCR.replace("(40.00–43.00s)", "(10.00–13.00s)")
    got = [f for f in sl.lint(make_proj(tmp_path, plt=plt, scr=scr))["findings"] if f["code"] == "SL14"]
    assert len(got) == 2


def test_sl15_flags_premature_audience_only_leak(tmp_path):
    plt = BASE_PLT.replace("link: therefore\n## B03", "link: therefore\nknowledge: audience_only — 쌍둥이 형\n## B03")
    plt = plt.replace("link: therefore\n## B05", "link: therefore\nknowledge: character_learns — 쌍둥이 형\n## B05")
    scr = BASE_SCR.replace("회의록입니다.", "그 사람 쌍둥이 형 맞잖아요.")
    got = [f for f in sl.lint(make_proj(tmp_path, plt=plt, scr=scr))["findings"] if f["code"] == "SL15"]
    assert got and got[0]["target"] == "D002"


def test_sl16_flags_overcrowded_scene_beats_and_locations(tmp_path):
    plt = """# PLT
## B01
function: hook
scene: S01
t: 0-5
## B02
function: escalation
scene: S01
t: 5-15
value: 신뢰 + → ±
conflict: A >< B (x)
## B03
function: reveal
scene: S01
t: 15-30
value: 신뢰 ± → -
conflict: A >< B (y)
## B04
function: turn
scene: S01
t: 30-42
value: 존엄 - → +
conflict: A >< B (z)
"""
    scr = BASE_SCR.replace("서연이 보고서를 내려놓는다.", "LOC-01에서 LOC-02를 지나 LOC-03과 LOC-04로 이동.")
    got = [f for f in sl.lint(make_proj(tmp_path, plt=plt, scr=scr))["findings"] if f["code"] == "SL16"]
    assert len(got) == 2


def test_breather_exempt_on_mid_and_capped_at_15_pct(tmp_path):
    plt_ok = BASE_PLT.replace("## B05", "## B05\nfunction: breather\nscene: S03\nt: 50-54\n## B06")
    # 1/6 = 16.7% > 15%, make 7 beats so 1/7 = 14.3%
    plt_ok = plt_ok + "\n## B07\nfunction: setup\nscene: S03\nt: 56-58\n"
    res = sl.lint(make_proj(tmp_path / "ok", plt=plt_ok, duration=240))
    assert not [f for f in res["findings"] if f["code"] in ("SL03", "SL04", "SL17") and "breather" in f["message"]]
    # micro tier flags breather as info
    res_micro = sl.lint(make_proj(tmp_path / "micro", plt=plt_ok, duration=55))
    assert any(f["code"] == "SL17" and "micro" in f["message"] for f in res_micro["findings"])


def test_sl17_flags_on_the_nose_theme_and_subplot_gap(tmp_path):
    plt = BASE_PLT + """
## subplot_weave
| 회차 | A-플롯 | B-플롯 |
|---|---|---|
| EP01 | 사건1 | - |
| EP02 | 사건2 |  |
| EP03 | 사건3 | 없음 |
"""
    scr = BASE_SCR.replace(
        "전달 메타: CHR-01 / 침착 / \"날짜\" / 0.2s / 온",
        "전달 메타: CHR-01 / 침착 / \"존엄\" / 0.2s / 오프",
    ).replace("여기 날짜만 보세요.", "지키고 싶었던 존엄은 결국 내 손에 있었다.")
    got = [f for f in sl.lint(make_proj(tmp_path, plt=plt, scr=scr, serial=True))["findings"] if f["code"] == "SL17"]
    assert any("통제 아이디어" in f["message"] for f in got)
    assert any("subplot_weave" in f["message"] for f in got)


def test_sl18_flags_voice_forbidden_word_and_cliche_guard(tmp_path):
    scr = BASE_SCR.replace("서명란이 비었습니다.", "착각하지 마, 길 막길래 비켜준 거야.")
    res = sl.lint(make_proj(tmp_path, scr=scr, voice_profiles={"CHR-01": {"forbidden_words": ["비켜준"]}}))
    sl18 = [f for f in res["findings"] if f["code"] == "SL18"]
    assert any(f["severity"] == "warning" and "금기어" in f["message"] for f in sl18)
    assert any(f["severity"] == "info" and "CLG-TSUNDERE-STEREOTYPE" in f["message"] for f in sl18)
