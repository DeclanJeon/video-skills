import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import audio_first  # noqa: E402

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg required")


def _wav(tmp_path, volume="0.5"):
    out = tmp_path / "t.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
                    "-af", f"volume={volume}", str(out)], check=True)
    return out


def test_measures_loudness(tmp_path):
    stats = audio_first.measure_loudness(_wav(tmp_path))
    assert "input_i" in stats and float(stats["input_i"]) < 0


def test_quiet_audio_flagged_against_target(tmp_path):
    report = audio_first.check(_wav(tmp_path, volume="0.02"), target_i=-16.0)
    assert not report["ok"] and report["findings"]


def test_missing_file_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        audio_first.measure_loudness(tmp_path / "none.wav")
