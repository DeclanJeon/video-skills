"""audio_seam_check: spectral discontinuity at cut seams and sustained narrowband drones (synthetic WAV fixtures)."""
from __future__ import annotations

import csv
import json
from pathlib import Path
import sys
import wave

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import audio_seam_check as asc  # noqa: E402

SR = 16000
RNG = np.random.default_rng(7)


def _write_wav(path: Path, samples: np.ndarray) -> None:
    pcm = (np.clip(samples, -1.0, 1.0) * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def _band_noise(dur_s: float, lo: float, hi: float, amp: float = 0.2) -> np.ndarray:
    n = int(SR * dur_s)
    spec = np.fft.rfft(RNG.standard_normal(n))
    freqs = np.fft.rfftfreq(n, 1 / SR)
    spec[(freqs < lo) | (freqs > hi)] = 0
    x = np.fft.irfft(spec, n)
    return amp * x / np.max(np.abs(x))


def _drone(dur_s: float, f: float = 110.0, amp: float = 0.3) -> np.ndarray:
    t = np.arange(int(SR * dur_s)) / SR
    return amp * np.sin(2 * np.pi * f * t) + _band_noise(dur_s, 800, 6000, 0.01)


def _speech_like(dur_s: float) -> np.ndarray:
    """Harmonic source with a gliding F0 (intonation), no stable narrow peak."""
    t = np.arange(int(SR * dur_s)) / SR
    f0 = 110 + 60 * (0.5 + 0.5 * np.sin(2 * np.pi * 0.9 * t))
    phase = 2 * np.pi * np.cumsum(f0) / SR
    x = sum(a * np.sin(k * phase) for k, a in ((1, 0.4), (2, 0.3), (3, 0.25), (4, 0.2), (5, 0.15)))
    return 0.5 * x / np.max(np.abs(x)) + _band_noise(dur_s, 800, 6000, 0.02)


def test_same_bed_across_seam_passes(tmp_path: Path) -> None:
    bed = _band_noise(6.0, 300, 3000)
    media = tmp_path / "same.wav"
    _write_wav(media, bed)
    result = asc.check_seams(media, [2.0, 4.0])
    assert result["verdict"] == "PASS"
    assert all(not seam["jump"] for seam in result["seams"])


def test_different_timbre_at_seam_warns_and_strict_fails(tmp_path: Path) -> None:
    media = tmp_path / "jump.wav"
    _write_wav(media, np.concatenate([_band_noise(3.0, 100, 600, 0.2), _band_noise(3.0, 3000, 7500, 0.2)]))
    result = asc.check_seams(media, [3.0])
    assert result["verdict"] == "WARN"
    assert result["seams"][0]["jump"] is True
    assert result["seams"][0]["band_distance"] >= asc.DEFAULT_BAND_DISTANCE_DB
    assert asc.main(["--media", str(media), "--cuts", "3.0"]) == 0
    assert asc.main(["--media", str(media), "--cuts", "3.0", "--strict"]) == 1


def test_planned_event_at_seam_is_excused(tmp_path: Path) -> None:
    media = tmp_path / "event.wav"
    _write_wav(media, np.concatenate([_band_noise(3.0, 100, 600, 0.2), _band_noise(3.0, 3000, 7500, 0.2)]))
    plain = asc.check_seams(media, [3.0])
    excused = asc.check_seams(media, [3.0], events_s=[3.1])
    assert plain["seams"][0]["jump"] is True
    assert excused["seams"][0]["jump"] is False and excused["seams"][0]["excused_by_planned_event"] is True
    assert excused["verdict"] == "PASS"
    far = asc.check_seams(media, [3.0], events_s=[1.0])
    assert far["seams"][0]["jump"] is True


def test_silent_side_is_not_judged(tmp_path: Path) -> None:
    media = tmp_path / "silent_side.wav"
    _write_wav(media, np.concatenate([_band_noise(2.0, 300, 3000, 0.2), np.zeros(SR * 2)]))
    result = asc.check_seams(media, [2.0])
    assert result["seams"][0]["judged"] is False
    assert result["verdict"] == "UNJUDGED"          # nothing could be judged: never a pass
    assert result["silence_edges"] == [2.0]         # a bed-to-silence cut is reported, not judged


def test_sustained_drone_is_flagged(tmp_path: Path) -> None:
    media = tmp_path / "drone.wav"
    _write_wav(media, _drone(6.0))
    result = asc.find_drones(media)
    assert result and abs(result[0]["freq_hz"] - 110.0) <= 4.0
    assert result[0]["duration_s"] >= 3.5


def test_gliding_voice_is_not_a_drone(tmp_path: Path) -> None:
    media = tmp_path / "voice.wav"
    _write_wav(media, _speech_like(6.0))
    assert asc.find_drones(media) == []


def test_short_stable_tone_is_not_a_drone(tmp_path: Path) -> None:
    """A 2 s stable low tone (heartbeat SFX, one sustained vowel) is shorter than the 3.5 s a drone needs."""
    media = tmp_path / "short.wav"
    _write_wav(media, np.concatenate([_band_noise(2.0, 800, 6000, 0.05), _drone(2.0), _band_noise(2.0, 800, 6000, 0.05)]))
    assert asc.find_drones(media) == []


def test_board_boundaries_and_json_cli(tmp_path: Path, capsys) -> None:
    media = tmp_path / "m.wav"
    _write_wav(media, np.concatenate([_band_noise(2.0, 100, 600), _band_noise(2.0, 3000, 7500)]))
    board = tmp_path / "index.csv"
    with board.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["cut", "t_start", "t_end", "cut_audio_path"])
        w.writeheader()
        w.writerow({"cut": "S01-C01", "t_start": "0", "t_end": "2.0", "cut_audio_path": "native"})
        w.writerow({"cut": "S01-C02", "t_start": "2.0", "t_end": "4.0", "cut_audio_path": "native"})
    assert asc.main(["--media", str(media), "--board", str(board), "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["verdict"] == "WARN" and out["seams"][0]["t_s"] == 2.0


def test_missing_media_is_input_error(tmp_path: Path) -> None:
    assert asc.main(["--media", str(tmp_path / "nope.wav"), "--cuts", "1.0"]) == 2


def _share(x: np.ndarray, band=(60.0, 400.0)) -> float:
    freqs, spec = asc._power(x[:SR])
    sel = (freqs >= band[0]) & (freqs <= band[1])
    peak = freqs[sel][int(np.argmax(spec[sel]))]
    return float(spec[np.abs(freqs - peak) <= asc.DRONE_PEAK_HALF_WIDTH_HZ].sum() / spec.sum())


def _weak_drone(dur_s: float) -> np.ndarray:
    # a drone buried in full-band noise, like the measured ones (peak share 0.08-0.24, not ~1.0)
    t = np.arange(int(SR * dur_s)) / SR
    return 0.06 * np.sin(2 * np.pi * 112 * t) + _band_noise(dur_s, 20, 7900, 0.5)


def test_weak_realistic_drone_is_flagged_and_the_threshold_matters(tmp_path: Path) -> None:
    media = tmp_path / "weak.wav"
    x = _weak_drone(6.0)
    assert 0.08 <= _share(x) <= 0.5      # the fixture really sits in the measured range
    _write_wav(media, x)
    assert asc.find_drones(media)        # flagged at the default threshold
    assert asc.find_drones(media, min_share=0.9) == []   # a much higher threshold would miss it


def test_wobbling_f0_with_high_share_is_not_a_drone(tmp_path: Path) -> None:
    t = np.arange(int(SR * 6.0)) / SR
    f0 = 120 + 14 * np.sin(2 * np.pi * 0.8 * t)          # intonation: +-14 Hz around 120 Hz
    phase = 2 * np.pi * np.cumsum(f0) / SR
    x = 0.5 * np.sin(phase) + 0.3 * np.sin(2 * phase) + _band_noise(6.0, 800, 6000, 0.02)
    assert _share(x) >= 0.08                              # strong narrow energy in each window ...
    media = tmp_path / "wobble.wav"
    _write_wav(media, x)
    assert asc.find_drones(media) == []                   # ... but the +-8 Hz continuity condition rejects it


def test_level_step_alone_is_a_jump(tmp_path: Path) -> None:
    bed = _band_noise(3.0, 300, 3000, 0.05)
    media = tmp_path / "step.wav"
    _write_wav(media, np.concatenate([bed, bed * 4.0]))   # same timbre, +12 dB
    seam = asc.check_seams(media, [3.0])["seams"][0]
    assert seam["jump"] is True and seam["band_distance"] < asc.DEFAULT_BAND_DISTANCE_DB and seam["level_step"] >= 6.0


def test_strict_fails_on_a_drone_only_warn(tmp_path: Path) -> None:
    media = tmp_path / "drone_only.wav"
    _write_wav(media, _drone(6.0))
    assert asc.main(["--media", str(media)]) == 0
    assert asc.main(["--media", str(media), "--strict"]) == 1


def test_placement_with_nested_spans_excuses_the_seam(tmp_path: Path, capsys) -> None:
    media = tmp_path / "ev.wav"
    _write_wav(media, np.concatenate([_band_noise(3.0, 100, 600, 0.2), _band_noise(3.0, 3000, 7500, 0.2)]))
    placement = tmp_path / "cue-placement.json"
    placement.write_text(json.dumps({"SFX-04": {"placed_at": [[1.0, 2.0], [3.0, 3.5]]}, "SFX-01": "not-a-dict"}), encoding="utf-8")
    assert asc.main(["--media", str(media), "--cuts", "3.0", "--placement", str(placement), "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["verdict"] == "PASS" and out["seams"][0]["excused_by_planned_event"] is True


def test_bad_inputs_are_exit_2_not_tracebacks(tmp_path: Path) -> None:
    media = tmp_path / "ok.wav"
    _write_wav(media, _band_noise(2.0, 300, 3000))
    bad = tmp_path / "bad.json"
    bad.write_text("[1, 2]", encoding="utf-8")
    assert asc.main(["--media", str(media), "--cuts", "1.0", "--placement", str(bad)]) == 2
    empty = tmp_path / "empty.wav"
    empty.write_bytes(b"")
    assert asc.main(["--media", str(empty), "--cuts", "1.0"]) == 2


def test_missing_ffmpeg_is_unverified_exit_3(tmp_path: Path, monkeypatch) -> None:
    import check_voice_consistency as cvc
    monkeypatch.setattr(cvc.shutil, "which", lambda _name: None)
    media = tmp_path / "x.mp4"
    media.write_bytes(b"not a real mp4")
    assert asc.main(["--media", str(media), "--cuts", "1.0"]) == 3


def test_boundary_past_the_media_end_warns_instead_of_passing(tmp_path: Path, capsys) -> None:
    """A cut 26 s past the end of a 4 s mix means the board and the media do not match.
    Dropping it silently let the run report PASS (found in review of the 2026-12-06 commit)."""
    media = tmp_path / "short.wav"
    _write_wav(media, _band_noise(4.0, 300, 3000))
    result = asc.check_seams(media, [1.0, 30.0])
    assert result["verdict"] == "WARN"
    assert result["out_of_range_s"] == [30.0]
    assert result["judged"] == 1  # the in-range seam is still judged
    assert asc.main(["--media", str(media), "--cuts", "1.0,30.0"]) == 0
    assert "out of range" in capsys.readouterr().out


def test_last_cut_near_the_end_is_unjudged_not_out_of_range(tmp_path: Path) -> None:
    media = tmp_path / "ends.wav"
    _write_wav(media, _band_noise(4.0, 300, 3000))
    result = asc.check_seams(media, [3.9])
    assert result["out_of_range_s"] == []
    assert result["verdict"] == "UNJUDGED"
    assert result["unjudged_boundaries"][0]["reason"] == "no_right_side"
