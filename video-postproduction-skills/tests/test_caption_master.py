"""E2: native FilmCraft caption track -> sidecar (+burn-in), verified against the approved cues."""
import shutil
import subprocess
from pathlib import Path

import pytest

from conftest import require

needs_fc = pytest.mark.skipif(shutil.which("filmcraft-cli") is None, reason="FilmCraft CLI absent")


def src(tmp_path: Path) -> Path:
    out = tmp_path / "master.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=0x404040:s=640x360:r=24:d=8", "-f",
                    "lavfi", "-i", "sine=d=8:r=48000", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
                    "-shortest", str(out)], check=True)
    return out


def cues():
    c = require("subtitles", "SubCue")
    return (c(start_frame=12, end_frame=60, text="안녕하세요, 첫 번째 자막입니다."),
            c(start_frame=72, end_frame=144, text="오늘은 정말 오랫동안 기다렸던 그 날이 드디어 왔어요"))


@needs_fc
@pytest.mark.parametrize("sidecar", ["srt", "vtt"])
def test_caption_master_sidecar_matches_approved_cues(tmp_path, sidecar):
    master = require("caption_master", "caption_master")
    report = master(src(tmp_path), cues(), tmp_path / "out.mp4", fps=24, sidecar=sidecar, burn=False)
    assert report.sidecar_path.endswith(f".{sidecar}")
    assert report.measurements["sidecar_matches"] == 1.0
    assert report.measurements["frames"] == 192.0
    assert report.measurements["burned"] == 0.0


@needs_fc
def test_caption_master_burn_in_stays_title_safe_and_leaves_gaps_untouched(tmp_path):
    master = require("caption_master", "caption_master")
    report = master(src(tmp_path), cues(), tmp_path / "burn.mp4", fps=24, sidecar="srt", burn=True)
    m = report.measurements
    assert m["burned"] == 1.0 and m["cues_with_text"] == 2.0
    assert m["title_safe"] == 1.0
    assert m["gap_changed_pct"] < 0.5


def test_caption_master_refuses_cues_that_fail_lint(tmp_path):
    c = require("subtitles", "SubCue")
    bad = (c(start_frame=0, end_frame=5, text="짧음"),)
    with pytest.raises(require("errors", "ContractError")):
        require("caption_master", "caption_master")(tmp_path / "x.mp4", bad, tmp_path / "o.mp4", fps=24,
                                                    sidecar="srt", burn=False)
