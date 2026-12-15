"""Tests for scripts/video_contact_sheet.py (DES-63 §5.1)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "video_contact_sheet.py"


def _make_sample_mp4(path: Path) -> None:
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", "testsrc=duration=2.0:size=320x180:rate=10",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path),
        ],
        check=True,
    )


def test_video_contact_sheet_generates_png_and_manifest_and_blocks_overwrite(tmp_path: Path):
    mp4 = tmp_path / "sample.mp4"
    _make_sample_mp4(mp4)
    out_dir = tmp_path / "out_sheets"

    res = subprocess.run(
        [sys.executable, str(SCRIPT), str(mp4), "--out", str(out_dir), "--fps", "2", "--cols", "2", "--rows", "2", "--json"],
        capture_output=True, text=True, check=True,
    )
    summary = json.loads(res.stdout)
    assert summary["schema"] == "video-contact-sheet/1"
    assert summary["frame_count"] >= 3
    assert len(summary["sheets"]) >= 1
    assert (out_dir / "manifest.json").is_file()
    for sheet_rel in summary["sheets"]:
        assert (out_dir / sheet_rel).is_file()

    # Refuses to overwrite non-empty output directory
    res2 = subprocess.run(
        [sys.executable, str(SCRIPT), str(mp4), "--out", str(out_dir)],
        capture_output=True, text=True, check=False,
    )
    assert res2.returncode == 1
    assert "empty" in res2.stderr.lower()
