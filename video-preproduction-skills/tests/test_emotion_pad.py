"""DES-61 D1: PAD approximation never pretends to be exact and never invents values outside the mapping file."""
import math

import pytest

import emotion_pad as ep


def test_exact_coordinates_return_that_emotion_with_weight_one():
    pts = ep.load_points()
    p = next(x for x in pts if x["emotion_id"] == "EMO-05")
    got = ep.nearest(p["pad"], 2, pts)
    assert got == [{"emotion_id": "EMO-05", "distance": 0.0, "weight": 1.0, "family": "fear"}]


def test_midpoint_of_two_rows_weights_them_equally():
    pts = [{"emotion_id": "A", "pad": (0.0, 0.0, 0.0), "family": "x", "row": {}}, {"emotion_id": "B", "pad": (0.4, 0.0, 0.0), "family": "x", "row": {}}]
    got = ep.nearest((0.2, 0.0, 0.0), 2, pts)
    assert [g["emotion_id"] for g in got] == ["A", "B"] and got[0]["weight"] == got[1]["weight"] == 0.5
    assert math.isclose(sum(g["weight"] for g in got), 1.0)


def test_closer_row_gets_the_larger_weight_and_ties_break_by_id():
    pts = [{"emotion_id": "A", "pad": (0.0, 0.0, 0.0), "family": "x", "row": {}}, {"emotion_id": "B", "pad": (0.9, 0.0, 0.0), "family": "x", "row": {}}]
    got = ep.nearest((0.1, 0.0, 0.0), 2, pts)
    assert got[0]["emotion_id"] == "A" and got[0]["weight"] > 0.85


@pytest.mark.parametrize("bad", [(0, 0), (0, 0, 2), (0, 0, "x"), (True, 0, 0), (-1.01, 0, 0)])
def test_pad_must_be_three_numbers_in_range(bad):
    with pytest.raises(ValueError):
        ep.nearest(bad)


def test_params_follow_the_mapping_file_linearly():
    m = ep.load_mappings()
    low, mid, high = ep.map_params((0, -1, 0), m), ep.map_params((0, 0, 0), m), ep.map_params((0, 1, 0), m)
    assert low["music_bpm"] == 50 and high["music_bpm"] == 140 and mid["music_bpm"] == 95
    assert low["contrast_ratio_max"] < mid["contrast_ratio_max"] < high["contrast_ratio_max"]
    assert ep.map_params((0, 0, -0.9), m)["camera_angle"] == "high_angle" and ep.map_params((0, 0, 0.9), m)["camera_angle"] == "low_angle"


def test_approximation_is_always_labelled_and_names_its_neighbours():
    out = ep.approximate((-0.55, 0.5, 0.45))
    assert out["approximated"] is True and out["confidence"] == "I" and out["nearest"][0]["emotion_id"] == "EMO-04"
    assert out["rules"]["sg_rule"] == "SG-04" and "derived from PAD" in out["note"]


def test_mapping_file_declares_itself_a_hypothesis():
    m = ep.load_mappings()
    assert m["confidence"] == "I" and m["source"].startswith("DES-61")
