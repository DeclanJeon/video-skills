"""Hand-prominence measurement with MediaPipe Hand Landmarker (DES-62 E-I / E9-6). Optional tool, same rules as mediapipe_backend: model file outside the repo,
nothing runs when the tool is missing, a frame with no detected hand counts as "no hand".

`hand_area_fraction(frame)` is the largest detected hand's landmark bounding box as a share of the frame. `hands_primary(video)` labels a video `primary` when at least
PRIMARY_MIN_FRAMES sampled frames hold a hand covering >= PRIMARY_MIN_AREA of the frame. Both thresholds are starting values (hypotheses). It measures how prominent
hands are, not whether they carry the story, and a detector miss (gloves, motion blur, heavy occlusion) reads as "no hand": rates are lower bounds.
"""
from __future__ import annotations

import os
from pathlib import Path

DEFAULT_MODEL = Path.home() / "Documents/research/models/hand_landmarker.task"
PRIMARY_MIN_AREA = 0.03        # hypothesis, set after an eyeball check of 16 corpus frames: 6% missed meaningful gestures (counting money, hand over mouth) because a hand in a face-dominant shot rarely exceeds 6%
PRIMARY_MIN_FRAMES = 3         # hypothesis: in at least 3 of the sampled frames


def model_path() -> Path:
    return Path(os.environ.get("MEDIAPIPE_HAND_MODEL") or DEFAULT_MODEL)


def available() -> tuple[bool, str]:
    if not model_path().is_file():
        return False, f"model file not found: {model_path()}"
    try:
        from mediapipe.tasks.python import vision  # noqa: F401, PLC0415
    except Exception as exc:  # noqa: BLE001
        return False, f"mediapipe unusable: {type(exc).__name__}: {exc}"
    return True, "ok"


def make_detector():
    import cv2  # noqa: PLC0415
    import mediapipe as mp  # noqa: PLC0415
    from mediapipe.tasks import python as mpp  # noqa: PLC0415
    from mediapipe.tasks.python import vision  # noqa: PLC0415
    opts = vision.HandLandmarkerOptions(base_options=mpp.BaseOptions(model_asset_path=str(model_path())), num_hands=2, running_mode=vision.RunningMode.IMAGE)
    lm = vision.HandLandmarker.create_from_options(opts)

    def hand_area_fraction(frame_bgr) -> float:
        res = lm.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)))
        best = 0.0
        for hand in res.hand_landmarks:
            xs, ys = [p.x for p in hand], [p.y for p in hand]
            best = max(best, (max(xs) - min(xs)) * (max(ys) - min(ys)))
        return round(best, 4)

    return hand_area_fraction


def label(areas: list[float], min_area: float = PRIMARY_MIN_AREA, min_frames: int = PRIMARY_MIN_FRAMES) -> dict:
    big = sum(1 for a in areas if a >= min_area)
    return {"primary": big >= min_frames, "frames_with_big_hand": big, "frames": len(areas), "any_hand": sum(1 for a in areas if a > 0), "max_area": max(areas) if areas else 0.0}
