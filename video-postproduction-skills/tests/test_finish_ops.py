import hashlib
import shutil
import subprocess
from pathlib import Path

import pytest

from conftest import require

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg absent")
DOC = Path(__file__).parent.parent / "docs/design/07-delivery-profiles.md"


def sine(path: Path, volume: float = 0.1) -> Path:
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=f=440:d=4:r=48000",
                    "-af", f"volume={volume}", "-ac", "2", str(path)], check=True)
    return path


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_profiles_match_design_table():
    profiles = require("finish_ops", "PROFILES")
    text = DOC.read_text()
    assert set(profiles) == {"youtube_1080p", "shorts_vertical", "reels_vertical",
                             "tiktok_vertical", "master_prores"}
    for pid in profiles:
        assert f"`{pid}`" in text


def test_unverified_fields_stay_none():
    profiles = require("finish_ops", "PROFILES")
    for pid in ("reels_vertical", "tiktok_vertical"):
        assert profiles[pid].keyframe_seconds is None
    # Capped CRF (round 26): caps are our engineering choice for a size upper
    # bound, not platform specs; preset default is medium.
    assert profiles["youtube_1080p"].max_bitrate_kbps == 16000
    assert profiles["shorts_vertical"].max_bitrate_kbps == 12000
    assert profiles["youtube_1080p"].preset == "medium"
    assert profiles["master_prores"].max_bitrate_kbps is None
    assert profiles["master_prores"].channels is None
    assert profiles["shorts_vertical"].width == 1080 and profiles["shorts_vertical"].height == 1920


@needs_ffmpeg
def test_normalize_loudness_hits_target_and_records_evidence(tmp_path):
    normalize = require("finish_ops", "normalize_loudness")
    src = sine(tmp_path / "in.wav")
    result = normalize(src, tmp_path / "out.wav", target_lufs=-14.0, true_peak=-1.0)
    assert result.op == "normalize_loudness"
    assert result.input_sha256 == sha(src)
    assert result.output_sha256 == sha(tmp_path / "out.wav")
    assert abs(result.measurements["output_i"] - (-14.0)) <= 1.0
    assert result.measurements["output_tp"] <= -1.0 + 0.1
    assert result.command[0] == "ffmpeg"


@needs_ffmpeg
def test_normalize_loudness_rejects_missing_input(tmp_path):
    normalize = require("finish_ops", "normalize_loudness")
    error = require("errors", "ContractError")
    with pytest.raises(error):
        normalize(tmp_path / "nope.wav", tmp_path / "out.wav")


def probe(path: Path, entries: str, stream: str = "v:0") -> str:
    return subprocess.run(["ffprobe", "-v", "error", "-select_streams", stream, "-show_entries",
                           f"stream={entries}", "-of", "csv=p=0", str(path)],
                          capture_output=True, text=True, check=True).stdout.strip()


def clip(path: Path, size: str = "320x240", rate: int = 24) -> Path:
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"testsrc=s={size}:r={rate}:d=2",
                    "-f", "lavfi", "-i", "sine=f=440:d=2:r=48000", "-pix_fmt", "yuv420p",
                    "-c:v", "libx264", "-c:a", "aac", "-shortest", str(path)], check=True)
    return path


def cube(path: Path, invert: bool) -> Path:
    rows = []
    for b in (0.0, 1.0):
        for g in (0.0, 1.0):
            for r in (0.0, 1.0):
                v = (1 - r, 1 - g, 1 - b) if invert else (r, g, b)
                rows.append(" ".join(f"{x:.1f}" for x in v))
    path.write_text("LUT_3D_SIZE 2\n" + "\n".join(rows) + "\n")
    return path


@needs_ffmpeg
def test_apply_lut_changes_pixels_and_records_lut_hash(tmp_path):
    apply_lut = require("finish_ops", "apply_lut")
    src, lut = clip(tmp_path / "in.mp4"), cube(tmp_path / "inv.cube", invert=True)
    result = apply_lut(src, lut, tmp_path / "out.mp4")
    assert result.output_sha256 != result.input_sha256
    assert result.measurements["lut_bytes"] == lut.stat().st_size
    assert sha(lut) in " ".join(result.command) or result.lut_sha256 == sha(lut)


@needs_ffmpeg
def test_apply_lut_rejects_missing_lut(tmp_path):
    apply_lut = require("finish_ops", "apply_lut")
    with pytest.raises(require("errors", "ContractError")):
        apply_lut(clip(tmp_path / "in.mp4"), tmp_path / "none.cube", tmp_path / "o.mp4")


@needs_ffmpeg
def test_clean_dialogue_writes_audio_and_hashes(tmp_path):
    clean = require("finish_ops", "clean_dialogue")
    src = sine(tmp_path / "dx.wav")
    result = clean(src, tmp_path / "dx_clean.wav")
    assert result.input_sha256 == sha(src) and result.output_sha256 == sha(tmp_path / "dx_clean.wav")
    assert "afftdn" in " ".join(result.command)


@needs_ffmpeg
def test_interpolate_fps_changes_rate(tmp_path):
    interp = require("finish_ops", "interpolate_fps")
    result = interp(clip(tmp_path / "in.mp4"), tmp_path / "o.mp4", fps=30)
    assert probe(tmp_path / "o.mp4", "r_frame_rate") == "30/1"
    assert result.measurements["target_fps"] == 30


@needs_ffmpeg
def test_encode_delivery_vertical_profile(tmp_path):
    encode = require("finish_ops", "encode_delivery")
    profiles = require("finish_ops", "PROFILES")
    out = tmp_path / "o.mp4"
    result = encode(clip(tmp_path / "in.mp4", "640x360"), out, profiles["shorts_vertical"], allow_upscale=True)
    assert probe(out, "width,height") == "1080,1920"
    assert probe(out, "codec_name,sample_rate", "a:0") == "aac,48000"
    assert result.measurements["width"] == 1080 and result.measurements["height"] == 1920
    assert result.measurements["faststart"] == 1.0


@needs_ffmpeg
def test_encode_delivery_prores_master_keeps_size(tmp_path):
    encode = require("finish_ops", "encode_delivery")
    profiles = require("finish_ops", "PROFILES")
    out = tmp_path / "o.mov"
    _ = encode(clip(tmp_path / "in.mp4"), out, profiles["master_prores"])
    assert probe(out, "codec_name,width,height") == "prores,320,240"


@needs_ffmpeg
def test_has_faststart_distinguishes_encoded_from_plain(tmp_path):
    encode, has = require("finish_ops", "encode_delivery"), require("finish_ops", "has_faststart")
    profiles = require("finish_ops", "PROFILES")
    out = tmp_path / "o.mp4"
    _ = encode(clip(tmp_path / "in.mp4"), out, profiles["youtube_1080p"], allow_upscale=True)
    assert has(out) is True


def test_to_edit_profile_builds_project_contract_with_explicit_human_inputs():
    to_edit = require("finish_ops", "to_edit_profile")
    profiles = require("finish_ops", "PROFILES")
    clock = require("common", "ClockRate")
    edit = to_edit(profiles["shorts_vertical"], fps=clock(num=30, den=1), channels=2, tolerance_lu=1.0)
    assert (edit.width, edit.height, edit.sample_rate, edit.channels) == (1080, 1920, 48000, 2)
    assert (edit.container, edit.video_codec, edit.audio_codec) == ("mp4", "h264", "aac")
    assert edit.loudness.integrated_lufs == -14.0 and edit.loudness.tolerance_lu == 1.0
    assert edit.loudness.max_true_peak_dbtp == -1.0


def test_to_edit_profile_refuses_when_size_unverified():
    to_edit = require("finish_ops", "to_edit_profile")
    profiles = require("finish_ops", "PROFILES")
    clock = require("common", "ClockRate")
    with pytest.raises(require("errors", "ContractError")):
        to_edit(profiles["master_prores"], fps=clock(num=24, den=1), channels=2, tolerance_lu=1.0)


def test_quality_submission_accepts_finish_evidence_and_stays_optional():
    fields = require("quality_models", "QualitySubmission").model_fields
    assert "finish_evidence" in fields and fields["finish_evidence"].default == ()


@needs_ffmpeg
def test_measure_quality_identical_is_perfect_and_degraded_is_lower(tmp_path):
    measure = require("finish_ops", "measure_quality")
    ref = clip(tmp_path / "ref.mp4", "320x240")
    same = measure(ref, ref)
    assert same.measurements["ssim"] >= 0.999 and same.measurements["psnr"] >= 50
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(ref), "-c:v", "libx264", "-crf", "45",
                    str(tmp_path / "bad.mp4")], check=True)
    bad = measure(ref, tmp_path / "bad.mp4")
    assert bad.measurements["ssim"] < same.measurements["ssim"]
    assert bad.input_sha256 == sha(ref) and bad.output_sha256 == sha(tmp_path / "bad.mp4")


@needs_ffmpeg
def test_measure_quality_scales_distorted_to_reference_size(tmp_path):
    measure = require("finish_ops", "measure_quality")
    ref = clip(tmp_path / "ref.mp4", "320x240")
    small = tmp_path / "small.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(ref), "-vf", "scale=160:120", str(small)], check=True)
    assert 0 < measure(ref, small).measurements["ssim"] <= 1


@needs_ffmpeg
def test_verify_quality_enforces_thresholds_and_never_passes_missing_vmaf(tmp_path):
    measure, verify = require("finish_ops", "measure_quality"), require("finish_ops", "verify_quality")
    ref = clip(tmp_path / "ref.mp4")
    result = measure(ref, ref)
    verify(result, min_ssim=0.99, min_psnr=40.0)
    error = require("errors", "ContractError")
    with pytest.raises(error):
        verify(measure(ref, ref).model_copy(update={"measurements": {"ssim": 0.5, "psnr": 20.0}}),
               min_ssim=0.9, min_psnr=30.0)
    if "vmaf" not in result.measurements:
        with pytest.raises(error):
            verify(result, min_vmaf=90.0)


OTIO_PY = Path.home() / ".local/share/postproduction-otio/bin/python"
needs_otio = pytest.mark.skipif(not OTIO_PY.exists(), reason="OTIO python env absent")


def cutlist(path: Path, **changes) -> Path:
    import json
    data = {"name": "cut", "fps": 24, "clips": [
        {"name": "a", "media": "media/a.mp4", "media_frames": 100, "start_frame": 10, "frames": 30},
        {"name": "b", "media": "media/b.mp4", "media_frames": 60, "start_frame": 0, "frames": 48}]} | changes
    path.write_text(json.dumps(data))
    return path


@needs_otio
def test_export_otio_roundtrips_through_real_library(tmp_path):
    export = require("finish_ops", "export_otio")
    src = cutlist(tmp_path / "cuts.json")
    result = export(src, tmp_path / "cut.otio")
    assert result.input_sha256 == sha(src) and result.output_sha256 == sha(tmp_path / "cut.otio")
    assert result.measurements == {"clips": 2.0, "total_frames": 78.0, "roundtrip_equal": 1.0}


@needs_otio
def test_export_otio_rejects_invalid_cutlist_and_never_claims_roundtrip(tmp_path):
    export, error = require("finish_ops", "export_otio"), require("errors", "ContractError")
    bad = cutlist(tmp_path / "bad.json", clips=[{"name": "a", "media": "m.mp4", "media_frames": 10,
                                                 "start_frame": 8, "frames": 5}])
    with pytest.raises(error):
        export(bad, tmp_path / "bad.otio")


def test_export_otio_without_otio_python_is_an_environment_error(tmp_path):
    export, error = require("finish_ops", "export_otio"), require("errors", "ContractError")
    src = cutlist(tmp_path / "cuts.json")
    with pytest.raises(error):
        export(src, tmp_path / "x.otio", python=tmp_path / "no-such-python")


VMAF_FFMPEG = Path.home() / ".local/share/postproduction-ffmpeg/ffmpeg"


@pytest.mark.skipif(not VMAF_FFMPEG.exists(), reason="libvmaf ffmpeg absent")
def test_measure_quality_reports_vmaf_with_user_local_ffmpeg(tmp_path):
    measure, verify = require("finish_ops", "measure_quality"), require("finish_ops", "verify_quality")
    ref = clip(tmp_path / "ref.mp4", "320x240")
    good = measure(ref, ref)
    assert good.measurements["vmaf"] >= 95
    verify(good, min_vmaf=90.0)
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(ref), "-c:v", "libx264", "-crf", "50",
                    str(tmp_path / "bad.mp4")], check=True)
    bad = measure(ref, tmp_path / "bad.mp4")
    assert bad.measurements["vmaf"] < good.measurements["vmaf"]
    with pytest.raises(require("errors", "ContractError")):
        verify(bad, min_vmaf=99.9)


def test_youtube_profiles_carry_documented_half_second_gop():
    profiles = require("finish_ops", "PROFILES")
    assert profiles["youtube_1080p"].keyframe_seconds == 0.5
    assert profiles["shorts_vertical"].keyframe_seconds == 0.5


@needs_ffmpeg
def test_encode_delivery_measures_keyframe_interval_and_verify_enforces_it(tmp_path):
    encode, verify = require("finish_ops", "encode_delivery"), require("finish_ops", "verify_keyframes")
    profiles = require("finish_ops", "PROFILES")
    src = tmp_path / "long.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=320x240:r=30:d=6",
                    "-f", "lavfi", "-i", "sine=f=440:d=6:r=48000", "-c:v", "libx264", "-g", "300",
                    "-c:a", "aac", "-shortest", str(src)], check=True)
    result = encode(src, tmp_path / "o.mp4", profiles["youtube_1080p"], allow_upscale=True)
    assert 0 < result.measurements["max_keyframe_interval"] <= 0.5 + 1 / 30 + 1e-6
    verify(result, 0.5)
    plain = tmp_path / "plain.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(src), "-c:v", "libx264", "-g", "300", "-c:a", "copy",
                    str(plain)], check=True)
    measured = require("finish_ops", "measure_keyframes")(plain)
    assert measured > 2.0
    with pytest.raises(require("errors", "ContractError")):
        verify(result.model_copy(update={"measurements": {"max_keyframe_interval": measured}}), 0.5)


@needs_ffmpeg
def test_encode_delivery_records_video_bitrate_without_gating(tmp_path):
    encode = require("finish_ops", "encode_delivery")
    profiles = require("finish_ops", "PROFILES")
    result = encode(clip(tmp_path / "in.mp4"), tmp_path / "o.mp4", profiles["reels_vertical"], allow_upscale=True)
    assert result.measurements["video_kbps"] > 0
    assert "max_keyframe_interval" not in result.measurements


@pytest.mark.parametrize("mode,platform,expected", [
    ("letterbox_16x9", None, ("shorts_vertical",)),
    ("native_9x16", "youtube_shorts", ("shorts_vertical",)),
    ("native_9x16", "ig_reels", ("reels_vertical",)),
    ("letterbox_16x9", "tiktok", ("tiktok_vertical",)),
    ("dual", None, ("youtube_1080p", "shorts_vertical")),
    (None, None, ()),
])
def test_delivery_profile_ids_follow_vertical_mode(mode, platform, expected):
    fn = require("finish_ops", "delivery_profile_ids")
    assert fn(mode, platform) == expected
    assert all(pid in require("finish_ops", "PROFILES") for pid in expected)


def test_delivery_profile_ids_reject_unknown_mode():
    with pytest.raises(ValueError):
        require("finish_ops", "delivery_profile_ids")("crop", None)


@pytest.mark.parametrize("src_size,expected", [
    ((854, 480), (1920, 1080)),
    ((832, 480), (1920, 1080)),
    ((1280, 720), (1920, 1080)),
    ((480, 854), (1080, 1920)),
    ((480, 832), (1080, 1920)),
    ((720, 1280), (1080, 1920)),
    ((480, 480), (1080, 1080)),
])
def test_target_1080p_size_preserves_aspect_and_hits_1080_short_edge(src_size, expected):
    target_fn = require("finish_ops", "target_1080p_size")
    assert target_fn(*src_size) == expected


@needs_ffmpeg
def test_upscale_video_defaults_to_1080p_and_records_evidence(tmp_path):
    upscale = require("finish_ops", "upscale_video")
    evidence_status = require("finish_evidence", "evidence_status")
    verdict = require("quality_models", "QualityVerdict")

    src_land = clip(tmp_path / "in_480p.mp4", "854x480")
    out_land = tmp_path / "out_1080p.mp4"
    res_land = upscale(src_land, out_land)
    assert res_land.op == "upscale"
    assert probe(out_land, "width,height") == "1920,1080"
    assert res_land.measurements["width"] == 1920.0
    assert res_land.measurements["height"] == 1080.0
    assert res_land.measurements["upscaled_to_1080p"] == 1.0
    assert evidence_status((res_land,), frozenset({res_land.input_sha256})) == verdict.PASS

    src_port = clip(tmp_path / "in_480p_v.mp4", "480x854")
    out_port = tmp_path / "out_1080p_v.mp4"
    res_port = upscale(src_port, out_port)
    assert probe(out_port, "width,height") == "1080,1920"
    assert res_port.measurements["upscaled_to_1080p"] == 1.0



@needs_ffmpeg
def test_encode_delivery_blocks_silent_upscale_and_container_mismatch(tmp_path):
    encode = require("finish_ops", "encode_delivery")
    profiles = require("finish_ops", "PROFILES")
    error = require("errors", "ContractError")
    src = clip(tmp_path / "in.mp4", "854x480")
    with pytest.raises(error):  # 480p -> 1080p canvas without declaration
        encode(src, tmp_path / "o.mp4", profiles["youtube_1080p"])
    assert not (tmp_path / "o.mp4").exists() and not list(tmp_path.glob("*.part.*"))
    with pytest.raises(error):  # youtube profile into .mov
        encode(src, tmp_path / "o.mov", profiles["youtube_1080p"], allow_upscale=True)
    with pytest.raises(error):  # prores master into .mp4
        encode(src, tmp_path / "m.mp4", profiles["master_prores"])


@needs_ffmpeg
def test_encode_delivery_blocks_multi_track_and_silent_audio(tmp_path):
    encode = require("finish_ops", "encode_delivery")
    profiles = require("finish_ops", "PROFILES")
    error = require("errors", "ContractError")
    multi = tmp_path / "multi.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=320x240:r=24:d=2",
                    "-f", "lavfi", "-i", "sine=f=440:d=2:r=48000",
                    "-f", "lavfi", "-i", "sine=f=880:d=2:r=48000",
                    "-map", "0:v", "-map", "1:a", "-map", "2:a", "-c:v", "libx264", "-c:a", "aac",
                    "-shortest", str(multi)], check=True)
    with pytest.raises(error):
        encode(multi, tmp_path / "o.mp4", profiles["master_prores"])
    picked = encode(multi, tmp_path / "o.mov", profiles["master_prores"], audio_track=1)
    assert picked.measurements["audio_streams_in"] == 2
    assert picked.measurements["audio_streams_out"] == 1
    silent = tmp_path / "silent.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=320x240:r=24:d=2",
                    "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                    "-c:v", "libx264", "-c:a", "aac", "-shortest", str(silent)], check=True)
    with pytest.raises(error):
        encode(silent, tmp_path / "s.mov", profiles["master_prores"])
    ok = encode(silent, tmp_path / "s.mov", profiles["master_prores"], audio_policy="none")
    assert ok.details["profile_id"] == "master_prores"


@needs_ffmpeg
def test_encode_delivery_evidence_contract_and_mono_upmix(tmp_path):
    encode = require("finish_ops", "encode_delivery")
    profiles = require("finish_ops", "PROFILES")
    status = require("finish_evidence", "evidence_status")
    verdict = require("quality_models", "QualityVerdict")
    mono = tmp_path / "mono.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=1920x1080:r=24:d=1",
                    "-f", "lavfi", "-i", "sine=f=440:d=1:r=48000", "-ac", "1",
                    "-c:v", "libx264", "-c:a", "aac", "-shortest", str(mono)], check=True)
    result = encode(mono, tmp_path / "o.mp4", profiles["youtube_1080p"], crf=20)
    assert result.details["profile_id"] == "youtube_1080p"
    assert result.details["container"] == "mp4" and result.details["video_codec"] == "h264"
    assert result.measurements["channels_out"] == 2
    assert result.measurements["loudness_reverify_required"] == 1.0
    assert result.measurements["maxrate_kbps"] == 16000
    assert '"crf": 20' in result.details["overrides"]
    assert status((result,), frozenset({result.input_sha256})) == verdict.PASS
    fake = result.model_copy(update={"measurements": {**result.measurements, "width": 320.0}})
    assert status((fake,), frozenset({result.input_sha256})) == verdict.FAIL
    legacy = result.model_copy(update={"details": {}})
    assert status((legacy,), frozenset({result.input_sha256})) == verdict.UNVERIFIED
