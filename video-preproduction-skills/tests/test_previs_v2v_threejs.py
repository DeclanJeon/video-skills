"""DES-50: Three.js plate engine (frame script, engine resolution, real headless render when node+Chrome exist)."""
import csv
import json
import math
import shutil
import subprocess
from pathlib import Path

import pytest

from previs_v2v import frame_script as fs
from previs_v2v import pipeline, plate as plate_mod
from previs_v2v.plate import PlateRenderUnavailable, render_plate, resolve_engine

THREEJS_READY = all(plate_mod.threejs_status().values()) and shutil.which("ffmpeg") is not None
needs_threejs = pytest.mark.skipif(not THREEJS_READY, reason="node + npm ci + Chrome + ffmpeg not available")


def _spec(*, track=None, frames=12, resolution=(160, 90), subjects=None):
    return {
        "schema_version": "camera-spatial-1.0", "version": "1.0", "artifact_id": "CAM01", "project_id": "t",
        "fps": 24, "resolution": list(resolution),
        "subjects": subjects or [{"id": "CH01", "size_m": [0.5, 0.35, 1.75], "position": [0, 0, 0],
                                  "color_rgba": [0.8, 0.8, 0.8, 1]}],
        "obstacles": [{"id": "WALL", "position": [3, 2, 0], "size_m": [0.3, 3, 2.5]}],
        "shots": [{"id": "SH01", "scene_id": "S01", "purpose": "t", "duration_frames": frames, "subject_ids": ["CH01"],
                   "motion_reason": "t", "subject_tracks": track or [],
                   "camera": {"sensor_width_mm": 36, "lens_mm": 35, "clip_start_m": 0.1, "clip_end_m": 100, "roll_deg": 0,
                              "clearance_radius_m": 0.2, "interpolation": "linear",
                              "keyframes": [{"frame": 0, "position": [0, -5, 1.6], "target": [0, 0, 0.9]},
                                            {"frame": frames - 1, "position": [0, -5, 1.6], "target": [0, 0, 0.9]}]}}],
    }


WALK = [{"subject_id": "CH01", "interpolation": "linear",
         "keyframes": [{"frame": 0, "position": [-2, 0, 0]}, {"frame": 11, "position": [2, 0, 0]}]}]
RAISE = {"shoulder_R": [{"frame": 0, "deg": 0}, {"frame": 11, "deg": -150}],
         "elbow_R": [{"frame": 0, "deg": 0}, {"frame": 11, "deg": -20}]}


# ---------- frame script (pure Python) ----------

def test_frame_script_samples_camera_like_the_spec():
    script = fs.build_frame_script(_spec(), "SH01")
    assert script["frames_n"] == 12 and len(script["frames"]) == 12
    assert script["frames"][0]["camera"]["position"] == [0, -5, 1.6]
    assert script["boxes"]["CH01"]["size_m"] == [0.5, 0.35, 1.75]
    assert script["frames"][0]["boxes"]["CH01"] == [0, 0, 1.75 / 2]  # box centre sits half its height above the foot point


def test_mannequin_replaces_box_and_gait_is_periodic():
    script = fs.build_frame_script(_spec(frames=48), "SH01", {"mannequins": {"CH01": {"facing_deg": 0, "gait": True}}})
    assert script["boxes"] == {} and "CH01" in script["mannequins"]
    j0, j6, j12 = (script["frames"][i]["mannequins"]["CH01"]["joints"] for i in (0, 6, 12))
    assert j0["hip_L"] == 0 and j6["hip_L"] > 0.5 and abs(j12["hip_L"]) < 1e-9  # period 24 frames: peak at 6, zero at 12
    assert j6["hip_R"] == -j6["hip_L"] and j6["knee_R"] > 0


def test_v2_walk_cycle_clip_animates_the_stick_mannequin_and_idle_stays_still():
    walk = fs.build_frame_script(_spec(), "SH01", {"mannequins": {"CH01": {"motion_clip": {"clip": "walk_cycle", "speed": 1.3}}}})
    idle = fs.build_frame_script(_spec(), "SH01", {"mannequins": {"CH01": {"motion_clip": {"clip": "idle_breathe"}}}})
    assert walk["frames"][6]["mannequins"]["CH01"]["joints"]["hip_L"] > 0.5
    assert idle["frames"][6]["mannequins"]["CH01"]["joints"] == {}


def test_auto_facing_follows_the_track():
    script = fs.build_frame_script(_spec(track=WALK), "SH01", {"mannequins": {"CH01": {"facing_deg": "auto"}}})
    assert all(abs(f["mannequins"]["CH01"]["facing_deg"] - 90) < 1.0 for f in script["frames"])  # +X travel


def test_pose_keys_interpolate_and_override_gait():
    cfg = {"facing_deg": 0, "gait": True, "pose": RAISE}
    script = fs.build_frame_script(_spec(), "SH01", {"mannequins": {"CH01": cfg}})
    first, last = (script["frames"][i]["mannequins"]["CH01"]["joints"] for i in (0, 11))
    assert first["shoulder_R"] == 0 and math.isclose(last["shoulder_R"], math.radians(-150))
    assert "hip_L" in last  # gait still drives the joints that carry no pose key


@pytest.mark.parametrize("cfg,needle", [
    ({"pose": {"tail": [{"frame": 0, "deg": 0}]}}, "tail"),
    ({"props": [{"hand": "R", "kind": "sword"}]}, "sword"),
    ({"props": [{"hand": "X", "kind": "cup"}]}, "hand"),
    ({"rig": "quadruped", "motion_clip": {"clip": "quadruped_gait"}}, "BoneDry"),
    ({"upper_layer": {"clip": "swing_attack"}}, "BoneDry"),
    ({"motion_clip": {"clip": "jump_arc"}}, "BoneDry"),
])
def test_unknown_or_m4_config_fails_loudly(cfg, needle):
    with pytest.raises(fs.FrameScriptError, match=needle):
        fs.build_frame_script(_spec(), "SH01", {"mannequins": {"CH01": cfg}})


def test_unknown_shot_and_unknown_mannequin_subject():
    with pytest.raises(fs.FrameScriptError):
        fs.build_frame_script(_spec(), "NOPE")
    with pytest.raises(fs.FrameScriptError, match="not a spec subject"):
        fs.build_frame_script(_spec(), "SH01", {"mannequins": {"GHOST": {}}})


def test_two_mannequins_are_independent():
    subjects = [{"id": "CH01", "size_m": [0.5, 0.35, 1.75], "position": [-1, 0, 0]},
                {"id": "CH02", "size_m": [0.5, 0.35, 1.7], "position": [1.2, 0, 0]}]
    extras = {"mannequins": {"CH01": {"facing_deg": 0}, "CH02": {"facing_deg": 180, "props": [{"hand": "L", "kind": "ball"}]}}}
    script = fs.build_frame_script(_spec(subjects=subjects), "SH01", extras)
    assert set(script["mannequins"]) == {"CH01", "CH02"} and script["mannequins"]["CH02"]["props"][0]["kind"] == "ball"
    assert script["frames"][0]["mannequins"]["CH02"]["facing_deg"] == 180


# ---------- engine resolution and command shape ----------

def _write(tmp_path, spec=None, extras=None):
    sp = tmp_path / "spec.json"
    sp.write_text(json.dumps(spec or _spec()), encoding="utf-8")
    ex = None
    if extras is not None:
        ex = tmp_path / "spec.extras.json"
        ex.write_text(json.dumps(extras), encoding="utf-8")
    return sp, ex


def test_auto_prefers_bonedry_and_records_no_fallback(tmp_path, monkeypatch):
    fake = tmp_path / "plateforge"
    fake.write_text("#!/bin/sh\n")
    monkeypatch.setenv("PLATEFORGE_BIN", str(fake))
    assert resolve_engine("auto") == ("bonedry", None)
    assert resolve_engine("threejs") == ("threejs", None)


def test_auto_falls_back_to_threejs_with_reason(tmp_path, monkeypatch):
    monkeypatch.setattr(plate_mod, "_PLATEFORGE", tmp_path / "missing")
    monkeypatch.delenv("PLATEFORGE_BIN", raising=False)
    monkeypatch.setattr(plate_mod, "threejs_status", lambda: {"node": True, "deps": True, "chrome": True})
    engine, reason = resolve_engine("auto")
    assert engine == "threejs" and "plateforge binary not found" in reason


def test_auto_never_degrades_m4_to_threejs(tmp_path, monkeypatch):
    monkeypatch.setattr(plate_mod, "_PLATEFORGE", tmp_path / "missing")
    monkeypatch.delenv("PLATEFORGE_BIN", raising=False)
    monkeypatch.setattr(plate_mod, "threejs_status", lambda: {"node": True, "deps": True, "chrome": True})
    _, extras = _write(tmp_path, extras={"mannequins": {"CH01": {"rig": "quadruped", "motion_clip": {"clip": "quadruped_gait"}}}})
    with pytest.raises(PlateRenderUnavailable, match="M4"):
        resolve_engine("auto", extras)


def test_auto_blocks_when_no_engine_is_installed(tmp_path, monkeypatch):
    monkeypatch.setattr(plate_mod, "_PLATEFORGE", tmp_path / "missing")
    monkeypatch.delenv("PLATEFORGE_BIN", raising=False)
    monkeypatch.setattr(plate_mod, "threejs_status", lambda: {"node": False, "deps": False, "chrome": True})
    with pytest.raises(PlateRenderUnavailable, match="Node.js.*npm ci"):
        resolve_engine("auto")


def test_threejs_engine_runs_node_then_ffmpeg(tmp_path, monkeypatch):
    monkeypatch.setattr(plate_mod, "threejs_status", lambda: {"node": True, "deps": True, "chrome": True})
    spec, extras = _write(tmp_path, extras={"mannequins": {"CH01": {"facing_deg": 0, "gait": True}}})
    calls = []
    out = render_plate(spec, tmp_path / "out", shot_id="SH01", engine="threejs", extras=extras,
                       runner=lambda c: (calls.append(list(c)), (0, "", ""))[1])
    node, ffmpeg = calls
    assert node[0] == "node" and node[1].endswith("render.mjs") and node[node.index("--output") + 1].endswith("previs")
    script = json.loads(Path(node[node.index("--script") + 1]).read_text())
    assert script["schema"] == fs.SCHEMA and script["mannequins"]["CH01"]["height_m"] == 1.75
    assert ffmpeg[0] == "ffmpeg" and out == tmp_path / "out" / "plate_SH01.mp4"


def test_threejs_rejects_m4_extras_before_launching_a_browser(tmp_path, monkeypatch):
    monkeypatch.setattr(plate_mod, "threejs_status", lambda: {"node": True, "deps": True, "chrome": True})
    spec, extras = _write(tmp_path, extras={"mannequins": {"CH01": {"equip": [{"kind": "sword"}]}}})
    calls = []
    with pytest.raises(ValueError, match="BoneDry"):
        render_plate(spec, tmp_path / "o", shot_id="SH01", engine="threejs", extras=extras,
                     runner=lambda c: (calls.append(c), (0, "", ""))[1])
    assert calls == []


def test_threejs_unavailable_names_what_is_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(plate_mod, "threejs_status", lambda: {"node": True, "deps": False, "chrome": False})
    spec, _ = _write(tmp_path)
    with pytest.raises(PlateRenderUnavailable, match="npm ci.*Chrome"):
        render_plate(spec, tmp_path / "o", shot_id="SH01", engine="threejs", runner=lambda c: (0, "", ""))


# ---------- pipeline integration ----------

def _project(tmp_path, extras):
    board = tmp_path / "04_board"
    (board / "previs" / "specs").mkdir(parents=True)
    (board / "index-header.json").write_text(json.dumps({"fps": 24, "aspect": "16:9"}))
    with (board / "index.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["cut", "render_mode", "previs_ref"])
        w.writeheader()
        w.writerow({"cut": "C1", "render_mode": "previs_v2v", "previs_ref": "CAM-03@v2"})
    spec = _spec(frames=120, resolution=(1280, 720))
    spec["shots"][0]["id"] = "C1"
    spec["shots"][0]["camera"]["keyframes"][-1]["frame"] = 119
    (board / "previs" / "specs" / "CAM-03@v2.json").write_text(json.dumps(spec))
    if extras is not None:
        (board / "previs" / "specs" / "CAM-03@v2.extras.json").write_text(json.dumps(extras))


def _fake_run(calls):
    probe = json.dumps({"streams": [{"codec_type": "video", "width": 1280, "height": 720, "r_frame_rate": "24/1", "nb_frames": "120"}]})

    def run(cmd):
        calls.append(list(cmd))
        if cmd[0] == "ffprobe":
            return 0, probe, ""
        if cmd[0] == "ffmpeg":
            Path(cmd[-1]).write_bytes(b"x")
        return 0, "", ""
    return run


def test_pipeline_records_threejs_fallback_in_plate_meta(tmp_path, monkeypatch):
    monkeypatch.setattr(plate_mod, "_PLATEFORGE", tmp_path / "missing")
    monkeypatch.delenv("PLATEFORGE_BIN", raising=False)
    monkeypatch.setattr(plate_mod, "threejs_status", lambda: {"node": True, "deps": True, "chrome": True})
    _project(tmp_path, {"mannequins": {"CH01": {"facing_deg": 0, "gait": True}}})
    calls = []
    r = pipeline.run_cut(tmp_path, "C1", stage="plate", runners=pipeline.Runners(run=_fake_run(calls)))
    assert r["status"] == "ok", r
    meta = json.loads((tmp_path / "04_board" / "previs" / "C1" / "plate_meta.json").read_text())
    assert meta["engine"] == "THREEJS" and meta["engine_fallback_from"] == "BONEDRY"
    assert "plateforge binary not found" in meta["engine_fallback_reason"] and meta["renderer"].startswith("three@")
    assert any(c[0] == "node" for c in calls)


def test_pipeline_blocks_m4_without_bonedry(tmp_path, monkeypatch):
    monkeypatch.setattr(plate_mod, "_PLATEFORGE", tmp_path / "missing")
    monkeypatch.delenv("PLATEFORGE_BIN", raising=False)
    monkeypatch.setattr(plate_mod, "threejs_status", lambda: {"node": True, "deps": True, "chrome": True})
    _project(tmp_path, {"mannequins": {"CH01": {"rig": "quadruped", "motion_clip": {"clip": "quadruped_gait"}}}})
    r = pipeline.run_cut(tmp_path, "C1", stage="plate", runners=pipeline.Runners(run=_fake_run([])))
    assert r["status"] == "BLOCKED" and "M4" in r["message"]


def test_pipeline_uses_extras_sidecar_when_present(tmp_path, monkeypatch):
    fake = tmp_path / "plateforge"
    fake.write_text("#!/bin/sh\n")
    monkeypatch.setenv("PLATEFORGE_BIN", str(fake))
    _project(tmp_path, {})
    calls = []
    r = pipeline.run_cut(tmp_path, "C1", stage="plate", runners=pipeline.Runners(run=_fake_run(calls)))
    assert r["status"] == "ok"
    render = [c for c in calls if "plateforge" in str(c[0]) and "--output" in c][0]
    assert render[render.index("--extras") + 1].endswith("CAM-03@v2.extras.json")
    meta = json.loads((tmp_path / "04_board" / "previs" / "C1" / "plate_meta.json").read_text())
    assert meta["engine"] == "BONEDRY" and "engine_fallback_from" not in meta


def test_pipeline_preflight_needs_one_plate_engine_not_blender():
    def items(plateforge, three):
        return {i["item"]: i["status"] for i in pipeline.preflight(
            which=lambda n: "/bin/x", find_spec=lambda n: object(), plateforge=plateforge, threejs=three)}
    ready = {"node": True, "deps": True, "chrome": True}
    broken = {"node": True, "deps": False, "chrome": True}
    assert items(True, ready)["blender"] in ("ok", "optional")  # DES-82: optional engine, never blocks preflight
    assert items(True, broken) == {**items(True, broken), "plateforge": "ok", "threejs": "optional"}
    assert items(False, ready)["threejs"] == "ok" and items(False, ready)["plateforge"] == "optional"
    both_missing = items(False, broken)
    assert both_missing["plateforge"] == both_missing["threejs"] == "missing"


# ---------- real headless render ----------

def _run(cmd):
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
    return proc.returncode, proc.stdout, proc.stderr


def _render_frames(tmp_path, extras, *, track=None):
    tmp_path.mkdir(parents=True, exist_ok=True)
    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps(_spec(track=track)), encoding="utf-8")
    ex = tmp_path / "extras.json"
    ex.write_text(json.dumps(extras), encoding="utf-8")
    out = render_plate(spec, tmp_path / "out", shot_id="SH01", engine="threejs", extras=ex, runner=_run)
    return out, tmp_path / "out" / "previs" / "SH01"


def _diff(a, b):
    cv2 = pytest.importorskip("cv2")
    return float(abs(cv2.imread(str(a)).astype("int16") - cv2.imread(str(b)).astype("int16")).mean())


@needs_threejs
def test_real_render_writes_numbered_png_sequence_and_mp4(tmp_path):
    out, frames = _render_frames(tmp_path, {"mannequins": {"CH01": {"facing_deg": 0}}})
    pngs = sorted(frames.glob("frame_*.png"))
    assert len(pngs) == 12 and pngs[0].name == "frame_000001.png" and out.is_file() and out.stat().st_size > 0


@needs_threejs
def test_real_render_gait_and_pose_move_the_picture_control_is_static(tmp_path):
    _, still = _render_frames(tmp_path / "a", {"mannequins": {"CH01": {"facing_deg": 0}}})
    _, walking = _render_frames(tmp_path / "b", {"mannequins": {"CH01": {"facing_deg": 0, "gait": True}}})
    _, posed = _render_frames(tmp_path / "c", {"mannequins": {"CH01": {"facing_deg": 0, "pose": RAISE}}})
    still_diff = _diff(still / "frame_000001.png", still / "frame_000007.png")
    assert still_diff < 0.05
    assert _diff(walking / "frame_000001.png", walking / "frame_000007.png") > 10 * max(still_diff, 0.01)
    assert _diff(posed / "frame_000001.png", posed / "frame_000012.png") > 0.1


@needs_threejs
def test_real_render_camera_matches_spec_projection(tmp_path):
    """The head of a mannequin standing at the camera target must land in the image where spatial_spec.project says."""
    cv2 = pytest.importorskip("cv2")
    from spatial_spec import project
    spec = _spec(resolution=(320, 180))
    spec["subjects"][0]["color_rgba"] = [0.9, 0.1, 0.1, 1]
    spec["subjects"][0]["size_m"] = [0.5, 0.5, 0.5]
    path = tmp_path / "spec.json"
    path.write_text(json.dumps(spec))
    frames = tmp_path / "frames"
    ex = tmp_path / "e.json"
    ex.write_text("{}")
    from previs_v2v import frame_script
    frame_script.write_frame_script(path, "SH01", tmp_path / "fs.json", ex)
    code, _, err = _run(["node", str(plate_mod.find_threejs()), "--script", str(tmp_path / "fs.json"), "--output", str(frames)])
    assert code == 0, err
    img = cv2.imread(str(frames / "SH01" / "frame_000001.png"))
    red = (img[:, :, 2] > 150) & (img[:, :, 1] < 90) & (img[:, :, 0] < 90)
    ys, xs = red.nonzero()
    assert len(xs) > 50
    cam = {"position": [0, -5, 1.6], "target": [0, 0, 0.9], "lens_mm": 35}
    u, v, _ = project([0, 0, 0.25], cam, 320, 180, 36)
    assert abs(xs.mean() / 320 - u) < 0.03 and abs((1 - ys.mean() / 180) - v) < 0.03
