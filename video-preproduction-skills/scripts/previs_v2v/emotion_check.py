"""DES-57 B1: geometric emotion-grammar measurement of a previs shot — no vision model.

Measures what the plate WILL show, from the same math that renders it (spatial_spec):
subject frame height → shot size class, camera pitch → angle class, pair distances
(proxemics/status). Compares against the shot's optional `intent` block (DES-57 A3)
and records pass/fail + measurements for plate_meta.json.

Shot-size thresholds follow the frame-height-at-subject table (varg camera-language,
DES-57 §1): the frame height in metres at the subject's distance decides the class.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Any

_SCRIPTS_DIR = str(Path(__file__).resolve().parents[1])
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

import spatial_spec as ss  # noqa: E402

SIZE_CLASSES: list[tuple[float, str]] = [
    (0.2, "ECU"), (0.4, "CU"), (0.7, "MCU"), (1.1, "MS"),
    (1.5, "MLS"), (2.4, "FS"), (8.0, "WS"), (math.inf, "EWS"),
]
SIZE_ORDER = [name for _, name in SIZE_CLASSES]

ANGLE_NAMES = {"top", "high", "eye", "low", "worm"}


def classify_size(frame_height_m: float) -> str:
    for limit, name in SIZE_CLASSES:
        if frame_height_m < limit:
            return name
    return "EWS"


def classify_angle(pitch_deg: float) -> str:
    """Pitch of the view direction: negative is looking down (high angle)."""
    if pitch_deg < -60:
        return "top"
    if pitch_deg < -15:
        return "high"
    if pitch_deg <= 15:
        return "eye"
    if pitch_deg <= 60:
        return "low"
    return "worm"


def measure_shot(spec: dict, shot: dict, frame: int) -> dict[str, Any]:
    cam_spec = shot["camera"]
    camera = ss.sample(
        cam_spec["keyframes"], frame, cam_spec.get("interpolation", "linear"), cam_spec.get("lens_mm")
    )
    width, height = spec["resolution"]
    sensor = cam_spec["sensor_width_mm"]
    roll = cam_spec.get("roll_deg", 0) or 0

    positions = ss.subject_positions(spec, shot, frame)
    subjects: dict[str, Any] = {}
    for sid in shot.get("subject_ids") or []:
        row = next((x for x in spec["subjects"] if x["id"] == sid), None)
        if row is None or sid not in positions:
            continue
        pos = positions[sid]
        height_m = row["size_m"][2]
        base = ss.project(pos, camera, width, height, sensor, roll)
        top = ss.project([pos[0], pos[1], pos[2] + height_m], camera, width, height, sensor, roll)
        entry: dict[str, Any] = {}
        if base[0] is not None and top[0] is not None:
            ratio = abs(top[1] - base[1])
            entry["pixel_height_ratio"] = round(ratio, 4)
            if ratio > 1e-6:
                frame_h = height_m / ratio
                entry["frame_height_m"] = round(frame_h, 3)
                entry["size_class"] = classify_size(frame_h)
        subjects[sid] = entry

    d = ss.sub(camera["target"], camera["position"])
    pitch = math.degrees(math.atan2(d[2], math.hypot(d[0], d[1])))

    pairs: dict[str, float] = {}
    ids = [sid for sid in (shot.get("subject_ids") or []) if sid in positions]
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            pa, pb = positions[a], positions[b]
            pairs[f"{a}/{b}"] = round(ss.norm(ss.sub(pa, pb)), 3)

    return {
        "frame": frame,
        "angle_deg": round(pitch, 2),
        "angle_class": classify_angle(pitch),
        "subjects": subjects,
        "pair_distances_m": pairs,
    }


def _primary_size(measurement: dict) -> str | None:
    sizes = [s.get("size_class") for s in measurement["subjects"].values() if s.get("size_class")]
    return sizes[0] if sizes else None


def check_intent(measurement: dict, intent: dict | None) -> dict[str, Any]:
    """Compare one frame's measurement with the intent block. Adjacent size class passes."""
    if not isinstance(intent, dict):
        return {"verdict": "no_intent", "mismatches": []}
    mismatches: list[str] = []

    target_size = intent.get("target_size")
    actual_size = _primary_size(measurement)
    if target_size and actual_size:
        if target_size in SIZE_ORDER and actual_size in SIZE_ORDER:
            if abs(SIZE_ORDER.index(target_size) - SIZE_ORDER.index(actual_size)) > 1:
                mismatches.append(f"size: intended {target_size}, measured {actual_size}")
        elif target_size != actual_size:
            mismatches.append(f"size: intended {target_size}, measured {actual_size}")

    target_angle = intent.get("target_angle")
    actual_angle = measurement.get("angle_class")
    if target_angle and actual_angle and target_angle in ANGLE_NAMES and target_angle != actual_angle:
        mismatches.append(f"angle: intended {target_angle}, measured {actual_angle}")

    return {
        "verdict": "fail" if mismatches else "pass",
        "mismatches": mismatches,
        "intended": {k: intent.get(k) for k in ("emotion_tag", "sg_rule", "target_size", "target_angle") if intent.get(k)},
    }


def _critical_frames(intent: dict, n: int) -> list[int] | None:
    """intent.critical_frame: "start"|"mid"|"end"|int — 구도상 결정적 프레임 한 곳만 판정한다.

    다가오거나 멀어지는 피사체는 컷 안에서 사이즈가 계속 변하므로 균등 샘플 다수결은
    연출 의도를 오판한다. 저작자가 선언한 결정적 프레임의 구도만 검증하는 것이 맞다.
    """
    cf = intent.get("critical_frame") if isinstance(intent, dict) else None
    if cf is None:
        return None
    if isinstance(cf, bool):
        return None
    if isinstance(cf, (int, float)):
        return [max(0, min(n - 1, int(cf)))]
    return {"start": [0], "mid": [n // 2], "end": [n - 1]}.get(str(cf), None) if isinstance(cf, str) else None


def evaluate_spec(spec: dict, shot: dict, intent: dict | None, *, samples: int = 3) -> dict[str, Any]:
    """Measure at evenly spaced frames; pass when the majority of samples pass.

    intent.critical_frame이 있으면 그 프레임 하나만 측정한다 (다가오는 피사체 등).
    """
    n = shot["duration_frames"]
    frames = _critical_frames(intent or {}, n) or sorted({min(n - 1, round((i + 1) * n / (samples + 1))) for i in range(samples)})
    measurements = [measure_shot(spec, shot, f) for f in frames]
    checks = [check_intent(m, intent) for m in measurements]
    passes = sum(1 for c in checks if c["verdict"] == "pass")
    verdict = "pass" if passes > len(checks) / 2 else ("no_intent" if all(c["verdict"] == "no_intent" for c in checks) else "fail")
    return {
        "verdict": verdict,
        "samples": [
            {"frame": m["frame"], "angle_class": m["angle_class"],
             "size_class": _primary_size(m), "check": c["verdict"], "mismatches": c["mismatches"]}
            for m, c in zip(measurements, checks)
        ],
        "intended": checks[0].get("intended") if checks else None,
    }
