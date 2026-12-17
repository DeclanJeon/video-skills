"""4회차: credit basis/snapshot split, balance states, unknown guard, spend coverage, badges."""
from __future__ import annotations
import json
from pathlib import Path
import pytest
import pre_fixtures as fx
from cp2 import credit_gate, credit_spend

pytestmark = pytest.mark.credit_gate

@pytest.fixture
def project(tmp_path: Path) -> Path:
    fx.build(tmp_path, "QA4", register=True)
    return tmp_path

def test_basis_snapshot_split_and_summary(project):
    rep = credit_gate.build_report(project, credits_per_clip=100, balance=500)
    credit_gate.write_report(project, rep)
    assert rep["approval_basis"]["line_items"][0]["known"] is True
    assert rep["basis_sha256"] == credit_gate.basis_sha256(rep)
    assert rep["balance_check"]["status"] == "sufficient"  # 500 >= 100*1.5
    assert rep["estimate_range"]["typical"] == 150.0
    assert rep["approval_id"].startswith("AP-VID · 100")
    assert len(rep["summary_lines"]) == 3 and "not a limit" in rep["summary_lines"][1]
    assert rep["summary_lines"][2].startswith("시간:")  # round 18 time line, outside approval_basis

def test_balance_four_states(project):
    assert credit_gate.balance_status(500, 100) == "sufficient"
    assert credit_gate.balance_status(120, 100) == "tight"
    assert credit_gate.balance_status(50, 100) == "exceeds"
    assert credit_gate.balance_status(None, 100) == "balance_unknown"
    assert credit_gate.balance_status(500, None) == "balance_unknown"

def test_balance_only_change_keeps_approval(project):
    credit_gate.write_report(project, credit_gate.build_report(project, credits_per_clip=12, balance=500))
    credit_gate.approve(project, "진행")
    assert credit_gate.check(project)["ok"]
    credit_gate.write_report(project, credit_gate.build_report(project, credits_per_clip=12, balance=400))
    assert credit_gate.check(project)["ok"]  # snapshot change only

def test_balance_worsening_requires_renotice(project):
    credit_gate.write_report(project, credit_gate.build_report(project, credits_per_clip=100, balance=500))
    credit_gate.approve(project, "진행")
    credit_gate.write_report(project, credit_gate.build_report(project, credits_per_clip=100, balance=10))
    out = credit_gate.check(project)
    assert not out["ok"] and "balance" in out["reason"]

def test_unknown_two_choices_recorded(project):
    rep = credit_gate.build_report(project)
    credit_gate.write_report(project, rep)
    assert rep["unknown_options"] == ["trial_first", "full_proceed"]
    credit_gate.approve(project, "시험 먼저", acknowledged_unknown="trial_first")
    rul = sorted((project / "00_brief").glob("RUL-*.md"))[-1].read_text(encoding="utf-8")
    assert "acknowledged_unknown: trial_first" in rul
    assert credit_gate.check(project)["ok"]

def test_observed_price_cache_feeds_next_report(project):
    credit_gate.record_observed_price(project, model="veo-fast", unit_price=9)
    rep = credit_gate.build_report(project, model="veo-fast")
    assert rep["estimate"]["status"] == "known" and "user_observed" in rep["per_clip"]["source"]

def test_line_items_mixed_and_delta(project):
    items = [{"stage": "draft", "model": "a", "unit": "credits", "unit_price": 2, "qty": 10, "known": True},
             {"stage": "final", "model": "b", "unit": "credits", "unit_price": 20, "qty": 2, "known": True}]
    credit_gate.write_report(project, credit_gate.build_report(project, credits_per_clip=10))
    rep = credit_gate.build_report(project, line_items=items)
    assert rep["estimate"]["value"] == 60.0
    assert rep["snapshot_context"]["delta_notice"].startswith("estimate delta +50")

def test_spend_idempotent_refund_coverage(project):
    credit_gate.write_report(project, credit_gate.build_report(project, credits_per_clip=10))
    credit_spend.record(project, gen="G1", credits=10, status="succeeded", idempotency_key="attempt:1", credits_source="receipt_exact")
    credit_spend.record(project, gen="G1", credits=10, status="succeeded", idempotency_key="attempt:1", credits_source="receipt_exact")
    credit_spend.record(project, gen="G1", credits=4, status="succeeded", kind="refund", credits_source="refunded")
    credit_spend.record(project, gen="G2", credits=None, status="submitted", credits_source="unknown")
    rows = credit_spend.read_rows(project)
    assert len(rows) == 3 and credit_spend.total_spent(project) == 6.0
    out = credit_spend.summary(project)
    assert out["coverage"]["unknown_credit_records"] == 1
    assert out["coverage"]["recorded_gens"] == 1
    assert out["deviation_recorded_only_ratio"] is not None

def test_gate_badges(project):
    badges = credit_gate.gate_badges(project)
    assert badges["AP-IMG"]["status"] == "needs_check"
    credit_gate.write_report(project, credit_gate.build_report(project, gate="AP-IMG", free_path="codex-imagen"))
    credit_gate.write_report(project, credit_gate.build_report(project, credits_per_clip=12))
    badges = credit_gate.gate_badges(project)
    assert badges["AP-IMG"]["status"] == "free_path"
    assert badges["AP-VID"]["status"] == "unapproved"
    credit_gate.approve(project, "진행")
    assert credit_gate.gate_badges(project)["AP-VID"]["status"] == "approved"
