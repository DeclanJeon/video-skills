"""DES-35 R4: mannequin proxies in Workbench plates via the <spec>.extras.json sidecar."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from previs_v2v import pipeline
from previs_v2v.plate import render_plate

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/previs_v2v/assets/workbench_plate.py"
needs_blender = pytest.mark.skipif(shutil.which("blender") is None, reason="blender not installed")


def _spec(tmp_path, *, track=None):
    spec = {
        "schema_version": "camera-spatial-1.0", "version": "1.0", "artifact_id": "CAM01", "project_id": "t",
        "fps": 24, "resolution": [160, 90],
        "subjects": [{"id": "CH01", "size_m": [0.5, 0.35, 1.75], "position": [0, 0, 0], "color_rgba": [0.8, 0.8, 0.8, 1]}],
        "obstacles": [],
        "shots": [{"id": "SH01", "scene_id": "S01", "purpose": "t", "duration_frames": 12, "subject_ids": ["CH01"],
                   "motion_reason": "t", "subject_tracks": track or [],
                   "camera": {"sensor_width_mm": 36, "lens_mm": 35, "clip_start_m": 0.1, "clip_end_m": 100, "roll_deg": 0,
                              "clearance_radius_m": 0.2, "interpolation": "linear",
                              "keyframes": [{"frame": 0, "position": [0, -5, 1.6], "target": [0, 0, 0.9]},
                                            {"frame": 11, "position": [0, -5, 1.6], "target": [0, 0, 0.9]}]}}],
    }
    path = tmp_path / "spec.json"
    path.write_text(json.dumps(spec), encoding="utf-8")
    return path


def _run(tmp_path, spec, extras):
    e = tmp_path / "extras.json"
    e.write_text(json.dumps(extras), encoding="utf-8")
    report = tmp_path / "report.json"
    proc = subprocess.run(["blender", "-b", "--factory-startup", "--python", str(SCRIPT), "--", "--spec", str(spec),
                           "--shot", "SH01", "--output", str(tmp_path / "frames"), "--extras", str(e),
                           "--report", str(report)], capture_output=True, text=True, timeout=240)
    assert report.exists(), proc.stdout[-500:] + proc.stderr[-500:]
    return json.loads(report.read_text()), tmp_path / "frames" / "SH01"


@needs_blender
def test_mannequin_replaces_box_and_reports(tmp_path):
    report, frames = _run(tmp_path, _spec(tmp_path), {"mannequins": {"CH01": {"facing_deg": 0}}})
    assert report["mannequins"] == ["CH01"] and report["boxes"] == []
    assert "CH01_FACING_MARKER" in report["objects"]
    assert len(list(frames.glob("frame_*.png"))) == 12


def _pixel_diff(a, b):
    cv2 = pytest.importorskip("cv2")
    return float(abs(cv2.imread(str(a)).astype("int16") - cv2.imread(str(b)).astype("int16")).mean())


@needs_blender
def test_gait_animates_limbs_and_control_is_static(tmp_path):
    spec = _spec(tmp_path)
    _, moving = _run(tmp_path, spec, {"mannequins": {"CH01": {"facing_deg": 0, "gait": True}}})
    still_dir = tmp_path / "still"
    still_dir.mkdir()
    _, still = _run(still_dir, _spec(still_dir), {"mannequins": {"CH01": {"facing_deg": 0}}})
    moving_diff = _pixel_diff(moving / "frame_000001.png", moving / "frame_000007.png")
    still_diff = _pixel_diff(still / "frame_000001.png", still / "frame_000007.png")
    assert still_diff < 0.05 and moving_diff > 10 * max(still_diff, 0.01)


@needs_blender
def test_auto_facing_follows_subject_track(tmp_path):
    track = [{"subject_id": "CH01", "interpolation": "linear",
              "keyframes": [{"frame": 0, "position": [-2, 0, 0]}, {"frame": 11, "position": [2, 0, 0]}]}]
    report, _ = _run(tmp_path, _spec(tmp_path, track=track), {"mannequins": {"CH01": {"facing_deg": "auto", "gait": True}}})
    assert abs(report["facing_deg"]["CH01"] - 90) < 1.0  # moving +X: -Y forward rotated 90 deg CCW


def test_render_plate_passes_extras_to_workbench(tmp_path):
    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps({"fps": 24, "resolution": [1280, 720], "shots": [{"id": "SH01", "duration_frames": 12}]}))
    extras = tmp_path / "spec.extras.json"
    extras.write_text("{}")
    calls = []
    render_plate(spec, tmp_path / "o", shot_id="SH01", runner=lambda c: (calls.append(c), (0, "", ""))[1], extras=extras)
    blender = calls[0]
    assert blender[blender.index("--extras") + 1] == str(extras)
    calls.clear()
    render_plate(spec, tmp_path / "o2", shot_id="SH01", runner=lambda c: (calls.append(c), (0, "", ""))[1])
    assert "--extras" not in calls[0]


def test_pipeline_uses_extras_sidecar_when_present(tmp_path, monkeypatch):
    import csv
    board = tmp_path / "04_board"
    (board / "previs" / "specs").mkdir(parents=True)
    (board / "index-header.json").write_text(json.dumps({"fps": 24, "aspect": "16:9"}))
    with (board / "index.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["cut", "render_mode", "previs_ref"])
        w.writeheader()
        w.writerow({"cut": "C1", "render_mode": "previs_v2v", "previs_ref": "CAM-03@v2"})
    (board / "previs" / "specs" / "CAM-03@v2.json").write_text(json.dumps(
        {"fps": 24, "resolution": [1280, 720], "shots": [{"id": "C1", "duration_frames": 120}]}))
    (board / "previs" / "specs" / "CAM-03@v2.extras.json").write_text("{}")
    probe = json.dumps({"streams": [{"codec_type": "video", "width": 1280, "height": 720, "r_frame_rate": "24/1", "nb_frames": "120"}]})
    calls = []

    def run(cmd):
        calls.append(list(cmd))
        if cmd[0] == "ffprobe":
            return 0, probe, ""
        if cmd[0] == "ffmpeg":
            Path(cmd[-1]).write_bytes(b"x")
        return 0, "Blender 5", ""

    r = pipeline.run_cut(tmp_path, "C1", stage="plate", runners=pipeline.Runners(run=run))
    assert r["status"] == "ok"
    render = [c for c in calls if (c[0] == "blender" or "plateforge" in str(c[0])) and "--output" in c][0]
    assert render[render.index("--extras") + 1].endswith("CAM-03@v2.extras.json")


# ---- hand/arm pose keys and props ---------------------------------------------------------------

RAISE = {"shoulder_R": [{"frame": 0, "deg": 0}, {"frame": 11, "deg": -150}],
         "elbow_R": [{"frame": 0, "deg": 0}, {"frame": 11, "deg": -20}]}


@needs_blender
def test_arm_pose_keys_raise_a_held_prop(tmp_path):
    cfg = {"facing_deg": 0, "pose": RAISE, "props": [{"hand": "R", "kind": "cup", "color_rgba": [0.9, 0.2, 0.2, 1]}]}
    report, _ = _run(tmp_path, _spec(tmp_path), {"mannequins": {"CH01": cfg}})
    assert "CH01_prop_cup" in report["objects"]
    z0, z1 = report["prop_z"]["CH01_prop_cup"]
    assert z1 > z0 + 0.5  # the hand (and the cup in it) rises with the arm


@needs_blender
def test_pose_changes_the_picture_and_no_pose_is_static(tmp_path):
    _, posed = _run(tmp_path, _spec(tmp_path), {"mannequins": {"CH01": {"facing_deg": 0, "pose": RAISE}}})
    still_dir = tmp_path / "still"
    still_dir.mkdir()
    _, still = _run(still_dir, _spec(still_dir), {"mannequins": {"CH01": {"facing_deg": 0}}})
    assert _pixel_diff(posed / "frame_000001.png", posed / "frame_000012.png") > 0.2
    assert _pixel_diff(still / "frame_000001.png", still / "frame_000012.png") < 0.05


@needs_blender
def test_unknown_joint_or_prop_kind_fails_loudly(tmp_path):
    spec = _spec(tmp_path)
    for cfg in ({"pose": {"tail": [{"frame": 0, "deg": 0}]}}, {"props": [{"hand": "R", "kind": "sword"}]}):
        e = tmp_path / "extras.json"
        e.write_text(json.dumps({"mannequins": {"CH01": cfg}}))
        proc = subprocess.run(["blender", "-b", "--factory-startup", "--python-exit-code", "1", "--python", str(SCRIPT), "--",
                               "--spec", str(spec), "--shot", "SH01", "--output", str(tmp_path / "f"), "--extras", str(e)],
                              capture_output=True, text=True, timeout=240)
        assert proc.returncode != 0 and ("tail" in proc.stderr + proc.stdout or "sword" in proc.stderr + proc.stdout)


@needs_blender
def test_two_mannequins_have_unique_names(tmp_path):
    spec_path = _spec(tmp_path)
    spec = json.loads(spec_path.read_text())
    spec["subjects"].append({"id": "CH02", "size_m": [0.5, 0.35, 1.7], "position": [1.2, 0, 0], "color_rgba": [0.8, 0.8, 0.8, 1]})
    spec["shots"][0]["subject_ids"] = ["CH01", "CH02"]
    spec_path.write_text(json.dumps(spec))
    report, _ = _run(tmp_path, spec_path, {"mannequins": {"CH01": {"facing_deg": 0}, "CH02": {"facing_deg": 180}}})
    assert report["mannequins"] == ["CH01", "CH02"]
    assert {"CH01_FACING_MARKER", "CH02_FACING_MARKER"} <= set(report["objects"])


def test_render_plate_blender_exits_nonzero_on_script_errors(tmp_path):
    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps({"fps": 24, "resolution": [1280, 720], "shots": [{"id": "SH01", "duration_frames": 12}]}))
    calls = []
    render_plate(spec, tmp_path / "o", shot_id="SH01", runner=lambda c: (calls.append(c), (0, "", ""))[1],
                 engine="workbench")
    assert calls[0][calls[0].index("--python-exit-code") + 1] == "1"
