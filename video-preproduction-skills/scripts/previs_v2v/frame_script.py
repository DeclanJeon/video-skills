"""Per-frame scene script for the Three.js plate renderer and web viewer (DES-50).

All camera/subject maths stays in Python (same `spatial_spec.sample` as the other renderers), so the
JavaScript side only applies precomputed transforms and can never drift from the spec. The mannequin
vocabulary is the stick mannequin (gait, explicit joint pose keys, hand props, facing marker);
M4 complex motion is BoneDry-only and is refused here instead of being approximated.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from spatial_spec import sample, subject_positions  # noqa: E402

from previs_v2v import extras_schema  # noqa: E402

JOINTS = ("shoulder_L", "shoulder_R", "elbow_L", "elbow_R", "hip_L", "hip_R", "knee_L", "knee_R")
PROP_KINDS = ("cup", "box", "ball", "phone")
GRAY = [0.75, 0.75, 0.75, 1.0]
SCHEMA = "previs-frame-script-1.0"


class FrameScriptError(ValueError):
    pass


def gait_pose(phase_rad: float, amplitude: float = 0.6) -> dict[str, float]:
    """Walk cycle pose (radians per joint): legs/arms swing in opposition, knees bend on the back swing."""
    a = amplitude * math.sin(phase_rad)
    return {"hip_L": a, "hip_R": -a, "shoulder_L": -0.8 * a, "shoulder_R": 0.8 * a,
            "knee_L": max(0.0, -a) * 1.2, "knee_R": max(0.0, a) * 1.2}


def _interp(keys: list[dict], frame: int) -> float:
    keys = sorted(keys, key=lambda k: k["frame"])
    if frame <= keys[0]["frame"]:
        return float(keys[0]["deg"])
    for a, b in zip(keys, keys[1:]):
        if frame <= b["frame"]:
            t = (frame - a["frame"]) / (b["frame"] - a["frame"])
            return float(a["deg"]) + (float(b["deg"]) - float(a["deg"])) * t
    return float(keys[-1]["deg"])


def _validate_extras(mannequins: dict, subjects: dict) -> None:
    errors = extras_schema.validate_extras({"mannequins": mannequins})
    for sid, cfg in mannequins.items():
        if extras_schema.is_complex_motion(cfg):
            errors.append(f"{sid}: M4 complex motion (quadruped/clip/equip/sequence) needs the BoneDry plate engine")
        for joint in cfg.get("pose", {}):
            if joint not in JOINTS:
                errors.append(f"{sid}: unknown joint {joint!r}; expected one of {JOINTS}")
        for prop in cfg.get("props", []):
            if prop.get("hand") not in ("L", "R"):
                errors.append(f"{sid}: prop hand must be 'L' or 'R'")
            if prop.get("kind") not in PROP_KINDS:
                errors.append(f"{sid}: unknown prop kind {prop.get('kind')!r}; expected one of {PROP_KINDS}")
        if sid not in subjects:
            errors.append(f"{sid}: mannequin id is not a spec subject")
    if errors:
        raise FrameScriptError("; ".join(errors))


def build_frame_script(spec: dict, shot_id: str, extras: dict | None = None) -> dict:
    shot = next((s for s in spec["shots"] if s["id"] == shot_id), None)
    if shot is None:
        raise FrameScriptError(f"{shot_id}: not a spec shot")
    subjects = {s["id"]: s for s in spec["subjects"]}
    mannequins = (extras or {}).get("mannequins", {}) or {}
    _validate_extras(mannequins, subjects)
    cam = shot["camera"]
    frames_n = shot["duration_frames"]
    facing = {rid: 0.0 for rid in mannequins}
    frames = []
    for f in range(frames_n):
        k = sample(cam["keyframes"], f, cam["interpolation"], cam["lens_mm"])
        pos = subject_positions(spec, shot, f)
        boxes, men = {}, {}
        for rid in subjects:
            if rid in mannequins:
                continue
            boxes[rid] = [pos[rid][0], pos[rid][1], pos[rid][2] + subjects[rid]["size_m"][2] / 2]
        for rid, cfg in mannequins.items():
            if cfg.get("facing_deg", 0) == "auto":
                nxt = subject_positions(spec, shot, min(f + 1, frames_n - 1))[rid]
                prv = subject_positions(spec, shot, max(f - 1, 0))[rid]
                dx, dy = nxt[0] - prv[0], nxt[1] - prv[1]
                if dx * dx + dy * dy > 1e-12:
                    facing[rid] = math.degrees(math.atan2(dx, -dy))
            else:
                facing[rid] = float(cfg.get("facing_deg", 0))
            joints = {}
            walks = cfg.get("gait") or (cfg.get("motion_clip") or {}).get("clip") == "walk_cycle"  # v2 walk_cycle -> stick-figure gait
            if walks:
                joints.update(gait_pose(2 * math.pi * f / cfg.get("period_frames", 24)))
            for joint, keys in cfg.get("pose", {}).items():
                joints[joint] = math.radians(_interp(keys, f))
            men[rid] = {"position": list(pos[rid]), "facing_deg": facing[rid], "joints": joints}
        frames.append({"camera": {"position": k["position"], "target": k["target"], "lens_mm": k["lens_mm"]},
                       "boxes": boxes, "mannequins": men})
    return {
        "schema": SCHEMA, "shot_id": shot_id, "fps": spec["fps"], "resolution": spec["resolution"],
        "frames_n": frames_n,
        "camera": {"sensor_width_mm": cam["sensor_width_mm"], "clip_start_m": cam["clip_start_m"],
                   "clip_end_m": cam["clip_end_m"], "roll_deg": cam.get("roll_deg", 0)},
        "boxes": {rid: {"size_m": subjects[rid]["size_m"], "color_rgba": subjects[rid].get("color_rgba", GRAY)}
                  for rid in subjects if rid not in mannequins},
        "mannequins": {rid: {"height_m": subjects[rid]["size_m"][2], "props": cfg.get("props", [])}
                       for rid, cfg in mannequins.items()},
        "obstacles": [{"id": o["id"], "position": o["position"], "size_m": o["size_m"],
                       "color_rgba": o.get("color_rgba", GRAY)} for o in spec["obstacles"]],
        "frames": frames,
    }


def write_frame_script(spec_path: Path, shot_id: str, out_path: Path, extras_path: Path | None = None) -> dict:
    spec = json.loads(Path(spec_path).read_text(encoding="utf-8"))
    extras = json.loads(Path(extras_path).read_text(encoding="utf-8")) if extras_path else None
    script = build_frame_script(spec, shot_id, extras)
    Path(out_path).write_text(json.dumps(script), encoding="utf-8")
    return script
