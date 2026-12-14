#!/usr/bin/env python3
"""Measure the second-level structure of short-form videos (DES-62 data collection). Read-only on the media.

Per video: duration/fps/size, shot cuts (ffmpeg scene score), cuts per time window, audio silences and pauses
(ffmpeg silencedetect), integrated loudness (ebur128), caption band position (heuristic, see `caption_band`),
dominant hue clusters, first/last frame similarity (loop proxy) and a frontal-face check in the first 2 s.
Every metric that cannot be measured is null with a reason; nothing is guessed. Thresholds are the stated defaults.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

SCENE = 0.25
SILENCE_DB, SILENCE_MIN = -35, 0.25
WINDOWS = ((0, 3), (3, 10), (10, 20), (20, 30), (30, 10_000))


def _run(cmd, timeout=180):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def probe(path: Path) -> dict:
    r = _run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,r_frame_rate:format=duration", "-of", "json", str(path)])
    d = json.loads(r.stdout)
    v = next((s for s in d["streams"] if s["codec_type"] == "video"), None)
    num, _, den = (v.get("r_frame_rate") or "0/1").partition("/")
    return {"duration": float(d["format"]["duration"]), "width": v["width"], "height": v["height"],
            "fps": round(int(num) / int(den or 1), 2) if v else None, "has_audio": any(s["codec_type"] == "audio" for s in d["streams"])}


def cuts(path: Path, scene: float = SCENE) -> list[float]:
    r = _run(["ffmpeg", "-v", "info", "-i", str(path), "-vf", f"select='gt(scene,{scene})',showinfo", "-an", "-f", "null", "-"])
    return [round(float(m), 3) for m in re.findall(r"pts_time:([0-9.]+)", r.stderr)]


def silences(path: Path, duration: float) -> dict | None:
    r = _run(["ffmpeg", "-v", "info", "-i", str(path), "-af", f"silencedetect=noise={SILENCE_DB}dB:d={SILENCE_MIN}", "-vn", "-f", "null", "-"])
    starts = [float(x) for x in re.findall(r"silence_start: ([0-9.\-]+)", r.stderr)]
    ends = [(float(a), float(b)) for a, b in re.findall(r"silence_end: ([0-9.\-]+) \| silence_duration: ([0-9.]+)", r.stderr)]
    segs = []
    for i, s in enumerate(starts):
        if i < len(ends):
            segs.append((max(0.0, s), ends[i][0]))
        else:
            segs.append((max(0.0, s), duration))
    return {"segments": [[round(a, 3), round(b, 3)] for a, b in segs]}


def loudness(path: Path) -> float | None:
    r = _run(["ffmpeg", "-v", "info", "-i", str(path), "-af", "ebur128", "-vn", "-f", "null", "-"])
    m = re.findall(r"I:\s+(-?[0-9.]+) LUFS", r.stderr)
    return float(m[-1]) if m else None


def frames(path: Path, duration: float, step: float = 0.5, width: int = 360):
    cap = cv2.VideoCapture(str(path))
    out, t = [], 0.0
    while t < duration - 0.05:
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
        ok, f = cap.read()
        if not ok:
            break
        h = int(f.shape[0] * width / f.shape[1])
        out.append((t, cv2.resize(f, (width, h))))
        t += step
    cap.release()
    return out


def caption_band(fr):
    """Heuristic: wide, short, high-edge-density boxes of near-white/yellow-ish pixels. Returns median band center (0..1 of height)
    and the fraction of sampled frames in which a band was found. Validated only by eye on contact sheets (see report)."""
    centers = []
    for _, f in fr:
        hsv = cv2.cvtColor(f, cv2.COLOR_BGR2HSV)
        white = ((hsv[..., 2] > 215) & (hsv[..., 1] < 70)).astype(np.uint8)
        yellow = ((hsv[..., 0] > 18) & (hsv[..., 0] < 35) & (hsv[..., 1] > 120) & (hsv[..., 2] > 180)).astype(np.uint8)
        m = np.clip(white + yellow, 0, 1)
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (15, 3)))
        cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        h, w = m.shape
        best = None
        for c in cnts:
            x, y, cw, ch = cv2.boundingRect(c)
            if cw > 0.22 * w and 0.015 * h < ch < 0.12 * h and cw / ch > 3.0:
                dens = m[y:y + ch, x:x + cw].mean()
                edge = cv2.Canny(cv2.cvtColor(f[y:y + ch, x:x + cw], cv2.COLOR_BGR2GRAY), 80, 160).mean() / 255
                if 0.12 < dens < 0.7 and edge > 0.05 and (best is None or edge > best[0]):
                    best = (edge, (y + ch / 2) / h)
        if best:
            centers.append(best[1])
    if not fr:
        return None, 0.0
    frac = len(centers) / len(fr)
    return (round(float(np.median(centers)), 3) if centers else None), round(frac, 3)


def hue_clusters(fr):
    acc = np.zeros(18)
    gray = 0
    total = 0
    for _, f in fr:
        hsv = cv2.cvtColor(f, cv2.COLOR_BGR2HSV)
        s, v = hsv[..., 1] / 255.0, hsv[..., 2] / 255.0
        mask = (s > 0.2) & (v > 0.2)
        total += mask.size
        gray += int((~mask).sum())
        acc += np.bincount((hsv[..., 0][mask] // 10).astype(int).clip(0, 17), minlength=18)
    if acc.sum() == 0:
        return None
    share = acc / acc.sum()
    return {"hue_bins_over_12pct": int((share > 0.12).sum()), "top_hue_share": round(float(share.max()), 3),
            "desaturated_fraction": round(gray / total, 3)}


# Optional detector plugins: name -> callable(gray_frame) -> number of faces. Empty by default (OpenCV 5 ships no cascade),
# so the answer stays "unmeasured" until a tool is installed and registered with the user's approval.
FACE_DETECTORS: dict = {}


def face_early(fr):
    if FACE_DETECTORS:
        det = next(iter(FACE_DETECTORS.values()))
        early = [f for t, f in fr if t <= 2.0]
        return any(det(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)) for f in early) if early else None
    # OpenCV 5 dropped CascadeClassifier; without a detector the answer is "unmeasured", never a guess.
    if not hasattr(cv2, "CascadeClassifier") or not hasattr(cv2, "data"):
        return None
    cc = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    if cc.empty():
        return None
    early = [f for t, f in fr if t <= 2.0]
    return any(len(cc.detectMultiScale(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), 1.1, 5, minSize=(30, 30))) for f in early) if early else None


def loop_similarity(fr):
    if len(fr) < 2:
        return None
    a, b = fr[0][1], fr[-1][1]
    ha = cv2.calcHist([cv2.cvtColor(a, cv2.COLOR_BGR2HSV)], [0, 1], None, [18, 8], [0, 180, 0, 256])
    hb = cv2.calcHist([cv2.cvtColor(b, cv2.COLOR_BGR2HSV)], [0, 1], None, [18, 8], [0, 180, 0, 256])
    cv2.normalize(ha, ha)
    cv2.normalize(hb, hb)
    return round(float(cv2.compareHist(ha, hb, cv2.HISTCMP_CORREL)), 3)


def _ssim_gray(a: np.ndarray, b: np.ndarray) -> float:
    """Mean SSIM of two equally sized grayscale float images (11x11 Gaussian window, standard constants)."""
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    g = lambda x: cv2.GaussianBlur(x, (11, 11), 1.5)  # noqa: E731
    mu_a, mu_b = g(a), g(b)
    saa, sbb, sab = g(a * a) - mu_a ** 2, g(b * b) - mu_b ** 2, g(a * b) - mu_a * mu_b
    ssim = ((2 * mu_a * mu_b + c1) * (2 * sab + c2)) / ((mu_a ** 2 + mu_b ** 2 + c1) * (saa + sbb + c2))
    return float(ssim.mean())


def loop_similarity_v2(fr):
    """Loop proxy that replaces the weak histogram correlation: SSIM of the first and last sampled frames plus the correlation
    of their 4x4 luminance layout. Returns {"ssim", "layout_corr"} or None for fewer than two frames."""
    if len(fr) < 2:
        return None
    ga, gb = (cv2.cvtColor(fr[i][1], cv2.COLOR_BGR2GRAY).astype(np.float32) for i in (0, -1))
    if ga.shape != gb.shape:
        gb = cv2.resize(gb, (ga.shape[1], ga.shape[0]))
    la, lb = (cv2.resize(x, (4, 4), interpolation=cv2.INTER_AREA).ravel() for x in (ga, gb))
    corr = float(np.corrcoef(la, lb)[0, 1]) if la.std() > 0 and lb.std() > 0 else None
    return {"ssim": round(_ssim_gray(ga, gb), 3), "layout_corr": None if corr is None else round(corr, 3)}


def window_counts(cut_times):
    return {f"{a}-{b if b < 1000 else 'end'}": sum(1 for c in cut_times if a <= c < b) for a, b in WINDOWS}


def measure(path: Path, scene: float = SCENE) -> dict:
    p = probe(path)
    d = p["duration"]
    ct = cuts(path, scene)
    all_t = [0.0, *ct, d]
    shot_len = [b - a for a, b in zip(all_t, all_t[1:])]
    sil = silences(path, d) if p["has_audio"] else None
    fr = frames(path, d)
    cb, cfrac = caption_band(fr)
    out = {"file": path.name, **p, "cuts": ct, "n_shots": len(shot_len),
           "first_cut_s": ct[0] if ct else None, "asl_s": round(sum(shot_len) / len(shot_len), 3),
           "cuts_by_window": window_counts(ct), "loudness_lufs": loudness(path) if p["has_audio"] else None,
           "caption_center_y": cb, "caption_frame_fraction": cfrac, "palette": hue_clusters(fr),
           "face_in_first_2s": face_early(fr), "first_last_hist_corr": loop_similarity(fr),
           "loop_v2": loop_similarity_v2(fr), "scene_threshold": scene}
    if sil:
        segs = sil["segments"]
        voiced_start = 0.0
        if segs and segs[0][0] <= 0.05:
            voiced_start = segs[0][1]
        gaps = [b - a for a, b in segs if a > 0.05 and b < d - 0.05]
        out["audio"] = {"first_sound_s": round(voiced_start, 3), "silence_segments": len(segs),
                        "internal_pauses_s": [round(g, 2) for g in gaps],
                        "tail_silence_s": round(max(0.0, d - segs[-1][0]), 3) if segs and segs[-1][1] >= d - 0.05 else 0.0}
    else:
        out["audio"] = None
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("videos", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--scene", type=float, default=SCENE, help="ffmpeg scene-change threshold (lower finds low-contrast cuts)")
    a = ap.parse_args(argv)
    rows = []
    for v in a.videos:
        try:
            rows.append(measure(v, a.scene))
        except Exception as exc:  # noqa: BLE001 - one broken file must not stop the batch; the failure is recorded
            rows.append({"file": v.name, "error": f"{type(exc).__name__}: {exc}"})
        print(rows[-1].get("file"), "ok" if "error" not in rows[-1] else rows[-1]["error"], file=sys.stderr)
    a.out.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
