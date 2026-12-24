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
    noise = make_clip(tmp_path, "n.mp4", "testsrc2=size=64x64:rate=10:duration=2.5", duration=2.5)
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


# --- T2: flash/cut discrimination + burst awareness (CR-005/006) ---

def scene_frame(pos: int, bg: int = 90, fg: int = 240, size: int = 64, box: int = 8) -> bytes:
    """64x64 gray frame: solid background with a bright box at x=pos (same-scene motion)."""
    buf = bytearray([bg] * (size * size))
    y0 = 28
    for y in range(y0, y0 + box):
        for x in range(pos, min(pos + box, size)):
            buf[y * size + x] = fg
    return bytes(buf)


def solid_frame(value: int, size: int = 64) -> bytes:
    return bytes([value] * (size * size))


def encode_frames(tmp_path: Path, name: str, frames: list[bytes], fps: int = 24) -> Path:
    out = tmp_path / name
    res = subprocess.run(
        ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", "64x64",
         "-r", str(fps), "-i", "-", "-pix_fmt", "yuv420p", str(out)],
        input=b"".join(frames),
        capture_output=True,
    )
    assert res.returncode == 0, res.stderr.decode()[-500:]
    return out


def make_flash_clip(tmp_path: Path) -> Path:
    """continuous same-scene motion with a 2-frame white flash — transient, NOT a cut."""
    frames = [scene_frame(4 + (i % 20)) for i in range(60)]
    frames[30] = solid_frame(255)
    frames[31] = solid_frame(255)
    return encode_frames(tmp_path, "flash.mp4", frames)


def make_real_cut_clip(tmp_path: Path) -> Path:
    """scene A (bright box on gray) -> hard cut -> scene B (inverted dark scene): one genuine cut."""
    frames = [scene_frame(4 + (i % 20)) for i in range(30)]
    frames += [scene_frame(4 + (j % 20), bg=240, fg=20) for j in range(30)]
    return encode_frames(tmp_path, "realcut.mp4", frames)


def make_burst_clip(tmp_path: Path) -> Path:
    """long stillness, one short fast-motion burst, stillness again — burst-type action in ONE scene."""
    frames = [scene_frame(10) for _ in range(40)]           # still
    pos = 10
    for _ in range(8):                                       # burst: fast 5px/frame motion
        pos += 5
        frames.append(scene_frame(pos))
    frames += [scene_frame(pos) for _ in range(40)]          # still again
    return encode_frames(tmp_path, "burst.mp4", frames)


def test_flash_event_is_not_counted_as_cut(tmp_path):
    out = measure(make_flash_clip(tmp_path))
    assert out["internal_cuts"] == 0


def test_real_cut_still_counted(tmp_path):
    out = measure(make_real_cut_clip(tmp_path))
    assert out["internal_cuts"] == 1


def test_burst_detected_on_burst_fixture(tmp_path):
    out = measure(make_burst_clip(tmp_path))
    assert out["burst_detected"] is True


def test_no_burst_on_sustained_motion(motion_clip):
    out = measure(motion_clip)
    assert out["burst_detected"] is False


def test_no_burst_on_static(static_clip):
    out = measure(static_clip)
    assert out["burst_detected"] is False


def test_expect_high_satisfied_by_burst(tmp_path):
    # CR-005: a burst-type action clip must not fail an action expectation —
    # the fixture's mean is low, so this isolates the burst path
    clip = make_burst_clip(tmp_path)
    out = measure(clip)
    assert out["energy_class"] == "low", f"fixture must isolate burst logic, got {out['energy_class']}"
    out = measure(clip, "--expect", "high")
    assert out["mismatch"] is False


def test_expect_low_violated_by_burst(tmp_path):
    out = measure(make_burst_clip(tmp_path), "--expect", "low")
    assert out["mismatch"] is True


def make_end_flash_clip(tmp_path: Path) -> Path:
    """continuous motion, then a flash in the final frames — the clip ENDS inside
    the event, so no return-to-scene evidence can exist (gemflow clip_A precedent:
    a climax impact flash occupying the clip's last second)."""
    frames = [scene_frame(4 + (i % 20)) for i in range(66)]
    frames += [solid_frame(255) for _ in range(6)]  # flash to end of clip
    return encode_frames(tmp_path, "endflash.mp4", frames)


def test_end_flash_is_unverified_not_cut(tmp_path):
    # a spike cluster at clip end cannot be verified — no post-event frames exist.
    # counting it as a cut is a false positive; counting it as transient is a guess.
    out = measure(make_end_flash_clip(tmp_path))
    assert out["internal_cuts"] == 0
    assert out.get("unverified_spikes", 0) > 0


def test_mid_clip_real_cut_still_counted_with_end_logic(tmp_path):
    # regression: mid-clip scene change still counts as a cut even when the
    # clip continues normally afterwards
    out = measure(make_real_cut_clip(tmp_path))
    assert out["internal_cuts"] == 1
