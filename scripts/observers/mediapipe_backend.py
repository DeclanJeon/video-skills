"""MediaPipe Face Landmarker backend for the expression observer (DES-61 D4-6). Optional: nothing is registered unless `enable()` finds the package and a model file.

Tooling: mediapipe (Apache-2.0), model `face_landmarker.task` (Apache-2.0, kept OUTSIDE the repository; path from `MEDIAPIPE_FACE_MODEL` or
`~/Documents/research/models/face_landmarker.task`). mediapipe imports matplotlib, which is installed in `~/.local/share/direction-tools`; put that directory on
PYTHONPATH when you run this. The backend returns blendshape scores (0..1): smile, brow_down, mouth_frown, eye_wide. It claims no accuracy: it is a live-action,
roughly frontal-face approximation, and any frame without a detected face returns None (the observer then reports `unmeasured`).
"""
from __future__ import annotations

import os
from pathlib import Path

DEFAULT_MODEL = Path.home() / "Documents/research/models/face_landmarker.task"
GROUPS = {"smile": ("mouthSmileLeft", "mouthSmileRight"), "brow_down": ("browDownLeft", "browDownRight"),
          "mouth_frown": ("mouthFrownLeft", "mouthFrownRight"), "eye_wide": ("eyeWideLeft", "eyeWideRight")}


def model_path() -> Path:
    return Path(os.environ.get("MEDIAPIPE_FACE_MODEL") or DEFAULT_MODEL)


def available() -> tuple[bool, str]:
    if not model_path().is_file():
        return False, f"model file not found: {model_path()}"
    try:
        import mediapipe  # noqa: F401, PLC0415
        from mediapipe.tasks.python import vision  # noqa: F401, PLC0415
    except Exception as exc:  # noqa: BLE001 - any import failure means the tool is not usable
        return False, f"mediapipe unusable: {type(exc).__name__}: {exc}"
    return True, "ok"


def scores_from_blendshapes(blend: dict[str, float]) -> dict[str, float]:
    return {k: round(sum(blend.get(n, 0.0) for n in names) / len(names), 4) for k, names in GROUPS.items()}


def make_backend():
    """callable(frame_bgr) -> {smile, brow_down, mouth_frown, eye_wide} | None."""
    import cv2  # noqa: PLC0415
    import mediapipe as mp  # noqa: PLC0415
    from mediapipe.tasks import python as mpp  # noqa: PLC0415
    from mediapipe.tasks.python import vision  # noqa: PLC0415
    opts = vision.FaceLandmarkerOptions(base_options=mpp.BaseOptions(model_asset_path=str(model_path())), output_face_blendshapes=True, num_faces=1,
                                        running_mode=vision.RunningMode.IMAGE)
    landmarker = vision.FaceLandmarker.create_from_options(opts)

    def backend(frame_bgr):
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        res = landmarker.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb))
        if not res.face_blendshapes:
            return None
        return scores_from_blendshapes({c.category_name: c.score for c in res.face_blendshapes[0]})

    return backend


def enable() -> tuple[bool, str]:
    """Register the backend with the expression observer. (False, reason) when the tool is unavailable: nothing is registered then."""
    ok, why = available()
    if not ok:
        return False, why
    from observers import expression  # noqa: PLC0415
    expression.BACKENDS["mediapipe"] = make_backend()
    return True, "registered"
