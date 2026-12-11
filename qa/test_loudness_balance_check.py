"""DES-52: stem balance is measured, not assumed — music burying dialogue fails the check."""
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
SCRIPT = ROOT / "scripts" / "loudness_balance_check.py"

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg absent")

SR = 48000


def _write_tone(path: Path, amplitude: float, freq: float = 440.0, duration_s: float = 8.0) -> None:
    t = np.arange(int(SR * duration_s)) / SR
    samples = amplitude * np.sin(2 * np.pi * freq * t)
    pcm16 = (np.clip(samples, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm16.tobytes())


def _run(dx: Path, extra: list[str]) -> tuple[int, dict | None, str]:
    proc = subprocess.run([sys.executable, str(SCRIPT), "--dx", str(dx), "--json", *extra],
                          capture_output=True, text=True, timeout=120)
    try:
        report = json.loads(proc.stdout)
    except json.JSONDecodeError:
        report = None
    return proc.returncode, report, proc.stderr + proc.stdout


@needs_ffmpeg
def test_balanced_stems_pass_and_headroom_matches_gain_difference(tmp_path: Path) -> None:
    dx = tmp_path / "dx.wav"
    mx = tmp_path / "mx.wav"
    _write_tone(dx, 0.5, freq=440.0)
    _write_tone(mx, 0.5 * 10 ** (-10 / 20), freq=220.0)  # exactly 10 dB below dialogue
    code, report, raw = _run(dx, ["--mx", str(mx)])
    assert code == 0, raw
    assert report is not None and report["ok"] is True
    assert abs(report["dialogue_headroom_lu"] - 10.0) < 1.0


@needs_ffmpeg
def test_music_at_dialogue_level_fails(tmp_path: Path) -> None:
    dx = tmp_path / "dx.wav"
    mx = tmp_path / "mx.wav"
    _write_tone(dx, 0.5)
    _write_tone(mx, 0.45, freq=220.0)  # essentially as loud as the dialogue
    code, report, raw = _run(dx, ["--mx", str(mx)])
    assert code == 1, raw
    assert report is not None and report["ok"] is False
    assert any("headroom" in f or "buried" in f for f in report["failures"])
    assert report["dialogue_headroom_lu"] < 6.0


@needs_ffmpeg
def test_missing_mx_is_honest_about_not_measuring(tmp_path: Path) -> None:
    dx = tmp_path / "dx.wav"
    _write_tone(dx, 0.5)
    code, report, raw = _run(dx, [])
    assert code == 0, raw
    assert report is not None
    assert report["dialogue_headroom_lu"] is None
    assert "not evidence of balance" in report["note"]


@needs_ffmpeg
def test_project_lra_ceiling_is_optional_but_enforced_when_set(tmp_path: Path) -> None:
    dx = tmp_path / "dx.wav"
    loud = tmp_path / "mix.wav"
    # alternating quiet/loud halves give the mix a wide loudness range
    t = np.arange(int(SR * 8)) / SR
    samples = np.where(t < 4, 0.02 * np.sin(2 * np.pi * 440 * t), 0.7 * np.sin(2 * np.pi * 440 * t))
    pcm16 = (np.clip(samples, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(loud), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm16.tobytes())
    _write_tone(dx, 0.5)
    # without a project ceiling, LRA is report-only — the check passes
    code, report, raw = _run(dx, ["--mix", str(loud)])
    assert code == 0, raw
    assert report["mix"]["lra_lu"] is not None and report["mix"]["lra_lu"] > 3.0
    # with an explicit ceiling, the same mix fails
    code, report, raw = _run(dx, ["--mix", str(loud), "--max-lra-lu", "3.0"])
    assert code == 1, raw
    assert any("LRA" in f for f in report["failures"])


def test_missing_files_are_usage_errors(tmp_path: Path) -> None:
    proc = subprocess.run([sys.executable, str(SCRIPT), "--dx", str(tmp_path / "nope.wav")],
                          capture_output=True, text=True, timeout=30)
    assert proc.returncode == 3 and "not found" in proc.stderr
