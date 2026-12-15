"""DES-61 D5: expected vs observed is a checklist for a reviewer, never a verdict."""
import json
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(_ROOT / "scripts"), str(_ROOT / "video-preproduction-skills" / "scripts")]

import direction_compare as dc  # noqa: E402
import direction_matrix as dm  # noqa: E402

INDEXES = dm.load_direction_indexes()


def obs(**metrics):
    """flat observation dict; a None value means unmeasured."""
    out = {}
    for k, v in metrics.items():
        out[k] = {"metric": k, "value": None, "status": "unmeasured", "reason": "no tool"} if v is None else {"metric": k, "value": v}
    return out


def exp(emotion="EMO-04", **row):
    return dc.build_expectation({"cut": "S01-C03", "emotion_id": emotion, **row}, INDEXES)


def codes(res):
    return sorted(m["code"] for m in res["mismatches"])


# ---------------------------------------------------------------- expectations come only from structured fields
def test_expectation_from_the_matrices_and_an_explicit_key_side():
    e = exp("EMO-04", key_side="left")
    assert e["tolerance_basis"] == "uncalibrated" and e["expect"]["expression"] == {"polarity": "negative", "frozen": False}
    assert e["expect"]["light"]["key_side"] == "left" and e["expect"]["light"]["contrast_ratio"] == [6.0, 12.0]
    assert "key_side" not in exp("EMO-04")["expect"].get("light", {})                 # the key side is never guessed from prose
    assert exp("EMO-99")["expect"] == {} and exp("EMO-99")["emotion_id"] == "EMO-99"


def test_micro_expressions_are_allowed_to_be_still_and_neutral_valence_makes_no_polarity_claim():
    assert exp("EMO-32")["expect"]["expression"]["frozen"] is None                    # intensity 1
    assert exp("EMO-21")["expect"]["expression"]["polarity"] is None and exp("EMO-08")["expect"]["expression"]["polarity"] is None   # neutral, mixed


def test_env_expectation_from_a_state():
    state = {"weather": {"state": "rain"}, "wetness": {"surface": "wet"}}
    e = dc.build_expectation({"cut": "S01-C01", "emotion_id": "EMO-04"}, INDEXES, state)
    assert e["expect"]["env"] == {"weather": "rain", "wetness": "wet"}


# ---------------------------------------------------------------- compare
def test_matching_observations_give_no_mismatch_but_are_not_called_a_pass():
    e = exp("EMO-04", key_side="left")
    res = dc.compare(e, obs(expression_polarity=-0.4, expression_frozen=False, key_side="left", temp_K_est=4800, arousal_proxy=0.8))
    assert [m for m in res["mismatches"] if m["severity"] == "warning"] == [] and res["status"] == "checked" and res["reject"] is False
    assert "pass" not in json.dumps(res).lower().replace("passing", "")


def test_each_mismatch_code():
    e = exp("EMO-04", key_side="left")
    bad = dc.compare(e, obs(expression_polarity=0.6, expression_frozen=True, key_side="right", temp_K_est=7000, arousal_proxy=0.0))
    assert {"dir_expression_polarity", "dir_expression_frozen", "dir_light_side", "dir_temp_band", "dir_sound_arousal"} <= set(codes(bad))
    assert all(m["severity"] in ("warning", "info") for m in bad["mismatches"])


def test_polarity_has_a_margin_and_side_means_left_or_right():
    assert "dir_expression_polarity" not in codes(dc.compare(exp("EMO-04"), obs(expression_polarity=0.05, expression_frozen=False)))
    assert "dir_expression_polarity" in codes(dc.compare(exp("EMO-10"), obs(expression_polarity=-0.5, expression_frozen=False)))     # positive emotion, negative face
    e = exp("EMO-04", key_side="side")
    assert "dir_light_side" not in codes(dc.compare(e, obs(key_side="right")))
    assert "dir_light_side" in codes(dc.compare(e, obs(key_side="front")))


def test_unmeasured_is_reported_and_a_cut_with_nothing_measurable_is_never_a_pass():
    res = dc.compare(exp("EMO-04", key_side="left"), obs(expression_polarity=None, expression_frozen=None, key_side=None, temp_K_est=None, arousal_proxy=None))
    assert res["status"] == "no_machine_check" and res["checked"] == []
    assert {m["code"] for m in res["mismatches"]} == {"dir_unmeasured"} and all(m["severity"] == "info" for m in res["mismatches"])
    assert "no tool" in res["mismatches"][0]["message"] and "a person must check" in res["mismatches"][0]["message"]
    assert dc.compare(exp("EMO-04"), {})["status"] == "no_machine_check"


def test_env_is_info_only():
    state = {"weather": {"state": "rain"}, "wetness": {"surface": "wet"}}
    e = dc.build_expectation({"cut": "S01-C01", "emotion_id": "EMO-04"}, INDEXES, state)
    env = [m for m in dc.compare(e, {})["mismatches"] if m["code"] == "dir_env_state"]
    assert env and env[0]["severity"] == "info" and "viewing" in env[0]["message"]


# ---------------------------------------------------------------- no machine reject, ever (D5-Q1)
@pytest.mark.parametrize("basis", ["uncalibrated", "calibrated:run-1", "anything"])
def test_no_basis_can_raise_a_grade_or_return_reject(basis):
    e = {**exp("EMO-04", key_side="left"), "tolerance_basis": basis}
    res = dc.compare(e, obs(expression_polarity=0.9, key_side="right"))
    assert res["reject"] is False and all(m["severity"] in ("warning", "info") for m in res["mismatches"])
    assert all(dc.severity(c, basis) in ("warning", "info") for c in dc.SEVERITY)
    assert "reject" not in {m["severity"] for m in res["mismatches"]}


# ---------------------------------------------------------------- seam (D5-2)
def test_light_flip_and_temp_jump_only_inside_one_scene():
    a, b = obs(key_side="left", temp_rb=10.0), obs(key_side="right", temp_rb=60.0)
    f = dc.seam("S01-C01", a, "S01-C02", b, same_scene=True)
    assert [x["code"] for x in f] == ["dir_light_flip", "dir_temp_jump"] and f[0]["suspect"] == "rlm_light_flip" and all(x["needs_review"] and x["severity"] == "warning" for x in f)
    assert dc.seam("S01-C01", a, "S02-C01", b, same_scene=False) == []
    assert dc.seam("S01-C01", obs(key_side="left", temp_rb=10.0), "S01-C02", obs(key_side="left", temp_rb=12.0), True) == []
    assert dc.seam("S01-C01", obs(key_side="front"), "S01-C02", obs(key_side="right"), True) == []                    # front is not a side
    assert dc.seam("S01-C01", obs(key_side=None, temp_rb=None), "S01-C02", b, True) == []                                # unmeasured claims nothing


# ---------------------------------------------------------------- promotion needs a viewing (D5-Q2)
def test_promotion_to_an_rlm_code_requires_a_reviewer_who_viewed_the_take():
    m = {"code": "dir_light_side"}
    assert dc.promote_to_rlm(m, {"viewed": True, "confirmed": True, "reviewer": "r1"}) == "rlm_light_flip"
    for bad in (None, {}, {"viewed": True, "confirmed": False, "reviewer": "r1"}, {"viewed": False, "confirmed": True, "reviewer": "r1"}, {"viewed": True, "confirmed": True, "reviewer": " "}):
        with pytest.raises(PermissionError):
            dc.promote_to_rlm(m, bad)
    with pytest.raises(ValueError):
        dc.promote_to_rlm({"code": "dir_temp_band"}, {"viewed": True, "confirmed": True, "reviewer": "r1"})


def test_nothing_in_the_compare_module_writes_reported_defects():
    assert "reported_defects" not in (_ROOT / "scripts/direction_compare.py").read_text(encoding="utf-8").replace("`reported_defects`", "")


# ---------------------------------------------------------------- project + summary
def test_expect_project_and_summary(tmp_path):
    (tmp_path / "04_board").mkdir()
    (tmp_path / "04_board" / "index.csv").write_text("cut,t_start,t_end,emotion_id,key_side\nS01-C01,0,3,EMO-04,left\nS01-C02,3,6,EMO-10,\n", encoding="utf-8")
    data = dc.expect_project(tmp_path)
    assert data["schema"] == "take-expectations-v1" and [c["cut"] for c in data["cuts"]] == ["S01-C01", "S01-C02"] and data["cuts"][0]["expect"]["light"]["key_side"] == "left"
    assert dc.summary(tmp_path / "none.json") is None
    f = tmp_path / "cmp.json"
    f.write_text(json.dumps({"cuts": [dc.compare(data["cuts"][0], obs(key_side="right", expression_polarity=None, expression_frozen=None, temp_K_est=None, arousal_proxy=None)), dc.compare(data["cuts"][1], {})]}), encoding="utf-8")
    s = dc.summary(f)
    assert s["cuts"] == 2 and s["mismatches"] == 1 and s["unmeasured"] == 1 and s["advisory"] is True


def test_cli_expect_and_compare(tmp_path, capsys):
    (tmp_path / "04_board").mkdir()
    (tmp_path / "04_board" / "index.csv").write_text("cut,t_start,t_end,emotion_id,key_side\nS01-C01,0,3,EMO-04,left\n", encoding="utf-8")
    assert dc.main(["expect", "--project", str(tmp_path)]) == 0
    expf = tmp_path / "04_board/direction/take-expectations-v1.json"
    observations = tmp_path / "o.json"
    observations.write_text(json.dumps({"schema": "take-observations-v1", "video": "x.mp4", "observers": {"light": [{"metric": "key_side", "value": "right"}]}}), encoding="utf-8")
    capsys.readouterr()
    assert dc.main(["compare", "--expectations", str(expf), "--observations", str(observations), "--cut", "S01-C01"]) == 0
    res = json.loads(capsys.readouterr().out)
    assert "dir_light_side" in codes(res) and res["reject"] is False


def test_stage_bridge_exposes_the_comparison_summary_only_when_it_exists(tmp_path):
    import stage_bridge
    assert stage_bridge._direction_comparison(None) is None and stage_bridge._direction_comparison(tmp_path) is None
    d = tmp_path / "04_board" / "direction"
    d.mkdir(parents=True)
    (d / "take-compare-v1.json").write_text(json.dumps({"cuts": [dc.compare(exp("EMO-04", key_side="left"), obs(key_side="right"))]}), encoding="utf-8")
    assert stage_bridge._direction_comparison(tmp_path)["advisory"] is True
    (d / "take-compare-v1.json").write_text("{bad", encoding="utf-8")
    assert stage_bridge._direction_comparison(tmp_path) is None


def test_roomtone_jump_is_a_listening_suspect_only_inside_a_scene_and_only_when_measured():
    near, far = {"metric": "roomtone_distance", "value": 2.0}, {"metric": "roomtone_distance", "value": 9.5}
    assert dc.roomtone("S01-C01", "S01-C02", near, True) == []
    f = dc.roomtone("S01-C01", "S01-C02", far, True)
    assert [x["code"] for x in f] == ["dir_roomtone_jump"] and f[0]["severity"] == "warning" and f[0]["needs_review"] and f[0]["suspect"] is None
    assert dc.roomtone("S01-C01", "S02-C01", far, False) == [] and dc.roomtone("S01-C01", "S01-C02", None, True) == []
    assert dc.roomtone("S01-C01", "S01-C02", {"metric": "roomtone_distance", "value": None, "status": "unmeasured"}, True) == []
    assert "dir_roomtone_jump" not in dc.RLM_MAP and dc.severity("dir_roomtone_jump") == "warning"


def test_contrast_band_is_compared_with_slack_and_unmeasured_is_reported():
    e = exp("EMO-04")                                     # expects 6:1-12:1
    assert "dir_contrast_band" not in codes(dc.compare(e, obs(contrast_ratio_est=8.0)))
    assert "dir_contrast_band" not in codes(dc.compare(e, obs(contrast_ratio_est=17.0)))      # 12 x 1.5 = 18
    f = dc.compare(e, obs(contrast_ratio_est=23.0))
    band = [m for m in f["mismatches"] if m["code"] == "dir_contrast_band"][0]
    assert band["severity"] == "info" and "not the face key:fill ratio" in band["message"]
    assert "dir_unmeasured" in codes(dc.compare(e, obs(contrast_ratio_est=None)))
    assert dc.severity("dir_contrast_band") == "info" and "dir_contrast_band" not in dc.RLM_MAP
