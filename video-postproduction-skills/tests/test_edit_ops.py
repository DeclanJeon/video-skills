"""Executable tests for DES-84 non-generative postproduction editing operations and craft package."""
import json
from pathlib import Path
import shutil
import subprocess

import pytest
from typer.testing import CliRunner

from conftest import require

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg absent")
ROOT = Path(__file__).resolve().parents[1]


def _make_speech_clip(path: Path) -> Path:
    """Create a 5.0s stereo 48kHz audio+video clip with speech tones at [0.2,1.2] and [3.0,4.0], silence between."""
    fc = (
        "[1:a]volume='if(between(t,0.2,1.2)+between(t,3.0,4.0),0.6,0.0)':eval=frame,"
        "aformat=sample_rates=48000:channel_layouts=stereo[a]"
    )
    subprocess.run([
        "ffmpeg", "-v", "error", "-y",
        "-f", "lavfi", "-i", "testsrc2=s=640x360:r=24:d=5",
        "-f", "lavfi", "-i", "sine=f=440:d=5:r=48000",
        "-filter_complex", fc, "-map", "0:v", "-map", "[a]",
        "-c:v", "libx264", "-crf", "22", "-pix_fmt", "yuv420p",
        "-c:a", "pcm_s16le", "-shortest", str(path),
    ], check=True)
    return path


def _make_wav(path: Path, freq: int, duration: float, volume: float) -> Path:
    subprocess.run([
        "ffmpeg", "-v", "error", "-y",
        "-f", "lavfi", "-i", f"sine=f={freq}:d={duration}:r=48000",
        "-af", f"volume={volume}", "-ac", "2", "-c:a", "pcm_s24le", str(path),
    ], check=True)
    return path


def _make_color_clip(path: Path, color: str = "0x336699", size: str = "640x360", duration: float = 2.5) -> Path:
    subprocess.run([
        "ffmpeg", "-v", "error", "-y",
        "-f", "lavfi", "-i", f"color=c={color}:s={size}:r=24:d={duration}",
        "-f", "lavfi", "-i", f"sine=f=330:d={duration}:r=48000",
        "-af", "volume=0.25", "-ac", "2",
        "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-shortest", str(path),
    ], check=True)
    return path


def _mean_volume(path: Path, start_s: float, dur_s: float) -> float:
    out = subprocess.run([
        "ffmpeg", "-hide_banner", "-nostats", "-ss", str(start_s), "-t", str(dur_s),
        "-i", str(path), "-af", "volumedetect", "-vn", "-f", "null", "-",
    ], capture_output=True, text=True, check=True).stderr
    for line in out.splitlines():
        if "mean_volume:" in line:
            val = line.split("mean_volume:")[1].split("dB")[0].strip()
            return -200.0 if val == "-inf" else float(val)
    raise AssertionError(f"no mean_volume in: {out}")


def _probe_dims(path: Path) -> tuple[int, int]:
    out = subprocess.run([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height", "-of", "csv=p=0", str(path),
    ], capture_output=True, text=True, check=True).stdout.strip()
    w, h = out.split(",")
    return int(w), int(h)


def _probe_frames(path: Path) -> int:
    out = subprocess.run([
        "ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0",
        "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", str(path),
    ], capture_output=True, text=True, check=True).stdout.strip()
    return int(out)


@needs_ffmpeg
def test_detect_silences_proposes_dead_air_and_respects_protected_ranges(tmp_path):
    detect = require("edit_ops", "detect_silences")
    src = _make_speech_clip(tmp_path / "speech.mkv")
    rep = detect(src, fps=24, style="youtube", noise_db=-38.0)
    assert rep.adopted is False
    assert rep.style == "youtube"
    assert len(rep.proposals) >= 1
    assert any(1.2 <= p.start_s and p.end_s <= 3.0 for p in rep.proposals)
    assert rep.total_saved_s > 0.5

    # Protecting the whole middle pause must remove proposals inside it.
    guarded = detect(src, fps=24, style="youtube", noise_db=-38.0, protected_ranges=((1.0, 3.2),))
    assert not any(p.start_s >= 1.0 and p.end_s <= 3.2 for p in guarded.proposals)


@needs_ffmpeg
def test_duck_music_envelope_and_sidechain_modes(tmp_path):
    duck = require("edit_ops", "duck_music")
    # Voice active only during [1.5, 3.5] out of 5.0s
    voice = tmp_path / "voice.wav"
    subprocess.run([
        "ffmpeg", "-v", "error", "-y",
        "-f", "lavfi", "-i", "sine=f=440:d=5:r=48000",
        "-af", "volume='if(between(t,1.5,3.5),0.01,0.0)':eval=frame",
        "-ac", "2", "-c:a", "pcm_s24le", str(voice),
    ], check=True)
    music = _make_wav(tmp_path / "music.wav", 220, 2.0, 0.5)  # shorter than voice -> tests loop!

    out_env = tmp_path / "env_mix.wav"
    res_env = duck(voice, music, out_env, speech_ranges=((1.5, 3.5),), depth_db=12.0, bed_gain_db=-6.0)
    assert res_env.measurements["mode_envelope"] == 1.0
    assert res_env.measurements["merged_regions"] == 1.0
    intro_db = _mean_volume(out_env, 0.2, 0.6)
    speech_db = _mean_volume(out_env, 2.0, 0.8)
    assert speech_db < intro_db - 8.0

    # Sidechain fallback (empty speech_ranges)
    loud_voice = _make_wav(tmp_path / "loud_voice.wav", 440, 4.0, 0.4)
    out_sc = tmp_path / "sc_mix.wav"
    res_sc = duck(loud_voice, music, out_sc, speech_ranges=(), depth_db=10.0, bed_gain_db=-6.0)
    assert res_sc.measurements["mode_envelope"] == 0.0
    assert 0.005 <= res_sc.measurements["sidechain_threshold"] <= 0.5


@needs_ffmpeg
def test_speed_ramp_preserves_exact_frame_integral_and_audio(tmp_path):
    ramp = require("edit_ops", "speed_ramp")
    src = _make_color_clip(tmp_path / "src.mp4", duration=4.0)
    out = tmp_path / "ramped.mov"
    # [0, 1] at 100% -> 1.0s (24f); [1, 2] at 50% -> 2.0s (48f); [2, 4] at 200% -> 1.0s (24f) => 96f total
    res = ramp(src, out, segments=((0.0, 1.0, 100.0), (1.0, 2.0, 50.0), (2.0, 4.0, 200.0)), fps=24)
    assert res.measurements["segment_count"] == 3.0
    assert res.measurements["source_span_s"] == pytest.approx(4.0, abs=1e-3)
    assert res.measurements["frames"] == 96.0
    assert _probe_frames(out) == 96


@needs_ffmpeg
@pytest.mark.parametrize("layout", ["pip_br", "cutaway", "split_v", "split_h"])
def test_overlay_pip_layouts_preserve_canvas_and_audio(tmp_path, layout):
    pip = require("edit_ops", "overlay_pip")
    main_c = _make_color_clip(tmp_path / "main.mp4", color="0x224488", size="640x360", duration=2.0)
    ov_c = _make_color_clip(tmp_path / "ov.mp4", color="0xcc5522", size="640x360", duration=1.5)
    out = tmp_path / f"out_{layout}.mp4"
    res = pip(main_c, ov_c, out, layout=layout, start_s=0.3, end_s=1.2, scale_ratio=0.3)
    assert _probe_dims(out) == (640, 360)
    assert res.measurements["has_audio"] == 1.0


@needs_ffmpeg
def test_color_balance_and_contact_sheet_and_bt709(tmp_path):
    grade = require("edit_ops", "color_balance_grade")
    sheet = require("edit_ops", "render_contact_sheet")
    src = _make_color_clip(tmp_path / "src.mp4", color="0x404040", size="640x360", duration=3.0)
    graded = tmp_path / "graded.mp4"
    res_g = grade(
        src, graded,
        lift=(0.0, 0.02, 0.045), gamma=(1.0, 1.0, 1.0), gain=(1.05, 1.0, 0.97),
        contrast=1.12, saturation=1.05,
    )
    assert res_g.measurements["luma_after"] >= 0.0
    tags = subprocess.run([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=color_primaries,color_transfer,color_space", "-of", "csv=p=0", str(graded),
    ], capture_output=True, text=True, check=True).stdout.strip()
    assert tags == "bt709,bt709,bt709"

    png = tmp_path / "sheet.png"
    res_s = sheet(graded, png, cols=3, rows=2, tile_width=320, safe_zone="shorts_9x16")
    assert png.is_file() and png.stat().st_size > 0
    assert res_s.measurements["sheet_width"] == 960.0
    assert res_s.details["safe_zone"] == "shorts_9x16"


@needs_ffmpeg
def test_tonemap_hdr_checks_filter_availability_or_converts(tmp_path):
    tonemap = require("edit_ops", "tonemap_hdr_to_sdr")
    filter_avail = require("finish_ops", "_filter_available")
    errors = require("errors", "ContractError")
    sdr_src = _make_color_clip(tmp_path / "sdr_src.mp4", size="320x180", duration=1.0)
    hdr_src = tmp_path / "hdr_src.mp4"
    subprocess.run([
        "ffmpeg", "-v", "error", "-y",
        "-f", "lavfi", "-i", "color=c=0x336699:s=320x180:r=24:d=1",
        "-f", "lavfi", "-i", "sine=f=330:d=1:r=48000",
        "-vf", "setparams=color_primaries=bt2020:color_trc=smpte2084:colorspace=bt2020nc:range=tv",
        "-pix_fmt", "yuv420p10le",
        "-color_primaries", "bt2020", "-color_trc", "smpte2084", "-colorspace", "bt2020nc",
        "-c:v", "libx264", "-c:a", "aac", "-shortest", str(hdr_src),
    ], check=True)
    dst = tmp_path / "sdr.mp4"
    if filter_avail("ffmpeg", "zscale") and filter_avail("ffmpeg", "tonemap"):
        with pytest.raises(errors):
            tonemap(sdr_src, tmp_path / "rejected.mp4", method="hable")
        res = tonemap(hdr_src, dst, method="hable")
        assert res.measurements["tonemapped"] == 1.0
        assert res.details["source_transfer"] == "smpte2084"
        assert dst.is_file()
        tags = subprocess.run([
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=color_primaries,color_transfer,color_space", "-of", "csv=p=0", str(dst),
        ], capture_output=True, text=True, check=True).stdout.strip()
        assert tags == "bt709,bt709,bt709"
    else:
        with pytest.raises(errors):
            tonemap(hdr_src, dst, method="hable")


@needs_ffmpeg
def test_cli_finish_dispatches_des84_ops_and_evidence_verdicts(tmp_path):
    cli = require("cli", "app")
    ev_status = require("finish_evidence", "evidence_status")
    verdict = require("quality_models", "QualityVerdict")
    project = tmp_path / "project.json"
    project.write_text("{}")
    src = _make_speech_clip(tmp_path / "in.mkv")
    spec = tmp_path / "spec_sil.json"
    spec.write_text(json.dumps({"op": "detect_silences", "source": "in.mkv", "output": "sil.json", "fps": 24}))
    res = CliRunner().invoke(cli, ["finish", str(project), str(spec)])
    assert res.exit_code == 0, res.output
    data = json.loads(res.stdout)
    assert data["adopted"] is False and len(data["proposals"]) >= 1

    sheet_spec = tmp_path / "spec_sheet.json"
    sheet_spec.write_text(json.dumps({
        "op": "contact_sheet", "source": "in.mkv", "output": "qa.png",
        "cols": 2, "rows": 2, "tile_width": 240, "safe_zone": "title_safe_16x9",
    }))
    res2 = CliRunner().invoke(cli, ["finish", str(project), str(sheet_spec)])
    assert res2.exit_code == 0, res2.output
    op_res = require("finish_ops", "OpResult").model_validate_json(res2.stdout)
    assert ev_status((op_res,), frozenset({op_res.input_sha256})) == verdict.PASS


def test_postproduction_package_and_all_des84_references_exist():
    check_package = require("package_checks", "check_package")
    pkg = check_package(ROOT)
    assert pkg.ok, pkg.issues
    expected_refs = [
        "docs/research/open-source-editing-synthesis-02.md",
        "picture-editor/references/editorial-craft-and-pacing.md",
        "picture-editor/references/split-edits-dead-air-and-broll.md",
        "motion-compositor/references/motion-choreography-and-easing.md",
        "motion-compositor/references/inserts-overlays-and-alpha-compositing.md",
        "color-finisher/references/color-pipeline-looks-and-hdr.md",
        "sound-editor-mixer/references/ducking-cleanup-and-mastering-ffmpeg.md",
        "finishing-operator/references/post-chain-and-interchange.md",
        "postproduction-qa/references/technical-visual-and-listening-qc.md",
    ]
    for rel in expected_refs:
        assert (ROOT / rel).is_file(), rel
