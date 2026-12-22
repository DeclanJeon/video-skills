"""DES-92: stage bridge surfaces emotion-action lint without making it silently blocking."""
from __future__ import annotations

import csv
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / "scripts", ROOT / "video-preproduction-skills" / "scripts"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import stage_bridge  # noqa: E402


def write_project(tmp_path: Path) -> Path:
    project = tmp_path / "proj"
    board = project / "04_board"
    board.mkdir(parents=True)
    fields = ["cut", "t_start", "t_end", "scene", "segment", "continuity", "has_speech", "characters_visible", "emotion_id", "emotion_tag"]
    with (board / "index.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerow({
            "cut": "S02-C01", "t_start": "0", "t_end": "2.5", "scene": "SCR@v1.S02",
            "segment": "action", "continuity": "continuous_action", "has_speech": "false",
            "characters_visible": "CHR-01", "emotion_id": "", "emotion_tag": "긴장",
        })
    return project


def test_emotion_action_gate_warning_mode_is_bridge_warning_only(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("CP2_EMOTION_ACTION", raising=False)
    project = write_project(tmp_path)
    report = stage_bridge._emotion_action_gate(project)  # noqa: SLF001
    finding = next(f for f in report["findings"] if f["code"] == "EAL02")
    assert finding["severity"] == "warning"
    payload = stage_bridge.build_bridge_payload(project=project, stage="S0", goal="final", genre=None)
    assert payload["emotion_action"]["findings"]
    assert any("emotion_action" in warning and "EAL02" in warning for warning in payload["bridge_warnings"])
    assert not any(finding.startswith("EAL02") for finding in payload["strict_findings"])


def test_emotion_action_gate_on_mode_promotes_errors_to_strict(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("CP2_EMOTION_ACTION", "on")
    project = write_project(tmp_path)
    report = stage_bridge._emotion_action_gate(project)  # noqa: SLF001
    finding = next(f for f in report["findings"] if f["code"] == "EAL02")
    assert finding["severity"] == "error"
    payload = stage_bridge.build_bridge_payload(project=project, stage="S0", goal="final", genre=None)
    assert any(finding.startswith("EAL02") for finding in payload["strict_findings"])
