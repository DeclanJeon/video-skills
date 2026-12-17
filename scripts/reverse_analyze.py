#!/usr/bin/env python3
"""Awarded-corpus frame reverse-analysis (DES-65) — canonical repository script.

Two subcommands:
  analyze VIDEO --id ID [--label corpus|own] --out JSON [--summary-md MD]
              [--sheet-out sheets/ID.jpg] [--require-sheet]
              [--asr-model none|tiny.en|base.en] [--face-model PATH] [--tmp-dir DIR]
  review-check --analysis-dir DIR --reviews-dir DIR [--sheets-dir DIR]
              [--expect corpus=20,own=6] [--json]

Measurement is evidence-first and offline: ffmpeg/ffprobe decode only. OpenCV is
an optional dependency used solely for YuNet face detection; the L1 stream
measurements use numpy and continue unchanged when cv2 or the model is absent.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

SCHEMA = "reverse-analysis-v1"
SHEET_ALGORITHM = (
    "reverse36-v1: 0.0-4.5s 0.5s 10 frames + 26 evenly spaced "
    "5.0..duration-0.2; no 5.0 duplicate"
)
DEFAULT_FACE_MODEL = (
    Path(__file__).resolve().parent / "models" / "face_detection_yunet_2023mar.onnx"
)
AUDIO_KEYS = (
    "measured", "silence_ratio", "voiced_ratio", "mean_db", "max_db",
    "dynamic_range_db", "onset_rate_per_min", "tempo_bpm_estimate",
    "voice_band_ratio", "spectral_centroid_hz", "speech_modulation_index",
)
ASR_KEYS = (
    "model", "segments", "words", "speech_coverage", "wpm_over_video",
    "wpm_over_speech",
)


class AsrUnavailable(RuntimeError):
    pass


class InputError(RuntimeError):
    pass


# ---------------------------------------------------------------------------
# ffprobe / ffmpeg helpers
# ---------------------------------------------------------------------------

def _require_tool(name: str) -> str:
    exe = shutil.which(name)
    if not exe:
        raise RuntimeError(f"{name} not found on PATH")
    return exe


def probe(path: Path) -> dict:
    _require_tool("ffprobe")
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_format",
         "-show_streams", str(path)],
        capture_output=True, text=True, check=False,
    )
    if r.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {(r.stderr or '')[-300:]}")
    d = json.loads(r.stdout or "{}")
    v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"), None)
    a = next((s for s in d.get("streams", []) if s.get("codec_type") == "audio"), None)
    if not v:
        raise RuntimeError("no video stream")
    rate = v.get("avg_frame_rate") or v.get("r_frame_rate") or "0/1"
    try:
        num, den = rate.split("/")
        fps = float(num) / float(den) if float(den) else 0.0
    except (ValueError, ZeroDivisionError):
        fps = 0.0
    dur = float(d.get("format", {}).get("duration") or v.get("duration") or 0)
    w = int(v.get("width") or 0)
    h = int(v.get("height") or 0)
    try:
        size_mb = path.stat().st_size / (1024 * 1024)
    except OSError:
        size_mb = 0.0
    return {
        "duration_s": round(dur, 3),
        "width": w,
        "height": h,
        "fps": round(fps, 3),
        "aspect": round(w / max(1, h), 3),
        "vcodec": v.get("codec_name"),
        "acodec": a.get("codec_name") if a else None,
        "has_audio": a is not None,
        "size_mb": round(size_mb, 1),
        "bitrate_kbps": round(float(d.get("format", {}).get("bit_rate") or 0) / 1000.0, 1),
    }


def _iter_rawvideo(path: Path, vf: str, width: int, height: int):
    """Decode any codec through ffmpeg into raw rgb24 frames (bounded memory)."""
    ffmpeg = _require_tool("ffmpeg")
    cmd = [
        ffmpeg, "-v", "error", "-i", str(path), "-vf", vf,
        "-pix_fmt", "rgb24", "-f", "rawvideo", "-",
    ]
    proc = subprocess.Popen(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=10 ** 8
    )
    size = width * height * 3
    try:
        while True:
            buf = proc.stdout.read(size)
            if len(buf) < size:
                break
            yield np.frombuffer(buf, dtype=np.uint8).reshape(height, width, 3)
    finally:
        try:
            proc.stdout.close()
        except Exception:
            pass
        err = b""
        try:
            err = proc.stderr.read()
        except Exception:
            pass
        try:
            proc.stderr.close()
        except Exception:
            pass
        rc = proc.wait()
        if rc != 0 and err:
            # Surface decode failures only when no frame could be decoded; the
            # generator consumer can inspect frames_measured == 0.
            sys.stderr.write(f"ffmpeg decode warning: {err.decode('utf-8', 'ignore')[-200:]}\n")


# ---------------------------------------------------------------------------
# L1 frame stream measurements (numpy only; no cv2)
# ---------------------------------------------------------------------------

def _resize_gray(g: np.ndarray, tw: int, th: int) -> np.ndarray:
    ys = (np.arange(th) * g.shape[0] / th).astype(np.int32)
    xs = (np.arange(tw) * g.shape[1] / tw).astype(np.int32)
    return g[ys][:, xs].astype(np.float32)


def _phase_corr(prev_gray: np.ndarray, gray: np.ndarray, hann: np.ndarray) -> tuple[float, float, float]:
    try:
        a = _resize_gray(prev_gray, 96, 54) * hann
        b = _resize_gray(gray, 96, 54) * hann
        fa = np.fft.rfft2(a)
        fb = np.fft.rfft2(b)
        cross = fa * np.conj(fb)
        cross = cross / np.maximum(np.abs(cross), 1e-9)
        corr = np.fft.irfft2(cross, s=a.shape)
        py, px = np.unravel_index(int(np.argmax(corr)), corr.shape)
        h, w = a.shape
        dy = py if py <= h // 2 else py - h
        dx = px if px <= w // 2 else px - w
        return float(dx), float(dy), float(corr[py, px])
    except Exception:
        return 0.0, 0.0, 0.0


def _frame_stats(fr: np.ndarray, prev_gray, prev_hist, idx: int, hann):
    rgb = fr.astype(np.float32)
    r = rgb[:, :, 0]
    g = rgb[:, :, 1]
    b = rgb[:, :, 2]
    gray = 0.299 * r + 0.587 * g + 0.114 * b
    luma = float(gray.mean())
    contrast = float(gray.std())
    mx = np.maximum(np.maximum(r, g), b)
    mn = np.minimum(np.minimum(r, g), b)
    delta = mx - mn
    sat = float(np.where(mx > 0, delta / np.maximum(mx, 1e-6) * 255.0, 0.0).mean())
    warmth = round(float((r.mean() - b.mean()) / 255.0), 4)
    dark = float((gray < 20).mean())
    bright = float((gray > 235).mean())
    rm, gm, bm = float(r.mean()), float(g.mean()), float(b.mean())
    rg = rm - gm
    yb = 0.5 * (rm + gm) - bm
    colorfulness = round(math.sqrt(rg * rg + yb * yb) * 1.3, 2)

    # HSV-style hue (0..180) / saturation (0..256) histogram, 12x4 bins
    h = np.zeros_like(mx)
    nz = delta > 0
    if np.any(nz):
        rmax = (mx == r) & nz
        gmax = (mx == g) & nz & ~rmax
        bmax = (mx == b) & nz & ~rmax & ~gmax
        denom = np.maximum(delta, 1e-6)
        h[rmax] = ((g - b)[rmax] / denom[rmax]) % 6.0
        h[gmax] = ((b - r)[gmax] / denom[gmax]) + 2.0
        h[bmax] = ((r - g)[bmax] / denom[bmax]) + 4.0
        h = h * 30.0
    s = np.where(mx > 0, delta / np.maximum(mx, 1e-6) * 255.0, 0.0)
    hist, _, _ = np.histogram2d(
        h.ravel(), s.ravel(), bins=[12, 4], range=[[0.0, 180.0], [0.0, 256.0]]
    )
    hist = hist.astype(np.float32).ravel()
    tot = float(hist.sum())
    if tot > 0:
        hist = hist / tot

    diff = 0.0
    hist_dist = 0.0
    dx = dy = resp = 0.0
    if prev_gray is not None:
        diff = float(np.abs(gray - prev_gray).mean())
        h1 = prev_hist - prev_hist.mean()
        h2 = hist - hist.mean()
        denom = math.sqrt(float((h1 * h1).sum()) * float((h2 * h2).sum()))
        corr = float((h1 * h2).sum() / denom) if denom > 1e-12 else 0.0
        hist_dist = 1.0 - corr
        if idx % 2 == 0:
            dx, dy, resp = _phase_corr(prev_gray, gray, hann)
    score = 0.65 * max(0.0, hist_dist) + 0.35 * min(1.0, diff / 40.0)
    return {
        "luma": round(luma, 1),
        "con": round(contrast, 1),
        "sat": round(sat, 1),
        "warm": warmth,
        "dark": round(dark, 3),
        "bright": round(bright, 3),
        "cf": colorfulness,
        "diff": round(diff, 2),
        "hdist": round(hist_dist, 3),
        "dx": round(dx, 2),
        "dy": round(dy, 2),
        "resp": round(resp, 2),
        "score": round(score, 3),
    }, gray, hist


def _load_face_model(face_model_arg: str | None) -> tuple[Path | None, str | None]:
    if face_model_arg:
        p = Path(face_model_arg).expanduser()
        if p.is_file():
            return p, None
        return None, f"face model not found: {p}"
    p = DEFAULT_FACE_MODEL
    if p.is_file():
        return p, None
    return None, f"face model not found: {p}"


def _face_pass(path: Path, meta: dict, model_path: Path) -> tuple[list, bool, str | None]:
    try:
        import cv2  # optional dependency, imported only for face detection
    except Exception as exc:  # noqa: BLE001
        return [], False, f"cv2 unavailable: {type(exc).__name__}: {exc}"
    if model_path is None or not model_path.is_file():
        return [], False, "face model unavailable"
    FH = max(20, int(round(480 * meta["height"] / max(1, meta["width"]) / 2)) * 2)
    samples = []
    try:
        det = cv2.FaceDetectorYN.create(
            str(model_path), "", (480, FH), score_threshold=0.55
        )
        for k, fr in enumerate(_iter_rawvideo(path, f"fps=2,scale=480:{FH}", 480, FH)):
            bgr = cv2.cvtColor(fr, cv2.COLOR_RGB2BGR)
            _, faces = det.detect(bgr)
            count = 0 if faces is None else int(len(faces))
            if count:
                areas = [float(fc[2] * fc[3]) for fc in faces]
                ratio = round(max(areas) / float(480 * FH), 4)
                fc = faces[int(np.argmax(areas))]
                cx = (fc[0] + fc[2] / 2.0) / 480.0
                cy = (fc[1] + fc[3] / 2.0) / float(FH)
                off = round(math.hypot(cx - 0.5, cy - 0.45), 3)
            else:
                ratio, off = 0.0, None
            samples.append({
                "t": round(k / 2.0, 2), "count": count,
                "ratio": ratio, "off": off,
            })
    except Exception as exc:  # noqa: BLE001 - face pass is optional evidence
        return [], False, f"face pass failed: {type(exc).__name__}: {exc}"
    return samples, True, None


def video_pass(path: Path, meta: dict, face_model_arg: str | None) -> dict:
    fps = float(meta.get("fps") or 25.0)
    if fps <= 1 or fps > 240:
        fps = 25.0
    W = 160
    H = max(2, int(round(W * meta["height"] / max(1, meta["width"]) / 2)) * 2)
    hann = np.outer(np.hanning(54), np.hanning(96)).astype(np.float32)
    frames = []
    cut_candidates = []
    prev_gray = None
    prev_hist = None
    idx = 0
    for fr in _iter_rawvideo(path, f"scale={W}:{H}", W, H):
        t = idx / fps
        st, prev_gray, prev_hist = _frame_stats(fr, prev_gray, prev_hist, idx, hann)
        score = st.pop("score")
        if prev_gray is not None or idx > 0:
            pass
        frame_rec = {"t": round(t, 3), **{k: st[k] for k in
                     ("luma", "con", "sat", "warm", "dark", "bright", "cf",
                      "diff", "hdist", "dx", "dy", "resp")}}
        frames.append(frame_rec)
        if idx > 0:
            diff = st["diff"]
            hdist = st["hdist"]
            if ((hdist > 0.42 and diff > 12.0) or diff > 34.0
                    or (hdist > 0.62 and diff > 7.0)):
                cut_candidates.append((round(t, 3), score, round(diff, 2), round(hdist, 3)))
        idx += 1

    model_path, face_reason = _load_face_model(face_model_arg)
    faces = []
    face_available = False
    if model_path is not None:
        faces, face_available, face_reason = _face_pass(path, meta, model_path)
    else:
        # Still verify cv2 availability for a clearer reason if both are absent.
        try:
            import cv2  # noqa: F401
        except Exception as exc:  # noqa: BLE001
            face_reason = f"{face_reason}; cv2 unavailable: {type(exc).__name__}: {exc}"
    return {
        "fps": fps,
        "n_frames": len(frames),
        "frames": frames,
        "cuts_raw": cut_candidates,
        "faces": faces,
        "face_available": face_available,
        "face_reason": face_reason,
    }


# ---------------------------------------------------------------------------
# L2 audio measurements
# ---------------------------------------------------------------------------

def _unmeasured_audio(reason: str) -> dict:
    out = {k: None for k in AUDIO_KEYS}
    out["measured"] = False
    out["_reason"] = reason
    return out


def audio_pass(path: Path, workdir: Path, duration: float) -> dict:
    """Decode to mono 16k PCM and measure loudness, silence, onsets, speech-likeness."""
    wav = workdir / "audio.f32"
    ffmpeg = _require_tool("ffmpeg")
    r = subprocess.run(
        [ffmpeg, "-y", "-v", "error", "-i", str(path), "-vn", "-ac", "1",
         "-ar", "16000", "-f", "f32le", str(wav)],
        capture_output=True,
    )
    if r.returncode != 0 or not wav.exists() or wav.stat().st_size == 0:
        reason = (r.stderr or b"").decode("utf-8", "ignore")[-200:] or "no audio stream"
        return _unmeasured_audio(reason)
    x = np.fromfile(wav, dtype=np.float32)
    wav.unlink(missing_ok=True)
    sr = 16000
    if x.size < sr // 2:
        return _unmeasured_audio("audio too short")
    x = x / max(1e-6, float(np.max(np.abs(x))))
    hop = int(sr * 0.02)
    win = int(sr * 0.04)
    n = max(1, (len(x) - win) // hop)
    frames = np.lib.stride_tricks.sliding_window_view(x, win)[::hop][:n]
    rms = np.sqrt((frames ** 2).mean(axis=1) + 1e-12)
    db = np.maximum(20 * np.log10(rms + 1e-12), -90.0)
    silence_ratio = float((db < -42).mean())
    voiced_ratio = float((db > -32).mean())

    # 1-second bin envelope loudness curve (DES-65 canonical)
    secs = int(math.ceil(len(x) / sr))
    loud_sec = [
        round(float(db[i * 50:(i + 1) * 50].mean()) if db[i * 50:(i + 1) * 50].size else -90.0, 1)
        for i in range(secs)
    ]

    nfft = 1024
    hop2 = 512
    segs = np.lib.stride_tricks.sliding_window_view(x, nfft)[::hop2]
    if segs.shape[0] > 4000:
        step = int(math.ceil(segs.shape[0] / 4000))
        segs = segs[::step]
        hop_eff = hop2 * step
    else:
        hop_eff = hop2
    w = np.hanning(nfft).astype(np.float32)
    mag = np.abs(np.fft.rfft(segs * w, axis=1))
    freqs = np.fft.rfftfreq(nfft, 1.0 / sr)
    mag = mag / (mag.sum(axis=1, keepdims=True) + 1e-9)
    flux = np.maximum(0.0, np.diff(mag, axis=0)).sum(axis=1) if mag.shape[0] > 1 else np.zeros(0)
    if flux.size > 3:
        thr = float(np.mean(flux) + 1.0 * np.std(flux))
        onsets = int(((flux[1:-1] > thr) & (flux[1:-1] > flux[:-2])
                      & (flux[1:-1] > flux[2:])).sum())
        onset_rate = round(onsets / max(1e-6, len(x) / sr) * 60, 1)
    else:
        onset_rate = 0.0
    tempo = None
    if flux.size > 100:
        f = flux - flux.mean()
        ac = np.correlate(f, f, mode="full")[len(f) - 1:]
        fps_env = sr / hop_eff
        lo, hi = int(fps_env * 60 / 180), int(fps_env * 60 / 60)
        if hi < len(ac) and hi > lo:
            lag = lo + int(np.argmax(ac[lo:hi]))
            if lag > 0:
                tempo = round(60.0 * fps_env / lag, 1)
    voice_band = (freqs >= 300) & (freqs <= 3400)
    voice_ratio = float(mag[:, voice_band].sum(axis=1).mean())
    centroid = float((mag * freqs).sum(axis=1).mean())
    vb_env = np.sqrt((mag[:, voice_band] ** 2).sum(axis=1))
    fps_env = sr / hop_eff
    mod_index = None
    if vb_env.size > 32 and fps_env > 10:
        vb_env = vb_env - vb_env.mean()
        spec = np.abs(np.fft.rfft(vb_env))
        fmod = np.fft.rfftfreq(len(vb_env), 1.0 / fps_env)
        tot = spec[1:].sum() + 1e-9
        mod_index = round(float(spec[(fmod >= 2) & (fmod <= 8)].sum() / tot), 3)
    return {
        "measured": True,
        "silence_ratio": round(silence_ratio, 3),
        "voiced_ratio": round(voiced_ratio, 3),
        "mean_db": round(float(db.mean()), 1),
        "max_db": round(float(db.max()), 1),
        "dynamic_range_db": round(float(np.percentile(db, 95) - np.percentile(db, 5)), 1),
        "onset_rate_per_min": onset_rate,
        "tempo_bpm_estimate": tempo,
        "voice_band_ratio": round(voice_ratio, 3),
        "spectral_centroid_hz": round(centroid, 0),
        "speech_modulation_index": mod_index,
        "loudness_db_per_s": loud_sec,
    }


# ---------------------------------------------------------------------------
# Cut detection / shot summary
# ---------------------------------------------------------------------------

def detect_cuts(cuts_raw: list, fps: float, min_shot_s: float = 0.25) -> list[float]:
    clusters = []
    for t, score, diff, hdist in sorted(cuts_raw, key=lambda c: c[0]):
        if clusters and t - clusters[-1][0] < min_shot_s:
            if score > clusters[-1][1]:
                clusters[-1] = [t, score]
            continue
        clusters.append([t, score])
    return [c[0] for c in clusters]


def _empty_asr() -> dict:
    return {k: None for k in ASR_KEYS}


def summarize_shots(meta: dict, vp: dict, audio: dict, asr: dict) -> dict:
    frames = vp["frames"]
    duration = float(meta.get("duration_s") or 0.0)
    cuts = [c for c in detect_cuts(vp["cuts_raw"], vp.get("fps", 25.0))
            if 0.05 < c < duration - 0.05]
    edges = [0.0] + cuts + [duration if duration > 0 else
                            (frames[-1]["t"] if frames else 0.0)]
    face_available = bool(vp.get("face_available"))
    shots = []
    for i in range(len(edges) - 1):
        a, b = edges[i], edges[i + 1]
        dur = b - a
        if dur < 0.12:
            continue
        sel = [f for f in frames if a <= f["t"] < b]
        if not sel:
            continue

        def avg(k):
            vals = [f[k] for f in sel if f.get(k) is not None]
            return float(np.mean(vals)) if vals else 0.0

        if face_available:
            faces = [
                fs["ratio"] for fs in (vp.get("faces") or [])
                if a <= fs["t"] <= b and fs.get("ratio") is not None
            ]
            fr_ratio = max(faces) if faces else 0.0
            if fr_ratio >= 0.10:
                size = "ECU/CU"
            elif fr_ratio >= 0.03:
                size = "MCU"
            elif fr_ratio >= 0.008:
                size = "MS"
            elif fr_ratio > 0.0:
                size = "WS/EIS"
            else:
                size = "NOFACE/insert"
            fr_ratio = round(fr_ratio, 4)
        else:
            fr_ratio = None
            size = "unmeasured"
        dx = avg("dx")
        dy = avg("dy")
        shots.append({
            "i": len(shots) + 1,
            "start": round(a, 2),
            "end": round(b, 2),
            "dur": round(dur, 2),
            "luma": round(avg("luma"), 1),
            "contrast": round(avg("con"), 1),
            "sat": round(avg("sat"), 1),
            "warm": round(avg("warm"), 4),
            "motion": round(avg("diff"), 2),
            "pan": round(math.hypot(dx, dy), 2),
            "face_ratio": fr_ratio,
            "size_proxy": size,
            "speech": None,
            "mean_db": None,
            "words": None,
            "wpm_equiv": None,
        })

    if audio.get("measured"):
        loud = audio.get("loudness_db_per_s") or []
        for s in shots:
            a = int(s["start"])
            b = max(a, int(math.ceil(s["end"])))
            vals = loud[a:b] if a < len(loud) else []
            s["mean_db"] = round(float(np.mean(vals)), 1) if vals else None

    segs = (asr or {}).get("segments")
    if segs is not None:
        for s in shots:
            words = 0.0
            for seg in segs:
                if seg["end"] <= s["start"] or seg["start"] >= s["end"]:
                    continue
                overlap = min(seg["end"], s["end"]) - max(seg["start"], s["start"])
                if overlap > 0 and seg["end"] > seg["start"]:
                    words += float(seg.get("words", 0)) * overlap / (seg["end"] - seg["start"])
            s["words"] = round(words, 2)
            s["wpm_equiv"] = round(words / max(0.01, s["dur"]) * 60, 1)

    durs = np.array([s["dur"] for s in shots]) if shots else np.array([0.0])
    total = float(durs.sum()) or 1.0
    asl = float(durs.mean()) if shots else 0.0
    hook = [s for s in shots if s["start"] < 15.0]
    rhythm = {
        "shot_count": len(shots),
        "asl_s": round(asl, 2),
        "median_s": round(float(np.median(durs)), 2),
        "p10_s": round(float(np.percentile(durs, 10)), 2),
        "p90_s": round(float(np.percentile(durs, 90)), 2),
        "max_s": round(float(durs.max()), 2),
        "frac_lt_1s": round(float((durs < 1.0).mean()), 3),
        "frac_lt_2_5s": round(float((durs < 2.5).mean()), 3),
        "frac_lt_4s": round(float((durs < 4.0).mean()), 3),
        "frac_gt_8s": round(float((durs > 8.0).mean()), 3),
        "cuts_per_min": round(len(shots) / max(0.01, total / 60.0), 2),
        "hook_first_15s_shots": len(hook),
        "hook_first_15s_asl": round(float(np.mean([s["dur"] for s in hook])), 2) if hook else 0.0,
    }
    nb30 = max(1, int(math.ceil(duration / 30.0)))
    pace = [
        len([s for s in shots if k * 30.0 <= s["start"] < (k + 1) * 30.0])
        for k in range(nb30)
    ]
    e_bins = []
    for k in range(max(1, int(math.ceil(duration / 5.0)))):
        lo, hi = k * 5.0, (k + 1) * 5.0
        sel = [f for f in frames if lo <= f["t"] < hi]
        m = float(np.mean([f["diff"] for f in sel])) if sel else 0.0
        c = len([s for s in shots if lo <= s["start"] < hi])
        ld = None
        if audio.get("measured"):
            loud = audio.get("loudness_db_per_s") or []
            vals = loud[int(lo):int(hi)] if int(lo) < len(loud) else []
            ld = round(float(np.mean(vals)), 1) if vals else None
        e_bins.append({"t": k * 5, "diff": round(m, 2), "cuts": c, "db": ld})

    def third(a, b):
        ss = [s for s in shots if a <= s["start"] < b]
        if not ss:
            return {"shots": 0, "asl": 0.0, "cu_like": 0.0, "motion": 0.0,
                    "luma": 0.0, "warm": 0.0}
        return {
            "shots": len(ss),
            "asl": round(float(np.mean([s["dur"] for s in ss])), 2),
            "cu_like": round(float(np.mean([s["size_proxy"] == "ECU/CU" for s in ss])), 3),
            "motion": round(float(np.mean([s["motion"] for s in ss])), 2),
            "luma": round(float(np.mean([s["luma"] for s in ss])), 1),
            "warm": round(float(np.mean([s["warm"] for s in ss])), 4),
        }

    thirds = {
        "t1": third(0.0, duration / 3.0),
        "t2": third(duration / 3.0, 2.0 * duration / 3.0),
        "t3": third(2.0 * duration / 3.0, duration + 1.0),
    }
    if not face_available:
        size_mix = {"unmeasured": len(shots)}
    else:
        size_mix = {}
        for s in shots:
            size_mix[s["size_proxy"]] = size_mix.get(s["size_proxy"], 0) + 1

    def mean_field(lst, key):
        return float(np.mean(lst)) if lst else 0.0

    color = {
        "mean_luma": round(mean_field([f["luma"] for f in frames], "luma"), 1),
        "mean_sat": round(mean_field([f["sat"] for f in frames], "sat"), 1),
        "mean_warmth": round(mean_field([f["warm"] for f in frames], "warm"), 4),
        "mean_contrast": round(mean_field([f["con"] for f in frames], "con"), 1),
        "mean_colorfulness": round(mean_field([f["cf"] for f in frames], "cf"), 1),
        "dark_frame_ratio": round(float(np.mean([f["dark"] > 0.5 for f in frames])) if frames else 0.0, 3),
        "bright_frame_ratio": round(float(np.mean([f["bright"] > 0.5 for f in frames])) if frames else 0.0, 3),
    }
    motion_all = [f["diff"] for f in frames[1:]]
    motion = {
        "mean_diff": round(float(np.mean(motion_all)) if motion_all else 0.0, 2),
        "p50_diff": round(float(np.percentile(motion_all, 50)) if motion_all else 0.0, 2),
        "p90_diff": round(float(np.percentile(motion_all, 90)) if motion_all else 0.0, 2),
        "static_ratio": round(float(np.mean(np.array(motion_all) < 0.8)) if motion_all else 0.0, 3),
        "high_motion_ratio": round(float(np.mean(np.array(motion_all) > 12)) if motion_all else 0.0, 3),
    }
    return {
        "shots": shots,
        "rhythm": rhythm,
        "pace_cuts_per_30s": pace,
        "energy_5s": e_bins,
        "thirds": thirds,
        "size_mix": size_mix,
        "color": color,
        "motion": motion,
    }


# ---------------------------------------------------------------------------
# ASR
# ---------------------------------------------------------------------------

def import_whisper():
    try:
        import whisper  # type: ignore
        return whisper
    except Exception as exc:  # noqa: BLE001
        raise AsrUnavailable(f"{type(exc).__name__}: {exc}") from exc


def transcribe(path: Path, model_name: str, duration: float, whisper_mod=None) -> dict:
    if not model_name or model_name == "none":
        return _empty_asr()
    if whisper_mod is None:
        whisper_mod = import_whisper()
    model = whisper_mod.load_model(model_name, device="cpu")
    res = model.transcribe(
        str(path), fp16=False, language="en", verbose=False,
        condition_on_previous_text=False,
    )
    segs = []
    words_total = 0
    speech_dur = 0.0
    for s in res.get("segments", []):
        start = round(float(s.get("start", 0)), 2)
        end = round(float(s.get("end", 0)), 2)
        txt = (s.get("text") or "").strip()
        w = len(txt.split())
        words_total += w
        if end > start:
            speech_dur += end - start
        segs.append({"start": start, "end": end, "text": txt, "words": w})
    speech_coverage = round(speech_dur / duration, 3) if duration > 0 else 0.0
    wpm_over_video = round(words_total / (duration / 60.0), 1) if duration > 0 else 0.0
    wpm_over_speech = round(words_total / (speech_dur / 60.0), 1) if speech_dur > 0 else 0.0
    return {
        "model": model_name,
        "segments": segs,
        "words": words_total,
        "speech_coverage": speech_coverage,
        "wpm_over_video": wpm_over_video,
        "wpm_over_speech": wpm_over_speech,
    }


# ---------------------------------------------------------------------------
# Markdown summary
# ---------------------------------------------------------------------------

def write_markdown(res: dict, out_md: Path, notes: list[str] | None = None) -> None:
    notes = [*(notes or []),
             f"source_url: {res.get('source_url') or '(not recorded)'}",
             f"sha256: {res.get('sha256') or '(not recorded)'}",
             f"rights_note: {res.get('rights_note') or 'unverified'}"]
    m = res["meta"]
    r = res["rhythm"]
    c = res["color"]
    mo = res["motion"]
    a = res.get("audio", {})
    lines = [f"# {res['id']} — frame-level reverse-analysis", ""]
    lines.append(
        f"- source: `{res['source']}` ({m['width']}x{m['height']} @ {m['fps']}fps, {m['duration_s']}s)"
    )
    lines.append(
        f"- shots: {r['shot_count']} · ASL {r['asl_s']}s (median {r['median_s']}s, "
        f"p10 {r['p10_s']} / p90 {r['p90_s']}), <1s {r['frac_lt_1s']*100:.0f}% · "
        f"<2.5s {r['frac_lt_2_5s']*100:.0f}% · >8s {r['frac_gt_8s']*100:.0f}%"
    )
    lines.append(f"- hook first 15s: {r['hook_first_15s_shots']} shots, ASL {r['hook_first_15s_asl']}s")
    lines.append(
        f"- color: luma {c['mean_luma']} · sat {c['mean_sat']} · warmth {c['mean_warmth']:+.3f} · "
        f"contrast {c['mean_contrast']} · dark {c['dark_frame_ratio']*100:.0f}% / "
        f"bright {c['bright_frame_ratio']*100:.0f}%"
    )
    lines.append(
        f"- motion: diff mean {mo['mean_diff']} p90 {mo['p90_diff']} · "
        f"static {mo['static_ratio']*100:.0f}% · high-motion {mo['high_motion_ratio']*100:.0f}%"
    )
    lines.append(f"- size proxy: {res['size_mix']}")
    if a.get("measured"):
        lines.append(
            f"- audio: silence {a['silence_ratio']*100:.0f}% · mean {a['mean_db']}dB · "
            f"dynamic {a['dynamic_range_db']}dB · onsets/min {a['onset_rate_per_min']} · "
            f"tempo~{a['tempo_bpm_estimate']} · voice-band {a['voice_band_ratio']} · "
            f"mod {a['speech_modulation_index']}"
        )
    else:
        lines.append("- audio: unmeasured (no audio stream or decode unavailable)")
    asr = res.get("asr") or {}
    if asr.get("segments") is not None:
        lines.append(
            f"- ASR ({asr.get('model')}): {asr.get('words')} words, "
            f"coverage {asr.get('speech_coverage')}, {asr.get('wpm_over_video')} wpm/video, "
            f"{asr.get('wpm_over_speech')} wpm/speech, {len(asr['segments'])} segments"
        )
    else:
        lines.append("- ASR: unmeasured (model=null, segments=null)")
    if notes:
        for note in notes:
            lines.append(f"- note: {note}")
    lines.append("")
    lines.append("## thirds")
    for k in ("t1", "t2", "t3"):
        v = res["thirds"].get(k) or {}
        if v:
            lines.append(
                f"- {k}: shots {v.get('shots', 0)} · asl {v.get('asl', 0)} · "
                f"cu-like {v.get('cu_like', 0):.0%} · motion {v.get('motion', 0)} · "
                f"luma {v.get('luma', 0)} · warm {v.get('warm', 0):+.3f}"
            )
    lines.append("")
    lines.append("## shots (first 80)")
    lines.append("| # | start | dur | luma | sat | warm | motion | pan | size | fr | db |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for s in res["shots"][:80]:
        lines.append(
            f"| {s['i']} | {s['start']} | {s['dur']} | {s['luma']} | {s['sat']} | "
            f"{s['warm']:+.3f} | {s['motion']} | {s['pan']} | {s['size_proxy']} | "
            f"{s['face_ratio']} | {s.get('mean_db')} |"
        )
    if len(res["shots"]) > 80:
        lines.append(f"... ({len(res['shots'])-80} more shots in JSON)")
    if asr.get("segments"):
        lines.append("")
        lines.append("## transcript (ASR)")
        for seg in asr["segments"][:120]:
            lines.append(f"- [{seg['start']:.1f}-{seg['end']:.1f}] {seg['text']}")
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# analyze command
# ---------------------------------------------------------------------------

def _tmp_root(tmp_dir_arg: str | None) -> Path:
    if tmp_dir_arg:
        root = Path(tmp_dir_arg).expanduser()
    else:
        env = os.environ.get("TMPDIR") or os.environ.get("TEMP") or os.environ.get("TMP")
        root = Path(env).expanduser() if env else Path(tempfile.gettempdir())
    root.mkdir(parents=True, exist_ok=True)
    return root


def cmd_analyze(a) -> int:
    path = Path(a.video).expanduser().resolve()
    if not path.is_file():
        print(f"error: video file not found: {path}", file=sys.stderr)
        return 2
    whisper_mod = None
    if a.asr_model and a.asr_model != "none":
        try:
            whisper_mod = import_whisper()
        except AsrUnavailable as exc:
            print(f"ASR_MODEL_UNAVAILABLE: {exc}", file=sys.stderr)
            return 2
    root = _tmp_root(a.tmp_dir)
    work = Path(tempfile.mkdtemp(prefix="va_", dir=str(root)))
    try:
        meta = probe(path)
        vp = video_pass(path, meta, a.face_model)
        audio_internal = audio_pass(path, work, meta["duration_s"])
        asr = transcribe(path, a.asr_model or "none", meta["duration_s"], whisper_mod)
        summary = summarize_shots(meta, vp, audio_internal, asr)
        audio_out = {}
        for k in AUDIO_KEYS:
            if k == "measured":
                audio_out[k] = bool(audio_internal.get("measured"))
            else:
                audio_out[k] = audio_internal.get(k) if audio_out["measured"] else None
        audio_curves = {
            "loudness_db_per_s": audio_internal.get("loudness_db_per_s")
            if audio_internal.get("measured") else None
        }
        import hashlib as _hashlib
        _sha = _hashlib.sha256()
        with open(path, "rb") as _f:
            for _chunk in iter(lambda: _f.read(1 << 20), b""):
                _sha.update(_chunk)
        res = {
            "schema": SCHEMA,
            "id": a.id,
            "label": a.label,
            "source": str(path),
            # Round 15 reference intake: pin what was analyzed and its rights.
            "source_url": getattr(a, "source_url", None),
            "sha256": _sha.hexdigest(),
            "rights_note": getattr(a, "rights_note", None) or "unverified: owner/license/consent not recorded at intake",
            "meta": meta,
            "audio": audio_out,
            "asr": asr,
            **summary,
            "audio_curves": audio_curves,
            "frames_measured": vp["n_frames"],
        }
        notes = []
        if not vp.get("face_available"):
            reason = vp.get("face_reason") or "face detector unavailable"
            notes.append(f"face metrics unmeasured ({reason})")
            print(f"warning: face metrics unmeasured ({reason})", file=sys.stderr)
        if not audio_internal.get("measured"):
            notes.append(f"audio unmeasured ({audio_internal.get('_reason')})")
        out = Path(a.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        if a.summary_md:
            md = Path(a.summary_md)
            md.parent.mkdir(parents=True, exist_ok=True)
            write_markdown(res, md, notes)

        exit_code = 0
        if a.sheet_out:
            sheet_path = Path(a.sheet_out).resolve()
            try:
                rel = os.path.relpath(out.resolve(), sheet_path.parent.parent.resolve())
            except Exception:
                rel = str(out)
            rel = rel.replace(os.sep, "/")
            script = Path(__file__).resolve().parent / "video_contact_sheet.py"
            env = os.environ.copy()
            env["TMPDIR"] = str(root)
            sheet_cmd = [
                sys.executable, str(script), str(path), "--kind", "reverse36",
                "--id", a.id, "--label", a.label, "--out", a.sheet_out,
                "--source-analysis", rel,
            ]
            proc = subprocess.run(sheet_cmd, capture_output=True, text=True, env=env)
            if proc.returncode != 0:
                msg = (proc.stderr or proc.stdout or "").strip()[-300:]
                print(f"warning: contact sheet generation failed: {msg}", file=sys.stderr)
                if a.require_sheet:
                    exit_code = 2
        elif a.require_sheet:
            print("warning: --require-sheet given without --sheet-out", file=sys.stderr)
            exit_code = 2
        print(json.dumps({
            "id": a.id,
            "shots": len(res["shots"]),
            "asl": res["rhythm"]["asl_s"],
            "asr": bool(asr.get("segments") is not None),
        }))
        return exit_code
    except AsrUnavailable as exc:
        print(f"ASR_MODEL_UNAVAILABLE: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # noqa: BLE001
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    finally:
        shutil.rmtree(work, ignore_errors=True)


# ---------------------------------------------------------------------------
# review-check command
# ---------------------------------------------------------------------------

COVERAGE_FIELDS = [
    ("frames_seen", re.compile(r"frames\s+seen|프레임\s*확인", re.I)),
    ("unseen_intervals", re.compile(r"unseen\s+intervals?|미확인\s*구간", re.I)),
    ("audio", re.compile(r"audio\s*:\s*not\s+listened\s*\(metrics\s+only\)|오디오\s*미청취", re.I)),
    ("transcript", re.compile(r"\btranscript\b|전사", re.I)),
]

MARKER_PATTERNS = [
    re.compile(r"(?P<X>[OPI])\s*;\s*\["),
    re.compile(r"\((?P<X>[OPI])\s*[,/·]"),
    re.compile(r"\((?P<X>[OPI])\)"),
    re.compile(r"\*\*(?P<X>[OPI])\*\*"),
    re.compile(r"—\s*(?P<X>[OPI])(?:\b|\s|$)"),
    re.compile(r"—\s*Confidence\s+(?P<X>[OPI])", re.I),
    re.compile(r"\(confidence\s+(?P<X>[OPI])\s*·", re.I),
    re.compile(r"\bConfidence\s+(?P<X>[OPI])\b", re.I),
    re.compile(r"\((?P<X>[OPI])\s*단독"),
]
TAG_MASK_RE = re.compile(r"\[(?:OBS|INF|CRE)[^\]]*\]")


def _mask_tags(text: str) -> str:
    # Keep the surrounding brackets so "(O; [OBS]" still matches, while hiding
    # the letters O/P/I that belong to tag tokens rather than confidence markers.
    def repl(m: re.Match) -> str:
        tok = m.group(0)
        return "[" + " " * max(0, len(tok) - 2) + "]"

    return TAG_MASK_RE.sub(repl, text)


def _extract_rule_markers(rule_text: str) -> list[tuple[int, str]]:
    masked = _mask_tags(rule_text)
    markers: dict[int, str] = {}
    for pat in MARKER_PATTERNS:
        for m in pat.finditer(masked):
            markers[m.start("X")] = m.group("X")
    return sorted(markers.items())


def _section(text: str, num: int) -> str | None:
    nxt = num + 1
    pat = re.compile(
        rf"^##\s*{num}\..*?(?=^##\s*{nxt}\.|\Z)", re.M | re.S
    )
    m = pat.search(text)
    return m.group(0) if m else None


def validate_review_text(text: str) -> list[tuple[str, str]]:
    """Return list of (code, message) violations for one review document."""
    v: list[tuple[str, str]] = []
    for field, rx in COVERAGE_FIELDS:
        if not rx.search(text):
            v.append(("COVERAGE_HEADER", f"missing coverage field: {field}"))
    has36 = re.search(r"(?<!\d)36(?!\d)", text) is not None
    split_1026 = (
        re.search(r"(?<!\d)10\s*(?:프레임|frames?|장|컷)", text, re.I) is not None
        and re.search(r"(?<!\d)26\s*(?:프레임|frames?|장|컷)", text, re.I) is not None
    ) or re.search(r"(?<!\d)10\s*\+\s*26(?!\d)", text) is not None
    if not (has36 and split_1026):
        v.append(("FRAME_SPLIT", "review must state 36 frames as 10+26"))
    for tag in ("[OBS]", "[INF]", "[CRE]"):
        if tag not in text:
            v.append(("TAGS", f"missing tag {tag}"))

    sec10 = _section(text, 10)
    if sec10 is None:
        v.append(("RULES_SECTION", "missing section 10 transferable rules"))
    else:
        rules = re.findall(r"^\s*(\d+)\.\s+(.+)$", sec10, re.M)
        if not (1 <= len(rules) <= 12):
            v.append(("RULES_COUNT", f"expected 1-12 transfer rules, found {len(rules)}"))
        for num, line in rules:
            markers = _extract_rule_markers(line)
            if len(markers) != 1:
                v.append((
                    "RULE_CONFIDENCE",
                    f"rule {num} must have exactly 1 O/P/I marker, found {len(markers)}",
                ))

    sec11 = _section(text, 11)
    if sec11 is None:
        v.append(("SECTION11", "missing section 11 baseline notes"))
    else:
        baseline_checks = [
            ("ASL 2.70s", r"2\.70"),
            ("<2.5s 0.500", r"0\.500"),
            ("cuts/min 22.24", r"22\.24"),
            ("cu_share 0.841", r"cu_share[^\n]{0,120}0\.841|0\.841[^\n]{0,120}cu_share"),
        ]
        for label, rx in baseline_checks:
            if not re.search(rx, sec11, re.I):
                v.append(("BASELINE", f"section 11 missing 6-episode median baseline value: {label}"))
        ep02_cited = re.search(
            r"ASL\s*[~≈]?\s*3\.6|3\.6s|22\s*(?:샷|shots?)\s*/\s*80", sec11, re.I
        )
        if ep02_cited:
            banner = re.search(
                r"정정|정본\s*기준선|비교\s*기준이\s*아니|correction\s+banner", sec11, re.I
            )
            if not banner:
                v.append((
                    "EP02_BASELINE",
                    "EP02 single-episode baseline cited without correction banner",
                ))
    return v


def _parse_expect(raw: str) -> dict[str, int]:
    out: dict[str, int] = {}
    if not raw:
        return out
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        k, sep, val = part.partition("=")
        if not sep or not k.strip():
            raise InputError(f"invalid --expect entry: {part}")
        try:
            out[k.strip()] = int(val.strip())
        except ValueError as exc:
            raise InputError(f"invalid --expect count for {k.strip()}: {val}") from exc
    return out


def _validate_reverse36_manifest(mid: str, data: dict, sheets_dir: Path) -> list[tuple[str, str]]:
    v: list[tuple[str, str]] = []
    if data.get("schema") != "reverse-sheet-manifest-v1":
        v.append(("SHEET_SCHEMA", f"unexpected schema {data.get('schema')!r}"))
    if data.get("frame_count") != 36:
        v.append(("SHEET_FRAME_COUNT", f"frame_count must be 36, got {data.get('frame_count')}"))
    ts = data.get("timestamps_s")
    if not isinstance(ts, list) or len(ts) != 36:
        v.append(("SHEET_TIMESTAMPS", f"timestamps_s must have 36 entries, got {len(ts) if isinstance(ts, list) else None}"))
    else:
        hook_expected = [round(i * 0.5, 2) for i in range(10)]
        hook_ok = len(ts) >= 10 and all(
            abs(float(ts[i]) - hook_expected[i]) <= 1e-6 for i in range(10)
        )
        if not hook_ok:
            v.append(("SHEET_TIMESTAMPS", "hook timestamps must be 0.0..4.5 in 0.5s steps"))
        rem = ts[10:]
        dur = float(data.get("duration_s") or 0)
        try:
            rem_vals = [float(x) for x in rem]
        except (TypeError, ValueError):
            rem_vals = []
            v.append(("SHEET_TIMESTAMPS", "remainder timestamps must be numeric"))
        if rem_vals:
            if not all(b > a for a, b in zip(rem_vals, rem_vals[1:])):
                v.append(("SHEET_TIMESTAMPS", "timestamps_s must be strictly increasing"))
            if len(set(ts)) != len(ts):
                v.append(("SHEET_TIMESTAMPS", "timestamps_s contains duplicates"))
            if abs(rem_vals[0] - 5.0) > 0.02:
                v.append(("SHEET_TIMESTAMPS", f"remainder must start at 5.0s, got {rem_vals[0]}"))
            if dur > 0 and rem_vals[-1] > dur - 0.2 + 0.06:
                v.append(("SHEET_TIMESTAMPS", "remainder exceeds duration-0.2"))
            if len(rem_vals) >= 2:
                diffs = [b - a for a, b in zip(rem_vals, rem_vals[1:])]
                if max(diffs) - min(diffs) > 0.06:
                    v.append(("SHEET_TIMESTAMPS", "remainder timestamps are not evenly spaced"))
    algo = str(data.get("algorithm") or "")
    if not algo.startswith("reverse36-v1"):
        v.append(("SHEET_ALGORITHM", "algorithm must start with reverse36-v1"))
    src = data.get("source_analysis")
    if not isinstance(src, str) or not src.strip():
        v.append(("SHEET_SOURCE_ANALYSIS", "missing source_analysis"))
    else:
        candidates = [
            (sheets_dir.parent / src),
            Path(src),
        ]
        if not any(p.is_file() for p in candidates):
            v.append(("SHEET_SOURCE_ANALYSIS", f"source_analysis not found: {src}"))
    if not data.get("id"):
        v.append(("SHEET_ID", "missing id"))
    elif data.get("id") != mid:
        v.append(("SHEET_ID", f"id mismatch: {data.get('id')} != {mid}"))
    return v


def cmd_review_check(a) -> int:
    try:
        expected = _parse_expect(a.expect)
        analysis_dir = Path(a.analysis_dir).expanduser().resolve()
        reviews_dir = Path(a.reviews_dir).expanduser().resolve()
        if not analysis_dir.is_dir():
            raise InputError(f"analysis dir not found: {analysis_dir}")
        if not reviews_dir.is_dir():
            raise InputError(f"reviews dir not found: {reviews_dir}")
        sheets_dir = (
            Path(a.sheets_dir).expanduser().resolve()
            if a.sheets_dir else (reviews_dir.parent / "sheets").resolve()
        )

        violations: list[dict] = []

        def add(file: str, code: str, message: str):
            violations.append({"file": file, "code": code, "message": message})

        # Analyses: recursive, resolved path dedupe (symlink subdirs)
        analyses: list[dict] = []
        seen_analysis_paths: set[str] = set()
        for f in sorted(analysis_dir.rglob("*.json")):
            key = str(f.resolve())
            if key in seen_analysis_paths:
                continue
            seen_analysis_paths.add(key)
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
            except Exception as exc:  # noqa: BLE001
                raise InputError(f"invalid analysis JSON {f}: {exc}") from exc
            if data.get("schema") != SCHEMA:
                continue
            analyses.append(data)
        found: dict[str, int] = {k: 0 for k in expected}
        analysis_ids: set[str] = set()
        for d in analyses:
            label = d.get("label")
            found[label] = found.get(label, 0) + 1
            if d.get("id"):
                analysis_ids.add(str(d["id"]))
        for label, count in expected.items():
            if found.get(label, 0) != count:
                add(
                    str(analysis_dir),
                    "COVERAGE_MISMATCH",
                    f"expected {label}={count}, found {found.get(label, 0)}",
                )

        # Reviews: resolved dedupe
        review_files: dict[str, Path] = {}
        seen_review_paths: set[str] = set()
        for f in sorted(reviews_dir.rglob("*.md")):
            key = str(f.resolve())
            if key in seen_review_paths:
                continue
            seen_review_paths.add(key)
            review_files[f.stem] = f

        for aid in sorted(analysis_ids):
            if aid not in review_files:
                add(f"reviews/{aid}.md", "REVIEW_MISSING", "missing review for analysis id")
        for stem, f in sorted(review_files.items()):
            if aid_missing := (stem not in analysis_ids):
                add(f.name, "REVIEW_UNKNOWN", "review id has no matching analysis")
            try:
                text = f.read_text(encoding="utf-8")
            except Exception as exc:  # noqa: BLE001
                add(f.name, "REVIEW_READ_ERROR", f"{type(exc).__name__}: {exc}")
                continue
            for code, msg in validate_review_text(text):
                add(f.name, code, msg)

        # Sheets manifests: resolved dedupe
        sheets_count = 0
        manifest_paths: dict[str, Path] = {}
        if sheets_dir.is_dir():
            seen_sheet_paths: set[str] = set()
            for f in sorted(sheets_dir.rglob("*.json")):
                key = str(f.resolve())
                if key in seen_sheet_paths:
                    continue
                seen_sheet_paths.add(key)
                try:
                    data = json.loads(f.read_text(encoding="utf-8"))
                except Exception as exc:  # noqa: BLE001
                    add(f"sheets/{f.name}", "SHEET_INVALID_JSON", f"{type(exc).__name__}: {exc}")
                    continue
                if data.get("schema") != "reverse-sheet-manifest-v1":
                    continue
                sheets_count += 1
                manifest_paths[f.stem] = f
        elif any(v > 0 for v in expected.values()):
            add(str(sheets_dir), "SHEETS_DIR_MISSING", "sheets directory not found")

        if sheets_dir.is_dir():
            for aid in sorted(analysis_ids):
                jpg = sheets_dir / f"{aid}.jpg"
                jpath = sheets_dir / f"{aid}.json"
                if not jpg.is_file():
                    add(f"sheets/{aid}.jpg", "SHEET_MISSING", "missing contact sheet image")
                if not jpath.is_file():
                    add(f"sheets/{aid}.json", "SHEET_MISSING", "missing contact sheet manifest")
                    continue
                try:
                    data = json.loads(jpath.read_text(encoding="utf-8"))
                except Exception as exc:  # noqa: BLE001
                    add(f"sheets/{aid}.json", "SHEET_INVALID_JSON", f"{type(exc).__name__}: {exc}")
                    continue
                if data.get("schema") != "reverse-sheet-manifest-v1":
                    # Still validate using the id-specific path.
                    pass
                for code, msg in _validate_reverse36_manifest(aid, data, sheets_dir):
                    add(f"sheets/{aid}.json", code, msg)

        ok = len(violations) == 0
        result = {
            "ok": ok,
            "expected": expected,
            "found": found,
            "analysis_count": len(analyses),
            "sheets_count": sheets_count,
            "violations": violations,
        }
        if a.json:
            print(json.dumps(result, ensure_ascii=False, indent=1))
        else:
            print(
                f"review-check: ok={ok} analyses={len(analyses)} sheets={sheets_count} "
                f"violations={len(violations)}"
            )
            for v in violations[:50]:
                print(f"- {v['file']} [{v['code']}] {v['message']}")
        return 0 if ok else 1
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # noqa: BLE001
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="DES-65 frame-level reverse-analysis and L3 review checker."
    )
    sub = ap.add_subparsers(dest="cmd", required=True)

    pa = sub.add_parser("analyze", help="Measure a video (L1/L2 + optional ASR/sheet).")
    pa.add_argument("video", help="Input video file")
    pa.add_argument("--id", required=True, help="Analysis id")
    pa.add_argument("--label", choices=["corpus", "own"], default="corpus")
    pa.add_argument("--out", required=True, help="Output analysis JSON path")
    pa.add_argument("--summary-md", help="Optional markdown summary path")
    pa.add_argument("--sheet-out", help="Optional reverse36 JPEG contact sheet path")
    pa.add_argument("--require-sheet", action="store_true",
                    help="Exit 2 if contact sheet generation fails")
    pa.add_argument("--asr-model", choices=["none", "tiny.en", "base.en"], default="none")
    pa.add_argument("--face-model", help="Optional YuNet ONNX model path override")
    pa.add_argument("--tmp-dir", help="Temp root (defaults to TMPDIR then system temp)")
    pa.add_argument("--source-url", help="Original URL the reference came from (intake record)")
    pa.add_argument("--rights-note", help="Owner/license/consent note; default records unverified honestly")
    pa.set_defaults(func=cmd_analyze)

    pr = sub.add_parser("review-check", help="Validate L3 reviews, coverage and sheet manifests.")
    pr.add_argument("--analysis-dir", required=True)
    pr.add_argument("--reviews-dir", required=True)
    pr.add_argument("--sheets-dir")
    pr.add_argument("--expect", default="corpus=20,own=6")
    pr.add_argument("--json", action="store_true")
    pr.set_defaults(func=cmd_review_check)
    return ap


def main(argv: list[str] | None = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
