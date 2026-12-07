#!/usr/bin/env python3
"""Pre-render source hygiene gate: validates clips/images and builds entry+mid contact sheets."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw


def _analyze_frame_warnings(im: Image.Image, tag: str) -> list[str]:
    arr = np.asarray(im.convert("RGB"), dtype=np.float32)
    mean_lum = float(arr.mean())
    warnings: list[str] = []
    if mean_lum >= 240.0:
        warnings.append(f"{tag}_bright_white_fade (lum={mean_lum:.1f})")
    elif mean_lum <= 10.0:
        warnings.append(f"{tag}_black_frame (lum={mean_lum:.1f})")
    # Chroma-key green dominance check (G > 180 and G - max(R,B) > 80 across >40% pixels)
    g_dom = (arr[:, :, 1] > 180.0) & ((arr[:, :, 1] - np.maximum(arr[:, :, 0], arr[:, :, 2])) > 80.0)
    if float(g_dom.mean()) > 0.40:
        warnings.append(f"{tag}_chroma_key_green ({float(g_dom.mean())*100:.0f}%)")
    return warnings


def audit_sources(
    sources_dir: str | Path,
    *,
    out_manifest: str | Path | None = None,
    entry_sec: float = 0.5,
    min_dim: int = 480,
) -> dict[str, Any]:
    """Inspect clips/*.mp4 and images/*, emit entry+mid preview sheets, and flag defects."""
    sdir = Path(sources_dir)
    clips_dir = sdir / "clips"
    imgs_dir = sdir / "images"

    clips_info: list[dict[str, Any]] = []
    imgs_info: list[dict[str, Any]] = []
    errors: list[str] = []
    warnings: list[str] = []

    clip_files = sorted(clips_dir.glob("*.mp4")) if clips_dir.exists() else []
    tw, th = 480, 270
    entry_sheet = Image.new("RGB", (tw * 2, max(1, len(clip_files)) * th), (12, 16, 20)) if clip_files else None
    edraw = ImageDraw.Draw(entry_sheet) if entry_sheet else None

    for idx, cp in enumerate(clip_files):
        if cp.stat().st_size == 0:
            errors.append(f"0-byte clip: {cp.name}")
            continue
        try:
            out = subprocess.check_output(
                [
                    "ffprobe", "-v", "error", "-select_streams", "v:0",
                    "-show_entries", "stream=width,height,r_frame_rate,duration",
                    "-of", "json", str(cp),
                ],
                stderr=subprocess.STDOUT,
            ).decode()
            st = json.loads(out)["streams"][0]
            w, h = int(st["width"]), int(st["height"])
            dur = float(st.get("duration") or 0.0)
        except Exception as exc:
            errors.append(f"Unreadable clip {cp.name}: {exc}")
            continue

        c_warns: list[str] = []
        if min(w, h) < min_dim:
            c_warns.append(f"low_res ({w}x{h} < {min_dim}px)")

        t_entry = min(entry_sec, max(0.0, dur * 0.1))
        t_mid = max(0.0, dur * 0.5)
        for col_idx, (ts, label) in enumerate([(t_entry, "entry"), (t_mid, "mid")]):
            tmp_jpg = sdir / f"._audit_{cp.stem}_{label}.jpg"
            try:
                subprocess.run(
                    ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{ts:.2f}", "-i", str(cp), "-vframes", "1", str(tmp_jpg)],
                    check=True,
                )
                im = Image.open(tmp_jpg).convert("RGB")
                c_warns.extend(_analyze_frame_warnings(im, label))
                if entry_sheet and edraw:
                    thumb = im.resize((tw, th), Image.Resampling.BILINEAR)
                    x, y = col_idx * tw, idx * th
                    entry_sheet.paste(thumb, (x, y))
                    edraw.rectangle([x + 4, y + 4, x + 290, y + 28], fill=(0, 0, 0))
                    edraw.text((x + 10, y + 8), f"{cp.name} [{label} {ts:.1f}s]", fill=(57, 255, 106))
            except Exception as exc:
                c_warns.append(f"{label}_extract_failed: {exc}")
            finally:
                if tmp_jpg.exists():
                    tmp_jpg.unlink()

        warnings.extend(f"{cp.name}: {w_msg}" for w_msg in c_warns)
        clips_info.append({
            "name": cp.name,
            "path": str(cp),
            "width": w,
            "height": h,
            "duration": round(dur, 2),
            "warnings": c_warns,
        })

    if entry_sheet:
        entry_sheet.save(sdir / "clips_entry_preview.jpg", quality=88)

    img_exts = ("*.png", "*.jpg", "*.jpeg", "*.webp")
    img_files = sorted(p for ext in img_exts for p in (imgs_dir.glob(ext) if imgs_dir.exists() else []))
    if img_files:
        cols = 3
        rows = (len(img_files) + cols - 1) // cols
        isheet = Image.new("RGB", (tw * cols, th * rows), (15, 18, 22))
        idraw = ImageDraw.Draw(isheet)
    else:
        isheet = idraw = None

    for idx, ip in enumerate(img_files):
        if ip.stat().st_size == 0:
            errors.append(f"0-byte image: {ip.name}")
            continue
        try:
            im = Image.open(ip).convert("RGB")
            iw, ih = im.size
        except Exception as exc:
            errors.append(f"Unreadable image {ip.name}: {exc}")
            continue

        i_warns: list[str] = []
        if min(iw, ih) < min_dim:
            i_warns.append(f"low_res ({iw}x{ih} < {min_dim}px)")
        warnings.extend(f"{ip.name}: {w_msg}" for w_msg in i_warns)
        imgs_info.append({
            "name": ip.name,
            "path": str(ip),
            "width": iw,
            "height": ih,
            "warnings": i_warns,
        })
        if isheet and idraw:
            thumb = im.copy()
            thumb.thumbnail((tw, th), Image.Resampling.BILINEAR)
            x, y = (idx % 3) * tw, (idx // 3) * th
            isheet.paste(thumb, (x + (tw - thumb.width) // 2, y + (th - thumb.height) // 2))
            idraw.rectangle([x + 4, y + 4, x + 280, y + 28], fill=(0, 0, 0))
            idraw.text((x + 10, y + 8), f"{ip.name} ({iw}x{ih})", fill=(57, 255, 106))

    if isheet:
        isheet.save(sdir / "images_preview.jpg", quality=88)

    manifest = {
        "ok": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "clips": clips_info,
        "images": imgs_info,
        "entry_preview": str(sdir / "clips_entry_preview.jpg") if entry_sheet else None,
        "images_preview": str(sdir / "images_preview.jpg") if isheet else None,
    }
    mpath = Path(out_manifest) if out_manifest else (sdir / "sources_manifest.json")
    mpath.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Audit video clips & archival images before render")
    ap.add_argument("sources_dir", help="Path to 06_sources directory")
    ap.add_argument("--entry-sec", type=float, default=0.5)
    ap.add_argument("--min-dim", type=int, default=480)
    args = ap.parse_args(argv)
    res = audit_sources(args.sources_dir, entry_sec=args.entry_sec, min_dim=args.min_dim)
    print(json.dumps({k: v for k, v in res.items() if k not in ("clips", "images")}, ensure_ascii=False, indent=2))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
