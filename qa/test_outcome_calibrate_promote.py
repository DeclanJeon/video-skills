"""DES-61 D6: outcome ledger, power-based minimum n, threshold calibration and rule promotion (synthetic data with planted effects)."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(_ROOT / "scripts"), str(_ROOT / "genre-kb" / "tools")]

import direction_calibrate as cal  # noqa: E402
import outcome_ledger as ol  # noqa: E402
import rule_promote as rp  # noqa: E402

PLAN = cal.load_plan()


def rec(i, verdict="accepted", **kw):
    base = {"take_id": f"T{i}", "revision": 1, "cut": "S01-C01", "model": "veo", "genre": "drama", "project_id": "P1", "rule_ids": [], "reviewer_verdict": verdict,
            "observed": {}, "mismatch_codes": [], "regenerations": 0}
    return {**base, **kw}


# ---------------------------------------------------------------- ledger (D6-1, D6-2)
def test_append_reads_back_and_deduplicates_on_take_and_revision(tmp_path):
    r = rec(1, observed={"key_side": "left", "temp_K_est": None})
    assert ol.append(tmp_path, r) == "appended" and ol.append(tmp_path, r) == "duplicate"
    assert ol.append(tmp_path, {**r, "revision": 2}) == "appended"
    assert [x["revision"] for x in ol.read(tmp_path)] == [1, 2] and ol.read(tmp_path)[0]["observed"]["temp_K_est"] is None
    assert len((tmp_path / ol.LEDGER).read_text(encoding="utf-8").splitlines()) == 2


@pytest.mark.parametrize("bad,needle", [
    ({"video": "x"}, "not allowed"), ({"reviewer": "kim"}, "not allowed"), ({"note": "/home/declan/v.mp4"}, "looks like a path"),
    ({"note": "see https://youtu.be/x"}, "looks like a path"), ({"note": "mail a@b.co"}, "looks like a path"), ({"note": "take_final.mp4"}, "looks like a path"),
    ({"nested": {"path": "x"}}, "not allowed"), ({"reviewer_verdict": "maybe"}, "must be one of"), ({"regenerations": -1}, "non-negative"), ({"revision": "1"}, "integer"),
])
def test_records_with_personal_data_paths_or_bad_fields_are_refused_not_scrubbed(tmp_path, bad, needle):
    with pytest.raises(ValueError, match=needle):
        ol.append(tmp_path, rec(1, **bad))
    assert not (tmp_path / ol.LEDGER).exists()


def test_missing_required_fields_are_listed():
    assert "missing model" in " ".join(ol.validate({k: v for k, v in rec(1).items() if k != "model"}))


def test_from_review_joins_comparison_and_observations_without_paths():
    comparison = {"expect": {"light": {"key_side": "left"}}, "mismatches": [{"code": "dir_light_side"}, {"code": "dir_unmeasured"}, {"code": "dir_light_side"}]}
    observations = {"key_side": {"metric": "key_side", "value": "right"}, "temp_K_est": {"metric": "temp_K_est", "value": None, "status": "unmeasured"}}
    r = ol.from_review({"take_id": "T9", "verdict": "rejected", "reported_defects": ["rlm_light_flip"], "regenerations": 2}, comparison, observations,
                       cut="S01-C03", model="veo", genre="drama", project_id="P1", rule_ids=["LCM-EMO-04"])
    assert r["mismatch_codes"] == ["dir_light_side", "dir_unmeasured"] and r["observed"] == {"key_side": "right", "temp_K_est": None} and ol.validate(r) == []


def test_summary_counts_only(tmp_path):
    assert ol.summary(tmp_path) is None
    ol.append(tmp_path, rec(1, "rejected")); ol.append(tmp_path, rec(2))
    assert ol.summary(tmp_path)["takes"] == 2 and ol.summary(tmp_path)["rejected"] == 1 and ol.summary(tmp_path)["advisory"] is True


def test_stage_bridge_summary_key(tmp_path):
    sys.path.insert(0, str(_ROOT / "scripts"))
    import stage_bridge
    assert stage_bridge._outcome_ledger(None) is None and stage_bridge._outcome_ledger(tmp_path) is None
    ol.append(tmp_path, rec(1))
    assert stage_bridge._outcome_ledger(tmp_path)["takes"] == 1


# ---------------------------------------------------------------- power (D6-0)
def test_min_n_matches_the_textbook_values_and_grows_as_the_effect_shrinks():
    assert cal.min_n_per_group(0.5) == 63 and cal.min_n_per_group(0.8) == 25 and cal.min_n_per_group(0.2) == 393     # normal approximation
    ns = [cal.min_n_per_group(d) for d in (1.0, 0.8, 0.5, 0.3, 0.2)]
    assert ns == sorted(ns) and len(set(ns)) == 5
    assert cal.min_n_per_group(0.5, alpha=0.01) > cal.min_n_per_group(0.5) and cal.min_n_per_group(0.5, power=0.9) > cal.min_n_per_group(0.5)
    with pytest.raises(ValueError):
        cal.min_n_per_group(0)


def test_the_plan_is_pre_registered_and_labels_its_numbers_as_hypotheses():
    assert PLAN["version"] == 1 and PLAN["registered"] and "not a power calculation" in PLAN["disclosure"]
    assert PLAN["calibration"]["min_detectable_effect_d"] == 0.8


# ---------------------------------------------------------------- calibration (D6-3)
def labelled(n, shift, seed=1, model="veo", genre="drama", metric="m"):
    rng = np.random.default_rng(seed)
    rs = [rec(i, "rejected", observed={metric: float(rng.normal(shift, 1))}, model=model, genre=genre) for i in range(n)]
    rs += [rec(1000 + i, "accepted", observed={metric: float(rng.normal(0, 1))}, model=model, genre=genre) for i in range(n)]
    return rs


def test_a_planted_effect_recovers_its_threshold():
    res = cal.calibrate(labelled(60, 2.0), "m", run_id="r1")[0]
    assert res["calibration"] == "calibrated" and res["tolerance_basis"] == "calibrated:r1" and res["direction"] == ">="
    assert 0.2 < res["threshold"] < 1.8 and res["auc"] > 0.85 and res["perm_p"] < 0.01


def test_direction_follows_the_data():
    low = [rec(i, "rejected", observed={"m": float(v)}) for i, v in enumerate(np.random.default_rng(2).normal(-2, 1, 60))]
    ok = [rec(100 + i, "accepted", observed={"m": float(v)}) for i, v in enumerate(np.random.default_rng(3).normal(0, 1, 60))]
    assert cal.calibrate(low + ok, "m")[0]["direction"] == "<="


def test_below_min_n_calibration_is_deferred_even_with_a_perfect_split():
    res = cal.calibrate(labelled(10, 5.0), "m")[0]
    assert res["calibration"] == "deferred" and res["tolerance_basis"] == "uncalibrated" and "needs 25 labelled takes" in res["reason"] and "threshold" not in res


def test_null_data_is_not_calibrated():
    res = cal.calibrate(labelled(80, 0.0, seed=5), "m")[0]
    assert res["calibration"] == "deferred" and res["tolerance_basis"] == "uncalibrated" and "no usable separation" in res["reason"]


def test_strata_are_kept_apart_and_conditional_or_unmeasured_takes_are_ignored():
    mixed = labelled(60, 2.0, model="veo") + labelled(10, 2.0, model="kling")
    res = {r["model"]: r["calibration"] for r in cal.calibrate(mixed, "m")}
    assert res == {"kling": "deferred", "veo": "calibrated"}
    extra = [rec(5000, "conditional", observed={"m": 99.0}), rec(5001, "rejected", observed={"m": None}), rec(5002, "rejected", observed={"m": True})]
    base = cal.calibrate(labelled(60, 2.0), "m")[0]
    assert cal.calibrate(labelled(60, 2.0) + extra, "m")[0]["n_rejected"] == base["n_rejected"]


# ---------------------------------------------------------------- promotion (D6-4)
def planted(n_per_project=20, projects=("P1", "P2"), p_with=0.2, p_without=0.6, seed=11, rule="R1"):
    rng = np.random.default_rng(seed)
    out, i = [], 0
    for proj in projects:
        for _ in range(n_per_project):
            for uses, p in ((True, p_with), (False, p_without)):
                i += 1
                out.append(rec(i, "rejected" if rng.random() < p else "accepted", project_id=proj, rule_ids=[rule] if uses else ["R0"]))
    return out


def test_binary_statistic_equals_cliffs_delta_from_the_dES21_tool():
    import aggregate
    u = np.array([[1.0], [1.0], [0.0], [0.0], [0.0]])
    y = np.array([0.0, 0.0, 1.0, 1.0, 0.0])
    cliff = aggregate.cliff(y[u[:, 0] == 0][:, None], y[u[:, 0] == 1][:, None])[0]      # without minus with, as Cliff's delta
    assert rp.reduction(u, y)[0] == pytest.approx(cliff)


def test_a_planted_effect_is_promoted_I_to_P():
    res = {r["rule"]: r for r in rp.propose(planted(), PLAN_P)}
    assert res["R1"]["decision"] == "promote" and res["R1"]["to"] == "P" and res["R1"]["p_adj"] < 0.05 and res["R1"]["reject_rate_reduction"] > 0.3
    assert res["R0"]["decision"] == "hold"                                               # the control group's "rule" shows the opposite sign


PLAN_P = {**rp.load_plan(), "n_perm": 500}


def test_small_samples_single_projects_and_weak_effects_are_held_with_reasons():
    small = {r["rule"]: r for r in rp.propose(planted(n_per_project=6), PLAN_P)}
    assert small["R1"]["decision"] == "hold" and "needs 30 takes" in small["R1"]["reason"]
    one = {r["rule"]: r for r in rp.propose(planted(n_per_project=40, projects=("P1",)), PLAN_P)}
    assert one["R1"]["decision"] == "hold" and "project(s)" in one["R1"]["reason"]
    weak = {r["rule"]: r for r in rp.propose(planted(p_with=0.5, p_without=0.52, seed=4), PLAN_P)}
    assert weak["R1"]["decision"] == "hold" and "no family-wise significant reduction" in weak["R1"]["reason"]


def test_P_to_V_needs_more_data_more_projects_and_a_big_enough_effect():
    data = planted(n_per_project=40, projects=("P1", "P2"))
    assert {r["rule"]: r for r in rp.propose(data, PLAN_P, {"R1": "P"})}["R1"]["decision"] == "hold"                     # 2 projects, needs 3
    data3 = planted(n_per_project=25, projects=("P1", "P2", "P3"))
    r = {x["rule"]: x for x in rp.propose(data3, PLAN_P, {"R1": "P"})}["R1"]
    assert r["decision"] == "promote" and r["to"] == "V"
    modest = planted(n_per_project=60, projects=("P1", "P2", "P3"), p_with=0.45, p_without=0.55, seed=3)
    r = {x["rule"]: x for x in rp.propose(modest, PLAN_P, {"R1": "P"})}["R1"]
    assert r["decision"] == "hold"
    assert {x["rule"]: x for x in rp.propose(data3, PLAN_P, {"R1": "V"})}["R1"]["reason"] == "already V"


def test_comparisons_never_cross_a_model_genre_stratum():
    a = planted(n_per_project=20)
    b = [{**r, "model": "kling", "take_id": "K" + r["take_id"], "reviewer_verdict": "accepted"} for r in planted(n_per_project=20, seed=12)]
    res = [r for r in rp.propose(a + b, PLAN_P) if r["rule"] == "R1"]
    assert {r["model"] for r in res} == {"veo", "kling"} and {r["model"]: r["decision"] for r in res}["veo"] == "promote"
    assert {r["model"]: r["decision"] for r in res}["kling"] == "hold"


def test_null_data_rarely_promotes_anything_familywise():
    plan = {**rp.load_plan(), "n_perm": 200}
    false = 0
    for s in range(60):
        rng = np.random.default_rng(100 + s)
        rs = [rec(i, "rejected" if rng.random() < 0.4 else "accepted", project_id=f"P{i % 3}", rule_ids=[r for r in ("A", "B", "C", "D") if rng.random() < 0.5]) for i in range(150)]
        false += any(r["decision"] == "promote" for r in rp.propose(rs, plan))
    assert false / 60 <= 0.1                                                              # alpha 0.05 family-wise; the bound leaves room for sampling noise


def test_nothing_is_edited_by_the_proposal(tmp_path):
    before = {p.name: p.read_bytes() for p in (_ROOT / "video-preproduction-skills/performance-director/references").glob("*.csv")}
    rp.propose(planted(), PLAN_P)
    assert before == {p.name: p.read_bytes() for p in (_ROOT / "video-preproduction-skills/performance-director/references").glob("*.csv")}
