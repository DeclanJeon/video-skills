"""DES-71 §2.6b: the `script` endpoint ends the pipeline at QA1 and never allows production entry."""
from __future__ import annotations

import sys
from pathlib import Path

PRE = Path(__file__).resolve().parents[1]
ROOT = PRE.parent
sys.path[:0] = [str(PRE / "scripts"), str(ROOT / "qa")]

import pre_fixtures as fx  # noqa: E402
from cp2 import stage_gate  # noqa: E402


def test_script_horizon_ends_at_qa1(tmp_path):
    fx.build(tmp_path, "P0")
    g = stage_gate.evaluate(tmp_path, goal="final", endpoint="script")
    assert g["required"] == ["P0", "P1", "QA1"]
    assert g["stages"]["P2"]["skipped"] == "endpoint" and g["stages"]["QA4"]["required"] is False
    assert g["current"] == "P1"


def test_complete_script_is_not_pre_complete(tmp_path):
    fx.build(tmp_path, "QA1", register=True)
    g = stage_gate.evaluate(tmp_path, goal="final", endpoint="script")
    assert g["current"] is None and g["pre_complete"] is False
    assert any("script endpoint" in b for b in g["entry_blockers"])
    assert not any("ledger.json missing" in b for b in g["entry_blockers"])


def test_full_endpoint_unchanged(tmp_path):
    fx.build(tmp_path, "QA1", register=True)
    g = stage_gate.evaluate(tmp_path, goal="final", endpoint="full")
    assert g["current"] == "P2" and not any("script endpoint" in b for b in g["entry_blockers"])
