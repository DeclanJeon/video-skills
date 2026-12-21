"""DES-60 P4: structured-signal previs planner (verdict table, determinism, capability gating)."""
import csv
import json
from pathlib import Path

import pytest

from previs_v2v import planner


def make_project(tmp_path, *, tier="studio_full", aspect="16:9", t=(0, 5), render_mode="", previs_ref="", header_extra=None):
    board = tmp_path / "04_board"
    (board / "previs" / "intent").mkdir(parents=True)
    (board / "previs" / "specs").mkdir(parents=True)
    (board / "index-header.json").write_text(json.dumps({"fps": 24, "aspect": aspect, "production_tier": tier, **(header_extra or {})}))
    with (board / "index.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["cut", "t_start", "t_end", "render_mode", "previs_ref"])
        w.writeheader()
        w.writerow({"cut": "C1", "t_start": t[0], "t_end": t[1], "render_mode": render_mode, "previs_ref": previs_ref})
    return tmp_path


def intent(project, **kw):
    data = {"format": "previs-intent/1", "cut": "C1", **kw}
    (project / "04_board/previs/intent/C1.json").write_text(json.dumps(data))


def verdict(project, **kw):
    return planner.plan_project(project, **kw)["cuts"][0]


MOVE = {"camera": {"move": "dolly", "magnitude": "large"}}
WALK = {"subjects": [{"id": "CHR-01", "motion": "walk"}]}


@pytest.mark.parametrize("data,cls,expected", [
    ({}, "M0", "not_needed"),
    ({"camera": {"move": "static"}}, "M0", "not_needed"),
    ({"camera": {"move": "pan"}}, "M1", "not_needed"),                                    # small pan, no role: below threshold
    ({"camera": {"move": "dolly", "magnitude": "medium"}}, "M1", "recommended"),          # 2.0+0.5
    ({"camera": {"move": "orbit"}}, "M1", "recommended"),
    ({"camera": {"move": "pan"}, "narrative_role": "hook"}, "M1", "recommended"),         # 1.0 + 1.5
    ({"camera": {"move": "tilt"}, "narrative_role": "transition"}, "M1", "not_needed"),
    (WALK, "M2", "not_needed"),                                                           # 1.5 alone is below 2.0
    ({**WALK, "narrative_role": "climax"}, "M2", "recommended"),
    ({**WALK, "camera": {"move": "track"}}, "M2", "recommended"),
    ({"subjects": [{"id": "a", "motion": "run"}, {"id": "b", "motion": "run"}]}, "M2", "recommended"),   # capped 3.0
    ({"subjects": [{"id": "a", "motion": "idle"}]}, "M0", "not_needed"),
    ({"risk": ["fast_action"], **WALK}, "M3", "risk_review"),
    ({"risk": ["hand_closeup"]}, "M3", "risk_review"),
    ({"subjects": [{"id": c, "motion": "walk"} for c in "abc"]}, "M3", "risk_review"),
    ({"complex_motion_clips": ["fight_sword"], **WALK}, "M4", "required"),
    ({"complex_motion_clips": ["quadruped_gait"]}, "M4", "required"),
])
def test_verdict_table(tmp_path, data, cls, expected):
    project = make_project(tmp_path)
    intent(project, **data)
    got = verdict(project)
    assert (got["motion_class"], got["verdict"]) == (cls, expected), got["reasons"]


def test_no_signal_is_not_needed_but_flagged(tmp_path):
    got = verdict(make_project(tmp_path))
    assert got["verdict"] == "not_needed" and got["signal_missing"] is True and "cinematographer" in got["reasons"][-1]


@pytest.mark.parametrize("tier", ["silent_animatic", "weird"])
def test_other_tiers_never_use_previs(tmp_path, tier):
    project = make_project(tmp_path, tier=tier)
    intent(project, complex_motion_clips=["x"])
    assert verdict(project)["verdict"] == "not_needed"


def test_hybrid_tier_is_allowed(tmp_path):
    project = make_project(tmp_path, tier="hybrid_still_i2v")
    intent(project, **MOVE)
    assert verdict(project)["verdict"] == "recommended"


def test_still_motion_cut_is_left_alone(tmp_path):
    project = make_project(tmp_path, render_mode="still_motion")
    intent(project, **MOVE)
    assert verdict(project)["verdict"] == "not_needed"


@pytest.mark.parametrize("kw,fragment", [({"aspect": "1:1"}, "1:1"), ({"t": (0, 2)}, "duration"), ({"t": (0, 20)}, "duration")])
def test_capability_blocks_become_unsupported_with_i2v_fallback(tmp_path, kw, fragment):
    project = make_project(tmp_path, **kw)
    intent(project, **MOVE)
    got = verdict(project)
    assert got["verdict"] == "unsupported" and got["fallback"] == "i2v" and fragment in " ".join(got["reasons"])


def test_unknown_host_is_unsupported_and_suggests_available_hosts(tmp_path):
    project = make_project(tmp_path)
    intent(project, **MOVE)
    got = verdict(project, host="mystery")
    assert got["verdict"] == "unsupported" and got["alternatives"] == ["gflow", "dreamina", "newtake"]


def test_alternative_host_is_suggested_when_another_host_can_run_it(tmp_path):
    project = make_project(tmp_path, aspect="1:1")
    intent(project, **MOVE)
    assert verdict(project, host="gflow")["alternatives"] == ["dreamina", "newtake"]
    project_none = make_project(tmp_path / "none", aspect="2:1")
    intent(project_none, **MOVE)
    assert verdict(project_none, host="gflow")["alternatives"] == []


def test_verified_model_facts_without_video_edit_slot_is_unsupported(tmp_path):
    import datetime
    project = make_project(tmp_path, header_extra={"target_model": "m"})
    (project / "model-facts").mkdir()
    (project / "model-facts" / "m.json").write_text(json.dumps({"facts": {"mode_reference_caps": {
        "value": {"video_edit": {"images": 4, "videos": 0}}, "status": "verified", "source": "doc:x",
        "verified_at": datetime.date.today().isoformat()}}}))
    intent(project, **MOVE)
    assert verdict(project)["verdict"] == "unsupported"


def test_unverified_model_facts_do_not_block(tmp_path):
    project = make_project(tmp_path, header_extra={"target_model": "m"})
    (project / "model-facts").mkdir()
    (project / "model-facts" / "m.json").write_text(json.dumps({"facts": {"mode_reference_caps": {
        "value": {"video_edit": {"images": 4, "videos": 0}}, "status": "unverified"}}}))
    intent(project, **MOVE)
    assert verdict(project)["verdict"] == "recommended"


def test_m3_with_director_accepted_risk_becomes_recommended(tmp_path):
    project = make_project(tmp_path)
    intent(project, risk=["fast_action"], **WALK)
    (project / "04_board/previs/C1").mkdir()
    (project / "04_board/previs/C1/bundle-input.json").write_text(json.dumps({"accepted_risk": "director saw the drift"}))
    got = verdict(project)
    assert got["verdict"] == "recommended" and got["board_patch"] == {"render_mode": "previs_v2v"}


def test_m3_without_accepted_risk_never_gets_a_board_patch(tmp_path):
    project = make_project(tmp_path)
    intent(project, risk=["fast_action"], **WALK)
    got = verdict(project)
    assert got["board_patch"] is None and got["risk"]["accepted_risk_required"] and got["fallback"] == "i2v"


def test_patch_includes_previs_ref_only_when_the_camera_spec_exists(tmp_path):
    project = make_project(tmp_path, previs_ref="CAM-01@v1")
    intent(project, **MOVE)
    assert verdict(project)["board_patch"] == {"render_mode": "previs_v2v"} and verdict(project)["requires"] == ["camera_spec"]
    spec = {"fps": 24, "shots": [{"id": "C1", "duration_frames": 120, "camera": {"lens_mm": 35, "keyframes": [
        {"frame": 0, "position": [0, -6, 1.6], "target": [0, 0, 1.5]}, {"frame": 120, "position": [0, -4, 1.6], "target": [0, 0, 1.5]}]}}]}
    (project / "04_board/previs/specs/CAM-01@v1.json").write_text(json.dumps(spec))
    got = verdict(project)
    assert got["signal_source"] == "camera_spec" and got["motion_class"] == "M1"
    assert got["board_patch"] == {"render_mode": "previs_v2v", "previs_ref": "CAM-01@v1"} and got["requires"] == []


def test_plan_is_deterministic_and_sensitive_to_input(tmp_path):
    project = make_project(tmp_path)
    intent(project, **MOVE)
    a, b = planner.plan_project(project), planner.plan_project(project)
    assert a == b and a["plan_sha256"] == b["plan_sha256"]
    intent(project, camera={"move": "static"})
    assert planner.plan_project(project)["plan_sha256"] != a["plan_sha256"]


def test_weights_come_from_the_yaml_file_not_code(tmp_path):
    project = make_project(tmp_path)
    intent(project, camera={"move": "pan"})
    weights = planner.load_weights()
    assert verdict(project)["verdict"] == "not_needed"
    weights["camera_move"]["pan"] = 5.0
    assert planner.plan_project(project, weights=weights)["cuts"][0]["verdict"] == "recommended"


def test_write_plan_creates_the_audit_file(tmp_path):
    project = make_project(tmp_path)
    intent(project, **MOVE)
    path = planner.write_plan(project, planner.plan_project(project))
    assert path.name == "previs-plan-v1.json" and json.loads(path.read_text())["summary"]["recommended"] == 1


def test_planner_is_not_wired_into_any_paid_execution_path():
    pkg = Path(planner.__file__).resolve().parent
    for name in ("pipeline.py", "hosts/gflow.py", "hosts/fake.py", "motion_transfer.py"):
        assert "planner" not in (pkg / name).read_text(encoding="utf-8"), f"{name} must not call the planner"


def test_intent_risk_escalates_a_cut_that_already_has_a_camera_spec(tmp_path):
    project = make_project(tmp_path, previs_ref="CAM-01@v1")
    spec = {"fps": 24, "shots": [{"id": "C1", "duration_frames": 120, "camera": {"lens_mm": 35, "keyframes": [
        {"frame": 0, "position": [0, -6, 1.6], "target": [0, 0, 1.5]}, {"frame": 119, "position": [0, -3, 1.6], "target": [0, 0, 1.5]}]}}]}
    (project / "04_board/previs/specs/CAM-01@v1.json").write_text(json.dumps(spec))
    intent(project, risk=["hand_closeup"], **MOVE)
    got = verdict(project)
    assert (got["motion_class"], got["verdict"], got["signal_source"]) == ("M3", "risk_review", "camera_spec")
    assert got["board_patch"] is None


def test_bundle_input_risk_also_counts_for_a_spec_cut(tmp_path):
    project = make_project(tmp_path, previs_ref="CAM-01@v1")
    spec = {"fps": 24, "shots": [{"id": "C1", "duration_frames": 120, "camera": {"lens_mm": 35, "keyframes": [
        {"frame": 0, "position": [0, -6, 1.6], "target": [0, 0, 1.5]}, {"frame": 119, "position": [0, -3, 1.6], "target": [0, 0, 1.5]}]}}]}
    (project / "04_board/previs/specs/CAM-01@v1.json").write_text(json.dumps(spec))
    (project / "04_board/previs/C1").mkdir()
    (project / "04_board/previs/C1/bundle-input.json").write_text(json.dumps({"risk": ["fast_action"]}))
    assert verdict(project)["verdict"] == "risk_review"


def test_intent_subject_motion_escalates_a_static_spec_cut(tmp_path):
    project = make_project(tmp_path, previs_ref="CAM-01@v1")
    spec = {"fps": 24, "shots": [{"id": "C1", "duration_frames": 120, "camera": {"lens_mm": 35, "keyframes": [
        {"frame": 0, "position": [0, -6, 1.6], "target": [0, 0, 1.5]}, {"frame": 119, "position": [0, -6, 1.6], "target": [0, 0, 1.5]}]}}]}
    (project / "04_board/previs/specs/CAM-01@v1.json").write_text(json.dumps(spec))
    intent(project, subjects=[{"id": "a", "motion": "run"}], narrative_role="climax")
    got = verdict(project)
    assert (got["motion_class"], got["signal_source"], got["verdict"]) == ("M2", "camera_spec+previs_intent", "recommended")
