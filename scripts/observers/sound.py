"""Sound activity proxies (DES-61 §6): `arousal_proxy` from loudness and onset density, `brightness_proxy` from the spectral centroid.

No valence is ever produced: timbre/texture carries only a weak, unreliable emotional polarity signal, and a polarity from audio alone would be an
invented number. `dialogue_headroom_lu` needs real DX and MX stems (DES-52): it is measured by scripts/loudness_balance_check.py and otherwise unmeasured.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from . import decode_audio, observation, unmeasured

METRICS = ("arousal_proxy", "brightness_proxy", "dialogue_headroom_lu")
SR = 16000
FRAME = 800                     # 50 ms
RMS_DB_RANGE = (-50.0, -10.0)   # starting values (hypotheses): the dB span mapped to 0..1
ONSET_PER_S_MAX = 6.0           # starting value (hypothesis): onsets per second mapped to 1.0
CENTROID_MAX_HZ = 6000.0
ONSET_RISE_DB = 6.0


def features(x: np.ndarray, sr: int = SR) -> dict:
    n = len(x) // FRAME
    if n < 4:
        raise RuntimeError("audio too short")
    fr = x[: n * FRAME].reshape(n, FRAME)
    rms_db = 20 * np.log10(np.maximum(np.sqrt((fr ** 2).mean(axis=1)), 1e-9))
    active = rms_db > RMS_DB_RANGE[0]
    mean_db = float(10 * np.log10(np.mean(10 ** (rms_db[active] / 10)))) if active.any() else RMS_DB_RANGE[0]
    rise = np.diff(rms_db, prepend=rms_db[0])
    onsets = int(((rise > ONSET_RISE_DB) & (rms_db > RMS_DB_RANGE[0])).sum())
    spec = np.abs(np.fft.rfft(fr * np.hanning(FRAME), axis=1))
    freqs = np.fft.rfftfreq(FRAME, 1 / sr)
    cent = (spec * freqs).sum(axis=1) / np.maximum(spec.sum(axis=1), 1e-9)
    return {"mean_db": mean_db, "onset_density": onsets / (n * FRAME / sr), "centroid_hz": float(cent[active].mean()) if active.any() else 0.0}


def arousal(f: dict) -> float:
    lo, hi = RMS_DB_RANGE
    loud = float(np.clip((f["mean_db"] - lo) / (hi - lo), 0, 1))
    dens = float(np.clip(f["onset_density"] / ONSET_PER_S_MAX, 0, 1))
    return round((loud + dens) / 2, 3)


def run(video: Path, ctx: dict) -> list[dict]:
    out: list[dict] = []
    try:
        f = features(decode_audio(video))
        out.append(observation("arousal_proxy", arousal(f), "0-1", "mean RMS level and onset density (no tempo model): an activity proxy, not an emotion", "low", None, **{"mean_db": round(f["mean_db"], 1), "onset_density": round(f["onset_density"], 2)}))
        out.append(observation("brightness_proxy", round(float(np.clip(f["centroid_hz"] / CENTROID_MAX_HZ, 0, 1)), 3), "0-1", "spectral centroid over active frames", "low", None))
    except RuntimeError as exc:
        out += [unmeasured("arousal_proxy", str(exc)), unmeasured("brightness_proxy", str(exc))]
    dx, mx = ctx.get("dx"), ctx.get("mx")
    if dx and mx:
        try:
            import loudness_balance_check as lb  # noqa: PLC0415
            a, b = lb.measure(Path(dx)), lb.measure(Path(mx))
            out.append(observation("dialogue_headroom_lu", round(a["integrated_lufs"] - b["integrated_lufs"], 2), "LU", "DX minus MX integrated loudness from the real stems (DES-52)", "high", None))
        except (SystemExit, Exception) as exc:  # noqa: BLE001 - lb.measure exits on a missing tool
            out.append(unmeasured("dialogue_headroom_lu", f"stem measurement failed: {exc}"))
    else:
        out.append(unmeasured("dialogue_headroom_lu", "needs real DX and MX stems (a finished mix is never split)"))
    return out
