"""Style-identity regression verifier for R-BRANDED-SHORTS-EDIT (branded-shorts-edit.md §5)."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import refuse
from .forensics import extract_sample_frames, measure_frames_color, measure_loudness, probe_video_meta
from .schemas import validate_style_lock


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def verify_style(
    video_path: Path,
    style_lock_path: Path,
    out_dir: Path,
    *,
    expected_mode: str = "master",
) -> dict[str, Any]:
    video_path = Path(video_path)
    style_lock_path = Path(style_lock_path)
    out_dir = Path(out_dir)
    if not video_path.is_file():
        refuse(f"verify-style refused: video not found: {video_path}")
    if not style_lock_path.is_file():
        refuse(f"verify-style refused: style_lock.json not found: {style_lock_path}")

    style_lock = json.loads(style_lock_path.read_text(encoding="utf-8"))
    lock_errs = validate_style_lock(style_lock)
    regressions: list[dict[str, Any]] = []
    warnings: list[str] = []
    if lock_errs:
        regressions.append({"code": "invalid_style_lock", "detail": "; ".join(lock_errs)})

    meta = probe_video_meta(video_path)
    exp_w, exp_h = (540, 960) if expected_mode == "proxy" else (1080, 1920)
    if (meta["width"], meta["height"]) != (exp_w, exp_h):
        regressions.append({
            "code": "resolution_mismatch",
            "detail": f"expected {exp_w}x{exp_h} for mode={expected_mode}, got {meta['width']}x{meta['height']}",
        })

    qa_dir = out_dir / "qa"
    frames = extract_sample_frames(video_path, qa_dir / "verify_frames", num_samples=4)
    color = measure_frames_color(frames)

    if style_lock.get("gradient_vignette"):
        top_l = float(color["top_band_luma"])
        bot_l = float(color["bottom_band_luma"])
        ctr_l = float(color["center_band_luma"])
        if top_l > 140.0 or bot_l > 140.0:
            regressions.append({
                "code": "vignette_gradient_lost",
                "detail": f"top/bottom bands washed out (top={top_l}, bottom={bot_l}, center={ctr_l})",
            })
        elif top_l > ctr_l + 15.0 and bot_l > ctr_l + 15.0:
            regressions.append({
                "code": "vignette_inverted",
                "detail": f"edge bands brighter than center (top={top_l}, bottom={bot_l}, center={ctr_l})",
            })

    forbidden = set(style_lock.get("forbidden_styles") or [])
    if ("washed_white_background" in forbidden or "flat_bright" in forbidden) and float(color["mean_luma"]) > 200.0:
        regressions.append({
            "code": "forbidden_style_bright_regression",
            "detail": f"mean_luma={color['mean_luma']} violates forbidden_styles={sorted(forbidden)}",
        })

    edit_spec_path = style_lock_path.parent / "edit-spec.json"
    if edit_spec_path.is_file():
        spec = json.loads(edit_spec_path.read_text(encoding="utf-8"))
        if spec.get("style_lock_sha256") != style_lock.get("sha256"):
            regressions.append({
                "code": "style_lock_sha_drift",
                "detail": "edit-spec.json style_lock_sha256 does not match style_lock.json",
            })

    loudness = measure_loudness(video_path) if meta["has_audio"] else {"measured": False}
    if loudness.get("measured") and float(loudness["true_peak_dbfs"]) > -0.5:
        regressions.append({
            "code": "audio_peak_clipping",
            "detail": f"true_peak_dbfs={loudness['true_peak_dbfs']} > -0.5 dBFS",
        })

    report = {
        "version": 1,
        "checked_at": _now(),
        "ok": len(regressions) == 0,
        "expected_mode": expected_mode,
        "video": str(video_path),
        "style_lock_sha256": style_lock.get("sha256"),
        "regressions": regressions,
        "warnings": warnings,
        "metrics": {"meta": meta, "color": color, "loudness": loudness},
    }
    qa_dir.mkdir(parents=True, exist_ok=True)
    report_path = qa_dir / "style-regression-report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report["report_path"] = str(report_path)
    return report
