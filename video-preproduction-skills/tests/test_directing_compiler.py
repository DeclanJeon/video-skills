from __future__ import annotations

import copy
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "directing_compiler.py"
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "directing_romance_90s.md"
DEPTS = [
    "production-director", "story-writer", "cinematographer", "lighting-director",
    "performance-director", "film-editor", "sound-designer", "storyboard-artist",
    "video-prompt-engineer", "costume-designer", "production-designer",
    "assistant-director", "production-qa",
]


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, cwd=str(ROOT))


def make_plan(tmp_path: Path, *extra: str) -> tuple[dict, Path, subprocess.CompletedProcess]:
    out = tmp_path / "plan.json"
    proc = run(
        "plan", "--request", "로맨스 판타지 90초 세로 드라마",
        "--profile", "romance_fantasy", "--script", str(FIXTURE),
        "--format", "micro_drama", "--aspect", "r9_16", "--duration", "90",
        "--out", str(out), *extra,
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout
    assert out.is_file()
    return json.loads(out.read_text(encoding="utf-8")), out, proc


def check_payload(tmp_path: Path, plan: dict) -> tuple[dict, int, subprocess.CompletedProcess]:
    path = tmp_path / "mutated.json"
    path.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    proc = run("check", "--plan", str(path), "--json")
    return json.loads(proc.stdout), proc.returncode, proc


def codes_of(payload: dict) -> set[str]:
    return {c["code"] for c in payload["codes"]}


def test_profiles_lists_gdp_and_match_axes():
    proc = run("profiles")
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)
    assert data["schema"] == "genre-directing-profiles-v1"
    assert data["match_axes"] == ["romance_concept", "genre", "format", "aspect"]
    by_id = {p["profile_id"]: p for p in data["profiles"]}
    assert set(by_id) == {"romance_fantasy", "hidden_heiress_revenge"}
    romance = by_id["romance_fantasy"]
    assert romance["profile_sha256"]
    assert romance["match"]["format"] == ["micro_drama"]
    heiress = by_id["hidden_heiress_revenge"]
    assert heiress["profile_sha256"]
    assert heiress["match"]["format"] == ["micro_drama"]
    assert heiress["match"]["aspect"] == ["r9_16"]


def test_plan_hidden_heiress_profile_passes_check(tmp_path):
    out = tmp_path / "heiress-plan.json"
    proc = run(
        "plan", "--profile", "hidden_heiress_revenge",
        "--request", "숨은 상속녀 복수 로맨스 90초 세로 드라마",
        "--script", str(FIXTURE), "--format", "micro_drama", "--aspect", "r9_16",
        "--duration", "90", "--out", str(out),
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout
    assert out.is_file()
    plan = json.loads(out.read_text(encoding="utf-8"))
    assert plan["profile_id"] == "hidden_heiress_revenge"
    assert plan["format"] == {"id": "micro_drama", "aspect": "r9_16", "duration_s": 90.0}
    assert plan["ready"] is True
    check = run("check", "--plan", str(out), "--json")
    assert check.returncode == 0, check.stdout + check.stderr
    payload = json.loads(check.stdout)
    assert payload["ok"] is True
    assert payload["codes"] == []


def test_plan_schema_fields_and_rhythm_bounds(tmp_path):
    plan, out, _ = make_plan(tmp_path)
    assert plan["schema"] == "directing-plan-v1"
    for key in [
        "profile_id", "profile_sha256", "gpr", "format", "ready", "rhythm_plan",
        "beats", "dept_packets", "conflicts", "open_questions", "warnings",
        "never_rules", "plan_sha256", "generated_at",
    ]:
        assert key in plan
    assert plan["profile_id"] == "romance_fantasy"
    assert plan["format"] == {"id": "micro_drama", "aspect": "r9_16", "duration_s": 90.0}
    assert plan["ready"] is True
    assert set(plan["dept_packets"].keys()) == set(DEPTS)
    for dept in ["cinematographer", "lighting-director", "performance-director",
                 "film-editor", "sound-designer", "video-prompt-engineer"]:
        assert plan["dept_packets"][dept]
    beats = plan["beats"]
    assert len(beats) >= 3
    assert abs(sum(b["duration_s"] for b in beats) - 90.0) < 1e-6
    for b in beats:
        for field in ("shot_size", "camera", "duration_s", "sound", "emotion_id"):
            assert b[field] not in (None, "")
        assert b["source"] in {"profile", "card", "rule:DES-31", "fallback", "override"} or b["source"].startswith("matrix:")
        assert b["confidence"] in {"O", "P", "I"}
        assert b["evidence"]
    r = plan["rhythm_plan"]
    assert r["cuts_target"] == len(beats)
    assert r["asl_s"] <= 3.2 and 2.5175 <= r["asl_s"] <= 3.2
    assert 0.4938 <= r["frac_lt_2_5s"] <= 0.6723
    assert r["cu_share"] >= 0.35 and 0.35 <= r["cu_share"] <= 0.5639
    assert r["frac_gt_5s"] <= 0.15
    assert r["cv"] >= 0.35
    assert r["ws_share"] <= 0.30
    assert r["static_streak_max"] <= 2
    assert r["dr10_ok"] is True
    assert r["jl_cut_share"] >= 0.25
    # durations allocated at 0.01s precision
    assert all(abs(b["duration_s"] * 100 - round(b["duration_s"] * 100)) < 1e-6 for b in beats)


def test_plan_check_pass_and_deterministic_hash(tmp_path):
    plan, out, _ = make_plan(tmp_path)
    proc = run("check", "--plan", str(out), "--json")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    res = json.loads(proc.stdout)
    assert res == {"ok": True, "codes": [], "plan_sha256": plan["plan_sha256"]}

    plan2, out2, _ = make_plan(tmp_path / "second" if False else tmp_path, "--out", str(tmp_path / "plan2.json"))
    # same inputs: excluding generated_at/plan_sha256 the normalized JSON hash matches
    def norm(p):
        q = {k: v for k, v in p.items() if k not in ("generated_at", "plan_sha256")}
        return hashlib.sha256(json.dumps(q, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    assert norm(plan) == norm(plan2)
    assert plan["plan_sha256"] == plan2["plan_sha256"] == norm(plan)


def test_plan_beats_input_and_optional_genre_priority(tmp_path):
    beats = {
        "schema": "script-beats-v1",
        "beats": [
            {"id": "M01", "t_start": 0, "t_end": 20, "function": "hook", "summary": "opening"},
            {"id": "M02", "t_start": 20, "t_end": 50, "function": "escalation", "summary": "threat", "dialogue_ko": "감히"},
            {"id": "M03", "t_start": 50, "t_end": 70, "function": "contact", "summary": "touch"},
            {"id": "M04", "t_start": 70, "t_end": 90, "function": "button", "summary": "reaction"},
        ],
    }
    bpath = tmp_path / "beats.json"
    bpath.write_text(json.dumps(beats), encoding="utf-8")
    out = tmp_path / "beats-plan.json"
    proc = run("plan", "--beats", str(bpath), "--genre", "로맨스 판타지 90초 세로 드라마",
               "--format", "micro_drama", "--aspect", "r9_16", "--duration", "90", "--out", str(out))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    plan = json.loads(out.read_text(encoding="utf-8"))
    assert plan["profile_id"] == "romance_fantasy"
    # --genre accepting a GDP profile_id
    out2 = tmp_path / "genre-id-plan.json"
    proc2 = run("plan", "--beats", str(bpath), "--genre", "romance_fantasy",
                "--format", "micro_drama", "--aspect", "r9_16", "--duration", "90", "--out", str(out2))
    assert proc2.returncode == 0, proc2.stdout + proc2.stderr
    assert json.loads(out2.read_text(encoding="utf-8"))["profile_id"] == "romance_fantasy"
    # invalid beats schema -> exit 2
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps([{"id": "M01"}]), encoding="utf-8")
    proc3 = run("plan", "--beats", str(bad), "--profile", "romance_fantasy")
    assert proc3.returncode == 2


def test_plan_hard_fail_dc01_and_dc02_no_partial_out(tmp_path):
    out = tmp_path / "nope.json"
    proc = run("plan", "--request", "로맨스 판타지", "--profile", "unknown_profile",
               "--script", str(FIXTURE), "--out", str(out))
    assert proc.returncode == 2
    assert not out.exists()
    payload = json.loads(proc.stdout)
    assert payload["ok"] is False and payload["codes"][0]["code"] == "DC-01"

    short = tmp_path / "short.md"
    short.write_text("# B01 hook\n\n## B02 button\n", encoding="utf-8")
    out2 = tmp_path / "nope2.json"
    proc2 = run("plan", "--request", "로맨스 판타지", "--profile", "romance_fantasy",
                "--script", str(short), "--out", str(out2))
    assert proc2.returncode == 2
    assert not out2.exists()
    payload2 = json.loads(proc2.stdout)
    assert payload2["codes"][0]["code"] == "DC-02"


def test_check_dc03_missing_required_field(tmp_path):
    plan, _, _ = make_plan(tmp_path)
    mutated = copy.deepcopy(plan)
    mutated["beats"][0]["shot_size"] = ""
    res, rc, _ = check_payload(tmp_path, mutated)
    assert rc == 2 and "DC-03" in codes_of(res)
    assert any(c.get("beat_id") == mutated["beats"][0]["beat_id"] for c in res["codes"] if c["code"] == "DC-03")


def test_check_dc04_duration_sum_mismatch(tmp_path):
    plan, _, _ = make_plan(tmp_path)
    mutated = copy.deepcopy(plan)
    mutated["format"]["duration_s"] = 60.0
    res, rc, _ = check_payload(tmp_path, mutated)
    assert rc == 2 and "DC-04" in codes_of(res)


def test_check_dc05_band_violation_and_override(tmp_path):
    sys.path.insert(0, str(ROOT / "scripts"))
    import directing_compiler as dc
    plan, _, _ = make_plan(tmp_path)
    mutated = copy.deepcopy(plan)
    mutated["rhythm_plan"]["cu_share"] = 0.95
    res, rc, _ = check_payload(tmp_path, mutated)
    assert rc == 2 and "DC-05" in codes_of(res)
    # Consistent plan that violates cu_share band/DES-31, without override -> DC-05
    violated = copy.deepcopy(plan)
    for b in violated["beats"]:
        if b["shot_size"] in {"CU", "MCU", "ECU", "OTS"}:
            b["shot_size"] = "WS"
    violated["rhythm_plan"].update(dc.rhythm_from_beats(violated["beats"]))
    res2, rc2, _ = check_payload(tmp_path, violated)
    assert rc2 == 2 and "DC-05" in codes_of(res2)
    violated["rhythm_plan"]["override_reason"] = "director explicit override: all-wide experimental cut"
    res3, rc3, _ = check_payload(tmp_path, violated)
    assert rc3 == 0 and not [c for c in res3["codes"] if c["code"] == "DC-05"], res3


def test_check_dc06_empty_required_dept(tmp_path):
    plan, _, _ = make_plan(tmp_path)
    mutated = copy.deepcopy(plan)
    mutated["dept_packets"]["sound-designer"] = []
    res, rc, _ = check_payload(tmp_path, mutated)
    assert rc == 2 and "DC-06" in codes_of(res)


def test_check_dc07_evidence_warning_only(tmp_path):
    plan, _, _ = make_plan(tmp_path)
    mutated = copy.deepcopy(plan)
    mutated["beats"][0]["confidence"] = "P"
    mutated["beats"][0]["evidence"] = []
    res, rc, _ = check_payload(tmp_path, mutated)
    assert rc == 0 and res["ok"] is True
    assert any(c["code"] == "DC-07" and c["severity"] == "warning" for c in res["codes"])


def test_check_dc08_never_rule_forbids_conflict(tmp_path):
    plan, _, _ = make_plan(tmp_path)
    mutated = copy.deepcopy(plan)
    mutated["never_rules"].append({
        "id": "DN-99", "text": "no whip pan", "strength": "never", "confidence": "P",
        "evidence": ["test:fixture"], "forbids": [{"field": "camera", "values": ["whip_pan_reveal"]}],
    })
    mutated["beats"][0]["camera"] = "whip_pan_reveal"
    res, rc, _ = check_payload(tmp_path, mutated)
    assert rc == 2 and "DC-08" in codes_of(res)


def test_check_dc09_ready_false_without_questions(tmp_path):
    plan, _, _ = make_plan(tmp_path)
    mutated = copy.deepcopy(plan)
    mutated["ready"] = False
    mutated["open_questions"] = []
    res, rc, _ = check_payload(tmp_path, mutated)
    assert rc == 2 and "DC-09" in codes_of(res)
    mutated["open_questions"] = ["감독 확인 필요"]
    res2, rc2, _ = check_payload(tmp_path, mutated)
    assert rc2 == 0 and "DC-09" not in codes_of(res2)


def test_plan_free_request_selects_unique_profile_ready_without_profile_flag(tmp_path):
    out = tmp_path / "free-romance-plan.json"
    proc = run(
        "plan", "--request", "로맨스 판타지 90초 세로 드라마",
        "--script", str(FIXTURE), "--format", "micro_drama",
        "--aspect", "r9_16", "--duration", "90", "--out", str(out),
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout
    plan = json.loads(out.read_text(encoding="utf-8"))
    assert plan["profile_id"] == "romance_fantasy"
    assert plan["ready"] is True
    assert plan["open_questions"] == []
    check = run("check", "--plan", str(out), "--json")
    assert check.returncode == 0, check.stdout + check.stderr
    assert json.loads(check.stdout)["ok"] is True


def test_plan_free_request_selects_hidden_heiress_ready(tmp_path):
    out = tmp_path / "free-heiress-plan.json"
    proc = run(
        "plan", "--request", "숨은 상속녀 복수 로맨스 90초 세로 드라마",
        "--script", str(FIXTURE), "--format", "micro_drama",
        "--aspect", "r9_16", "--duration", "90", "--out", str(out),
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout
    plan = json.loads(out.read_text(encoding="utf-8"))
    assert plan["profile_id"] == "hidden_heiress_revenge"
    assert plan["ready"] is True
    check = run("check", "--plan", str(out), "--json")
    assert check.returncode == 0, check.stdout + check.stderr
    assert json.loads(check.stdout)["ok"] is True


def test_plan_free_request_tied_profiles_requires_confirmation(tmp_path):
    out = tmp_path / "ambiguous-plan.json"
    proc = run(
        "plan", "--request", "로맨스 90초 세로 드라마",
        "--script", str(FIXTURE), "--format", "micro_drama",
        "--aspect", "r9_16", "--duration", "90", "--out", str(out),
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout
    plan = json.loads(out.read_text(encoding="utf-8"))
    assert plan["ready"] is False
    assert any("multiple profile candidates" in q for q in plan["open_questions"])


def test_check_dc05_requires_complete_rhythm_plan_keys_and_types(tmp_path):
    plan, _, _ = make_plan(tmp_path)
    mutated = copy.deepcopy(plan)
    mutated["rhythm_plan"] = {
        "cuts_target": len(mutated["beats"]),
        "dr10_ok": True,
        "static_streak_max": 2,
        "override_reason": None,
    }
    res, rc, _ = check_payload(tmp_path, mutated)
    assert rc == 2 and "DC-05" in codes_of(res)
    missing_messages = [c["message"] for c in res["codes"] if c["code"] == "DC-05"]
    for key in ("asl_s", "frac_lt_2_5s", "frac_gt_5s", "cv", "cu_share", "ws_share", "jl_cut_share"):
        assert any(key in msg for msg in missing_messages), key

    wrong_type = copy.deepcopy(plan)
    wrong_type["rhythm_plan"]["asl_s"] = "2.8"
    res2, rc2, _ = check_payload(tmp_path, wrong_type)
    assert rc2 == 2 and any(c["code"] == "DC-05" and "asl_s" in c["message"] for c in res2["codes"])

    wrong_int = copy.deepcopy(plan)
    wrong_int["rhythm_plan"]["cuts_target"] = "33"
    res3, rc3, _ = check_payload(tmp_path, wrong_int)
    assert rc3 == 2 and any(c["code"] == "DC-05" and "cuts_target" in c["message"] for c in res3["codes"])

    wrong_bool = copy.deepcopy(plan)
    wrong_bool["rhythm_plan"]["dr10_ok"] = "true"
    res4, rc4, _ = check_payload(tmp_path, wrong_bool)
    assert rc4 == 2 and any(c["code"] == "DC-05" and "dr10_ok" in c["message"] for c in res4["codes"])


def test_check_dc05_beat_override_does_not_waive_global_rhythm_violations(tmp_path):
    sys.path.insert(0, str(ROOT / "scripts"))
    import directing_compiler as dc
    plan, _, _ = make_plan(tmp_path)
    mutated = copy.deepcopy(plan)
    for b in mutated["beats"]:
        b["shot_size"] = "WS"
    mutated["beats"][0]["override_reason"] = "single-beat override"
    mutated["rhythm_plan"].update(dc.rhythm_from_beats(mutated["beats"]))
    mutated["rhythm_plan"]["override_reason"] = None
    res, rc, _ = check_payload(tmp_path, mutated)
    assert rc == 2 and "DC-05" in codes_of(res)


def test_plan_request_with_genre_hint_still_requires_confirmation_on_tie(tmp_path):
    out = tmp_path / "tied-with-genre.json"
    proc = run(
        "plan", "--request", "로맨스 90초 세로 드라마", "--genre", "로맨스 판타지",
        "--script", str(FIXTURE), "--format", "micro_drama", "--aspect", "r9_16",
        "--duration", "90", "--out", str(out),
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout
    plan = json.loads(out.read_text(encoding="utf-8"))
    assert plan["ready"] is False
    assert any("multiple profile candidates" in q for q in plan["open_questions"])


def test_plan_emotion_fallback_metadata_is_consistent(tmp_path, monkeypatch):
    sys.path.insert(0, str(ROOT / "scripts"))
    import directing_compiler as dc
    prof, sha, err = dc.load_profile("romance_fantasy")
    assert err is None and prof is not None
    beats = dc.parse_markdown_beats(FIXTURE.read_text(encoding="utf-8"))
    monkeypatch.setattr(dc, "dm", None)
    plan = dc.compile_plan(beats, prof, sha, {"axes": {}}, "micro_drama", "r9_16", 90.0, [], [])
    beat = plan["beats"][0]
    assert beat["field_sources"]["emotion_id"] == "fallback"
    assert beat["source"] == "fallback"
    assert beat["confidence"] == "I"


def test_plan_rejects_zero_negative_and_nonfinite_duration(tmp_path):
    for value in ("0", "-5", "nan", "inf"):
        out = tmp_path / f"bad-{value}.json"
        proc = run(
            "plan", "--profile", "romance_fantasy", "--script", str(FIXTURE),
            "--duration", value, "--out", str(out),
        )
        assert proc.returncode == 2, (value, proc.stdout, proc.stderr)
        assert not out.exists()


def test_check_dc04_rejects_invalid_format_and_beat_durations(tmp_path):
    plan, _, _ = make_plan(tmp_path)
    for bad in ("90", 0, -1):
        mutated = copy.deepcopy(plan)
        mutated["format"]["duration_s"] = bad
        res, rc, _ = check_payload(tmp_path, mutated)
        assert rc == 2 and "DC-04" in codes_of(res), bad

    beat_bad = copy.deepcopy(plan)
    beat_bad["beats"][0]["duration_s"] = "3"
    res2, rc2, _ = check_payload(tmp_path, beat_bad)
    assert rc2 == 2 and "DC-03" in codes_of(res2)
