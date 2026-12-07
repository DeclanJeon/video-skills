"""Follow-up: canonical ffmpeg scene detection and ASS caption transcript reuse."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from backends.analysis import detect_scenes_ffmpeg, transcript_from_ass  # noqa: E402


@pytest.fixture(scope="module")
def cut_media(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """6s fixture with a hard visual cut at 3s: red then blue."""
    out = tmp_path_factory.mktemp("scene") / "cuts.mp4"
    subprocess.run([
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", "color=red:size=320x240:rate=10:duration=3",
        "-f", "lavfi", "-i", "color=blue:size=320x240:rate=10:duration=3",
        "-filter_complex", "[0:v][1:v]concat=n=2:v=1[out]", "-map", "[out]",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", str(out),
    ], capture_output=True, check=True)
    return out


def test_ffmpeg_scene_detection_finds_hard_cut(cut_media: Path):
    scenes = detect_scenes_ffmpeg(cut_media, threshold=0.3)
    assert len(scenes) >= 2, f"hard cut at 3s must produce 2+ scenes: {scenes}"
    cut_points = [s["start"] for s in scenes[1:]]
    assert any(2.5 < c < 3.5 for c in cut_points), f"cut should land near 3s: {cut_points}"


def test_ass_captions_convert_to_line_level_transcript(tmp_path: Path):
    ass = tmp_path / "captions.ass"
    ass.write_text("""[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:01.00,0:00:03.50,Default,,0,0,0,,첫 번째 자막
Dialogue: 0,0:00:04.00,0:00:06.00,Default,,0,0,0,,두 번째\\N자막 줄
""", encoding="utf-8")
    doc = transcript_from_ass(ass)
    assert doc["available"] is True and doc["timing_granularity"] == "line"
    assert len(doc["words"]) == 2
    assert doc["words"][0]["start"] == 1.0 and doc["words"][0]["end"] == 3.5
    assert "\\N" not in doc["words"][1]["word"]


def test_ass_without_dialogue_is_explicit_error(tmp_path: Path):
    ass = tmp_path / "empty.ass"
    ass.write_text("[Events]\nFormat: Layer, Start, End\n", encoding="utf-8")
    with pytest.raises(ValueError, match="no dialogue"):
        transcript_from_ass(ass)
