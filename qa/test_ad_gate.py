"""DES-40: P1 requires a valid ad_blueprint.json for `format cf` projects; ad boards use ad_lint, not the drama lint."""
from __future__ import annotations

import json
from pathlib import Path
import sys

import pytest

import pre_fixtures as fx  # noqa: F401  (adds cp2 to sys.path)
from cp2 import stage_gate

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import stage_bridge  # noqa: E402

pytestmark = pytest.mark.stage_lock

GOOD = {
    "archetype": {"primary": "A2"}, "duration_s": 30, "aspect": "16:9",
    "product_first_s": 1.0, "brand_first_s": 26.0,
    "product_exposure_mode": "immediate", "brand_exposure_mode": "end_reveal",
    "closing": {"start_s": 26.0, "duration_s": 4.0, "elements": ["lockup"], "text_source": "post"},
    "disclosure": {"ai_label": True},
}


def mark_cf(root: Path, *, anti_ad: bool = False) -> None:
    gpr = {"route": "R-LIVE", "axes": {"format": {"values": ["cf"]}}, "overlays": ["O-ANTI-AD"] if anti_ad else []}
    (root / "00_brief").mkdir(parents=True, exist_ok=True)
    (root / "00_brief/GPR.json").write_text(json.dumps(gpr), encoding="utf-8")


def write_bp(root: Path, bp: dict) -> None:
    (root / "01_story").mkdir(parents=True, exist_ok=True)
    (root / "01_story/ad_blueprint.json").write_text(json.dumps(bp), encoding="utf-8")


def p1(root: Path) -> dict:
    return stage_gate.evaluate(root)["stages"]["P1"]


def test_non_ad_project_p1_is_unchanged(tmp_path: Path) -> None:
    fx.build(tmp_path, "P1")
    e = p1(tmp_path)
    assert "ad_blueprint.json" not in e["missing"] and e["exit"] is True


def test_ad_project_without_blueprint_stays_in_p1(tmp_path: Path) -> None:
    fx.build(tmp_path, "P1")
    mark_cf(tmp_path)
    e = p1(tmp_path)
    assert "ad_blueprint.json" in e["missing"] and e["exit"] is False
    assert stage_gate.evaluate(tmp_path)["current"] == "P1"


def test_invalid_blueprint_reports_errors(tmp_path: Path) -> None:
    fx.build(tmp_path, "P1")
    mark_cf(tmp_path)
    bad = dict(GOOD); bad["closing"] = dict(GOOD["closing"], text_source="generated")
    write_bp(tmp_path, bad)
    e = p1(tmp_path)
    assert e["exit"] is False and any("AB05" in p for p in e["problems"])


def test_valid_blueprint_passes_p1(tmp_path: Path) -> None:
    fx.build(tmp_path, "P1")
    mark_cf(tmp_path)
    write_bp(tmp_path, GOOD)
    e = p1(tmp_path)
    assert e["exit"] is True and "01_story/ad_blueprint.json" in e["found"]


def test_anti_ad_overlay_forbids_opening_overlay(tmp_path: Path) -> None:
    fx.build(tmp_path, "P1")
    mark_cf(tmp_path, anti_ad=True)
    bp = dict(GOOD, brand_exposure_mode="overlay_from_start", brand_first_s=0.0)
    write_bp(tmp_path, bp)
    assert any("AB11" in p for p in p1(tmp_path)["problems"])


def test_bridge_uses_ad_lint_not_drama_lint(tmp_path: Path) -> None:
    fx.build(tmp_path, "P1")
    mark_cf(tmp_path)
    p4 = stage_bridge._stage_spec("P4", "PROJ", False, is_ad=True)
    cmds = " ".join(p4["mandatory_commands"])
    assert "ad_lint.py" in cmds and "drama_rhythm_lint.py" not in cmds
    assert "--script PROJ/01_story/SCR.md" in cmds
    p1s = stage_bridge._stage_spec("P1", "PROJ", False, is_ad=True)
    assert any("ad_blueprint_check.py" in c for c in p1s["mandatory_commands"])
    base = stage_bridge._stage_spec("P4", "PROJ", True, is_ad=False)
    assert "drama_rhythm_lint.py" in " ".join(base["mandatory_commands"])
    assert stage_bridge._detect_is_ad(tmp_path) is True
