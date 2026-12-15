"""DES-62 E11: platform profiles (unverified-only), cover frame checks, GPR cover_frame, mix preset (ducking depth, DX peak)."""
import json
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
import pytest
import yaml

_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(_ROOT / "scripts"), str(_ROOT / "video-preproduction-skills" / "scripts")]

import cover_frame_check as cf  # noqa: E402
import genre_crosswalk as gc  # noqa: E402
import loudness_balance_check as lb  # noqa: E402

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg absent")
CFG = cf.load_profiles()


# ---------------------------------------------------------------- platform profiles
def test_every_profile_value_carries_provenance_and_only_cited_official_docs_are_verified():
    assert cf.validate_profiles(CFG) == []
    vals = [(plat, k, v) for plat, p in CFG["platforms"].items() for k, v in p.items()]
    official = [(plat, k) for plat, k, v in vals if v["status"] == "official_doc"]
    assert official == [("youtube_shorts", "max_length_s"), ("youtube_shorts", "cover_thumbnail_spec"), ("instagram_reels", "aspect"), ("instagram_reels", "max_length_s"), ("tiktok", "aspect")]
    assert all(v["verified_at"] and v["evidence_card"] and v["confidence"] == "V" for _, _, v in vals if v["status"] == "official_doc")
    assert all(v["verified_at"] is None and v["confidence"] == "I" for _, _, v in vals if v["status"] == "unverified")
    assert CFG["platforms"]["youtube_shorts"]["max_length_s"]["value"] == 180
    assert CFG["platforms"]["tiktok"]["max_length_s"]["status"] == "unverified" and CFG["platforms"]["instagram_reels"]["cover_policy"]["status"] == "unverified"
    assert set(CFG["platforms"]) == {"youtube_shorts", "instagram_reels", "tiktok"}


def test_profile_validation_rejects_unsupported_claims():
    bad = {"platforms": {"p": {"aspect": {"value": "9:16", "source": "x", "verified_at": None, "confidence": "V", "status": "official_doc"},
                               "grid_crop": {"value": None, "source": "x", "verified_at": "2026-12-14", "confidence": "I", "status": "unverified"},
                               "max_length_s": {"value": 1}}}}
    bad["platforms"]["p"]["aspect"]["evidence_card"] = "EV-PLATFORM-9999"
    errs = " ".join(cf.validate_profiles(bad))
    assert "EV-PLATFORM-9999 is missing or not citable" in errs
    assert "official_doc needs verified_at and an evidence_card" in errs and "unverified value carries a verification date" in errs and "missing source" in errs


# ---------------------------------------------------------------- cover frame
def frame(value, size=(200, 100)):
    return np.full((size[1], size[0], 3), value, np.uint8)


def codes(found):
    return sorted((f["code"], f["severity"]) for f in found)


def test_ff01_black_first_frame_and_a_normal_one():
    assert ("FF01", "warning") in codes(cf.check_frame(frame(3), cfg=CFG))
    assert not any(c == "FF01" for c, _ in codes(cf.check_frame(frame(120), cfg=CFG)))
    assert cf.mean_luma(frame(255)) == pytest.approx(255.0, abs=0.01)


def test_ff03_is_unmeasured_without_a_detector_and_warns_with_one():
    assert ("FF03", "info") in codes(cf.check_frame(frame(120), cfg=CFG))
    cf.FACE_DETECTORS["fake"] = lambda f: 0
    try:
        assert ("FF03", "warning") in codes(cf.check_frame(frame(120), cfg=CFG))
        cf.FACE_DETECTORS["fake"] = lambda f: 1
        assert not any(c == "FF03" for c, _ in codes(cf.check_frame(frame(120), cfg=CFG)))
    finally:
        cf.FACE_DETECTORS.clear()


def test_ff02_uses_the_caption_zone_rules_and_says_when_nothing_is_confirmed():
    out = cf.check_frame(frame(120), "youtube_shorts", boxes=[(0, 0, 200, 10)], cfg=CFG)
    ff02 = [f for f in out if f["code"] == "FF02"]
    assert ff02 and all(f["severity"] == "info" for f in ff02) and any("not confirmed" in f["message"] for f in ff02)     # zones are unverified: no violation
    assert not [f for f in cf.check_frame(frame(120), cfg=CFG) if f["code"] == "FF02"]


def test_ff02_flags_a_verified_zone_violation(monkeypatch):
    import caption_zone_check as cz
    verified = {"platforms": {"p": {"hard": {"top_pct": 10, "bottom_pct": 20, "right_pct": 10}, "status": "verified"}}, "layouts": {}}
    monkeypatch.setattr(cz, "load_zones", lambda path=cz.ZONES: verified)
    out = cf.check_frame(frame(120), "p", boxes=[(0, 0, 100, 5)], cfg={"platforms": {"p": {}}})
    assert any(f["code"] == "FF02" and f["severity"] == "warning" for f in out)


ROWS = [{"cut": "S01-C01", "t_start": "0", "t_end": "2"}, {"cut": "S01-C02", "t_start": "2", "t_end": "5"}]


def test_ff04_cover_must_be_the_hook_cut():
    assert cf.check_hook_cut(ROWS, None) == []
    assert cf.check_hook_cut(ROWS, {"mode": "first_frame"}) == []
    f = cf.check_hook_cut(ROWS, {"mode": "picked_frame", "t_s": 3.0})
    assert f[0]["code"] == "FF04" and "S01-C02" in f[0]["message"] and "S01-C01" in f[0]["message"]
    assert cf.check_hook_cut(ROWS, {"mode": "picked_frame", "t_s": 3.0}, hook_first_cut="S01-C02") == []
    assert "outside every cut" in cf.check_hook_cut(ROWS, {"mode": "picked_frame", "t_s": 99})[0]["message"]


def test_cover_frame_schema():
    assert cf.validate_cover_frame({"mode": "first_frame"}) == [] and cf.validate_cover_frame({"mode": "picked_frame", "t_s": 1.2}) == []
    assert cf.validate_cover_frame({"mode": "x"}) and cf.validate_cover_frame({"mode": "picked_frame"}) and cf.validate_cover_frame({"mode": "first_frame", "t_s": -1})


# ---------------------------------------------------------------- GPR / crosswalk
def test_cover_frame_reaches_genre_context_only_when_the_gpr_declares_it():
    base = gc.resolve_genre_context({"axes": {"genre": {"values": ["drama"]}}})
    assert "cover_frame" not in base                                                                   # legacy output unchanged
    with_cover = gc.resolve_genre_context({"axes": {"genre": {"values": ["drama"]}}, "delivery": {"cover_frame": {"mode": "picked_frame", "t_s": 1.5, "junk": 1}}})
    assert with_cover["cover_frame"] == {"mode": "picked_frame", "t_s": 1.5}
    assert {k: v for k, v in with_cover.items() if k != "cover_frame"} == base
    assert "cover_frame" not in gc.resolve_genre_context({"delivery": {"cover_frame": {"mode": "bogus"}}})
    assert "cover_frame" not in gc.resolve_genre_context({"delivery": "x"})


# ---------------------------------------------------------------- mix preset
SR = 16000


def write_wav(path, samples):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(samples, -1, 1) * 32767).astype(np.int16).tobytes())


def stems(tmp_path, duck_db, dx_amp=0.25, secs=8):
    t = np.arange(SR * secs) / SR
    speaking = ((t % 2.0) < 1.0)                                         # 1 s of speech, 1 s of gap, repeating
    dx = np.where(speaking, dx_amp * np.sin(2 * np.pi * 220 * t), 0.0)
    mx_amp = np.where(speaking, 0.2 * 10 ** (-duck_db / 20), 0.2)
    mx = mx_amp * np.sin(2 * np.pi * 330 * t)
    write_wav(tmp_path / "dx.wav", dx)
    write_wav(tmp_path / "mx.wav", mx)
    return tmp_path / "dx.wav", tmp_path / "mx.wav"


@needs_ffmpeg
@pytest.mark.parametrize("duck", [3.0, 8.0, 12.0])
def test_ducking_depth_recovers_the_planted_depth(tmp_path, duck):
    dx, mx = stems(tmp_path, duck)
    assert lb.ducking_depth(dx, mx)["depth_db"] == pytest.approx(duck, abs=0.7)


@needs_ffmpeg
def test_ducking_depth_is_unmeasured_not_invented_when_the_music_never_gets_a_free_slot(tmp_path):
    t = np.arange(SR * 4) / SR
    write_wav(tmp_path / "dx.wav", 0.25 * np.sin(2 * np.pi * 220 * t))               # dialogue all the time
    write_wav(tmp_path / "mx.wav", 0.1 * np.sin(2 * np.pi * 330 * t))
    out = lb.ducking_depth(tmp_path / "dx.wav", tmp_path / "mx.wav")
    assert out["depth_db"] is None and ("holds more than dialogue" in out["reason"] or "too few frames" in out["reason"])


PRESET = lb.load_preset("shorts_dialogue_forward")


def test_preset_file_keeps_the_ambiguity_note_and_hypothesis_labels():
    assert PRESET["dx_peak_dbfs"]["confidence"] == "I" and PRESET["duck_depth_db"]["confidence"] == "I" and "ambiguous" in Path(lb.PRESETS).read_text(encoding="utf-8")
    assert PRESET["needs"] == ["dx_stem", "mx_stem"]
    with pytest.raises(SystemExit):
        lb.load_preset("nope")


def test_mx_findings():
    f = lb.preset_findings(PRESET, -12.0, {"depth_db": 7.0})
    assert f == []
    assert [x["code"] for x in lb.preset_findings(PRESET, -12.0, {"depth_db": 3.0})] == ["MX02"]
    assert [x["code"] for x in lb.preset_findings(PRESET, -3.0, {"depth_db": 7.0})] == ["MX03"]
    assert [x["code"] for x in lb.preset_findings(PRESET, -12.0, None)] == ["MX01"]
    assert [x["code"] for x in lb.preset_findings(PRESET, -12.0, {"depth_db": None, "reason": "x"})] == ["MX01"]
    assert lb.preset_findings(PRESET, None, {"depth_db": 7.0})[0]["severity"] == "info"


@needs_ffmpeg
def test_cli_without_a_preset_is_unchanged_and_with_one_adds_findings(tmp_path):
    dx, mx = stems(tmp_path, 3.0)
    run = lambda *extra: subprocess.run([sys.executable, str(_ROOT / "scripts/loudness_balance_check.py"), "--dx", str(dx), "--mx", str(mx), "--json", *extra], capture_output=True, text=True, timeout=120)
    plain = json.loads(run().stdout)
    assert "preset" not in plain
    withp = json.loads(run("--preset", "shorts_dialogue_forward").stdout)
    assert {k: v for k, v in withp.items() if k != "preset"} == plain                                    # the base report is identical
    assert any(f["code"] == "MX02" for f in withp["preset"]["findings"]) and withp["preset"]["ducking"]["depth_db"] == pytest.approx(3.0, abs=0.7)
    only_dx = json.loads(subprocess.run([sys.executable, str(_ROOT / "scripts/loudness_balance_check.py"), "--dx", str(dx), "--json", "--preset", "shorts_dialogue_forward"], capture_output=True, text=True, timeout=120).stdout)
    assert only_dx["preset"]["ducking"] is None and only_dx["preset"]["findings"][0]["code"] == "MX01"


def test_no_stem_splitting_code_exists_in_the_checker():
    src = (_ROOT / "scripts/loudness_balance_check.py").read_text(encoding="utf-8").lower()
    assert not any(w in src for w in ("demucs", "spleeter", "separate_stems", "source_separation"))


@needs_ffmpeg
def test_a_dx_stem_that_is_always_active_is_unmeasured_not_a_nonsense_depth(tmp_path):
    t = np.arange(SR * 6) / SR
    write_wav(tmp_path / "dx.wav", 0.2 * np.sin(2 * np.pi * 220 * t) + 0.01 * np.sin(2 * np.pi * 50 * t))      # dialogue + constant bed: active everywhere
    write_wav(tmp_path / "mx.wav", np.where((t % 2) < 1, 0.05, 0.2) * np.sin(2 * np.pi * 330 * t))
    out = lb.ducking_depth(tmp_path / "dx.wav", tmp_path / "mx.wav")
    assert out["depth_db"] is None and "holds more than dialogue" in out["reason"]
