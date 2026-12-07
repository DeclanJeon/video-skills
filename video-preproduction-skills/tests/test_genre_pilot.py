"""B7: genre pilot promotion state machine — evidence gates, no opinion-based promotion."""
from __future__ import annotations

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from genre_pilot import audit_cards, validate_transition  # noqa: E402

CARDS = ROOT / "genre-cards"


def _card(tmp_path: Path, status: str = "seed", backed: bool = False) -> Path:
    directive = {"id": "GDC-test.D01", "dept": "story-writer", "phase": "P1", "key": "k",
                 "strength": "should", "rule": "r", "confidence": "E" if backed else "I"}
    if backed:
        directive["evidence"] = ["REF-X-001: exercised in pilot"]
    card = {"card_id": "GDC-test", "facet": {"axis": "subgenre", "value": "test"}, "version": 1,
            "status": status, "summary": "s", "emphasis": ["story-writer"], "directives": [directive]}
    path = tmp_path / "subgenre.test.yaml"
    path.write_text(yaml.safe_dump(card, allow_unicode=True))
    return path


def _workbook(tmp_path: Path, filled: bool = True) -> Path:
    template = (CARDS / "pilot-workbook-template.md").read_text(encoding="utf-8")
    text = template.replace("{genre_card_id}", "GDC-test") if filled else template
    path = tmp_path / "workbook.md"
    path.write_text(text, encoding="utf-8")
    return path


def test_seed_to_pilot_requires_workbook_and_evidence(tmp_path: Path):
    card = _card(tmp_path)
    errors = validate_transition(card, "pilot", workbook=None, evidence=[])
    assert any("workbook" in e for e in errors) and any("evidence" in e for e in errors)


def test_unfilled_template_is_rejected(tmp_path: Path):
    card = _card(tmp_path)
    errors = validate_transition(card, "pilot", workbook=_workbook(tmp_path, filled=False), evidence=["REF-1"])
    assert any("unfilled template" in e for e in errors)


def test_filled_workbook_with_evidence_allows_pilot(tmp_path: Path):
    card = _card(tmp_path)
    errors = validate_transition(card, "pilot", workbook=_workbook(tmp_path), evidence=["REF-2026-001"])
    assert errors == [], errors


def test_no_skipping_seed_to_calibrated(tmp_path: Path):
    card = _card(tmp_path)
    errors = validate_transition(card, "calibrated", workbook=_workbook(tmp_path), evidence=["REF-1"])
    assert any("no skipping" in e for e in errors)


def test_calibrated_requires_evidence_backed_directive(tmp_path: Path):
    card = _card(tmp_path, status="pilot", backed=False)
    errors = validate_transition(card, "calibrated", workbook=_workbook(tmp_path), evidence=["REF-1"])
    assert any("evidence-backed" in e for e in errors)
    backed_card = _card(tmp_path / "sub", status="pilot", backed=True) if (tmp_path / "sub").mkdir() or True else card
    assert validate_transition(backed_card, "calibrated", workbook=_workbook(tmp_path), evidence=["REF-1"]) == []


def test_new_sns_genre_cards_are_seed_until_exercised():
    report = audit_cards()
    for name in ("subgenre.counterfactual_life_sim.yaml", "subgenre.science_why_mystery.yaml",
                 "subgenre.animal_rescue_reunion.yaml"):
        assert name in report["by_state"]["seed"], f"{name} must stay seed until a real pilot exists"
