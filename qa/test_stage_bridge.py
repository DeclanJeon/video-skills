"""Unit and CLI-flag smoke tests for orchestrator stage_bridge.py."""
from __future__ import annotations

import csv
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import stage_bridge  # noqa: E402
import pre_fixtures as fx  # noqa: E402


def test_stage_s0_without_project() -> None:
    payload = stage_bridge.build_bridge_payload(project=None, stage="S0", goal="final", genre=None)
    assert payload["stage"] == "S0"
    assert payload["phase_owner"] == "orchestrator"
    assert any("preflight.py" in cmd for cmd in payload["mandatory_commands"])
    assert any("genre_profile.py" in cmd for cmd in payload["mandatory_commands"])


def test_canonical_dirs_and_failed_qar_block_advancement(tmp_path: Path) -> None:
    # DES-36: stages are judged by the lowest unsatisfied gate, so the fixture must be a complete P0-P4 project.
    fx.build(tmp_path, "P4")
    (tmp_path / "00_brief/index.json").write_text(json.dumps({"genre": "drama", "ready": True}), encoding="utf-8")

    # Failed QAR-2 must keep detected_stage at QA2 instead of advancing to P5
    qa_dir = tmp_path / "qa"
    (qa_dir / "QAR-2.md").write_text("# QAR-2\nverdict: REVISE\n", encoding="utf-8")

    payload = stage_bridge.build_bridge_payload(project=tmp_path, stage="auto", goal="final", genre=None)
    assert payload["inspection"]["artifacts"]["script"] is True
    assert payload["inspection"]["artifacts"]["assets"] is True
    assert payload["stage"] == "QA2"

    # Once QAR-2 is PASS, stage advances to P5
    (qa_dir / "QAR-2.md").write_text("# QAR-2\nverdict: PASS\n", encoding="utf-8")
    payload_pass = stage_bridge.build_bridge_payload(project=tmp_path, stage="auto", goal="final", genre=None)
    assert payload_pass["stage"] == "P5"


def test_detects_drama_and_voice_lock_warning(tmp_path: Path) -> None:
    fx.build(tmp_path, "P4", skip=("QA2",))
    (tmp_path / "00_brief/index.json").write_text(json.dumps({"genre": "drama", "ready": True}), encoding="utf-8")
    prompt_dir = tmp_path / "06_prompt"
    prompt_dir.mkdir()
    (prompt_dir / "model-facts.json").write_text(
        json.dumps({"facts": {"voice_reference": {"value": {"custom_audio_clone": False}}}}),
        encoding="utf-8",
    )
    board = tmp_path / "04_board"
    (board / "index-header.json").write_text(
        json.dumps({"runtime_s": 6.0, "audio_path": "native", "model_facts_ref": "06_prompt/model-facts.json", "production_tier": "studio_full"}),
        encoding="utf-8",
    )
    with (board / "index.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["cut", "t_start", "t_end", "dialogue", "speakers_onscreen", "speakers_offscreen"])
        writer.writeheader()
        writer.writerow({"cut": "S01-C01", "t_start": "0", "t_end": "3", "dialogue": "D001", "speakers_onscreen": "CHR-01@v1", "speakers_offscreen": "none"})
        writer.writerow({"cut": "S01-C02", "t_start": "3", "t_end": "6", "dialogue": "D002", "speakers_onscreen": "CHR-01@v1", "speakers_offscreen": "none"})

    payload = stage_bridge.build_bridge_payload(project=tmp_path, stage="auto", goal="final", genre=None)
    assert payload["stage"] == "QA2"
    assert payload["is_drama"] is True
    assert payload["recommended_bridge_stage"] == "P5B_VOICE"
    assert any("drama_rhythm_lint.py" in cmd for cmd in payload["mandatory_commands"])
    assert any("custom_audio_clone=false" in w for w in payload["bridge_warnings"])


def test_goal_pre_caps_qa4_next_stage() -> None:
    payload = stage_bridge.build_bridge_payload(project=None, stage="QA4", goal="pre", genre="drama")
    assert payload["next_stage"] == "DONE"


def test_all_stage_mandatory_skill_paths_exist() -> None:
    for stage in stage_bridge.STAGES:
        payload = stage_bridge.build_bridge_payload(project=None, stage=stage, goal="final", genre="drama")
        for rel in payload["mandatory_read_skills"]:
            assert (ROOT / rel).is_file(), f"Missing {rel} in stage {stage}"


def test_all_stage_mandatory_command_flags_exist_in_help() -> None:
    help_cache: dict[tuple[str, ...], str] = {}
    for stage in stage_bridge.STAGES:
        payload = stage_bridge.build_bridge_payload(project=None, stage=stage, goal="final", genre="drama")
        for cmd in payload["mandatory_commands"]:
            tokens = shlex.split(cmd)
            assert tokens[0] == "python3", f"Expected python3 command: {cmd}"
            script_rel = tokens[1]
            script_path = ROOT / script_rel
            assert script_path.is_file(), f"Missing script {script_rel} in stage {stage}"

            # Check subcommand if first arg after script is a bare word (e.g. build/lint/validate/ready/inspect-env/finish)
            subcmd: list[str] = []
            if len(tokens) > 2 and not tokens[2].startswith("-") and not tokens[2].startswith("<"):
                subcmd = [tokens[2]]

            cache_key = (script_rel, *subcmd)
            if cache_key not in help_cache:
                proc = subprocess.run(
                    ["python3", str(script_path), *subcmd, "--help"],
                    cwd=str(ROOT),
                    capture_output=True,
                    text=True,
                    env={**os.environ, "COLUMNS": "200", "NO_COLOR": "1", "TERM": "dumb"},
                )
                assert proc.returncode == 0, f"--help failed for {cache_key}: {proc.stderr}"
                help_cache[cache_key] = proc.stdout + "\n" + proc.stderr

            help_text = help_cache[cache_key]
            for flag in re.findall(r"--[a-z0-9-]+", cmd):
                assert flag in help_text, f"Flag {flag} not in --help of {cache_key} (stage {stage})"


import pytest  # noqa: E402


@pytest.mark.parametrize("stage,goal", [("P7", "post"), ("QAF", "final"), ("GEN", "pro")])
def test_forced_stage_ahead_of_detected_reports_stage_gap(tmp_path: Path, stage: str, goal: str) -> None:
    payload = stage_bridge.build_bridge_payload(project=tmp_path, stage=stage, goal=goal, genre=None)
    assert payload["stage_gap"] and payload["stage_gap"][0].startswith(f"requested={stage} detected=P0")
    assert any(w.startswith("stage_gap:") for w in payload["bridge_warnings"])


def test_goal_warning_uses_detected_stage_when_stage_forced(tmp_path: Path) -> None:
    payload = stage_bridge.build_bridge_payload(project=tmp_path, stage="P7", goal="post", genre=None)
    assert any("detected_stage='P0'" in w for w in payload["bridge_warnings"])


def test_no_gap_when_stage_matches_or_is_s0(tmp_path: Path) -> None:
    assert stage_bridge.build_bridge_payload(project=tmp_path, stage="auto", goal="final", genre=None)["stage_gap"] == []
    assert stage_bridge.build_bridge_payload(project=None, stage="S0", goal="final", genre=None)["stage_gap"] == []


def test_stage_gap_keeps_exit_code_zero(tmp_path: Path) -> None:
    assert stage_bridge.main(["--project", str(tmp_path), "--stage", "P7", "--goal", "post", "--json"]) == 0


def test_stage_gap_lists_unpassed_qars_and_empty_board(tmp_path: Path) -> None:
    payload = stage_bridge.build_bridge_payload(project=tmp_path, stage="P7", goal="post", genre=None)
    gap = payload["stage_gap"][0]
    assert "board_cuts" in gap            # 0컷도 부재로 표시
    assert "qar_not_passed=['QAR-1'" in gap


def test_pov_mastery_cli_and_stage_skills() -> None:
    for st in ("P1", "QA1", "P2", "P3", "P4", "QA2", "P6", "QA5", "P7"):
        payload = stage_bridge.build_bridge_payload(project=None, stage=st, goal="final", genre="pov_mastery")
        assert payload["is_pov_mastery"] is True
        assert any("32-ai-pov-mastery-and-anti-ad-contract.md" in p for p in payload["mandatory_read_skills"]), st
        for rel in payload["mandatory_read_skills"]:
            assert (ROOT / rel).is_file(), f"Missing {rel} in stage {st}"
    p4 = stage_bridge.build_bridge_payload(project=None, stage="P4", goal="final", genre="pov_mastery")
    assert any("--profile pov_mastery" in cmd for cmd in p4["mandatory_commands"])

    r = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "stage_bridge.py"), "--stage", "S0", "--genre", "pov_mastery", "--json"],
        capture_output=True, text=True,
    )
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["is_pov_mastery"] is True


def test_hist_storybook_cli_and_stage_skills() -> None:
    for st in ("P1", "QA1", "P2", "P3", "P4", "QA2", "P6", "QA5", "P7"):
        payload = stage_bridge.build_bridge_payload(project=None, stage=st, goal="final", genre="historical_storybook")
        assert payload["is_hist_storybook"] is True
        assert any("33-historical-storybook-i2v-contract.md" in p for p in payload["mandatory_read_skills"]), st
        for rel in payload["mandatory_read_skills"]:
            assert (ROOT / rel).is_file(), f"Missing {rel} in stage {st}"
    p4 = stage_bridge.build_bridge_payload(project=None, stage="P4", goal="final", genre="historical_storybook")
    assert any("--profile historical_storybook" in cmd for cmd in p4["mandatory_commands"])

    r = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "stage_bridge.py"), "--stage", "S0", "--genre", "historical_storybook", "--json"],
        capture_output=True, text=True,
    )
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["is_hist_storybook"] is True


def _board_project(tmp_path: Path, rows: list[dict[str, str]]) -> Path:
    board = tmp_path / "04_board"
    board.mkdir()
    (board / "index-header.json").write_text(json.dumps({"production_tier": "studio_full"}), encoding="utf-8")
    with (board / "index.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return tmp_path


def test_stage_bridge_p6_unchanged_without_previs_cuts(tmp_path: Path) -> None:
    project = _board_project(tmp_path, [{"cut": "S01-C01", "render_mode": "i2v", "previs_ref": ""}])
    payload = stage_bridge.build_bridge_payload(project=project, stage="P6", goal="final", genre=None)
    assert not any("previs_v2v" in cmd for cmd in payload["mandatory_commands"])
    assert not any("35-previs-v2v" in rel for rel in payload["mandatory_read_skills"])


def test_stage_bridge_p6_lists_previs_command_when_cut_present(tmp_path: Path) -> None:
    project = _board_project(tmp_path, [
        {"cut": "S01-C01", "render_mode": "i2v", "previs_ref": ""},
        {"cut": "S01-C02", "render_mode": "previs_v2v", "previs_ref": "CAM-03@v2"},
    ])
    payload = stage_bridge.build_bridge_payload(project=project, stage="P6", goal="final", genre=None)
    cmds = [c for c in payload["mandatory_commands"] if "previs_v2v/pipeline.py" in c]
    # DES-39: the free steps belong to preproduction; the paid v2v step is listed under GEN
    assert [("--stage plate" in c, "--stage bundle" in c) for c in cmds] == [(True, False), (False, True)]
    assert all("--cut S01-C02" in c for c in cmds)
    assert not any("--stage v2v" in c or "--stage all" in c for c in cmds)
    assert any("35-previs-v2v-camera-lock-contract.md" in rel for rel in payload["mandatory_read_skills"])
    assert any("39-previs-guided-motion-bundle.md" in rel for rel in payload["mandatory_read_skills"])
    assert all((ROOT / rel).is_file() for rel in payload["mandatory_read_skills"])
    assert any("motion bundle" in gate for gate in payload["exit_gates"])
    help_text = subprocess.run(["python3", str(ROOT / "video-preproduction-skills/scripts/previs_v2v/pipeline.py"), "--help"],
                               capture_output=True, text=True).stdout
    for flag in re.findall(r"--[a-z0-9-]+", " ".join(cmds)):
        assert flag in help_text


def _bridge(stage: str) -> dict:
    return stage_bridge.build_bridge_payload(project=None, stage=stage, goal="final", genre="drama")


def test_p6_requires_a_reference_plan_for_every_gen() -> None:
    payload = _bridge("P6")
    assert any("refplan_check.py" in cmd for cmd in payload["mandatory_commands"])
    assert any("refplan" in gate.lower() for gate in payload["exit_gates"])
    assert any("refplan" in item.lower() for item in payload["forbidden_shortcuts"])


def test_qa4_freezes_the_generation_manifest_before_production() -> None:
    payload = _bridge("QA4")
    assert any("generation_manifest.py freeze" in cmd for cmd in payload["mandatory_commands"])
    assert any("generation-manifest-v1.json" in gate for gate in payload["exit_gates"])
    assert any("credit" in gate.lower() for gate in payload["exit_gates"])


def test_gen_guards_cannot_be_unlocked_or_filled_by_generating() -> None:
    payload = _bridge("GEN")
    assert any("generation_manifest.py compile-state" in cmd for cmd in payload["mandatory_commands"])
    assert any("generation_manifest.py check" in cmd for cmd in payload["mandatory_commands"])
    assert any("return_to_pre" in gate for gate in payload["exit_gates"])
    shortcuts = " ".join(payload["forbidden_shortcuts"])
    for banned in ("CP2_GMF_LOCK=off", "compile-state", "reference asset"):
        assert banned in shortcuts


def test_stage_bridge_qa4_and_gen_list_the_bundle_check_and_the_paid_step(tmp_path: Path) -> None:
    project = _board_project(tmp_path, [{"cut": "S01-C02", "render_mode": "previs_v2v", "previs_ref": "CAM-03@v2"}])
    qa4 = stage_bridge.build_bridge_payload(project=project, stage="QA4", goal="final", genre=None)
    check = [c for c in qa4["mandatory_commands"] if "previs_v2v/bundle.py check" in c]
    assert len(check) == 1 and "--cut S01-C02" in check[0]
    gen = stage_bridge.build_bridge_payload(project=project, stage="GEN", goal="final", genre=None)
    v2v = [c for c in gen["mandatory_commands"] if "--stage v2v" in c]
    assert len(v2v) == 1 and "previs_v2v/pipeline.py" in v2v[0]
    assert not any("--stage fix" in c for c in gen["mandatory_commands"])
    p7 = stage_bridge.build_bridge_payload(project=project, stage="P7", goal="final", genre=None)
    assert any("camera_zoom_fix" in c and "postproduction.py finish" in c for c in p7["mandatory_commands"])
    assert any("credit estimate" in g for g in gen["exit_gates"])
    help_text = subprocess.run(["python3", str(ROOT / "video-preproduction-skills/scripts/previs_v2v/bundle.py"), "check", "--help"],
                               capture_output=True, text=True).stdout
    for flag in re.findall(r"--[a-z0-9-]+", check[0]):
        assert flag in help_text
    for rel in gen["mandatory_read_skills"] + qa4["mandatory_read_skills"]:
        assert (ROOT / rel).is_file(), rel


def test_stage_bridge_reports_previs_candidates_without_editing_the_board(tmp_path: Path) -> None:
    project = _board_project(tmp_path, [{"cut": "S01-C02", "render_mode": "i2v", "previs_ref": "CAM-03@v2"}])
    specs = project / "04_board" / "previs" / "specs"
    specs.mkdir(parents=True)
    spec = {"fps": 24, "shots": [{"id": "S01-C02", "duration_frames": 48, "camera": {"keyframes": [
        {"frame": 0, "position": [0, -5, 1.6], "target": [0, 0, 1]}, {"frame": 47, "position": [0, -2, 1.6], "target": [0, 0, 1]}]}}]}
    (specs / "CAM-03@v2.json").write_text(json.dumps(spec), encoding="utf-8")
    before = (project / "04_board/index.csv").read_text(encoding="utf-8")
    payload = stage_bridge.build_bridge_payload(project=project, stage="auto", goal="final", genre=None)
    cand = payload["previs_candidates"]
    assert cand and cand[0]["cut"] == "S01-C02" and cand[0]["camera_move"] == "dolly" and cand[0]["recommended_mode"] == "previs_v2v"
    assert cand[0]["render_mode"] == "i2v"                                  # a suggestion, never an edit
    assert (project / "04_board/index.csv").read_text(encoding="utf-8") == before


def _intent(project: Path, cut: str, **data) -> None:
    d = project / "04_board" / "previs" / "intent"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{cut}.json").write_text(json.dumps({"format": "previs-intent/1", "cut": cut, **data}), encoding="utf-8")


def test_stage_bridge_plans_previs_from_structured_intent_and_flags_unplanned_required_cuts(tmp_path: Path) -> None:
    # DES-60: nobody typed render_mode: the planner still reports what each cut needs, read-only.
    project = _board_project(tmp_path, [{"cut": "S01-C01", "t_start": "0", "t_end": "5", "render_mode": "i2v"},
                                        {"cut": "S01-C02", "t_start": "5", "t_end": "10", "render_mode": "i2v"},
                                        {"cut": "S01-C03", "t_start": "10", "t_end": "15", "render_mode": "i2v"}])
    _intent(project, "S01-C01", complex_motion_clips=["fight_sword"])
    _intent(project, "S01-C02", risk=["fast_action"], subjects=[{"id": "a", "motion": "run"}])
    before = (project / "04_board/index.csv").read_text(encoding="utf-8")
    payload = stage_bridge.build_bridge_payload(project=project, stage="auto", goal="final", genre=None)
    plan = payload["previs_plan"]
    verdicts = {c["cut"]: c["verdict"] for c in plan["cuts"]}
    assert verdicts["S01-C01"] == "required" and verdicts["S01-C02"] == "risk_review" and verdicts["S01-C03"] == "not_needed"
    assert plan["required_unplanned"] == ["S01-C01"] and plan["risk_review"] == ["S01-C02"] and plan["signal_missing"] == ["S01-C03"]
    assert any(f.startswith("previs_required_unplanned") for f in payload["strict_findings"])
    assert any(w.startswith("previs_risk_review") for w in payload["bridge_warnings"])
    assert (project / "04_board/index.csv").read_text(encoding="utf-8") == before        # a proposal, never an edit


def test_stage_bridge_has_no_previs_plan_without_a_board(tmp_path: Path) -> None:
    payload = stage_bridge.build_bridge_payload(project=None, stage="S0", goal="final", genre=None)
    assert payload["previs_plan"] is None


MEDIUM_CONTRACTS = {
    "R-MOTION-COMIC": "25-motion-comic-contract.md",
}


@pytest.mark.parametrize("route,doc", list(MEDIUM_CONTRACTS.items()))
def test_medium_gap_route_contract_is_mandatory_read(tmp_path: Path, route: str, doc: str) -> None:
    fx.build(tmp_path, "P0")
    (tmp_path / "00_brief/GPR.json").write_text(json.dumps({"ready": True, "route": route}), encoding="utf-8")
    payload = stage_bridge.build_bridge_payload(project=tmp_path, stage="P1", goal="final", genre=None)
    assert payload["medium_gap"] is True
    assert payload["route"] == route
    assert any(doc in path for path in payload["mandatory_read_skills"])
    plan = stage_bridge.build_plan(project=tmp_path, goal="final", endpoint="full", genre=None)
    assert any(doc in path for step in plan["plan"] for path in step["read"])


def test_anim3d_implemented_route_has_no_medium_gap_and_runs_lookdev_check(tmp_path: Path) -> None:
    fx.build(tmp_path, "P2")
    (tmp_path / "00_brief/GPR.json").write_text(json.dumps({"ready": True, "route": "R-ANIM-3D"}), encoding="utf-8")
    for stage in ("P2", "P3", "P6"):
        payload = stage_bridge.build_bridge_payload(project=tmp_path, stage=stage, goal="final", genre=None)
        assert payload["medium_gap"] is False
        assert payload["route"] == "R-ANIM-3D"
        assert any("27-anim-3d-contract.md" in p for p in payload["mandatory_read_skills"])
        assert any("anim3d_lookdev.py" in c for c in payload["mandatory_commands"])


def test_anim2d_implemented_route_has_no_medium_gap_and_runs_bible_check(tmp_path: Path) -> None:
    fx.build(tmp_path, "P2")
    (tmp_path / "00_brief/GPR.json").write_text(json.dumps({"ready": True, "route": "R-ANIM-2D"}), encoding="utf-8")
    for stage in ("P2", "P3", "P6"):
        payload = stage_bridge.build_bridge_payload(project=tmp_path, stage=stage, goal="final", genre=None)
        assert payload["medium_gap"] is False
        assert payload["route"] == "R-ANIM-2D"
        assert any("26-anim-2d-contract.md" in p for p in payload["mandatory_read_skills"])
        assert any("anim2d_bible.py" in c for c in payload["mandatory_commands"])


@pytest.mark.parametrize(
    ("axes", "expected_profile"),
    [
        (
            {
                "subgenre": {"values": ["folklore_storybook", "fairy_tale"]},
                "visual_aesthetic": {"values": ["stained_glass"]},
                "format": {"values": ["micro_drama"]},
            },
            "historical_storybook",
        ),
        (
            {
                "subgenre": {"values": ["black_comedy", "fairy_tale"]},
                "format": {"values": ["micro_drama"]},
            },
            "microdrama_fast",
        ),
        (
            {"subgenre": {"values": ["revenge_betrayal"]}, "format": {"values": ["micro_drama"]}},
            "microdrama_fast",
        ),
        ({"content_kind": {"values": ["science"]}}, "doc_essay_slow"),
        ({"subgenre": {"values": ["analog_horror"]}}, "analog_horror"),
        ({"subgenre": {"values": ["sleep_ambient_liminal"]}}, "ambient_sleep"),
        ({"content_kind": {"values": ["quiz_loop_shorts"]}}, "quiz_loop"),
        ({"format": {"values": ["web_drama"]}}, "standard_drama"),
    ],
)
def test_gpr_axes_resolve_rhythm_profile_and_lint_command(
    tmp_path: Path, axes: dict[str, object], expected_profile: str
) -> None:
    fx.build(tmp_path, "P4")
    (tmp_path / "00_brief/GPR.json").write_text(json.dumps({"ready": True, "axes": axes}), encoding="utf-8")
    payload = stage_bridge.build_bridge_payload(project=tmp_path, stage="P4", goal="final", genre=None)
    assert payload["rhythm_profile"] == expected_profile
    assert any(f"--profile {expected_profile}" in cmd for cmd in payload["mandatory_commands"])


def test_ad_format_bypasses_rhythm_profile_for_ad_lint(tmp_path: Path) -> None:
    fx.build(tmp_path, "P4")
    (tmp_path / "00_brief/GPR.json").write_text(
        json.dumps({"ready": True, "axes": {"format": {"values": ["cf"]}, "subgenre": {"values": ["black_comedy_skit"]}}}),
        encoding="utf-8",
    )
    payload = stage_bridge.build_bridge_payload(project=tmp_path, stage="P4", goal="final", genre=None)
    assert payload["rhythm_profile"] is None
    assert any("ad_lint.py" in cmd for cmd in payload["mandatory_commands"])


def test_stage_bridge_detects_branded_shorts_edit_project(tmp_path: Path) -> None:
    (tmp_path / "branded-edit-request.json").write_text(
        json.dumps({"format": "branded-edit-request/1", "source_video": "clip.mp4"}),
        encoding="utf-8",
    )
    payload = stage_bridge.build_bridge_payload(project=tmp_path, stage="auto", goal="final", genre=None)
    assert payload["route"] == "R-BRANDED-SHORTS-EDIT"
    assert payload["phase_owner"] == "postproduction"
    assert any("branded-shorts-edit.md" in p for p in payload["mandatory_read_skills"])
    assert any("creator-editing-playbook.md" in p for p in payload["mandatory_read_skills"])
    assert any("init-pipeline" in cmd for cmd in payload["mandatory_commands"])
    assert any("check-pipeline" in cmd for cmd in payload["mandatory_commands"])


def test_r_mv_route_contract_is_mandatory_read(tmp_path: Path) -> None:
    # Regression: R-MV's contract (DES-38) was unreachable — the registry had a null
    # contract_doc and the only bridge wiring was a dead direct-route branch.
    fx.build(tmp_path, "P0")
    (tmp_path / "00_brief/GPR.json").write_text(json.dumps({"ready": True, "route": "R-MV"}), encoding="utf-8")
    payload = stage_bridge.build_bridge_payload(project=tmp_path, stage="P1", goal="final", genre=None)
    assert payload["route"] == "R-MV"
    assert any("38-music-prompt-and-gemflow-routing.md" in path for path in payload["mandatory_read_skills"])
    plan = stage_bridge.build_plan(project=tmp_path, goal="final", endpoint="full", genre=None)
    assert any("38-music-prompt-and-gemflow-routing.md" in path for step in plan["plan"] for path in step["read"])


def test_direct_route_spec_branches_are_detectable() -> None:
    # Coherence guard: every route branch inside _apply_direct_route_spec must be a route
    # _detect_direct_route can actually return; otherwise the branch is dead code (the
    # R-MV beatgrid branch was exactly this, and referenced a CLI beatgrid.py never had).
    src = (ROOT / "scripts/stage_bridge.py").read_text(encoding="utf-8")
    spec_body = src.split("def _apply_direct_route_spec", 1)[1].split("def build_bridge_payload", 1)[0]
    branched = set(re.findall(r'direct_route == "(R-[A-Z0-9-]+)"', spec_body))
    assert branched, "no direct-route branches found — parsing is broken"
    detect_body = src.split("def _detect_direct_route", 1)[1].split("def _branded_shorts_commands", 1)[0]
    detectable = set(re.findall(r'"(R-[A-Z0-9-]+)"', detect_body))
    undetectable = branched - detectable
    assert not undetectable, f"direct-route spec branches unreachable via _detect_direct_route: {sorted(undetectable)}"


def test_direct_route_commands_reference_existing_entrypoints() -> None:
    # Commands a direct-route spec injects must not reference scripts without a CLI.
    # beatgrid.py is a pure library (no __main__/argparse); the dead R-MV branch invoked it as one.
    import beatgrid  # noqa: PLC0415

    src = (ROOT / "scripts/beatgrid.py").read_text(encoding="utf-8")
    assert "argparse" not in src or "__main__" in src  # documentation of the library-only fact
    bridge_src = (ROOT / "scripts/stage_bridge.py").read_text(encoding="utf-8")
    assert "beatgrid.py <AUDIO_PATH>" not in bridge_src


def test_uncontracted_route_surfaces_a_bridge_warning(tmp_path: Path, monkeypatch) -> None:
    # Routes with a null contract_doc in the registry must never pass silently:
    # the bridge has no route-specific gates to enforce for them. All real routes currently
    # have contract docs, so the null case is simulated — the mechanism is what is tested.
    fx.build(tmp_path, "P0")
    (tmp_path / "00_brief/GPR.json").write_text(json.dumps({"ready": True, "route": "R-NARRATION"}), encoding="utf-8")
    real_entry = stage_bridge._route_registry_entry

    def null_contract_entry(route):
        entry = real_entry(route)
        if entry is not None and route == "R-NARRATION":
            return {**entry, "contract_doc": None}
        return entry

    monkeypatch.setattr(stage_bridge, "_route_registry_entry", null_contract_entry)
    payload = stage_bridge.build_bridge_payload(project=tmp_path, stage="P1", goal="final", genre=None)
    assert any("no contract doc" in w for w in payload["bridge_warnings"])
    monkeypatch.undo()

    contracted = stage_bridge.build_bridge_payload(project=tmp_path, stage="P1", goal="final", genre=None)
    assert not any("no contract doc" in w for w in contracted["bridge_warnings"])


def test_no_dialogue_rows_do_not_trigger_sp01(tmp_path: Path) -> None:
    """none(no_dialogue) 표기는 대사가 아니다 — no_dialogue MV에서 SP01이 오발하면 안 된다."""
    import csv as _csv
    import json as _json
    import sys as _sys

    scripts = Path(__file__).resolve().parents[1] / "video-preproduction-skills" / "scripts"
    if str(scripts) not in _sys.path:
        _sys.path.insert(0, str(scripts))
    from cp2 import stage_gate  # noqa: PLC0415

    proj = tmp_path / "proj"
    (proj / "04_board").mkdir(parents=True)
    (proj / "01_script").mkdir()
    (proj / "01_script" / "SCR.md").write_text("# SCR\nno_dialogue\n\n## S01\n장면\n", encoding="utf-8")
    (proj / "04_board" / "index-header.json").write_text(_json.dumps({"runtime_s": 10, "audio_path": "separate"}), encoding="utf-8")
    with (proj / "04_board" / "index.csv").open("w", newline="", encoding="utf-8") as fh:
        w = _csv.DictWriter(fh, fieldnames=["cut", "t_start", "t_end", "dialogue"])
        w.writeheader()
        w.writerow({"cut": "S01-C01", "t_start": 0, "t_end": 10, "dialogue": "none(no_dialogue)"})
    problems = stage_gate._timeline_findings(proj)
    assert not any("SP01" in p for p in problems), problems


def test_dialogue_rows_without_speech_timing_still_trigger_sp01(tmp_path: Path) -> None:
    """실제 대사가 있고 speech-timing 블록이 없으면 SP01은 여전히 발동해야 한다."""
    import csv as _csv
    import json as _json
    import sys as _sys

    scripts = Path(__file__).resolve().parents[1] / "video-preproduction-skills" / "scripts"
    if str(scripts) not in _sys.path:
        _sys.path.insert(0, str(scripts))
    from cp2 import stage_gate  # noqa: PLC0415

    proj = tmp_path / "proj"
    (proj / "04_board").mkdir(parents=True)
    (proj / "01_script").mkdir()
    (proj / "01_script" / "SCR.md").write_text("# SCR\n\n## S01\n- D001: 대사\n", encoding="utf-8")
    (proj / "04_board" / "index-header.json").write_text(_json.dumps({"runtime_s": 10, "audio_path": "separate"}), encoding="utf-8")
    with (proj / "04_board" / "index.csv").open("w", newline="", encoding="utf-8") as fh:
        w = _csv.DictWriter(fh, fieldnames=["cut", "t_start", "t_end", "dialogue"])
        w.writeheader()
        w.writerow({"cut": "S01-C01", "t_start": 0, "t_end": 10, "dialogue": "D001"})
    problems = stage_gate._timeline_findings(proj)
    assert any("SP01" in p for p in problems), problems


def _write_score_bridge_project(tmp_path: Path, score: dict) -> Path:
    board = tmp_path / "04_board"
    board.mkdir(parents=True, exist_ok=True)
    (board / "index-header.json").write_text(json.dumps({"production_tier": "studio_full"}), encoding="utf-8")
    rows = [
        {"cut": "S01-C01", "dialogue": "none"},
        {"cut": "S01-C02", "dialogue": "D001"},
        {"cut": "S01-C03", "dialogue": "D002"},
        {"cut": "S01-C04", "dialogue": "none"},
    ]
    with (board / "index.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["cut", "dialogue"])
        writer.writeheader()
        writer.writerows(rows)
    bible = tmp_path / "02_bible"
    bible.mkdir(parents=True, exist_ok=True)
    (bible / "MSC-01.map.json").write_text(json.dumps(score), encoding="utf-8")
    return tmp_path


def _score_template() -> dict:
    path = ROOT / "video-preproduction-skills/sound-designer/assets/score-map-template.json"
    return json.loads(path.read_text(encoding="utf-8"))


def test_stage_bridge_exposes_absent_score_audit_for_existing_projects(tmp_path: Path) -> None:
    payload = stage_bridge.build_bridge_payload(project=tmp_path, stage="P6", goal="final", genre=None)
    assert payload["inspection"]["score_audit"]["status"] == "absent"


def test_stage_bridge_exposes_valid_score_audit_without_strict_failure(tmp_path: Path) -> None:
    project = _write_score_bridge_project(tmp_path, _score_template())
    payload = stage_bridge.build_bridge_payload(project=project, stage="P6", goal="final", genre=None)
    assert payload["inspection"]["score_audit"]["status"] == "pass"
    assert not any("score_audit" in finding for finding in payload["strict_findings"])


def test_stage_bridge_reports_invalid_score_as_warning_not_v1_strict_gate(tmp_path: Path) -> None:
    score = _score_template()
    score["cues"][0]["scope"]["cuts"] = ["S01-C99"]
    project = _write_score_bridge_project(tmp_path, score)
    payload = stage_bridge.build_bridge_payload(project=project, stage="P6", goal="final", genre=None)
    assert payload["inspection"]["score_audit"]["status"] == "blocked"
    assert any("score_audit" in warning for warning in payload["bridge_warnings"])
    assert not any("score_audit" in finding for finding in payload["strict_findings"])


def test_stage_bridge_lists_des59_reading_and_score_commands_when_score_exists(tmp_path: Path) -> None:
    project = _write_score_bridge_project(tmp_path, _score_template())
    p6 = stage_bridge.build_bridge_payload(project=project, stage="P6", goal="final", genre=None)
    assert any("59-music-score-map-and-score-audit.md" in rel for rel in p6["mandatory_read_skills"])
    assert any("score_map.py validate" in cmd for cmd in p6["mandatory_commands"])
    compile_cmds = [cmd for cmd in p6["mandatory_commands"] if "score_map.py compile" in cmd]
    assert compile_cmds
    assert any("--out" in cmd and "MSC-01.compile.json" in cmd for cmd in compile_cmds)

    p7 = stage_bridge.build_bridge_payload(project=project, stage="P7", goal="post", genre=None)
    assert any("59-music-score-map-and-score-audit.md" in rel for rel in p7["mandatory_read_skills"])
    assert any("score_map.py audit" in cmd for cmd in p7["mandatory_commands"])


def test_stage_bridge_does_not_invent_score_commands_when_no_score_exists(tmp_path: Path) -> None:
    payload = stage_bridge.build_bridge_payload(project=tmp_path, stage="P6", goal="final", genre=None)
    assert payload["inspection"]["score_audit"]["status"] == "absent"
    assert not any("score_map.py" in cmd for cmd in payload["mandatory_commands"])


# ---- DES-64: ANIM / QA-A bridge
def test_animatic_stage_specs_and_next_stage() -> None:
    anim = stage_bridge.build_bridge_payload(project=None, stage="ANIM", goal="final", genre="drama")
    assert anim["next_stage"] == "QA-A"
    assert any("animatic_review.py verify" in cmd for cmd in anim["mandatory_commands"])
    assert any("64-animatic-review-gate-contract.md" in rel for rel in anim["mandatory_read_skills"])
    qa_a = stage_bridge.build_bridge_payload(project=None, stage="QA-A", goal="final", genre="drama")
    assert qa_a["next_stage"] == "P6"
    for stage in ("QA3", "P5B_VOICE"):
        assert stage_bridge._stage_spec(stage, "<ROOT>", False)["next_stage"] == "ANIM"


def test_plan_reports_anim_revise_stop(tmp_path: Path) -> None:
    fx.build(tmp_path, "ANIM", register=True)
    review_path = tmp_path / "06_animatic/review.json"
    review = json.loads(review_path.read_text(encoding="utf-8"))
    review["verdict"] = "REVISE"
    review["cuts"][1]["verdict"] = "revise"
    review["cuts"][1]["issue_target"] = "camera"
    review["cuts"][1]["checks"]["legibility"] = {"verdict": "revise", "note": "cropped subject"}
    review_path.write_text(json.dumps(review), encoding="utf-8")
    plan = stage_bridge.build_plan(project=tmp_path, goal="final", endpoint="full", genre=None)
    assert plan["current"] == "ANIM"
    anim_stops = [s for s in plan["stops"] if s["stage"] == "ANIM"]
    assert anim_stops and "animatic revise cuts" in anim_stops[0]["reason"]
    assert "camera" in anim_stops[0]["reason"]


# ---- DES-66/67: strict_gate_commands are separated from advisory conditional_commands
def test_strict_gate_commands_are_declared_for_p1_p3_anim_qa4_and_not_mandatory() -> None:
    for stage in ("P1", "P3", "ANIM", "QA4"):
        payload = stage_bridge.build_bridge_payload(project=None, stage=stage, goal="final", genre="drama")
        assert payload["strict_gate_commands"], stage
        assert not any(c in payload["mandatory_commands"] for c in payload["strict_gate_commands"]), stage
    assert any("directing_compiler.py check" in c for c in _bridge("P3")["strict_gate_commands"])
    anim = _bridge("ANIM")
    assert [c for c in anim["mandatory_commands"] if "animatic_review.py" in c] == [
        "python3 video-preproduction-skills/scripts/animatic_review.py verify --project <PROJECT_ROOT> --json"
    ]
    assert any("quality_gap.py check" in c for c in anim["strict_gate_commands"])
    assert any("quality_gap.py check" in c for c in _bridge("QA4")["strict_gate_commands"])


def test_advance_skips_strict_gate_commands_when_gate_strict_missing(tmp_path: Path) -> None:
    fx.build(tmp_path, "DNT", register=True)
    result = stage_bridge.advance(project=tmp_path, goal="final", endpoint="full", genre=None)
    assert result["stage"] == "P3"
    assert result["all_passed"] is True                       # mandatory empty; strict skipped
    assert result["strict_results"]
    assert all(r["status"] == "skipped" and r["reason"] == "gate_strict=false" for r in result["strict_results"])


def test_strict_command_reports_missing_plan_artifact(tmp_path: Path) -> None:
    cmd, missing = stage_bridge._resolve_strict_command(
        "python3 video-preproduction-skills/scripts/directing_compiler.py check --plan <DIRECTING_PLAN_JSON> --json",
        tmp_path,
    )
    assert missing == ["<DIRECTING_PLAN_JSON>"] and "<DIRECTING_PLAN_JSON>" in cmd
    (tmp_path / "02_bible").mkdir()
    plan = tmp_path / "02_bible/DIRECTING_PLAN.json"
    plan.write_text("{}", encoding="utf-8")
    resolved, missing2 = stage_bridge._resolve_strict_command(
        "python3 video-preproduction-skills/scripts/directing_compiler.py check --plan <DIRECTING_PLAN_JSON> --json",
        tmp_path,
    )
    assert not missing2 and str(plan) in resolved


def test_advance_blocks_on_strict_gate_failure_when_gate_strict_true(tmp_path: Path) -> None:
    fx.build(tmp_path, "DNT", register=True)
    ledger = tmp_path / "ledger.json"
    data = json.loads(ledger.read_text(encoding="utf-8"))
    data["gate_strict"] = True
    ledger.write_text(json.dumps(data), encoding="utf-8")
    plan = tmp_path / "02_bible/DIRECTING_PLAN.json"
    plan.write_text("{not valid json", encoding="utf-8")
    result = stage_bridge.advance(project=tmp_path, goal="final", endpoint="full", genre=None)
    assert result["stage"] == "P3" and result["next"] == "P3"
    assert result["all_passed"] is False
    assert any(r["status"] == "failed" for r in result["strict_results"])


# ---- impl-17 B-1 regression: strict quality_gap commands actually run with profile/project
def _animatic_analysis(overrides: dict | None = None) -> dict:
    data = {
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
        "cuts": [],
        "available_metrics": [
            "asl_s", "frac_lt_2_5s", "cuts_per_min",
            "hook_first_15s_shots", "hook_first_15s_asl",
        ],
        "unmeasured_reason": {
            m: "not_applicable_animatic" for m in (
                "cu_share", "mean_luma", "mean_sat", "mean_warmth", "mean_motion_diff",
                "static_ratio", "silence_ratio", "dynamic_range_db", "onset_rate_per_min",
            )
        },
    }
    if overrides:
        data.update(overrides)
    return data


def _inband_reverse_analysis() -> dict:
    return {
        "schema": "reverse-analysis-v1",
        "id": "own_01",
        "label": "own",
        "source": "/tmp/own_01.mp4",
        "meta": {"duration_s": 80.0},
        "audio": {
            "measured": True,
            "silence_ratio": 0.06,
            "dynamic_range_db": 29.0,
            "onset_rate_per_min": 50.0,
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
        "color": {"mean_luma": 69.0, "mean_sat": 98.0, "mean_warmth": 0.05},
        "motion": {"mean_diff": 4.5, "static_ratio": 0.33},
    }


def _write_project_profile(project: Path) -> None:
    src = ROOT / "genre-kb/profiles/romance_fantasy.yaml"
    path = project / "00_brief/profile.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")


def _enable_gate_strict(project: Path) -> None:
    ledger = project / "ledger.json"
    data = json.loads(ledger.read_text(encoding="utf-8")) if ledger.is_file() else {"schema_version": "1", "artifacts": {}}
    data["gate_strict"] = True
    ledger.write_text(json.dumps(data), encoding="utf-8")


def test_anim_strict_gate_runs_quality_gap_with_profile_and_blocks_band_violation(tmp_path: Path) -> None:
    fx.build(tmp_path, "ANIM", register=True)
    _write_project_profile(tmp_path)
    _enable_gate_strict(tmp_path)
    analysis = tmp_path / "06_animatic/v01/animatic-analysis.json"
    analysis.write_text(json.dumps(_animatic_analysis()), encoding="utf-8")

    cmd = stage_bridge._stage_spec("ANIM", shlex.quote(str(tmp_path)), True)["strict_gate_commands"][0]
    resolved, missing = stage_bridge._resolve_strict_command(cmd, tmp_path)
    assert not missing
    assert "--profile" in resolved and "--project" in resolved
    passed = stage_bridge.run_gate_command(resolved, tmp_path)
    assert passed["status"] == "passed", passed

    bad = _animatic_analysis()
    bad["rhythm"].update({"asl_s": 1.0, "frac_lt_2_5s": 1.0, "cuts_per_min": 60.0})
    analysis.write_text(json.dumps(bad), encoding="utf-8")
    failed = stage_bridge.run_gate_command(resolved, tmp_path)
    assert failed["status"] == "failed" and failed["exit_code"] == 2, failed


def test_qa4_strict_gate_runs_quality_gap_on_own_analysis_dir(tmp_path: Path) -> None:
    fx.build(tmp_path, "QA4", register=True)
    _write_project_profile(tmp_path)
    _enable_gate_strict(tmp_path)
    analysis = tmp_path / "qa/analysis/own_01.json"
    analysis.parent.mkdir(parents=True, exist_ok=True)
    analysis.write_text(json.dumps(_inband_reverse_analysis()), encoding="utf-8")

    cmds = stage_bridge._stage_spec("QA4", shlex.quote(str(tmp_path)), True)["strict_gate_commands"]
    qg_cmd = next(c for c in cmds if "quality_gap.py check" in c)
    resolved, missing = stage_bridge._resolve_strict_command(qg_cmd, tmp_path)
    assert not missing
    assert "--profile" in resolved and "--project" in resolved and "--label own" in resolved
    passed = stage_bridge.run_gate_command(resolved, tmp_path)
    assert passed["status"] == "passed", passed

    bad = _inband_reverse_analysis()
    bad["color"]["mean_luma"] = 50.0
    bad["color"]["mean_sat"] = 130.0
    analysis.write_text(json.dumps(bad), encoding="utf-8")
    failed = stage_bridge.run_gate_command(resolved, tmp_path)
    assert failed["status"] == "failed" and failed["exit_code"] == 2, failed


def test_strict_command_profile_resolution_and_numeric_animatic_version(tmp_path: Path) -> None:
    cmd, missing = stage_bridge._resolve_strict_command("... --profile <PROFILE_YAML> ...", tmp_path)
    assert missing == ["<PROFILE_YAML>"]

    (tmp_path / "00_brief").mkdir()
    (tmp_path / "00_brief/GPR.json").write_text(
        json.dumps({"profile_id": "hidden_heiress_revenge"}), encoding="utf-8"
    )
    resolved, missing2 = stage_bridge._resolve_strict_command("... --profile <PROFILE_YAML> ...", tmp_path)
    assert not missing2 and "micro_drama_hidden_heiress.yaml" in resolved

    for version in ("v9", "v10"):
        path = tmp_path / "06_animatic" / version / "animatic-analysis.json"
        path.parent.mkdir(parents=True)
        path.write_text("{}", encoding="utf-8")
    anim_resolved, missing3 = stage_bridge._resolve_strict_command(
        "... --analysis <ANIMATIC_ANALYSIS_JSON> ...", tmp_path
    )
    assert not missing3 and "/v10/" in anim_resolved, anim_resolved


# ---- follow-up: gate_strict fail-closed on missing owned artifacts (DES-67 §2.3.4)
def test_strict_missing_artifacts_fail_closed_for_p3_anim_qa4_but_p1_skips(tmp_path: Path) -> None:
    # P1: DPLAN is owned by P2 -> skipped even under gate_strict
    p1_cmds = stage_bridge._stage_spec("P1", shlex.quote(str(tmp_path)), True)["strict_gate_commands"]
    p1_all = stage_bridge._evaluate_strict_commands("P1", tmp_path, p1_cmds, True)
    p1 = [r for r in p1_all if "directing_compiler.py" in r["command"]]   # story_lint --strict (DES-70) is not P2-owned and really runs
    assert p1 and all(r["status"] == "skipped" and "owned by P2" in r["reason"] for r in p1)

    # P3: DPLAN absent under gate_strict -> failed (fail-closed)
    p3_cmds = stage_bridge._stage_spec("P3", shlex.quote(str(tmp_path)), True)["strict_gate_commands"]
    p3 = stage_bridge._evaluate_strict_commands("P3", tmp_path, p3_cmds, True)
    assert p3 and p3[0]["status"] == "failed"
    assert p3[0]["missing"] == ["<DIRECTING_PLAN_JSON>"]
    # gate_strict=false stays skipped
    p3_off = stage_bridge._evaluate_strict_commands("P3", tmp_path, p3_cmds, False)
    assert all(r["status"] == "skipped" and r["reason"] == "gate_strict=false" for r in p3_off)

    # ANIM: animatic analysis/profile absent under gate_strict -> failed with missing placeholders
    _write_project_profile(tmp_path)
    anim_cmds = stage_bridge._stage_spec("ANIM", shlex.quote(str(tmp_path)), True)["strict_gate_commands"]
    anim = stage_bridge._evaluate_strict_commands("ANIM", tmp_path, anim_cmds, True)
    assert anim and anim[0]["status"] == "failed"
    assert "<ANIMATIC_ANALYSIS_JSON>" in anim[0]["missing"]

    # QA4: DPLAN/profile/analysis dir absent under gate_strict -> failed (fail-closed)
    qa4_cmds = stage_bridge._stage_spec("QA4", shlex.quote(str(tmp_path)), True)["strict_gate_commands"]
    qa4 = stage_bridge._evaluate_strict_commands("QA4", tmp_path, qa4_cmds, True)
    assert qa4 and all(r["status"] == "failed" for r in qa4)
    assert any("<GAP_ANALYSIS_DIR>" in (r.get("missing") or []) for r in qa4)


def test_advance_fails_closed_when_gate_strict_and_dplan_absent(tmp_path: Path) -> None:
    fx.build(tmp_path, "DNT", register=True)
    ledger = tmp_path / "ledger.json"
    data = json.loads(ledger.read_text(encoding="utf-8"))
    data["gate_strict"] = True
    ledger.write_text(json.dumps(data), encoding="utf-8")
    result = stage_bridge.advance(project=tmp_path, goal="final", endpoint="full", genre=None)
    # gate_strict makes P2 DPLAN mandatory, so the lowest unsatisfied gate stays P2 (fail-closed)
    assert result["stage"] == "P2" and result["next"] == "P2"
    assert "DPLAN" in result["missing"]
    assert result["stage_exit"] is False


# ---- round 14: --resume read-only aggregate (hazards / decisions / recent)
def test_read_json_status_distinguishes_corrupt_from_missing(tmp_path: Path) -> None:
    assert stage_bridge._read_json_status(tmp_path / "nope.json") == (None, "missing")
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert stage_bridge._read_json_status(bad) == (None, "corrupt")
    assert stage_bridge._read_json(bad) is None  # existing callers unchanged
    good = tmp_path / "good.json"
    good.write_text('{"a": 1}', encoding="utf-8")
    assert stage_bridge._read_json_status(good) == ({"a": 1}, "ok")


def test_resume_empty_project_aggregate_shape(tmp_path: Path) -> None:
    resume = stage_bridge.build_resume(project=tmp_path)
    assert resume["aggregate_only"] is True and resume["authoritative"] is False
    assert "정본이 아닙니다" in resume["notice_ko"]
    assert resume["detected_stage"] in stage_bridge.STAGES
    prog = resume["progress"]
    assert prog["total"] == len(stage_bridge.STAGES) and 0 <= prog["done"] < prog["total"]
    assert prog["label_ko"]
    assert resume["next_one_action_ko"]
    assert isinstance(resume["pending_decisions"], list)
    # future-stage credit stops are not pending decisions yet
    assert "credit_approval" not in [d["kind"] for d in resume["pending_decisions"]]
    assert resume["hazards"] == []
    assert "credit_gates" in resume["approvals"]
    for key in ("stale", "orphaned", "unregistered", "last_activity", "changed_since"):
        assert key in resume
    # read-only: no state file was created
    assert list(tmp_path.iterdir()) == []


def test_resume_unknown_attempt_and_corrupt_pin_next_action(tmp_path: Path) -> None:
    (tmp_path / "production-ledger.json").write_text(json.dumps({
        "production": {"attempts": [
            {"id": "ATT-1", "phase": "unknown", "job_id": "job-42",
             "prepared": {"clip_id": "GEN-01"}},
            {"id": "ATT-2", "phase": "downloaded", "job_id": "job-43",
             "prepared": {"clip_id": "GEN-02"}},
        ]},
    }), encoding="utf-8")
    (tmp_path / "ledger.json").write_text("{broken", encoding="utf-8")
    resume = stage_bridge.build_resume(project=tmp_path)
    kinds = [h["kind"] for h in resume["hazards"]]
    assert "unknown_attempt" in kinds and "corrupt_json" in kinds
    unknown = next(h for h in resume["hazards"] if h["kind"] == "unknown_attempt")
    assert unknown["count"] == 1 and unknown["job_ids"] == ["job-42"]
    assert "재제출 금지" in unknown["message_ko"]
    corrupt = next(h for h in resume["hazards"] if h["kind"] == "corrupt_json")
    assert corrupt["path"] == "ledger.json"
    # next action is pinned to resolving hazards, never to generating
    assert "대조" in resume["next_one_action_ko"]
    assert "재제출" in resume["next_one_action_ko"]


def test_resume_corrupt_only_pins_next_action_to_repair(tmp_path: Path) -> None:
    (tmp_path / "00_brief").mkdir()
    (tmp_path / "00_brief/index.json").write_text("not-json", encoding="utf-8")
    resume = stage_bridge.build_resume(project=tmp_path)
    assert [h["kind"] for h in resume["hazards"]] == ["corrupt_json"]
    assert "복구" in resume["next_one_action_ko"]


def test_resume_publish_stale_and_model_facts_expiring(tmp_path: Path) -> None:
    import hashlib
    from datetime import date, timedelta

    video = tmp_path / "08_final"
    video.mkdir()
    master = video / "master.mp4"
    master.write_bytes(b"v2-render")
    (tmp_path / "publish-package.json").write_text(json.dumps({
        "version": 1, "publish_ready": True,
        "video": {"path": "08_final/master.mp4",
                  "sha256": hashlib.sha256(b"v1-render").hexdigest(), "bytes": 9},
        "thumbnail": {"path": "08_final/thumb.png", "sha256": "0" * 64, "bytes": 1},
    }), encoding="utf-8")
    prompt = tmp_path / "06_prompt"
    prompt.mkdir()
    soon = (date(2026, 12, 17) - timedelta(days=29)).isoformat()
    (prompt / "model-facts.json").write_text(json.dumps({
        "ttl_days": 30,
        "facts": {"max_duration_s": {"value": 10, "status": "verified",
                                     "source": "doc:x", "verified_at": soon}},
    }), encoding="utf-8")
    resume = stage_bridge.build_resume(project=tmp_path, today=date(2026, 12, 17))
    by_kind = {h["kind"]: h for h in resume["hazards"]}
    assert by_kind["publish_stale"]["stale"] == [
        {"field": "video", "path": "08_final/master.mp4", "reason": "sha256_mismatch"},
        {"field": "thumbnail", "path": "08_final/thumb.png", "reason": "missing"},
    ]
    facts = by_kind["model_facts_expiring"]["facts"]
    assert facts[0]["fact"] == "max_duration_s" and facts[0]["expires_in_days"] == 1


def test_resume_pending_decisions_normalized(tmp_path: Path) -> None:
    brief = tmp_path / "00_brief"
    brief.mkdir()
    axes = {axis: {"value": "", "source": "unset"} for axis in stage_bridge._DIRECTION_AXES_KO}
    axes["purpose"] = {"value": "쇼츠", "source": "explicit"}
    (brief / "direction-brief.json").write_text(
        json.dumps({"schema": "direction-brief@v1", "axes": axes}), encoding="utf-8")
    board = tmp_path / "04_board"
    board.mkdir()
    (board / "index-header.json").write_text(json.dumps({"runtime_s": 6.0}), encoding="utf-8")
    with (board / "index.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["cut", "dialogue"])
        writer.writeheader()
        writer.writerow({"cut": "S01-C01", "dialogue": "D001"})
    resume = stage_bridge.build_resume(project=tmp_path)
    for decision in resume["pending_decisions"]:
        assert set(decision) == {"kind", "question_ko", "options", "blocks_stage"}
        assert decision["options"]
    kinds = [d["kind"] for d in resume["pending_decisions"]]
    assert kinds.count("direction_open_axis") == 6  # purpose decided, rest open
    assert "voice_undecided" in kinds
    voice = next(d for d in resume["pending_decisions"] if d["kind"] == "voice_undecided")
    assert voice["blocks_stage"] == "P5B_VOICE"


def test_resume_session_marker_opt_in_and_concurrent_warning(tmp_path: Path) -> None:
    import time as _time

    now = _time.time()
    first = stage_bridge.build_resume(project=tmp_path, mark_session=True,
                                      session_id="sess-a", now_ts=now)
    assert first["session"]["marked"] is True
    assert (tmp_path / ".resume-session.json").is_file()
    # a different session resuming right after sees the warning (no lock: still returns)
    second = stage_bridge.build_resume(project=tmp_path, session_id="sess-b", now_ts=now + 60)
    assert "concurrent_session" in [h["kind"] for h in second["hazards"]]
    # the same session does not warn about itself; a stale marker does not warn either
    own = stage_bridge.build_resume(project=tmp_path, session_id="sess-a", now_ts=now + 60)
    assert "concurrent_session" not in [h["kind"] for h in own["hazards"]]
    stale = stage_bridge.build_resume(project=tmp_path, session_id="sess-b",
                                      now_ts=now + stage_bridge.RESUME_SESSION_RECENT_S + 1)
    assert "concurrent_session" not in [h["kind"] for h in stale["hazards"]]
    # changed_since defaults to the session marker (mtime hint, capped)
    assert second["changed_since"]["since_basis"] == "session_marker"
    assert second["changed_since"]["basis"] == "mtime_hint"


def test_resume_last_activity_and_changed_since_argument(tmp_path: Path) -> None:
    import os as _os
    import time as _time

    old = tmp_path / "old.md"
    old.write_text("old", encoding="utf-8")
    new = tmp_path / "new.md"
    new.write_text("new", encoding="utf-8")
    base = _time.time() - 3600
    _os.utime(old, (base, base))
    _os.utime(new, (base + 1800, base + 1800))
    since = stage_bridge._iso(base + 900)
    resume = stage_bridge.build_resume(project=tmp_path, changed_since=since)
    assert resume["last_activity"]["path"] == "new.md"
    assert resume["last_activity"]["basis"] == "mtime_hint"
    assert [f["path"] for f in resume["changed_since"]["files"]] == ["new.md"]
    assert resume["changed_since"]["since_basis"] == "argument"


def test_resume_recent_lists_projects_with_caps(tmp_path: Path) -> None:
    for bucket, name in (("01_drama", "proj-a"), ("01_drama", "proj-b"), ("02_doc", "proj-c")):
        proj = tmp_path / bucket / name
        (proj / "00_brief").mkdir(parents=True)
        (proj / "ledger.json").write_text("{}", encoding="utf-8")
    (tmp_path / "not-a-project").mkdir()
    recent = stage_bridge.build_resume_recent(root=tmp_path, limit=2)
    assert recent["aggregate_only"] is True
    assert len(recent["projects"]) == 2  # limit honoured
    assert recent["scanned_candidates"] == 3
    assert recent["scan_caps"]["depth"] == stage_bridge.RESUME_RECENT_DEPTH
    for row in recent["projects"]:
        assert row["detected_stage"] in stage_bridge.STAGES
        assert "hazard_kinds" in row and "next_one_action_ko" in row


def test_resume_cli_json_and_flag_guards(tmp_path: Path, capsys) -> None:
    assert stage_bridge.main(["--project", str(tmp_path), "--resume", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["aggregate_only"] is True and "next_one_action_ko" in payload
    assert stage_bridge.main(["--project", str(tmp_path), "--resume", "--recent", "--json"]) == 0
    recent = json.loads(capsys.readouterr().out)
    assert "projects" in recent and "scan_caps" in recent
    assert stage_bridge.main(["--project", str(tmp_path), "--resume", "--plan"]) == 2
    assert stage_bridge.main(["--project", str(tmp_path), "--recent"]) == 2
    assert stage_bridge.main(["--resume"]) == 2


# ---- DES-70 §3.8: story_lint / target_emotion / series_bible wired into P1 and QA1
def _p1_payload(tmp_path: Path, stage: str = "P1") -> dict:
    fx.build(tmp_path, "P0")
    return stage_bridge.build_bridge_payload(project=tmp_path, stage=stage, goal="final", genre=None)


def test_p1_runs_story_lint_and_target_emotion(tmp_path: Path) -> None:
    payload = _p1_payload(tmp_path)
    cmds = payload["mandatory_commands"]
    assert any("story_lint.py --project" in c and c.endswith("--json") for c in cmds)
    assert any("target_emotion_check.py --project" in c for c in cmds)
    assert not any("series_bible.py" in c for c in cmds)
    reads = " ".join(payload["mandatory_read_skills"])
    assert "references/story-beat-functions.yaml" in reads and "70-story-core-and-script-to-directing-handoff.md" in reads
    assert any("story_core" in s for s in payload["forbidden_shortcuts"])


def test_qa1_runs_story_lint(tmp_path: Path) -> None:
    payload = _p1_payload(tmp_path, "QA1")
    assert any("story_lint.py --project" in c and c.endswith("--json") for c in payload["mandatory_commands"])


def test_serial_project_adds_series_bible_check(tmp_path: Path) -> None:
    fx.build(tmp_path, "P0")
    (tmp_path / "00_brief").mkdir(exist_ok=True)
    (tmp_path / "00_brief/index.json").write_text(json.dumps({"serial": True, "serial_basis": {"source": "test"}}), encoding="utf-8")
    payload = stage_bridge.build_bridge_payload(project=tmp_path, stage="P1", goal="final", genre=None)
    assert any("scripts/series_bible.py check" in c for c in payload["mandatory_commands"])


def test_story_lint_strict_only_when_gate_strict(tmp_path: Path) -> None:
    payload = _p1_payload(tmp_path)
    strict = payload["strict_gate_commands"]
    assert any("story_lint.py" in c and "--strict" in c for c in strict)
    off = stage_bridge._evaluate_strict_commands("P1", tmp_path, strict, False)
    assert all(r["status"] == "skipped" and r["reason"] == "gate_strict=false" for r in off)
    on = stage_bridge._evaluate_strict_commands("P1", tmp_path, strict, True)
    lint = [r for r in on if "story_lint.py" in r["command"]]
    assert lint and lint[0]["status"] == "passed"          # legacy project: SL00 info only, exit 0


def test_gate_strict_false_never_blocks_p1_completion_on_story_lint(tmp_path: Path) -> None:
    fx.build(tmp_path, "P0")
    result = stage_bridge.advance(project=tmp_path, goal="final", endpoint="full", genre=None)
    assert all(r["status"] != "failed" or "story_lint" not in r.get("command", "") for r in result.get("results", []))


# ---- DES-69: QA-LOGIC (story_logic.py) wired for serial or ledger projects
def _serial_project(tmp_path: Path) -> Path:
    fx.build(tmp_path, "P0")
    (tmp_path / "00_brief").mkdir(exist_ok=True)
    (tmp_path / "00_brief/index.json").write_text(json.dumps({"serial": True, "serial_basis": {"source": "test"}}), encoding="utf-8")
    return tmp_path


def _logic_cmds(payload: dict) -> list[str]:
    return [c for c in payload["mandatory_commands"] if "story_logic.py check" in c]


def test_serial_without_ledger_runs_story_logic_and_only_warns(tmp_path: Path) -> None:
    project = _serial_project(tmp_path)
    for stage in ("P1", "QA1"):
        payload = stage_bridge.build_bridge_payload(project=project, stage=stage, goal="final", genre=None)
        cmds = _logic_cmds(payload)
        assert len(cmds) == 1 and "--stage lite" in cmds[0] and cmds[0].endswith("--json")
        reads = " ".join(payload["mandatory_read_skills"])
        assert "69-story-logic-gate-contract.md" in reads and "story-logic-procedure.md" in reads
    result = stage_bridge.run_gate_command(cmds[0], project)
    assert result["status"] == "passed" and any("LG00" in line for line in result["output_tail"])


def test_ledger_file_enables_story_logic_without_serial(tmp_path: Path) -> None:
    fx.build(tmp_path, "P0")
    (tmp_path / "story-logic.json").write_text(json.dumps({"schema": "story-logic-v1", "episodes": []}), encoding="utf-8")
    payload = stage_bridge.build_bridge_payload(project=tmp_path, stage="P1", goal="final", genre=None)
    assert len(_logic_cmds(payload)) == 1


def test_plain_project_has_no_story_logic_commands(tmp_path: Path) -> None:
    fx.build(tmp_path, "P0")
    for stage in ("P1", "QA1"):
        payload = stage_bridge.build_bridge_payload(project=tmp_path, stage=stage, goal="final", genre=None)
        assert _logic_cmds(payload) == []
        assert not any("story-logic" in p for p in payload["mandatory_read_skills"])
        assert not any("story_logic.py" in c for c in payload.get("strict_gate_commands", []))


def test_story_logic_full_is_strict_only(tmp_path: Path) -> None:
    project = _serial_project(tmp_path)
    payload = stage_bridge.build_bridge_payload(project=project, stage="QA1", goal="final", genre=None)
    strict = payload["strict_gate_commands"]
    assert len(strict) == 1 and "story_logic.py check" in strict[0] and "--stage full" in strict[0]
    off = stage_bridge._evaluate_strict_commands("QA1", project, strict, False)
    assert all(r["status"] == "skipped" and r["reason"] == "gate_strict=false" for r in off)
    assert any("QA-LOGIC" in g for g in payload["exit_gates"])


def test_plan_lists_story_logic_for_serial_projects(tmp_path: Path) -> None:
    project = _serial_project(tmp_path)
    plan = stage_bridge.build_plan(project=project, goal="final", endpoint="full", genre=None)
    p1 = next(step for step in plan["plan"] if step["stage"] == "P1")
    assert any("story_logic.py check" in c for c in p1["commands"])


# ---- DES-71: story_choice / story_summary / endpoint script
def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False) if not isinstance(data, str) else data, encoding="utf-8")


def _brief(tmp_path: Path, **axis4) -> None:
    sys.path.insert(0, str(ROOT / "scripts"))
    import direction_brief as db  # noqa: PLC0415
    b = db.skeleton(request="회사 이야기 쇼츠", skill_mode=axis4.pop("skill_mode", "guided"))
    if "source" in axis4:
        b["axes"]["subject_message"] = {"value": "x", "source": axis4["source"], "confidence": 1, "evidence": [], "structured": {}}
    if "endpoint" in axis4:
        b["axes"]["constraints_endpoint"] = {"value": axis4["endpoint"], "source": "explicit", "confidence": 1, "evidence": [], "structured": {}}
    _write(tmp_path / "00_brief/direction-brief.json", b)


def _selected_pitches(tmp_path: Path) -> None:
    card = {"id": "PITCH-A", "title": "A", "logline": "l", "first_3s": "f", "emotion_flow": ["a", "b"], "ending": {"type": "up", "cost": "c"},
            "key_scene": "k", "message": "m", "central_conflict": "c1"}
    card2 = {**card, "id": "PITCH-B", "central_conflict": "c2"}
    _write(tmp_path / "00_brief/story-pitches.json", {"schema": "story-pitches-v1", "cards": [card, card2],
                                                      "selection": {"card": "PITCH-A", "source": "choice", "mix": None, "raw_user_text": "A", "selected_at": "t"}})


def test_story_choice_modes(tmp_path: Path) -> None:
    fx.build(tmp_path, "P0")
    assert stage_bridge._story_choice(None) is None
    assert stage_bridge._story_choice(tmp_path)["mode"] == "pitch"
    _brief(tmp_path, source="delegated")
    got = stage_bridge._story_choice(tmp_path)
    assert got["mode"] == "delegated" and got["needed"] is True and "story_pitch.py" in got["command"]
    _selected_pitches(tmp_path)
    got = stage_bridge._story_choice(tmp_path)
    assert got["mode"] == "done" and got["needed"] is False and got["command"] is None


def test_story_choice_diagnose_when_script_exists_without_selection(tmp_path: Path) -> None:
    fx.build(tmp_path, "P0")
    _write(tmp_path / "01_story/PLT.md", "## B01\nfunction: hook\nscene: S01\n## B02\nfunction: button\nscene: S01\n")
    got = stage_bridge._story_choice(tmp_path)
    assert got["mode"] == "diagnose" and "story_lint.py" in got["command"]


def test_story_choice_skip_for_non_story_routes_and_expert_with_core(tmp_path: Path) -> None:
    fx.build(tmp_path, "P0")
    _write(tmp_path / "00_brief/index.json", {"story_mode": "none"})
    assert stage_bridge._story_choice(tmp_path)["mode"] == "skip"
    _write(tmp_path / "00_brief/index.json", {"story_mode": "drama"})
    _brief(tmp_path, skill_mode="expert")
    _write(tmp_path / "01_story/SYN.md", "## story_core\n```json\n{\"story_contract\": 2, \"logline\": \"x\"}\n```\n")
    assert stage_bridge._story_choice(tmp_path)["mode"] == "skip"


def test_p1_warns_when_story_choice_pending_but_never_stops(tmp_path: Path) -> None:
    fx.build(tmp_path, "P0")
    payload = stage_bridge.build_bridge_payload(project=tmp_path, stage="P1", goal="final", genre=None)
    assert payload["story_choice"]["needed"] is True
    assert any(w.startswith("story_choice:") for w in payload["bridge_warnings"])
    assert not payload["strict_findings"] or not any("story_choice" in f for f in payload["strict_findings"])
    _selected_pitches(tmp_path)
    done = stage_bridge.build_bridge_payload(project=tmp_path, stage="P1", goal="final", genre=None)
    assert not any(w.startswith("story_choice:") for w in done["bridge_warnings"])


def test_story_choice_key_only_on_early_stages_with_a_project(tmp_path: Path) -> None:
    fx.build(tmp_path, "P0")
    assert "story_choice" in stage_bridge.build_bridge_payload(project=tmp_path, stage="S0", goal="final", genre=None)
    assert "story_choice" in stage_bridge.build_bridge_payload(project=tmp_path, stage="P0", goal="final", genre=None)
    assert "story_choice" not in stage_bridge.build_bridge_payload(project=tmp_path, stage="P3", goal="final", genre=None)
    assert "story_choice" not in stage_bridge.build_bridge_payload(project=None, stage="P1", goal="final", genre="drama")


def test_qa1_story_summary_stop_flag(tmp_path: Path) -> None:
    fx.build(tmp_path, "P0")
    payload = stage_bridge.build_bridge_payload(project=tmp_path, stage="QA1", goal="final", genre=None)
    assert payload["story_summary"]["stop"] is False and "story_pitch.py summary --project" in payload["story_summary"]["command"]
    _brief(tmp_path, skill_mode="expert")
    assert stage_bridge.build_bridge_payload(project=tmp_path, stage="QA1", goal="final", genre=None)["story_summary"]["stop"] is True
    _brief(tmp_path)
    brief = json.loads((tmp_path / "00_brief/direction-brief.json").read_text(encoding="utf-8"))
    brief["request_raw"] = "대본 확인하고 갈게"
    _write(tmp_path / "00_brief/direction-brief.json", brief)
    assert stage_bridge.build_bridge_payload(project=tmp_path, stage="QA1", goal="final", genre=None)["story_summary"]["stop"] is True


def test_script_value_in_brief_selects_script_endpoint(tmp_path: Path) -> None:
    fx.build(tmp_path, "P0")
    assert stage_bridge._effective_endpoint(tmp_path, "full") == "full"
    _brief(tmp_path, endpoint="Script")
    assert stage_bridge._effective_endpoint(tmp_path, "full") == "script"
    assert stage_bridge._effective_endpoint(tmp_path, "text") == "text"          # an explicit CLI endpoint is never overridden


def test_script_endpoint_stops_plan_at_qa1(tmp_path: Path) -> None:
    fx.build(tmp_path, "P0")
    plan = stage_bridge.build_plan(project=tmp_path, goal="final", endpoint="script", genre=None)
    stages = [s["stage"] for s in plan["plan"]]
    assert stages and stages[-1] == "QA1" and "P2" not in stages
    assert plan["entry"] is None and plan["endpoint"] == "script"


def test_script_endpoint_never_allows_production_entry_and_marks_qa1_done(tmp_path: Path) -> None:
    fx.build(tmp_path, "QA1", register=True)
    payload = stage_bridge.build_bridge_payload(project=tmp_path, stage="QA1", goal="final", genre=None, endpoint="script")
    assert payload["next_stage"] == "DONE" and payload["endpoint_reached"] == "script"
    gate = stage_bridge.stage_gate.evaluate(tmp_path, goal="final", endpoint="script")
    assert gate["pre_complete"] is False and any("script endpoint" in b for b in gate["entry_blockers"])


# ---- DES-74: early risk register and flash checks
def _cmds(payload: dict, needle: str) -> list[str]:
    return [c for c in payload["mandatory_commands"] if needle in c]


def test_p0_and_qa1_run_brief_risk_check(tmp_path: Path) -> None:
    fx.build(tmp_path, "P0")
    p0 = stage_bridge.build_bridge_payload(project=tmp_path, stage="P0", goal="final", genre=None)
    assert any(c.endswith("--json") and "--stage" not in c for c in _cmds(p0, "brief_risk_check.py --project"))
    qa1 = stage_bridge.build_bridge_payload(project=tmp_path, stage="QA1", goal="final", genre=None)
    assert any("--stage qa1" in c for c in _cmds(qa1, "brief_risk_check.py"))
    qa2 = stage_bridge.build_bridge_payload(project=tmp_path, stage="QA2", goal="final", genre=None)
    assert any("--stage qa2" in c for c in _cmds(qa2, "brief_risk_check.py"))
    assert any("74-flash-safety-and-early-risk-register.md" in p for p in p0["mandatory_read_skills"])


def test_p4_and_qa4_run_flash_design_check(tmp_path: Path) -> None:
    fx.build(tmp_path, "P0")
    for stage in ("P4", "QA4"):
        payload = stage_bridge.build_bridge_payload(project=tmp_path, stage=stage, goal="final", genre=None)
        assert any("flash_safety_check.py --design --project" in c and c.endswith("--json") for c in payload["mandatory_commands"]), stage


def test_qaf_runs_flash_video_check(tmp_path: Path) -> None:
    payload = stage_bridge.build_bridge_payload(project=tmp_path, stage="QAF", goal="final", genre=None)
    assert any("flash_safety_check.py --video <MASTER_MP4> --json" in c for c in payload["mandatory_commands"])


def test_risk_prefill_key_on_s0_and_p0_only(tmp_path: Path) -> None:
    fx.build(tmp_path, "P0")
    (tmp_path / "00_brief/GPR.json").write_text(json.dumps({"request": "성경 이야기에 아이가 나오는 쇼츠"}, ensure_ascii=False), encoding="utf-8")
    for stage in ("S0", "P0"):
        pf = stage_bridge.build_bridge_payload(project=tmp_path, stage=stage, goal="final", genre=None)["risk_prefill"]
        assert pf["max_questions"] == 2 and [c["category"] for c in pf["categories"] if c.get("question_ko")] == ["minor", "religion"]
    for stage in ("P1", "P3", "QA1"):
        assert "risk_prefill" not in stage_bridge.build_bridge_payload(project=tmp_path, stage=stage, goal="final", genre=None)
    assert "risk_prefill" not in stage_bridge.build_bridge_payload(project=None, stage="P0", goal="final", genre="drama")


def test_flash_and_risk_commands_never_block_when_clean(tmp_path: Path) -> None:
    fx.build(tmp_path, "P0")
    payload = stage_bridge.build_bridge_payload(project=tmp_path, stage="P4", goal="final", genre=None)
    cmd = next(c for c in payload["mandatory_commands"] if "flash_safety_check.py --design" in c)
    assert stage_bridge.run_gate_command(cmd, tmp_path)["status"] == "passed"


def test_root_skill_mentions_risk_register_and_flash_check() -> None:
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    assert "brief_risk_check.py" in text and "flash_safety_check.py" in text and "DES-74" in text


# ---- DES-73: visual progression, transition grammar, look pick, directing preview
def test_dnt_p3_p4_commands_for_visual_checks(tmp_path: Path) -> None:
    fx.build(tmp_path, "P0")
    dnt = stage_bridge.build_bridge_payload(project=tmp_path, stage="DNT", goal="final", genre=None)
    assert any("visual_progression_check.py --project" in c and "--stage dnt" in c and c.endswith("--json") for c in dnt["mandatory_commands"])
    assert any("73-visual-progression-transition-grammar-and-directing-preview.md" in p for p in dnt["mandatory_read_skills"])
    p3 = stage_bridge.build_bridge_payload(project=tmp_path, stage="P3", goal="final", genre=None)
    assert any("visual_progression_check.py" in c and "--stage p3" in c for c in p3["mandatory_commands"])
    p4 = stage_bridge.build_bridge_payload(project=tmp_path, stage="P4", goal="final", genre=None)
    assert any("visual_progression_check.py" in c and "--stage board" in c for c in p4["mandatory_commands"])
    assert any("transition_grammar_check.py --project" in c and c.endswith("--json") for c in p4["mandatory_commands"])


def test_look_pick_modes_in_p2_payload(tmp_path: Path) -> None:
    fx.build(tmp_path, "P0")
    ask = stage_bridge.build_bridge_payload(project=tmp_path, stage="P2", goal="final", genre=None)["look_pick"]
    assert ask["mode"] == "ask" and ask["stop"] is False and ask["reason"]            # no frames recorded yet: nothing to show
    frames = {"schema": "look-frames-v1", "beat": "B04", "composition_ref": "REF-LOC-01",
              "options": [{"id": "A", "label": "a", "delta": {}, "path": "a.png", "sha256": "0"}, {"id": "B", "label": "b", "delta": {}, "path": "b.png", "sha256": "0"}], "selection": None}
    _write(tmp_path / "02_bible/look/look-frames.json", frames)
    assert stage_bridge.build_bridge_payload(project=tmp_path, stage="P2", goal="final", genre=None)["look_pick"]["stop"] is True
    frames["selection"] = {"option": "A", "source": "choice", "raw_user_text": "A", "selected_at": "t"}
    _write(tmp_path / "02_bible/look/look-frames.json", frames)
    done = stage_bridge.build_bridge_payload(project=tmp_path, stage="P2", goal="final", genre=None)["look_pick"]
    assert done["mode"] == "skip" and done["stop"] is False
    assert "look_pick" not in stage_bridge.build_bridge_payload(project=tmp_path, stage="P3", goal="final", genre=None)
    assert "look_pick" not in stage_bridge.build_bridge_payload(project=None, stage="P2", goal="final", genre="drama")


def test_expert_brief_never_stops_for_the_look(tmp_path: Path) -> None:
    fx.build(tmp_path, "P0")
    _brief(tmp_path, skill_mode="expert")
    _write(tmp_path / "02_bible/look/look-frames.json", {"schema": "look-frames-v1", "beat": "B01", "options": [{"id": "A"}, {"id": "B"}], "selection": None})
    pick = stage_bridge.build_bridge_payload(project=tmp_path, stage="P2", goal="final", genre=None)["look_pick"]
    assert pick["mode"] == "skip" and pick["stop"] is False


def test_directing_preview_key_at_qaa_and_qa4(tmp_path: Path) -> None:
    fx.build(tmp_path, "P0")
    for stage in ("QA-A", "QA4"):
        payload = stage_bridge.build_bridge_payload(project=tmp_path, stage=stage, goal="final", genre=None)
        prev = payload["directing_preview"]
        assert "directing_summary.py --project" in prev["command"] and prev["command"].endswith("--write") and prev["path_hint"].endswith("directing-summary.md")
    assert "directing_preview" not in stage_bridge.build_bridge_payload(project=tmp_path, stage="P4", goal="final", genre=None)


def test_root_skill_lists_the_visual_tools() -> None:
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    for name in ("look_frames.py", "directing_summary.py", "visual_progression_check.py", "transition_grammar_check.py", "DES-73"):
        assert name in text, name


def test_plan_includes_story_backfill_when_contract2_incomplete(tmp_path: Path) -> None:
    fx.build(tmp_path, "P1")
    (tmp_path / "01_story").mkdir(exist_ok=True)
    (tmp_path / "01_story/SYN.md").write_text("# SYN\n- story_contract: 2\n", encoding="utf-8")
    (tmp_path / "01_story/PLT.md").write_text("# PLT\n- story_contract: 2\n## B01\n- beat: 시작\n", encoding="utf-8")
    plan = stage_bridge.build_plan(project=tmp_path, goal="final", endpoint="full", genre=None)
    p1 = next(s for s in plan["plan"] if s["stage"] == "P1")
    assert "P1 보충: story_core/비트 필드" in p1["problems"]
    assert any("story_lint.py" in c for c in p1["commands"])

    # Also when current stage is already past P1 (P2)
    fx.build(tmp_path / "past", "P2")
    (tmp_path / "past/ledger.json").unlink(missing_ok=True)
    syn_p = next((tmp_path / "past/01_story").glob("SYN*.md"))
    plt_p = next((tmp_path / "past/01_story").glob("PLT*.md"))
    syn_p.write_text(syn_p.read_text(encoding="utf-8") + "\n- story_contract: 2\n", encoding="utf-8")
    plt_p.write_text(plt_p.read_text(encoding="utf-8") + "\n- story_contract: 2\n", encoding="utf-8")
    plan2 = stage_bridge.build_plan(project=tmp_path / "past", goal="final", endpoint="full", genre=None)
    assert plan2["plan"][0]["stage"] == "P1"
    assert plan2["plan"][0]["label"] == "P1 보충: story_core/비트 필드"
    assert "story_core" in plan2["plan"][0]["missing"]


def test_plan_omits_story_backfill_for_legacy_or_complete(tmp_path: Path) -> None:
    fx.build(tmp_path, "P2")
    plan_legacy = stage_bridge.build_plan(project=tmp_path, goal="final", endpoint="full", genre=None)
    assert all(s.get("label") != "P1 보충: story_core/비트 필드" for s in plan_legacy["plan"])

    (tmp_path / "01_story").mkdir(exist_ok=True)
    (tmp_path / "01_story/SYN.md").write_text(
        "# SYN\n## story_core\n```json\n{\"story_contract\": 2, \"protagonist\": \"A\", \"want\": \"B\", \"central_conflict\": \"C\"}\n```\n",
        encoding="utf-8",
    )
    (tmp_path / "01_story/PLT.md").write_text("# PLT\n## B01\n- function: hook\n", encoding="utf-8")
    plan_ok = stage_bridge.build_plan(project=tmp_path, goal="final", endpoint="full", genre=None)
    assert all(s.get("label") != "P1 보충: story_core/비트 필드" for s in plan_ok["plan"])


def test_resume_story_and_visual_summary_lines(tmp_path: Path) -> None:
    empty = stage_bridge.build_resume(project=tmp_path)
    assert empty["story_summary_line"] is None
    assert empty["visual_summary_line"] is None

    fx.build(tmp_path, "P2")
    _write(tmp_path / "00_brief/story-pitches.json", {"schema": "story-pitches-v1", "selection": {"option": "PITCH-A"}})
    (tmp_path / "01_story").mkdir(exist_ok=True)
    (tmp_path / "01_story/SYN.md").write_text(
        "# SYN\n## story_core\n```json\n{\"story_contract\": 2, \"protagonist\": \"A\", \"want\": \"B\", \"central_conflict\": \"C\"}\n```\n",
        encoding="utf-8",
    )
    _write(tmp_path / "02_bible/look/look-frames.json", {"schema": "look-frames-v1", "selection": {"option": "B"}})
    res = stage_bridge.build_resume(project=tmp_path)
    assert res["story_summary_line"] is not None
    assert res["story_summary_line"].startswith("이야기: 확정(PITCH-A) / 구조 경고 ")
    assert "논리 검수(QA-LOGIC) 해당 없음" in res["story_summary_line"]
    assert res["visual_summary_line"] == "룩: B 선택 / 시각 진행 경고 0 / 전환 경고 0"
