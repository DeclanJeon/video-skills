"""DES-57 B1: geometric emotion-grammar measurement (no vision)."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from previs_v2v import emotion_check as ec


def spec_for(cam_pos, cam_tgt, lens=35, subj_pos=(0, 0, 0), frames=24):
    return {
        "schema_version": "camera-spatial-1.0",
        "project_id": "t",
        "fps": 24,
        "resolution": [1280, 720],
        "subjects": [
            {"id": "CHR-01", "size_m": [0.5, 0.35, 1.7], "position": list(subj_pos), "color_rgba": [1, 1, 1, 1]},
        ],
        "obstacles": [],
        "shots": [
            {
                "id": "S01-C01",
                "scene_id": "S01",
                "purpose": "t",
                "motion_reason": "t",
                "duration_frames": frames,
                "subject_ids": ["CHR-01"],
                "camera": {
                    "sensor_width_mm": 36,
                    "lens_mm": lens,
                    "clip_start_m": 0.1,
                    "clip_end_m": 100,
                    "interpolation": "linear",
                    "keyframes": [
                        {"frame": 0, "position": list(cam_pos), "target": list(cam_tgt)},
                        {"frame": frames - 1, "position": list(cam_pos), "target": list(cam_tgt)},
                    ],
                },
            }
        ],
    }


def test_closeup_classification():
    # 1.2m 앞에서 얼굴 높이를 보면 프레임이 작다 → CU 계열
    spec = spec_for((0, -1.2, 1.6), (0, 0, 1.6))
    m = ec.measure_shot(spec, spec["shots"][0], 12)
    assert m["subjects"]["CHR-01"]["size_class"] in {"ECU", "CU", "MCU"}


def test_wide_classification():
    # 12m 뒤에서 보면 전신이 작다 → WS 계열
    spec = spec_for((0, -12, 1.6), (0, 0, 1.0))
    m = ec.measure_shot(spec, spec["shots"][0], 12)
    assert m["subjects"]["CHR-01"]["size_class"] in {"WS", "EWS", "FS"}


def test_angle_classification():
    high = ec.measure_shot(spec_for((0, -3, 3.5), (0, 0, 0.8)), spec_for((0, -3, 3.5), (0, 0, 0.8))["shots"][0], 12)
    assert high["angle_class"] == "high"
    low = ec.measure_shot(spec_for((0, -3, 0.4), (0, 0, 1.5)), spec_for((0, -3, 0.4), (0, 0, 1.5))["shots"][0], 12)
    assert low["angle_class"] == "low"
    eye = ec.measure_shot(spec_for((0, -3, 1.5), (0, 0, 1.5)), spec_for((0, -3, 1.5), (0, 0, 1.5))["shots"][0], 12)
    assert eye["angle_class"] == "eye"


def test_check_intent_pass_and_fail():
    spec = spec_for((0, -1.2, 2.0), (0, 0, 1.28), lens=65)  # 망원 클로즈업 + 하이앵글(-31°) → CU/high
    m = ec.measure_shot(spec, spec["shots"][0], 12)
    ok = ec.check_intent(m, {"target_size": "CU", "target_angle": "high"})
    assert ok["verdict"] == "pass", ok
    bad = ec.check_intent(m, {"target_size": "WS", "target_angle": "low"})
    assert bad["verdict"] == "fail"
    assert any("size" in x for x in bad["mismatches"])
    assert any("angle" in x for x in bad["mismatches"])


def test_check_intent_adjacent_size_passes():
    # 인접 클래스는 허용(한 단계 차이) — 측정 오차 흡수
    spec = spec_for((0, -1.2, 1.6), (0, 0, 1.6))
    m = ec.measure_shot(spec, spec["shots"][0], 12)
    actual = m["subjects"]["CHR-01"]["size_class"]
    order = ["ECU", "CU", "MCU", "MS", "MLS", "FS", "WS", "EWS"]
    idx = order.index(actual)
    neighbor = order[min(idx + 1, len(order) - 1)]
    res = ec.check_intent(m, {"target_size": neighbor})
    assert res["verdict"] == "pass"


def test_pair_distance_measured():
    spec = spec_for((0, -5, 1.6), (0, 0, 1.2))
    spec["subjects"].append({"id": "CHR-02", "size_m": [0.5, 0.35, 1.7], "position": [1.5, 0, 0], "color_rgba": [1, 1, 1, 1]})
    spec["shots"][0]["subject_ids"] = ["CHR-01", "CHR-02"]
    m = ec.measure_shot(spec, spec["shots"][0], 12)
    assert abs(m["pair_distances_m"]["CHR-01/CHR-02"] - 1.5) < 0.01


def test_critical_frame_end_passes_approach_shot():
    """다가오는 피사체: critical_frame end면 종점 구도로만 판정한다."""
    spec = spec_for((0, -1.5, 1.5), (0, 0.35, 1.2), lens=50, frames=82)
    shot = spec["shots"][0]
    shot["subject_tracks"] = [
        {"subject_id": "CHR-01", "interpolation": "smoothstep", "keyframes": [
            {"frame": 0, "position": [0, 2.5, 0]},
            {"frame": 60, "position": [0, 0.35, 0]},
            {"frame": 81, "position": [0, 0.35, 0]}]}]
    # critical_frame end는 종점 구도 하나만으로 판정한다
    crit = ec.evaluate_spec(spec, shot, {"target_size": "MCU", "target_angle": "eye", "critical_frame": "end"})
    assert crit["verdict"] == "pass", crit
    assert len(crit["samples"]) == 1 and crit["samples"][0]["frame"] == 81
    # 균등 샘플과 달리 초반 와이드 구도는 판정에 들어오지 않는다
    assert crit["samples"][0]["size_class"] in {"MCU", "MS", "CU"}
