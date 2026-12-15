"""DES-36 §12 acceptance tests 1-13, 16-21: the shared stage gate, QAR parser and locks."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

import pytest

import pre_fixtures as fx  # noqa: F401  (adds cp2 to sys.path)
from cp2 import stage_gate
from cp2.ledger import Ledger, StageLockError

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.stage_lock


def ev(p: Path, **kw) -> dict:
    return stage_gate.evaluate(p, **kw)


# ---- 1: partial script
def test_brf_and_syn_only_stays_in_p1(tmp_path: Path) -> None:
    fx.build(tmp_path, "P0")
    fx.write_stage(tmp_path, "P1")
    (tmp_path / "01_story/PLT.md").unlink()
    (tmp_path / "01_story/SCR.md").unlink()
    r = ev(tmp_path)
    assert r["current"] == "P1"
    assert set(r["stages"]["P1"]["missing"]) == {"PLT", "SCR"}


def test_full_script_without_qar_moves_to_qa1(tmp_path: Path) -> None:
    fx.build(tmp_path, "P1")
    assert ev(tmp_path)["current"] == "QA1"


def test_script_content_checks(tmp_path: Path) -> None:
    fx.build(tmp_path, "P1")
    (tmp_path / "01_story/SYN.md").write_text("# SYN\n", encoding="utf-8")
    (tmp_path / "01_story/SCR.md").write_text("# SCR\n\n## S01\n\n지문만\n", encoding="utf-8")
    codes = {f["code"] for f in stage_gate.check_script(tmp_path)}
    assert {"SC02", "SC06", "SC10"} <= codes
    assert ev(tmp_path)["current"] == "P1"


# ---- 2: bible
def test_bible_partial_or_unassigned_stays_in_p2(tmp_path: Path) -> None:
    fx.build(tmp_path, "QA1")
    fx.write_stage(tmp_path, "P2")
    (tmp_path / "02_bible/SND.md").unlink()
    assert ev(tmp_path)["current"] == "P2"
    fx.write_stage(tmp_path, "P2")
    (tmp_path / "02_bible/bible-inventory.json").write_text(
        json.dumps({"entries": [{"entity": "소품", "kind": "PRP", "ref": None}]}), encoding="utf-8")
    r = ev(tmp_path)
    assert r["current"] == "P2" and any("unassigned" in p for p in r["stages"]["P2"]["problems"])


# ---- 3: DNT
def test_missing_or_incomplete_dnt_blocks_p3(tmp_path: Path) -> None:
    fx.build(tmp_path, "P2")
    assert ev(tmp_path)["current"] == "DNT"
    fx.write_stage(tmp_path, "DNT")
    assert ev(tmp_path)["current"] == "P3"
    dnt = tmp_path / "03_conti/DNT.md"
    dnt.write_text(dnt.read_text(encoding="utf-8").replace("5. 카메라 철학: 거리", "5. 카메라 철학:", 1), encoding="utf-8")
    r = ev(tmp_path)
    assert r["current"] == "DNT" and any("item 5" in p for p in r["stages"]["DNT"]["problems"])


# ---- 4: timeline
def test_board_cut_sum_must_match_runtime(tmp_path: Path) -> None:
    fx.build(tmp_path, "P3")
    fx.write_stage(tmp_path, "P4", runtime=6.0)
    assert ev(tmp_path)["current"] == "QA2"
    hdr = tmp_path / "04_board/index-header.json"
    data = json.loads(hdr.read_text(encoding="utf-8"))
    data["runtime_s"] = 9.0
    hdr.write_text(json.dumps(data), encoding="utf-8")
    assert ev(tmp_path)["current"] == "P4"


# ---- 5/9/10/11: orphaned, ledger
def test_later_artifacts_without_earlier_stages_are_orphaned(tmp_path: Path) -> None:
    fx.write_stage(tmp_path, "P3")          # only CNT/CTY exist
    r = ev(tmp_path)
    assert r["current"] == "P0"
    assert "03_conti/CNT.md" in r["orphaned"]
    assert (tmp_path / "03_conti/CNT.md").is_file()      # never deleted


def test_stale_downstream_pulls_current_back(tmp_path: Path) -> None:
    fx.build(tmp_path, "P3", register=True)
    assert ev(tmp_path)["current"] == "QA2" or ev(tmp_path)["current"] == "P4"
    book = Ledger.load(tmp_path)
    scr = tmp_path / "01_story/SCR.md"
    scr.write_text(scr.read_text(encoding="utf-8") + "\n수정\n", encoding="utf-8")
    cnt = book.artifacts["CNT"][-1]
    cnt["consumes"] = ["SCR@v1"]
    book._save(book.artifacts)
    book.register("SCR", scr.relative_to(tmp_path), 2, [])
    r = ev(tmp_path)
    assert "CNT" in r["stale"]
    assert r["current"] == "P3"                                    # P3 (stale CNT) is now the lowest unsatisfied gate


def test_sha_mismatch_breaks_exit(tmp_path: Path) -> None:
    fx.build(tmp_path, "P1", register=True)
    (tmp_path / "01_story/SYN.md").write_text("# SYN\n\n## 로그라인\n\n바뀐 내용.\n", encoding="utf-8")
    r = ev(tmp_path)
    assert r["current"] == "P1" and any("sha256" in p for p in r["stages"]["P1"]["problems"])


def test_unregistered_artifact_when_ledger_exists(tmp_path: Path) -> None:
    fx.build(tmp_path, "P1", register=True)
    fx.write_stage(tmp_path, "P2")           # not registered
    r = ev(tmp_path)
    assert "CHR-01" in r["unregistered"]


# ---- 6/7/8/9: QAR parser
def _qar(tmp: Path, name: str, body: str) -> None:
    (tmp / "qa").mkdir(exist_ok=True)
    (tmp / "qa" / name).write_text(body, encoding="utf-8")


def test_qar_uses_numeric_round_order(tmp_path: Path) -> None:
    _qar(tmp_path, "QAR-1-r2.md", "verdict: PASS\n")
    _qar(tmp_path, "QAR-1-r10.md", "verdict: REVISE\n")
    assert stage_gate.qar_report(tmp_path, None, "QAR-1")["status"] == "fail"


def test_qar_ignores_pass_word_in_body(tmp_path: Path) -> None:
    _qar(tmp_path, "QAR-1.md", "# QAR-1\nPASS 기준: 첫 3초 훅\nverdict: pending\n")
    assert stage_gate.qar_report(tmp_path, None, "QAR-1")["status"] == "missing"
    _qar(tmp_path, "QAR-1.md", "# QAR-1\nPASS 기준: 첫 3초 훅\n")
    assert stage_gate.qar_report(tmp_path, None, "QAR-1")["status"] == "missing"


def test_qar_pass_with_residual_after_round_two(tmp_path: Path) -> None:
    _qar(tmp_path, "QAR-2.md", "verdict: REVISE\nround: 2\nresidual_risk: 말속도 경계\n")
    assert stage_gate.qar_report(tmp_path, None, "QAR-2")["status"] == "pass_with_residual"
    _qar(tmp_path, "QAR-2.md", "verdict: REVISE\nround: 1\nresidual_risk: 말속도 경계\n")
    assert stage_gate.qar_report(tmp_path, None, "QAR-2")["status"] == "fail"


def test_qar_blocked_for_rights_regardless_of_round(tmp_path: Path) -> None:
    _qar(tmp_path, "QAR-2.md", "verdict: REVISE\nround: 2\nresidual_risk: 있음\nblocking_exception: 실존 인물 권리\n")
    assert stage_gate.qar_report(tmp_path, None, "QAR-2")["status"] == "blocked"
    fx.build(tmp_path, "P4")
    assert ev(tmp_path)["current"] == "QA2"


def test_qar1_double_rethink_proceeds_with_best_variant(tmp_path: Path) -> None:
    _qar(tmp_path, "QAR-1.md", "verdict: RETHINK\nround: 2\nproceed_with_best_variant: true\n")
    assert stage_gate.qar_report(tmp_path, None, "QAR-1")["status"] == "pass_with_residual"


def test_inline_reviewer_warns(tmp_path: Path) -> None:
    fx.build(tmp_path, "QA1")
    _qar(tmp_path, "QAR-1.md", "verdict: PASS\nreviewer_mode: inline\n")
    assert any("inline" in w for w in ev(tmp_path)["warnings"])


# ---- 11b: P6 generation-plan evidence
def test_p6_accepts_batch_manifest_as_generation_plan_evidence(tmp_path: Path) -> None:
    fx.build(tmp_path, "P6")
    (tmp_path / "06_prompt/GEN.md").unlink()
    (tmp_path / "06_prompt/VPR-01.map.json").write_text(json.dumps({"id": "VPR-01", "gen": "GEN-01"}), encoding="utf-8")
    (tmp_path / "batch.json").write_text(json.dumps({
        "index": "04_board/index.csv",
        "packets": [{"map": "06_prompt/VPR-01.map.json", "prompt": "06_prompt/VPR-01.md"}],
    }), encoding="utf-8")
    assert ev(tmp_path)["current"] == "QA4"


def test_p6_fixed_block_baseline_json_is_not_generation_plan_evidence(tmp_path: Path) -> None:
    fx.build(tmp_path, "P6")
    (tmp_path / "06_prompt/GEN.md").unlink()
    (tmp_path / "06_prompt/GEN-01.json").write_text(json.dumps({"fixed_block_hash": {}}), encoding="utf-8")
    r = ev(tmp_path)
    assert r["current"] == "P6" and "GEN" in r["stages"]["P6"]["missing"]


# ---- 12: routes and waivers
def test_route_skip_allows_complete_without_prompts(tmp_path: Path) -> None:
    fx.build(tmp_path, "QA-A", skip=("P5B_VOICE",), register=True)
    (tmp_path / "00_brief/index.json").write_text(json.dumps({"ready": True, "route": "R-ANIMATIC"}), encoding="utf-8")
    fx.register_all(tmp_path)
    assert ev(tmp_path)["pre_complete"] is True
    (tmp_path / "00_brief/index.json").write_text(json.dumps({"ready": True, "route": "R-HYBRID"}), encoding="utf-8")
    r = ev(tmp_path)
    assert r["pre_complete"] is False and r["current"] == "P6"


def test_waiver_requires_reason_and_approver(tmp_path: Path) -> None:
    fx.build(tmp_path, "QA-A", skip=("P5B_VOICE",), register=True)
    rul = tmp_path / "00_brief/RUL-01.md"
    rul.write_text("waived_stage: P6\nreason: 사용자 요청: 프롬프트 불필요\n", encoding="utf-8")
    book = Ledger.load(tmp_path)
    book.register("RUL-01", rul.relative_to(tmp_path), 1, [], enforce_stage=False)
    assert ev(tmp_path)["current"] == "P6"          # no approved_by -> not a waiver
    rul.write_text("waived_stage: P6\nreason: 사용자 요청\napproved_by: user\n", encoding="utf-8")
    book = Ledger.load(tmp_path)
    book.register("RUL-01", rul.relative_to(tmp_path), 2, [], enforce_stage=False)
    r = ev(tmp_path)
    assert r["stages"]["P6"]["waived"]["approved_by"] == "user"
    assert r["current"] == "QA4" or r["stages"]["P6"]["exit"]


def test_text_only_endpoint_never_allows_entry(tmp_path: Path) -> None:
    fx.build(tmp_path, "QA2", register=True)
    r = ev(tmp_path, endpoint="text")
    assert r["current"] is None and r["pre_complete"] is False
    assert any("text-only" in b for b in r["entry_blockers"])


def test_full_complete_project_is_pre_complete(tmp_path: Path) -> None:
    fx.build(tmp_path, "QA4", register=True)
    r = ev(tmp_path)
    assert r["current"] is None and r["pre_complete"] is True


# ---- 16-20: registration lock (B5)
def _locked_book(tmp_path: Path, upto: str) -> Ledger:
    fx.build(tmp_path, upto, register=True)
    return Ledger.load(tmp_path)


def test_forward_registration_is_blocked_without_bridge(tmp_path: Path) -> None:
    fx.build(tmp_path, "P1", register=True)          # QAR-1 absent
    fx.write_stage(tmp_path, "P2")
    with pytest.raises(StageLockError) as err:
        Ledger.load(tmp_path).register("WLD", "02_bible/WLD.md", 1, [])
    assert err.value.blocker["blocked_by"] == "QA1"
    assert err.value.blocker["next_action"]


def test_cnt_blocked_without_dnt(tmp_path: Path) -> None:
    fx.build(tmp_path, "P2", skip=("DNT",), register=True)
    fx.write_stage(tmp_path, "P3")
    with pytest.raises(StageLockError) as err:
        Ledger.load(tmp_path).register("CNT", "03_conti/CNT.md", 1, [])
    assert err.value.blocker["blocked_by"] == "DNT"


def test_rework_and_draft_and_backward_registration_allowed(tmp_path: Path) -> None:
    book = _locked_book(tmp_path, "P3")
    scr = tmp_path / "01_story/SCR.md"
    scr.write_text(scr.read_text(encoding="utf-8") + "\n수정\n", encoding="utf-8")
    book.register("SCR", "01_story/SCR.md", 2, [])            # backward: allowed, stale propagates
    after = Ledger.load(tmp_path)
    assert after.status("SCR") == "current" and after.artifacts["SCR"][-1]["version"] == 2
    assert after.artifacts["SCR"][0]["status"] == "superseded"


def test_same_stage_rework_allowed(tmp_path: Path) -> None:
    book = _locked_book(tmp_path, "P1")
    syn = tmp_path / "01_story/SYN.md"
    syn.write_text(syn.read_text(encoding="utf-8") + "\n보강\n", encoding="utf-8")
    book.register("SYN", "01_story/SYN.md", 2, [])
    assert Ledger.load(tmp_path).status("SYN") == "current"


def test_waived_stage_unblocks_next_registration(tmp_path: Path) -> None:
    fx.build(tmp_path, "P1", register=True)
    fx.write_stage(tmp_path, "P2")
    rul = tmp_path / "00_brief/RUL-01.md"
    rul.write_text("waived_stage: QA1\nreason: 경량 모드\napproved_by: user\n", encoding="utf-8")
    book = Ledger.load(tmp_path)
    book.register("RUL-01", "00_brief/RUL-01.md", 1, [])      # RUL is never locked
    book.register("WLD", "02_bible/WLD.md", 1, [])


@pytest.mark.parametrize("artifact,stage", [
    ("REF-CHR-01-voice", "P2"), ("REF-CHR-01-speech-video", "P2"), ("REF-NAR-voice", "P2"),
    ("REF-SND-01-rights", "P2"), ("REF-CHR-01-front", "P5"), ("QAR-2", "QA2"),
    ("DNT", "DNT"), ("VPR-01", "P6"), ("MPR-01", "P6"), ("RUL-01", None), ("TAK-01-1", None),
])
def test_artifact_stage_mapping(artifact: str, stage: str | None) -> None:
    assert stage_gate.stage_of_artifact(artifact) == stage


def test_cli_blocks_with_json_and_exit_1(tmp_path: Path) -> None:
    fx.build(tmp_path, "P1", register=True)
    fx.write_stage(tmp_path, "P2")
    cmd = [sys.executable, str(ROOT / "video-preproduction-skills/scripts/ledger.py"), "--project", str(tmp_path),
           "register", "WLD", "02_bible/WLD.md", "1"]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    assert proc.returncode == 1
    out = json.loads(proc.stdout)
    assert out["blocked_by"] == "QA1" and out["missing"] and out["next_action"]


def test_env_off_bypasses_with_warning(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture) -> None:
    fx.build(tmp_path, "P1", register=True)
    fx.write_stage(tmp_path, "P2")
    monkeypatch.setenv("CP2_STAGE_LOCK", "off")
    Ledger._warned_env_off = False
    Ledger.load(tmp_path).register("WLD", "02_bible/WLD.md", 1, [])
    assert "stage lock disabled" in capsys.readouterr().err


# ---- 21: single source of truth
def test_rules_are_defined_only_in_stage_gate() -> None:
    offenders = []
    for path in list((ROOT / "scripts").glob("*.py")) + list((ROOT / "video-preproduction-skills/scripts").glob("*.py")):
        text = path.read_text(encoding="utf-8")
        for needle in ("VERDICT_LINE", "PREFIX_STAGE =", "ROUTE_SKIPS ="):
            if needle in text:
                offenders.append((path.name, needle))
    assert offenders == []


# ---- external audit regressions (D1, D2, D3, D5, D7, D8, D9)
def test_header_qar_list_is_not_evidence(tmp_path: Path) -> None:
    fx.build(tmp_path, "P4", register=True)
    for qar in ("QAR-1", "QAR-2"):
        (tmp_path / "qa" / f"{qar}.md").unlink(missing_ok=True)
    hdr = tmp_path / "04_board/index-header.json"
    data = json.loads(hdr.read_text(encoding="utf-8"))
    data["QAR"] = ["QAR-1", "QAR-2", "QAR-3", "QAR-4"]
    hdr.write_text(json.dumps(data), encoding="utf-8")
    r = ev(tmp_path)
    assert all(info["status"] == "missing" for info in r["qar"].values())
    assert r["current"] == "QA1" and r["pre_complete"] is False


def test_newer_unregistered_revise_beats_older_registered_pass(tmp_path: Path) -> None:
    fx.build(tmp_path, "QA1", register=True)
    Ledger.load(tmp_path).register("QAR-1", "qa/QAR-1.md", 1, [], enforce_stage=False)
    _qar(tmp_path, "QAR-1-r10.md", "verdict: REVISE\n")
    assert stage_gate.qar_report(tmp_path, None, "QAR-1")["status"] == "fail"


@pytest.mark.parametrize("body,expected", [
    ("verdict: PASS | REVISE | RETHINK\n", "missing"),
    ("verdict: PASS / REVISE\n", "missing"),
    ("verdict: <PASS>\n", "missing"),
    ("**Verdict:** PASS\n", "pass"),
    ("판정: **PASS**\n", "pass"),
    ("- **판정**: PASS\n", "pass"),
])
def test_verdict_markup_and_unfilled_template(tmp_path: Path, body: str, expected: str) -> None:
    _qar(tmp_path, "QAR-1.md", body)
    assert stage_gate.qar_report(tmp_path, None, "QAR-1")["status"] == expected


def test_blocked_qar_cannot_be_waived(tmp_path: Path) -> None:
    fx.build(tmp_path, "QA3", skip=("P5B_VOICE",), register=True)
    _qar(tmp_path, "QAR-2.md", "verdict: REVISE\nround: 2\nresidual_risk: 있음\nblocking_exception: 실존 인물 권리\n")
    rul = tmp_path / "00_brief/RUL-01.md"
    rul.write_text("waived_stage: QA2\nreason: 시간 부족\napproved_by: user\n", encoding="utf-8")
    Ledger.load(tmp_path).register("RUL-01", "00_brief/RUL-01.md", 1, [])
    r = ev(tmp_path)
    assert r["current"] == "QA2" and r["stages"]["QA2"]["waived"] is None


def test_qa_gate_waiver_needs_the_user_not_the_agent(tmp_path: Path) -> None:
    fx.build(tmp_path, "P1", register=True)
    rul = tmp_path / "00_brief/RUL-01.md"
    rul.write_text("waived_stage: QA1\nreason: 자체 판단\napproved_by: director\n", encoding="utf-8")
    Ledger.load(tmp_path).register("RUL-01", "00_brief/RUL-01.md", 1, [])
    assert ev(tmp_path)["current"] == "QA1"                         # agent-signed waiver of a QA gate is ignored
    rul2 = tmp_path / "00_brief/RUL-02.md"
    rul2.write_text("waived_stage: P2\nreason: 경량 모드\napproved_by: director\n", encoding="utf-8")
    Ledger.load(tmp_path).register("RUL-02", "00_brief/RUL-02.md", 1, [])
    assert ev(tmp_path)["stages"]["P2"]["waived"]["approved_by"] == "director"   # non-gate stages: director may waive with a reason


def test_single_gen_multishot_exempts_voice_lock_while_multi_gen_enforces_it(tmp_path: Path) -> None:
    import json
    import stage_bridge
    (tmp_path / "04_board").mkdir(parents=True)
    (tmp_path / "02_bible").mkdir(parents=True)
    (tmp_path / "02_bible/model-facts.json").write_text(
        json.dumps({"facts": {"max_duration_s": {"value": 15}, "voice_reference": {"value": {"custom_audio_clone": False}}}}),
        encoding="utf-8",
    )
    (tmp_path / "04_board/index-header.json").write_text(
        json.dumps({"audio_path": "native", "runtime_s": 15.0, "model_facts_ref": "02_bible/model-facts.json"}),
        encoding="utf-8",
    )
    # Case 1: 3 cuts all in GEN-01 -> single_gen_multishot=True, no P5B_VOICE needed
    (tmp_path / "04_board/index.csv").write_text(
        "cut,dialogue,speakers_onscreen,speakers_offscreen,gen\n"
        "S01-C01,D001,CHR-02@v1,none,GEN-01@v1\n"
        "S02-C01,D002,CHR-02@v1,none,GEN-01@v1\n"
        "S03-C01,D003,CHR-02@v1,none,GEN-01@v1\n",
        encoding="utf-8",
    )
    assert stage_gate._voice_required(tmp_path) is False
    audit1 = stage_bridge._audit_audio_path(
        tmp_path,
        json.loads((tmp_path / "04_board/index-header.json").read_text()),
        [{"dialogue": "D001", "speakers_onscreen": "CHR-02@v1", "speakers_offscreen": "none", "gen": "GEN-01@v1"},
         {"dialogue": "D002", "speakers_onscreen": "CHR-02@v1", "speakers_offscreen": "none", "gen": "GEN-01@v1"}],
    )
    assert audit1["single_gen_multishot"] is True
    assert audit1["warnings"] == []

    # Case 2: CHR-02 spans GEN-01 and GEN-02 -> P5B_VOICE required + Voice-Lock warning
    (tmp_path / "04_board/index.csv").write_text(
        "cut,dialogue,speakers_onscreen,speakers_offscreen,gen\n"
        "S01-C01,D001,CHR-02@v1,none,GEN-01@v1\n"
        "S02-C01,D002,CHR-02@v1,none,GEN-02@v1\n",
        encoding="utf-8",
    )
    assert stage_gate._voice_required(tmp_path) is True
    audit2 = stage_bridge._audit_audio_path(
        tmp_path,
        json.loads((tmp_path / "04_board/index-header.json").read_text()),
        [{"dialogue": "D001", "speakers_onscreen": "CHR-02@v1", "speakers_offscreen": "none", "gen": "GEN-01@v1"},
         {"dialogue": "D002", "speakers_onscreen": "CHR-02@v1", "speakers_offscreen": "none", "gen": "GEN-02@v1"}],
    )
    assert audit2["single_gen_multishot"] is False
    assert audit2["recurring_speakers"] == ["CHR-02"]
    assert audit2["warnings"]


def test_voice_required_no_dialogue_separate(tmp_path):
    """none(no_dialogue) rows only + separate audio -> voice lock not required (DES-38 family regression)."""
    import json as _json
    (tmp_path / "04_board").mkdir(parents=True)
    (tmp_path / "04_board/index-header.json").write_text(
        _json.dumps({"audio_path": "separate", "runtime_s": 210.0}), encoding="utf-8")
    (tmp_path / "04_board/index.csv").write_text(
        "cut,dialogue,speakers_onscreen,speakers_offscreen,gen\n"
        "S01-C01,none(no_dialogue),none,none,GEN-01@v1\n"
        "S01-C02,none(no_dialogue),none,none,GEN-01@v1\n",
        encoding="utf-8")
    from cp2 import stage_gate
    assert stage_gate._voice_required(tmp_path) is False


def test_voice_required_dialogue_separate(tmp_path):
    """any real dialogue row + separate audio -> voice lock still required."""
    import json as _json
    (tmp_path / "04_board").mkdir(parents=True)
    (tmp_path / "04_board/index-header.json").write_text(
        _json.dumps({"audio_path": "separate", "runtime_s": 210.0}), encoding="utf-8")
    (tmp_path / "04_board/index.csv").write_text(
        "cut,dialogue,speakers_onscreen,speakers_offscreen,gen\n"
        "S01-C01,none(no_dialogue),none,none,GEN-01@v1\n"
        "S01-C02,D001,CHR-01@v1,none,GEN-01@v1\n",
        encoding="utf-8")
    from cp2 import stage_gate
    assert stage_gate._voice_required(tmp_path) is True


def test_voice_required_no_dialogue_missing_index(tmp_path):
    """index.csv absent -> conservative: separate audio still requires voice lock."""
    import json as _json
    (tmp_path / "04_board").mkdir(parents=True)
    (tmp_path / "04_board/index-header.json").write_text(
        _json.dumps({"audio_path": "separate", "runtime_s": 210.0}), encoding="utf-8")
    from cp2 import stage_gate
    assert stage_gate._voice_required(tmp_path) is True


# ---- DES-64: ANIM / QA-A animatic review gate
def test_animatic_stage_order_and_entry_lock(tmp_path: Path) -> None:
    fx.build(tmp_path, "P5B_VOICE", register=True)
    r = ev(tmp_path)
    assert r["current"] == "ANIM" and r["pre_complete"] is False
    fx.write_stage(tmp_path, "ANIM")
    fx.register_all(tmp_path)
    assert ev(tmp_path)["current"] == "QA-A"
    fx.write_stage(tmp_path, "QA-A")
    fx.register_all(tmp_path)
    assert ev(tmp_path)["current"] in ("P6", None)


def test_animatic_revise_marks_anim_unfinished(tmp_path: Path) -> None:
    fx.build(tmp_path, "ANIM", register=True)
    review_path = tmp_path / "06_animatic/review.json"
    review = json.loads(review_path.read_text(encoding="utf-8"))
    review["verdict"] = "REVISE"
    review["cuts"][0]["verdict"] = "revise"
    review["cuts"][0]["issue_target"] = "index"
    review["cuts"][0]["checks"]["rhythm"] = {"verdict": "revise", "note": "too long"}
    review_path.write_text(json.dumps(review), encoding="utf-8")
    r = ev(tmp_path)
    assert r["current"] == "ANIM"
    problems = r["stages"]["ANIM"]["problems"]
    assert any("revise cuts" in p for p in problems)


def test_animatic_missing_build_is_current_anim(tmp_path: Path) -> None:
    fx.build(tmp_path, "P5B_VOICE", skip=("P5B_VOICE",), register=True)
    r = ev(tmp_path)
    assert r["current"] == "ANIM"
    assert r["stages"]["ANIM"]["missing"] == ["06_animatic/v*/build.json", "06_animatic/review.json"]


def test_qa_a_rejects_stale_qar(tmp_path: Path) -> None:
    fx.build(tmp_path, "QA4", register=True)
    qar = tmp_path / "qa/QAR-A.md"
    lines = ["build_sha256: " + "0" * 64 if line.startswith("build_sha256:") else line
             for line in qar.read_text(encoding="utf-8").splitlines()]
    qar.write_text("\n".join(lines) + "\n", encoding="utf-8")
    r = ev(tmp_path)
    assert r["current"] == "QA-A"
    assert any("QAR-A stale" in p for p in r["stages"]["QA-A"]["problems"])


def test_animatic_and_qa_a_waiver_rules(tmp_path: Path) -> None:
    fx.build(tmp_path, "QA-A", skip=("P5B_VOICE",), register=True)
    # QA-A waiver without user approval is rejected (gate stage)
    qar = tmp_path / "qa/QAR-A.md"
    saved = qar.read_text(encoding="utf-8")
    qar.unlink()
    rul = tmp_path / "00_brief/RUL-02.md"
    rul.write_text("waived_stage: QA-A\nreason: test\napproved_by: director\n", encoding="utf-8")
    book = Ledger.load(tmp_path)
    book.register("RUL-02", rul.relative_to(tmp_path), 1, [], enforce_stage=False)
    r = ev(tmp_path)
    assert r["stages"]["QA-A"]["exit"] is False
    rul.write_text("waived_stage: QA-A\nreason: test\napproved_by: user\n", encoding="utf-8")
    book = Ledger.load(tmp_path)
    book.register("RUL-02", rul.relative_to(tmp_path), 2, [], enforce_stage=False)
    r = ev(tmp_path)
    assert r["stages"]["QA-A"]["waived"]["approved_by"] == "user" and r["stages"]["QA-A"]["exit"] is True
    # ANIM waiver allows a director approval (non-gate stage)
    import shutil as _shutil
    _shutil.rmtree(tmp_path / "06_animatic")
    rul_anim = tmp_path / "00_brief/RUL-03.md"
    rul_anim.write_text("waived_stage: ANIM\nreason: legacy project\napproved_by: director\n", encoding="utf-8")
    book = Ledger.load(tmp_path)
    book.register("RUL-03", rul_anim.relative_to(tmp_path), 1, [], enforce_stage=False)
    r = ev(tmp_path)
    assert r["stages"]["ANIM"]["waived"]["approved_by"] == "director" and r["stages"]["ANIM"]["exit"] is True
    qar.write_text(saved, encoding="utf-8")


def test_route_animatic_requires_anim_not_just_qa3(tmp_path: Path) -> None:
    fx.build(tmp_path, "QA3", skip=("P5B_VOICE",), register=True)
    (tmp_path / "00_brief/index.json").write_text(json.dumps({"ready": True, "route": "R-ANIMATIC"}), encoding="utf-8")
    fx.register_all(tmp_path)
    r = ev(tmp_path)
    assert r["current"] == "ANIM" and r["pre_complete"] is False


# ---- DES-66/67: DPLAN artifact and gate_strict
@pytest.mark.parametrize("artifact,stage", [("DPLAN", "P2")])
def test_dplan_stage_mapping(artifact: str, stage: str) -> None:
    assert stage_gate.stage_of_artifact(artifact) == stage


def test_dplan_p2_is_optional_without_file_or_gate_strict(tmp_path: Path) -> None:
    fx.build(tmp_path, "P2", register=True)
    found, missing, problems = stage_gate._stage_artifacts(tmp_path, "P2", {})
    assert "DPLAN" not in missing and not problems
    plan = tmp_path / "02_bible/DIRECTING_PLAN.json"
    plan.write_text(json.dumps({"schema": "directing-plan-v1"}), encoding="utf-8")
    found, missing, problems = stage_gate._stage_artifacts(tmp_path, "P2", {})
    assert "02_bible/DIRECTING_PLAN.json" in found and "DPLAN" not in missing


def test_dplan_required_when_gate_strict_true(tmp_path: Path) -> None:
    fx.build(tmp_path, "P2", register=True)
    ledger = tmp_path / "ledger.json"
    data = json.loads(ledger.read_text(encoding="utf-8"))
    data["gate_strict"] = True
    ledger.write_text(json.dumps(data), encoding="utf-8")
    assert stage_gate.LedgerView.load(tmp_path).gate_strict is True
    found, missing, problems = stage_gate._stage_artifacts(tmp_path, "P2", {})
    assert "DPLAN" in missing
    (tmp_path / "02_bible/DIRECTING_PLAN.json").write_text("{}", encoding="utf-8")
    found, missing, problems = stage_gate._stage_artifacts(tmp_path, "P2", {})
    assert "DPLAN" not in missing and "02_bible/DIRECTING_PLAN.json" in found


def test_ledger_view_gate_strict_defaults_false_and_ledger_save_preserves(tmp_path: Path) -> None:
    fx.build(tmp_path, "P1", register=True)
    assert stage_gate.LedgerView.load(tmp_path).gate_strict is False
    ledger = tmp_path / "ledger.json"
    data = json.loads(ledger.read_text(encoding="utf-8"))
    data["gate_strict"] = True
    ledger.write_text(json.dumps(data), encoding="utf-8")
    book = Ledger.load(tmp_path)
    book._save(book.artifacts)
    saved = json.loads(ledger.read_text(encoding="utf-8"))
    assert saved["gate_strict"] is True
