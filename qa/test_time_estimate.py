"""18회차: 시간 계측·추정·진행 보고 (경고 모드, 승인 게이트 차단 아님)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

import pre_fixtures as fx
from cp2 import credit_gate, model_facts, time_estimate as te


def rec(i, elapsed_s, *, phase="succeeded", model="m1", width=1280, height=720, duration_s=5):
    return {"id": f"A{i}", "phase": phase, "model": model, "width": width, "height": height,
            "duration_s": duration_s,
            "reserved_at": "2026-12-18T00:00:00+00:00",
            "terminal_observed_at": f"2026-12-18T00:{elapsed_s // 60:02d}:{elapsed_s % 60:02d}+00:00"}


def test_history_quartiles_with_sample_guard():
    records = [rec(i, 60 + i * 10) for i in range(12)]  # 60..170s
    out = te.estimate_generation(records, model="m1", width=1280, height=720, duration_s=5)
    assert out["status"] == "history" and out["sample_count"] == 12
    assert out["low_s"] < out["typical_s"] < out["high_s"]
    assert "큐 대기 포함" in out["basis"]


def test_below_guard_falls_back_to_model_facts_low_confidence():
    registry = {"ttl_days": 30, "facts": {"typical_generation_s": {
        "value": 240, "status": "verified", "source": "provider docs",
        "verified_at": "2026-12-01"}}}
    fallback = model_facts.typical_generation(registry)
    assert fallback["confidence"] == "low" and fallback["source"] == "provider docs"
    out = te.estimate_generation([rec(0, 60)], model="m1", fallback=fallback)
    assert out["status"] == "fallback" and out["confidence"] == "low"
    assert out["typical_s"] == 240 and out["sample_count"] == 1
    assert "신뢰도 low" in out["basis"] and "2026-12-01" in out["basis"]


def test_no_history_no_fallback_is_unknown_not_invented():
    out = te.estimate_generation([], model="m1")
    assert out["status"] == "unknown" and out["typical_s"] is None
    assert "추정 불가" in out["basis"]


def test_exclusions_duplicate_reversal_failure_missing():
    records = [rec(i, 120) for i in range(10)]
    records.append(rec(0, 120))  # duplicate id
    bad = rec(99, 120); bad["terminal_observed_at"] = "2026-12-17T23:59:00+00:00"  # reversal
    records.append(bad)
    records.append(rec(100, 30, phase="remote_failed"))
    records.append(rec(101, 30, phase="cancelled"))
    missing = rec(102, 120); missing["reserved_at"] = None
    records.append(missing)
    samples, excluded = te.collect_samples(records)
    assert len(samples) == 10
    assert excluded == {"duplicate": 1, "missing_timestamp": 1, "clock_reversal": 1,
                        "failed_or_cancelled": 2, "not_terminal": 0}


def test_attempt_dict_shape_from_production_state():
    record = {"id": "A1", "phase": "downloaded",
              "reserved_at": "2026-12-18T00:00:00+00:00",
              "observed_at": "2026-12-18T00:10:00+00:00",
              "terminal_observed_at": "2026-12-18T00:03:00+00:00",
              "prepared": {"duration_s": 5, "capability": {"model": "m1", "width": 1280, "height": 720}}}
    samples, _ = te.collect_samples([record])
    assert samples[0]["elapsed_s"] == 180  # terminal, not download time


def test_critical_path_band_chain_plus_slots():
    cuts = [{"id": f"C{i}", "chain_from": f"C{i-1}" if 0 < i < 4 else None} for i in range(10)]
    band = te.critical_path_band(cuts, per_cut_low_s=60, per_cut_typical_s=120,
                                 per_cut_high_s=180, max_active=3)
    assert band["longest_chain"] == 4 and band["independent_cuts"] == 6
    assert band["low_waves"] == 4  # max(4, ceil(10/3))
    assert band["high_waves"] == 6  # 4 + ceil(6/3)
    assert band["low_s"] == 240 and band["high_s"] == 1080


def test_critical_path_missing_edge_and_unknown_slots_warn():
    band = te.critical_path_band([{"id": "C1", "chain_from": "GHOST"}, {"id": "C2"}],
                                 per_cut_low_s=60, per_cut_typical_s=60, per_cut_high_s=60)
    assert any("missing" in w for w in band["warnings"])
    assert any("max_active unknown" in w for w in band["warnings"])
    no_edges = te.critical_path_band([{"id": "C1"}, {"id": "C2"}],
                                     per_cut_low_s=60, per_cut_typical_s=60,
                                     per_cut_high_s=60, max_active=2)
    assert any("no chain_from" in w for w in no_edges["warnings"])


def test_render_estimate_needs_measured_previous_and_is_a_band():
    assert te.estimate_render(width=1920, height=1080, duration_s=60)["status"] == "unknown"
    out = te.estimate_render(width=1920, height=1080, duration_s=120,
                             previous={"width": 1920, "height": 1080, "duration_s": 60,
                                       "elapsed_s": 300})
    assert out["status"] == "calibrated"
    assert out["low_s"] == pytest.approx(420) and out["high_s"] == pytest.approx(900)
    assert "typical_s" not in out  # band only, no point estimate


def test_progress_template_fixed_and_eta_never_invented():
    line = te.format_progress(completed_cuts=5, total_cuts=12,
                              started_at="2026-12-18T00:00:00+00:00",
                              now="2026-12-18T00:08:00+00:00")
    assert line == "12컷 중 5컷 완료, 8분 경과, 남은 시간 미산출"
    assert te.should_report(completed_cuts=5, last_reported_completed=4)
    assert not te.should_report(completed_cuts=5, last_reported_completed=5)


@pytest.fixture
def project(tmp_path: Path) -> Path:
    fx.build(tmp_path, "QA4", register=True)
    return tmp_path


def test_credit_report_time_block_outside_approval_basis(project):
    history = [rec(i, 120) for i in range(12)]
    rep = credit_gate.build_report(project, credits_per_clip=100, balance=500,
                                   time_history=history, max_active=2)
    assert "time_estimate" in rep and "time_estimate" not in rep["approval_basis"]
    assert rep["basis_sha256"] == credit_gate.basis_sha256(rep)
    assert any(line.startswith("시간:") for line in rep["summary_lines"])
    # Changing only the time estimate must not invalidate the approval.
    credit_gate.write_report(project, rep)
    credit_gate.approve(project, "진행")
    rep2 = credit_gate.build_report(project, credits_per_clip=100, balance=500,
                                    time_history=[], max_active=2)
    credit_gate.write_report(project, rep2)
    assert credit_gate.check(project)["ok"]
    assert "추정 불가" in rep2["time_estimate"]["summary_line"]


def test_model_facts_template_has_typical_generation():
    assert "typical_generation_s" in model_facts.TEMPLATE["facts"]
    assert model_facts.typical_generation({"facts": {}}) is None
