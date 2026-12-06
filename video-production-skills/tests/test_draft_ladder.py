"""Tests for draft-ladder enforcement (DES-28 D8 / enhancement W3)."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "video-preproduction-skills" / "scripts"))

from production.draft_ladder import enforce_draft_ladder, in_scope, load_policy  # noqa: E402
from production.models import ContractError  # noqa: E402
from cp2 import credit_spend  # noqa: E402


def _policy(tmp_path, policy):
    (tmp_path / "draft-policy.json").write_text(json.dumps(policy), encoding="utf-8")


def _review(tmp_path, clip, status, reason=None):
    (tmp_path / "drafts").mkdir(exist_ok=True)
    body = {"status": status}
    if reason:
        body["reason"] = reason
    (tmp_path / "drafts" / f"{clip}.review.json").write_text(json.dumps(body), encoding="utf-8")


def test_no_policy_is_open(tmp_path):
    assert enforce_draft_ladder(tmp_path, "S01-C01")["scope"] == "out"


def test_in_scope_without_review_blocks(tmp_path):
    _policy(tmp_path, {"clips": ["S01-C01"]})
    with pytest.raises(ContractError, match="no draft review"):
        enforce_draft_ladder(tmp_path, "S01-C01")
    assert enforce_draft_ladder(tmp_path, "S01-C02")["scope"] == "out"


def test_pass_and_waiver_paths(tmp_path):
    _policy(tmp_path, {"all": True})
    _review(tmp_path, "S01-C01", "pass")
    assert enforce_draft_ladder(tmp_path, "S01-C01")["draft"] == "pass"
    _review(tmp_path, "S01-C02", "draft_unsupported", reason="model has no resolution tiers")
    out = enforce_draft_ladder(tmp_path, "S01-C02")
    assert out["draft"] == "waived" and "no resolution" in out["reason"]


def test_waiver_requires_reason(tmp_path):
    _policy(tmp_path, {"all": True})
    _review(tmp_path, "S01-C01", "draft_unsupported")
    with pytest.raises(ContractError):
        enforce_draft_ladder(tmp_path, "S01-C01")


def test_final_attempt_cap_counts_only_non_draft(tmp_path):
    _policy(tmp_path, {"all": True, "max_final_attempts": 2})
    _review(tmp_path, "S01-C01", "pass")
    credit_spend.record(tmp_path, gen="S01-C01", credits=1, status="failed", ladder="draft")
    credit_spend.record(tmp_path, gen="S01-C01", credits=4, status="failed", ladder="final")
    assert enforce_draft_ladder(tmp_path, "S01-C01")["final_attempts"] == 1
    credit_spend.record(tmp_path, gen="S01-C01", credits=4, status="rejected", ladder="final")
    with pytest.raises(ContractError, match="final attempts"):
        enforce_draft_ladder(tmp_path, "S01-C01")
