"""Shared synthetic fixtures for the direction observers (DES-61 D4-0b): ffmpeg-encoded videos and audio with *known* ground truth.

Nothing here is a real take. Ground truth is planted by construction (a left-bright gradient, a warm tint, a 12 dB duck), so a test asserts what the
generator put in, not a threshold chosen to make a tool pass.
"""
from __future__ import annotations

import subprocess
import wave
from pathlib import Path

import numpy as np

W, H, FPS = 160, 90, 10
SR = 16000


def gradient(side: str, lo: int = 40, hi: int = 220) -> np.ndarray:
    ramp = np.linspace(hi, lo, W) if side == "left" else np.linspace(lo, hi, W) if side == "right" else np.full(W, (lo + hi) / 2)
    return np.repeat(np.tile(ramp, (H, 1))[..., None], 3, axis=2).astype(np.uint8)


def tinted(rgb: tuple[int, int, int]) -> np.ndarray:
    f = np.zeros((H, W, 3), np.uint8)
    f[..., 0], f[..., 1], f[..., 2] = rgb[2], rgb[1], rgb[0]       # BGR
    return f


def write_video(path: Path, frame: np.ndarray, seconds: float = 2.0, audio: np.ndarray | None = None) -> Path:
    n = int(seconds * FPS)
    cmd = ["ffmpeg", "-y", "-hide_banner", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    wav = None
    if audio is not None:
        wav = path.with_suffix(".tmp.wav")
        write_wav(wav, audio)
        cmd += ["-i", str(wav)]
    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "12"] + (["-c:a", "aac", "-shortest"] if audio is not None else []) + [str(path)]
    subprocess.run(cmd, input=b"".join(frame.tobytes() for _ in range(n)), check=True, capture_output=True)
    if wav:
        wav.unlink()
    return path


def write_wav(path: Path, x: np.ndarray) -> Path:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())
    return path


def tone(freq: float, seconds: float, amp: float) -> np.ndarray:
    t = np.arange(int(SR * seconds)) / SR
    return amp * np.sin(2 * np.pi * freq * t)


def clicks(seconds: float, per_s: float, amp: float, seed: int = 0) -> np.ndarray:
    """Short noise bursts at a known rate over silence."""
    rng = np.random.default_rng(seed)
    x = np.zeros(int(SR * seconds))
    for k in range(int(seconds * per_s)):
        s = int(k / per_s * SR)
        x[s: s + 400] = amp * rng.standard_normal(400)
    return x


def noise(seconds: float, amp: float, lowpass_hz: float | None = None, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    x = rng.standard_normal(int(SR * seconds))
    if lowpass_hz:
        spec = np.fft.rfft(x)
        spec[np.fft.rfftfreq(len(x), 1 / SR) > lowpass_hz] = 0
        x = np.fft.irfft(spec, len(x))
    return amp * x / np.max(np.abs(x))
