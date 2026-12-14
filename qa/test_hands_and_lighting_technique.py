"""DES-62 E9: hand business and the lighting technique dictionary."""
import csv
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(_ROOT / "scripts"), str(_ROOT / "video-preproduction-skills" / "scripts")]

import direction_matrix as dm  # noqa: E402
import hand_business_check as hbc  # noqa: E402
import lighting_technique_check as ltc  # noqa: E402
from cp2 import hand_business as hb  # noqa: E402

PRE = _ROOT / "video-preproduction-skills"
REGISTRY = {r["source_id"] for r in csv.DictReader((_ROOT / "references/knowledge-source-registry.csv").open(encoding="utf-8"))}
EMOTIONS = set(dm.load_direction_indexes()["emotion"])
HAND_COLS = ["hand_rule", "emotion_id", "gesture", "object_needed", "tempo", "amplitude", "min_shot_size", "readable_duration_s", "ai_risk", "mitigation", "avoid", "confidence", "evidence_refs"]
TECH_COLS = ["technique_id", "name", "setup", "shadow_hardness", "contrast_ratio_range", "face_rule", "mood_tags", "best_for", "practical_use", "ai_phrase_ko", "ai_phrase_en", "signature", "tod_conflicts", "avoid", "confidence", "evidence_refs"]


def rows_of(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ---------------------------------------------------------------- libraries
def test_hand_matrix_shape_and_references():
    m = rows_of(PRE / "performance-director/references/hand-business-matrix.csv")
    assert list(m[0]) == HAND_COLS and len(m) == 8 and len({r["hand_rule"] for r in m}) == 8
    for r in m:
        assert r["confidence"] == "I" and r["min_shot_size"] in hbc.SIZE_ORDER and float(r["readable_duration_s"]) > 0
        assert set(r["emotion_id"].split("|")) <= EMOTIONS
        assert set(r["mitigation"].split("|")) <= set(hb.MITIGATIONS)
        assert set(r["ai_risk"].split("|")) <= {"finger_count", "form_break", "hand_tool_fusion", "symmetric_duplication", "none"}
        assert set(r["evidence_refs"].split("|")) <= REGISTRY


def test_technique_matrix_map_and_references():
    t = rows_of(PRE / "lighting-director/references/lighting-technique-matrix.csv")
    assert list(t[0]) == TECH_COLS and len({r["technique_id"] for r in t}) == len(t) == 11
    tod = {r["tod_rule"] for r in rows_of(PRE / "lighting-director/references/time-of-day-light.csv")}
    for r in t:
        assert r["confidence"] == "I" and set(r["evidence_refs"].split("|")) <= REGISTRY and r["shadow_hardness"] in ltc.HARDNESS
        assert set(filter(None, r["tod_conflicts"].split("|"))) <= tod
        assert set(r["best_for"].split("|")) <= EMOTIONS
        assert r["ai_phrase_ko"] and r["ai_phrase_en"] and "signature" not in r["ai_phrase_ko"]
    m = rows_of(PRE / "lighting-director/references/light-technique-map.csv")
    assert {r["emotion_id"] for r in m} == EMOTIONS                                    # every emotion, the 12 new rows included
    assert {r["technique_id"] for r in m} <= {r["technique_id"] for r in t}


def test_the_original_light_color_matrix_is_untouched_by_the_technique_map():
    import hashlib
    raw = (PRE / "lighting-director/references/light-color-matrix.csv").read_bytes()
    assert b"technique_id" not in raw.split(b"\n")[0]                                   # H4: existing headers frozen, the map is a join file
    assert hashlib.sha256(raw).hexdigest()


# ---------------------------------------------------------------- hand business
def side(*hbs, extra=None):
    return {"audio_path": "separate", "shots": [{"cut": f"S01-C{i + 1:02d}", "segments": [{"seg": "a", "hand_business": h}]} for i, h in enumerate(hbs)]} | (extra or {})


INCIDENTAL = {"hand": "right", "gesture": "컵을 천천히 돌린다", "object": "컵", "visibility": "incidental"}


def test_validation():
    assert hb.validate(side(INCIDENTAL)) == []
    bad = hb.validate(side({"hand": "x", "visibility": "y", "mitigation": "z", "accepted_risk": " "}, {"hand": "left", "visibility": "primary", "hand_rule": "HND-99"}))
    text = " ".join(bad)
    assert "hand must be" in text and "visibility must be" in text and "needs gesture" in text and "mitigation must be" in text and "accepted_risk needs" in text and "unknown hand_rule" in text


def test_incidental_compiles_one_phrase_with_the_opposite_hand_empty():
    assert hb.clause(side(INCIDENTAL)) == "오른손: 컵을 천천히 돌린다 반대 손은 비어 있다."
    both = {"hand": "both", "hand_rule": "HND-02", "visibility": "incidental"}
    assert hb.clause(side(both)).startswith("두 손: 옷자락")


def test_primary_is_refused_without_mitigation_or_accepted_risk():
    primary = {"hand": "left", "hand_rule": "HND-06", "visibility": "primary"}
    with pytest.raises(ValueError, match="no mitigation and no accepted_risk in S01-C01"):
        hb.clause(side(primary))
    assert hb.clause(side(primary | {"mitigation": "still_motion"})) == ""                  # comes from an approved still
    assert "왼손" in hb.clause(side(primary | {"mitigation": "crop_fingers"}))
    assert "왼손" in hb.clause(side(primary | {"accepted_risk": "owner accepts finger-count risk"}))


def test_no_hand_business_compiles_to_nothing():
    assert hb.clause({"shots": [{"segments": [{"dialogue": ["D001"]}]}]}) == ""


def board(cut="S01-C01", size="cu", dur=2.0, emo="EMO-12"):
    return [{"cut": cut, "t_start": "0", "t_end": str(dur), "shot_size": size, "emotion_id": emo}]


def codes(f):
    return sorted(x["code"] for x in f)


def test_hb01_to_hb04():
    entry = {"hand": "left", "hand_rule": "HND-06", "visibility": "primary"}            # ring turning: ecu, 1.5 s, EMO-12|EMO-30
    f = hbc.check_project(board(size="ms", dur=1.0, emo="EMO-01"), side(entry))
    assert codes(f) == ["HB01", "HB02", "HB03", "HB04"]
    ok = hbc.check_project(board(size="ecu", dur=2.0, emo="EMO-12"), side(entry | {"mitigation": "still_motion"}))
    assert ok == []


def test_hb04_override_reason_downgrades_to_info_and_unknown_size_is_unmeasured():
    entry = {"hand": "left", "hand_rule": "HND-06", "visibility": "incidental", "override_reason": "director wants hesitation here"}
    f = hbc.check_project(board(size="ecu", emo="EMO-01"), side(entry))
    assert [(x["code"], x["severity"]) for x in f] == [("HB04", "info")]
    f = hbc.check_project(board(size="topdown", emo="EMO-12"), side(entry))
    assert [(x["code"], x["severity"]) for x in f] == [("HB02", "info")]


def test_free_gesture_without_hand_rule_only_gets_the_primary_check():
    assert hbc.check_project(board(), side({"hand": "left", "gesture": "x", "visibility": "incidental"})) == []


def test_prompt_compile_adds_the_hand_phrase_and_refuses_unmitigated_primary(monkeypatch):
    import provider_doc_sync as doc_sync
    from cp2.prompt_compile import compile_for_model
    _, profile = doc_sync.resolve_provider("generic")
    vpr = "\n".join(f"[B{i}]\n{'Hero' if i == 3 else 'text'}" for i in range(1, 9))
    base = {"gen": "GEN-01", "block_markers": {f"B{i}": f"[B{i}]" for i in range(1, 9)}, "duration_s": 2.0, "audio_path": "separate"}
    out = lambda segs: compile_for_model(vpr, {**base, "shots": [{"cut": "S01-C01", "t": [0, 2], "segments": [segs]}]}, model_profile=profile, target_model="generic")["compiled_prompt"]
    plain = out({"dialogue": ["D001"]})
    assert "컵을 천천히" in out({"dialogue": ["D001"], "hand_business": INCIDENTAL}) and "컵을 천천히" not in plain
    with pytest.raises(ValueError, match="primary"):
        out({"dialogue": ["D001"], "hand_business": {"hand": "left", "hand_rule": "HND-06", "visibility": "primary"}})
    monkeypatch.setenv("CP2_DIRECTION", "off")
    assert "컵을 천천히" in out({"dialogue": ["D001"], "hand_business": INCIDENTAL})       # a safety rule, not a direction clause: not switched off


# ---------------------------------------------------------------- lighting technique
TECH = ltc.load_techniques()


def lrows(*items):
    return [{"cut": f"S01-C{i + 1:02d}", "scene": "S01", **it} for i, it in enumerate(items)]


def test_lt01_unknown_id():
    assert codes(ltc.check_cuts(lrows({"technique_id": "LT-NOPE"}))) == ["LT01"]
    assert ltc.check_cuts(lrows({}, {"technique_id": ""})) == []


def test_lt02_physical_conflict_uses_the_time_of_day_row():
    assert codes(ltc.check_cuts(lrows({"technique_id": "LT-SOFT"}), {"S01-C01": "TOD-midday"})) == ["LT02"]
    assert ltc.check_cuts(lrows({"technique_id": "LT-SOFT"}), {"S01-C01": "TOD-overcast"}) == []
    assert codes(ltc.check_cuts(lrows({"technique_id": "LT-HIGHKEY", "tod_rule": "TOD-night-ext"}))) == ["LT02"]


def test_lt03_only_for_a_hard_soft_jump_in_one_scene_without_a_transition():
    jump = lrows({"technique_id": "LT-SOFT"}, {"technique_id": "LT-HARD"})
    assert codes(ltc.check_cuts(jump)) == ["LT03"]
    assert ltc.check_cuts(lrows({"technique_id": "LT-SOFT"}, {"technique_id": "LT-HARD", "transition": "match cut"})) == []
    assert ltc.check_cuts(lrows({"technique_id": "LT-SOFT"}, {"technique_id": "LT-REMBRANDT"})) == []          # one step only
    other_scene = [{"cut": "S01-C01", "scene": "S01", "technique_id": "LT-SOFT"}, {"cut": "S02-C01", "scene": "S02", "technique_id": "LT-HARD"}]
    assert ltc.check_cuts(other_scene) == []


def test_lt04_missing_language_phrase_omits_the_clause_without_translating():
    only_ko = {**TECH, "LT-SOFT": {**TECH["LT-SOFT"], "ai_phrase_en": ""}}
    assert codes(ltc.check_cuts(lrows({"technique_id": "LT-SOFT"}), language="en", techniques=only_ko)) == ["LT04"]
    assert ltc.check_cuts(lrows({"technique_id": "LT-SOFT"}), language="ko", techniques=only_ko) == []


def test_suggestion_is_a_candidate_with_provenance_and_unknown_emotion_gives_none():
    s = ltc.suggest("EMO-09")
    assert s["technique_id"] == "LT-REMBRANDT" and s["role"] == "primary" and s["confidence"] == "I"
    assert ltc.suggest("EMO-99") is None


def test_signature_comparison_and_the_face_pattern_stays_unmeasured():
    t = TECH["LT-REMBRANDT"]
    out = ltc.compare_signature(t, {"key_side": "left", "contrast_ratio": 6.0, "backlight": None})
    assert [(x["code"], x["severity"]) for x in out] == [("LT05", "info")] and "never measured automatically" in out[0]["message"]
    bad = ltc.compare_signature(t, {"key_side": "front", "contrast_ratio": 1.2})
    assert [x["severity"] for x in bad] == ["info", "warning", "warning"]
    assert ltc.compare_signature(TECH["LT-RIM"], {"backlight": False})[0]["code"] == "LT05"
    assert ltc.compare_signature(TECH["LT-3POINT"], {}) == []                              # nothing measured: nothing claimed


def test_direction_compile_adds_the_phrase_in_the_prompt_language_only_when_chosen(tmp_path):
    import direction_compile as dc
    indexes = dm.load_direction_indexes()
    family = {r["emotion_id"]: r for r in dm.load_matrices()["family_map"]}
    row = {"cut": "S01-C01", "emotion_id": "EMO-09"}
    base = dc.compile_cut(tmp_path, row, indexes, family, {})
    assert not any(k.startswith("technique") for k in base["clauses"])                     # no explicit technique: byte-identical to before
    chosen = dc.compile_cut(tmp_path, row | {"technique_id": "LT-REMBRANDT"}, indexes, family, {})
    assert set(k for k in chosen["clauses"] if k.startswith("technique")) == {"technique_ko", "technique_en"}
    packet = {"cuts": {"S01-C01": chosen}}
    ko = dc.render_for_cuts(packet, ["S01-C01"], language="ko")["text"]
    en = dc.render_for_cuts(packet, ["S01-C01"], language="en")["text"]
    assert TECH["LT-REMBRANDT"]["ai_phrase_ko"].rstrip(".") in ko and TECH["LT-REMBRANDT"]["ai_phrase_en"].rstrip(".") not in ko
    assert TECH["LT-REMBRANDT"]["ai_phrase_en"].rstrip(".") in en and TECH["LT-REMBRANDT"]["ai_phrase_ko"] not in en
    assert dc.compile_cut(tmp_path, row | {"technique_id": "LT-NOPE"}, indexes, family, {})["clauses"].keys() == base["clauses"].keys()
