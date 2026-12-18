"""DES-71: story pitch cards — validate, render, select, persist, summary."""
from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "video-preproduction-skills" / "scripts")]

import story_pitch as sp  # noqa: E402


def card(cid: str, conflict: str, **kw) -> dict:
    base = {
        "id": cid, "title": f"카드 {cid}", "logline": f"{cid}: 막내가 판을 뒤집는다", "first_3s": "보고서를 넘기는 손 클로즈업",
        "emotion_flow": ["억울함", "참음", "통쾌함"], "ending": {"type": "up", "cost": "팀에서 외톨이가 된다"},
        "key_scene": "회의실에서 회의록을 내미는 순간", "message": "증거는 목소리보다 크다", "central_conflict": conflict,
        "evidence_refs": [],
    }
    base.update(kw)
    return base


def pitches(n: int = 2) -> dict:
    conflicts = ["막내 대 팀장(보고서)", "막내 대 선배(회식 자리)", "막내 대 부서 문화(침묵)", "막내 대 인사팀"]
    return {"schema": "story-pitches-v1", "story_mode": "drama", "length_tier": "micro",
            "cards": [card("PITCH-" + "ABCD"[i], conflicts[i]) for i in range(n)], "selection": None}


def codes(findings: list[dict]) -> list[str]:
    return [f["code"] for f in findings]


def test_valid_pitches_pass():
    assert sp.validate(pitches(2)) == [] and sp.validate(pitches(3)) == []


@pytest.mark.parametrize("n", [0, 1, 4])
def test_card_count_must_be_two_or_three(n):
    data = pitches(max(n, 1))
    data["cards"] = [card("PITCH-" + "ABCD"[i], f"갈등 {i}") for i in range(n)]
    assert "PC02" in codes(sp.validate(data))
    sp.render(data)                                       # never raises


def test_duplicate_central_conflict_is_pc03():
    data = pitches(2)
    data["cards"][1]["central_conflict"] = "  막내 대 팀장 (보고서)!! "
    assert "PC03" in codes(sp.validate(data))


@pytest.mark.parametrize("field", ["id", "title", "logline", "first_3s", "emotion_flow", "key_scene", "message", "central_conflict"])
def test_missing_or_empty_field_is_pc04(field):
    data = pitches(2)
    data["cards"][0][field] = [] if field == "emotion_flow" else ""
    got = [f for f in sp.validate(data) if f["code"] == "PC04"]
    assert got and field in got[0]["message"]


def test_emotion_flow_needs_two_steps_and_ending_fields():
    data = pitches(2)
    data["cards"][0]["emotion_flow"] = ["통쾌함"]
    data["cards"][1]["ending"] = {"type": "sad", "cost": ""}
    msgs = " ".join(f["message"] for f in sp.validate(data) if f["code"] == "PC04")
    assert "emotion_flow" in msgs and "ending.type" in msgs and "ending.cost" in msgs


def test_bad_json_is_pc01(tmp_path):
    path = tmp_path / "p.json"
    path.write_text("{bad", encoding="utf-8")
    with pytest.raises(ValueError):
        sp.load_pitches(path)
    assert codes(sp.validate({"schema": "nope"})) == ["PC01"]


def test_render_guided_lists_all_seven_lines_in_order():
    text = sp.render(pitches(2))
    first = text.split("\n\n")[0]
    labels = ["[A]", "한 줄 이야기", "첫 3초", "감정 흐름", "결말 느낌", "핵심 장면", "하고 싶은 말"]
    positions = [first.index(x) for x in labels]
    assert positions == sorted(positions)
    assert "억울함 → 참음 → 통쾌함" in first and "팀에서 외톨이가 된다" in first


def test_render_beginner_trims_and_adds_default_choice_once():
    text = sp.render(pitches(3), mode="beginner")
    assert "핵심 장면" not in text and "하고 싶은 말" not in text
    assert text.count("모르겠음 = 추천으로") == 1


def run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(ROOT / "scripts/story_pitch.py"), *args], capture_output=True, text=True)


def test_cli_validate_and_render_exit_codes(tmp_path):
    good = tmp_path / "good.json"
    good.write_text(json.dumps(pitches(2), ensure_ascii=False), encoding="utf-8")
    assert run_cli("validate", "--file", str(good)).returncode == 0
    assert "[A]" in run_cli("render", "--file", str(good)).stdout
    bad = pitches(1)
    (tmp_path / "bad.json").write_text(json.dumps(bad, ensure_ascii=False), encoding="utf-8")
    proc = run_cli("validate", "--file", str(tmp_path / "bad.json"), "--json")
    assert proc.returncode == 1 and "PC02" in proc.stdout
    proj = tmp_path / "proj"
    (proj / "00_brief").mkdir(parents=True)
    (proj / "00_brief/story-pitches.json").write_text(json.dumps(pitches(2), ensure_ascii=False), encoding="utf-8")
    assert run_cli("validate", "--project", str(proj)).returncode == 0
