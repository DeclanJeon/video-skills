import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import evidence_cards  # noqa: E402


def test_repo_cards_validate_clean():
    report = evidence_cards.validate(ROOT)
    assert report["errors"] == [], report["errors"]
    assert report["cards"] >= 6


def test_missing_required_field_errors(tmp_path):
    d = tmp_path / "references" / "evidence-cards"
    d.mkdir(parents=True)
    (d / "X.json").write_text(json.dumps({"evidence_id": "X"}), encoding="utf-8")
    report = evidence_cards.validate(tmp_path)
    assert any("missing" in e for e in report["errors"])


def test_unused_card_is_warning_not_error(tmp_path):
    d = tmp_path / "references" / "evidence-cards"
    d.mkdir(parents=True)
    card = {"evidence_id": "X", "source": "u", "collected_at": "d", "claim": "c",
            "applies_to": ["a"], "confidence": "secondary", "rights": "analysis_only", "used_by_rules": []}
    (d / "X.json").write_text(json.dumps(card), encoding="utf-8")
    report = evidence_cards.validate(tmp_path)
    assert report["errors"] == [] and report["warnings"]


def test_observation_metrics_must_be_numeric(tmp_path):
    d = tmp_path / "references" / "evidence-cards"
    d.mkdir(parents=True)
    card = {"evidence_id": "X", "source": "u", "collected_at": "d", "claim": "c",
            "applies_to": ["a"], "confidence": "secondary", "rights": "analysis_only", "used_by_rules": [],
            "observation": {"platform": "youtube", "url": "https://youtu.be/x", "metrics": {"views": "694k"},
                            "format_hypothesis": "counterfactual", "observed_structure": ["hook"], "limitations": ["public page"]}}
    (d / "X.json").write_text(json.dumps(card), encoding="utf-8")
    report = evidence_cards.validate(tmp_path)
    assert any("metrics.views" in e and "numeric" in e for e in report["errors"])


def test_valid_observation_is_accepted(tmp_path):
    d = tmp_path / "references" / "evidence-cards"
    d.mkdir(parents=True)
    card = {"evidence_id": "X", "source": "u", "collected_at": "d", "claim": "c",
            "applies_to": ["a"], "confidence": "secondary", "rights": "analysis_only", "used_by_rules": [],
            "observation": {"platform": "youtube", "url": "https://youtu.be/x", "metrics": {"views": 694000},
                            "format_hypothesis": "counterfactual", "observed_structure": ["hook", "branch"],
                            "limitations": ["public metadata only"]}}
    (d / "X.json").write_text(json.dumps(card), encoding="utf-8")
    report = evidence_cards.validate(tmp_path)
    assert report["errors"] == []


def test_observation_limitations_must_be_nonempty_strings(tmp_path):
    d = tmp_path / "references" / "evidence-cards"
    d.mkdir(parents=True)
    card = {"evidence_id": "X", "source": "u", "collected_at": "d", "claim": "c",
            "applies_to": ["a"], "confidence": "secondary", "rights": "analysis_only", "used_by_rules": [],
            "observation": {"platform": "youtube", "url": "https://youtu.be/x", "metrics": {},
                            "format_hypothesis": "x", "observed_structure": [], "limitations": [""]}}
    (d / "X.json").write_text(json.dumps(card), encoding="utf-8")
    report = evidence_cards.validate(tmp_path)
    assert any("limitations" in e for e in report["errors"])
