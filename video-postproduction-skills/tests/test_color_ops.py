"""C1-C3: color statistics, shot matching via generated LUT, adjacent-cut color QA, BT.709 tagging."""
import subprocess
from pathlib import Path

import pytest

from conftest import require


def gen(path: Path, *args: str) -> Path:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args, str(path)], check=True)
    return path


def scene(tmp_path, name, eq=""):
    vf = "format=yuv420p" + (f",{eq}" if eq else "")
    return gen(tmp_path / f"{name}.mp4", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=24:d=1", "-vf", vf,
               "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p")


def test_color_stats_reports_means_and_clipping(tmp_path):
    stats = require("color_ops", "color_stats")
    white = gen(tmp_path / "w.mp4", "-f", "lavfi", "-i", "color=white:s=64x36:r=24:d=1", "-c:v", "libx264",
                "-pix_fmt", "yuv420p")
    s = stats(white)
    assert s.clip_high_pct > 90 and s.clip_low_pct < 1
    assert s.lab[0] > 95


def test_delta_e_zero_for_same_and_large_for_shifted(tmp_path):
    stats, de = require("color_ops", "color_stats"), require("color_ops", "delta_e")
    a = scene(tmp_path, "a")
    b = scene(tmp_path, "b", "colorchannelmixer=rr=1:gg=0.8:bb=0.6,eq=brightness=0.08")
    assert de(stats(a), stats(a)) < 0.5
    assert de(stats(a), stats(b)) > 8


def test_shot_match_reduces_delta_e_and_records_lut(tmp_path):
    match = require("color_ops", "shot_match")
    ref = scene(tmp_path, "ref")
    off = scene(tmp_path, "off", "colorchannelmixer=rr=1:gg=0.85:bb=0.65,eq=brightness=0.06:contrast=0.8")
    result = match(ref, off, tmp_path / "matched.mp4", tmp_path / "match.cube")
    m = result.measurements
    assert m["delta_e_after"] < m["delta_e_before"] * 0.5
    assert (tmp_path / "match.cube").read_text().startswith("TITLE")


def test_color_qa_flags_jump_and_clipping(tmp_path):
    qa = require("color_ops", "color_qa")
    a = scene(tmp_path, "a")
    jump = scene(tmp_path, "j", "colorchannelmixer=rr=1:gg=0.75:bb=0.5")
    blown = scene(tmp_path, "w", "eq=brightness=0.6:saturation=0")
    report = qa((a, a, jump, blown), max_delta_e=8.0, max_clip_pct=5.0)
    by_pair = {(i.index, i.kind) for i in report.issues}
    assert (2, "delta_e") in by_pair       # a -> jump (index = later clip)
    assert (3, "clip_high") in by_pair     # blown clip
    assert not any(i.index == 0 for i in report.issues)
    assert report.ok is False
    assert qa((a, a), max_delta_e=8.0, max_clip_pct=5.0).ok is True


def test_encode_delivery_tags_bt709(tmp_path):
    encode = require("finish_ops", "encode_delivery")
    profiles = require("finish_ops", "PROFILES")
    out = tmp_path / "o.mp4"
    encode(scene(tmp_path, "a"), out, profiles["youtube_1080p"], allow_upscale=True, audio_policy="insert_silence")
    tags = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                           "stream=color_primaries,color_transfer,color_space", "-of", "csv=p=0", str(out)],
                          capture_output=True, text=True, check=True).stdout.strip()
    assert tags == "bt709,bt709,bt709"
