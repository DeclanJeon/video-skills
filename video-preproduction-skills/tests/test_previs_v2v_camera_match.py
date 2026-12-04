"""DES-35 §6: automatic (auxiliary) camera-match measurement."""
import numpy as np
import pytest

cv2 = pytest.importorskip("cv2")

from previs_v2v.camera_match import CORR_MIN, RANGE_DEV_MAX, compare, judge, side_by_side  # noqa: E402

W, H, N = 320, 180, 40


def _texture(seed=7):
    rng = np.random.default_rng(seed)
    img = (rng.random((H * 2, W * 2)) * 255).astype(np.uint8)
    img = cv2.GaussianBlur(img, (0, 0), 2)
    for _ in range(60):
        x, y = rng.integers(0, W * 2 - 40), rng.integers(0, H * 2 - 40)
        cv2.rectangle(img, (int(x), int(y)), (int(x) + 30, int(y) + 20), int(rng.integers(0, 255)), -1)
    return cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)


def _clip(path, *, zoom=0.0, pan=0.0, frames=N):
    """zoom: total scale gain over the clip; pan: total horizontal px shift."""
    tex = _texture()
    out = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 24, (W, H))
    for i in range(frames):
        t = i / (frames - 1)
        s = 1.0 + zoom * t
        M = np.float32([[s, 0, W * (1 - s) / 2 - pan * t + W / 2 * 0], [0, s, H * (1 - s) / 2]])
        out.write(cv2.warpAffine(tex, M, (W, H), borderMode=cv2.BORDER_REFLECT))
    out.release()
    return path


def test_identical_videos_auto_pass(tmp_path):
    a = _clip(tmp_path / "a.avi", zoom=0.5, pan=40)
    assert judge(compare(a, a)) == "auto_pass"


def test_scaled_motion_within_25pct_auto_pass(tmp_path):
    a = _clip(tmp_path / "a.avi", pan=60)
    b = _clip(tmp_path / "b.avi", pan=72)  # +20 %
    assert RANGE_DEV_MAX == 0.25 and CORR_MIN == 0.98
    assert judge(compare(a, b)) == "auto_pass"


def test_motion_off_by_50pct_review(tmp_path):
    a = _clip(tmp_path / "a.avi", pan=60)
    b = _clip(tmp_path / "b.avi", pan=90)
    assert judge(compare(a, b)) == "REVIEW"


def test_static_camera_is_auto_na_without_error(tmp_path):
    a = _clip(tmp_path / "a.avi")
    metrics = compare(a, a)
    assert judge(metrics) == "auto_na"


def test_parallax_flag_forces_auto_na(tmp_path):
    a = _clip(tmp_path / "a.avi", pan=60)
    assert judge(compare(a, a), parallax=True) == "auto_na"


def test_side_by_side_writes_png_with_three_columns(tmp_path):
    a = _clip(tmp_path / "a.avi", pan=60)
    b = _clip(tmp_path / "b.avi", pan=60)
    out = side_by_side(a, b, tmp_path / "cmp.png", cell_w=200)
    img = cv2.imread(str(out))
    assert img.shape[1] == 3 * 200 and img.shape[0] == 2 * round(200 * H / W)
