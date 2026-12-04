"""Automatic camera-match measurement (DES-35 §6). Auxiliary only: never a standalone PASS (PV07).

Cumulative similarity-transform trajectory (ORB + RANSAC) of plate vs V2V video. Valid for
translation/zoom moves; large-parallax moves (orbit, crane) must be judged visually (`auto_na`).
"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

CORR_MIN = 0.98
RANGE_DEV_MAX = 0.25
INLIER_MIN = 0.6
_ANALYSIS = (640, 360)
_NORM = {"logscale": 0.05, "tx": 10.0, "ty": 10.0}  # "one unit of motion" per channel at analysis size
_CHANNELS = ("logscale", "rot", "tx", "ty")


def _gray_frames(video: Path, step: int, max_frames: int) -> list[np.ndarray]:
    cap = cv2.VideoCapture(str(video))
    frames, i = [], 0
    while i < max_frames:
        ok, frame = cap.read()
        if not ok:
            break
        if i % step == 0:
            frames.append(cv2.cvtColor(cv2.resize(frame, _ANALYSIS), cv2.COLOR_BGR2GRAY))
        i += 1
    cap.release()
    return frames


def camera_trajectory(video: Path, *, step: int = 4, max_frames: int = 120) -> dict:
    frames = _gray_frames(Path(video), step, max_frames)
    orb = cv2.ORB_create(2000)
    matcher = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
    cum = np.zeros(4)
    series = [cum.copy()]
    inliers = []
    for a, b in zip(frames[:-1], frames[1:]):
        ka, da = orb.detectAndCompute(a, None)
        kb, db = orb.detectAndCompute(b, None)
        ratio = 0.0
        if da is not None and db is not None and len(ka) >= 8 and len(kb) >= 8:
            matches = matcher.match(da, db)
            if len(matches) >= 8:
                pa = np.float32([ka[m.queryIdx].pt for m in matches])
                pb = np.float32([kb[m.trainIdx].pt for m in matches])
                M, mask = cv2.estimateAffinePartial2D(pa, pb, method=cv2.RANSAC, ransacReprojThreshold=3)
                if M is not None:
                    scale = float(np.hypot(M[0, 0], M[1, 0]))
                    cum = cum + np.array([np.log(scale), np.arctan2(M[1, 0], M[0, 0]), M[0, 2], M[1, 2]])
                    ratio = float(mask.mean())
        series.append(cum.copy())
        inliers.append(ratio)
    arr = np.array(series)
    out = {name: [float(v) for v in arr[:, k]] for k, name in enumerate(_CHANNELS)}
    out["inlier_mean"] = float(np.mean(inliers)) if inliers else 0.0
    return out


def compare(plate: Path, v2v: Path, *, step: int = 4) -> dict:
    a, b = camera_trajectory(plate, step=step), camera_trajectory(v2v, step=step)
    result: dict = {}
    for name in _CHANNELS:
        n = min(len(a[name]), len(b[name]))
        x, y = np.array(a[name][:n]), np.array(b[name][:n])
        span = float(np.ptp(x))
        corr = float(np.corrcoef(x, y)[0, 1]) if n > 2 and np.std(x) > 1e-9 and np.std(y) > 1e-9 else None
        result[name] = {
            "plate_total": float(x[-1]), "v2v_total": float(y[-1]), "corr": corr,
            "rmse_over_range": float(np.sqrt(np.mean((x - y) ** 2)) / span) if span > 1e-9 else None,
        }
    result["inlier_mean"] = {"plate": a["inlier_mean"], "v2v": b["inlier_mean"]}
    return result


def judge(metrics: dict, *, parallax: bool = False) -> str:
    """auto_pass | REVIEW | auto_na. Never returns a final PASS."""
    if parallax or metrics["inlier_mean"]["plate"] < INLIER_MIN:
        return "auto_na"
    size = {k: abs(metrics[k]["plate_total"]) / _NORM[k] for k in _NORM}
    axis = max(size, key=size.get)
    if size[axis] < 1.0:  # effectively static camera
        return "auto_na"
    m = metrics[axis]
    deviation = abs(m["v2v_total"] - m["plate_total"]) / abs(m["plate_total"])
    if m["corr"] is not None and m["corr"] >= CORR_MIN and deviation <= RANGE_DEV_MAX:
        return "auto_pass"
    return "REVIEW"


def _frame_at(video: Path, index: int) -> np.ndarray | None:
    cap = cv2.VideoCapture(str(video))
    cap.set(cv2.CAP_PROP_POS_FRAMES, index)
    ok, frame = cap.read()
    cap.release()
    return frame if ok else None


def _count(video: Path) -> int:
    cap = cv2.VideoCapture(str(video))
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.release()
    return n


def side_by_side(plate: Path, v2v: Path, out_png: Path, *, frames: tuple[int, ...] | None = None,
                 cell_w: int = 426) -> Path:
    n = max(_count(Path(plate)), 1)
    picks = frames or (0, n // 2, n - 1)
    rows = []
    for video in (Path(plate), Path(v2v)):
        cells = []
        for idx in picks:
            frame = _frame_at(video, idx)
            if frame is None:
                raise ValueError(f"cannot read frame {idx} of {video}")
            h = round(frame.shape[0] * cell_w / frame.shape[1])
            cells.append(cv2.resize(frame, (cell_w, h)))
        rows.append(np.hstack(cells))
    out_png = Path(out_png)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out_png), np.vstack(rows))
    return out_png
