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


def _make_reverse_sample_mp4(path: Path) -> None:
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", "testsrc=duration=12.0:size=320x180:rate=5",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path),
        ],
        check=True,
    )


def test_video_contact_sheet_reverse36_single_jpeg_manifest_and_temp_cleanup(tmp_path: Path):
    mp4 = tmp_path / "sample12.mp4"
    _make_reverse_sample_mp4(mp4)
    out_jpg = tmp_path / "sheets" / "fixture.jpg"
    tmp_root = tmp_path / "tmpsheet"
    tmp_root.mkdir()
    env = {"PATH": subprocess.os.environ.get("PATH", ""), "TMPDIR": str(tmp_root)}
    res = subprocess.run(
        [
            sys.executable, str(SCRIPT), str(mp4), "--kind", "reverse36",
            "--id", "fixture", "--label", "corpus", "--out", str(out_jpg), "--json",
        ],
        capture_output=True, text=True, check=False, env=env,
    )
    assert res.returncode == 0, res.stderr
    manifest = json.loads(res.stdout)
    assert manifest["schema"] == "reverse-sheet-manifest-v1"
    assert manifest["frame_count"] == 36
    assert len(manifest["timestamps_s"]) == 36
    assert manifest["timestamps_s"][:10] == [round(i * 0.5, 2) for i in range(10)]
    assert manifest["timestamps_s"][10] == 5.0
    assert len(set(manifest["timestamps_s"])) == 36
    assert manifest["algorithm"].startswith("reverse36-v1")
    assert manifest["source_analysis"]
    assert out_jpg.is_file() and out_jpg.stat().st_size > 0
    assert out_jpg.with_suffix(".json").is_file()
    assert list(tmp_root.iterdir()) == []

    # Missing video with --require-sheet must exit 2.
    bad = subprocess.run(
        [
            sys.executable, str(SCRIPT), str(tmp_path / "missing.mp4"),
            "--kind", "reverse36", "--id", "missing", "--out", str(tmp_path / "x.jpg"),
            "--require-sheet",
        ],
        capture_output=True, text=True, check=False,
    )
    assert bad.returncode == 2
