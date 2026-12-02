"""Unit tests for check_voice_consistency.py using synthetic WAV fixtures."""
from __future__ import annotations

import csv
from pathlib import Path
import sys
import wave

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import check_voice_consistency as cvc  # noqa: E402


def _write_wav(path: Path, samples: np.ndarray, sr: int = 16000) -> None:
    clipped = np.clip(samples, -1.0, 1.0)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def _harmonic_voice(f0: float, dur_s: float = 1.0, sr: int = 16000) -> np.ndarray:
    t = np.linspace(0.0, dur_s, int(sr * dur_s), endpoint=False)
    return 0.4 * np.sin(2 * np.pi * f0 * t) + 0.2 * np.sin(2 * np.pi * 2 * f0 * t) + 0.1 * np.sin(2 * np.pi * 3 * f0 * t)


def test_f0_drift_pass_and_fail(tmp_path: Path) -> None:
    a1 = tmp_path / "a1.wav"
    a2 = tmp_path / "a2.wav"
    b2 = tmp_path / "b2.wav"
    _write_wav(a1, _harmonic_voice(140.0))
    _write_wav(a2, _harmonic_voice(148.0))
    _write_wav(b2, _harmonic_voice(250.0))

    pass_manifest = {"speakers": {"CHR-02": {"expected_band_hz": [100, 170], "takes": [{"take_path": str(a1)}, {"take_path": str(a2)}]}}}
    assert cvc.check_voice_manifest(pass_manifest)["verdict"] == "PASS"

    fail_manifest = {"speakers": {"CHR-02": {"expected_band_hz": [100, 170], "takes": [{"take_path": str(a1)}, {"take_path": str(b2)}]}}}
    res = cvc.check_voice_manifest(fail_manifest)
    assert res["verdict"] == "FAIL"
    assert any(d["defect"] == "voice_drift" for d in res["defects"])


def test_auto_manifest_from_board_skips_multispeaker(tmp_path: Path) -> None:
    takes = tmp_path / "07_takes/native"
    takes.mkdir(parents=True)
    _write_wav(takes / "TAK-N01.wav", _harmonic_voice(140.0))
    _write_wav(takes / "TAK-N02.wav", _harmonic_voice(144.0))
    _write_wav(takes / "TAK-N03.wav", _harmonic_voice(240.0))

    board = tmp_path / "index.csv"
    with board.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["cut", "dialogue", "speakers_onscreen", "speakers_offscreen", "adopted_take"])
        writer.writeheader()
        writer.writerow({"cut": "S01-C01", "dialogue": "D001", "speakers_onscreen": "CHR-02@v1", "speakers_offscreen": "none", "adopted_take": "TAK-N01@v1"})
        writer.writerow({"cut": "S01-C02", "dialogue": "D002", "speakers_onscreen": "CHR-02@v1", "speakers_offscreen": "none", "adopted_take": "TAK-N02@v1"})
        writer.writerow({"cut": "S01-C03", "dialogue": "D003;D004", "speakers_onscreen": "CHR-02@v1;CHR-04@v1", "speakers_offscreen": "none", "adopted_take": "TAK-N03@v1"})

    manifest = cvc.build_manifest_from_board(board, tmp_path / "07_takes")
    assert manifest["skipped_multi_speaker_cuts"] == ["S01-C03"]
    res = cvc.check_voice_manifest(manifest, default_max_drift_hz=25.0)
    assert res["verdict"] == "PASS"


def test_cut_seam_continuity_catches_dip(tmp_path: Path) -> None:
    sr = 16000
    rng = np.random.default_rng(42)
    bed = rng.normal(0.0, 0.08, sr * 4)
    smooth_wav = tmp_path / "smooth.wav"
    _write_wav(smooth_wav, bed)
    assert cvc.check_cut_seam_continuity(smooth_wav, [1.0, 2.0, 3.0])["verdict"] == "PASS"

    dipped = bed.copy()
    dipped[int(1.97 * sr):int(2.03 * sr)] *= 0.02
    dipped_wav = tmp_path / "dipped.wav"
    _write_wav(dipped_wav, dipped)
    res = cvc.check_cut_seam_continuity(dipped_wav, [1.0, 2.0, 3.0])
    assert res["verdict"] == "FAIL"
    assert res["dip_count"] == 1


def test_no_bare_sine_ost_and_subbass_chord(tmp_path: Path) -> None:
    sr = 16000
    t = np.linspace(0.0, 3.0, sr * 3, endpoint=False)
    sine = 0.5 * np.sin(2 * np.pi * 65.0 * t)
    sine_wav = tmp_path / "sine.wav"
    _write_wav(sine_wav, sine)
    res_bad = cvc.check_ost_spectral_richness(sine_wav)
    assert res_bad["verdict"] == "FAIL"
    assert res_bad["defects"][0]["defect"] == "bare_sine_ost"

    # 5-sine sub-bass chord (<120Hz) must also fail
    chord5 = sum(0.15 * np.sin(2 * np.pi * f * t) for f in (45.0, 58.0, 72.0, 88.0, 102.0))
    chord_wav = tmp_path / "chord5.wav"
    _write_wav(chord_wav, chord5)
    assert cvc.check_ost_spectral_richness(chord_wav)["verdict"] == "FAIL"

    rng = np.random.default_rng(7)
    rich = sum((0.12 / k) * np.sin(2 * np.pi * (110.0 * k) * t) for k in range(1, 12)) + rng.normal(0.0, 0.08, len(t))
    rich_wav = tmp_path / "rich.wav"
    _write_wav(rich_wav, rich)
    assert cvc.check_ost_spectral_richness(rich_wav)["verdict"] == "PASS"
