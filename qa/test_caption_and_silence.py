"""DES-62 E5: caption safe-zone checks and pre-speech silence beats."""
import json
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(_ROOT / "scripts"), str(_ROOT / "video-preproduction-skills" / "scripts"), str(_ROOT / "video-postproduction-skills")]

import caption_zone_check as cz  # noqa: E402
import pause_before_check as pb  # noqa: E402
from cp2 import silence  # noqa: E402

VERIFIED = {"platforms": {"p": {"hard": {"top_pct": 10, "bottom_pct": 20, "right_pct": 10}, "status": "verified"}, "q": {"hard": None, "status": "unverified"}},
            "layouts": {"top_banner": {"centre_y": [0, 0.25]}, "inframe_lower": {"centre_y": [0.5, 0.9]}, "letterbox_band": {"centre_y": None}}}
SIZE = (1000, 2000)


def codes(f):
    return [x["code"] for x in f]


# ---------------------------------------------------------------- caption zones
def test_only_the_instagram_zone_is_verified_and_the_others_report_nothing():
    z = cz.load_zones()
    assert {k: p["status"] for k, p in z["platforms"].items()} == {"youtube_shorts": "unverified", "instagram_reels": "verified", "tiktok": "unverified"}
    ig = z["platforms"]["instagram_reels"]
    assert ig["hard"] == {"top_pct": 14, "bottom_pct": 35, "right_pct": 6, "left_pct": 6} and ig["evidence_card"] == "EV-PLATFORM-0005" and ig["scope"] == "ads_guidance_recommendation"
    box = cz.check_boxes([(0, 0, 1000, 100)], SIZE, "tiktok", zones=z)
    assert [f["severity"] for f in box] == ["info"]
    inside = cz.check_boxes([(100, 400, 900, 700)], SIZE, "instagram_reels", zones=z)
    assert inside == []
    for bad in ([(100, 200, 900, 400)], [(100, 1400, 900, 1500)], [(30, 500, 900, 700)], [(100, 500, 960, 700)]):    # 10% top, 70% bottom, 3% left, 96% right
        assert [f["severity"] for f in cz.check_boxes(bad, SIZE, "instagram_reels", zones=z)] == ["warning"]
    z = dict(z, platforms={"youtube_shorts": z["platforms"]["youtube_shorts"]})
    f = cz.check_boxes([(0, 0, 1000, 100)], SIZE, "youtube_shorts", zones=z)
    assert codes(f) == ["CZ01"] and f[0]["severity"] == "info" and "not confirmed" in f[0]["message"]


def test_verified_zone_flags_boxes_that_enter_top_bottom_or_right():
    ok = [(100, 400, 800, 480)]
    assert cz.check_boxes(ok, SIZE, "p", zones=VERIFIED) == []
    top, bottom, right = [(100, 50, 800, 120)], [(100, 1700, 800, 1800)], [(100, 400, 950, 480)]
    for box in (top, bottom, right):
        f = cz.check_boxes(box, SIZE, "p", zones=VERIFIED)
        assert codes(f) == ["CZ01"] and f[0]["severity"] == "warning" and "UI zone" in f[0]["message"]


def test_unknown_platform_is_reported_not_guessed():
    assert "unknown platform" in cz.check_boxes([], SIZE, "myspace", zones=VERIFIED)[0]["message"]


def test_declared_layout_must_match_the_actual_position():
    top_box = [(100, 220, 800, 300)]                                    # centre y = 0.13
    assert cz.check_boxes(top_box, SIZE, "p", "top_banner", zones=VERIFIED) == []
    assert "expects 0.5-0.9" in cz.check_boxes(top_box, SIZE, "p", "inframe_lower", zones=VERIFIED)[0]["message"]
    assert cz.check_boxes(top_box, SIZE, "p", "letterbox_band", zones=VERIFIED) == []        # no fixed band to contradict
    assert "unknown caption_layout" in cz.check_boxes(top_box, SIZE, "p", "diagonal", zones=VERIFIED)[0]["message"]


def test_cz02_declaration():
    z = {"layouts": VERIFIED["layouts"]}
    assert cz.check_declaration({}, has_captions=False, zones=z) == []
    assert codes(cz.check_declaration({}, True, z)) == ["CZ02"]
    assert codes(cz.check_declaration({"caption_layout": "diagonal"}, True, z)) == ["CZ02"]
    assert cz.check_declaration({"caption_layout": "top_banner"}, True, z) == []


def test_cz03_silent_readable_needs_a_cue_for_every_dialogue():
    rows = [{"cut": "C1", "dialogue": "D001;D002", "silent_readable": "true"}, {"cut": "C2", "dialogue": "D003", "silent_readable": ""}]
    f = cz.check_silent_readable(rows, {"D001"})
    assert codes(f) == ["CZ03"] and "D002" in f[0]["message"]
    assert cz.check_silent_readable(rows, {"D001", "D002"}) == []


def test_post_geometry_matches_the_preproduction_rule():
    from postproduction.caption_zones import HardZones, violating_boxes
    z = HardZones(top_pct=10, bottom_pct=20, right_pct=10)
    boxes = [(100, 400, 800, 480), (100, 50, 800, 120), (100, 1700, 800, 1800), (100, 400, 950, 480)]
    assert violating_boxes(boxes, 1000, 2000, z) == [1, 2, 3]


# ---------------------------------------------------------------- silence beats
def side(audio="native", **seg):
    return {"audio_path": audio, "shots": [{"cut": "S01-C01", "segments": [{"seg": "a", "dialogue": ["D001"], **seg}, {"seg": "b", "dialogue": ["D002"], "pause_before_s": 0.5, "pause_basis": "director"}]}]}


def test_clause_only_for_native_dialogue_with_a_declared_pause_and_without_internal_ids():
    c = silence.clause(side(pause_before_s=1.0, pause_basis="director"))
    assert c == "첫 번째 대사 전에 1초 동안 말없이 멈춘다. 두 번째 대사 전에 0.5초 동안 말없이 멈춘다." and "D001" not in c and "CHR" not in c
    assert silence.clause(side("separate", pause_before_s=1.0, pause_basis="director")) == ""
    assert silence.clause({"audio_path": "native", "shots": [{"segments": [{"dialogue": ["D001"]}]}]}) == ""
    assert silence.clause({"audio_path": "native", "shots": [{"segments": [{"dialogue": [], "pause_before_s": 2}]}]}) == ""


def test_segment_validation():
    assert silence.validate(side(pause_before_s=1.0, pause_basis="director")) == []
    assert "pause_basis" in " ".join(silence.validate(side(pause_before_s=1.0)))
    assert "[0, 5]" in " ".join(silence.validate(side(pause_before_s=9, pause_basis="director")))
    assert "pause_basis must be" in " ".join(silence.validate(side(pause_before_s=1, pause_basis="guess")))


def test_suggest_pause_reads_a_range_or_single_value_and_labels_it_a_suggestion():
    assert pb.suggest_pause("고백 직후 1.5~2초 침묵을 유지한다")["hi_s"] == 2.0
    s = pb.suggest_pause("반응 직전 반 박자 정적(미보정), 1초")
    assert s["lo_s"] == s["hi_s"] == 1.0 and "suggestion" in s["note"] and s["basis"] == "emotion_rule"
    assert pb.suggest_pause("침묵 없음") is None and pb.suggest_pause("") is None


def test_measure_and_sb01():
    sil = [[0.0, 0.4], [3.0, 4.2]]
    assert pb.measure_pre_pause(4.2, sil) == 1.2 and pb.measure_pre_pause(2.0, sil) == 0.0
    assert pb.check_segment(1.2, 4.2, sil) is None
    f = pb.check_segment(0.5, 4.2, sil)
    assert f["code"] == "SB01" and f["severity"] == "warning" and f["measured_s"] == 1.2
    assert pb.check_segment(1.0, None, sil)["severity"] == "info" and pb.check_segment(1.0, 4.2, None)["severity"] == "info"
    with pytest.raises(ValueError):
        pb.measure_pre_pause(-1, sil)


def test_compile_adds_the_silence_clause_only_for_native_and_not_when_off(monkeypatch):
    from cp2.prompt_compile import compile_for_model
    import provider_doc_sync as doc_sync
    _, profile = doc_sync.resolve_provider("generic")
    vpr = "\n".join(f"[B{i}]\n{'Hero' if i == 3 else 'text'}" for i in range(1, 9))
    base = {"gen": "GEN-01", "block_markers": {f"B{i}": f"[B{i}]" for i in range(1, 9)}, "duration_s": 2.0}
    out = lambda sd: compile_for_model(vpr, {**base, **sd}, model_profile=profile, target_model="generic")["compiled_prompt"]
    monkeypatch.delenv("CP2_DIRECTION", raising=False)
    plain = out({"audio_path": "native", "shots": [{"cut": "S01-C01", "t": [0, 2], "segments": [{"dialogue": ["D001"]}]}]})
    withp = out({"audio_path": "native", "shots": [{"cut": "S01-C01", "t": [0, 2], "segments": [{"dialogue": ["D001"], "pause_before_s": 1.0, "pause_basis": "director"}]}]})
    sep = out({"audio_path": "separate", "shots": [{"cut": "S01-C01", "t": [0, 2], "segments": [{"dialogue": ["D001"], "pause_before_s": 1.0, "pause_basis": "director"}]}]})
    assert "말없이 멈춘다" in withp and "말없이 멈춘다" not in plain and "말없이 멈춘다" not in sep
    monkeypatch.setenv("CP2_DIRECTION", "off")
    assert out({"audio_path": "native", "shots": [{"cut": "S01-C01", "t": [0, 2], "segments": [{"dialogue": ["D001"], "pause_before_s": 1.0, "pause_basis": "director"}]}]}) == plain


def test_zone_file_provenance_rules():
    assert cz.validate_zones(cz.load_zones()) == []
    bad = {"platforms": {"a": {"status": "verified", "source": "x", "verified_at": None, "confidence": "V", "hard": {"top_pct": 5, "bottom_pct": 5, "right_pct": 5}},
                         "b": {"status": "unverified", "source": "x", "verified_at": "2026-12-14", "confidence": "I", "hard": None},
                         "c": {"status": "maybe", "source": "x", "verified_at": None, "confidence": "I", "hard": {"top_pct": 500, "bottom_pct": 5, "right_pct": 5}},
                         "d": {}}}
    text = " ".join(cz.validate_zones(bad))
    assert "verified needs verified_at and an evidence_card" in text and "unverified value carries a verification date" in text and "status must be" in text and "percentages" in text and "d: missing source" in text


def test_post_geometry_honours_a_left_margin():
    from postproduction.caption_zones import HardZones, violating_boxes
    z = HardZones(top_pct=14, bottom_pct=35, right_pct=6, left_pct=6)
    assert violating_boxes([(100, 400, 900, 700), (30, 400, 900, 700), (100, 400, 970, 700)], 1000, 2000, z) == [1, 2]
    assert violating_boxes([(0, 400, 900, 700)], 1000, 2000, HardZones(14, 35, 6)) == []        # left_pct defaults to 0
