import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import beatgrid, cue_sheet, render_manifest  # noqa: E402


# cue sheet
def test_sampled_reference_forbidden(tmp_path):
    data = {"cues": [{"id": "c1", "sampled_reference": True}]}
    (tmp_path / "cue-sheet.json").write_text(json.dumps(data), encoding="utf-8")
    assert any("forbidden" in e for e in cue_sheet.lint(tmp_path / "cue-sheet.json"))


def test_reference_profile_needs_three_traits(tmp_path):
    data = {"cues": [{"id": "c1", "reference_profile": {"tempo_groove": "120bpm swing"}}]}
    (tmp_path / "cue-sheet.json").write_text(json.dumps(data), encoding="utf-8")
    errors = cue_sheet.lint(tmp_path / "cue-sheet.json")
    assert any("three traits" in e for e in errors)


def test_full_cue_passes(tmp_path):
    data = {"cues": [{"id": "c1", "reference_profile": {"tempo_groove": "t", "instrumentation": "i", "emotional_arc": "e"},
                      "sync_point_s": 12.5, "perceptual_peak_s": 30.0, "under_dialogue": True, "duck_dialogue": True}]}
    (tmp_path / "cue-sheet.json").write_text(json.dumps(data), encoding="utf-8")
    assert cue_sheet.lint(tmp_path / "cue-sheet.json") == []


# beatgrid
def test_beat_math():
    assert beatgrid.beat_s(4, 120) == pytest.approx(2.0)
    assert beatgrid.snap(2.02, 120) == pytest.approx(2.0)
    assert beatgrid.snap(0.26, 120) == pytest.approx(0.5)


def test_quantize_and_alignment():
    events = [{"at_s": 0.49}, {"at_s": 1.01}]
    out = beatgrid.quantize_events(events, 120)
    assert [e["beat"] for e in out] == [1, 2]
    assert beatgrid.grid_aligned(out, 120)
    assert not beatgrid.grid_aligned(events, 120)


# render manifest
def test_manifest_sidecar(tmp_path):
    out = tmp_path / "OUT.mp4"
    out.write_bytes(b"render")
    sidecar = render_manifest.write_manifest(out, inputs={"cut": "S01"}, settings={"res": "1080p"}, render_seconds=3.5)
    data = json.loads(sidecar.read_text())
    assert data["artifact"]["sha256"] and data["render_seconds"] == 3.5 and data["settings"]["res"] == "1080p"


def test_manifest_requires_output(tmp_path):
    with pytest.raises(FileNotFoundError):
        render_manifest.write_manifest(tmp_path / "nope.mp4", inputs={}, settings={})
