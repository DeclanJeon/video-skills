"""Executable verification for DES-85 postproduction engine upgrades."""
import json
from pathlib import Path
import shutil
import subprocess

import pytest
from typer.testing import CliRunner

from conftest import require
from support import fixture

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg absent")
OTIO_PY = Path.home() / ".local/share/postproduction-otio/bin/python"
needs_otio = pytest.mark.skipif(not OTIO_PY.exists(), reason="OpenTimelineIO venv absent")


def _make_clip(path: Path, color: str = "0x225588", size: str = "640x360", dur: float = 2.0, freq: int = 440) -> Path:
    subprocess.run([
        "ffmpeg", "-v", "error", "-y",
        "-f", "lavfi", "-i", f"color=c={color}:s={size}:r=24:d={dur}",
        "-f", "lavfi", "-i", f"sine=f={freq}:d={dur}:r=48000",
        "-af", "volume=0.25", "-ac", "2",
        "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-shortest", str(path),
    ], check=True)
    return path


def _make_wav(path: Path, freq: int = 220, dur: float = 2.0) -> Path:
    subprocess.run([
        "ffmpeg", "-v", "error", "-y",
        "-f", "lavfi", "-i", f"sine=f={freq}:d={dur}:r=48000",
        "-af", "volume=0.35", "-ac", "2", "-c:a", "pcm_s24le", str(path),
    ], check=True)
    return path


def _has_audio(path: Path) -> bool:
    out = subprocess.run([
        "ffprobe", "-v", "error", "-select_streams", "a",
        "-show_entries", "stream=index", "-of", "csv=p=0", str(path),
    ], capture_output=True, text=True, check=True).stdout.strip()
    return bool(out)


def _duration(path: Path) -> float:
    out = subprocess.run([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "csv=p=0", str(path),
    ], capture_output=True, text=True, check=True).stdout.strip()
    return float(out)


@needs_ffmpeg
def test_camera_zoom_fix_preserves_audio_and_apply_trims_guards_speech(tmp_path):
    zoom_fix = require("edit_ops", "camera_zoom_fix")
    apply_trims = require("edit_ops", "apply_approved_trims")
    errors = require("errors", "ContractError")

    src = _make_clip(tmp_path / "src.mp4", dur=3.0)
    zoomed = tmp_path / "zoomed.mov"
    res_z = zoom_fix(src, zoomed, scale=1.2, fps=24)
    assert res_z.measurements["zoom_applied"] == 1.0
    assert res_z.measurements["has_audio"] == 1.0
    assert _has_audio(zoomed)

    # Protected speech intersection must be rejected
    with pytest.raises(errors, match="protected_speech_ranges"):
        apply_trims(src, tmp_path / "blocked.mov", remove_ranges=((1.0, 2.0),), fps=24, protected_ranges=((0.8, 1.5),))

    trimmed = tmp_path / "trimmed.mov"
    res_t = apply_trims(src, trimmed, remove_ranges=((1.0, 2.0),), fps=24, protected_ranges=((0.0, 0.5), (2.5, 3.0)))
    assert res_t.measurements["kept_segments"] == 2.0
    assert res_t.measurements["saved_s"] == pytest.approx(1.0, abs=0.1)
    assert 1.8 <= _duration(trimmed) <= 2.2
    assert _has_audio(trimmed)


@needs_ffmpeg
def test_hybrid_still_clip_renders_non_silent_bt709_video(tmp_path):
    Image = pytest.importorskip("PIL.Image")
    render_still = require("hybrid_stills", "render_hybrid_still_clip")
    panel = tmp_path / "panel.png"
    Image.new("RGB", (640, 360), "teal").save(panel)
    out = tmp_path / "still_out.mp4"
    res = render_still(panel, out, duration_s=1.5, fps=24, width=640, height=360, motion="push_in", ink_contrast=True)
    assert res.measurements["frames"] == 36.0
    assert out.is_file() and _has_audio(out)
    tags = subprocess.run([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=color_primaries,color_transfer,color_space", "-of", "csv=p=0", str(out),
    ], capture_output=True, text=True, check=True).stdout.strip()
    assert tags == "bt709,bt709,bt709"


@needs_ffmpeg
def test_motion_insert_enforces_reading_hold_and_composites_alpha_plate(tmp_path):
    mi = require("motion_inserts", "render_motion_insert")
    comp = require("motion_inserts", "composite_motion_insert")
    req_hold = require("motion_inserts", "required_hold_s")
    errors = require("errors", "ContractError")

    assert req_hold("lower_third", "김민수", "감독") >= 3.0
    with pytest.raises(errors, match="reading-hold"):
        mi(tmp_path / "too_short.png", archetype="lower_third", title="김민수", duration_s=0.5)

    preview = tmp_path / "card.png"
    res_p = mi(preview, archetype="checklist", title="검수", items=("음향", "색감"), width=640, height=360)
    assert preview.is_file() and res_p.details["alpha"] == "straight_rgba"

    base = _make_clip(tmp_path / "base.mp4", size="640x360", dur=2.5)
    out = tmp_path / "with_insert.mp4"
    res_c = comp(base, out, archetype="keyword", title="핵심 포인트", subtitle="DES-85", start_s=0.3, duration_s=1.5)
    assert out.is_file() and _has_audio(out)
    assert res_c.details["archetype"] == "keyword"


def test_export_edl_pure_python_and_roundtrip_event_count(tmp_path):
    export_edl = require("otio_multitrack", "export_edl")
    parse_edl = require("otio_multitrack", "parse_edl_events")
    spec = {
        "name": "des85_edit",
        "fps": 24,
        "tracks": [
            {
                "name": "V1", "kind": "video",
                "clips": [
                    {"name": "C01", "media": "m/c01.mp4", "media_frames": 100, "start_frame": 0, "frames": 48},
                    {"name": "C02", "media": "m/c02.mp4", "media_frames": 100, "start_frame": 12, "frames": 36},
                ],
                "transitions": [{"after_clip_index": 0, "name": "SMPTE_Dissolve", "in_offset_frames": 4, "out_offset_frames": 4}],
            },
            {
                "name": "DX", "kind": "audio",
                "clips": [{"name": "DX01", "media": "a/dx01.wav", "media_frames": 100, "start_frame": 0, "frames": 84}],
            },
        ],
        "markers": [{"name": "HOOK", "frame": 12, "color": "RED", "comment": "opening beat"}],
    }
    sp = tmp_path / "mt.json"
    sp.write_text(json.dumps(spec), encoding="utf-8")
    edl = tmp_path / "out.edl"
    res = export_edl(sp, edl)
    assert res.measurements["roundtrip_equal"] == 1.0
    assert res.measurements["events"] == 3.0
    events = parse_edl(edl)
    assert len(events) == 3 and events[1]["edit"] == "D"
    assert "MARKER:" in edl.read_text(encoding="utf-8")


@needs_otio
def test_export_otio_multitrack_roundtrips_real_library(tmp_path):
    export_mt = require("otio_multitrack", "export_otio_multitrack")
    spec = {
        "name": "des85_otio",
        "fps": 24,
        "tracks": [
            {
                "name": "V1", "kind": "video",
                "clips": [
                    {"name": "C01", "media": "m/c01.mp4", "media_frames": 100, "start_frame": 0, "frames": 48},
                    {"name": "C02", "media": "m/c02.mp4", "media_frames": 100, "start_frame": 0, "frames": 48},
                ],
                "transitions": [{"after_clip_index": 0, "name": "SMPTE_Dissolve", "in_offset_frames": 4, "out_offset_frames": 4}],
            },
            {
                "name": "MX", "kind": "audio",
                "clips": [{"name": "BGM", "media": "a/bgm.wav", "media_frames": 200, "start_frame": 0, "frames": 96}],
            },
        ],
        "markers": [{"name": "DROP", "frame": 48, "color": "GREEN", "comment": "beat drop"}],
    }
    sp = tmp_path / "mt.json"
    sp.write_text(json.dumps(spec), encoding="utf-8")
    out = tmp_path / "edit.otio"
    res = export_mt(sp, out, python=OTIO_PY)
    assert res.measurements["tracks"] == 2.0
    assert res.measurements["clips"] == 3.0
    assert res.measurements["roundtrip_equal"] == 1.0


@needs_ffmpeg
def test_ffmpeg_native_backend_assembles_multi_segment_timeline(tmp_path):
    request, production, _ = fixture(tmp_path, with_audio=True)
    proj_path = tmp_path / "project.json"
    proj_path.write_text(json.dumps({"production": production.model_dump(mode="json")}), encoding="utf-8")
    intake = require("intake", "load_intake")(tmp_path, tmp_path / "request.json", proj_path)
    timeline = require("timeline", "build_timeline")(intake)
    state = require("state_models", "PostState")(intake=intake, timelines=(timeline,))
    store = require("ledger", "PostStore")(proj_path)
    store.initialize(state)
    order = require("work_models", "WorkOrder").model_validate_json(json.dumps({
        "id": "FF-FINISH", "domain": "finishing", "branch": "main", "backend": "ffmpeg",
        "source_refs": [s.source.model_dump() for s in intake.sources],
        "output": "renders/ff_finish.mp4",
    }))
    backend = require("backends.ffmpeg_backend", "FfmpegNativeBackend")(store, tmp_path / "ff-work")
    cap = backend.inspect()
    packet = backend.prepare(order, cap, intake.authority)
    plan = require("backends.ffmpeg_backend", "FfmpegPlan").model_validate_json(packet.payload)
    assert len(plan.segments) == 3
    with store.transaction(0) as tx:
        tx.state = require("jobs", "reserve_work")(tx.state, packet)
    receipt = backend.execute(packet)
    assert receipt.phase == "succeeded"
    obs = backend.observe(store.read_recorded().jobs[0])
    assert obs.technical_verified is True
    assert len(obs.mapping) == 3
    assert obs.frame_count >= 100


@needs_ffmpeg
def test_run_pipeline_cli_executes_end_to_end_10_stage_chain(tmp_path):
    cli = require("cli", "app")
    ev_status = require("finish_evidence", "evidence_status")
    verdict = require("quality_models", "QualityVerdict")

    c1 = _make_clip(tmp_path / "c1.mp4", color="0x224466", size="640x360", dur=2.0, freq=440)
    c2 = _make_clip(tmp_path / "c2.mp4", color="0x664422", size="640x360", dur=2.0, freq=550)
    _make_wav(tmp_path / "bgm.wav", freq=220, dur=2.0)
    (tmp_path / "out").mkdir()
    proj = tmp_path / "project.json"
    proj.write_text("{}", encoding="utf-8")
    spec = {
        "clips": ["c1.mp4", "c2.mp4"],
        "work_dir": "work",
        "output": "out/final.mp4",
        "profile": "youtube_1080p",
        "fps": 24,
        "clip_edits": {"c1.mp4": {"zoom_scale": 1.12}},
        "transitions": ["dissolve"],
        "color_balance": {"lift": [0.0, 0.01, 0.02], "gamma": [1.0, 1.0, 1.0], "gain": [1.02, 1.0, 0.98], "contrast": 1.05, "saturation": 1.0},
        "upscale_1080p": True,
        "inserts": [{"archetype": "keyword", "title": "완료", "start_s": 0.4, "duration_s": 1.2}],
        "music": "bgm.wav",
        "speech_ranges": [[0.2, 1.5]],
        "normalize_lufs": -14.0,
        "contact_sheet_png": "out/sheet.png",
        "safe_zone": "title_safe_16x9",
        "edl_output": "out/edit.edl",
    }
    sp = tmp_path / "pipeline.json"
    sp.write_text(json.dumps(spec), encoding="utf-8")
    res = CliRunner().invoke(cli, ["run-pipeline", str(proj), str(sp)])
    assert res.exit_code == 0, res.output
    rep = json.loads(res.stdout)
    assert (tmp_path / "out/final.mp4").is_file()
    assert (tmp_path / "out/sheet.png").is_file()
    assert (tmp_path / "out/edit.edl").is_file()
    assert "zoom_fix:0" in rep["stage_names"]
    assert "insert:keyword" in rep["stage_names"]
    assert "edl" in rep["stage_names"]
    op_res = tuple(require("finish_ops", "OpResult").model_validate_json(json.dumps(e)) for e in rep["evidence"])
    known = frozenset({e.input_sha256 for e in op_res})
    assert ev_status(op_res, known) == verdict.PASS
