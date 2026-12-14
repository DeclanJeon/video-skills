"""DES-62: the short-form structure measurer keeps its promises (no guessing, explicit windows)."""
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import shorts_structure_measure as m  # noqa: E402


def test_window_counts_partition_cut_times():
    got = m.window_counts([0.5, 2.9, 3.0, 9.9, 10.0, 25.0, 31.0, 44.0])
    assert got == {"0-3": 2, "3-10": 2, "10-20": 1, "20-30": 1, "30-end": 2}


def test_hue_clusters_counts_distinct_dominant_hues_and_desaturation():
    red = np.zeros((20, 20, 3), np.uint8); red[..., 2] = 255
    blue = np.zeros((20, 20, 3), np.uint8); blue[..., 0] = 255
    gray = np.full((20, 20, 3), 128, np.uint8)
    got = m.hue_clusters([(0.0, red), (0.5, blue), (1.0, gray)])
    assert got["hue_bins_over_12pct"] == 2 and got["desaturated_fraction"] == pytest.approx(1 / 3, abs=0.01)
    assert m.hue_clusters([(0.0, gray)]) is None             # no saturated pixel at all: unmeasured, not 0


def test_loop_similarity_is_one_for_identical_endpoints_and_none_for_single_frame():
    f = np.random.RandomState(0).randint(0, 255, (40, 40, 3)).astype(np.uint8)
    assert m.loop_similarity([(0.0, f), (1.0, f.copy())]) == pytest.approx(1.0, abs=1e-3)
    assert m.loop_similarity([(0.0, f)]) is None


def test_face_check_is_unmeasured_when_opencv_has_no_detector(monkeypatch):
    monkeypatch.delattr(m.cv2, "CascadeClassifier", raising=False)
    assert m.face_early([(0.0, np.zeros((10, 10, 3), np.uint8))]) is None


@pytest.fixture
def clip(tmp_path):
    out = tmp_path / "c.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=red:s=90x160:r=24:d=1", "-f", "lavfi", "-i",
                    "color=blue:s=90x160:r=24:d=1", "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono:d=2", "-filter_complex",
                    "[0:v][1:v]concat=n=2:v=1[v]", "-map", "[v]", "-map", "2:a", "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(out)],
                   check=True, capture_output=True, timeout=60)
    return out


def test_measure_finds_the_hard_cut_and_the_silent_audio(clip):
    r = m.measure(clip)
    assert r["n_shots"] == 2 and r["first_cut_s"] == pytest.approx(1.0, abs=0.1)
    assert r["cuts_by_window"]["0-3"] == 1 and r["audio"]["silence_segments"] >= 1
    assert r["face_in_first_2s"] is None or isinstance(r["face_in_first_2s"], bool)
