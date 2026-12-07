import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import series_bible  # noqa: E402


def test_absent_files_are_open(tmp_path):
    assert series_bible.lint_series_bible(tmp_path) == []
    assert series_bible.lint_reference_plan(tmp_path) == []


def test_series_bible_requires_episodes(tmp_path):
    (tmp_path / "series-bible.json").write_text(json.dumps({"series": "s", "episodes": []}), encoding="utf-8")
    assert series_bible.lint_series_bible(tmp_path)


def test_series_bible_happy_path(tmp_path):
    data = {"series": "s", "episodes": [{"id": "e1", "events": ["x"], "cliffhanger": "c"},
                                        {"id": "e2", "events": ["y"], "state_changes": {"hero": "injured"}}]}
    (tmp_path / "series-bible.json").write_text(json.dumps(data), encoding="utf-8")
    assert series_bible.lint_series_bible(tmp_path) == []


def test_reference_plan_requires_analysis(tmp_path):
    (tmp_path / "reference-plan.json").write_text(json.dumps({"reference_url": "u"}), encoding="utf-8")
    errors = series_bible.lint_reference_plan(tmp_path)
    assert any("pacing" in e for e in errors)


def test_reference_plan_happy_path(tmp_path):
    data = {"reference_url": "u", "analysis": {"pacing": "fast", "hook": "0-3s question", "structure": "abc"},
            "keep": ["hook"], "change": ["niche"], "sample_first": True}
    (tmp_path / "reference-plan.json").write_text(json.dumps(data), encoding="utf-8")
    assert series_bible.lint_reference_plan(tmp_path) == []
