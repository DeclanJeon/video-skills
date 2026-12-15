#!/usr/bin/env python3
"""First-frame / cover checks for short-form (DES-62 §4.13). The long-form thumbnail tool (`thumb_benchmark.py`) is separate.

  FF01  the first frame is nearly black or a fade-in (mean luminance below FF01_MIN_LUMA)
  FF02  caption/key boxes enter a verified platform UI zone, or a verified grid crop (shares the CZ geometry; unverified zones: info only)
  FF03  the cover frame has no face/subject: unmeasured without a registered detector (never a guess)
  FF04  the cover frame is not the cut that carries the hook's first visual (board / header decide, no image needed)
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
FF01_MIN_LUMA = 20.0          # starting value (hypothesis), 0-255 mean of the BT.601 luma
PROFILES = Path(__file__).resolve().parents[2] / "references" / "platform-delivery-profiles.yaml"
FACE_DETECTORS: dict = {}     # name -> callable(BGR frame) -> number of faces; empty until a tool is installed with approval


def load_profiles(path: Path = PROFILES) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def validate_profiles(cfg: dict) -> list[str]:
    errs = []
    for plat, fields in cfg["platforms"].items():
        for k, v in fields.items():
            for need in ("value", "source", "verified_at", "confidence", "status"):
                if need not in v:
                    errs.append(f"{plat}.{k}: missing {need}")
            if v.get("status") == "official_doc" and not (v.get("verified_at") and v.get("evidence_card")):
                errs.append(f"{plat}.{k}: official_doc needs verified_at and an evidence_card")
            if v.get("status") == "official_doc" and v.get("evidence_card"):
                import evidence_card_check  # noqa: PLC0415
                if not evidence_card_check.is_citable(v["evidence_card"]):
                    errs.append(f"{plat}.{k}: evidence card {v['evidence_card']} is missing or not citable (status must be read/cross_checked)")
            if v.get("status") == "unverified" and v.get("verified_at"):
                errs.append(f"{plat}.{k}: unverified value carries a verification date")
    return errs


def mean_luma(frame_bgr: np.ndarray) -> float:
    b, g, r = (frame_bgr[..., i].astype(np.float64) for i in range(3))
    return float((0.114 * b + 0.587 * g + 0.299 * r).mean())


def check_frame(frame_bgr: np.ndarray, platform: str = "youtube_shorts", boxes: list[tuple[float, float, float, float]] | None = None, cfg: dict | None = None) -> list[dict]:
    cfg = cfg or load_profiles()
    out: list[dict] = []
    luma = mean_luma(frame_bgr)
    if luma < FF01_MIN_LUMA:
        out.append({"code": "FF01", "severity": "warning", "message": f"the first frame is nearly black (mean luma {luma:.1f} < {FF01_MIN_LUMA:g}): it can be exposed as the cover"})
    if boxes:
        import caption_zone_check as cz  # noqa: PLC0415
        h, w = frame_bgr.shape[:2]
        for f in cz.check_boxes(boxes, (w, h), platform):
            out.append({**f, "code": "FF02", "message": f"cover: {f['message']}"})
        crop = (cfg["platforms"].get(platform) or {}).get("grid_crop", {})
        if crop.get("status") != "verified" or crop.get("value") is None:
            out.append({"code": "FF02", "severity": "info", "message": f"{platform} grid crop not confirmed (status {crop.get('status', 'absent')}): crop fit unmeasured"})
    if FACE_DETECTORS:
        det = next(iter(FACE_DETECTORS.values()))
        if not det(frame_bgr):
            out.append({"code": "FF03", "severity": "warning", "message": "no face/subject detected in the cover frame"})
    else:
        out.append({"code": "FF03", "severity": "info", "message": "no face detector registered: face/subject presence unmeasured"})
    return out


def cover_cut(rows: list[dict], cover: dict | None) -> str | None:
    """The board cut shown as the cover: the first cut for `first_frame`, the cut containing `t_s` for `picked_frame`."""
    if not rows:
        return None
    if not cover or cover.get("mode", "first_frame") == "first_frame":
        return rows[0]["cut"]
    t = float(cover.get("t_s", 0))
    for r in rows:
        if float(r["t_start"]) <= t < float(r["t_end"]):
            return r["cut"]
    return None


def check_hook_cut(rows: list[dict], cover: dict | None, hook_first_cut: str | None = None) -> list[dict]:
    """FF04: the cover must be the cut carrying the hook's first visual (default: the first cut)."""
    got, want = cover_cut(rows, cover), hook_first_cut or (rows[0]["cut"] if rows else None)
    if got is None:
        return [{"code": "FF04", "severity": "warning", "message": f"cover t_s {cover.get('t_s') if cover else None} is outside every cut"}]
    if got != want:
        return [{"code": "FF04", "severity": "warning", "message": f"the cover is {got} but the hook's first visual is {want}"}]
    return []


def validate_cover_frame(cover: dict) -> list[str]:
    errs = []
    if cover.get("mode") not in ("first_frame", "picked_frame"):
        errs.append("cover_frame.mode must be first_frame or picked_frame")
    if cover.get("mode") == "picked_frame" and not isinstance(cover.get("t_s"), (int, float)):
        errs.append("cover_frame.t_s (seconds) is required for picked_frame")
    if isinstance(cover.get("t_s"), (int, float)) and (isinstance(cover["t_s"], bool) or cover["t_s"] < 0):
        errs.append("cover_frame.t_s must be a non-negative number")
    return errs


def main(argv=None) -> int:
    import cv2  # noqa: PLC0415
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--frame", type=Path, required=True)
    ap.add_argument("--platform", default="youtube_shorts")
    ap.add_argument("--board", type=Path)
    ap.add_argument("--cover", type=Path, help="JSON {mode, t_s}")
    a = ap.parse_args(argv)
    img = cv2.imread(str(a.frame))
    if img is None:
        ap.error(f"cannot read {a.frame}")
    found = check_frame(img, a.platform)
    if a.board:
        with a.board.open(newline="", encoding="utf-8-sig") as f:
            rows = [r for r in csv.DictReader(f) if (r.get("cut") or "").strip()]
        found += check_hook_cut(rows, json.loads(a.cover.read_text(encoding="utf-8")) if a.cover else None)
    print("\n".join(f"{f['severity']} {f['code']} {f['message']}" for f in found) or "OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
