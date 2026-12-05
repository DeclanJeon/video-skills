"""Completion progress is computed from the tracked weighted ledger, never hand-written."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "qa" / "completion_report.py"


def write_ledger(tmp_path: Path, tasks, streams=None) -> Path:
    path = tmp_path / "progress.json"
    path.write_text(json.dumps({
        "format": "completion-progress/1",
        "updated": "2026-12-06T00:00:00+09:00",
        "streams": streams or {"C1": {"title": "governance", "weight": 100}},
        "tasks": tasks,
    }), encoding="utf-8")
    return path


def run_report(path: Path, *args):
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--file", str(path), *args],
        text=True, capture_output=True,
    )


def test_done_weight_is_summed_as_percent(tmp_path):
    ledger = write_ledger(tmp_path, [
        {"id": "C1.1", "stream": "C1", "title": "done", "weight": 40, "status": "done", "done_when": "test passes", "evidence": ["x"]},
        {"id": "C1.2", "stream": "C1", "title": "pending", "weight": 60, "status": "pending", "done_when": "test passes", "evidence": []},
    ])
    result = run_report(ledger, "--format", "json")
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["percent"] == 40.0
    assert report["done_weight"] == 40
    assert report["total_weight"] == 100
    assert report["next_tasks"][0]["id"] == "C1.2"


def test_invalid_total_weight_is_input_error(tmp_path):
    ledger = write_ledger(tmp_path, [
        {"id": "C1.1", "stream": "C1", "title": "bad", "weight": 99, "status": "pending", "done_when": "x", "evidence": []},
    ])
    result = run_report(ledger)
    assert result.returncode == 2
    assert "total weight" in result.stderr


def test_unknown_status_is_input_error(tmp_path):
    ledger = write_ledger(tmp_path, [
        {"id": "C1.1", "stream": "C1", "title": "bad", "weight": 100, "status": "mostly-done", "done_when": "x", "evidence": []},
    ])
    result = run_report(ledger)
    assert result.returncode == 2
    assert "unknown status" in result.stderr


def test_text_report_marks_done_and_percent(tmp_path):
    ledger = write_ledger(tmp_path, [
        {"id": "C1.1", "stream": "C1", "title": "spec", "weight": 100, "status": "done", "done_when": "x", "evidence": ["spec"]},
    ])
    result = run_report(ledger, "--format", "text")
    assert result.returncode == 0
    assert "100.0%" in result.stdout and "C1.1" in result.stdout
