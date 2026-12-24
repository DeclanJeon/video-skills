"""Tests for scripts/lighting_reverse_check.py (catalog G4 — lighting 4-axis reverse analysis)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "lighting_reverse_check.py"


def run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
    )


def field(value, evidence="inferred"):
    return {"value": value, "evidence": evidence}


def valid_lighting() -> dict:
    return {
        "key_direction": field("side_left"),
        "shadow_hardness": field("medium_hard"),
        "contrast_ratio": field("4:1-8:1"),
        "color_temperature": field("warm"),
        "rim": field("present"),
    }


def write_analysis(tmp_path: Path, lighting) -> Path:
    p = tmp_path / "analysis.json"
    p.write_text(
        json.dumps({"shot_id": "B001-sh03", "lighting": lighting}, ensure_ascii=False),
        encoding="utf-8",
    )
    return p


def test_valid_analysis_passes(tmp_path):
    p = write_analysis(tmp_path, valid_lighting())
    res = run_cli(str(p))
    assert res.returncode == 0, res.stdout + res.stderr


def test_missing_axis_field_lra01(tmp_path):
    lighting = valid_lighting()
    del lighting["rim"]
    p = write_analysis(tmp_path, lighting)
    res = run_cli(str(p))
    assert res.returncode != 0
    assert "LRA-01" in res.stdout + res.stderr


def test_unknown_key_direction_lra02(tmp_path):
    lighting = valid_lighting()
    lighting["key_direction"] = field("diagonalish")
    p = write_analysis(tmp_path, lighting)
    res = run_cli(str(p))
    assert res.returncode != 0
    assert "LRA-02" in res.stdout + res.stderr


def test_hardness_must_match_production_vocabulary(tmp_path):
    lighting = valid_lighting()
    lighting["shadow_hardness"] = field("crunchy")
    p = write_analysis(tmp_path, lighting)
    res = run_cli(str(p))
    assert res.returncode != 0
    assert "LRA-03" in res.stdout + res.stderr


def test_production_hardness_values_accepted(tmp_path):
    for h in ("hard", "medium", "medium_hard", "soft", "soft_pools"):
        lighting = valid_lighting()
        lighting["shadow_hardness"] = field(h)
        p = write_analysis(tmp_path, lighting)
        res = run_cli(str(p))
        assert res.returncode == 0, f"{h} should pass: {res.stdout}"


def test_contrast_ratio_shape_lra04(tmp_path):
    lighting = valid_lighting()
    lighting["contrast_ratio"] = field("kinda-strong")
    p = write_analysis(tmp_path, lighting)
    res = run_cli(str(p))
    assert res.returncode != 0
    assert "LRA-04" in res.stdout + res.stderr


def test_contrast_ratio_single_value_accepted(tmp_path):
    lighting = valid_lighting()
    lighting["contrast_ratio"] = field("4:1")
    p = write_analysis(tmp_path, lighting)
    res = run_cli(str(p))
    assert res.returncode == 0, res.stdout


def test_color_temperature_vocabulary(tmp_path):
    lighting = valid_lighting()
    lighting["color_temperature"] = field("bluish")
    p = write_analysis(tmp_path, lighting)
    res = run_cli(str(p))
    assert res.returncode != 0
    assert "LRA-05" in res.stdout + res.stderr


def test_rim_vocabulary(tmp_path):
    lighting = valid_lighting()
    lighting["rim"] = field("yes definitely")
    p = write_analysis(tmp_path, lighting)
    res = run_cli(str(p))
    assert res.returncode != 0
    assert "LRA-06" in res.stdout + res.stderr


def test_evidence_label_vocabulary(tmp_path):
    lighting = valid_lighting()
    lighting["key_direction"] = {"value": "side_left", "evidence": "guessed"}
    p = write_analysis(tmp_path, lighting)
    res = run_cli(str(p))
    assert res.returncode != 0
    assert "LRA-07" in res.stdout + res.stderr


def test_unclear_is_honest_not_error(tmp_path):
    # reanimate principle: an honest unclear beats a fabricated precise read
    lighting = valid_lighting()
    lighting["key_direction"] = field("unclear")
    p = write_analysis(tmp_path, lighting)
    res = run_cli(str(p))
    assert res.returncode == 0, res.stdout
    assert "unclear" in res.stdout or "LRA" not in res.stdout


def test_unreadable_input_exit_2(tmp_path):
    res = run_cli(str(tmp_path / "missing.json"))
    assert res.returncode == 2


def test_missing_evidence_label_is_a_finding(tmp_path):
    lighting = valid_lighting()
    lighting["key_direction"] = {"value": "side_left"}  # no evidence key
    p = write_analysis(tmp_path, lighting)
    res = run_cli(str(p))
    assert res.returncode != 0
    assert "LRA-01" in res.stdout + res.stderr
