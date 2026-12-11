"""DES-35 §4 R1-R8 / PV03-PV04: plate render wrapper and validation (no real renderer/ffmpeg)."""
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


def _fake_plateforge(tmp_path):
    fake = tmp_path / "fake-plateforge"
    fake.write_text("#!/bin/sh\n", encoding="utf-8")
    return fake


def test_render_plate_invokes_plateforge_then_ffmpeg_in_order(tmp_path):
    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps(SPEC), encoding="utf-8")
    calls = []

    def runner(cmd):
        calls.append(cmd)
        return 0, "", ""

    out = render_plate(spec, tmp_path / "out", shot_id="SH01", runner=runner, plateforge_bin=_fake_plateforge(tmp_path))
    assert out == tmp_path / "out" / "plate_SH01.mp4"
    forge, ffmpeg = calls
    assert forge[0].endswith("fake-plateforge") and forge[forge.index("--spec") + 1] == str(spec)
    assert ffmpeg[0] == "ffmpeg" and "-an" in ffmpeg and ffmpeg[ffmpeg.index("-framerate") + 1] == "24"
    assert ffmpeg[-1] == str(out)


def test_render_plate_unknown_shot_and_colab(tmp_path):
    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps(SPEC), encoding="utf-8")
    fake = _fake_plateforge(tmp_path)
    with pytest.raises(ValueError):
        render_plate(spec, tmp_path / "o", shot_id="NOPE", runner=lambda c: (0, "", ""), plateforge_bin=fake)
    with pytest.raises(NotImplementedError):
        render_plate(spec, tmp_path / "o", shot_id="SH01", runner=lambda c: (0, "", ""), plateforge_bin=fake,
                     host="colab-T4")


def test_default_engine_is_bonedry(tmp_path):
    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps(SPEC), encoding="utf-8")
    calls = []
    out = render_plate(spec, tmp_path / "out", shot_id="SH01", runner=lambda c: (calls.append(c), (0, "", ""))[1],
                       plateforge_bin=_fake_plateforge(tmp_path))
    assert calls[0][0].endswith("fake-plateforge") and calls[0][calls[0].index("--shot") + 1] == "SH01"
    assert out == tmp_path / "out" / "plate_SH01.mp4"


@pytest.mark.parametrize("engine", ["workbench", "adapter", "cycles"])
def test_blender_engines_are_gone(tmp_path, engine):
    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps(SPEC), encoding="utf-8")
    with pytest.raises(ValueError):
        render_plate(spec, tmp_path, shot_id="SH01", runner=lambda c: (0, "", ""), engine=engine)
