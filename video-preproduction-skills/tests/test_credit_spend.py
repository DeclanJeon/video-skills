"""Tests for the per-generation credit spend ledger (DES-28 D5 / W1)."""
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "video-preproduction-skills" / "scripts"))

from cp2 import credit_spend  # noqa: E402


def test_record_appends_jsonl_and_auto_increments_attempt(tmp_path):
    row1 = credit_spend.record(tmp_path, gen="GEN-01", credits=12.5, status="succeeded",
                               model="seedance-2.5", duration_s=10.0, accepted_s=10.0)
    row2 = credit_spend.record(tmp_path, gen="GEN-01", credits=12.5, status="accepted",
                               accepted_s=0.0)
    row3 = credit_spend.record(tmp_path, gen="GEN-02", credits=8.0, status="failed")
    assert row1["attempt"] == 1 and row2["attempt"] == 2 and row3["attempt"] == 1
    lines = (tmp_path / "credit-spend.jsonl").read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 3
    for line in lines:
        assert json.loads(line)["schema"] == "credit-spend-v1"


def test_record_rejects_bad_input(tmp_path):
    with pytest.raises(ValueError):
        credit_spend.record(tmp_path, gen="", credits=1, status="succeeded")
    with pytest.raises(ValueError):
        credit_spend.record(tmp_path, gen="GEN-01", credits=-1, status="succeeded")
    with pytest.raises(ValueError):
        credit_spend.record(tmp_path, gen="GEN-01", credits=1, status="mystery")


def test_summary_computes_credits_per_accepted_second_and_deviation(tmp_path):
    estimate = {"estimate": {"value": 30.0, "status": "known"}, "unit": "credits"}
    (tmp_path / "credit-estimate-v1.json").write_text(json.dumps(estimate), encoding="utf-8")
    credit_spend.record(tmp_path, gen="GEN-01", credits=20.0, status="accepted", accepted_s=10.0)
    credit_spend.record(tmp_path, gen="GEN-02", credits=20.0, status="accepted", accepted_s=10.0)
    out = credit_spend.summary(tmp_path)
    assert out["credits_spent"] == 40.0
    assert out["accepted_seconds"] == 20.0
    assert out["credits_per_accepted_second"] == 2.0
    assert out["estimate"] == 30.0
    assert out["estimated_vs_actual_ratio"] == round((40.0 - 30.0) / 30.0, 4)
    assert out["per_gen"]["GEN-01"]["attempts"] == 1


def test_summary_handles_empty_and_unaccepted(tmp_path):
    out = credit_spend.summary(tmp_path)
    assert out["credits_spent"] == 0.0
    assert out["credits_per_accepted_second"] is None
    credit_spend.record(tmp_path, gen="GEN-01", credits=5.0, status="rejected")
    out2 = credit_spend.summary(tmp_path)
    assert out2["credits_per_accepted_second"] is None
    assert out2["estimated_vs_actual_ratio"] is None


def test_attempts_for_counts_per_gen(tmp_path):
    credit_spend.record(tmp_path, gen="GEN-01", credits=1, status="failed")
    credit_spend.record(tmp_path, gen="GEN-01", credits=1, status="succeeded")
    credit_spend.record(tmp_path, gen="GEN-02", credits=1, status="succeeded")
    assert credit_spend.attempts_for(tmp_path, "GEN-01") == 2
    assert credit_spend.attempts_for(tmp_path, "GEN-03") == 0
