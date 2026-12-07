#!/usr/bin/env python3
"""Headless browser screenshot harvester & smart article/UI cropper for SOD evidence cuts."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image


def find_browser_binary() -> str | None:
    """Locate an installed Chromium/Chrome binary for headless screenshots."""
    for name in ("google-chrome", "chromium", "chromium-browser", "google-chrome-stable"):
        found = shutil.which(name)
        if found:
            return found
    return None


def auto_crop_headline_region(
    full_png: str | Path,
    out_crop_png: str | Path,
    *,
    target_w: int = 1400,
    target_h: int = 780,
) -> tuple[int, int, int, int]:
    """Crop above-the-fold article/UI content and return a suggested `hl_box` [x0, y0, x1, y1]."""
    im = Image.open(full_png).convert("RGB")
    iw, ih = im.size
    arr = np.asarray(im, dtype=np.float32)

    # Detect non-uniform content rows to skip thin top cookie/nav strips if uniform
    row_std = arr.std(axis=(1, 2))
    active_rows = np.where(row_std > 6.0)[0]
    y_top = int(active_rows[0]) if len(active_rows) else 0
    # Keep top-of-article context, clamp so we don't crop too far down
    y0 = min(max(0, y_top), max(0, ih - target_h))
    y1 = min(ih, y0 + target_h)

    col_std = arr[y0:y1].std(axis=(0, 2))
    active_cols = np.where(col_std > 6.0)[0]
    if len(active_cols) and (active_cols[-1] - active_cols[0]) > 400:
        cx = int((active_cols[0] + active_cols[-1]) // 2)
        x0 = max(0, min(iw - target_w, cx - target_w // 2))
    else:
        x0 = max(0, (iw - target_w) // 2)
    x1 = min(iw, x0 + target_w)

    cropped = im.crop((x0, y0, x1, y1))
    cw, ch = cropped.size
    Path(out_crop_png).parent.mkdir(parents=True, exist_ok=True)
    cropped.save(out_crop_png)

    # Suggested headline highlight box in upper-middle third of cropped frame
    hl_box = (
        int(round(cw * 0.06)),
        int(round(ch * 0.14)),
        int(round(cw * 0.94)),
        int(round(ch * 0.34)),
    )
    return hl_box


def capture_webpage_screenshot(
    url: str,
    out_png: str | Path,
    *,
    width: int = 1440,
    height: int = 900,
    timeout_s: int = 25,
    wait_ms: int = 3500,
    browser_bin: str | None = None,
) -> dict[str, Any]:
    """Capture a headless Chrome/Chromium screenshot of `url` to `out_png`."""
    exe = browser_bin or find_browser_binary()
    if not exe:
        return {"ok": False, "url": url, "error": "no headless chrome/chromium binary found"}

    out_path = Path(out_png)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        exe,
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--disable-dev-shm-usage",
        "--hide-scrollbars",
        f"--window-size={width},{height}",
        f"--virtual-time-budget={wait_ms}",
        f"--screenshot={out_path}",
        url,
    ]
    t0 = time.time()
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_s)
    except subprocess.TimeoutExpired:
        return {"ok": False, "url": url, "error": f"timeout after {timeout_s}s"}

    if proc.returncode != 0 or not out_path.exists() or out_path.stat().st_size < 1024:
        return {
            "ok": False,
            "url": url,
            "error": f"browser rc={proc.returncode}: {(proc.stderr or '').strip()[:240]}",
        }

    im = Image.open(out_path).convert("RGB")
    std = float(np.asarray(im, dtype=np.float32).std())
    return {
        "ok": True,
        "url": url,
        "full_png": str(out_path),
        "size": list(im.size),
        "std_luma": round(std, 2),
        "elapsed_s": round(time.time() - t0, 2),
    }


def harvest_web_evidence(
    items: list[dict[str, Any]],
    out_dir: str | Path,
    *,
    width: int = 1440,
    height: int = 900,
    timeout_s: int = 25,
) -> list[dict[str, Any]]:
    """Batch-capture web pages/articles/UIs and generate auto-cropped evidence assets + manifest."""
    dest = Path(out_dir)
    dest.mkdir(parents=True, exist_ok=True)
    results: list[dict[str, Any]] = []

    for idx, item in enumerate(items):
        item_id = str(item.get("id") or f"web_{idx+1:02d}")
        url = str(item["url"])
        full_png = dest / f"{item_id}_full.png"
        crop_png = dest / f"{item_id}_crop.png"
        cap = capture_webpage_screenshot(url, full_png, width=width, height=height, timeout_s=timeout_s)
        entry: dict[str, Any] = {"id": item_id, "url": url, "label": item.get("label", ""), **cap}
        if cap.get("ok"):
            hl_box = auto_crop_headline_region(full_png, crop_png)
            entry["crop_png"] = str(crop_png)
            entry["hl_box"] = list(hl_box)
        results.append(entry)

    (dest / "web_evidence_manifest.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return results


def main() -> int:
    ap = argparse.ArgumentParser(description="Capture web/news/UI screenshots for SOD documentary cuts.")
    ap.add_argument("--out", required=True, help="Output directory (e.g., 06_sources/web_captures)")
    ap.add_argument("--url", action="append", default=[], help="id=https://... pair (repeatable)")
    ap.add_argument("--spec", default="", help="Optional JSON file list of {id, url, label}")
    args = ap.parse_args()

    items: list[dict[str, Any]] = []
    if args.spec:
        items.extend(json.loads(Path(args.spec).read_text(encoding="utf-8")))
    for pair in args.url:
        if "=" in pair:
            k, v = pair.split("=", 1)
            items.append({"id": k.strip(), "url": v.strip()})
        else:
            items.append({"id": f"web_{len(items)+1:02d}", "url": pair.strip()})

    res = harvest_web_evidence(items, args.out)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if all(r.get("ok") for r in res) else 1


if __name__ == "__main__":
    raise SystemExit(main())
