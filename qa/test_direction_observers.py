"""DES-61 D4: observers measure planted ground truth, fail into `unmeasured`, and never touch the take."""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(_ROOT / "scripts"), str(_ROOT / "qa")]

import direction_observe as do  # noqa: E402
import direction_synth as ds  # noqa: E402
from observers import color, crowd, expression, light, roomtone, sound  # noqa: E402

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg absent")


def one(result, metric):
    return do.flatten(result)[metric]


# ---------------------------------------------------------------- failure contract (D4-1)
def test_registry_names_and_unknown_observer():
    assert set(do.OBSERVERS) == {"light", "color", "sound", "roomtone", "expression", "crowd"}
    with pytest.raises(ValueError, match="unknown observer"):
        do.observe(Path("x.mp4"), ["nope"])


def test_missing_file_is_unmeasured_for_every_metric_with_a_reason(tmp_path):
    res = do.observe(tmp_path / "gone.mp4")
    flat = do.flatten(res)
    assert flat and all(o["value"] is None and o["status"] == "unmeasured" and "file not found" in o["reason"] for o in flat.values())
    assert set(do.unmeasured_metrics(res)) == set(flat)


def test_an_observer_that_raises_becomes_unmeasured_and_the_others_still_run(tmp_path, monkeypatch):
    video = ds.write_video(tmp_path / "v.mp4", ds.gradient("left"))
    monkeypatch.setattr(light, "run", lambda v, c: (_ for _ in ()).throw(RuntimeError("boom")))
    res = do.observe(video, ["light", "color"])
    assert all(o["value"] is None and "RuntimeError: boom" in o["reason"] for o in res["observers"]["light"])
    assert one(res, "temp_rb")["value"] is not None


def test_a_video_without_audio_leaves_sound_unmeasured(tmp_path):
    video = ds.write_video(tmp_path / "silent.mp4", ds.gradient("front"))
    res = do.observe(video, ["sound", "roomtone"], {"cut_times": [1.0]})
    for m in ("arousal_proxy", "brightness_proxy"):
        assert one(res, m)["status"] == "unmeasured"
    assert one(res, "roomtone_distance")["status"] == "unmeasured"


def test_without_ffmpeg_on_the_path_audio_metrics_are_unmeasured_not_a_crash(tmp_path, monkeypatch):
    video = ds.write_video(tmp_path / "a.mp4", ds.gradient("front"), audio=ds.tone(220, 2, 0.3))
    monkeypatch.setenv("PATH", "/nonexistent")
    res = do.observe(video, ["sound"])
    assert "ffmpeg not on PATH" in one(res, "arousal_proxy")["reason"]


def test_observation_never_modifies_the_take(tmp_path):
    video = ds.write_video(tmp_path / "v.mp4", ds.gradient("left"), audio=ds.tone(220, 2, 0.3))
    before = hashlib.sha256(video.read_bytes()).hexdigest()
    do.observe(video, None, {"cut_times": [1.0]})
    assert hashlib.sha256(video.read_bytes()).hexdigest() == before and sorted(p.name for p in tmp_path.iterdir()) == ["v.mp4"]


# ---------------------------------------------------------------- light (D4-2)
@pytest.mark.parametrize("side", ["left", "right", "front"])
def test_key_side_recovers_the_planted_gradient(tmp_path, side):
    res = do.observe(ds.write_video(tmp_path / f"{side}.mp4", ds.gradient(side)), ["light"])
    o = one(res, "key_side")
    assert o["value"] == side and o["confidence_of_measure"] == "low" and "proxy" in o["method"]


def test_contrast_and_backlight_estimates_follow_the_construction(tmp_path):
    flat = do.observe(ds.write_video(tmp_path / "flat.mp4", ds.gradient("front", 120, 130)), ["light"])
    steep = do.observe(ds.write_video(tmp_path / "steep.mp4", ds.gradient("left", 5, 250)), ["light"])
    assert one(steep, "contrast_ratio_est")["value"] > one(flat, "contrast_ratio_est")["value"] * 3
    frame = np.full((ds.H, ds.W, 3), 200, np.uint8)
    frame[ds.H // 3: 2 * ds.H // 3, ds.W // 3: 2 * ds.W // 3] = 20            # dark subject in a bright surround
    assert one(do.observe(ds.write_video(tmp_path / "bl.mp4", frame), ["light"]), "backlight_est")["value"] is True
    assert one(do.observe(ds.write_video(tmp_path / "nb.mp4", ds.gradient("front")), ["light"]), "backlight_est")["value"] is False


# ---------------------------------------------------------------- colour (D4-3)
def test_relative_temperature_signs_and_the_kelvin_figure_is_an_estimate(tmp_path):
    warm = do.observe(ds.write_video(tmp_path / "w.mp4", ds.tinted((200, 140, 90))), ["color"])
    cool = do.observe(ds.write_video(tmp_path / "c.mp4", ds.tinted((90, 140, 200))), ["color"])
    assert color.compare_adjacent(do.flatten(warm) and warm["observers"]["color"], cool["observers"]["color"])["step"] == "cooler"
    assert color.compare_adjacent(cool["observers"]["color"], warm["observers"]["color"])["step"] == "warmer"
    assert color.compare_adjacent(warm["observers"]["color"], warm["observers"]["color"])["step"] == "same"
    assert one(warm, "temp_K_est")["value"] < one(cool, "temp_K_est")["value"] and one(warm, "temp_K_est")["kind"] == "estimate"
    assert color.compare_adjacent([{"metric": "temp_rb", "value": None}], warm["observers"]["color"])["step"] is None


def test_temp_rb_uses_the_same_definition_as_color_grade_measure(tmp_path):
    import cv2
    import color_grade
    frame = ds.tinted((180, 120, 60))
    png = tmp_path / "f.png"
    cv2.imwrite(str(png), frame)
    assert color.measure_frame(frame)["temp_rb"] == pytest.approx(color_grade.measure_img(png)["temp"], abs=0.2)


def test_mccamy_matches_known_illuminants():
    assert color.cct_mccamy(255, 255, 255) == pytest.approx(6500, abs=150)          # sRGB white is D65
    assert color.cct_mccamy(0, 0, 0) is None


# ---------------------------------------------------------------- sound (D4-4)
def test_arousal_proxy_orders_calm_below_busy(tmp_path):
    calm = ds.write_video(tmp_path / "calm.mp4", ds.gradient("front"), 4, ds.tone(220, 4, 0.02))
    busy = ds.write_video(tmp_path / "busy.mp4", ds.gradient("front"), 4, ds.clicks(4, 5, 0.6))
    a = one(do.observe(calm, ["sound"]), "arousal_proxy")["value"]
    b = one(do.observe(busy, ["sound"]), "arousal_proxy")["value"]
    assert b > a + 0.2


def test_brightness_proxy_follows_the_spectral_centroid(tmp_path):
    low = ds.write_video(tmp_path / "low.mp4", ds.gradient("front"), 3, ds.tone(200, 3, 0.3))
    high = ds.write_video(tmp_path / "high.mp4", ds.gradient("front"), 3, ds.tone(3000, 3, 0.3))
    assert one(do.observe(high, ["sound"]), "brightness_proxy")["value"] > one(do.observe(low, ["sound"]), "brightness_proxy")["value"] + 0.2


def test_no_valence_is_ever_output_and_headroom_needs_real_stems(tmp_path):
    video = ds.write_video(tmp_path / "a.mp4", ds.gradient("front"), 3, ds.tone(220, 3, 0.3))
    res = do.observe(video, ["sound"])
    assert not any("valence" in k or "polarity" in k for k in do.flatten(res))
    hr = one(res, "dialogue_headroom_lu")
    assert hr["status"] == "unmeasured" and "real DX and MX stems" in hr["reason"]


def test_dialogue_headroom_is_measured_from_stems(tmp_path):
    dx = ds.write_wav(tmp_path / "dx.wav", ds.tone(220, 4, 0.4))
    mx = ds.write_wav(tmp_path / "mx.wav", ds.tone(330, 4, 0.1))
    video = ds.write_video(tmp_path / "a.mp4", ds.gradient("front"), 4, ds.tone(220, 4, 0.3))
    o = one(do.observe(video, ["sound"], {"dx": dx, "mx": mx}), "dialogue_headroom_lu")
    assert o["value"] == pytest.approx(12.0, abs=0.8) and o["confidence_of_measure"] == "high"


# ---------------------------------------------------------------- room tone (D4-5)
def test_same_room_tone_is_closer_than_a_different_one(tmp_path):
    same = np.concatenate([ds.noise(2, 0.05, 2000, seed=1), ds.noise(2, 0.05, 2000, seed=2)])
    diff = np.concatenate([ds.noise(2, 0.05, 1000, seed=1), ds.noise(2, 0.05, 6000, seed=2)])
    a = do.observe(ds.write_video(tmp_path / "same.mp4", ds.gradient("front"), 4, same), ["roomtone"], {"cut_times": [2.0]})
    b = do.observe(ds.write_video(tmp_path / "diff.mp4", ds.gradient("front"), 4, diff), ["roomtone"], {"cut_times": [2.0]})
    assert one(a, "roomtone_distance")["value"] < one(b, "roomtone_distance")["value"] / 2


def test_roomtone_without_cut_times_or_near_the_edges_is_unmeasured(tmp_path):
    video = ds.write_video(tmp_path / "a.mp4", ds.gradient("front"), 4, ds.noise(4, 0.05, seed=3))
    assert one(do.observe(video, ["roomtone"]), "roomtone_distance")["status"] == "unmeasured"
    edge = do.observe(video, ["roomtone"], {"cut_times": [0.05]})["observers"]["roomtone"][0]
    assert edge["status"] == "unmeasured" and edge["boundary_s"] == 0.05


# ---------------------------------------------------------------- expression / crowd (D4-6, D4-7)
def test_expression_is_unmeasured_without_a_backend_and_never_claims_accuracy(tmp_path):
    video = ds.write_video(tmp_path / "v.mp4", ds.gradient("front"))
    res = do.observe(video, ["expression", "crowd"])
    assert all(o["status"] == "unmeasured" for o in do.flatten(res).values())
    assert "plan D4-0" in one(res, "expression_polarity")["reason"]
    assert "No accuracy is claimed" in expression.__doc__


def test_expression_contract_with_a_fake_backend(tmp_path):
    video = ds.write_video(tmp_path / "v.mp4", ds.gradient("front"), 2)
    expression.BACKENDS["fake"] = lambda f: {"smile": 0.8, "brow_down": 0.1}
    try:
        res = do.observe(video, ["expression"])
        assert one(res, "expression_polarity")["value"] == pytest.approx(0.7, abs=0.01) and one(res, "expression_frozen")["value"] is True
        assert "no accuracy claim" in one(res, "expression_polarity")["method"]
        expression.BACKENDS["fake"] = lambda f: None
        res = do.observe(video, ["expression"])
        assert all(o["status"] == "unmeasured" and "face found in 0" in o["reason"] for o in do.flatten(res).values())
    finally:
        expression.BACKENDS.clear()


def test_crowd_counts_through_a_registered_counter_only(tmp_path):
    video = ds.write_video(tmp_path / "v.mp4", ds.gradient("front"), 2)
    assert one(do.observe(video, ["crowd"]), "person_count_curve")["status"] == "unmeasured"
    crowd.COUNTERS["fake"] = lambda f: 3
    try:
        assert set(one(do.observe(video, ["crowd"]), "person_count_curve")["value"]) == {3}
    finally:
        crowd.COUNTERS.clear()


# ---------------------------------------------------------------- CLI
def test_cli_writes_the_schema_and_nothing_else(tmp_path):
    video = ds.write_video(tmp_path / "v.mp4", ds.gradient("right"), audio=ds.tone(220, 2, 0.3))
    out = tmp_path / "obs.json"
    subprocess.run([sys.executable, str(_ROOT / "scripts/direction_observe.py"), "--video", str(video), "--observers", "light", "color", "--out", str(out)], check=True, capture_output=True)
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["schema"] == "take-observations-v1" and set(data["observers"]) == {"light", "color"}
    assert data["observers"]["light"][0]["metric"] == "key_side" and data["observers"]["light"][0]["value"] == "right"


# ---------------------------------------------------------------- E9-5: observations feed the lighting-technique signature check
def test_observations_feed_the_technique_signature_comparison(tmp_path):
    sys.path.insert(0, str(_ROOT / "video-preproduction-skills" / "scripts"))
    import lighting_technique_check as ltc
    video = ds.write_video(tmp_path / "front.mp4", ds.gradient("front"))
    measured = ltc.measured_from_observations(do.flatten(do.observe(video, ["light"])))
    assert measured["key_side"] == "front" and isinstance(measured["contrast_ratio"], float) and measured["backlight"] is False
    codes = [(f["code"], f["severity"]) for f in ltc.compare_signature(ltc.load_techniques()["LT-SPLIT"], measured)]
    assert ("LT05", "warning") in codes                                                 # a split light expects a side key; the take is frontal
    none = ltc.measured_from_observations(do.flatten(do.observe(tmp_path / "gone.mp4", ["light"])))
    assert none == {"key_side": None, "contrast_ratio": None, "backlight": None}
    assert [f["severity"] for f in ltc.compare_signature(ltc.load_techniques()["LT-SPLIT"], none)] == ["info"]     # only the never-measured face pattern note
