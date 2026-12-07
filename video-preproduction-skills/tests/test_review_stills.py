import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from previs_v2v.review_stills import extract_review_stills  # noqa: E402

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg required")


def _video(tmp_path, duration=2):
    out = tmp_path / "p.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
                    f"testsrc=duration={duration}:size=320x240:rate=10", str(out)], check=True)
    return out


def test_extracts_count_nonzero_stills(tmp_path):
    stills = extract_review_stills(_video(tmp_path), tmp_path / "stills", count=4)
    assert len(stills) == 4 and all(s.is_file() and s.stat().st_size > 0 for s in stills)


def test_end_of_stream_does_not_crash(tmp_path):
    # regression: the last still lands exactly at duration; must clamp inside the stream
    stills = extract_review_stills(_video(tmp_path, duration=2), tmp_path / "s2", count=6)
    assert len(stills) == 6


def test_missing_plate_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        extract_review_stills(tmp_path / "none.mp4", tmp_path / "out")
