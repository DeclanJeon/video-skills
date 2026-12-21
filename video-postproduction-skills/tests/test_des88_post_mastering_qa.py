"""DES-88 postproduction mastering, lineage, FfmpegNativeBackend, Bezier ramp & NLE regression tests."""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from pydantic import ValidationError

from conftest import require
from support import fixture

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg absent")


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _make_clip(path: Path, color: str = "0x224466", size: str = "640x360", dur: float = 2.0, freq: int = 440, with_audio: bool = True) -> Path:
    cmd = [
        "ffmpeg", "-v", "error", "-y",
        "-f", "lavfi", "-i", f"color=c={color}:s={size}:r=24:d={dur}",
    ]
    if with_audio:
        cmd += ["-f", "lavfi", "-i", f"sine=f={freq}:d={dur}:r=48000", "-af", "volume=0.25", "-ac", "2"]
    cmd += ["-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p"]
    if with_audio:
        cmd += ["-c:a", "aac", "-shortest"]
    cmd += [str(path)]
    subprocess.run(cmd, check=True)
    return path


def _make_wav(path: Path, freq: int = 330, dur: float = 1.0, vol: float = 0.25) -> Path:
    subprocess.run([
        "ffmpeg", "-v", "error", "-y",
        "-f", "lavfi", "-i", f"sine=f={freq}:d={dur}:r=48000",
        "-af", f"volume={vol}", "-ac", "2", "-c:a", "pcm_s24le", str(path),
    ], check=True)
    return path


def test_finish_spec_detect_silences_and_multi_input_lineage_gate():
    FinishSpec = require("cli_finish", "FinishSpec")
    fs = FinishSpec(op="detect_silences", source="in.mp4")
    assert fs.output is None

    OpResult = require("finish_ops", "OpResult")
    gate_ev = require("finish_evidence", "gate_evidence_status")
    V = require("quality_models", "QualityVerdict")
    v_sha, a_bad, a_ok, mux_sha, enc_sha = "1" * 64, "2" * 64, "3" * 64, "4" * 64, "5" * 64

    ev = (
        OpResult(op="normalize_loudness", input_sha256=v_sha, output_sha256=a_bad, command=("ffmpeg",),
                 measurements={"output_i": -24.0, "output_tp": -1.0, "target_i": -14.0, "target_tp": -1.0}),
        OpResult(op="mux_audio", input_sha256=v_sha, output_sha256=mux_sha, command=("ffmpeg",),
                 measurements={"muxed": 1.0}, details={"extra_input_sha256s": a_bad}),
        OpResult(op="encode_delivery", input_sha256=mux_sha, output_sha256=enc_sha, command=("ffmpeg",),
                 measurements={"width": 1920.0, "height": 1080.0, "faststart": 1.0, "video_kbps": 1000.0,
                               "src_width": 1920.0, "src_height": 1080.0, "audio_streams_out": 1.0,
                               "channels_out": 2.0, "fps": 24.0, "upscale_applied": 0.0, "max_keyframe_interval": 0.5},
                 details={"profile_id": "youtube_1080p", "container": "mp4", "video_codec": "h264"}),
    )
    assert gate_ev(ev, "PG5", frozenset({v_sha})) == V.UNVERIFIED
    ev_ok = (
        OpResult(op="mux_audio", input_sha256=v_sha, output_sha256=mux_sha, command=("ffmpeg",),
                 measurements={"muxed": 1.0}, details={"extra_input_sha256s": a_ok}),
    )
    assert gate_ev(ev_ok, "PG3", frozenset({v_sha, a_ok})) == V.PASS


def test_motion_inserts_stat_rollup_prefers_metric_over_year():
    anim = require("motion_inserts", "_animate_stat_title")
    rolled = anim("2026년 매출 92% 달성", 0.1)
    assert rolled.startswith("2026년 매출 "), rolled
    assert "92%" not in rolled and "%" in rolled


def test_fcpxml_gap_audio_asset_schema_and_project_root_uri(tmp_path):
    export_fx = require("otio_multitrack", "export_fcpxml")
    proj_root = tmp_path / "proj"
    proj_root.mkdir()
    spec = {
        "name": "des88_fx",
        "fps": 24,
        "tracks": [
            {
                "name": "V1", "kind": "video",
                "clips": [
                    {"name": "A01", "media": "m/a01.mov", "media_frames": 48, "start_frame": 0, "frames": 48},
                    {"name": "A02", "media": "m/a02.mov", "media_frames": 48, "start_frame": 0, "frames": 48, "record_in_frame": 72},
                ],
            },
            {
                "name": "V2", "kind": "video",
                "clips": [{"name": "BR_PAST", "media": "m/br.mov", "media_frames": 24, "start_frame": 0, "frames": 24, "record_in_frame": 140}],
            },
            {
                "name": "MX", "kind": "audio",
                "clips": [{"name": "BGM", "media": "a/bgm.wav", "media_frames": 96, "start_frame": 0, "frames": 96}],
            },
        ],
    }
    sp = tmp_path / "mt.json"
    sp.write_text(json.dumps(spec), encoding="utf-8")
    out = tmp_path / "out.fcpxml"
    _ = export_fx(sp, out, width=1920, height=1080, project_root=proj_root)
    root = ET.fromstring(out.read_text(encoding="utf-8"))
    assert len(root.findall(".//spine/gap")) >= 2
    spine = root.find(".//spine")
    assert spine is not None
    assert all("lane" not in child.attrib for child in spine)
    aud_asset = next(a for a in root.findall(".//resources/asset") if a.attrib.get("hasVideo") == "0")
    assert "format" not in aud_asset.attrib and aud_asset.attrib.get("audioRate") == "48000"
    v_rep = root.find(".//resources/asset/media-rep")
    assert v_rep is not None and str(proj_root.resolve()) in v_rep.attrib["src"]


@needs_ffmpeg
def test_pipeline_480p_upscale_4stem_gain_sync_and_separate_silent_dx(tmp_path):
    run_fn = require("pipeline_runner", "run_post_pipeline")
    spec_cls = require("pipeline_runner", "PostPipelineSpec")
    verify_sum = require("finish_ops", "verify_stem_sum")

    # 1) 480p clip + 4-stem + normalize_lufs=-14 -> Stage 5 upscale runs & delivered stems match master
    _make_clip(tmp_path / "c1.mp4", size="640x360", dur=2.0, freq=440)
    _make_wav(tmp_path / "vo.wav", dur=1.2, freq=330, vol=0.20)
    _make_wav(tmp_path / "fx.wav", dur=0.5, freq=880, vol=0.18)
    _make_wav(tmp_path / "mx.wav", dur=2.0, freq=220, vol=0.15)
    (tmp_path / "cues.json").write_text(json.dumps([{"start_frame": 2, "end_frame": 30, "text": "자막"}]), encoding="utf-8")
    (tmp_path / "out").mkdir()
    spec = spec_cls.model_validate_json(json.dumps({
        "clips": ["c1.mp4"],
        "work_dir": "work1",
        "output": "out/master.mp4",
        "profile": "youtube_1080p",
        "fps": 24,
        "upscale_1080p": True,
        "cues_json": "cues.json",
        "burn_captions": False,
        "polish_dialogue": True,
        "narration_cues": [{"media": "vo.wav", "start_s": 0.1}],
        "sfx_cues": [{"media": "fx.wav", "start_s": 0.4}],
        "music": "mx.wav",
        "normalize_lufs": -14.0,
        "export_stems_dir": "out/stems",
    }))
    rep = run_fn(tmp_path, spec)
    assert "upscale_1080p" in rep.stage_names
    assert any(ev.op == "upscale" for ev in rep.evidence)
    assert any(ev.op == "caption_sidecar" for ev in rep.evidence)
    assert (tmp_path / "out/master.srt").is_file()
    delivered_stems = tuple(tmp_path / s for s in rep.stems)
    assert len(delivered_stems) == 4
    master_wav = tmp_path / "master_check.wav"
    subprocess.run([
        "ffmpeg", "-v", "error", "-y", "-i", str(tmp_path / "out/master.mp4"),
        "-vn", "-c:a", "pcm_f32le", "-ar", "48000", "-ac", "2", str(master_wav),
    ], check=True)
    # Linear sum of scaled stems agrees closely with delivered mix before AAC codec loss
    sum_res = verify_sum(delivered_stems, tmp_path / "work1/stems_sum.wav")
    assert sum_res.measurements["residual_db"] <= -40.0

    # 2) Silent DX take (separate/previs_v2v) + VO/MX does NOT crash dialogue_chain
    _make_clip(tmp_path / "sil.mp4", size="640x360", dur=2.0, with_audio=False)
    spec2 = spec_cls.model_validate_json(json.dumps({
        "clips": ["sil.mp4"],
        "work_dir": "work2",
        "output": "out/sep_master.mp4",
        "profile": "youtube_1080p",
        "fps": 24,
        "polish_dialogue": True,
        "narration_cues": [{"media": "vo.wav", "start_s": 0.1}],
        "music": "mx.wav",
        "normalize_lufs": -14.0,
    }))
    rep2 = run_fn(tmp_path, spec2)
    assert (tmp_path / rep2.output).is_file()


@needs_ffmpeg
def test_bezier_speed_ramp_exact_frames_speech_align_and_color_scopes(tmp_path):
    edit_ops = require("edit_ops", "speed_ramp")
    sa = require("speech_align", "align_script_to_speech")
    subs = require("subtitles", "lint_subtitles")
    co = require("color_ops", "render_color_scopes")
    errors = require("errors", "ContractError")

    src = _make_clip(tmp_path / "in2s.mp4", size="320x180", dur=2.0, freq=330)
    ramp_out = tmp_path / "ramp.mov"
    sr_op = edit_ops(src, ramp_out, segments=((0.0, 1.0, 200.0), (1.0, 2.0, 50.0)), fps=24, curve="bezier")
    probe = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-count_frames", "-show_streams", "-of", "json", str(ramp_out)
    ]))
    vs = next(s for s in probe["streams"] if s["codec_type"] == "video")
    aus = next(s for s in probe["streams"] if s["codec_type"] == "audio")
    actual_f = int(vs.get("nb_read_frames") or vs.get("nb_frames") or 0)
    assert actual_f == int(sr_op.measurements["frames"]) == 60
    assert abs(float(vs["duration"]) - float(aus["duration"])) * 1000.0 <= 15.0

    # align_script_to_speech merges tight short lines or rejects cleanly; never emits <MIN_SECONDS cues
    sp1s = _make_wav(tmp_path / "sp1s.wav", dur=1.0, freq=440)
    cues = sa(sp1s, ("하나", "둘", "셋"), fps=24)
    assert not any(i.kind == "min_duration" for i in subs(cues, fps=24))

    # smart_reframe_vertical blocks landscape targets
    reframe = require("edit_ops", "smart_reframe_vertical")
    with pytest.raises(errors, match="portrait target"):
        reframe(src, tmp_path / "bad_rf.mov", target_w=640, target_h=360)

    # render_color_scopes measures the exact requested sample_time_s frame
    p1 = _make_clip(tmp_path / "red.mp4", color="0xff2222", size="320x180", dur=1.0)
    p2 = _make_clip(tmp_path / "blk.mp4", color="0x050510", size="320x180", dur=1.0)
    two = tmp_path / "two.mp4"
    subprocess.run([
        "ffmpeg", "-v", "error", "-y", "-i", str(p1), "-i", str(p2),
        "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]", "-map", "[v]", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(two),
    ], check=True)
    r_early = co(two, tmp_path / "s1.png", sample_time_s=0.2)
    r_late = co(two, tmp_path / "s2.png", sample_time_s=1.6)
    assert r_early.measurements["luma_mean"] > r_late.measurements["luma_mean"] + 15.0


@needs_ffmpeg
def test_ffmpeg_backend_capability_and_no_synthetic_fallback(tmp_path):
    request, production, _ = fixture(tmp_path, with_audio=True)
    proj_path = tmp_path / "project.json"
    proj_path.write_text(json.dumps({"production": production.model_dump(mode="json")}), encoding="utf-8")
    verified = require("intake", "load_intake")(tmp_path, tmp_path / "request.json", proj_path)
    timeline = require("timeline", "build_timeline")(verified)
    state = require("state_models", "PostState")(intake=verified, timelines=(timeline,))
    store = require("ledger", "PostStore")(proj_path)
    store.initialize(state)
    order = require("work_models", "WorkOrder").model_validate_json(json.dumps({
        "id": "FF-CAP", "domain": "finishing", "branch": "main", "backend": "ffmpeg",
        "source_refs": [s.source.model_dump() for s in verified.sources],
        "output": "renders/ff_cap.mp4",
    }))
    backend = require("backends.ffmpeg_backend", "FfmpegNativeBackend")(store, tmp_path / "ff-work")
    cap = backend.inspect()
    packet = backend.prepare(order, cap, verified.authority)
    plan = require("backends.ffmpeg_backend", "FfmpegPlan").model_validate_json(packet.payload)
    assert plan.capability is not None and plan.capability.tool == "ffmpeg"

    # Missing source must fail closed instead of fabricating synthetic.mp4
    for s in verified.sources:
        (tmp_path / s.asset.path).unlink()
    errors = require("errors", "ContractError")
    with pytest.raises(errors, match="missing"):
        backend.execute(packet)
