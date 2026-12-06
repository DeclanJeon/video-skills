import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from cp2 import state_lint  # noqa: E402


def _project(tmp_path, cuts, state):
    board = tmp_path / "04_board"
    board.mkdir()
    with (board / "index.csv").open("w") as f:
        f.write("cut_id,duration_s\n" + "".join(f"{c},5\n" for c in cuts))
    if state is not None:
        (board / "cut-state.json").write_text(json.dumps(state), encoding="utf-8")
    return tmp_path


def test_no_state_file_is_open(tmp_path):
    assert state_lint.lint(_project(tmp_path, ["A"], None)) == []


def test_prop_vanish_without_action_flagged(tmp_path):
    state = {
        "A": {"props": {"bow": "held"}, "scene": "forest"},
        "B": {"props": {}, "actions": [], "scene": "forest"},
    }
    findings = state_lint.lint(_project(tmp_path, ["A", "B"], state))
    assert any(f["code"] == "rlm_prop_state_break" and "bow" in f["msg"] for f in findings)


def test_prop_drop_with_causal_action_passes(tmp_path):
    state = {
        "A": {"props": {"bag": "worn"}, "scene": "forest"},
        "B": {"props": {}, "actions": ["hero drops bag"], "scene": "forest"},
    }
    assert state_lint.lint(_project(tmp_path, ["A", "B"], state)) == []


def test_cast_drop_without_exit_flagged(tmp_path):
    state = {
        "A": {"cast_count_expected": 4, "scene": "forest"},
        "B": {"cast_count_expected": 3, "actions": [], "scene": "forest"},
    }
    findings = state_lint.lint(_project(tmp_path, ["A", "B"], state))
    assert any(f["code"] == "rlm_actor_count_mismatch" for f in findings)


def test_cast_drop_with_fall_passes(tmp_path):
    state = {
        "A": {"cast_count_expected": 4, "scene": "forest"},
        "B": {"cast_count_expected": 3, "actions": ["bandit falls down"], "scene": "forest"},
    }
    assert state_lint.lint(_project(tmp_path, ["A", "B"], state)) == []


def test_landmark_missing_same_scene_flagged_scene_change_ok(tmp_path):
    state = {
        "A": {"landmarks": ["giant_oak"], "scene": "forest"},
        "B": {"landmarks": [], "scene": "forest"},
        "C": {"landmarks": [], "scene": "village"},
    }
    findings = state_lint.lint(_project(tmp_path, ["A", "B", "C"], state))
    lm = [f for f in findings if f["code"] == "rlm_landmark_miss"]
    assert len(lm) == 1 and lm[0]["cut"] == "B"


def test_undeclared_fields_are_skipped(tmp_path):
    state = {"A": {"cast_count_expected": 2}, "B": {"props": {"sword": "sheathed"}}}
    assert state_lint.lint(_project(tmp_path, ["A", "B"], state)) == []
