"""DES-35 §6: pin the camera-match thresholds to the recorded 2026-12-04 calibration cases.

Changing CORR_MIN / RANGE_DEV_MAX / INLIER_MIN must come with a new calibration fixture
(re-measure real plate/V2V pairs), not a silent edit.
"""
import json
from pathlib import Path

import pytest

pytest.importorskip("cv2")

from previs_v2v import camera_match as cm  # noqa: E402

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "previs_v2v_calibration.json").read_text())
CASES = FIXTURE["cases"]


def _main_axis(metrics):
    size = {k: abs(metrics[k]["plate_total"]) / cm._NORM[k] for k in cm._NORM}
    return metrics[max(size, key=size.get)]


def test_thresholds_match_the_calibration_record():
    assert FIXTURE["thresholds"] == {"CORR_MIN": cm.CORR_MIN, "RANGE_DEV_MAX": cm.RANGE_DEV_MAX,
                                     "INLIER_MIN": cm.INLIER_MIN}


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["case"])
def test_judge_reproduces_recorded_verdict(case):
    assert cm.judge(case["metrics"], parallax=case["parallax"]) == case["expected"], case["note"]


def test_thresholds_sit_in_the_gap_between_good_and_bad_pairs():
    good = [_main_axis(c["metrics"]) for c in CASES if c["expected"] == "auto_pass"]
    bad = [_main_axis(c["metrics"]) for c in CASES
           if c["expected"] == "REVIEW" and c["metrics"]["inlier_mean"]["plate"] >= cm.INLIER_MIN
           and not c["parallax"] and c["case"].startswith(("mismatch", "gesture"))]
    dev = lambda m: abs(m["v2v_total"] - m["plate_total"]) / abs(m["plate_total"])  # noqa: E731
    assert len(good) >= 3 and len(bad) >= 4
    assert max(dev(m) for m in good) < cm.RANGE_DEV_MAX < min(dev(m) for m in bad)
    assert min(m["corr"] for m in good) > cm.CORR_MIN > max(m["corr"] for m in bad)
