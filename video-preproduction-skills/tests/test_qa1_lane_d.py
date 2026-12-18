"""DES-70 §3.7/§3.9: QA1 lane D (structure review) and the contract-2 story-writer procedure are written into the skill documents."""
from __future__ import annotations

import re
from pathlib import Path

PRE = Path(__file__).resolve().parents[1]


def read(*parts: str) -> str:
    return (PRE.joinpath(*parts)).read_text(encoding="utf-8")


def test_qar1_template_has_lane_d():
    t = read("audience-reaction-qa/assets/QAR-1-template.md")
    for needle in ("## D. 구조 검수", "R10", "R13", "점검한 렌즈", "점검하지 않은 렌즈", "verified: structural", "verified: semantic", "reviewer_mode"):
        assert needle in t, needle
    assert t.index("## D. 구조 검수") < t.index("## 루브릭")        # lane D sits with the lanes, before the rubric
    assert "verdict: PASS" in t                                       # machine-read verdict line stays untouched


def test_des04_has_lane_d_rubric_and_row_3c():
    t = read("docs/design/04-qa1-audience-reaction.md")
    assert "레인 D" in t and "R10" in t and "R13" in t
    assert re.search(r"\|\s*3c\s*\|[^|]*R10·R11[^|]*\|[^|]*REVISE", t)
    assert "R12·R13" in t and "RETHINK" in t
    section7 = t.split("## 7. QAR-1 템플릿")[1]
    assert "## D. 구조 검수" in section7 and "## E. 루브릭" in section7


def test_des04_lane_d_independence_rule():
    t = read("docs/design/04-qa1-audience-reaction.md")
    assert "작가의 설명 없이" in t and "inline" in t


def test_audience_reaction_qa_skill_mentions_lane_d():
    t = read("audience-reaction-qa/SKILL.md")
    assert "레인 D" in t and "story_lint.py" in t and "verified: structural" in t


def test_story_writer_skill_uses_story_lint_registry_and_core():
    t = read("story-writer/SKILL.md")
    for needle in ("story_core", "story_lint.py", "story-beat-functions.yaml", "의도:", "씬 머리"):
        assert needle in t, needle
    assert "hook/escalation/turn/reveal/button" not in t              # replaced by the registry reference


def test_story_writer_skill_keeps_required_headings():
    t = read("story-writer/SKILL.md")
    for h in ("역할", "입력", "절차", "산출물", "다른 부서와의 경계", "자체 점검", "납품"):
        assert re.search(rf"^## {h}\b", t, re.M), h


def test_downstream_departments_read_the_new_fields():
    assert "의도:" in read("performance-director/SKILL.md")
    assert "씬 머리" in read("production-director/SKILL.md") and "씬 머리" in read("production-director/assets/DNT-template.md")
    assert "decision_rule" in read("character-designer/SKILL.md")


# ---- DES-69 integration (single ledger story-logic.json)
ROOT = PRE.parent


def test_story_writer_points_to_story_logic_for_serial_and_rule_works():
    t = read("story-writer/SKILL.md")
    assert "story-logic-procedure.md" in t and "story_logic.py" in t


def test_root_skill_mentions_qa_logic_once():
    t = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    assert t.count("QA-LOGIC") == 1 and "story_logic.py" in t


def test_des70_uses_the_real_ledger_name():
    t = read("docs/design/70-story-core-and-script-to-directing-handoff.md")
    assert "story-logic.json" in t and "THR*.md" not in t
    assert "tests/fixtures/story_logic" in t and "qa/fixtures/story_logic" not in t


def test_des69_contract_marks_steps_3_and_4_done_or_deferred():
    t = read("docs/design/69-story-logic-gate-contract.md")
    rows = {m.group(1): m.group(2) for m in re.finditer(r"^\|\s*(\d)\. [^|]*\|([^|]*)\|", t, re.M)}
    assert set("01234") <= set(rows)
    assert "완료" in rows["2"]                       # stage_gate enforcement implemented in DES-69 §7-2
    assert "미구현" not in rows["3"] and "미구현" not in rows["4"]
