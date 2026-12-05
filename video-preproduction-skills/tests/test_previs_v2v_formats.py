"""Vertical 9:16, unsupported aspects, and >max-length cuts (DES-35 §4 R2, §9 limits)."""
import csv
import json
from pathlib import Path

import pytest

from previs_v2v import pipeline
from previs_v2v.plate import plan_segments

CUT = "S01-C01"
MODELS = {"video": {"models": [{"name": "omni_1_2_flash", "aliases": ["omni-1.2-flash"], "ref_cap": 7,
                                "max_duration": 15, "durations": list(range(3, 16)), "retires_on": None}]}}


def _probe(w, h, frames):
    return json.dumps({"streams": [{"codec_type": "video", "width": w, "height": h, "r_frame_rate": "24/1",
                                    "nb_frames": str(frames)}]})


class Fake:
    def __init__(self, w, h, frames):
        self.calls, self.probe = [], _probe(w, h, frames)

    def run(self, cmd):
        self.calls.append(list(cmd))
        if cmd[0] == "ffprobe":
            return 0, self.probe, ""
        if cmd[0] == "ffmpeg":
            Path(cmd[-1]).write_bytes(b"clip")
        if cmd[:3] == ["gflow", "video", "edit"]:
            Path(cmd[cmd.index("--out-file") + 1]).write_bytes(b"v2v")
            return 0, json.dumps({"status": "ok", "succeeded": True}), ""
        if cmd[:2] == ["gflow", "models"]:
            return 0, json.dumps(MODELS), ""
        if cmd[:3] == ["gflow", "credits", "list"]:
            return 0, json.dumps({"total_credits": 100}), ""
        return 0, "Blender 5", ""


def _project(tmp_path, aspect, resolution, frames, monkeypatch):
    board = tmp_path / "04_board"
    (board / "previs" / "specs").mkdir(parents=True)
    (board / "index-header.json").write_text(json.dumps({"fps": 24, "aspect": aspect}))
    with (board / "index.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["cut", "render_mode", "previs_ref"])
        w.writeheader()
        w.writerow({"cut": CUT, "render_mode": "previs_v2v", "previs_ref": "CAM-01@v1"})
    (board / "previs" / "specs" / "CAM-01@v1.json").write_text(json.dumps(
        {"fps": 24, "resolution": resolution, "shots": [{"id": CUT, "duration_frames": frames}]}))
    (board / "previs" / CUT).mkdir()
    (board / "previs" / CUT / "v2v_prompt.txt").write_text("keep camera")
    return tmp_path


def _run(project, stage, fake, **kw):
    kw.setdefault("legacy_no_refs", True)       # these tests predate the motion bundle (DES-39)
    return pipeline.run_cut(project, CUT, stage=stage, runners=pipeline.Runners(run=fake.run),
                            now=lambda: 0.0, sleeper=lambda s: None, **kw)


def test_vertical_9x16_plate_and_v2v_command(tmp_path, monkeypatch):
    p = _project(tmp_path, "9:16", [720, 1280], 120, monkeypatch)
    fake = Fake(720, 1280, 120)
    assert _run(p, "plate", fake)["status"] == "ok"
    assert _run(p, "v2v", fake, gap_s=0)["status"] == "ok"
    edit = [c for c in fake.calls if c[:3] == ["gflow", "video", "edit"]][0]
    assert edit[edit.index("--aspect") + 1] == "9:16"


def test_unsupported_aspect_fails_before_any_submission(tmp_path, monkeypatch):
    p = _project(tmp_path, "4:3", [1280, 960], 120, monkeypatch)
    fake = Fake(1280, 960, 120)
    assert _run(p, "plate", fake)["status"] == "ok"
    r = _run(p, "v2v", fake, gap_s=0)
    assert r["status"] == "FAIL" and "4:3" in r["message"]
    assert not [c for c in fake.calls if c[:3] == ["gflow", "video", "edit"]]


@pytest.mark.parametrize("total,expected", [
    (360, [(0, 360)]),                       # exactly 15 s at 24 fps: one clip
    (720, [(0, 360), (360, 720)]),           # 30 s
    (384, [(0, 192), (192, 384)]),           # 16 s -> two 8 s clips, never a 1 s remainder
    (1000, [(0, 334), (334, 667), (667, 1000)]),
])
def test_plan_segments(total, expected):
    assert plan_segments(total, 24, max_s=15) == expected


def test_plan_segments_rejects_too_short_and_bad_input():
    with pytest.raises(ValueError):
        plan_segments(48, 24, max_s=15, min_s=3)   # 2 s < model minimum
    with pytest.raises(ValueError):
        plan_segments(0, 24, max_s=15)


def test_plate_stage_reports_split_plan_for_overlong_cut(tmp_path, monkeypatch):
    p = _project(tmp_path, "16:9", [1280, 720], 480, monkeypatch)  # 20 s > 15 s
    r = _run(p, "plate", Fake(1280, 720, 480))
    assert r["status"] == "FAIL" and {f["code"] for f in r["findings"]} == {"PLT02"}
    assert r["split_plan"] == [(0, 240), (240, 480)]
