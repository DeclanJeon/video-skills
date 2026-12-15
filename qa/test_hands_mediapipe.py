"""DES-62 E9-6: hand prominence labelling (pure labelling logic always runs; the detector needs the optional tool)."""
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(_ROOT / "scripts")]
_TOOLS = Path.home() / ".local/share/direction-tools"
if _TOOLS.is_dir():
    sys.path.append(str(_TOOLS))
from observers import hands_mediapipe as hm  # noqa: E402

OK, WHY = hm.available()


def test_label_needs_enough_frames_with_a_big_hand():
    assert hm.label([0.05, 0.04, 0.03, 0.0])["primary"] is True
    assert hm.label([0.05, 0.04, 0.02, 0.0])["primary"] is False                   # only two frames reach the area
    lab = hm.label([0.0, 0.01, 0.0])
    assert lab == {"primary": False, "frames_with_big_hand": 0, "frames": 3, "any_hand": 1, "max_area": 0.01}
    assert hm.label([])["primary"] is False and hm.label([0.2, 0.2], min_frames=2)["primary"] is True


def test_thresholds_are_labelled_hypotheses_and_the_limits_are_documented():
    assert "hypothes" in Path(hm.__file__).read_text(encoding="utf-8").lower() and "lower bounds" in hm.__doc__
    assert hm.PRIMARY_MIN_AREA == 0.03 and hm.PRIMARY_MIN_FRAMES == 3


def test_missing_model_is_reported(monkeypatch):
    monkeypatch.setenv("MEDIAPIPE_HAND_MODEL", "/nonexistent/hand.task")
    ok, why = hm.available()
    assert ok is False and "model file not found" in why


@pytest.mark.skipif(not OK, reason=f"hand tool unavailable: {WHY}")
def test_a_blank_frame_has_no_hand():
    import numpy as np
    assert hm.make_detector()(np.full((240, 135, 3), 128, np.uint8)) == 0.0
