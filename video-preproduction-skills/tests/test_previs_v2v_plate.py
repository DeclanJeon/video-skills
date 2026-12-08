"""DES-35 §4 R1-R8 / PV03-PV04: plate render wrapper and validation (no real Blender/ffmpeg)."""
import json
from pathlib import Path

import pytest

from previs_v2v.plate import (PlateRenderUnavailable, PlateSpec, check_plate, probe_video, render_plate)


def _probe_json(*, w=1280, h=720, fps="24/1", frames="120", audio=False):
    streams = [{"codec_type": "video", "width": w, "height": h, "r_frame_rate": fps, "nb_frames": frames}]
    if audio:
        streams.append({"codec_type": "audio"})
    return json.dumps({"streams": streams})


def runner_for(payload):
    return lambda cmd: (0, payload, "")


TARGET = PlateSpec(fps=24, frames=120, width=1280, height=720)


def test_probe_video_parses_ffprobe():
    spec = probe_video(Path("p.mp4"), runner=runner_for(_probe_json(audio=True)))
    assert (spec.fps, spec.frames, spec.width, spec.height, spec.has_audio) == (24, 120, 1280, 720, True)


def _codes(payload, max_clip_s=15):
    found = check_plate(Path("p.mp4"), TARGET, max_clip_s=max_clip_s, runner=runner_for(payload))
    return {f["code"] for f in found}


def test_check_plate_clean():
    assert _codes(_probe_json()) == set()


def test_check_plate_flags_each_code():
    assert "PLT01" in _codes(_probe_json(fps="30/1"))
    assert "PLT01" in _codes(_probe_json(w=1280, h=960))  # aspect 4:3 vs 16:9
    assert "PLT02" in _codes(_probe_json(frames="400"), max_clip_s=15)
    assert "PLT03" in _codes(_probe_json(w=640, h=360))
    assert "PLT04" in _codes(_probe_json(audio=True))


def test_portrait_plate_resolution_is_judged_by_long_and_short_side():
    portrait = PlateSpec(fps=24, frames=120, width=720, height=1280)
    ok = check_plate(Path("p.mp4"), portrait, max_clip_s=15, runner=runner_for(_probe_json(w=720, h=1280)))
    assert ok == []
    low = check_plate(Path("p.mp4"), portrait, max_clip_s=15, runner=runner_for(_probe_json(w=360, h=640)))
    assert {f["code"] for f in low} == {"PLT03"}


SPEC = {"fps": 24, "resolution": [1280, 720], "shots": [{"id": "SH01", "duration_frames": 120}]}


def test_render_plate_invokes_blender_then_ffmpeg_in_order(tmp_path):
    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps(SPEC), encoding="utf-8")
    adapter = tmp_path / "build_previs.py"
    adapter.write_text("# adapter", encoding="utf-8")
    calls = []

    def runner(cmd):
        calls.append(cmd)
        return 0, "", ""

    out = render_plate(spec, tmp_path / "out", shot_id="SH01", runner=runner, adapter=adapter, engine="adapter")
    assert out == tmp_path / "out" / "plate_SH01.mp4"
    blender, ffmpeg = calls
    assert blender[0] == "blender" and "--mode" in blender and blender[blender.index("--mode") + 1] == "sequence"
    assert blender[blender.index("--spec") + 1] == str(spec)
    assert ffmpeg[0] == "ffmpeg" and "-an" in ffmpeg and ffmpeg[ffmpeg.index("-framerate") + 1] == "24"
    assert ffmpeg[-1] == str(out)


def test_render_plate_unknown_shot_and_colab(tmp_path):
    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps(SPEC), encoding="utf-8")
    adapter = tmp_path / "a.py"
    adapter.write_text("#", encoding="utf-8")
    with pytest.raises(ValueError):
        render_plate(spec, tmp_path / "o", shot_id="NOPE", runner=lambda c: (0, "", ""), adapter=adapter)
    with pytest.raises(NotImplementedError):
        render_plate(spec, tmp_path / "o", shot_id="SH01", runner=lambda c: (0, "", ""), adapter=adapter,
                     host="colab-T4")


def test_render_plate_without_adapter_is_unavailable(tmp_path, monkeypatch):
    monkeypatch.delenv("BLENDER_PREVIS_SCRIPT", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps(SPEC), encoding="utf-8")
    with pytest.raises(PlateRenderUnavailable):
        render_plate(spec, tmp_path / "o", shot_id="SH01", runner=lambda c: (0, "", ""), engine="adapter")


def test_default_engine_is_bonedry_workbench_is_explicit_fallback(tmp_path):
    """DES-46: bonedry replaced Blender as the default plate engine; workbench/adapter survive as explicit fallbacks."""
    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps(SPEC), encoding="utf-8")
    fake = tmp_path / "fake-plateforge"
    fake.write_text("#!/bin/sh\n", encoding="utf-8")
    calls = []
    out = render_plate(spec, tmp_path / "out", shot_id="SH01", runner=lambda c: (calls.append(c), (0, "", ""))[1],
                       plateforge_bin=fake)
    assert calls[0][0].endswith("fake-plateforge") and calls[0][calls[0].index("--shot") + 1] == "SH01"
    assert out == tmp_path / "out" / "plate_SH01.mp4"
    calls.clear()
    render_plate(spec, tmp_path / "out2", shot_id="SH01", runner=lambda c: (calls.append(c), (0, "", ""))[1],
                 engine="workbench")
    blender = calls[0]
    assert blender[0] == "blender" and any(a.endswith("workbench_plate.py") for a in blender)
    assert "--mode" not in blender


def test_unknown_engine_rejected(tmp_path):
    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps(SPEC), encoding="utf-8")
    with pytest.raises(ValueError):
        render_plate(spec, tmp_path, shot_id="SH01", runner=lambda c: (0, "", ""), engine="cycles")


import shutil  # noqa: E402
import subprocess  # noqa: E402


@pytest.mark.skipif(shutil.which("blender") is None, reason="blender not installed")
def test_workbench_plate_script_renders_png_sequence(tmp_path):
    example = Path.home() / ".local/share/contents-production-skills/camera-spatial-design/assets/camera-spec-example.json"
    if not example.is_file():
        pytest.skip("camera spec example not installed")
    spec = json.loads(example.read_text())
    spec["resolution"] = [320, 180]
    path = tmp_path / "spec.json"
    path.write_text(json.dumps(spec), encoding="utf-8")
    script = Path(__file__).resolve().parents[1] / "scripts/previs_v2v/assets/workbench_plate.py"
    proc = subprocess.run(["blender", "-b", "--factory-startup", "--python", str(script), "--", "--spec", str(path),
                           "--shot", "SH01", "--output", str(tmp_path / "frames")], capture_output=True, text=True, timeout=240)
    frames = sorted((tmp_path / "frames" / "SH01").glob("frame_*.png"))
    assert len(frames) == 48 and frames[0].name == "frame_000001.png", proc.stdout[-400:] + proc.stderr[-400:]
