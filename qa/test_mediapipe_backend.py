"""DES-61 D4-6: the optional MediaPipe expression backend. Without the tool every test that needs it is skipped; the unavailable path always runs."""
import os
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(_ROOT / "scripts"), str(_ROOT / "qa")]
_TOOLS = Path.home() / ".local/share/direction-tools"
if _TOOLS.is_dir():
    sys.path.append(str(_TOOLS))

from observers import expression, mediapipe_backend as mb  # noqa: E402

AVAILABLE, WHY = mb.available()
needs_tool = pytest.mark.skipif(not AVAILABLE, reason=f"mediapipe backend unavailable: {WHY}")


def test_blendshape_groups_average_left_and_right():
    s = mb.scores_from_blendshapes({"mouthSmileLeft": 0.8, "mouthSmileRight": 0.4, "browDownLeft": 0.2})
    assert s == {"smile": 0.6, "brow_down": 0.1, "mouth_frown": 0.0, "eye_wide": 0.0}


def test_missing_model_means_nothing_is_registered(monkeypatch):
    monkeypatch.setenv("MEDIAPIPE_FACE_MODEL", "/nonexistent/model.task")
    expression.BACKENDS.clear()
    ok, why = mb.enable()
    assert ok is False and "model file not found" in why and expression.BACKENDS == {}


def test_documented_limits_are_in_the_module():
    assert "claims no accuracy" in mb.__doc__ and "OUTSIDE the repository" in mb.__doc__


@needs_tool
def test_a_neutral_synthetic_portrait_scores_near_zero_and_a_nonface_returns_none():
    import cv2
    import numpy as np
    expression.BACKENDS.clear()
    assert mb.enable()[0]
    try:
        assert expression.BACKENDS["mediapipe"](np.full((256, 256, 3), 127, np.uint8)) is None            # no face -> unmeasured, never a guess
        ref = Path.home() / "Documents/research/ref-count-exp/refs/face.jpg"
        if ref.is_file():                                                                                  # a generated neutral portrait kept outside the repo
            s = expression.BACKENDS["mediapipe"](cv2.imread(str(ref)))
            assert s is not None and s["smile"] < 0.1 and s["mouth_frown"] < 0.1
    finally:
        expression.BACKENDS.clear()


@needs_tool
def test_a_face_less_video_stays_unmeasured_through_the_observer(tmp_path):
    import direction_synth as ds
    from direction_observe import flatten, observe
    expression.BACKENDS.clear()
    mb.enable()
    try:
        video = ds.write_video(tmp_path / "v.mp4", ds.gradient("front"), 2)
        flat = flatten(observe(video, ["expression"]))
        assert all(o["status"] == "unmeasured" and "face found in 0" in o["reason"] for o in flat.values())
    finally:
        expression.BACKENDS.clear()
