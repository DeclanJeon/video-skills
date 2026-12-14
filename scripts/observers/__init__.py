"""Take observers (DES-61 §6): read-only measurements of a generated take.

Every observer exposes METRICS (the names it may write) and `run(video: Path, ctx: dict) -> list[dict]`. It never modifies the take. A metric that cannot be
measured (missing tool, no face, no audio, an exception) is returned as `unmeasured` with a reason; a value is never invented.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np


def observation(metric: str, value, unit: str, method: str, confidence_of_measure: str, frames_used: int | None = None, **extra) -> dict:
    return {"metric": metric, "value": value, "unit": unit, "method": method, "confidence_of_measure": confidence_of_measure, "frames_used": frames_used, **extra}


def unmeasured(metric: str, reason: str) -> dict:
    return {"metric": metric, "value": None, "status": "unmeasured", "reason": reason}


def sample_frames(video: Path, n: int = 8, width: int = 320) -> list[np.ndarray]:
    """Up to n BGR frames spread over the take (read-only)."""
    import cv2  # noqa: PLC0415
    cap = cv2.VideoCapture(str(video))
    try:
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if total <= 0:
            return []
        out = []
        for i in np.linspace(0, max(0, total - 1), num=min(n, total)).astype(int):
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(i))
            ok, f = cap.read()
            if ok:
                out.append(cv2.resize(f, (width, max(1, int(f.shape[0] * width / f.shape[1])))))
        return out
    finally:
        cap.release()


def decode_audio(path: Path, sr: int = 16000) -> np.ndarray:
    """Mono float32 samples in [-1, 1]. Raises RuntimeError (the registry turns it into `unmeasured`) when ffmpeg is absent or the file has no audio."""
    cmd = ["ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-i", str(path), "-map", "0:a:0", "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"]
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=300)
    except FileNotFoundError as exc:
        raise RuntimeError("ffmpeg not on PATH") from exc
    if proc.returncode != 0 or not proc.stdout:
        raise RuntimeError("no decodable audio stream")
    return np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float32) / 32768.0


def luma(frame_bgr: np.ndarray) -> np.ndarray:
    b, g, r = (frame_bgr[..., i].astype(np.float64) for i in range(3))
    return 0.114 * b + 0.587 * g + 0.299 * r
