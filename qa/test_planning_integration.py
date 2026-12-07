"""W7-2/W7-3 verification: end-to-end fixture exercise of series-bible + reference-plan lints."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _run(project):
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "series_bible.py"), str(project)],
                          capture_output=True, text=True)


def test_cli_passes_valid_series_and_reference_project(tmp_path):
    (tmp_path / "series-bible.json").write_text(json.dumps(
        {"series": "halting", "episodes": [{"id": "e1", "events": ["hero falls"], "cliffhanger": "door opens"}],
         "fixed_terms": {"hero": "하나"}, "forbidden_changes": ["hero name"]}), encoding="utf-8")
    (tmp_path / "reference-plan.json").write_text(json.dumps(
        {"reference_url": "https://youtube.com/watch?v=x", "analysis": {"pacing": "fast cuts every 2s",
         "hook": "question in first 3s", "structure": "hook-setup-payoff"},
         "keep": ["hook timing"], "change": ["niche to education"], "estimated_cost": {"credits": 30},
         "sample_first": True}), encoding="utf-8")
    proc = _run(tmp_path)
    assert proc.returncode == 0, proc.stdout
    assert json.loads(proc.stdout)["errors"] == []


def test_cli_fails_invalid_project(tmp_path):
    (tmp_path / "reference-plan.json").write_text(json.dumps({"reference_url": "u"}), encoding="utf-8")
    proc = _run(tmp_path)
    assert proc.returncode == 1 and "pacing" in proc.stdout
