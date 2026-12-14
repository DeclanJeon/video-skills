#!/usr/bin/env python3
"""Palette lock (main 2 + accent 1) and costume/background contrast (DES-62 §4.7).

  PA01  a generated frame set shows more dominant hues than the lock allows, or a dominant hue sits outside the locked hues
  CB01  costume and background colours are too close in lightness (design-stage warning from reference sheets)

Hues are degrees 0-360. A dominant hue is a 20-degree bin holding more than 12% of the saturated pixels (the same rule as
the corpus measurer, so pilot numbers and checks agree). All thresholds are starting values (confidence I), warnings only.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import cv2
import numpy as np

DOMINANT_SHARE = 0.12
MIN_DELTA_L = 20.0       # starting value (hypothesis): below this, costume and background lightness are too close


def validate_lock(lock: dict) -> list[str]:
    errs = []
    for k in ("main", "accent"):
        v = lock.get(k, [])
        if not isinstance(v, list) or any(not isinstance(h, (int, float)) or isinstance(h, bool) or not 0 <= h < 360 for h in v):
            errs.append(f"{k} must be a list of hues in [0, 360)")
    if len(lock.get("main", [])) not in (1, 2):
        errs.append("main must hold 1 or 2 hues")
    if len(lock.get("accent", [])) > 1:
        errs.append("accent holds at most 1 hue")
    t = lock.get("tolerance_deg", 20)
    if not isinstance(t, (int, float)) or isinstance(t, bool) or not 0 < t <= 90:
        errs.append("tolerance_deg must be in (0, 90]")
    return errs


def dominant_hues(frames: list[np.ndarray]) -> list[tuple[float, float]]:
    """[(hue_deg, share)] of the 20-degree bins above DOMINANT_SHARE over the saturated pixels of BGR frames."""
    acc = np.zeros(18)
    for f in frames:
        hsv = cv2.cvtColor(f, cv2.COLOR_BGR2HSV)
        mask = (hsv[..., 1] / 255.0 > 0.2) & (hsv[..., 2] / 255.0 > 0.2)
        acc += np.bincount((hsv[..., 0][mask] // 10).astype(int).clip(0, 17), minlength=18)
    if acc.sum() == 0:
        return []
    share = acc / acc.sum()
    return [(b * 20 + 10.0, float(share[b])) for b in range(18) if share[b] > DOMINANT_SHARE]


def _hue_dist(a: float, b: float) -> float:
    return abs((a - b + 180) % 360 - 180)


def check_frames(frames: list[np.ndarray], lock: dict) -> list[dict]:
    errs = validate_lock(lock)
    if errs:
        return [{"code": "PA01", "severity": "warning", "message": f"palette_lock invalid: {'; '.join(errs)}"}]
    hues = dominant_hues(frames)
    if not hues:
        return [{"code": "PA01", "severity": "info", "message": "no saturated pixels: palette unmeasured"}]
    allowed = list(lock["main"]) + list(lock.get("accent", []))
    tol = lock.get("tolerance_deg", 20)
    out = []
    if len(hues) > len(allowed):
        out.append({"code": "PA01", "severity": "warning", "message": f"{len(hues)} dominant hues but the lock allows {len(allowed)} (main {len(lock['main'])} + accent {len(lock.get('accent', []))})", "hues": hues})
    stray = [h for h, _ in hues if min(_hue_dist(h, a) for a in allowed) > tol + 10]      # +10: half a bin
    if stray:
        out.append({"code": "PA01", "severity": "warning", "message": f"dominant hue(s) {stray} lie outside the locked hues {allowed} (+/-{tol})"})
    return out


def _mean_lab(img: np.ndarray, region: tuple[float, float, float, float] | None = None) -> tuple[float, float, float]:
    if region:
        h, w = img.shape[:2]
        x0, y0, x1, y1 = region
        img = img[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)]
    lab = cv2.cvtColor(img.astype(np.float32) / 255.0, cv2.COLOR_BGR2Lab)
    m = lab.reshape(-1, 3).mean(axis=0)
    return float(m[0]), float(m[1]), float(m[2])


def delta_e00(l1, l2) -> float:
    """CIEDE2000 between two Lab triples (Sharma et al. formulation)."""
    L1, a1, b1 = l1
    L2, a2, b2 = l2
    C1, C2 = math.hypot(a1, b1), math.hypot(a2, b2)
    Cm = (C1 + C2) / 2
    G = 0.5 * (1 - math.sqrt(Cm ** 7 / (Cm ** 7 + 25 ** 7)))
    a1p, a2p = (1 + G) * a1, (1 + G) * a2
    C1p, C2p = math.hypot(a1p, b1), math.hypot(a2p, b2)
    h1p = math.degrees(math.atan2(b1, a1p)) % 360
    h2p = math.degrees(math.atan2(b2, a2p)) % 360
    dLp, dCp = L2 - L1, C2p - C1p
    dh = h2p - h1p
    dh = dh - 360 if dh > 180 else dh + 360 if dh < -180 else dh
    if C1p * C2p == 0:
        dh = 0
    dHp = 2 * math.sqrt(C1p * C2p) * math.sin(math.radians(dh / 2))
    Lpm, Cpm = (L1 + L2) / 2, (C1p + C2p) / 2
    if C1p * C2p == 0:
        hpm = h1p + h2p
    elif abs(h1p - h2p) <= 180:
        hpm = (h1p + h2p) / 2
    else:
        hpm = (h1p + h2p + 360) / 2 if h1p + h2p < 360 else (h1p + h2p - 360) / 2
    T = (1 - 0.17 * math.cos(math.radians(hpm - 30)) + 0.24 * math.cos(math.radians(2 * hpm)) + 0.32 * math.cos(math.radians(3 * hpm + 6))
         - 0.20 * math.cos(math.radians(4 * hpm - 63)))
    dTheta = 30 * math.exp(-(((hpm - 275) / 25) ** 2))
    Rc = 2 * math.sqrt(Cpm ** 7 / (Cpm ** 7 + 25 ** 7))
    Sl = 1 + 0.015 * (Lpm - 50) ** 2 / math.sqrt(20 + (Lpm - 50) ** 2)
    Sc, Sh = 1 + 0.045 * Cpm, 1 + 0.015 * Cpm * T
    Rt = -math.sin(math.radians(2 * dTheta)) * Rc
    return math.sqrt((dLp / Sl) ** 2 + (dCp / Sc) ** 2 + (dHp / Sh) ** 2 + Rt * (dCp / Sc) * (dHp / Sh))


def costume_background_contrast(costume: np.ndarray, background: np.ndarray, costume_region=None, background_region=None, min_delta_l: float = MIN_DELTA_L) -> dict:
    lc, lb = _mean_lab(costume, costume_region), _mean_lab(background, background_region)
    dl, de = abs(lc[0] - lb[0]), delta_e00(lc, lb)
    out = {"delta_l": round(dl, 2), "delta_e00": round(de, 2), "finding": None}
    if dl < min_delta_l:
        out["finding"] = {"code": "CB01", "severity": "warning", "message": f"costume and background differ by only {dl:.1f} L* (< {min_delta_l:g}): the figure may sink into the background (dE00 {de:.1f})"}
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("frames"); p.add_argument("--lock", type=Path, required=True); p.add_argument("images", nargs="+", type=Path)
    p = sub.add_parser("contrast"); p.add_argument("--costume", type=Path, required=True); p.add_argument("--background", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.cmd == "frames":
        res = check_frames([cv2.imread(str(i)) for i in a.images], json.loads(a.lock.read_text(encoding="utf-8")))
    else:
        res = costume_background_contrast(cv2.imread(str(a.costume)), cv2.imread(str(a.background)))
    print(json.dumps(res, ensure_ascii=False, indent=1, default=float))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
