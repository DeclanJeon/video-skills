"""CAM spec draft from a `previs-intent/1` file (DES-60 §5.4).

Only numeric anchors the cinematographer already stated are used; nothing is invented. A draft lives in
`04_board/previs/specs/drafts/` where no pipeline stage reads it. Promoting it to `CAM-nn@vN.json` (and writing
`previs_ref` on the board) stays a cinematographer/director act: confirmation is the director's.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

DRAFT_DIR = "drafts"
_CAM_REF = re.compile(r"CAM-[0-9]{2}@v[1-9][0-9]*")
# Neutral technical defaults for fields the intent does not state; every one used is listed in the draft's
# `draft_defaults` so the reviewing cinematographer sees what was not their decision.
CAMERA_DEFAULTS = {"sensor_width_mm": 36.0, "clip_start_m": 0.1, "clip_end_m": 100.0, "clearance_radius_m": 0.0,
                   "interpolation": "linear"}


def build_draft(intent: dict, *, project_id: str, fps: int, resolution: tuple[int, int], duration_s: float, cut: str) -> tuple[dict | None, list[str]]:
    """-> (spec, missing). `spec` is None when an anchor is absent; `missing` names exactly what to supply."""
    anchors = intent.get("spec_anchors") or {}
    camera = (intent.get("camera") or {})
    missing = []
    for key in ("from", "to", "target"):
        if not (isinstance(camera.get(key), list) and len(camera[key]) == 3):
            missing.append(f"camera.{key}")
    for key in ("scene_id", "purpose", "motion_reason"):
        if not str(anchors.get(key) or "").strip():
            missing.append(f"spec_anchors.{key}")
    subjects = anchors.get("subjects") or []
    for i, subject in enumerate(subjects):
        if not (isinstance(subject.get("position"), list) and isinstance(subject.get("size_m"), list) and subject.get("id")):
            missing.append(f"spec_anchors.subjects[{i}] (id, position, size_m)")
    frames = round(duration_s * fps)
    if frames < 2:
        missing.append("duration (needs at least 2 frames)")
    if missing:
        return None, missing
    lens = camera.get("lens_mm", 35)
    target_to = camera.get("target_to") or camera["target"]
    used_defaults = sorted(k for k in CAMERA_DEFAULTS if k not in camera)
    cam_extra = {k: camera.get(k, v) for k, v in CAMERA_DEFAULTS.items()}
    spec = {"schema_version": "camera-spatial-1.0", "project_id": project_id, "fps": fps, "resolution": list(resolution),
            "status": "draft", "draft_defaults": used_defaults, "subjects": subjects, "obstacles": anchors.get("obstacles") or [],
            "shots": [{"id": cut, "scene_id": anchors["scene_id"], "purpose": anchors["purpose"], "motion_reason": anchors["motion_reason"],
                       "duration_frames": frames, "subject_ids": [x["id"] for x in subjects],
                       "camera": {"lens_mm": lens, **cam_extra, "keyframes": [
                           {"frame": 0, "position": camera["from"], "target": camera["target"], "lens_mm": lens},
                           {"frame": frames - 1, "position": camera["to"], "target": target_to, "lens_mm": lens}]},
                       "subject_tracks": []}]}
    return spec, []


def write_draft(project: Path, cut: str, spec: dict, ref: str) -> Path:
    if not _CAM_REF.fullmatch(ref):
        raise ValueError(f"invalid CAM reference {ref!r} (expected CAM-nn@vN)")
    path = Path(project) / "04_board" / "previs" / "specs" / DRAFT_DIR / f"{ref}.draft.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(spec, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return path
