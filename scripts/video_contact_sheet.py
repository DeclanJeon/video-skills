#!/usr/bin/env python3
"""Evidence-first video contact sheet generator with frame index + PTS stamp (DES-63 §5.1).

Uses only core preflight dependencies (Python 3, ffmpeg, ffprobe, Pillow) — no paid external API.
Refuses to overwrite a non-empty output directory so existing evidence is never clobbered.

Usage:
  python3 scripts/video_contact_sheet.py <video_path> --out <new_empty_dir> [--fps 1.0] [--cols 4] [--rows 4]
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw


class ContactSheetError(RuntimeError):
    pass


def probe_video(video_path: Path) -> dict:
    if not shutil.which("ffprobe"):
        raise ContactSheetError("ffprobe not found on PATH")
    cmd = [
        "ffprobe", "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", str(video_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        raise ContactSheetError(f"ffprobe failed: {(res.stderr or res.stdout).strip()}")
    data = json.loads(res.stdout or "{}")
    streams = data.get("streams") or []
    vstream = next((s for s in streams if s.get("codec_type") == "video"), None)
    astream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if vstream is None:
        raise ContactSheetError("no video stream found")
    fmt = data.get("format") or {}
    dur_raw = fmt.get("duration") or vstream.get("duration") or "0"
    try:
        duration_s = float(dur_raw)
    except ValueError:
        duration_s = 0.0
    return {
        "duration_s": round(duration_s, 3),
        "width": int(vstream.get("width") or 0),
        "height": int(vstream.get("height") or 0),
        "r_frame_rate": vstream.get("r_frame_rate"),
        "has_audio": astream is not None,
    }


def generate_contact_sheets(
    video_path: Path,
    out_dir: Path,
    *,
    fps: float = 1.0,
    cols: int = 4,
    rows: int = 4,
    tile_width: int = 320,
) -> dict:
    video_path = Path(video_path).resolve()
    out_dir = Path(out_dir).resolve()
    if not video_path.is_file():
        raise ContactSheetError(f"video file not found: {video_path}")
    if out_dir.exists() and any(out_dir.iterdir()):
        raise ContactSheetError(f"output directory must be new or empty (refusing overwrite): {out_dir}")
    if fps <= 0:
        raise ContactSheetError("fps must be > 0")
    if cols < 1 or rows < 1:
        raise ContactSheetError("cols and rows must be >= 1")
    if not shutil.which("ffmpeg"):
        raise ContactSheetError("ffmpeg not found on PATH")

    meta = probe_video(video_path)
    frames_dir = out_dir / "frames"
    sheets_dir = out_dir / "sheets"
    frames_dir.mkdir(parents=True, exist_ok=True)
    sheets_dir.mkdir(parents=True, exist_ok=True)

    # Extract sampled frames with showinfo so presentation timestamps (pts_time) are recorded accurately
    extract_cmd = [
        "ffmpeg", "-v", "info", "-i", str(video_path),
        "-vf", f"fps={fps},showinfo",
        "-vsync", "0",
        str(frames_dir / "frame_%06d.png"),
    ]
    proc = subprocess.run(extract_cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise ContactSheetError(f"ffmpeg extract failed: {(proc.stderr or '')[-400:]}")

    pts_list: list[float] = []
    for line in (proc.stderr or "").splitlines():
        if "pts_time:" in line:
            after = line.split("pts_time:", 1)[1].strip()
            tok = after.split()[0]
            try:
                pts_list.append(float(tok))
            except ValueError:
                pass

    frame_files = sorted(frames_dir.glob("frame_*.png"))
    if not frame_files:
        raise ContactSheetError("no frames extracted from video")

    frames_records: list[dict] = []
    for idx, fpath in enumerate(frame_files, 1):
        pts = pts_list[idx - 1] if idx - 1 < len(pts_list) else round((idx - 1) / fps, 3)
        frames_records.append({
            "index": idx,
            "pts_s": round(pts, 3),
            "file": str(fpath.relative_to(out_dir)),
        })

    per_sheet = cols * rows
    sheet_count = math.ceil(len(frame_files) / per_sheet)
    sheet_files: list[str] = []

    sample_img = Image.open(frame_files[0])
    sw, sh = sample_img.size
    tile_h = max(60, int(round(tile_width * (sh / max(1, sw)))))
    label_h = 22
    cell_h = tile_h + label_h

    for s_idx in range(sheet_count):
        batch = frames_records[s_idx * per_sheet : (s_idx + 1) * per_sheet]
        canvas = Image.new("RGB", (cols * tile_width, rows * cell_h), (24, 24, 28))
        draw = ImageDraw.Draw(canvas)
        for slot, rec in enumerate(batch):
            r = slot // cols
            c = slot % cols
            x0 = c * tile_width
            y0 = r * cell_h
            img = Image.open(out_dir / rec["file"]).convert("RGB").resize((tile_width, tile_h))
            canvas.paste(img, (x0, y0))
            draw.rectangle([x0, y0 + tile_h, x0 + tile_width, y0 + cell_h], fill=(16, 16, 20))
            label = f"#{rec['index']:04d} @ {rec['pts_s']:06.2f}s"
            draw.text((x0 + 6, y0 + tile_h + 4), label, fill=(240, 240, 245))
        sheet_path = sheets_dir / f"sheet_{s_idx + 1:03d}.png"
        canvas.save(sheet_path)
        sheet_files.append(str(sheet_path.relative_to(out_dir)))

    manifest = {
        "schema": "video-contact-sheet/1",
        "contract": "DES-63",
        "source_video": str(video_path),
        "probe": meta,
        "sampling_fps": fps,
        "frame_count": len(frames_records),
        "sheets": sheet_files,
        "frames": frames_records,
        "coverage_note": "Extracted frames are visual evidence candidates only; mark uninspected ranges and unlistened audio as unknown.",
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Generate numbered PTS contact sheets and manifest.json for reference reverse analysis (DES-63).")
    ap.add_argument("video", type=Path, help="Input video file path")
    ap.add_argument("--out", type=Path, required=True, help="New or empty output directory")
    ap.add_argument("--fps", type=float, default=1.0, help="Sampling FPS (default: 1.0)")
    ap.add_argument("--cols", type=int, default=4, help="Columns per contact sheet")
    ap.add_argument("--rows", type=int, default=4, help="Rows per contact sheet")
    ap.add_argument("--tile-width", type=int, default=320, help="Tile width in pixels")
    ap.add_argument("--json", action="store_true", help="Print manifest summary JSON")
    args = ap.parse_args(argv)
    try:
        manifest = generate_contact_sheets(
            args.video, args.out, fps=args.fps, cols=args.cols, rows=args.rows, tile_width=args.tile_width
        )
    except ContactSheetError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps({k: v for k, v in manifest.items() if k != "frames"}, ensure_ascii=False, indent=2))
    else:
        print(f"OK: {manifest['frame_count']} frames -> {len(manifest['sheets'])} sheet(s) in {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
