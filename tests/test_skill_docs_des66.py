"""DES-66/67 skill-doc contract tests: 13 department checklists, orchestrator links, reverse template."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRE = ROOT / "video-preproduction-skills"
DEPTS = (
    "production-director", "story-writer", "cinematographer", "lighting-director",
    "performance-director", "film-editor", "sound-designer", "storyboard-artist",
    "video-prompt-engineer", "costume-designer", "production-designer",
    "assistant-director", "production-qa",
)


def test_orchestrator_skill_documents_des65_66_67_and_compiler_flow() -> None:
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    for needle in (
        "directing_compiler.py plan", "directing_compiler.py check", "ready:false",
        "reverse_analyze.py", "corpus_compare.py", "quality_gap.py",
        "65-awarded-corpus-frame-reverse-analysis.md",
        "66-script-to-directing-compiler.md",
        "67-directing-quality-benchmark-and-gap-gate.md",
        "P3/ANIM/QA4", "gate_strict",
    ):
        assert needle in text, needle


def test_all_13_department_skills_consume_directing_plan_and_checklist() -> None:
    for dept in DEPTS:
        text = (PRE / dept / "SKILL.md").read_text(encoding="utf-8")
        assert "DIRECTING_PLAN.json" in text, f"{dept}: missing DIRECTING_PLAN.json"
        assert "DPLAN@v1" in text, f"{dept}: missing DPLAN@v1"
        assert "연출 판단 체크리스트" in text, f"{dept}: missing checklist"
        bullets = [ln for ln in text.splitlines() if ln.startswith("- ") and "→" in ln]
        assert bullets, f"{dept}: checklist has no judgment bullets"


def test_production_qa_adds_dqp_waiver_and_gate_strict_after_checklist() -> None:
    text = (PRE / "production-qa/SKILL.md").read_text(encoding="utf-8")
    checklist = text.index("연출 판단 체크리스트")
    dqp = text.index("### DQP findings·waiver·gate_strict 절차")
    assert checklist < dqp
    for needle in ("quality_gap.py check", "DQP-06", "gate_strict", "waiver", "production-director"):
        assert needle in text[checklist:], needle


def test_concept_benchmark_reverse_tools_and_template_contract() -> None:
    skill = (PRE / "concept-benchmark/SKILL.md").read_text(encoding="utf-8")
    assert "reverse_analyze.py review-check" in skill
    assert "video_contact_sheet.py" in skill and "--kind reverse36" in skill
    tmpl = (PRE / "concept-benchmark/references/reverse-review-template.md").read_text(encoding="utf-8")
    for needle in (
        "frames seen", "unseen intervals", "audio: not listened (metrics only)", "transcript",
        "프레임 확인", "미확인 구간", "오디오 미청취", "전사",
        "[OBS]", "[INF]", "[CRE]", "10+26", "1–12",
        "2.70", "0.500", "22.24", "0.841", "EP02", "정정", "Confidence",
    ):
        assert needle in tmpl, needle


def test_artifact_index_ledger_schema_and_stage_gate_dplan() -> None:
    idx = (PRE / "docs/design/03-artifact-index.md").read_text(encoding="utf-8")
    assert "`DPLAN`" in idx and "02_bible/DIRECTING_PLAN.json" in idx and "`DPLAN@v1`" in idx
    schema = (PRE / "production-ledger/references/ledger-schema.md").read_text(encoding="utf-8")
    assert "gate_strict" in schema and "false" in schema
    sys.path.insert(0, str(PRE / "scripts"))
    from cp2 import stage_gate  # noqa: PLC0415
    assert stage_gate.stage_of_artifact("DPLAN") == "P2"
