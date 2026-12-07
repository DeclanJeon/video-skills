"""DES-36 §8.3 acceptance tests 22-25: estimated-credit notice and user approval before GEN."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

import pytest

import pre_fixtures as fx
from cp2 import credit_gate
from cp2.ledger import Ledger

ROOT = Path(__file__).resolve().parents[1]
CLI = [sys.executable, str(ROOT / "scripts/credit_estimate.py")]
pytestmark = pytest.mark.credit_gate


def cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([*CLI, *args], capture_output=True, text=True)


@pytest.fixture
def project(tmp_path: Path) -> Path:
    fx.build(tmp_path, "QA4", register=True)
    return tmp_path


# ---- 22: no report / no approval -> blocked; report content
def test_no_report_blocks_submission(project: Path) -> None:
    assert credit_gate.check(project)["ok"] is False
    assert cli("check", "--project", str(project)).returncode == 2


def test_report_lists_targets_model_unit_basis_and_balance(project: Path) -> None:
    proc = cli("report", "--project", str(project), "--model", "veo-fast", "--credits-per-clip", "12",
               "--price-source", "gflow models --json", "--unit", "credits", "--balance", "500", "--balance-source", "gflow credits")
    rep = json.loads(proc.stdout)["report"]
    assert rep["targets"]["gen_count"] == 1 and rep["targets"]["cut_count"] == 2
    assert rep["model"] == "veo-fast" and rep["unit"] == "credits"
    assert rep["per_clip"] == {"value": 12.0, "source": "gflow models --json"}
    assert rep["estimate"]["status"] == "known" and rep["estimate"]["value"] == 12.0
    assert rep["balance"]["value"] == 500.0
    assert rep["retry"]["attempts_assumed"] is None and rep["retry"]["extra_per_attempt"] == 12.0
    assert not credit_gate.check(project)["ok"]                      # report alone is not approval


# ---- 23: unknown price is never invented
def test_unknown_price_is_reported_as_unknown_with_reason(project: Path) -> None:
    rep = json.loads(cli("report", "--project", str(project)).stdout)["report"]
    assert rep["estimate"]["status"] == "unknown" and rep["estimate"]["value"] is None
    assert rep["estimate"]["reason"] and rep["estimate"]["how_to_check"]
    assert rep["per_clip"]["value"] is None


def test_price_from_model_facts_is_used_with_its_source(project: Path) -> None:
    facts = project / "06_prompt/model-facts.json"
    facts.write_text(json.dumps({"facts": {"pricing": {"value": {"credits_per_clip": 7, "unit": "credits"}}}}), encoding="utf-8")
    hdr = project / "04_board/index-header.json"
    data = json.loads(hdr.read_text(encoding="utf-8"))
    data["model_facts_ref"] = "06_prompt/model-facts.json"
    hdr.write_text(json.dumps(data), encoding="utf-8")
    rep = credit_gate.build_report(project)
    assert rep["estimate"]["value"] == 7.0 and rep["per_clip"]["source"].startswith("model-facts:")


# ---- 24: approval recorded, bound to the report, no re-approval, no caps
def test_approval_is_recorded_in_ledger_and_unblocks(project: Path) -> None:
    cli("report", "--project", str(project), "--credits-per-clip", "12")
    out = cli("approve", "--project", str(project), "--statement", "예상 12 크레딧 확인했고 진행해")
    assert out.returncode == 0, out.stderr
    rul = json.loads(out.stdout)["rul"]
    book = Ledger.load(project)
    assert book.status(rul) == "current"
    text = (project / json.loads(out.stdout)["path"]).read_text(encoding="utf-8")
    assert "예상 12 크레딧 확인했고 진행해" in text and "credit_report_sha256:" in text and "approved_at:" in text
    assert credit_gate.check(project)["ok"] is True
    for _ in range(3):                                               # retries / regeneration need no new approval
        assert credit_gate.check(project)["ok"] is True


def test_approval_requires_the_users_statement(project: Path) -> None:
    cli("report", "--project", str(project), "--credits-per-clip", "12")
    assert cli("approve", "--project", str(project), "--statement", "   ").returncode == 2
    assert credit_gate.check(project)["ok"] is False


def test_changing_the_report_invalidates_the_approval(project: Path) -> None:
    cli("report", "--project", str(project), "--credits-per-clip", "12")
    cli("approve", "--project", str(project), "--statement", "진행")
    cli("report", "--project", str(project), "--credits-per-clip", "30")       # new estimate shown -> new approval needed
    assert credit_gate.check(project)["ok"] is False


def test_unknown_estimate_can_still_be_approved_after_the_user_is_told(project: Path) -> None:
    rep = json.loads(cli("report", "--project", str(project)).stdout)["report"]
    assert rep["estimate"]["status"] == "unknown"
    assert cli("approve", "--project", str(project), "--statement", "단가 모르는 것 알고 진행").returncode == 0
    assert credit_gate.check(project)["ok"] is True


def test_free_path_is_only_valid_for_images(project: Path) -> None:
    assert cli("report", "--project", str(project), "--gate", "AP-VID", "--free-path", "x").returncode == 2
    assert cli("report", "--project", str(project), "--gate", "AP-AUD", "--free-path", "x").returncode == 2
    assert credit_gate.check(project)["ok"] is False


def test_free_path_needs_no_approval_but_records_the_reason(tmp_path: Path) -> None:
    fx.build(tmp_path, "QA4", register=True)
    rep = json.loads(cli("report", "--project", str(tmp_path), "--gate", "AP-IMG", "--free-path", "codex-imagen (no paid credits)").stdout)["report"]
    assert rep["estimate"]["status"] == "not_applicable"
    assert credit_gate.check(tmp_path, gate="AP-IMG")["ok"] is True


def test_approval_is_per_gate(project: Path) -> None:
    cli("report", "--project", str(project), "--credits-per-clip", "12")
    cli("approve", "--project", str(project), "--statement", "영상 진행")
    assert credit_gate.check(project, gate="AP-VID")["ok"] is True
    assert credit_gate.check(project, gate="AP-AUD")["ok"] is False


# ---- 25: spend is only reported
def test_actual_spend_reports_deviation_without_halting(project: Path) -> None:
    cli("report", "--project", str(project), "--credits-per-clip", "10")
    near = json.loads(cli("actual", "--project", str(project), "--spent", "11").stdout)
    assert near["halted"] is False and "notice" not in near
    far = json.loads(cli("actual", "--project", str(project), "--spent", "40").stdout)
    assert far["halted"] is False and "reported only" in far["notice"]
    assert cli("actual", "--project", str(project), "--spent", "40").returncode == 0


# ---- production reserve is gated (fail closed)
def test_production_reserve_requires_approval(project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    sys.path.insert(0, str(ROOT / "video-production-skills"))
    from production.credit import require_credit_approval
    from production.models import ContractError
    with pytest.raises(ContractError):
        require_credit_approval(project)
    cli("report", "--project", str(project), "--credits-per-clip", "12")
    cli("approve", "--project", str(project), "--statement", "진행")
    assert require_credit_approval(project)["ok"] is True
    monkeypatch.setenv("CP2_CREDIT_GATE", "off")
    assert require_credit_approval(project)["disabled"] is True


def test_cli_reserve_calls_the_credit_gate() -> None:
    src = (ROOT / "video-production-skills/production/cli.py").read_text(encoding="utf-8")
    body = src[src.index("def reserve_attempt"):]
    assert body.index("require_credit_approval") < body.index("ProjectStore(ledger)")


# ---- DES-37: the estimate is made for one frozen generation manifest
GMF = "generation-manifest-v1.json"


def _sha(path: Path) -> str:
    import hashlib
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_report_records_the_manifest_it_was_made_for(project: Path) -> None:
    (project / GMF).write_text('{"frozen": 1}', encoding="utf-8")
    rep = json.loads(cli("report", "--project", str(project), "--credits-per-clip", "12").stdout)["report"]
    assert rep["gmf_sha256"] == _sha(project / GMF)


def test_report_without_a_manifest_carries_no_binding(project: Path) -> None:
    rep = json.loads(cli("report", "--project", str(project), "--credits-per-clip", "12").stdout)["report"]
    assert "gmf_sha256" not in rep


def test_approval_is_void_when_the_manifest_is_refrozen_after_the_estimate(project: Path) -> None:
    (project / GMF).write_text('{"frozen": 1}', encoding="utf-8")
    cli("report", "--project", str(project), "--credits-per-clip", "12")
    cli("approve", "--project", str(project), "--statement", "진행")
    assert credit_gate.check(project)["ok"] is True
    (project / GMF).write_text('{"frozen": 2}', encoding="utf-8")          # a different set of inputs is now frozen
    verdict = credit_gate.check(project)
    assert verdict["ok"] is False and "manifest" in verdict["reason"]
    cli("report", "--project", str(project), "--credits-per-clip", "12")   # show the new estimate...
    assert credit_gate.check(project)["ok"] is False                       # ...it still needs a new approval
    cli("approve", "--project", str(project), "--statement", "다시 진행")
    assert credit_gate.check(project)["ok"] is True


def test_a_report_made_before_the_manifest_existed_is_not_accepted_afterwards(project: Path) -> None:
    cli("report", "--project", str(project), "--credits-per-clip", "12")
    cli("approve", "--project", str(project), "--statement", "진행")
    (project / GMF).write_text('{"frozen": 1}', encoding="utf-8")
    assert credit_gate.check(project)["ok"] is False


def test_manifest_binding_applies_only_to_video_generation(tmp_path: Path) -> None:
    fx.build(tmp_path, "QA4", register=True)
    (tmp_path / GMF).write_text('{"frozen": 1}', encoding="utf-8")
    cli("report", "--project", str(tmp_path), "--gate", "AP-IMG", "--free-path", "codex-imagen (no paid credits)")
    assert credit_gate.check(tmp_path, gate="AP-IMG")["ok"] is True


def test_manifest_name_matches_the_production_guard() -> None:
    sys.path.insert(0, str(ROOT / "video-production-skills"))
    from production.gmf import GMF_NAME
    assert credit_gate.GMF_NAME == GMF_NAME == GMF


# ---- found in the full-chain rehearsal: the cost notice named the facts FILE ('model-facts'), not the model
def _facts_file(project: Path, model: str | None) -> None:
    body = {"facts": {"pricing": {"value": {"credits_per_clip": 7, "unit": "credits"}}}}
    if model:
        body["model"] = model
    (project / "06_prompt/model-facts.json").write_text(json.dumps(body), encoding="utf-8")
    hdr = project / "04_board/index-header.json"
    data = json.loads(hdr.read_text(encoding="utf-8"))
    data["model_facts_ref"] = "06_prompt/model-facts.json"
    data.pop("model", None)
    hdr.write_text(json.dumps(data), encoding="utf-8")


def test_the_cost_notice_names_the_model_from_the_facts_file(project: Path) -> None:
    _facts_file(project, "veo-fast")
    assert credit_gate.build_report(project)["model"] == "veo-fast"


def test_an_explicit_header_model_still_wins(project: Path) -> None:
    _facts_file(project, "veo-fast")
    hdr = project / "04_board/index-header.json"
    data = json.loads(hdr.read_text(encoding="utf-8"))
    data["model"] = "header-model"
    hdr.write_text(json.dumps(data), encoding="utf-8")
    assert credit_gate.build_report(project)["model"] == "header-model"


def test_without_any_model_name_the_notice_says_unknown_instead_of_a_file_name(project: Path) -> None:
    _facts_file(project, None)
    report = credit_gate.build_report(project)
    assert report["model"] is None and report["model"] != "model-facts"


# ---- W1-3: optional budget cap and paid retry cap (DES-28 D5)
def test_budget_cap_blocks_when_recorded_spend_reaches_cap(project: Path) -> None:
    from cp2 import credit_spend
    proc = cli("report", "--project", str(project), "--credits-per-clip", "12", "--budget-cap", "20")
    assert proc.returncode == 0, proc.stderr
    rep = json.loads(proc.stdout)["report"]
    assert rep["limits"]["budget_cap"] == 20.0
    cli("approve", "--project", str(project), "--statement", "상한 20 확인")
    assert credit_gate.check(project)["ok"] is True
    credit_spend.record(project, gen="S01-C01", credits=12.0, status="succeeded")
    assert credit_gate.check(project)["ok"] is True                        # 12 < 20
    credit_spend.record(project, gen="S01-C02", credits=8.0, status="succeeded")
    out = credit_gate.check(project)
    assert out["ok"] is False and "budget_cap_exceeded" in out["reason"]   # 20 >= 20


def test_retry_cap_blocks_only_that_gen(project: Path) -> None:
    from cp2 import credit_spend
    cli("report", "--project", str(project), "--credits-per-clip", "12", "--max-retries-per-cut", "2")
    cli("approve", "--project", str(project), "--statement", "재시도 상한 2 확인")
    credit_spend.record(project, gen="S01-C01", credits=12.0, status="failed")
    credit_spend.record(project, gen="S01-C01", credits=12.0, status="failed")
    out = credit_gate.check(project, gen="S01-C01")
    assert out["ok"] is False and "paid_retry_cap_exceeded" in out["reason"]
    assert credit_gate.check(project, gen="S01-C02")["ok"] is True         # other cuts unaffected
    assert credit_gate.check(project)["ok"] is True                        # no gen -> no retry check


def test_report_rejects_invalid_limits(project: Path) -> None:
    assert cli("report", "--project", str(project), "--credits-per-clip", "12", "--budget-cap", "0").returncode == 2
    assert cli("report", "--project", str(project), "--credits-per-clip", "12", "--max-retries-per-cut", "0").returncode == 2


def test_pricing_per_second_and_resolution_multiplier_in_report(project: Path) -> None:
    facts = project / "06_prompt/model-facts.json"
    facts.write_text(json.dumps({"facts": {"pricing": {"value": {
        "credits_per_clip": 10, "per_second": 0.5, "unit": "credits",
        "resolution_multiplier": {"480p": 0.5, "1080p": 1.5}}}}}), encoding="utf-8")
    hdr = project / "04_board/index-header.json"
    data = json.loads(hdr.read_text(encoding="utf-8"))
    data["model_facts_ref"] = "06_prompt/model-facts.json"
    hdr.write_text(json.dumps(data), encoding="utf-8")
    import csv as _csv
    rows = list(_csv.DictReader((project / "04_board/index.csv").open(encoding="utf-8-sig")))
    durations = [float(r.get("duration_s") or 0) for r in rows if r.get("duration_s")]
    rep = credit_gate.build_report(project)
    if durations:
        mean = sum(durations) / len(durations)
        assert rep["per_clip"]["value"] == round(10 + 0.5 * mean, 4)
    rep480 = credit_gate.build_report(project, resolution="480p")
    if durations:
        assert rep480["per_clip"]["value"] == round((10 + 0.5 * mean) * 0.5, 4)
