"""Tests for scripts/quality_gap.py (DES-67 DQP-01..09 / quality-gap-v1)."""
from __future__ import annotations

import copy
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "quality_gap.py"
CORPUS_COMPARE = ROOT / "scripts" / "corpus_compare.py"
REAL_PROFILE = ROOT / "genre-kb" / "profiles" / "romance_fantasy.yaml"
BEGIN = "<!-- DES-67:DQP:BEGIN -->"
END = "<!-- DES-67:DQP:END -->"


def base_analysis(ident: str = "own_01", label: str = "own") -> dict:
    return {
        "schema": "reverse-analysis-v1",
        "id": ident,
        "label": label,
        "source": f"/tmp/{ident}.mp4",
        "meta": {"duration_s": 80.0},
        "audio": {
            "measured": True,
            "silence_ratio": 0.06,
            "voiced_ratio": 0.8,
            "mean_db": -26.0,
            "max_db": -4.0,
            "dynamic_range_db": 29.0,
            "onset_rate_per_min": 50.0,
            "tempo_bpm_estimate": 230.0,
        },
        "asr": {"model": None, "segments": None},
        "shots": [],
        "rhythm": {
            "shot_count": 10,
            "asl_s": 2.8,
            "median_s": 2.0,
            "p10_s": 1.0,
            "p90_s": 5.0,
            "max_s": 7.0,
            "frac_lt_1s": 0.2,
            "frac_lt_2_5s": 0.6,
            "frac_lt_4s": 0.8,
            "frac_gt_8s": 0.04,
            "cuts_per_min": 20.0,
            "hook_first_15s_shots": 6,
            "hook_first_15s_asl": 2.9,
        },
        "size_mix": {"ECU/CU": 2, "MCU": 3, "WS/EIS": 4, "NOFACE/insert": 1},
        "color": {
            "mean_luma": 69.0,
            "mean_sat": 98.0,
            "mean_warmth": 0.05,
            "mean_contrast": 45.0,
            "mean_colorfulness": 28.0,
        },
        "motion": {
            "mean_diff": 4.5,
            "p50_diff": 3.0,
            "p90_diff": 9.0,
            "static_ratio": 0.33,
            "high_motion_ratio": 0.07,
        },
    }


def animatic_analysis(ident: str = "anim1") -> dict:
    return {
        "schema": "animatic-analysis-v1",
        "analysis_mode": "animatic",
        "source_build": "06_animatic/v01/build.json",
        "rhythm": {
            "shot_count": 10,
            "asl_s": 2.8,
            "median_s": 2.5,
            "p10_s": 1.2,
            "p90_s": 4.5,
            "max_s": 6.0,
            "frac_lt_1s": 0.1,
            "frac_lt_2_5s": 0.6,
            "frac_lt_4s": 0.8,
            "frac_gt_8s": 0.0,
            "cuts_per_min": 20.0,
            "hook_first_15s_shots": 6,
            "hook_first_15s_asl": 2.9,
        },
        "cuts": [{"cut": "S01-C01", "t_start_s": 0.0, "t_end_s": 2.8}],
        "available_metrics": [
            "asl_s",
            "frac_lt_2_5s",
            "cuts_per_min",
            "hook_first_15s_shots",
            "hook_first_15s_asl",
        ],
        "unmeasured_reason": {
            "cu_share": "not_applicable_animatic",
            "mean_luma": "not_applicable_animatic",
            "mean_sat": "not_applicable_animatic",
            "mean_warmth": "not_applicable_animatic",
            "mean_motion_diff": "not_applicable_animatic",
            "static_ratio": "not_applicable_animatic",
            "silence_ratio": "not_applicable_animatic",
            "dynamic_range_db": "not_applicable_animatic",
            "onset_rate_per_min": "not_applicable_animatic",
        },
    }


def write_json(path: Path, data) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


def write_profile_with_wpm(path: Path) -> Path:
    text = REAL_PROFILE.read_text(encoding="utf-8")
    needle = "  onset_rate_per_min:"
    idx = text.index(needle)
    eol = text.index("\n", idx) + 1
    wpm_line = (
        "  wpm_over_video: {target: 80, band: [70, 90], n: 5, "
        "source: CR-AWARDED-2026, cohort: test}\n"
    )
    path.write_text(text[:eol] + wpm_line + text[eol:], encoding="utf-8")
    return path


def run(*args: str):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def check_json(tmp_path: Path, analysis_data, *extra: str, profile: Path = REAL_PROFILE):
    apath = write_json(tmp_path / "analysis.json", analysis_data)
    res = run("check", "--analysis", str(apath), "--profile", str(profile), "--json", *extra)
    assert res.returncode in (0, 2), res.stderr
    return res, json.loads(res.stdout)


def codes(payload: dict) -> list[str]:
    return [f["code"] for f in payload["findings"]]


def test_within_band_reference_and_optional(tmp_path: Path):
    res, payload = check_json(tmp_path, base_analysis())
    assert res.returncode == 0
    assert payload["schema"] == "quality-gap-v1"
    assert payload["profile_id"] == "romance_fantasy"
    assert payload["analysis_ids"] == ["own_01"]
    assert payload["analysis_mode"] == "final"
    assert payload["assessment"] == "measured"
    assert payload["metrics"]["asl_s"]["status"] == "within_band"
    assert payload["metrics"]["asl_s"]["distance"] == 0.0
    # wpm has no band in seed profile -> optional_unmeasured, never DQP-09.
    assert payload["metrics"]["wpm_over_video"]["status"] == "optional_unmeasured"
    assert payload["metrics"]["wpm_over_video"]["optional"] is True
    # cu_only_share is always reference_only and excluded from summary.
    assert payload["metrics"]["cu_only_share"]["status"] == "reference_only"
    assert payload["metrics"]["cu_only_share"]["reference_only"] is True
    assert payload["metrics"]["cu_only_share"]["own_value"] == pytest_approx(0.2)
    assert payload["summary"] == {
        "below": 0, "above": 0, "within": 14, "unmeasured": 0, "optional_unmeasured": 1,
    }
    assert payload["findings"] == []


def pytest_approx(value):
    import pytest

    return pytest.approx(value)


def test_below_and_above_and_distance(tmp_path: Path):
    data = base_analysis()
    data["rhythm"]["asl_s"] = 3.7  # above [2.5175, 3.2]
    data["color"]["mean_luma"] = 50.0  # below [59.525, 80.6]
    _, payload = check_json(tmp_path, data)
    asl = payload["metrics"]["asl_s"]
    luma = payload["metrics"]["mean_luma"]
    assert asl["status"] == "above_band"
    assert asl["distance"] > 0
    expected = (3.7 - 3.2) / (3.2 - 2.5175)
    assert abs(asl["distance"] - expected) < 1e-5
    assert luma["status"] == "below_band"
    assert luma["distance"] > 0


def test_dqp01_rhythm_two_outside_and_hook_excluded(tmp_path: Path):
    data = base_analysis()
    data["rhythm"]["asl_s"] = 3.7
    data["rhythm"]["frac_lt_2_5s"] = 0.30
    # only 1 outside -> no DQP-01
    one = base_analysis()
    one["rhythm"]["asl_s"] = 3.7
    _, p1 = check_json(tmp_path, one)
    assert "DQP-01" not in codes(p1)
    # 2 outside -> DQP-01
    _, p2 = check_json(tmp_path, data)
    assert "DQP-01" in codes(p2)
    f = [x for x in p2["findings"] if x["code"] == "DQP-01"][0]
    assert "asl_s" in f["metric"] and "frac_lt_2_5s" in f["metric"]
    assert f["severity"] == "warning"
    # hooks outside never join DQP-01; DQP-07 is dedicated.
    hook = base_analysis()
    hook["rhythm"]["hook_first_15s_shots"] = 20
    hook["rhythm"]["hook_first_15s_asl"] = 12.0
    _, p3 = check_json(tmp_path, hook)
    assert "DQP-01" not in codes(p3)
    assert codes(p3).count("DQP-07") == 1


def test_dqp02_cu_share(tmp_path: Path):
    data = base_analysis()
    data["size_mix"] = {"ECU/CU": 8, "MCU": 1, "WS/EIS": 1}
    _, payload = check_json(tmp_path, data)
    assert payload["metrics"]["cu_share"]["status"] == "above_band"
    assert "DQP-02" in codes(payload)
    assert payload["metrics"]["cu_only_share"]["status"] == "reference_only"


def test_dqp03_audio_and_onset_no_duplicate(tmp_path: Path):
    data = base_analysis()
    data["audio"]["onset_rate_per_min"] = 180.0
    _, payload = check_json(tmp_path, data)
    assert "DQP-03" in codes(payload)
    f = [x for x in payload["findings"] if x["code"] == "DQP-03"][0]
    assert f["metric"] == "onset_rate_per_min"
    # onset is never reported by another code
    assert [x for x in payload["findings"] if "onset_rate_per_min" in x["metric"]] == [f]
    # two audio metrics outside still one DQP-03 finding
    data2 = base_analysis()
    data2["audio"]["onset_rate_per_min"] = 180.0
    data2["audio"]["silence_ratio"] = 0.40
    _, p2 = check_json(tmp_path, data2)
    assert codes(p2).count("DQP-03") == 1


def test_dqp04_color_motion_two_outside(tmp_path: Path):
    one = base_analysis()
    one["color"]["mean_luma"] = 95.0
    _, p1 = check_json(tmp_path, one)
    assert "DQP-04" not in codes(p1)
    two = base_analysis()
    two["color"]["mean_luma"] = 95.0
    two["color"]["mean_sat"] = 130.0
    _, p2 = check_json(tmp_path, two)
    assert "DQP-04" in codes(p2)
    # same metric is not duplicated across codes
    metric_codes = [f["code"] for f in p2["findings"] if "mean_luma" in f["metric"]]
    assert metric_codes == ["DQP-04"]


def test_dqp05_missing_or_invalid_profile(tmp_path: Path):
    apath = write_json(tmp_path / "a.json", base_analysis())
    res = run("check", "--analysis", str(apath), "--profile", str(tmp_path / "nope.yaml"), "--json")
    assert res.returncode == 2
    payload = json.loads(res.stdout)
    assert any(f["code"] == "DQP-05" and f["severity"] == "error" for f in payload["findings"])

    bad = tmp_path / "bad.yaml"
    bad.write_text("schema: wrong\nprofile_id: x\nbands: {}\n", encoding="utf-8")
    res2 = run("check", "--analysis", str(apath), "--profile", str(bad), "--json")
    assert res2.returncode == 2
    payload2 = json.loads(res2.stdout)
    assert any(f["code"] == "DQP-05" for f in payload2["findings"])


def test_dqp06_waiver_validation_and_expiry(tmp_path: Path):
    data = copy.deepcopy(base_analysis())
    data["color"]["mean_luma"] = 95.0
    data["color"]["mean_sat"] = 130.0
    apath = write_json(tmp_path / "a.json", data)

    valid = [{
        "id": "W-1", "metric": "mean_luma", "reason": "intentional high key",
        "approved_by": "director", "expires_at": "2099-01-01",
    }]
    wpath = write_json(tmp_path / "w.json", valid)
    res = run("check", "--analysis", str(apath), "--profile", str(REAL_PROFILE),
              "--waivers", str(wpath), "--as-of", "2026-12-16", "--json")
    assert res.returncode == 0
    payload = json.loads(res.stdout)
    assert "DQP-06" not in codes(payload)
    # waiver removed mean_luma, leaving only mean_sat -> DQP-04 no longer triggers
    assert "DQP-04" not in codes(payload)
    assert payload["metrics"]["mean_luma"]["status"] == "above_band"

    expired = [dict(valid[0], expires_at="2020-01-01")]
    res2 = run("check", "--analysis", str(apath), "--profile", str(REAL_PROFILE),
               "--waivers", str(write_json(tmp_path / "w2.json", expired)),
               "--as-of", "2026-12-16", "--json")
    assert res2.returncode == 2
    payload2 = json.loads(res2.stdout)
    assert "DQP-06" in codes(payload2)
    assert "DQP-04" in codes(payload2)  # expired waiver not applied

    for broken in (
        {k: v for k, v in valid[0].items() if k != "reason"},
        {k: v for k, v in valid[0].items() if k != "approved_by"},
        dict(valid[0], metric="not_a_metric"),
        dict(valid[0], expires_at="not-a-date"),
    ):
        w = write_json(tmp_path / "wbad.json", [broken])
        rr = run("check", "--analysis", str(apath), "--profile", str(REAL_PROFILE),
                 "--waivers", str(w), "--as-of", "2026-12-16", "--json")
        assert rr.returncode == 2
        assert "DQP-06" in codes(json.loads(rr.stdout))


def test_waiver_partial_reevaluation_dqp01_and_dqp03(tmp_path: Path):
    data = base_analysis()
    data["rhythm"]["asl_s"] = 3.7
    data["rhythm"]["frac_lt_2_5s"] = 0.30
    data["audio"]["onset_rate_per_min"] = 180.0
    data["audio"]["silence_ratio"] = 0.40
    apath = write_json(tmp_path / "a.json", data)
    waivers = [
        {"id": "W-1", "metric": "asl_s", "reason": "stylized long take",
         "approved_by": "director", "expires_at": "2099-01-01"},
        {"id": "W-2", "metric": "onset_rate_per_min", "reason": "music density",
         "approved_by": "director", "expires_at": "2099-01-01"},
    ]
    wpath = write_json(tmp_path / "w.json", waivers)
    res = run("check", "--analysis", str(apath), "--profile", str(REAL_PROFILE),
              "--waivers", str(wpath), "--as-of", "2026-12-16", "--json")
    payload = json.loads(res.stdout)
    assert "DQP-01" not in codes(payload)  # only frac_lt_2_5s remains
    assert "DQP-03" in codes(payload)
    f3 = [f for f in payload["findings"] if f["code"] == "DQP-03"][0]
    assert f3["metric"] == "silence_ratio"
    # waiver applies only exact metric: onset is not reported as waived metric elsewhere
    assert all("onset_rate_per_min" not in f["metric"] for f in payload["findings"])


def test_dqp08_only_with_wpm_band_and_seed_never(tmp_path: Path):
    data = base_analysis()
    data["asr"] = {"model": "tiny", "segments": [{"start": 0, "end": 5, "words": 10}],
                   "wpm_over_video": 120.0}
    # seed profile has no wpm band -> optional_unmeasured, no DQP-08
    _, seed_payload = check_json(tmp_path, data, profile=REAL_PROFILE)
    assert "DQP-08" not in codes(seed_payload)
    assert seed_payload["metrics"]["wpm_over_video"]["status"] == "optional_unmeasured"
    assert not any(f["metric"] == "wpm_over_video" for f in seed_payload["findings"])
    # synthetic profile with wpm band -> DQP-08
    prof = write_profile_with_wpm(tmp_path / "with_wpm.yaml")
    _, payload = check_json(tmp_path, data, profile=prof)
    assert payload["metrics"]["wpm_over_video"]["status"] == "above_band"
    assert "DQP-08" in codes(payload)


def test_dqp09_unmeasured_optional_and_shot_count_zero(tmp_path: Path):
    data = base_analysis()
    data["audio"]["measured"] = False
    data["asr"] = {"segments": None}
    _, payload = check_json(tmp_path, data)
    dqp09 = [f for f in payload["findings"] if f["code"] == "DQP-09"]
    assert {f["metric"] for f in dqp09} == {
        "silence_ratio", "dynamic_range_db", "onset_rate_per_min",
    }
    assert all(f["severity"] == "warning" for f in dqp09)
    assert payload["summary"]["unmeasured"] == 3
    assert payload["metrics"]["wpm_over_video"]["status"] == "optional_unmeasured"
    assert not any(f["metric"] == "wpm_over_video" for f in payload["findings"])
    # shot_count == 0 -> cu_share unmeasured, not silently 0
    zero = base_analysis()
    zero["rhythm"]["shot_count"] = 0
    zero["size_mix"] = {}
    _, pz = check_json(tmp_path, zero)
    assert pz["metrics"]["cu_share"]["status"] == "unmeasured"
    assert pz["metrics"]["cu_only_share"]["own_value"] is None
    assert any(f["code"] == "DQP-09" and f["metric"] == "cu_share" for f in pz["findings"])
    # missing zero-valued size_mix key must not crash (.get(k,0))
    omitted = base_analysis()
    del omitted["size_mix"]["MCU"]
    _, po = check_json(tmp_path, omitted)
    assert po["metrics"]["cu_share"]["own_value"] == pytest_approx(0.2)


def test_animatic_mode_auto_and_mixed(tmp_path: Path):
    adata = animatic_analysis()
    apath = write_json(tmp_path / "anim.json", adata)
    res = run("check", "--analysis", str(apath), "--profile", str(REAL_PROFILE), "--json")
    assert res.returncode == 0
    payload = json.loads(res.stdout)
    assert payload["analysis_mode"] == "animatic"
    assert payload["findings"] == []
    for m in ("asl_s", "frac_lt_2_5s", "cuts_per_min",
              "hook_first_15s_shots", "hook_first_15s_asl"):
        assert payload["metrics"][m]["status"] == "within_band"
    for m in ("cu_share", "mean_luma", "mean_sat", "mean_warmth",
              "mean_motion_diff", "static_ratio", "silence_ratio",
              "dynamic_range_db", "onset_rate_per_min"):
        assert payload["metrics"][m]["status"] == "unmeasured"
        assert payload["metrics"][m]["reason"] == "not_applicable_animatic"
    assert payload["metrics"]["wpm_over_video"]["status"] == "optional_unmeasured"
    assert payload["summary"] == {
        "below": 0, "above": 0, "within": 5, "unmeasured": 9, "optional_unmeasured": 1,
    }
    assert not any(f["code"] == "DQP-09" for f in payload["findings"])

    # mixed input -> auto resolves to final with one warning
    rpath = write_json(tmp_path / "rev.json", base_analysis("own_rev"))
    res2 = run("check", "--analysis", str(apath), "--analysis", str(rpath),
               "--profile", str(REAL_PROFILE), "--json")
    p2 = json.loads(res2.stdout)
    assert p2["analysis_mode"] == "final"
    assert len(p2.get("warnings") or []) == 1
    # explicit --mode animatic overrides auto
    res3 = run("check", "--analysis", str(apath), "--profile", str(REAL_PROFILE),
               "--mode", "animatic", "--json")
    assert json.loads(res3.stdout)["analysis_mode"] == "animatic"


def test_empty_input_deterministic_not_pass(tmp_path: Path):
    empty = tmp_path / "empty"
    empty.mkdir()
    res = run("check", "--analysis-dir", str(empty), "--profile", str(REAL_PROFILE), "--json")
    assert res.returncode == 0
    payload = json.loads(res.stdout)
    assert payload["schema"] == "quality-gap-v1"
    assert payload["analysis_ids"] == []
    assert payload["analysis_mode"] == "final"
    assert payload["assessment"] == "unmeasured"
    assert "0 analysis — unmeasured, NOT pass" in json.dumps(payload, ensure_ascii=False)
    assert payload["summary"] == {
        "below": 0, "above": 0, "within": 0, "unmeasured": 14, "optional_unmeasured": 1,
    }
    assert payload["metrics"]["cu_only_share"]["status"] == "reference_only"
    assert payload["metrics"]["cu_only_share"]["own_value"] is None
    dqp09 = [f for f in payload["findings"] if f["code"] == "DQP-09"]
    assert len(dqp09) == 14
    assert all(f["severity"] == "warning" for f in dqp09)
    assert all("0 analysis — unmeasured" in f["message"] for f in dqp09)
    assert payload["metrics"]["wpm_over_video"]["status"] == "optional_unmeasured"
    # directory absent -> exit 2
    res_missing = run("check", "--analysis-dir", str(tmp_path / "missing"),
                      "--profile", str(REAL_PROFILE), "--json")
    assert res_missing.returncode == 2


def test_gate_strict_ledger_and_fail_on_warning(tmp_path: Path):
    data = base_analysis()
    data["size_mix"] = {"ECU/CU": 8, "MCU": 1, "WS/EIS": 1}
    apath = write_json(tmp_path / "a.json", data)
    project = tmp_path / "proj"
    project.mkdir()
    # no ledger -> false
    res0 = run("check", "--analysis", str(apath), "--profile", str(REAL_PROFILE),
               "--project", str(project), "--json")
    assert res0.returncode == 0
    p0 = json.loads(res0.stdout)
    assert all(f["severity"] == "warning" for f in p0["findings"])
    # explicit false
    write_json(project / "ledger.json", {"schema_version": "1", "artifacts": {}, "gate_strict": False})
    p1 = json.loads(run("check", "--analysis", str(apath), "--profile", str(REAL_PROFILE),
                        "--project", str(project), "--json").stdout)
    assert all(f["severity"] == "warning" for f in p1["findings"])
    # true -> promote to error
    write_json(project / "ledger.json", {"schema_version": "1", "artifacts": {}, "gate_strict": True})
    res2 = run("check", "--analysis", str(apath), "--profile", str(REAL_PROFILE),
               "--project", str(project), "--json")
    assert res2.returncode == 2
    p2 = json.loads(res2.stdout)
    assert [f for f in p2["findings"] if f["code"] == "DQP-02"][0]["severity"] == "error"
    # DQP-09 stays warning even with gate_strict true
    unmeasured = base_analysis()
    unmeasured["audio"]["measured"] = False
    upath = write_json(tmp_path / "u.json", unmeasured)
    pu = json.loads(run("check", "--analysis", str(upath), "--profile", str(REAL_PROFILE),
                        "--project", str(project), "--json").stdout)
    assert all(f["severity"] == "warning" for f in pu["findings"] if f["code"] == "DQP-09")

    # --fail-on warning exits 2 on warnings, default exits 0
    res_w = run("check", "--analysis", str(apath), "--profile", str(REAL_PROFILE),
                "--fail-on", "warning", "--json")
    assert res_w.returncode == 2
    res_def = run("check", "--analysis", str(apath), "--profile", str(REAL_PROFILE), "--json")
    assert res_def.returncode == 0


def test_resolved_path_dedupe_symlink(tmp_path: Path):
    adir = tmp_path / "analysis"
    adir.mkdir()
    write_json(adir / "own_01.json", base_analysis("own_01"))
    write_json(adir / "own_02.json", base_analysis("own_02"))
    try:
        (adir / "link_own_01.json").symlink_to(adir / "own_01.json")
    except OSError:
        pass
    res = run("check", "--analysis-dir", str(adir), "--label", "own",
              "--profile", str(REAL_PROFILE), "--json")
    assert res.returncode == 0
    payload = json.loads(res.stdout)
    assert payload["analysis_ids"] == ["own_01", "own_02"]


def test_report_label_own_marker_merge_idempotent_and_corpus_preserve(tmp_path: Path):
    adir = tmp_path / "analysis"
    write_json(adir / "own_01.json", base_analysis("own_01", "own"))
    write_json(adir / "own_02.json", base_analysis("own_02", "own"))
    write_json(adir / "corpus_01.json", base_analysis("corpus_01", "corpus"))
    out_md = tmp_path / "GAP-REPORT.md"
    original = "# DES-65 report\n\noriginal bytes\n"
    out_md.write_text(original, encoding="utf-8")
    out_json = tmp_path / "quality-gap-v1.json"

    res = run("report", "--analysis-dir", str(adir), "--profile", str(REAL_PROFILE),
              "--out-json", str(out_json), "--out-md", str(out_md))
    assert res.returncode == 0, res.stderr
    text1 = out_md.read_text(encoding="utf-8")
    assert text1.startswith(original)
    assert text1.count(BEGIN) == 1 and text1.count(END) == 1
    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert payload["analysis_ids"] == ["own_01", "own_02"]
    assert "corpus_01" not in payload["analysis_ids"]
    assert "profile_id" in payload

    # second run: idempotent excluding generated_at, bytes outside preserved
    import time
    time.sleep(1.05)
    res2 = run("report", "--analysis-dir", str(adir), "--label", "own",
               "--profile", str(REAL_PROFILE), "--out-json", str(out_json),
               "--out-md", str(out_md))
    assert res2.returncode == 0, res2.stderr
    text2 = out_md.read_text(encoding="utf-8")

    def strip_gen(t: str) -> str:
        return re.sub(r"generated_at: [^\n]+", "generated_at: <ts>", t)

    assert text1[: text1.index(BEGIN)] == original
    assert text2[: text2.index(BEGIN)] == original
    assert text1[text1.index(END) + len(END):] == text2[text2.index(END) + len(END):]
    assert strip_gen(text1[text1.index(BEGIN):]) == strip_gen(text2[text2.index(BEGIN):])

    # corpus_compare rerun keeps the DQP marker block exactly once
    corpus_dir = tmp_path / "corpus"
    own_dir = tmp_path / "own"
    write_json(corpus_dir / "c1.json", base_analysis("c1", "corpus"))
    write_json(own_dir / "o1.json", base_analysis("o1", "own"))
    res_cc = subprocess.run(
        [sys.executable, str(CORPUS_COMPARE),
         "--corpus-dir", str(corpus_dir), "--own-dir", str(own_dir),
         "--out-profile", str(tmp_path / "cp.json"),
         "--out-md", str(out_md)],
        capture_output=True, text=True, check=False,
    )
    assert res_cc.returncode == 0, res_cc.stderr
    text3 = out_md.read_text(encoding="utf-8")
    assert text3.count(BEGIN) == 1 and text3.count(END) == 1


def test_report_own_dir_variant_and_invalid_markers(tmp_path: Path):
    corpus_dir = tmp_path / "corpus"
    own_dir = tmp_path / "own"
    write_json(corpus_dir / "c1.json", base_analysis("c1", "corpus"))
    write_json(own_dir / "o1.json", base_analysis("o1", "own"))
    out_md = tmp_path / "GAP-REPORT.md"
    out_json = tmp_path / "qg.json"
    res = run("report", "--corpus-dir", str(corpus_dir), "--own-dir", str(own_dir),
              "--profile", str(REAL_PROFILE), "--out-md", str(out_md),
              "--out-json", str(out_json))
    assert res.returncode == 0, res.stderr
    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert payload["analysis_ids"] == ["o1"]
    assert out_md.read_text(encoding="utf-8").count(BEGIN) == 1

    # duplicate marker -> exit 2 and file unchanged
    dup = tmp_path / "dup.md"
    dup_text = f"x\n{BEGIN}\na\n{END}\n{BEGIN}\nb\n{END}\n"
    dup.write_text(dup_text, encoding="utf-8")
    r2 = run("report", "--own-dir", str(own_dir), "--profile", str(REAL_PROFILE),
             "--out-md", str(dup))
    assert r2.returncode == 2
    assert dup.read_text(encoding="utf-8") == dup_text

    # END before BEGIN -> exit 2 and unchanged
    rev = tmp_path / "rev.md"
    rev_text = f"x\n{END}\na\n{BEGIN}\n"
    rev.write_text(rev_text, encoding="utf-8")
    r3 = run("report", "--own-dir", str(own_dir), "--profile", str(REAL_PROFILE),
             "--out-md", str(rev))
    assert r3.returncode == 2
    assert rev.read_text(encoding="utf-8") == rev_text


def test_dqp05_incomplete_profile_and_unknown_band_key_rejected(tmp_path: Path):
    apath = write_json(tmp_path / "a.json", base_analysis())
    incomplete = tmp_path / "incomplete.yaml"
    incomplete.write_text(
        "schema: genre-directing-profile-v1\nprofile_id: fake\nbands:\n  asl_s: {band: [2.0, 3.0]}\n",
        encoding="utf-8",
    )
    res = run("check", "--analysis", str(apath), "--profile", str(incomplete), "--json")
    assert res.returncode == 2
    assert any(f["code"] == "DQP-05" and f["severity"] == "error" for f in json.loads(res.stdout)["findings"])

    text = REAL_PROFILE.read_text(encoding="utf-8")
    unknown = tmp_path / "unknown-band.yaml"
    unknown.write_text(
        text.replace(
            "bands:\n",
            "bands:\n  bogus_metric: {target: 1, band: [0, 2], n: 20, source: CR-AWARDED-2026, cohort: x}\n",
            1,
        ),
        encoding="utf-8",
    )
    res2 = run("check", "--analysis", str(apath), "--profile", str(unknown), "--json")
    assert res2.returncode == 2
    assert any(f["code"] == "DQP-05" and "bogus_metric" in f["message"] for f in json.loads(res2.stdout)["findings"])

    missing_key = tmp_path / "missing-band-key.yaml"
    missing_key.write_text(
        text.replace(
            "  onset_rate_per_min: {target: 49.1, band: [43.075, 58.5], n: 20, source: CR-AWARDED-2026, cohort: awarded_corpus_wide}",
            "  onset_rate_per_min: {band: [43.075, 58.5]}",
            1,
        ),
        encoding="utf-8",
    )
    res3 = run("check", "--analysis", str(apath), "--profile", str(missing_key), "--json")
    assert res3.returncode == 2
    assert any(f["code"] == "DQP-05" and "onset_rate_per_min" in f["message"] for f in json.loads(res3.stdout)["findings"])


def test_animatic_analysis_ids_distinguish_versions(tmp_path: Path):
    v1 = animatic_analysis()
    v1["source_build"] = "06_animatic/v01/build.json"
    v2 = animatic_analysis()
    v2["source_build"] = "06_animatic/v02/build.json"
    p1 = write_json(tmp_path / "v01.json", v1)
    p2 = write_json(tmp_path / "v02.json", v2)
    res = run("check", "--analysis", str(p1), "--analysis", str(p2),
              "--profile", str(REAL_PROFILE), "--json")
    assert res.returncode == 0, res.stderr
    payload = json.loads(res.stdout)
    assert payload["analysis_ids"] == ["06_animatic/v01/build", "06_animatic/v02/build"]
