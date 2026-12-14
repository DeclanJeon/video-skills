"""DES-61 D2: expression profile, ENV state, LOC acoustic blocks, sun position, and bible-lint integration."""
import json
from datetime import datetime, timedelta, timezone

import pytest
from cp2.ledger import Ledger
from index_lint import lint_project

import acoustic_profile as ap
import bible_blocks as bb
import envstate as es
import expression_profile as ex
import sun_position as sp

PROFILE = {"regulation_style": "suppress", "baseline_pad": {"v": 0, "a": 0.2, "d": 0.4}, "display_context": {"public": "mask", "private": "amplify"},
           "tells": [{"channel": "jaw", "trigger": "any", "amplitude": 0.3}], "onset_s": 0.4, "decay_s": 1.5, "forbidden_expressions": ["broad smile"]}
ROW = {"facial_action": "눈가가 젖고 입꼬리가 내려간다", "body_action": "손이 모인다"}


def md(heading, block):
    return f"# T\n\n## anchor\nx\n\n## {heading}\n\n설명\n\n```json\n{json.dumps(block)}\n```\n\n## 다음\ny\n"


# ---------------------------------------------------------------- bible_blocks
def test_extract_returns_none_when_section_absent_and_raises_on_bad_json():
    assert bb.extract("# T\n## anchor\nx\n", "state") is None
    with pytest.raises(ValueError, match="no fenced JSON"):
        bb.extract("## state\nno block here\n", "state")
    with pytest.raises(ValueError, match="invalid"):
        bb.extract("## state\n```json\n{bad\n```\n", "state")
    with pytest.raises(ValueError, match="object"):
        bb.extract("## state\n```json\n[1]\n```\n", "state")


def test_validate_is_silent_without_the_optional_section_and_for_other_kinds():
    assert bb.validate("CHR", "# T\n## anchor\nx\n") == [] and bb.validate("PRP", "anything") == []


# ---------------------------------------------------------------- expression profile
def test_profile_validation():
    assert ex.validate(PROFILE) == []
    assert any("regulation_style" in e for e in ex.validate({**PROFILE, "regulation_style": "explode"}))
    assert any("baseline_pad" in e for e in ex.validate({**PROFILE, "baseline_pad": {"v": 2, "a": 0, "d": 0}}))
    assert any("tells[0].channel" in e for e in ex.validate({**PROFILE, "tells": [{"channel": "ear"}]}))
    assert any("amplitude" in e for e in ex.validate({**PROFILE, "tells": [{"channel": "jaw", "amplitude": 2}]}))
    assert any("display_context" in e for e in ex.validate({**PROFILE, "display_context": {"nowhere": "mask"}}))


def test_no_profile_leaves_the_emotion_row_untouched():
    out = ex.apply(ROW, None)
    assert out["facial_action"] == ROW["facial_action"] and out["applied"] is False and out["never"] == []


def test_suppress_keeps_only_the_leak_channel_and_context_can_switch_style():
    out = ex.apply(ROW, PROFILE, context="superior")                      # no override for superior -> suppress
    assert out["style"] == "suppress" and "턱" in out["facial_action"] and out["leak_channels"] == ["jaw"] and out["applied"]
    assert "눈가가 젖고" not in out["facial_action"]
    masked = ex.apply(ROW, PROFILE, context="public")
    assert masked["style"] == "mask" and "겉으로는" in masked["facial_action"]
    free = ex.apply(ROW, PROFILE, context="private")
    assert free["style"] == "amplify" and free["facial_action"] == ROW["facial_action"]


def test_forbidden_expressions_become_never_clauses():
    assert ex.apply(ROW, {**PROFILE, "regulation_style": "amplify", "display_context": {}})["never"] == ["broad smile 금지"]


# ---------------------------------------------------------------- sun position (analytic reference values)
def _peak(date, lat, lon, step=5):
    t0 = datetime(*date, tzinfo=timezone.utc)
    return max(sp.solar_position(t0 + timedelta(minutes=m), lat, lon)["elevation_deg"] for m in range(0, 1440, step))


def test_solstice_noon_elevation_matches_90_minus_lat_plus_declination():
    assert abs(_peak((2026, 6, 21), 37.5, 127.0) - (90 - 37.5 + 23.44)) < 0.5
    assert abs(_peak((2026, 12, 21), 37.5, 127.0) - (90 - 37.5 - 23.44)) < 0.5


def test_equinox_equator_sun_passes_overhead_and_is_east_at_sunrise():
    assert _peak((2026, 3, 20), 0.0, 0.0, 1) > 88.5
    t0 = datetime(2026, 3, 20, tzinfo=timezone.utc)
    rise = min((abs(sp.solar_position(t0 + timedelta(minutes=m), 0.0, 0.0)["elevation_deg"]), m) for m in range(0, 720))[1]
    assert abs(sp.solar_position(t0 + timedelta(minutes=rise), 0.0, 0.0)["azimuth_deg"] - 90) < 3


def test_sun_is_south_at_noon_in_the_northern_midlatitudes_and_rejects_bad_coordinates():
    best = max(((sp.solar_position(datetime(2026, 6, 21, tzinfo=timezone.utc) + timedelta(minutes=m), 37.5, 127.0), m) for m in range(0, 1440, 2)), key=lambda t: t[0]["elevation_deg"])[0]
    assert abs(best["azimuth_deg"] - 180) < 3
    with pytest.raises(ValueError):
        sp.solar_position(datetime(2026, 1, 1, tzinfo=timezone.utc), 91, 0)


def test_local_to_utc_applies_the_offset():
    assert sp.local_to_utc("2026-10-03", "17:40", 9) == datetime(2026, 10, 3, 8, 40, tzinfo=timezone.utc)


# ---------------------------------------------------------------- ENV state
STATE = {"date": "2026-10-03", "local_time": "17:40", "utc_offset_h": 9, "latitude": 37.5, "longitude": 127.0,
         "weather": {"state": "overcast", "since_local": "16:00"}, "wetness": {"surface": "wet", "dry_after_min": 90, "last_rain_local": "16:30"},
         "practicals": [{"id": "lamp", "on": True}]}


def test_env_state_validation():
    assert es.validate(STATE) == []
    bad = {**STATE, "date": "x", "local_time": "25:00", "weather": {"state": "hail"}, "wetness": {"surface": "soaked"}, "latitude": 100}
    text = " | ".join(es.validate(bad))
    for needle in ("date", "local_time", "weather.state", "wetness.surface", "latitude"):
        assert needle in text


def test_sun_is_only_computed_when_the_state_has_coordinates():
    assert es.sun({k: v for k, v in STATE.items() if k not in ("latitude", "longitude")}) is None
    assert 0 < es.sun(STATE)["elevation_deg"] < 30                      # late afternoon in October


def test_de02_wetness_must_agree_with_time_since_rain():
    assert es.wetness_findings(STATE) == []                             # 70 min after rain, wet, dry_after 90
    dry_too_soon = {**STATE, "wetness": {**STATE["wetness"], "surface": "dry"}}
    assert "dry only 70 min" in es.wetness_findings(dry_too_soon)[0]
    wet_too_long = {**STATE, "local_time": "20:00"}
    assert "still wet" in es.wetness_findings(wet_too_long)[0]
    assert es.wetness_findings({**STATE, "wetness": {"surface": "wet"}}) == []   # no rain data: no claim


def cuts(*specs):
    return [{"scene": "S01", "cut": f"S01-C{i:02d}", "location": loc, "join_relation": rel} for i, (loc, rel) in enumerate(specs, 1)]


def test_de01_flags_state_changes_between_cuts_unless_a_time_cut_is_declared():
    sunny = {**STATE, "weather": {"state": "clear"}, "wetness": {"surface": "dry"}, "local_time": "17:40"}
    states = {"ENV-01": STATE, "ENV-02": sunny}
    f = es.check_cuts(cuts(("LOC-01;ENV-01", ""), ("LOC-01;ENV-02", "")), states)
    assert [x["code"] for x in f if x["code"] == "DE01"] == ["DE01"] and "weather overcast -> clear" in f[-1]["message"]
    assert not [x for x in es.check_cuts(cuts(("ENV-01", ""), ("ENV-02", "time_elision")), states) if x["code"] == "DE01"]
    assert not [x for x in es.check_cuts(cuts(("ENV-01", ""), ("ENV-01", "")), states) if x["code"] == "DE01"]


def test_de01_notices_a_practical_light_that_flips_and_a_large_sun_move():
    off = {**STATE, "practicals": [{"id": "lamp", "on": False}]}
    f = es.check_cuts(cuts(("ENV-01", ""), ("ENV-02", "")), {"ENV-01": STATE, "ENV-02": off})
    assert any("practical lamp on -> off" in x["message"] for x in f)
    later = {**STATE, "local_time": "12:00", "wetness": {"surface": "wet", "dry_after_min": 90, "last_rain_local": "11:30"}}
    f = es.check_cuts(cuts(("ENV-01", ""), ("ENV-02", "")), {"ENV-01": STATE, "ENV-02": later})
    assert any("sun moves" in x["message"] for x in f)


# ---------------------------------------------------------------- LOC acoustic
def test_acoustic_validation_and_mic_distance_hint():
    ok = {"rt60_class": "room", "interior": True, "noise_floor_layer": "AMB-01", "ir_candidate": None}
    assert ap.validate(ok) == []
    assert len(ap.validate({"rt60_class": "cave", "interior": "yes", "noise_floor_layer": "x", "ir_candidate": {}})) == 4
    assert ap.mic_distance("CU") == "close" and ap.mic_distance("ws") == "far" and ap.mic_distance("weird") is None and ap.mic_distance(None) is None


def test_ds02_impulse_response_needs_a_registry_row_with_confirmed_use(tmp_path):
    reg = tmp_path / "media-source-registry.csv"
    reg.write_text("source_id,commercial_use\nSRC-001,yes\nSRC-002,unverified\n", encoding="utf-8")
    p = lambda sid: {"ir_candidate": {"source_id": sid}}
    assert ap.ir_license_findings(p("SRC-001"), reg) == [] and ap.ir_license_findings({"ir_candidate": None}, reg) == []
    assert "not confirmed" in ap.ir_license_findings(p("SRC-002"), reg)[0]["message"]
    assert "not in the media-source registry" in ap.ir_license_findings(p("SRC-999"), reg)[0]["message"]
    assert ap.ir_license_findings(p("SRC-001"), tmp_path / "missing.csv")[0]["code"] == "DS02"


def test_ds01_flags_acoustic_changes_without_a_transition_rule():
    profiles = {"LOC-01": {"rt60_class": "room", "interior": True}, "LOC-02": {"rt60_class": "hall", "interior": True}}
    c = cuts(("LOC-01", ""), ("LOC-02", ""))
    assert [x["code"] for x in ap.check_cuts(c, profiles)] == ["DS01"]
    c[1]["transition_rule"] = "TSM-sound-bridge"
    assert ap.check_cuts(c, profiles) == []
    assert ap.check_cuts(cuts(("LOC-01", ""), ("LOC-01", "")), profiles) == []


# ---------------------------------------------------------------- bible lint integration
def bible_project(tmp_path, kind, doc_text):
    book = Ledger.load(tmp_path)
    scr = tmp_path / "SCR.md"
    scr.write_text("## S01\n- D001: 잠깐.\n")
    book.register("SCR", scr, 1, [])
    doc = tmp_path / f"{kind}-01.md"
    doc.write_text(doc_text)
    book.register(f"{kind}-01", doc, 1, [])
    (tmp_path / "bible-inventory.json").write_text(json.dumps({"screenplay": "SCR@v1", "entries": [{"entity": "e", "kind": kind, "ref": f"{kind}-01@v1"}]}))
    return tmp_path


@pytest.mark.parametrize("kind,heading,code,good,bad", [
    ("CHR", "expression-profile", "IX19", PROFILE, {**PROFILE, "regulation_style": "explode"}),
    ("ENV", "state", "IX20", STATE, {**STATE, "date": "nope"}),
    ("LOC", "acoustic", "IX21", {"rt60_class": "room", "interior": True}, {"rt60_class": "cave", "interior": True}),
])
def test_bible_lint_validates_present_blocks_and_ignores_absent_ones(tmp_path, kind, heading, code, good, bad):
    absent = bible_project(tmp_path / "a", kind, "# T\n\n## anchor\nx\n") if (tmp_path / "a").mkdir() is None else None
    assert [f["code"] for f in lint_project(absent, "bible")] == []
    ok = bible_project(_mk(tmp_path, "b"), kind, md(heading, good))
    assert [f["code"] for f in lint_project(ok, "bible")] == []
    broken = bible_project(_mk(tmp_path, "c"), kind, md(heading, bad))
    assert code in [f["code"] for f in lint_project(broken, "bible")]


def _mk(tmp_path, name):
    p = tmp_path / name
    p.mkdir()
    return p
