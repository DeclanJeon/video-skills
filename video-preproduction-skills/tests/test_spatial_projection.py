"""Tests for 2D floor-plan / pinhole projection spec validation, sampling, projection, and CLIs."""
# Provenance: contents-production-skills@fcb657e camera-spatial-design/scripts/test_spatial_spec.py (blob 5f2e07f5dd77d9f63b5e05a35ac24bf096e5a47d)
# Provenance: contents-production-skills@fcb657e camera-spatial-design/assets/camera-spec-example.json (blob 1ffebc3e574429630e3d716e24206ce6a5321df5)
from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

from spatial_spec import (
    analyze,
    project,
    reconcile_project,
    sample,
    subject_positions,
    validate,
)

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
SPATIAL_SPEC_CLI = SCRIPTS_DIR / "spatial_spec.py"
RENDER_PROJECTION_CLI = SCRIPTS_DIR / "render_projection.py"


def tiny_spec() -> dict:
    """Return a minimal valid camera-spatial-1.0 fixture using v2 IDs (Snn-Cnn, CHR-nn, CAM-nn)."""
    return {
        "schema_version": "camera-spatial-1.0",
        "version": "1.0",
        "artifact_id": "CAM-01",
        "project_id": "dialogue-distance-previs",
        "fps": 24,
        "resolution": [640, 360],
        "subjects": [
            {
                "id": "CHR-01",
                "size_m": [0.5, 0.35, 1.7],
                "position": [-0.8, 0, 0],
                "color_rgba": [0.12, 0.45, 0.8, 1],
            },
            {
                "id": "CHR-02",
                "size_m": [0.5, 0.35, 1.7],
                "position": [0.8, 0, 0],
                "color_rgba": [0.9, 0.35, 0.12, 1],
            },
        ],
        "obstacles": [],
        "shots": [
            {
                "id": "S01-C01",
                "scene_id": "S01",
                "purpose": "두 인물의 간격을 드러낸다",
                "duration_frames": 24,
                "subject_ids": ["CHR-01", "CHR-02"],
                "motion_reason": "정지 투샷으로 공간을 먼저 설명한다",
                "camera": {
                    "sensor_width_mm": 36,
                    "lens_mm": 35,
                    "clip_start_m": 0.1,
                    "clip_end_m": 100,
                    "roll_deg": 0,
                    "clearance_radius_m": 0.2,
                    "interpolation": "linear",
                    "keyframes": [
                        {"frame": 0, "position": [0, -5, 1.6], "target": [0, 0, 0.85]},
                        {"frame": 23, "position": [0, -5, 1.6], "target": [0, 0, 0.85]},
                    ],
                },
                "subject_tracks": [],
                "axis": {
                    "a_subject_id": "CHR-01",
                    "b_subject_id": "CHR-02",
                    "allowed_side": "negative",
                    "exception_reason": "",
                },
            },
            {
                "id": "S01-C02",
                "scene_id": "S01",
                "purpose": "다가가는 선택과 상대 반응에 집중한다",
                "duration_frames": 24,
                "subject_ids": ["CHR-01", "CHR-02"],
                "motion_reason": "거리가 줄어드는 순간 카메라도 완만하게 접근한다",
                "camera": {
                    "sensor_width_mm": 36,
                    "lens_mm": 35,
                    "clip_start_m": 0.1,
                    "clip_end_m": 100,
                    "roll_deg": 0,
                    "clearance_radius_m": 0.2,
                    "interpolation": "smoothstep",
                    "keyframes": [
                        {"frame": 0, "position": [0, -5, 1.6], "target": [0, 0, 0.85]},
                        {"frame": 23, "position": [0, -3.8, 1.6], "target": [0.15, 0, 0.85]},
                    ],
                },
                "subject_tracks": [
                    {
                        "subject_id": "CHR-01",
                        "interpolation": "smoothstep",
                        "keyframes": [
                            {"frame": 0, "position": [-0.8, 0, 0]},
                            {"frame": 23, "position": [-0.4, 0, 0]},
                        ],
                    }
                ],
                "axis": {
                    "a_subject_id": "CHR-01",
                    "b_subject_id": "CHR-02",
                    "allowed_side": "negative",
                    "exception_reason": "",
                },
            },
        ],
    }


def tiny_project() -> dict:
    """Minimal canonical project matching tiny_spec (two 1s shots at 24fps)."""
    return {
        "schema_version": "1.1",
        "project_id": "dialogue-distance-previs",
        "version": "0.1",
        "fps": 24,
        "scenes": [{"id": "S01", "purpose": "대화 장면"}],
        "characters": [
            {"id": "CHR-01", "locked_traits": "t"},
            {"id": "CHR-02", "locked_traits": "t"},
        ],
        "shots": [
            {
                "id": "S01-C01",
                "scene_id": "S01",
                "character_ids": ["CHR-01", "CHR-02"],
                "asset_ids": [],
                "start_s": 0,
                "end_s": 1,
                "spatial": {"mode": "numeric", "artifact_id": "CAM-01"},
            },
            {
                "id": "S01-C02",
                "scene_id": "S01",
                "character_ids": ["CHR-01", "CHR-02"],
                "asset_ids": [],
                "start_s": 1,
                "end_s": 2,
                "spatial": {"mode": "numeric", "artifact_id": "CAM-01"},
            },
        ],
        "artifacts": [
            {"id": "CAM-01", "type": "camera_spec", "version": "1.0", "status": "reviewed"}
        ],
    }


def test_validate_and_analyze_valid_fixture():
    spec = tiny_spec()
    assert validate(spec) == []
    report = analyze(spec)
    assert report["valid"] is True
    assert report["total_duration_s"] == 2.0
    assert sum(len(s["samples"]) for s in report["shots"]) == 48
    assert not any(s["warnings"] for s in report["shots"])
    assert report["shots"][0]["samples"][0]["pair_distances_m"]["CHR-01/CHR-02"] == pytest.approx(1.6)
    assert report["shots"][0]["samples"][0]["axis_side"] == "negative"


@pytest.mark.parametrize(
    "mutator",
    [
        lambda p: p.update(schema_version="other"),
        lambda p: p.update(fps=True),
        lambda p: p.update(resolution=[0, 720]),
        lambda p: p["subjects"][0].update(size_m=[0, 1, 1]),
        lambda p: p["shots"][0]["camera"].update(lens_mm=0),
        lambda p: p["shots"][0]["camera"]["keyframes"][0].update(target=[0, -5, 1.6]),
        lambda p: p["shots"][0]["camera"]["keyframes"][0].update(target=[0, -5, 2.6]),
        lambda p: p["shots"][0].update(subject_ids=["missing"]),
        lambda p: p["shots"][0].update(duration_frames=-1),
        lambda p: p["shots"][0]["camera"]["keyframes"].pop(),
        lambda p: p["shots"][0]["axis"].update(b_subject_id="missing"),
        lambda p: p["shots"][0]["axis"].update(b_subject_id="CHR-01"),
        lambda p: p["shots"][0]["camera"].update(clearance_radius_m=-1),
        lambda p: p["shots"][0].update(id="컷01"),
    ],
)
def test_validate_rejects_invalid_contracts(mutator):
    spec = tiny_spec()
    mutator(spec)
    assert validate(spec)


def test_validate_rejects_interpolated_degenerate_look():
    spec = tiny_spec()
    shot = spec["shots"][0]
    shot["duration_frames"] = 3
    shot["camera"]["interpolation"] = "linear"
    shot["camera"]["keyframes"] = [
        {"frame": 0, "position": [0, -1, 1], "target": [0, 1, 1]},
        {"frame": 2, "position": [0, 1, 1], "target": [0, -1, 1]},
    ]
    errors = validate(spec)
    assert any("degenerate interpolated direction" in err for err in errors)


def test_sample_linear_smoothstep_and_single_keyframe():
    keys = [{"frame": 0, "position": [0, 0, 0]}, {"frame": 4, "position": [4, 0, 0]}]
    assert sample(keys, 2, "linear")["position"] == [2, 0, 0]
    assert sample(keys, 2, "smoothstep")["position"] == [2, 0, 0]
    assert sample(keys, 1, "smoothstep")["position"][0] < 1

    lens_keys = [
        {"frame": 0, "position": [0, -4, 1], "target": [0, 0, 1], "lens_mm": 35},
        {"frame": 4, "position": [0, -4, 1], "target": [0, 0, 1], "lens_mm": 70},
    ]
    assert sample(lens_keys, 2, "linear", default_lens=50)["lens_mm"] == pytest.approx(52.5)
    assert sample([lens_keys[0]], 0, "linear", default_lens=50)["lens_mm"] == 35


def test_subject_positions_static_and_tracked():
    spec = tiny_spec()
    shot0 = spec["shots"][0]
    assert subject_positions(spec, shot0, 0) == {"CHR-01": [-0.8, 0, 0], "CHR-02": [0.8, 0, 0]}

    shot1 = spec["shots"][1]
    start_pos = subject_positions(spec, shot1, 0)
    mid_pos = subject_positions(spec, shot1, 11)
    end_pos = subject_positions(spec, shot1, 23)
    assert start_pos["CHR-01"] == pytest.approx([-0.8, 0, 0])
    assert -0.8 < mid_pos["CHR-01"][0] < -0.4
    assert end_pos["CHR-01"] == pytest.approx([-0.4, 0, 0])
    assert end_pos["CHR-02"] == [0.8, 0, 0]


def test_project_perspective_roll_and_behind():
    cam = {"position": [0, -5, 1], "target": [0, 0, 1], "lens_mm": 35}
    x, y, z = project([0, 0, 1], cam, 640, 360, 36)
    assert (x, y, z) == (0.5, 0.5, 5)
    assert project([1, 0, 1], cam, 640, 360, 36)[0] == pytest.approx(0.5 + 35 / 180)
    assert project([1, 5, 1], cam, 640, 360, 36)[0] < project([1, 0, 1], cam, 640, 360, 36)[0]

    zoom = dict(cam, lens_mm=70)
    assert project([1, 0, 1], zoom, 640, 360, 36)[0] - 0.5 == pytest.approx(2 * (35 / 180))

    assert project([1, 0, 1], cam, 640, 360, 36, roll=90)[0] == pytest.approx(0.5)
    assert project([0, -6, 1], cam, 640, 360, 36)[2] < 0
    assert project([0, -5, 2], cam, 640, 360, 36) == [None, None, pytest.approx(0.0)]


def test_analyze_motion_collision_ground_and_axis_warnings():
    spec = tiny_spec()
    spec["obstacles"] = [{"id": "SET-01", "position": [0, -5, 0], "size_m": [1, 1, 2]}]
    report = analyze(spec)
    assert any(w["type"] == "camera_clearance_aabb_overlap" and w["object_id"] == "SET-01" for w in report["shots"][0]["warnings"])

    spec = tiny_spec()
    spec["shots"][0]["axis"]["allowed_side"] = "positive"
    report = analyze(spec)
    assert any(w["type"] == "axis_side_change" for w in report["shots"][0]["warnings"])

    spec = tiny_spec()
    spec["shots"][0]["camera"]["clearance_radius_m"] = 2.0
    report = analyze(spec)
    assert any(w["type"] == "camera_ground_clearance" for w in report["shots"][0]["warnings"])


def test_reconcile_project_contracts():
    assert reconcile_project(tiny_project(), tiny_spec(), "CAM-01") == []

    # Subset spec is valid when other shots are non-numeric.
    spec = tiny_spec()
    spec["shots"] = [s for s in spec["shots"] if s["id"] == "S01-C01"]
    proj = tiny_project()
    proj["shots"][1]["spatial"] = {"mode": "not_applicable", "reason": "간단 그래픽"}
    assert reconcile_project(proj, spec, "CAM-01") == []

    # Numeric shot missing from spec must fail.
    assert reconcile_project(tiny_project(), spec, "CAM-01")

    # Mismatches on scene, fps, duration, version, project_id, artifact, and subjects must fail.
    for mutator in [
        lambda j: j["shots"][1].update(scene_id="S02"),
        lambda j: j.update(fps=30),
        lambda j: j["shots"][0].update(end_s=2),
        lambda j: j["shots"][0].update(start_s=0.25),
        lambda j: j["shots"][0].update(character_ids=["CHR-01"]),
        lambda j: j["artifacts"][0].update(type="storyboard"),
    ]:
        j = copy.deepcopy(tiny_project())
        mutator(j)
        assert reconcile_project(j, tiny_spec(), "CAM-01")

    assert reconcile_project(tiny_project(), tiny_spec(), "MISSING")

    spec_bad = tiny_spec()
    spec_bad["version"] = "9.9"
    assert reconcile_project(tiny_project(), spec_bad, "CAM-01")

    spec_standalone = tiny_spec()
    del spec_standalone["version"]
    del spec_standalone["artifact_id"]
    assert validate(spec_standalone) == []
    assert reconcile_project(tiny_project(), spec_standalone, "CAM-01")


def test_spatial_spec_cli_analyze_reconcile_and_utf8(tmp_path: Path):
    spec = tiny_spec()
    spec["project_id"] = "한국어-é"
    spec_path = tmp_path / "camera.json"
    out_path = tmp_path / "analysis.json"
    spec_path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")

    env = dict(os.environ, PYTHONUTF8="0", PYTHONCOERCECLOCALE="0", LC_ALL="C")
    res = subprocess.run(
        [sys.executable, str(SPATIAL_SPEC_CLI), str(spec_path), "--out", str(out_path)],
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert res.returncode == 0, res.stdout + res.stderr
    report = json.loads(out_path.read_text(encoding="utf-8"))
    assert report["valid"] is True
    assert report["project_id"] == "한국어-é"

    # --reconcile happy path and missing --artifact failure.
    proj_path = tmp_path / "project.json"
    proj = tiny_project()
    proj["project_id"] = "한국어-é"
    proj_path.write_text(json.dumps(proj, ensure_ascii=False), encoding="utf-8")

    rec_ok = subprocess.run(
        [sys.executable, str(SPATIAL_SPEC_CLI), str(spec_path), "--reconcile", str(proj_path), "--artifact", "CAM-01"],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert rec_ok.returncode == 0, rec_ok.stdout + rec_ok.stderr
    assert json.loads(rec_ok.stdout)["valid"] is True

    rec_no_art = subprocess.run(
        [sys.executable, str(SPATIAL_SPEC_CLI), str(spec_path), "--reconcile", str(proj_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert rec_no_art.returncode == 1
    assert json.loads(rec_no_art.stdout)["valid"] is False

    # Invalid spec returns exit code 1.
    bad_spec = tiny_spec()
    bad_spec["shots"] = []
    bad_path = tmp_path / "bad.json"
    bad_path.write_text(json.dumps(bad_spec), encoding="utf-8")
    res_bad = subprocess.run(
        [sys.executable, str(SPATIAL_SPEC_CLI), str(bad_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert res_bad.returncode == 1
    assert json.loads(res_bad.stdout)["valid"] is False


def test_render_projection_cli_creates_png_and_rejects_invalid(tmp_path: Path):
    spec = tiny_spec()
    spec_path = tmp_path / "camera.json"
    png_path = tmp_path / "wireframe.png"
    spec_path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")

    res = subprocess.run(
        [sys.executable, str(RENDER_PROJECTION_CLI), str(spec_path), str(png_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert res.returncode == 0, res.stdout + res.stderr
    assert png_path.exists()
    with Image.open(png_path) as im:
        panel_h = round(360 * 360 / 640)
        expected_h = 50 + (panel_h + 30) * len(spec["shots"])
        assert im.size == (360 * 3, expected_h)

    bad_spec = tiny_spec()
    bad_spec["shots"] = []
    bad_path = tmp_path / "bad.json"
    bad_out = tmp_path / "bad.png"
    bad_path.write_text(json.dumps(bad_spec), encoding="utf-8")
    res_bad = subprocess.run(
        [sys.executable, str(RENDER_PROJECTION_CLI), str(bad_path), str(bad_out)],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert res_bad.returncode != 0
    assert not bad_out.exists()


def test_validate_intent_block_optional_and_shaped():
    spec = tiny_spec()
    # 없으면 무오류(하위호환)
    assert validate(spec) == []

    # 올바른 intent는 통과
    spec2 = copy.deepcopy(spec)
    spec2["shots"][0]["intent"] = {
        "emotion_tag": "공포",
        "sg_rule": "SG-12",
        "target_size": "MCU",
        "target_angle": "high",
        "rationale": "불안 비트라 피사체를 작게 누른다",
    }
    assert validate(spec2) == []

    # 잘못된 형태는 오류
    bad1 = copy.deepcopy(spec)
    bad1["shots"][0]["intent"] = {"sg_rule": "XX-99"}
    errs1 = validate(bad1)
    assert any("intent" in e for e in errs1)

    bad2 = copy.deepcopy(spec)
    bad2["shots"][0]["intent"] = {"emotion_tag": 42}
    assert any("intent" in e for e in validate(bad2))

    bad3 = copy.deepcopy(spec)
    bad3["shots"][0]["intent"] = "공포"
    assert any("intent" in e for e in validate(bad3))


def test_sensor_vertical_crop_warning():
    """9:16 세로 해상도에 sensor_width 36mm(가로핏 풀프레임)이면 크롭 불일치 경고를 낸다."""
    spec = tiny_spec()
    spec["resolution"] = [1080, 1920]
    for s in spec["shots"]:
        s["camera"]["sensor_width_mm"] = 36
    out = analyze(spec)
    sw = out.get("spec_warnings") or []
    assert any(w.get("type") == "sensor_vertical_crop" for w in sw), out


def test_sensor_vertical_crop_correct_width_no_warning():
    spec = tiny_spec()
    spec["resolution"] = [1080, 1920]
    for s in spec["shots"]:
        s["camera"]["sensor_width_mm"] = 11.4
    out = analyze(spec)
    sw = out.get("spec_warnings") or []
    assert not any(w.get("type") == "sensor_vertical_crop" for w in sw)


def test_sensor_landscape_no_warning():
    spec = tiny_spec()
    spec["resolution"] = [1920, 1080]
    for s in spec["shots"]:
        s["camera"]["sensor_width_mm"] = 36
    out = analyze(spec)
    sw = out.get("spec_warnings") or []
    assert not any(w.get("type") == "sensor_vertical_crop" for w in sw)
