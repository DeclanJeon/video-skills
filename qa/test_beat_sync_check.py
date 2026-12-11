"""DES-51: beat_sync_check measures real deviation instead of trusting declared intent."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "beat_sync_check.py"

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg absent")


def _write_wav(path: Path, samples: np.ndarray, sr: int = 22050) -> None:
    pcm = np.clip(samples, -1.0, 1.0)
    pcm16 = (pcm * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm16.tobytes())


def _click_track(sr: int, bpm: float, offset_s: float, duration_s: float = 12.0) -> np.ndarray:
    """Percussive clicks exactly on the grid plus quiet noise floor."""
    rng = np.random.default_rng(7)
    samples = rng.normal(0.0, 0.005, int(sr * duration_s)).astype(np.float32)
    beat_len = 60.0 / bpm
    t = offset_s
    click_len = int(sr * 0.05)
    click_t = np.arange(click_len) / sr
    click = (np.sin(2 * np.pi * 1000 * click_t) * np.exp(-click_t * 90)).astype(np.float32)
    while t < duration_s - 0.1:
        start = int(t * sr)
        if start + click_len < samples.size:
            samples[start:start + click_len] += click * 0.9
        t += beat_len
    return samples


def _run(music: Path, cuts: list[float], extra: list[str] | None = None) -> tuple[int, dict | None, str]:
    cuts_path = music.parent / "cuts.json"
    cuts_path.write_text(json.dumps(cuts), encoding="utf-8")
    cmd = [sys.executable, str(SCRIPT), "--music", str(music), "--cuts", str(cuts_path), "--json", *(extra or [])]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    try:
        report = json.loads(proc.stdout)
    except json.JSONDecodeError:
        report = None
    return proc.returncode, report, proc.stderr + proc.stdout


@needs_ffmpeg
def test_on_grid_cuts_pass_with_measured_grid(tmp_path: Path) -> None:
    sr, bpm, offset = 22050, 120.0, 0.13
    wav = tmp_path / "music.wav"
    _write_wav(wav, _click_track(sr, bpm, offset), sr)
    cuts = [offset + n * 0.5 for n in (2, 3, 5, 8, 13)]  # exactly on the 120bpm grid
    code, report, raw = _run(wav, cuts)
    assert code == 0, raw
    assert report is not None and report["ok"] is True
    assert report["on_grid_ratio"] == 1.0
    assert abs(report["bpm"] - bpm) < 2.0
    assert report["grid_source"] == "measured"
    assert report["estimated"] is not None and report["estimated"]["confidence"] >= 0.5


@needs_ffmpeg
def test_half_beat_shifted_cuts_fail(tmp_path: Path) -> None:
    sr, bpm, offset = 22050, 120.0, 0.13
    wav = tmp_path / "music.wav"
    _write_wav(wav, _click_track(sr, bpm, offset), sr)
    cuts = [offset + 0.25 + n * 0.5 for n in (2, 3, 5, 8, 13)]  # half a beat off — maximally wrong
    code, report, raw = _run(wav, cuts, ["--bpm", str(bpm), "--offset-s", str(offset)])
    assert code == 1, raw
    assert report is not None and report["ok"] is False
    assert report["on_grid_ratio"] == 0.0
    assert all(abs(r["deviation_ms"]) > 200 for r in report["cuts"])
    assert report["grid_source"] == "human_confirmed"


@needs_ffmpeg
def test_low_confidence_music_stops_instead_of_guessing(tmp_path: Path) -> None:
    rng = np.random.default_rng(3)
    wav = tmp_path / "pad.wav"
    noise = rng.normal(0.0, 0.02, 22050 * 10).astype(np.float32)  # no periodic onsets at all
    _write_wav(wav, noise)
    code, report, raw = _run(wav, [1.0, 2.0, 3.0])
    assert code == 2, raw
    assert report is not None and report["reason"] == "low_confidence"


@needs_ffmpeg
def test_consecutive_off_grid_limit(tmp_path: Path) -> None:
    sr, bpm, offset = 22050, 120.0, 0.13
    wav = tmp_path / "music.wav"
    _write_wav(wav, _click_track(sr, bpm, offset), sr)
    # mostly on-grid but 3 consecutive off-grid cuts in the middle
    grid = [offset + n * 0.5 for n in range(2, 16)]
    cuts = grid[:4] + [g + 0.2 for g in grid[4:7]] + grid[7:]
    code, report, raw = _run(wav, cuts, ["--bpm", str(bpm), "--offset-s", str(offset),
                                         "--min-on-grid", "0.5"])
    assert code == 1, raw
    assert report is not None
    assert report["max_consecutive_off_grid"] == 3
    assert any("consecutive" in f for f in report["failures"])


def test_rejects_unusable_inputs(tmp_path: Path) -> None:
    wav = tmp_path / "music.wav"
    wav.write_bytes(b"not audio")
    code, _, raw = _run(wav, [])
    assert code == 3  # empty cuts is a usage error, reported before decoding
    assert "empty" in raw
    cuts_path = tmp_path / "cuts.json"
    cuts_path.write_text(json.dumps([2.0, 1.0]), encoding="utf-8")
    proc = subprocess.run([sys.executable, str(SCRIPT), "--music", str(wav), "--cuts", str(cuts_path)],
                          capture_output=True, text=True, timeout=30)
    assert proc.returncode == 3 and "ascending" in proc.stderr
    proc = subprocess.run([sys.executable, str(SCRIPT), "--music", str(tmp_path / "missing.wav"), "--cuts", str(cuts_path)],
                          capture_output=True, text=True, timeout=30)
    assert proc.returncode == 3 and "not found" in proc.stderr
