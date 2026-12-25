#!/usr/bin/env python3
"""자막 PNG 폴백 렌더러 — libass 미지원 ffmpeg 환경 전용.

정상 libass 환경에서는 `build_ass.py`(ASS 경로)를 우선 사용한다.
이 스크립트는 동일한 `caption_design.profiles` 프로필·검증 규칙으로 투명 PNG와
단독 실행 가능한 ffmpeg 오버레이 명령(`filters.txt`, `ffmpeg-command.sh`)을 생성한다.

사용:
    python3 render_caption_pngs.py cues.json outdir --profile longform-ko-tech-scrim --mode vo
"""
from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Any, Literal

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parent / "assets"
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
if str(ASSETS) not in sys.path:
    sys.path.insert(0, str(ASSETS))

from build_ass import apply_size_override  # noqa: E402
from caption_design.profiles import (  # noqa: E402
    CaptionStyleProfile,
    extract_page_emphasis,
    list_profiles,
    load_profile,
    normalize_emphasis,
    validate_pages,
)

LINE_GAP = 1.22


def resolve_font_file(font_spec: str, weight: str = "Bold") -> str:
    """Resolve an explicit font file path or fontconfig family match; fail loudly if absent."""
    direct = Path(font_spec)
    if direct.is_file():
        return str(direct.resolve())
    query = font_spec if ":style=" in font_spec else f"{font_spec}:style={weight}"
    res = subprocess.run(["fc-match", "-f", "%{file}", query], capture_output=True, text=True, check=False)
    matched = res.stdout.strip()
    if matched and Path(matched).is_file():
        return matched
    raise FileNotFoundError(f"요청한 폰트를 찾을 수 없음: {font_spec} (fontconfig query: {query})")


def hex_rgba(h: str, alpha: int = 255) -> tuple[int, int, int, int]:
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), alpha)


def split_emphasis_segments(line: str, emphs: list[str]) -> list[tuple[str, bool]]:
    if not emphs:
        return [(line, False)]
    spans: list[tuple[int, int]] = []
    for token in emphs:
        start = 0
        while True:
            pos = line.find(token, start)
            if pos < 0:
                break
            end = pos + len(token)
            if not any(s < end and pos < e for s, e in spans):
                spans.append((pos, end))
                break
            start = pos + 1
    if not spans:
        return [(line, False)]
    spans.sort()
    segs: list[tuple[str, bool]] = []
    cursor = 0
    for s, e in spans:
        if s > cursor:
            segs.append((line[cursor:s], False))
        segs.append((line[s:e], True))
        cursor = e
    if cursor < len(line):
        segs.append((line[cursor:], False))
    return [seg for seg in segs if seg[0]]


def draw_page(page: dict[str, Any], out_png: Path, style: dict[str, Any], prof: CaptionStyleProfile, font_file: str) -> None:
    w, h = prof.canvas
    font_px = prof.font_px
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    font = ImageFont.truetype(font_file, font_px)

    variant = str(page.get("style_variant") or "default").strip().lower()
    base_fill_hex = style.get("fill", prof.palette.base)
    if variant in ("radio", "offscreen"):
        base_fill_hex = style.get("radio_color", "#FFD580")
    elif variant == "monologue":
        base_fill_hex = style.get("monologue_color", "#E6E6F2")
    fill = hex_rgba(base_fill_hex)
    accent = hex_rgba(style.get("accent", prof.palette.accent))
    outline = hex_rgba(style.get("outline", prof.palette.outline))
    backing_alpha = max(0, min(255, round(prof.backing_opacity * 255)))
    backing = hex_rgba(style.get("backing", prof.backing_color), backing_alpha)
    emphs, _ = extract_page_emphasis(page)

    lines = page["lines"]
    total_h = int(round(font_px * LINE_GAP * (len(lines) - 1))) + font_px
    top = int(round(h * prof.band_center_y)) - total_h // 2

    line_metrics = []
    max_line_w = 0.0
    for idx, ln in enumerate(lines):
        line_font = font
        line_fill = fill
        if prof.name == "shorts-ko-clean-bilingual" and len(lines) == 2 and idx == 1:
            sec_px = max(24, int(round(font_px * 0.79)))
            line_font = ImageFont.truetype(font_file, sec_px)
            line_fill = hex_rgba("#E8E8E8")
        segs = split_emphasis_segments(ln, emphs)
        widths = [draw.textlength(t, font=line_font) for t, _ in segs]
        lw = sum(widths)
        max_line_w = max(max_line_w, lw)
        line_metrics.append((segs, widths, lw, line_font, line_fill))

    # Draw backing layer according to profile backing_mode.
    if prof.backing_mode == "full_bar":
        y0 = int(round(h * prof.band_range[0]))
        y1 = int(round(h * prof.band_range[1]))
        draw.rectangle([(0, y0), (w, y1)], fill=backing)
    elif prof.backing_mode == "fixed_bar":
        y0 = int(round(h * prof.band_range[0]))
        y1 = int(round(h * prof.band_range[1]))
        x0, x1 = int(w * 0.20), int(w * 0.80)
        draw.rounded_rectangle([(x0, y0), (x1, y1)], radius=10, fill=backing)
    elif prof.backing_mode == "tight_scrim":
        pad_x = max(18, round(font_px * 0.35))
        pad_y = max(10, round(font_px * 0.20))
        if prof.alignment == "left":
            bx0 = prof.margin_side_px - pad_x
        else:
            bx0 = int(round((w - max_line_w) / 2)) - pad_x
        bx1 = int(round(bx0 + max_line_w + 2 * pad_x))
        draw.rounded_rectangle([(bx0, top - pad_y), (bx1, top + total_h + pad_y)], radius=8, fill=backing)

    shadow_offset = prof.shadow_px
    for idx, (segs, widths, lw, line_font, line_fill) in enumerate(line_metrics):
        x = float(prof.margin_side_px) if prof.alignment == "left" else (w - lw) / 2.0
        y = top + idx * font_px * LINE_GAP
        for (txt, is_emph), seg_w in zip(segs, widths):
            if shadow_offset > 0:
                draw.text(
                    (x + shadow_offset, y + shadow_offset),
                    txt,
                    font=line_font,
                    fill=(0, 0, 0, 150),
                )
            draw.text(
                (x, y),
                txt,
                font=line_font,
                fill=accent if is_emph else line_fill,
                stroke_width=prof.outline_px,
                stroke_fill=outline if prof.outline_px > 0 else None,
            )
            x += seg_w

    img.save(out_png)


def render_pngs(
    cues: dict[str, Any],
    outdir: str | Path,
    prof: CaptionStyleProfile,
    *,
    mode: Literal["auto", "silent", "vo"] = "auto",
    strict_orphan_guard: bool = False,
) -> None:
    pages = cues.get("pages", [])
    errors, warns = validate_pages(
        pages,
        prof,
        mode=mode,
        check_ass_syntax=False,
        strict_orphan_guard=strict_orphan_guard,
    )
    if errors:
        print("실패:\n  " + "\n  ".join(errors), file=sys.stderr)
        sys.exit(1)
    for w in warns:
        print(f"경고: {w}")

    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    style = cues.get("style", {})
    font_file = resolve_font_file(style.get("font", "NanumSquare Neo"))
    fade_s = prof.fade_in_ms / 1000.0

    filter_parts: list[str] = ["[0:v]null[base0]"]
    input_args: list[str] = []
    for i, p in enumerate(pages, 1):
        png = out / f"p{i:02d}.png"
        draw_page(p, png, style, prof, font_file)
        s, e = float(p["start"]), float(p["end"])
        input_args.extend(["-loop", "1", "-t", f"{e:.3f}", "-i", str(png)])
        if fade_s > 0:
            filter_parts.append(
                f"[{i}:v]format=rgba,fade=t=in:st={s:.3f}:d={fade_s:.3f}:alpha=1[o{i}]"
            )
        else:
            filter_parts.append(f"[{i}:v]format=rgba[o{i}]")
        filter_parts.append(
            f"[base{i - 1}][o{i}]overlay=0:0:enable='between(t,{s:.3f},{e:.3f})':shortest=0[base{i}]"
        )
        print(f"p{i:02d} {s:.2f}-{e:.2f}s -> {png}")

    filter_graph = ";\n".join(filter_parts)
    (out / "filters.txt").write_text(filter_graph + "\n", encoding="utf-8")

    last_label = f"[base{len(pages)}]"
    cmd_parts = [
        "ffmpeg", "-y", "-i", "$1",
        *input_args,
        "-filter_complex", filter_graph,
        "-map", last_label, "-map", "0:a?",
        "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "copy",
        "$2",
    ]
    script_text = (
        "#!/usr/bin/env bash\nset -euo pipefail\n"
        "# 사용: bash ffmpeg-command.sh input.mp4 output.mp4\n"
        + " ".join(p if p in ("$1", "$2") else shlex.quote(p) for p in cmd_parts)
        + "\n"
    )
    (out / "ffmpeg-command.sh").write_text(script_text, encoding="utf-8")
    print(f"→ {out}/filters.txt + ffmpeg-command.sh ({len(pages)} pages, profile={prof.name})")


def main() -> None:
    ap = argparse.ArgumentParser(description="libass 미지원 환경용 PNG 폴백 자막 렌더러")
    ap.add_argument("cues", nargs="?", help="입력 cues.json 경로")
    ap.add_argument("outdir", nargs="?", help="출력 디렉터리")
    ap.add_argument("--profile", default=None, help="프로필 ID, 별칭 또는 JSON 경로")
    ap.add_argument("--mode", choices=("auto", "silent", "vo"), default="auto", help="CPS 검증 모드")
    ap.add_argument("--size-preset", default=None, help="자막 크기 프리셋: small(작게)/medium(보통)/large(크게)/xlarge(특대)")
    ap.add_argument("--font-size", type=int, default=None, help="자막 픽셀 크기 직접 지정 (예: 96)")
    ap.add_argument("--strict-orphan", action="store_true", help="고아 단어 2줄째 단독 배치 시 에러로 차단")
    ap.add_argument("--list-profiles", action="store_true", help="사용 가능한 실측 프로필 목록 출력")
    args = ap.parse_args()

    if args.list_profiles:
        for p in list_profiles():
            print(f"{p.name:28s} | {p.canvas[0]}x{p.canvas[1]} | y={p.band_center_y*100:4.1f}% | {p.font_px:2d}px | {p.backing_mode:11s} | {p.archetype}")
        return

    if not args.cues or not args.outdir:
        ap.error("cues와 outdir 경로가 필요합니다 (--list-profiles 제외)")

    cues = json.loads(Path(args.cues).read_text(encoding="utf-8"))
    prof_arg = args.profile or cues.get("profile")
    prof = load_profile(prof_arg)
    prof = apply_size_override(
        prof,
        size_preset=args.size_preset or cues.get("size_preset"),
        font_size=args.font_size if args.font_size is not None else cues.get("font_size"),
    )
    render_pngs(cues, args.outdir, prof, mode=args.mode, strict_orphan_guard=args.strict_orphan)


if __name__ == "__main__":
    main()
