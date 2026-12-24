"""Tests for scripts/measure_clip_energy.py (catalog G2 — clip-internal energy oracle)."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "measure_clip_energy.py"

ffmpeg_missing = shutil.which("ffmpeg") is None
pytestmark = pytest.mark.skipif(ffmpeg_missing, reason="ffmpeg not on PATH")


def make_clip(tmp_path: Path, name: str, lavfi: str, duration: int = 2) -> Path:
    out = tmp_path / name
    res = subprocess.run(
        [
            "ffmpeg", "-y", "-f", "lavfi", "-i", lavfi,
            "-pix_fmt", "yuv420p", "-t", str(duration), str(out),
        ],
        capture_output=True,
    )
    assert res.returncode == 0, res.stderr.decode()[-500:]
    return out


@pytest.fixture()
def static_clip(tmp_path):
    return make_clip(tmp_path, "static.mp4", "color=c=black:size=64x64:rate=10")


@pytest.fixture()
def motion_clip(tmp_path):
    return make_clip(tmp_path, "motion.mp4", "testsrc2=size=64x64:rate=10:duration=2")


def measure(clip: Path, *extra: str) -> dict:
    res = subprocess.run(
        [sys.executable, str(SCRIPT), str(clip), *extra],
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, f"stderr: {res.stderr[-800:]}"
    return json.loads(res.stdout)


def test_static_clip_classified_low(static_clip):
    out = measure(static_clip)
    assert out["energy_class"] == "low"
    assert out["still_ratio"] > 0.9


def test_motion_clip_classified_high(motion_clip):
    out = measure(motion_clip)
    assert out["energy_class"] == "high"
    assert out["still_ratio"] < 0.5


def test_output_contract_fields(static_clip):
    out = measure(static_clip)
    for key in ("file", "duration_s", "still_ratio", "energy_cv", "internal_cuts", "energy_class"):
        assert key in out, f"missing {key}"


def test_expect_mismatch_flagged(static_clip):
    out = measure(static_clip, "--expect", "high")
    assert out["mismatch"] is True


def test_expect_match_not_flagged(static_clip):
    out = measure(static_clip, "--expect", "low")
    assert out["mismatch"] is False


def test_motion_meets_high_expectation(motion_clip):
    out = measure(motion_clip, "--expect", "high")
    assert out["mismatch"] is False


def test_missing_file_is_unmeasured(tmp_path):
    res = subprocess.run(
        [sys.executable, str(SCRIPT), str(tmp_path / "nope.mp4")],
        capture_output=True,
        text=True,
    )
    assert res.returncode == 3
    assert "unmeasured" in res.stdout + res.stderr


def test_internal_cuts_detected(tmp_path):
    # two concatenated segments with a hard visual break: black then noise
    black = make_clip(tmp_path, "b.mp4", "color=c=black:size=64x64:rate=10", duration=1)
    noise = make_clip(tmp_path, "n.mp4", "testsrc2=size=64x64:rate=10:duration=1", duration=1)
    concat = tmp_path / "concat.txt"
    concat.write_text(f"file '{black}'\nfile '{noise}'\n")
    joined = tmp_path / "joined.mp4"
    res = subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat), "-pix_fmt", "yuv420p", str(joined)],
        capture_output=True,
    )
    if res.returncode != 0:
        pytest.skip("concat demuxer unavailable")
    out = measure(joined)
    assert out["internal_cuts"] >= 1
