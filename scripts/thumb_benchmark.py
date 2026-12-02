#!/usr/bin/env python3
"""YouTube thumbnail corpus collector, contact-sheet generator, card validator, and 168x94 mobile QA tool.

Implements DES-29 (`video-preproduction-skills/docs/design/29-thumbnail-corpus-and-archetype-contract.md`).
Subcommands:
  collect        : Run `flucto search` queries, parse `videos` key, filter & rank, download Top-K thumbs.
  sheet          : Build a labeled contact sheet (e.g. Top-12) for visual archetype extraction.
  qa             : Build a 1-image QA sheet (timestamp / safe-zone overlay + 320x180 + 168x94 mobile shrink + overlap).
  validate-cards : Validate `video-preproduction-skills/thumbnail-cards/thumb.*.yaml` schema & slot diversity.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import statistics
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Any

import yaml
from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CARDS_DIR = REPO_ROOT / "video-preproduction-skills" / "thumbnail-cards"

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/nanum/NanumSquareNeo-cBd.ttf",
    "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]


def load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for p in FONT_CANDIDATES:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def format_views(v: int) -> str:
    if v >= 100_000_000:
        return f"{v / 100_000_000:.1f}억"
    if v >= 10_000:
        return f"{v / 10_000:.1f}만"
    return f"{v:,}"


def format_duration(sec: int) -> str:
    sec = max(0, int(sec))
    m, s = divmod(sec, 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def parse_flucto_videos(
    payloads: list[dict[str, Any]],
    *,
    min_duration: int = 180,
    max_duration: int | None = None,
    target: int = 100,
) -> list[dict[str, Any]]:
    """Extract, deduplicate, duration-filter, and sort `videos` from flucto search JSON payloads."""
    seen: dict[str, dict[str, Any]] = {}
    for payload in payloads:
        videos = payload.get("videos", [])
        if not isinstance(videos, list):
            continue
        for item in videos:
            vid = str(item.get("id") or "").strip()
            if not vid or vid in seen:
                continue
            dur = int(item.get("duration") or 0)
            if dur < min_duration:
                continue
            if max_duration is not None and dur > max_duration:
                continue
            seen[vid] = {
                "id": vid,
                "title": str(item.get("title") or "").strip(),
                "uploader": str(item.get("uploader") or "").strip(),
                "view_count": int(item.get("view_count") or 0),
                "duration": dur,
                "thumbnail": str(item.get("thumbnail") or "").strip(),
                "originalUrl": str(item.get("originalUrl") or f"https://www.youtube.com/watch?v={vid}").strip(),
            }
    ranked = sorted(seen.values(), key=lambda x: x["view_count"], reverse=True)
    return ranked[:target] if target > 0 else ranked


def summarize_corpus(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if not rows:
        return {"count": 0, "max_views": 0, "median_views": 0, "p75_views": 0, "median_duration_s": 0}
    views = sorted(int(r["view_count"]) for r in rows)
    durs = sorted(int(r["duration"]) for r in rows)
    p75_idx = min(len(views) - 1, int(math.floor(0.75 * len(views))))
    return {
        "count": len(rows),
        "max_views": views[-1],
        "median_views": int(statistics.median(views)),
        "p75_views": views[p75_idx],
        "median_duration_s": int(statistics.median(durs)),
    }


def cmd_collect(args: argparse.Namespace) -> int:
    out_dir = Path(args.out)
    thumbs_dir = out_dir / "thumbs"
    out_dir.mkdir(parents=True, exist_ok=True)
    thumbs_dir.mkdir(parents=True, exist_ok=True)

    payloads: list[dict[str, Any]] = []
    for q in args.query:
        cmd = [
            "flucto", "search", q,
            "--platform", "youtube",
            "--limit", str(args.limit_per_query),
            "--json",
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode != 0:
            print(f"[WARN] flucto query failed ({q!r}): {res.stderr.strip()}", file=sys.stderr)
            continue
        try:
            payloads.append(json.loads(res.stdout))
        except json.JSONDecodeError as e:
            print(f"[WARN] invalid JSON from flucto ({q!r}): {e}", file=sys.stderr)

    rows = parse_flucto_videos(
        payloads,
        min_duration=args.min_duration,
        max_duration=args.max_duration,
        target=args.target,
    )
    csv_path = out_dir / "benchmark.csv"
    fieldnames = ["rank", "id", "view_count", "duration", "uploader", "title", "thumbnail", "originalUrl"]
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for idx, r in enumerate(rows, 1):
            w.writerow({"rank": idx, **r})

    downloaded = 0
    for idx, r in enumerate(rows[: args.download_top], 1):
        url = r["thumbnail"]
        if not url:
            continue
        dest = thumbs_dir / f"{idx:03d}_{r['id']}.jpg"
        if not dest.exists():
            try:
                urllib.request.urlretrieve(url, dest)
                downloaded += 1
            except Exception as e:
                print(f"[WARN] download failed {r['id']}: {e}", file=sys.stderr)

    summary = {"queries": args.query, **summarize_corpus(rows), "downloaded_thumbs": downloaded}
    (out_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if rows else 1


def build_contact_sheet(
    rows: list[dict[str, Any]],
    thumbs_dir: Path,
    out_path: Path,
    *,
    start: int = 0,
    count: int = 12,
    cols: int = 4,
    tile_w: int = 480,
    tile_h: int = 270,
) -> Path:
    subset = rows[start : start + count]
    if not subset:
        raise ValueError("No rows available for contact sheet")
    header_h = 34
    pad = 12
    rows_n = math.ceil(len(subset) / cols)
    canvas_w = cols * tile_w + (cols + 1) * pad
    canvas_h = rows_n * (tile_h + header_h) + (rows_n + 1) * pad
    sheet = Image.new("RGB", (canvas_w, canvas_h), (14, 18, 28))
    draw = ImageDraw.Draw(sheet)
    font = load_font(17)

    for idx, item in enumerate(subset):
        rank = int(item.get("rank") or (start + idx + 1))
        vid = item["id"]
        r_idx, c_idx = divmod(idx, cols)
        x = pad + c_idx * (tile_w + pad)
        y = pad + r_idx * (tile_h + header_h + pad)

        label = f"#{rank} | {format_views(int(item['view_count']))} | {format_duration(int(item['duration']))} | {item['uploader'][:14]}"
        draw.rectangle([x, y, x + tile_w, y + header_h], fill=(24, 32, 48))
        draw.text((x + 8, y + 7), label, fill=(235, 242, 255), font=font)

        candidates = list(thumbs_dir.glob(f"*_{vid}.*")) + list(thumbs_dir.glob(f"{vid}.*"))
        if candidates:
            with Image.open(candidates[0]) as im:
                tile = im.convert("RGB").resize((tile_w, tile_h), Image.Resampling.LANCZOS)
            sheet.paste(tile, (x, y + header_h))
        else:
            draw.rectangle([x, y + header_h, x + tile_w, y + header_h + tile_h], fill=(35, 40, 52))
            draw.text((x + 20, y + header_h + tile_h // 2), f"MISSING: {vid}", fill=(248, 113, 113), font=font)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path, quality=92)
    return out_path


def cmd_sheet(args: argparse.Namespace) -> int:
    with Path(args.csv).open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    out = build_contact_sheet(
        rows,
        Path(args.thumbs_dir),
        Path(args.out),
        start=args.start,
        count=args.count,
        cols=args.cols,
        tile_w=args.tile_w,
        tile_h=args.tile_h,
    )
    print(json.dumps({"sheet": str(out), "count": min(args.count, max(0, len(rows) - args.start))}, ensure_ascii=False))
    return 0


def _tokenize_ko_en(text: str) -> set[str]:
    tokens = re.findall(r"[가-힣a-zA-Z0-9]+", text.lower())
    return {t for t in tokens if len(t) >= 2}


def compute_text_overlap(title: str, thumb_text: str) -> float:
    a = _tokenize_ko_en(title)
    b = _tokenize_ko_en(thumb_text)
    if not a or not b:
        return 0.0
    return round(len(a & b) / len(a | b), 3)


def evaluate_thumbnail_qa(
    image_path: Path,
    out_path: Path,
    *,
    timestamp: str = "08:37",
    aspect: str = "16:9",
    title: str = "",
    thumb_text: str = "",
) -> dict[str, Any]:
    size_bytes = image_path.stat().st_size
    under_2mb = size_bytes <= 2_097_152

    with Image.open(image_path) as raw:
        im = raw.convert("RGB")
        w, h = im.size

    expected_ratio = 16 / 9 if aspect == "16:9" else 9 / 16
    actual_ratio = w / max(1, h)
    aspect_ok = abs(actual_ratio - expected_ratio) <= 0.03

    overlap = compute_text_overlap(title, thumb_text) if (title and thumb_text) else None
    overlap_ok = True if overlap is None else (overlap < 0.50)

    # Render QA inspection board
    board_w, board_h = 1360, 760
    board = Image.new("RGB", (board_w, board_h), (12, 16, 24))
    draw = ImageDraw.Draw(board, "RGBA")
    f_head = load_font(22)
    f_body = load_font(17)
    f_badge = load_font(22)

    if aspect == "16:9":
        main_w, main_h = 880, 495
    else:
        main_w, main_h = 382, 680
    main_im = im.resize((main_w, main_h), Image.Resampling.LANCZOS)
    mx, my = 28, 60
    board.paste(main_im, (mx, my))

    draw.text((mx, 20), f"Thumbnail QA ({aspect}, {w}x{h}, {size_bytes/1024:.1f} KB)", fill=(240, 245, 255), font=f_head)

    if aspect == "16:9":
        # Simulate YouTube bottom-right timestamp badge (~15% x 18% danger area)
        bx2, by2 = mx + main_w - 16, my + main_h - 14
        bx1, by1 = bx2 - 96, by2 - 36
        draw.rounded_rectangle([bx1, by1, bx2, by2], radius=6, fill=(0, 0, 0, 220))
        draw.text((bx1 + 14, by1 + 5), timestamp, fill=(255, 255, 255, 255), font=f_badge)
    else:
        # 9:16 Safe Zone overlays (top 14%, bottom 25%, right 15%)
        draw.rectangle([mx, my, mx + main_w, my + int(main_h * 0.14)], fill=(239, 68, 68, 85))
        draw.rectangle([mx, my + int(main_h * 0.75), mx + main_w, my + main_h], fill=(239, 68, 68, 85))
        draw.rectangle([mx + int(main_w * 0.85), my, mx + main_w, my + main_h], fill=(239, 68, 68, 85))

    # Right column: Desktop 320x180 + Mobile 168x94 previews
    rx = mx + main_w + 36
    draw.text((rx, 60), "Desktop Feed Preview (320x180)", fill=(180, 198, 224), font=f_body)
    desk_w, desk_h = (320, 180) if aspect == "16:9" else (135, 240)
    board.paste(im.resize((desk_w, desk_h), Image.Resampling.LANCZOS), (rx, 92))

    mob_y = 92 + desk_h + 28
    draw.text((rx, mob_y), "Mobile Feed Shrink QA (168x94)", fill=(251, 191, 36), font=f_body)
    mob_w, mob_h = (168, 94) if aspect == "16:9" else (94, 168)
    board.paste(im.resize((mob_w, mob_h), Image.Resampling.LANCZOS), (rx, mob_y + 30))

    info_y = mob_y + 30 + mob_h + 28
    lines = [
        f"Resolution : {w}x{h} ({'PASS' if aspect_ok else 'FAIL aspect'})",
        f"File Size  : {size_bytes:,} B ({'PASS <=2MB' if under_2mb else 'FAIL >2MB'})",
        f"Text Overlap: {overlap if overlap is not None else 'N/A'} ({'PASS <0.50' if overlap_ok else 'FAIL >=0.50'})",
    ]
    for i, line in enumerate(lines):
        col = (134, 239, 172) if "PASS" in line or "N/A" in line else (248, 113, 113)
        draw.text((rx, info_y + i * 28), line, fill=col, font=f_body)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    board.save(out_path, quality=92)

    return {
        "image": str(image_path),
        "qa_sheet": str(out_path),
        "width": w,
        "height": h,
        "aspect": aspect,
        "aspect_ok": aspect_ok,
        "file_size_bytes": size_bytes,
        "under_2mb": under_2mb,
        "title_thumb_overlap": overlap,
        "overlap_ok": overlap_ok,
        "ok": bool(aspect_ok and under_2mb and overlap_ok),
    }


def cmd_qa(args: argparse.Namespace) -> int:
    res = evaluate_thumbnail_qa(
        Path(args.image),
        Path(args.out),
        timestamp=args.timestamp,
        aspect=args.aspect,
        title=args.title,
        thumb_text=args.thumb_text,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["ok"] else 1


def validate_thumbnail_cards(cards_dir: Path = DEFAULT_CARDS_DIR) -> dict[str, Any]:
    required = (
        "card_id", "genre_key", "aspect", "status", "confidence",
        "sample_size", "slots", "typography", "color_rules", "cliche_risks", "qa_checks",
    )
    errors: list[str] = []
    cards = sorted(cards_dir.glob("thumb.*.yaml"))
    if not cards:
        errors.append(f"No thumb.*.yaml files found in {cards_dir}")
    for path in cards:
        doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        for k in required:
            if k not in doc:
                errors.append(f"{path.name}: missing required field '{k}'")
        if doc.get("status") not in {"verified", "seed"}:
            errors.append(f"{path.name}: invalid status {doc.get('status')!r}")
        if doc.get("confidence") not in {"O", "I"}:
            errors.append(f"{path.name}: invalid confidence {doc.get('confidence')!r}")
        slots = doc.get("slots") or []
        if not isinstance(slots, list) or len(slots) < 2:
            errors.append(f"{path.name}: slots must have >= 2 layout variations (anti-clone rule)")
        qa = doc.get("qa_checks") or []
        if not isinstance(qa, list) or len(qa) < 1:
            errors.append(f"{path.name}: qa_checks must be non-empty")
    return {"cards_dir": str(cards_dir), "count": len(cards), "errors": errors, "ok": not errors}


def cmd_validate_cards(args: argparse.Namespace) -> int:
    res = validate_thumbnail_cards(Path(args.cards_dir))
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["ok"] else 1


def aspect_for_delivery(delivery_aspect: str | None) -> str | None:
    """Preproduction `delivery_aspect` (DES-18 §5.0) -> thumbnail QA aspect. A vertical Shorts delivery needs the 9:16 thumbnail spec."""
    if delivery_aspect is None:
        return None
    mapping = {"r9_16": "9:16", "r16_9": "16:9"}
    if delivery_aspect not in mapping:
        raise ValueError(f"unsupported delivery_aspect for thumbnails: {delivery_aspect}")
    return mapping[delivery_aspect]


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=((__doc__ or " ").splitlines() or [""])[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("collect", help="Collect YouTube thumbnails via flucto CLI")
    c.add_argument("--query", action="append", required=True)
    c.add_argument("--out", required=True)
    c.add_argument("--target", type=int, default=100)
    c.add_argument("--limit-per-query", type=int, default=25)
    c.add_argument("--min-duration", type=int, default=180)
    c.add_argument("--max-duration", type=int, default=None)
    c.add_argument("--download-top", type=int, default=24)

    s = sub.add_parser("sheet", help="Generate labeled contact sheet from benchmark CSV")
    s.add_argument("--csv", required=True)
    s.add_argument("--thumbs-dir", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--start", type=int, default=0)
    s.add_argument("--count", type=int, default=12)
    s.add_argument("--cols", type=int, default=4)
    s.add_argument("--tile-w", type=int, default=480)
    s.add_argument("--tile-h", type=int, default=270)

    q = sub.add_parser("qa", help="Generate 168x94 mobile QA & timestamp/overlap check sheet")
    q.add_argument("--image", required=True)
    q.add_argument("--out", required=True)
    q.add_argument("--timestamp", default="08:37")
    q.add_argument("--aspect", choices=("16:9", "9:16"), default=None, help="기본 16:9")
    q.add_argument("--delivery-aspect", choices=("r9_16", "r16_9"), default=None,
                   help="프리프로덕션 delivery_aspect(DES-18 §5.0). --aspect와 충돌하면 오류")
    q.add_argument("--title", default="")
    q.add_argument("--thumb-text", default="")

    v = sub.add_parser("validate-cards", help="Validate thumbnail-cards/thumb.*.yaml files")
    v.add_argument("--cards-dir", default=str(DEFAULT_CARDS_DIR))
    return ap


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.cmd == "qa":
        mapped = aspect_for_delivery(args.delivery_aspect)
        if mapped and args.aspect and args.aspect != mapped:
            parser.error(f"--delivery-aspect {args.delivery_aspect} (= {mapped}) conflicts with --aspect {args.aspect}")
        args.aspect = mapped or args.aspect or "16:9"
    if args.cmd == "collect":
        return cmd_collect(args)
    if args.cmd == "sheet":
        return cmd_sheet(args)
    if args.cmd == "qa":
        return cmd_qa(args)
    return cmd_validate_cards(args)


if __name__ == "__main__":
    sys.exit(main())
