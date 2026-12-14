"""DES-62 E7: in-cut emotion curves (schema, DA03/DA04, timeline clause, profile filter, prompt injection)."""
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(_ROOT / "scripts"), str(_ROOT / "video-preproduction-skills" / "scripts")]

import direction_matrix as dm  # noqa: E402
from cp2 import emotion_curve as ec  # noqa: E402

EM = dm.load_direction_indexes()["emotion"]
PAD = {r["emotion_id"]: (float(r["pad_v"]), float(r["pad_a"]), float(r["pad_d"])) for r in dm.load_matrices()["family_map"]}


def side(*curves, t=(0, 4)):
    return {"audio_path": "separate", "shots": [{"cut": "S01-C01", "segments": [{"seg": f"s{i}", "t": list(t), "dialogue": ["D001"], "emotion_curve": c} for i, c in enumerate(curves)]}]}


SMILE = [{"t_frac": 0.0, "state": "미소"}, {"t_frac": 0.55, "state": "표정 굳음"}, {"t_frac": 0.85, "state": "눈물을 참고 다시 미소"}]


def test_curve_schema():
    assert ec.validate_curve(SMILE) == []
    assert "2-4 points" in ec.validate_curve([SMILE[0]])[0] and "2-4 points" in ec.validate_curve(SMILE + SMILE[:2])[0]
    assert any("increase" in e for e in ec.validate_curve([{"t_frac": 0.5, "state": "a"}, {"t_frac": 0.5, "state": "b"}]))
    assert any("t_frac" in e for e in ec.validate_curve([{"t_frac": 2, "state": "a"}, {"t_frac": 3, "state": "b"}]))
    assert any("needs state" in e for e in ec.validate_curve([{"t_frac": 0}, {"t_frac": 1, "state": "b"}]))
    assert any("intensity" in e for e in ec.validate_curve([{"t_frac": 0, "state": "a", "intensity": 9}, {"t_frac": 1, "state": "b"}]))


def test_transitions_count_changes_not_points():
    assert ec.transitions(SMILE) == 2
    assert ec.transitions([{"t_frac": 0, "state": "a"}, {"t_frac": 1, "state": "a"}]) == 0


def test_da03_when_a_clip_holds_more_than_two_transitions():
    assert ec.findings(side(SMILE)) == []                                        # exactly 2: allowed
    f = ec.findings(side(SMILE, [{"t_frac": 0, "state": "x"}, {"t_frac": 1, "state": "y"}]))
    assert [x["code"] for x in f] == ["DA03"] and f[0]["suggest"] == "split_cut"


def test_da04_flags_big_pad_jumps_only_for_emotion_ids():
    jump = [{"t_frac": 0, "emotion_id": "EMO-10"}, {"t_frac": 1, "emotion_id": "EMO-05"}]       # warm intimacy -> panic
    assert [x["code"] for x in ec.findings(side(jump), PAD)] == ["DA04"]
    near = [{"t_frac": 0, "emotion_id": "EMO-09"}, {"t_frac": 1, "emotion_id": "EMO-32"}]
    assert ec.findings(side(near), PAD) == []
    assert ec.findings(side(jump)) == []                                         # without PAD data nothing is claimed


def test_invalid_curves_do_not_produce_findings_or_clauses():
    bad = [{"t_frac": 0, "state": "a"}]
    assert ec.findings(side(bad)) == [] and ec.clause(side(bad)) == "" and ec.validate(side(bad))


def test_clause_scales_times_to_the_segment_and_is_empty_without_a_curve():
    c = ec.clause(side(SMILE, t=(0, 4)))
    assert c == "감정 변화: 0.0초 미소 → 2.2초 표정 굳음 → 3.4초 눈물을 참고 다시 미소."
    assert ec.clause({"shots": [{"segments": [{"dialogue": ["D001"]}]}]}) == ""


def test_emotion_id_points_use_the_matrix_expression_and_the_character_profile():
    pts = [{"t_frac": 0, "emotion_id": "EMO-21"}, {"t_frac": 1, "emotion_id": "EMO-09"}]
    plain = ec.clause(side(pts), EM)
    assert EM["EMO-09"]["facial_action"] in plain
    filtered = ec.clause(side(pts), EM, {"regulation_style": "suppress", "tells": [{"channel": "jaw"}]})
    assert "턱" in filtered and EM["EMO-09"]["facial_action"] not in filtered


def test_compile_injects_the_curve_only_when_present_and_enabled(monkeypatch):
    import provider_doc_sync as doc_sync
    from cp2.prompt_compile import compile_for_model
    _, profile = doc_sync.resolve_provider("generic")
    vpr = "\n".join(f"[B{i}]\n{'Hero' if i == 3 else 'text'}" for i in range(1, 9))
    base = {"gen": "GEN-01", "block_markers": {f"B{i}": f"[B{i}]" for i in range(1, 9)}, "duration_s": 4.0, "audio_path": "separate"}
    out = lambda sd: compile_for_model(vpr, {**base, **sd}, model_profile=profile, target_model="generic")["compiled_prompt"]
    monkeypatch.delenv("CP2_DIRECTION", raising=False)
    shape = lambda **seg: {"shots": [{"cut": "S01-C01", "t": [0, 4], "segments": [{"seg": "s0", "t": [0, 4], "dialogue": ["D001"], **seg}]}]}
    plain, with_curve = out(shape()), out(shape(emotion_curve=SMILE))
    assert "감정 변화" in with_curve and "감정 변화" not in plain
    monkeypatch.setenv("CP2_DIRECTION", "off")
    assert out(shape(emotion_curve=SMILE)) == plain
