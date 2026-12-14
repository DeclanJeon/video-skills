"""DES-61 D1: emotion arc checks across cuts (DA01 jumps, DA02 declared shape vs curve)."""
import emotion_arc as ea
import direction_matrix as dm

EM = dm.load_direction_indexes()["emotion"]


def board(*specs, arc=""):
    rows = []
    for i, (eid, tr) in enumerate(specs, 1):
        rows.append({"cut": f"S01-C{i:02d}", "emotion_id": eid, "transition_rule": tr, "arc_shape": arc if i == 1 else ""})
    return rows


def codes(found):
    return [f["code"] for f in found]


def test_compatible_shapes_cover_named_curves():
    assert ea.compatible_shapes([3, 3, 3, 4]) == {"plateau"}
    assert {"rise", "snap"} <= ea.compatible_shapes([2, 2, 5, 5])
    assert ea.compatible_shapes([1, 2, 3, 4]) == {"rise"}
    assert {"fall", "snap"} <= ea.compatible_shapes([5, 4, 2])
    assert "wave" in ea.compatible_shapes([2, 5, 2, 5])
    assert ea.compatible_shapes([3, 4]) == set()          # too short to name a shape


def test_da01_flags_big_jump_and_valence_flip_without_transition_rule():
    # EMO-21 (intensity 2, neutral) -> EMO-05 (intensity 5, negative): jump of 3
    assert codes(ea.check_board(board(("EMO-21", ""), ("EMO-05", "")), EM)) == ["DA01"]
    # EMO-10 (positive) -> EMO-07 (negative): valence flip
    f = ea.check_board(board(("EMO-10", ""), ("EMO-07", "")), EM)
    assert codes(f) == ["DA01"] and "valence flips" in f[0]["message"]


def test_da01_is_silenced_by_a_transition_rule_and_ignores_cuts_without_emotion():
    assert ea.check_board(board(("EMO-21", ""), ("EMO-05", "TSM-emotional-tone-jump")), EM) == []
    assert ea.check_board(board(("EMO-21", ""), ("", ""), ("EMO-21", "")), EM) == []


def test_da02_declared_shape_must_fit_the_curve():
    seq = board(("EMO-21", ""), ("EMO-21", ""), ("EMO-09", ""), arc="plateau")
    assert "DA02" in codes(ea.check_board(seq, EM))     # intensity curve [2, 2, 4] is not a plateau
    f = ea.check_board(board(("EMO-21", ""), ("EMO-09", ""), ("EMO-05", ""), arc="plateau"), EM)
    assert "DA02" in codes(f)
    ok = ea.check_board(board(("EMO-21", "x"), ("EMO-09", "x"), ("EMO-05", "x"), arc="rise"), EM)
    assert "DA02" not in codes(ok)


def test_da02_conflicting_declarations_in_one_scene_are_reported():
    rows = board(("EMO-21", ""), ("EMO-21", ""), ("EMO-21", ""))
    rows[0]["arc_shape"], rows[1]["arc_shape"] = "rise", "fall"
    assert "DA02" in codes(ea.check_board(rows, EM))


def test_scenes_are_independent():
    rows = board(("EMO-21", ""), ("EMO-05", ""))
    rows[1]["cut"] = "S02-C01"                      # different scene: no jump between them
    assert ea.check_board(rows, EM) == []


def test_validate_direction_row_checks_blend_and_arc_shape():
    idx = dm.load_direction_indexes()
    base = {"cut": "S01-C01", "emotion_id": "EMO-27"}
    assert dm.validate_direction_row({**base, "emotion_blend": "EMO-09", "arc_shape": "rise"}, idx)[0] == []
    assert any("unknown emotion_blend EMO-99" in e for e in dm.validate_direction_row({**base, "emotion_blend": "EMO-99"}, idx)[0])
    assert any("equals emotion_id" in e for e in dm.validate_direction_row({**base, "emotion_blend": "EMO-27"}, idx)[0])
    assert any("requires emotion_id" in e for e in dm.validate_direction_row({"cut": "S01-C01", "emotion_blend": "EMO-09"}, idx)[0])
    assert any("unknown arc_shape" in e for e in dm.validate_direction_row({**base, "arc_shape": "zigzag"}, idx)[0])


def test_board_template_has_the_new_optional_columns_after_evidence_refs():
    import csv
    from pathlib import Path
    h = next(csv.reader((Path(dm.__file__).resolve().parents[1] / "storyboard-artist/assets/index-template.csv").open(encoding="utf-8")))
    i = h.index("evidence_refs")
    assert h[i + 1:i + 3] == ["emotion_blend", "arc_shape"]
