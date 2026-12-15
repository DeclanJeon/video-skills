import csv
import json
import sys
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from cp2 import animatic_gate as gate  # noqa: E402
import animatic_review as ar  # noqa: E402


def make_project(tmp_path: Path, *, fps: int = 24, route: str | None = None, silent: bool = False) -> Path:
    (tmp_path / "04_board").mkdir(parents=True, exist_ok=True)
    (tmp_path / "05_panels").mkdir(exist_ok=True)
    (tmp_path / "00_brief").mkdir(exist_ok=True)
    if route:
        (tmp_path / "00_brief/GPR.json").write_text(json.dumps({"route": route}), encoding="utf-8")
    for i, color in enumerate([(200, 80, 80), (80, 80, 200)], 1):
        Image.new("RGB", (320, 180), color).save(tmp_path / f"05_panels/S01-C0{i}-P1.png")
    header = {"runtime_s": 2.0, "aspect": "16:9", "fps": fps}
    if silent:
        header["production_tier"] = "silent_animatic"
    (tmp_path / "04_board/index-header.json").write_text(json.dumps(header), encoding="utf-8")
    with (tmp_path / "04_board/index.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=[
            "cut", "t_start", "t_end", "panels", "camera", "transition_out", "emotion_id",
            "arc_shape", "beats", "sheet", "scene", "episode"])
        writer.writeheader()
        writer.writerow({"cut": "S01-C01", "t_start": "0", "t_end": "1", "panels": "P1",
                         "camera": "CAM-01@v1(pan right)", "transition_out": "cut", "emotion_id": "EMO-01",
                         "arc_shape": "rise", "beats": "B01", "sheet": "", "scene": "S01", "episode": "E01"})
        writer.writerow({"cut": "S01-C02", "t_start": "1", "t_end": "2", "panels": "P1",
                         "camera": "CAM-01@v1", "transition_out": "cut", "emotion_id": "EMO-02",
                         "arc_shape": "fall", "beats": "B02", "sheet": "", "scene": "S01", "episode": "E01"})
    return tmp_path


def filled_template(template: dict, *, verdict: str = "PASS", revise_cuts: dict | None = None) -> dict:
    revise_cuts = revise_cuts or {}
    template["reviewer_mode"] = "subagent"
    template["evidence"]["watched_video"] = True
    template["evidence"]["opened_frames"] = [c["cut"] for c in template["cuts"]]
    template["silent_narrative_watched"] = True
    template["summary"] = "checked every rendered frame"
    for cut in template["cuts"]:
        cut.pop("carried_from_round", None)
        if cut["cut"] in revise_cuts:
            cut["verdict"] = "revise"
            cut["issue_target"] = revise_cuts[cut["cut"]]
            cut["checks"]["rhythm"] = {"verdict": "revise", "note": "hold too long"}
            for axis in ar.AXES:
                if axis != "rhythm":
                    cut["checks"][axis] = {"verdict": "pass", "note": "ok on rendered frame"}
        else:
            cut["verdict"] = "pass"
            cut["issue_target"] = ""
            for axis in ar.AXES:
                cut["checks"][axis] = {"verdict": "pass", "note": "ok on rendered frame"}
    template["verdict"] = verdict
    return template


def write_review(tmp_path: Path, review: dict, name: str = "filled.json") -> Path:
    path = tmp_path / name
    path.write_text(json.dumps(review, ensure_ascii=False), encoding="utf-8")
    return path


def pass_project(tmp_path: Path, **kw) -> dict:
    make_project(tmp_path, **kw)
    assert ar.build_project(tmp_path)["ok"]
    pack = ar.pack_project(tmp_path)
    assert pack["ok"]
    review = filled_template(pack["template"])
    rec = ar.record_review(tmp_path, write_review(tmp_path, review))
    assert rec["ok"], rec
    return ar.verify_project(tmp_path)


def test_build_pack_record_verify_pass(tmp_path: Path) -> None:
    result = pass_project(tmp_path)
    assert result["status"] == "pass" and result["exit_code"] == 0
    build = json.loads((tmp_path / "06_animatic/v01/build.json").read_text())
    assert build["audio_mode"] == "silent"
    assert build["build_sha256"] == gate.build_sha(build)
    assert all(c["boundary_delta_ms"] < 1000 / 24 for c in build["cuts"])
    assert (tmp_path / "06_animatic/reviews/review-r1.json").is_file()
    qar_lines = (tmp_path / "qa/QAR-A-r1.md").read_text().splitlines()[:60]
    joined = "\n".join(qar_lines)
    assert "verdict: PASS" in joined and "round: 1" in joined
    assert f"build_sha256: {build['build_sha256']}" in joined
    assert gate.qar_matches(tmp_path)[0] is True


def test_build_is_idempotent_and_versions_on_change(tmp_path: Path) -> None:
    make_project(tmp_path)
    first = ar.build_project(tmp_path)
    assert first["ok"] and first["version"] == 1 and not first["reused"]
    second = ar.build_project(tmp_path)
    assert second["ok"] and second["reused"] and second["version"] == 1
    assert not (tmp_path / "06_animatic/v02").exists()
    Image.new("RGB", (320, 180), (10, 200, 10)).save(tmp_path / "05_panels/S01-C02-P1.png")
    third = ar.build_project(tmp_path)
    assert third["ok"] and third["version"] == 2
    assert (tmp_path / "06_animatic/v01/build.json").is_file()


def test_build_rejects_missing_panel_and_leaves_no_version(tmp_path: Path) -> None:
    make_project(tmp_path)
    (tmp_path / "05_panels/S01-C02-P1.png").unlink()
    result = ar.build_project(tmp_path)
    assert not result["ok"] and result["exit_code"] == 2
    assert not (tmp_path / "06_animatic/v01").exists()


def test_build_rejects_zero_frame_cut(tmp_path: Path) -> None:
    make_project(tmp_path)
    text = (tmp_path / "04_board/index.csv").read_text().replace("1,2,", "1,1.001,")
    (tmp_path / "04_board/index.csv").write_text(text)
    result = ar.build_project(tmp_path)
    assert not result["ok"]
    assert any("AM03" in p for p in result["problems"])


def test_pack_is_idempotent_and_pins_hashes(tmp_path: Path) -> None:
    make_project(tmp_path)
    ar.build_project(tmp_path)
    first = ar.pack_project(tmp_path)
    assert first["ok"] and not first["reused"]
    sheet = json.loads((tmp_path / "06_animatic/v01/review-sheet.json").read_text())
    assert sheet["build_id"].startswith("06_animatic/v01/build.json@")
    second = ar.pack_project(tmp_path)
    assert second["ok"] and second["reused"]


def test_record_rejects_bad_reviews(tmp_path: Path) -> None:
    make_project(tmp_path)
    ar.build_project(tmp_path)
    pack = ar.pack_project(tmp_path)
    base = filled_template(json.loads(json.dumps(pack["template"])))
    # pending axis
    bad = json.loads(json.dumps(base))
    bad["cuts"][0]["checks"]["rhythm"] = {"verdict": "pending", "note": ""}
    assert not ar.record_review(tmp_path, write_review(tmp_path, bad))["ok"]
    # revise without issue_target
    bad = json.loads(json.dumps(base))
    bad["cuts"][0]["verdict"] = "revise"
    bad["cuts"][0]["checks"]["rhythm"] = {"verdict": "revise", "note": "too long"}
    bad["verdict"] = "REVISE"
    res = ar.record_review(tmp_path, write_review(tmp_path, bad))
    assert not res["ok"] and any("issue_target" in p for p in res["problems"])
    # PASS with a revise cut
    bad = json.loads(json.dumps(base))
    bad["cuts"][0]["verdict"] = "revise"
    bad["cuts"][0]["issue_target"] = "camera"
    bad["cuts"][0]["checks"]["rhythm"] = {"verdict": "revise", "note": "too long"}
    res = ar.record_review(tmp_path, write_review(tmp_path, bad))
    assert not res["ok"] and any("verdict must be REVISE" in p for p in res["problems"])
    # evidence hash mismatch
    bad = json.loads(json.dumps(base))
    bad["evidence"]["sheet_sha256"] = "0" * 64
    res = ar.record_review(tmp_path, write_review(tmp_path, bad))
    assert not res["ok"] and any("sheet_sha256" in p for p in res["problems"])
    # opened_frames missing
    bad = json.loads(json.dumps(base))
    bad["evidence"]["opened_frames"] = []
    res = ar.record_review(tmp_path, write_review(tmp_path, bad))
    assert not res["ok"] and any("opened_frames" in p for p in res["problems"])
    # placeholder note
    bad = json.loads(json.dumps(base))
    bad["cuts"][0]["checks"]["story_flow"]["note"] = "TBD"
    res = ar.record_review(tmp_path, write_review(tmp_path, bad))
    assert not res["ok"] and any("placeholder" in p for p in res["problems"])


def test_verify_reports_unverified_revise_and_stale(tmp_path: Path) -> None:
    make_project(tmp_path)
    ar.build_project(tmp_path)
    pack = ar.pack_project(tmp_path)
    # unverified: bypass record and write a review without watched evidence
    unv = filled_template(json.loads(json.dumps(pack["template"])))
    unv["evidence"]["watched_video"] = False
    (tmp_path / "06_animatic/review.json").write_text(json.dumps(unv), encoding="utf-8")
    res = ar.verify_project(tmp_path)
    assert res["exit_code"] == 3 and res["status"] == "unverified"
    # revise
    rev = filled_template(json.loads(json.dumps(pack["template"])), verdict="REVISE",
                          revise_cuts={"S01-C02": "camera"})
    rev["round"] = 2
    rec = ar.record_review(tmp_path, write_review(tmp_path, rev))
    assert rec["ok"] and rec["verdict"] == "REVISE"
    res = ar.verify_project(tmp_path)
    assert res["exit_code"] == 1 and res["status"] == "revise" and res["revise_cuts"] == ["S01-C02"]
    # stale after an input change
    pass_project(tmp_path)
    assert ar.verify_project(tmp_path)["exit_code"] == 0
    Image.new("RGB", (320, 180), (1, 2, 3)).save(tmp_path / "05_panels/S01-C01-P1.png")
    res = ar.verify_project(tmp_path)
    assert res["exit_code"] == 1 and res["status"] == "stale"


def test_carry_unchanged_only_for_same_cut_input(tmp_path: Path) -> None:
    make_project(tmp_path)
    ar.build_project(tmp_path)
    pack = ar.pack_project(tmp_path)
    rec = ar.record_review(tmp_path, write_review(tmp_path, filled_template(pack["template"])))
    assert rec["ok"]
    Image.new("RGB", (320, 180), (9, 9, 9)).save(tmp_path / "05_panels/S01-C02-P1.png")
    assert ar.build_project(tmp_path)["version"] == 2
    pack2 = ar.pack_project(tmp_path)
    cuts = {c["cut"]: c for c in pack2["template"]["cuts"]}
    assert cuts["S01-C01"].get("carried_from_round") == 1
    assert cuts["S01-C02"]["verdict"] == "pending"
    review = json.loads(json.dumps(pack2["template"]))
    review["reviewer_mode"] = "subagent"
    review["evidence"]["watched_video"] = True
    review["evidence"]["opened_frames"] = [c["cut"] for c in review["cuts"]]
    review["silent_narrative_watched"] = True
    for cut in review["cuts"]:
        if cut["cut"] == "S01-C02":
            cut["verdict"] = "pass"
            for axis in ar.AXES:
                cut["checks"][axis] = {"verdict": "pass", "note": "new panel checked"}
    review["verdict"] = "PASS"
    rec2 = ar.record_review(tmp_path, write_review(tmp_path, review, "filled2.json"))
    assert rec2["ok"] and rec2["round"] == 2
    assert ar.verify_project(tmp_path)["exit_code"] == 0


def test_silent_route_requires_silent_watch(tmp_path: Path) -> None:
    make_project(tmp_path, route="R-ANIMATIC", silent=True)
    ar.build_project(tmp_path)
    pack = ar.pack_project(tmp_path)
    review = filled_template(pack["template"])
    review["silent_narrative_watched"] = None
    res = ar.record_review(tmp_path, write_review(tmp_path, review))
    assert not res["ok"] and any("silent_narrative_watched" in p for p in res["problems"])


def test_qar_matches_detects_stale_qar(tmp_path: Path) -> None:
    pass_project(tmp_path)
    assert gate.qar_matches(tmp_path)[0] is True
    qar = tmp_path / "qa/QAR-A-r1.md"
    lines = ["build_sha256: " + "0" * 64 if line.startswith("build_sha256:") else line
             for line in qar.read_text().splitlines()]
    qar.write_text("\n".join(lines) + "\n", encoding="utf-8")
    ok, why = gate.qar_matches(tmp_path)
    assert not ok and "mismatch" in why


def test_export_analysis_schema_and_rhythm(tmp_path: Path) -> None:
    make_project(tmp_path)
    ar.build_project(tmp_path)
    build = json.loads((tmp_path / "06_animatic/v01/build.json").read_text())
    out = tmp_path / "06_animatic/v01/animatic-analysis.json"
    result = ar.export_analysis(tmp_path, version=1, out_path=out)
    assert result["ok"] and result["exit_code"] == 0
    data = json.loads(out.read_text())
    assert set(data) == {
        "schema", "analysis_mode", "source_build", "rhythm", "cuts",
        "available_metrics", "unmeasured_reason",
    }
    assert data["schema"] == "animatic-analysis-v1"
    assert data["analysis_mode"] == "animatic"
    assert data["source_build"] == "06_animatic/v01/build.json"
    assert data["available_metrics"] == [
        "asl_s", "frac_lt_2_5s", "cuts_per_min",
        "hook_first_15s_shots", "hook_first_15s_asl",
    ]
    assert set(data["unmeasured_reason"]) == {
        "cu_share", "mean_luma", "mean_sat", "mean_warmth", "mean_motion_diff",
        "static_ratio", "silence_ratio", "dynamic_range_db", "onset_rate_per_min",
    }
    assert all(v == "not_applicable_animatic" for v in data["unmeasured_reason"].values())
    rhythm = data["rhythm"]
    assert set(rhythm) == {
        "shot_count", "asl_s", "median_s", "p10_s", "p90_s", "max_s",
        "frac_lt_1s", "frac_lt_2_5s", "frac_lt_4s", "frac_gt_8s",
        "cuts_per_min", "hook_first_15s_shots", "hook_first_15s_asl",
    }
    assert rhythm["shot_count"] == 2
    assert rhythm["asl_s"] == 1.0
    assert rhythm["median_s"] == 1.0
    assert rhythm["frac_lt_2_5s"] == 1.0
    assert rhythm["cuts_per_min"] == 60.0
    assert rhythm["hook_first_15s_shots"] == 2
    assert rhythm["hook_first_15s_asl"] == 1.0
    assert [(c["cut"], c["t_start_s"], c["t_end_s"]) for c in data["cuts"]] == [
        (c["cut"], c["t_start_s"], c["t_end_s"]) for c in build["cuts"]
    ]


def test_export_analysis_cli_and_quality_gap_animatic(tmp_path: Path) -> None:
    import subprocess

    make_project(tmp_path)
    ar.build_project(tmp_path)
    out = tmp_path / "06_animatic/v01/animatic-analysis.json"
    resumed = subprocess.run(
        [sys.executable, str(Path(ar.__file__).resolve()), "export-analysis",
         "--project", str(tmp_path), "--version", "1", "--out", str(out), "--json"],
        capture_output=True, text=True, check=False,
    )
    assert resumed.returncode == 0, resumed.stderr
    assert out.is_file()
    repo = Path(__file__).resolve().parents[2]
    qg = subprocess.run(
        [sys.executable, str(repo / "scripts/quality_gap.py"), "check",
         "--analysis", str(out), "--profile", str(repo / "genre-kb/profiles/romance_fantasy.yaml"),
         "--json"],
        capture_output=True, text=True, check=False,
    )
    assert qg.returncode == 0, qg.stderr
    payload = json.loads(qg.stdout)
    assert payload["analysis_mode"] == "animatic"
    # short 2-cut animatic is outside the rhythm band -> findings, never auto-pass
    assert payload["summary"]["within"] + payload["summary"]["below"] + payload["summary"]["above"] == 5
    for metric in ("cu_share", "mean_luma", "mean_sat", "mean_warmth", "mean_motion_diff",
                   "static_ratio", "silence_ratio", "dynamic_range_db", "onset_rate_per_min"):
        assert payload["metrics"][metric]["reason"] == "not_applicable_animatic"
    assert payload["metrics"]["wpm_over_video"]["status"] == "optional_unmeasured"
    assert not any(f["code"] == "DQP-09" for f in payload["findings"])


def test_pack_quality_gap_advisory_is_optional_and_never_auto_pass(tmp_path: Path) -> None:
    make_project(tmp_path)
    ar.build_project(tmp_path)
    # without a profile the advisory is skipped silently and cuts remain pending
    pack = ar.pack_project(tmp_path)
    assert pack["ok"]
    sheet = json.loads((tmp_path / "06_animatic/v01/review-sheet.json").read_text())
    assert "quality_gap" not in (sheet.get("machine_checks") or {})
    assert all(c["verdict"] == "pending" for c in pack["template"]["cuts"])

    # with a project profile the advisory is attached, still not auto-pass
    repo = Path(__file__).resolve().parents[2]
    profile_src = repo / "genre-kb/profiles/romance_fantasy.yaml"
    (tmp_path / "00_brief/profile.yaml").write_text(profile_src.read_text(encoding="utf-8"), encoding="utf-8")
    Image.new("RGB", (320, 180), (11, 22, 33)).save(tmp_path / "05_panels/S01-C02-P1.png")
    assert ar.build_project(tmp_path)["version"] == 2
    pack2 = ar.pack_project(tmp_path)
    assert pack2["ok"]
    sheet2 = json.loads((tmp_path / "06_animatic/v02/review-sheet.json").read_text())
    advisory = sheet2["machine_checks"]["quality_gap"]
    assert advisory["advisory"] is True
    assert advisory["auto_pass"] is False
    assert advisory["analysis_mode"] == "animatic"
    assert all(c["verdict"] == "pending" for c in pack2["template"]["cuts"])
    assert all(
        ax["verdict"] == "pending"
        for c in pack2["template"]["cuts"] for ax in c["checks"].values()
    )
