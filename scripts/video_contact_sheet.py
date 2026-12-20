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
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw


class ContactSheetError(RuntimeError):
    pass


REVERSE36_ALGORITHM = (
    "reverse36-v1: 0.0-4.5s 0.5s 10 frames + 26 evenly spaced "
    "5.0..duration-0.2; no 5.0 duplicate"
)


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



def reverse36_timestamps(duration_s: float, hook_dense: int = 10, total_frames: int = 36) -> list[float]:
    """Canonical reverse36 timestamps: 0.0-4.5s @0.5s (10) + 5.0..duration-0.2 evenly (26)."""
    times = [round(i * 0.5, 2) for i in range(hook_dense)]
    rest = max(0, total_frames - len(times))
    if rest:
        start = 5.0
        denom = max(1, rest - 1)
        for i in range(rest):
            times.append(round(start + i * (duration_s - start - 0.2) / denom, 2))
    return [t for t in times if t < duration_s - 0.05]


def generate_reverse36_sheet(
    video_path: Path,
    out_path: Path,
    *,
    sheet_id: str,
    label: str = "corpus",
    cols: int = 6,
    tile_width: int = 320,
    source_analysis: str | None = None,
    force: bool = False,
) -> dict:
    video_path = Path(video_path).resolve()
    out_arg = Path(out_path)
    out_path = out_arg.resolve() if out_arg.is_absolute() else (Path.cwd() / out_arg).resolve()
    if not video_path.is_file():
        raise ContactSheetError(f"video file not found: {video_path}")
    if out_path.exists() and not force:
        raise ContactSheetError(f"output already exists (use --force to overwrite): {out_path}")
    if not shutil.which("ffmpeg"):
        raise ContactSheetError("ffmpeg not found on PATH")
    if cols < 1:
        raise ContactSheetError("cols must be >= 1")
    meta = probe_video(video_path)
    duration = float(meta["duration_s"])
    times = reverse36_timestamps(duration)
    if len(times) != 36:
        raise ContactSheetError(
            f"reverse36 requires 36 timestamps (duration {duration}s too short); got {len(times)}"
        )
    w, h = meta["width"], meta["height"]
    tw = tile_width
    th = max(2, int(round(tw * h / max(1, w))))
    rows = int(math.ceil(len(times) / cols))
    from PIL import Image, ImageDraw
    sheet = Image.new("RGB", (tw * cols, th * rows), "black")
    draw = ImageDraw.Draw(sheet)
    work = Path(tempfile.mkdtemp(prefix="sheet_"))
    try:
        for i, t in enumerate(times):
            frame = work / f"{i:03d}.png"
            proc = subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.3f}",
                 "-i", str(video_path), "-frames:v", "1",
                 "-vf", f"scale={tw}:{th}", str(frame)],
                capture_output=True, text=True, check=False,
            )
            if proc.returncode != 0 or not frame.exists() or frame.stat().st_size == 0:
                detail = (proc.stderr or "").strip() or f"exit {proc.returncode}"
                raise ContactSheetError(f"ffmpeg failed extracting frame {i} at {t:.3f}s: {detail}")
            x0 = (i % cols) * tw
            y0 = (i // cols) * th
            sheet.paste(Image.open(frame).convert("RGB"), (x0, y0))
            draw.rectangle([x0, y0, x0 + 88, y0 + 16], fill="black")
            draw.text((x0 + 3, y0 + 2), f"{t:06.2f}s", fill="yellow")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path, quality=82)
    manifest = {
        "schema": "reverse-sheet-manifest-v1",
        "id": sheet_id,
        "label": label,
        "source_analysis": source_analysis or f"analysis/{sheet_id}.json",
        "image": str(out_arg),
        "duration_s": round(duration, 3),
        "frame_count": len(times),
        "timestamps_s": times,
        "hook_dense": {
            "count": min(10, len(times)),
            "interval_s": 0.5,
            "start_s": 0.0,
            "end_s": 4.5,
        },
        "remainder": {
            "count": max(0, len(times) - min(10, len(times))),
            "start_s": 5.0,
            "end_s": round(max(5.0, duration - 0.2), 2),
        },
        "grid": {"cols": cols, "rows": rows},
        "algorithm": REVERSE36_ALGORITHM,
    }
    manifest_path = out_path.with_suffix(".json")
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return manifest

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Generate numbered PTS contact sheets (DES-63) or reverse36 JPEG sheets (DES-65).")
    ap.add_argument("video", type=Path, help="Input video file path")
    ap.add_argument("--kind", choices=["pts", "reverse36"], default="pts",
                    help="Sheet kind: pts (directory + PNG + video-contact-sheet/1) or reverse36 (single JPEG + manifest)")
    ap.add_argument("--out", type=Path, required=True,
                    help="Output directory (pts) or JPEG path (reverse36)")
    ap.add_argument("--fps", type=float, default=1.0, help="Sampling FPS for pts (default: 1.0)")
    ap.add_argument("--cols", type=int, default=None,
                    help="Columns per contact sheet (pts default 4, reverse36 default 6)")
    ap.add_argument("--rows", type=int, default=4, help="Rows per sheet (pts only)")
    ap.add_argument("--tile-width", type=int, default=320, help="Tile width in pixels")
    ap.add_argument("--id", help="Analysis id (required for reverse36)")
    ap.add_argument("--label", choices=["corpus", "own"], default="corpus")
    ap.add_argument("--source-analysis", help="Relative source analysis JSON path for reverse36 manifest")
    ap.add_argument("--require-sheet", action="store_true",
                    help="Exit 2 instead of 1 when reverse36 sheet generation fails")
    ap.add_argument("--force", action="store_true",
                    help="Overwrite existing reverse36 output file")
    ap.add_argument("--json", action="store_true", help="Print manifest summary JSON")
    args = ap.parse_args(argv)
    if args.kind == "reverse36":
        if not args.id:
            print("error: --id is required for --kind reverse36", file=sys.stderr)
            return 2
        try:
            manifest = generate_reverse36_sheet(
                args.video, args.out, sheet_id=args.id, label=args.label,
                cols=args.cols if args.cols is not None else 6,
                tile_width=args.tile_width, source_analysis=args.source_analysis,
                force=args.force,
            )
        except ContactSheetError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2 if args.require_sheet else 1
        if args.json:
            print(json.dumps(manifest, ensure_ascii=False, indent=2))
        else:
            print(f"OK: reverse36 {manifest['frame_count']} frames -> {args.out}")
        return 0
    try:
        manifest = generate_contact_sheets(
            args.video, args.out, fps=args.fps,
            cols=args.cols if args.cols is not None else 4,
            rows=args.rows, tile_width=args.tile_width,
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
