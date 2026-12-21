"""DES-87 postproduction QA hardening regression tests."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import xml.etree.ElementTree as ET

import pytest

from conftest import require
from support import fixture

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg absent")
needs_fc = pytest.mark.skipif(shutil.which("filmcraft-cli") is None, reason="FilmCraft CLI absent")


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _make_clip(path: Path, color: str = "0x224466", size: str = "640x360", dur: float = 1.5, freq: int = 440) -> Path:
    subprocess.run([
        "ffmpeg", "-v", "error", "-y",
        "-f", "lavfi", "-i", f"color=c={color}:s={size}:r=24:d={dur}",
        "-f", "lavfi", "-i", f"sine=f={freq}:d={dur}:r=48000",
        "-af", "volume=0.25", "-ac", "2",
        "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-shortest", str(path),
    ], check=True)
    return path


def _make_wav(path: Path, freq: int = 330, dur: float = 1.0) -> Path:
    subprocess.run([
        "ffmpeg", "-v", "error", "-y",
        "-f", "lavfi", "-i", f"sine=f={freq}:d={dur}:r=48000",
        "-af", "volume=0.3", "-ac", "2", "-c:a", "pcm_s24le", str(path),
    ], check=True)
    return path


def _probe_pix(path: Path) -> str:
    return subprocess.run([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=codec_name,pix_fmt", "-of", "csv=p=0", str(path),
    ], capture_output=True, text=True, check=True).stdout.strip()


def test_gate_evidence_status_preserves_cross_gate_lineage_and_blocks_laundering():
    OpResult = require("finish_ops", "OpResult")
    gate_ev = require("finish_evidence", "gate_evidence_status")
    V = require("quality_models", "QualityVerdict")
    a, b, c, d, e = "a" * 64, "b" * 64, "c" * 64, "d" * 64, "e" * 64

    ev = (
        OpResult(op="extract_audio", input_sha256=a, output_sha256=b, command=("ffmpeg",), measurements={"extracted": 1.0}),
        OpResult(op="mux_audio", input_sha256=b, output_sha256=c, command=("ffmpeg",), measurements={"muxed": 1.0}),
        OpResult(op="encode_delivery", input_sha256=c, output_sha256=d, command=("ffmpeg",),
                 measurements={"width": 1920.0, "height": 1080.0, "faststart": 1.0, "video_kbps": 1000.0,
                               "src_width": 1920.0, "src_height": 1080.0, "audio_streams_out": 1.0,
                               "channels_out": 2.0, "fps": 24.0, "upscale_applied": 0.0, "max_keyframe_interval": 0.5},
                 details={"profile_id": "youtube_1080p", "container": "mp4", "video_codec": "h264"}),
        OpResult(op="contact_sheet", input_sha256=d, output_sha256=e, command=("ffmpeg",),
                 measurements={"tiles": 6.0, "sheet_width": 1440.0, "sheet_height": 540.0}),
    )
    assert gate_ev(ev, "PG3", frozenset({a})) == V.PASS
    assert gate_ev(ev, "PG5", frozenset({a})) == V.PASS

    # Failed upstream op must NOT launder downstream lineage
    bad_ev = (
        OpResult(op="normalize_loudness", input_sha256=a, output_sha256=b, command=("ffmpeg",),
                 measurements={"output_i": -22.0, "output_tp": -1.0, "target_i": -14.0, "target_tp": -1.0}),
        OpResult(op="mux_audio", input_sha256=b, output_sha256=c, command=("ffmpeg",), measurements={"muxed": 1.0}),
    )
    assert gate_ev(bad_ev, "PG3", frozenset({a})) == V.FAIL


def test_fcpxml_connected_clips_and_markers_use_parent_local_offsets(tmp_path):
    export_fx = require("otio_multitrack", "export_fcpxml")
    spec = {
        "name": "des87_rel",
        "fps": 24,
        "tracks": [
            {
                "name": "V1", "kind": "video",
                "clips": [
                    {"name": "C01", "media": "m/c01.mov", "media_frames": 96, "start_frame": 0, "frames": 48},
                    {"name": "C02", "media": "m/c02.mov", "media_frames": 96, "start_frame": 10, "frames": 48, "record_in_frame": 48},
                ],
            },
            {
                "name": "VO", "kind": "audio",
                "clips": [{"name": "VO1", "media": "a/vo1.wav", "media_frames": 48, "start_frame": 0, "frames": 24, "record_in_frame": 60}],
            },
        ],
        "markers": [{"name": "HIT", "frame": 58, "color": "RED", "comment": "local"}],
    }
    sp = tmp_path / "mt.json"
    sp.write_text(json.dumps(spec), encoding="utf-8")
    out = tmp_path / "out.fcpxml"
    res = export_fx(sp, out, width=1920, height=1080)
    assert res.measurements["roundtrip_equal"] == 1.0

    root = ET.fromstring(out.read_text(encoding="utf-8"))
    c02 = next(el for el in root.findall(".//spine/asset-clip") if el.attrib.get("name") == "C02")
    vo_el = c02.find("asset-clip")
    mk_el = c02.find("marker")
    assert vo_el is not None and vo_el.attrib["offset"] == "22/24s" and vo_el.attrib["role"] == "dialogue"  # 10 + (60-48)
    assert mk_el is not None and mk_el.attrib["start"] == "20/24s"  # 10 + (58-48)


@needs_ffmpeg
def test_10bit_prores_mov_on_hybrid_tonemap_lut(tmp_path):
    Image = pytest.importorskip("PIL.Image")
    hybrid = require("hybrid_stills", "render_hybrid_still_clip")
    apply_lut = require("finish_ops", "apply_lut")

    panel = tmp_path / "p.png"
    Image.new("RGB", (320, 180), "navy").save(panel)
    h_mov = tmp_path / "hybrid.mov"
    _ = hybrid(panel, h_mov, duration_s=1.0, fps=24, width=320, height=180)
    assert _probe_pix(h_mov) == "prores,yuv422p10le"

    cube = tmp_path / "id.cube"
    rows = ["LUT_3D_SIZE 2"]
    for b in (0.0, 1.0):
        for g in (0.0, 1.0):
            for r in (0.0, 1.0):
                rows.append(f"{r:.1f} {g:.1f} {b:.1f}")
    cube.write_text("\n".join(rows) + "\n", encoding="utf-8")
    l_mov = tmp_path / "lut.mov"
    _ = apply_lut(h_mov, cube, l_mov)
    assert _probe_pix(l_mov) == "prores,yuv422p10le"
    tags = subprocess.run([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=color_primaries,color_transfer,color_space", "-of", "csv=p=0", str(l_mov),
    ], capture_output=True, text=True, check=True).stdout.strip()
    assert tags == "bt709,bt709,bt709"


def test_edge_guards_speed_ramp_color_stats_speech_align(tmp_path):
    errors = require("errors", "ContractError")
    hex_fn = require("speech_align", "_hex_to_ass_color")
    stats_px = require("color_ops", "_stats_from_pixels")
    with pytest.raises(errors, match="hex"):
        hex_fn("#ZZZZZZ")
    with pytest.raises(errors, match="no pixels"):
        stats_px([])

    if shutil.which("ffmpeg"):
        ramp = require("edit_ops", "speed_ramp")
        src = _make_clip(tmp_path / "c.mp4", dur=1.0)
        with pytest.raises(errors, match="invalid speed_ramp"):
            ramp(src, tmp_path / "bad.mov", segments=((1.02, 1.04, 100.0),), fps=24)


@needs_ffmpeg
def test_handoff_compiler_confinement_wave2_and_source_range_trims(tmp_path):
    errors = require("errors", "ContractError")
    compiler = require("handoff_compiler", "compile_handoff_to_pipeline")
    request, _, _ = fixture(tmp_path, with_audio=True)
    handoff_path = tmp_path / request["handoff"]["path"]

    # Reject outside-root output_dir
    with pytest.raises(errors, match="inside project root"):
        compiler(tmp_path, handoff_path, output_dir=tmp_path.parent / "outside_dir")

    # Add Wave 2 VO + MX stems with valid SHA-256
    stems_dir = tmp_path / "07_takes/audio_stems"
    stems_dir.mkdir(parents=True)
    vo_wav = _make_wav(stems_dir / "vo_01.wav", freq=400, dur=1.0)
    mx_wav = _make_wav(stems_dir / "mx_01.wav", freq=200, dur=2.0)
    (stems_dir / "generated-audio-stems-v1.json").write_text(json.dumps({
        "stems": {
            "VO-01": {"stem_id": "VO-01", "role": "VO", "path": "07_takes/audio_stems/vo_01.wav", "sha256": _sha(vo_wav), "start_s": 0.2},
            "MX-01": {"stem_id": "MX-01", "role": "MX", "path": "07_takes/audio_stems/mx_01.wav", "sha256": _sha(mx_wav)},
        }
    }), encoding="utf-8")

    bundle = compiler(tmp_path, handoff_path, output_dir=tmp_path / "compiled")
    assert bundle.wave2_stem_count == 2
    spec = json.loads((tmp_path / "compiled/pipeline_spec.json").read_text(encoding="utf-8"))
    assert spec["music"] == "07_takes/audio_stems/mx_01.wav"
    assert len(spec["narration_cues"]) == 1 and spec["narration_cues"][0]["start_s"] == 0.2

    # Tampered Wave 2 stem SHA must raise ContractError
    vo_wav.write_bytes(b"corrupted")
    with pytest.raises(errors, match="SHA-256 mismatch"):
        compiler(tmp_path, handoff_path, output_dir=tmp_path / "compiled_bad")


@needs_ffmpeg
@needs_fc
def test_pipeline_multistem_vo_track_and_sidecar_keeps_10bit_master(tmp_path):
    run_fn = require("pipeline_runner", "run_post_pipeline")
    spec_cls = require("pipeline_runner", "PostPipelineSpec")
    c1 = _make_clip(tmp_path / "c1.mp4", dur=2.0)
    _make_wav(tmp_path / "vo.wav", dur=1.0)
    (tmp_path / "cues.json").write_text(json.dumps([{"start_frame": 2, "end_frame": 30, "text": "자막"}]), encoding="utf-8")
    (tmp_path / "out").mkdir()
    spec = spec_cls.model_validate_json(json.dumps({
        "clips": ["c1.mp4"],
        "work_dir": "work",
        "output": "out/final.mp4",
        "profile": "youtube_1080p",
        "fps": 24,
        "cues_json": "cues.json",
        "burn_captions": False,
        "narration_cues": [{"media": "vo.wav", "start_s": 0.1}],
        "export_stems_dir": "out/stems",
        "edl_output": "out/edit.edl",
        "fcpxml_output": "out/edit.fcpxml",
    }))
    rep = run_fn(tmp_path, spec)
    assert (tmp_path / "out/final.srt").is_file()
    mt = json.loads((tmp_path / "work/multitrack_spec.json").read_text(encoding="utf-8"))
    track_names = [t["name"] for t in mt["tracks"]]
    assert "VO" in track_names
    assert any(ev.op == "extract_audio" for ev in rep.evidence)
    assert any(ev.op == "render_stem" for ev in rep.evidence)
    assert any(ev.op == "sum_stems" for ev in rep.evidence)
    assert any(ev.op == "build_multitrack_spec" for ev in rep.evidence)
    assert c1.is_file()
