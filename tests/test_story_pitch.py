"""Tests for scripts/story_pitch.py carry/exclusions fields (DES-95 carry contract, G5)."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "story_pitch.py"

sys.path.insert(0, str(ROOT / "scripts"))
import story_pitch  # noqa: E402


def valid_card(cid: str = "A", conflict: str = "갈등알파") -> dict:
    return {
        "id": cid,
        "title": f"카드 {cid}",
        "logline": "한 줄 로그라인",
        "first_3s": "첫 3초 훅",
        "key_scene": "키 씬",
        "message": "메시지",
        "central_conflict": conflict,
        "emotion_flow": ["호기심", "몰입"],
        "ending": {"type": "up", "cost": "대가"},
    }


def valid_data(*cards) -> dict:
    return {"schema": "story-pitches-v1", "cards": list(cards)}


def test_valid_cards_without_carry_pass_clean():
    data = valid_data(valid_card("A", "갈등1"), valid_card("B", "갈등2"))
    errors = [f for f in story_pitch.validate(data) if f["severity"] == "error"]
    assert errors == []


def test_absent_carry_produces_warning_not_error():
    data = valid_data(valid_card("A", "갈등1"), valid_card("B", "갈등2"))
    findings = story_pitch.validate(data)
    warnings = [f for f in findings if f["severity"] == "warning" and f["code"] == "PC06"]
    assert warnings, "absent carry should advise via PC06 warning"
    errors = [f for f in findings if f["severity"] == "error"]
    assert errors == []


def test_present_but_empty_carry_is_error():
    card = valid_card("A", "갈등1")
    card["carry"] = "   "
    data = valid_data(card, valid_card("B", "갈등2"))
    errors = [f for f in story_pitch.validate(data) if f["severity"] == "error" and f["code"] == "PC06"]
    assert errors, "present-but-empty carry must be an error"


def test_nonempty_carry_no_finding():
    card = valid_card("A", "갈등1")
    card["carry"] = "카메라 푸시인이 모든 컷 경계를 넘는다"
    card["exclusions"] = ["자막 없음", "내레이션 없음"]
    data = valid_data(card, valid_card("B", "갈등2"))
    findings_a = [f for f in story_pitch.validate(data) if f["target"] == "A" and f["code"] == "PC06"]
    assert findings_a == []


def test_exclusions_must_be_list_of_strings_when_present():
    card = valid_card("A", "갈등1")
    card["carry"] = "빛의 이동"
    card["exclusions"] = "자막 없음"  # wrong type: string not list
    data = valid_data(card, valid_card("B", "갈등2"))
    errors = [f for f in story_pitch.validate(data) if f["severity"] == "error" and f["code"] == "PC06"]
    assert errors, "non-list exclusions must be an error"


def test_cli_validate_exit_zero_with_only_warnings(tmp_path):
    import json

    data = valid_data(valid_card("A", "갈등1"), valid_card("B", "갈등2"))
    p = tmp_path / "pitches.json"
    p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    res = subprocess.run(
        [sys.executable, str(SCRIPT), "validate", "--file", str(p)],
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, f"warnings must not fail validation: {res.stdout} {res.stderr}"


def test_absent_exclusions_produces_warning():
    card = valid_card("A", "갈등1")
    card["carry"] = "카메라 푸시인"
    data = valid_data(card, valid_card("B", "갈등2"))
    warnings = [f for f in story_pitch.validate(data) if f["severity"] == "warning" and f["code"] == "PC06" and f["target"] == "A"]
    assert warnings, "absent exclusions should advise via PC06 warning (DES-95 §10: 부재는 경고)"


def test_card_summary_propagates_carry_and_exclusions():
    """G5 end-to-end: carry must reach direction-brief axis 4, not die at the pitch stage."""
    card = valid_card("A", "갈등1")
    card["carry"] = "카메라 푸시인이 경계를 넘는다"
    card["exclusions"] = ["자막", "내레이션"]
    data = valid_data(card, valid_card("B", "갈등2"))
    data["selection"] = {"card": "A", "mix": None, "source": "choice", "raw_user_text": "x", "selected_at": "2026-12-24T00:00:00"}
    summary = story_pitch.card_summary(data)
    assert "카메라 푸시인" in summary, f"carry must propagate to the brief one-liner: {summary}"
    assert "자막" in summary or "제외" in summary or "exclusion" in summary.lower(), f"exclusions must propagate: {summary}"


def test_card_summary_without_carry_still_works():
    data = valid_data(valid_card("A", "갈등1"), valid_card("B", "갈등2"))
    data["selection"] = {"card": "A", "mix": None, "source": "choice", "raw_user_text": "x", "selected_at": "2026-12-24T00:00:00"}
    summary = story_pitch.card_summary(data)
    assert "갈등" not in summary or summary  # must not crash; carry absent is fine
    assert "첫 3초" in summary
