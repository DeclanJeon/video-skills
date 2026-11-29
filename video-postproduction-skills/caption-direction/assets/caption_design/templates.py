"""Parametric Shorts/Longform frame templates, alpha-window renderer, safe-zone overlay, and external PNG scanner."""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Literal

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from pydantic import Field

from .values import HexColor, InputError, Model

TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "templates"

TemplateRendererKind = Literal[
    "clean_fullbleed",
    "top_hook_bar",
    "browser_window",
    "cinema_filmstrip",
    "cardnews_editorial",
    "breaking_news",
    "split_compare",
    "rec_viewfinder",
    "longform_clean",
    "vox_paper",
    "vox_chalkboard",
    "jp_vertical_margin",
]


class Rect(Model):
    """Pixel rectangle on the target canvas."""

    x: int = Field(ge=0)
    y: int = Field(ge=0)
    width: int = Field(gt=0)
    height: int = Field(gt=0)


class FrameTemplate(Model):
    """Reusable, license-clean parametric frame/layout template."""

    id: str = Field(min_length=1)
    format_kind: Literal["shorts", "longform"]
    renderer_kind: TemplateRendererKind
    archetype: str = Field(min_length=1)
    canvas: tuple[int, int]
    content_windows: tuple[Rect, ...]
    caption_band_range: tuple[float, float]
    recommended_profiles: tuple[str, ...]
    recommended_motions: tuple[str, ...]
    supported_genres: tuple[str, ...]
    best_for_source_aspect: Literal["any", "9:16", "16:9", "4:5", "dual"] = "any"
    bg_color: HexColor = "#0B0D12"
    accent_color: HexColor = "#FFD400"
    text_color: HexColor = "#FFFFFF"
    default_header_title: str = ""
    default_badge: str = ""
    secondary_labels: tuple[str, ...] = ()
    source: str = Field(min_length=1)


def _hex_rgba(h: str, alpha: int = 255) -> tuple[int, int, int, int]:
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), alpha)


def _resolve_font(font_spec: str | None = None, weight: str = "Bold") -> str:
    queries = (
        [font_spec] if font_spec else []
    ) + [
        f"NanumSquare Neo:style={weight}",
        f"Pretendard:style={weight}",
        "Wanted Sans:style=Black",
        "Noto Sans CJK KR:style=Bold",
        "DejaVu Sans:style=Bold",
    ]
    for q in queries:
        p = Path(q)
        if p.is_file():
            return str(p.resolve())
        res = subprocess.run(["fc-match", "-f", "%{file}", q], capture_output=True, text=True, check=False)
        matched = res.stdout.strip()
        if matched and Path(matched).is_file():
            return matched
    raise FileNotFoundError("No suitable system font installed for template rendering")


def list_templates(directory: Path | None = None) -> tuple[FrameTemplate, ...]:
    root = directory or TEMPLATES_DIR
    loaded = [
        FrameTemplate.model_validate_json(path.read_text(encoding="utf-8"))
        for path in sorted(root.glob("*.json"))
    ]
    return tuple(sorted(loaded, key=lambda t: (0 if t.format_kind == "shorts" else 1, t.id)))


def load_template(id_or_path: str | Path, directory: Path | None = None) -> FrameTemplate:
    root = directory or TEMPLATES_DIR
    candidate = Path(id_or_path)
    if candidate.is_file():
        return FrameTemplate.model_validate_json(candidate.read_text(encoding="utf-8"))
    stem = candidate.stem if candidate.suffix == ".json" else str(id_or_path)
    resolved = root / f"{stem}.json"
    if resolved.is_file():
        return FrameTemplate.model_validate_json(resolved.read_text(encoding="utf-8"))
    available = ", ".join(p.stem for p in sorted(root.glob("*.json")))
    raise InputError("template_not_found", f"{id_or_path} (available: {available})")


def inspect_external_frame(png_path: Path) -> FrameTemplate:
    """Inspect a user's own local transparent PNG frame (never copied into the skill package).

    Measures the actual transparent content window (alpha == 0 bounding box) so local licensed
    frames can plug into the same ffmpeg composition pipeline safely.
    """
    path = png_path.resolve()
    if not path.is_file():
        raise InputError("external_frame_missing", str(path))
    img = Image.open(path).convert("RGBA")
    w, h = img.size
    alpha = np.array(img)[:, :, 3]
    ys, xs = np.where(alpha == 0)
    if len(xs) == 0:
        raise InputError("external_frame_no_transparent_window", str(path))
    win = Rect(
        x=int(xs.min()),
        y=int(ys.min()),
        width=int(xs.max() - xs.min() + 1),
        height=int(ys.max() - ys.min() + 1),
    )
    is_shorts = h >= w
    win_bottom_ratio = (win.y + win.height) / h
    safe_bottom = 0.775 if is_shorts else 0.94
    if safe_bottom - win_bottom_ratio >= 0.075:
        cap_band = (round(win_bottom_ratio + 0.01, 3), round(min(safe_bottom, win_bottom_ratio + 0.11), 3))
    else:
        cap_band = (0.68, 0.76) if is_shorts else (0.84, 0.92)
    return FrameTemplate(
        id=f"external-{path.stem}",
        format_kind="shorts" if is_shorts else "longform",
        renderer_kind="clean_fullbleed",
        archetype=f"외부 로컬 PNG 프레임 ({path.name})",
        canvas=(w, h),
        content_windows=(win,),
        caption_band_range=cap_band,
        recommended_profiles=("shorts-ko-impact-vo",) if is_shorts else ("longform-ko-tech-scrim",),
        recommended_motions=("motion-minimal-fade",),
        supported_genres=("custom",),
        source=f"external-local:{path}",
    )


def _punch_window(img: Image.Image, rect: Rect, radius: int = 0) -> None:
    """Cut a crisp pure-transparent (alpha=0) content window out of the frame overlay."""
    mask = Image.new("L", img.size, 255)
    md = ImageDraw.Draw(mask)
    box = [(rect.x, rect.y), (rect.x + rect.width - 1, rect.y + rect.height - 1)]
    if radius > 0:
        md.rounded_rectangle(box, radius=radius, fill=0)
    else:
        md.rectangle(box, fill=0)
    alpha = img.getchannel("A")
    combined = Image.fromarray(np.minimum(np.array(alpha), np.array(mask)), mode="L")
    img.putalpha(combined)


def _draw_centered_multiline(
    draw: ImageDraw.ImageDraw,
    lines: list[str],
    font: ImageFont.FreeTypeFont,
    center_x: float,
    center_y: float,
    fill: tuple[int, int, int, int],
    line_gap: float = 1.24,
) -> None:
    font_px = font.size
    total_h = int(round(font_px * line_gap * (len(lines) - 1))) + font_px
    top = center_y - total_h / 2.0
    for idx, ln in enumerate(lines):
        lw = draw.textlength(ln, font=font)
        draw.text((center_x - lw / 2.0, top + idx * font_px * line_gap), ln, font=font, fill=fill)


def render_frame_rgba(
    template: FrameTemplate,
    out_png: Path,
    *,
    title: str | None = None,
    badge: str | None = None,
    labels: tuple[str, ...] | None = None,
    font_spec: str | None = None,
) -> Path:
    """Render an original, commercial-safe RGBA frame overlay PNG matching template geometry."""
    w, h = template.canvas
    bg = _hex_rgba(template.bg_color, 255)
    accent = _hex_rgba(template.accent_color, 255)
    fg = _hex_rgba(template.text_color, 255)
    header_text = title if title is not None else template.default_header_title
    badge_text = badge if badge is not None else template.default_badge
    win_labels = labels if labels is not None else template.secondary_labels

    font_path = _resolve_font(font_spec)
    kind = template.renderer_kind

    if kind in ("clean_fullbleed", "longform_clean"):
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        if badge_text:
            draw = ImageDraw.Draw(img)
            f_badge = ImageFont.truetype(font_path, 30 if w < h else 28)
            tw = draw.textlength(badge_text, font=f_badge)
            bx, by = (64, 150) if w < h else (64, 52)
            draw.rounded_rectangle([(bx, by), (bx + tw + 40, by + 54)], radius=12, fill=_hex_rgba(template.bg_color, 200))
            draw.rectangle([(bx, by + 8), (bx + 6, by + 46)], fill=accent)
            draw.text((bx + 22, by + 11), badge_text, font=f_badge, fill=fg)
    elif kind == "top_hook_bar":
        img = Image.new("RGBA", (w, h), bg)
        draw = ImageDraw.Draw(img)
        win = template.content_windows[0]
        _punch_window(img, win, radius=16)
        draw = ImageDraw.Draw(img)
        # Subtle top/bottom border accents around content window
        draw.line([(win.x, win.y - 3), (win.x + win.width, win.y - 3)], fill=accent, width=4)
        draw.line([(win.x, win.y + win.height + 3), (win.x + win.width, win.y + win.height + 3)], fill=_hex_rgba("#FFFFFF", 55), width=2)
        if badge_text:
            f_b = ImageFont.truetype(font_path, 30)
            bw = draw.textlength(badge_text, font=f_b)
            bx = (w - bw - 40) / 2
            draw.rounded_rectangle([(bx, 185), (bx + bw + 40, 237)], radius=24, fill=accent)
            draw.text((bx + 20, 195), badge_text, font=f_b, fill=_hex_rgba("#111111", 255))
        if header_text:
            lines = [ln.strip() for ln in header_text.split("\n") if ln.strip()][:2]
            f_h = ImageFont.truetype(font_path, 74 if len(lines) == 2 else 82)
            _draw_centered_multiline(draw, lines, f_h, w / 2.0, 395.0, fg)
    elif kind == "browser_window":
        img = Image.new("RGBA", (w, h), bg)
        win = template.content_windows[0]
        draw = ImageDraw.Draw(img)
        # Outer browser card shadow/shell
        card_x0, card_y0 = win.x - 16, win.y - 118
        card_x1, card_y1 = win.x + win.width + 16, win.y + win.height + 86
        draw.rounded_rectangle([(card_x0, card_y0), (card_x1, card_y1)], radius=28, fill=_hex_rgba("#1A1F2B", 255), outline=_hex_rgba("#384359", 255), width=3)
        # Traffic lights
        for i, col in enumerate(("#FF5F56", "#FFBD2E", "#27C93F")):
            cx = card_x0 + 38 + i * 30
            cy = card_y0 + 42
            draw.ellipse([(cx - 9, cy - 9), (cx + 9, cy + 9)], fill=_hex_rgba(col, 255))
        # Address / search pill
        pill_x0, pill_y0 = card_x0 + 135, card_y0 + 18
        pill_x1, pill_y1 = card_x1 - 30, card_y0 + 68
        draw.rounded_rectangle([(pill_x0, pill_y0), (pill_x1, pill_y1)], radius=22, fill=_hex_rgba("#0F131C", 255))
        f_url = ImageFont.truetype(font_path, 28)
        url_label = badge_text or "search://shorts-topic"
        draw.text((pill_x0 + 24, pill_y0 + 10), url_label, font=f_url, fill=_hex_rgba("#B8C4DC", 255))
        # Top hook title above browser card
        if header_text:
            lines = [ln.strip() for ln in header_text.split("\n") if ln.strip()][:2]
            f_h = ImageFont.truetype(font_path, 58)
            _draw_centered_multiline(draw, lines, f_h, w / 2.0, card_y0 - 95, fg)
        # Punch pure transparent content window
        _punch_window(img, win, radius=14)
    elif kind == "cinema_filmstrip":
        img = Image.new("RGBA", (w, h), bg)
        draw = ImageDraw.Draw(img)
        # Authentic left & right 35mm sprocket rails
        hole_w, hole_h = 34, 46
        for y in range(70, h - 70, 96):
            draw.rounded_rectangle([(26, y), (26 + hole_w, y + hole_h)], radius=8, fill=_hex_rgba("#23242A", 255))
            draw.rounded_rectangle([(w - 26 - hole_w, y), (w - 26, y + hole_h)], radius=8, fill=_hex_rgba("#23242A", 255))
        win = template.content_windows[0]
        draw.rounded_rectangle([(win.x - 4, win.y - 4), (win.x + win.width + 4, win.y + win.height + 4)], radius=12, outline=_hex_rgba("#3B352C", 255), width=3)
        f_meta = ImageFont.truetype(font_path, 26)
        meta_left = badge_text or "35MM · 24FPS"
        draw.text((win.x + 8, win.y - 46), meta_left, font=f_meta, fill=accent)
        draw.text((win.x + win.width - 140, win.y - 46), "KODAK 400", font=f_meta, fill=_hex_rgba("#8C8272", 255))
        if header_text:
            lines = [ln.strip() for ln in header_text.split("\n") if ln.strip()][:2]
            f_h = ImageFont.truetype(font_path, 58)
            _draw_centered_multiline(draw, lines, f_h, w / 2.0, 275.0, fg)
        _punch_window(img, win, radius=8)
    elif kind == "cardnews_editorial":
        img = Image.new("RGBA", (w, h), bg)
        draw = ImageDraw.Draw(img)
        win = template.content_windows[0]
        # Editorial top rule + category tag + headline
        draw.line([(80, 225), (w - 80, 225)], fill=accent, width=4)
        f_cat = ImageFont.truetype(font_path, 30)
        cat = badge_text or "ISSUE 01 · BRIEF"
        draw.text((80, 175), cat, font=f_cat, fill=accent)
        if header_text:
            lines = [ln.strip() for ln in header_text.split("\n") if ln.strip()][:2]
            f_h = ImageFont.truetype(font_path, 66)
            top_y = 260
            for idx, ln in enumerate(lines):
                draw.text((80, top_y + idx * 84), ln, font=f_h, fill=fg)
        draw.rectangle([(win.x - 3, win.y - 3), (win.x + win.width + 3, win.y + win.height + 3)], outline=_hex_rgba("#30343D", 255), width=3)
        _punch_window(img, win, radius=10)
    elif kind == "breaking_news":
        img = Image.new("RGBA", (w, h), bg)
        draw = ImageDraw.Draw(img)
        win = template.content_windows[0]
        # Top breaking banner block
        draw.rectangle([(0, 175), (w, 460)], fill=_hex_rgba("#12192B", 255))
        draw.rectangle([(0, 175), (w, 187)], fill=accent)
        f_pill = ImageFont.truetype(font_path, 32)
        pill = badge_text or "속보 · 핵심브리핑"
        pw = draw.textlength(pill, font=f_pill)
        draw.rectangle([(76, 210), (76 + pw + 36, 264)], fill=accent)
        draw.text((94, 220), pill, font=f_pill, fill=_hex_rgba("#FFFFFF", 255))
        if header_text:
            lines = [ln.strip() for ln in header_text.split("\n") if ln.strip()][:2]
            f_h = ImageFont.truetype(font_path, 66)
            for idx, ln in enumerate(lines):
                draw.text((76, 286 + idx * 80), ln, font=f_h, fill=fg)
        # Bottom ticker frame strip
        draw.rectangle([(0, win.y + win.height + 10), (w, win.y + win.height + 16)], fill=accent)
        _punch_window(img, win, radius=0)
    elif kind == "split_compare":
        img = Image.new("RGBA", (w, h), bg)
        draw = ImageDraw.Draw(img)
        if header_text:
            f_h = ImageFont.truetype(font_path, 56)
            _draw_centered_multiline(draw, [header_text.splitlines()[0]], f_h, w / 2.0, 180.0, fg)
        for win in template.content_windows:
            _punch_window(img, win, radius=14)
        draw = ImageDraw.Draw(img)
        f_lbl = ImageFont.truetype(font_path, 32)
        for idx, win in enumerate(template.content_windows):
            lbl = win_labels[idx] if idx < len(win_labels) else ("BEFORE" if idx == 0 else "AFTER")
            lw = draw.textlength(lbl, font=f_lbl)
            draw.rounded_rectangle([(win.x + 20, win.y + 20), (win.x + 20 + lw + 36, win.y + 72)], radius=12, fill=_hex_rgba("#000000", 190))
            draw.text((win.x + 38, win.y + 29), lbl, font=f_lbl, fill=accent if idx == 1 else fg)
        # Center VS badge between windows
        if len(template.content_windows) >= 2:
            mid_y = (template.content_windows[0].y + template.content_windows[0].height + template.content_windows[1].y) // 2
            draw.ellipse([(w // 2 - 48, mid_y - 48), (w // 2 + 48, mid_y + 48)], fill=accent, outline=bg, width=6)
            f_vs = ImageFont.truetype(font_path, 38)
            vs = badge_text or "VS"
            vw = draw.textlength(vs, font=f_vs)
            draw.text((w // 2 - vw / 2, mid_y - 22), vs, font=f_vs, fill=_hex_rgba("#111111", 255))
    elif kind == "rec_viewfinder":
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        m, arm, lw = 64, 56, 5
        white = _hex_rgba("#FFFFFF", 220)
        # 4 corner brackets (inside Shorts safe margins)
        y_top, y_bot = 210, h - 410
        for (cx, cy, dx, dy) in [
            (m, y_top, arm, arm),
            (w - m, y_top, -arm, arm),
            (m, y_bot, arm, -arm),
            (w - m, y_bot, -arm, -arm),
        ]:
            draw.line([(cx, cy), (cx + dx, cy)], fill=white, width=lw)
            draw.line([(cx, cy), (cx, cy + dy)], fill=white, width=lw)
        # Top-left REC badge
        draw.ellipse([(m + 24, y_top + 26), (m + 50, y_top + 52)], fill=_hex_rgba("#FF2D2D", 240))
        f_rec = ImageFont.truetype(font_path, 30)
        draw.text((m + 64, y_top + 22), badge_text or "REC", font=f_rec, fill=white)
        # Top-right spec
        spec = header_text or "24FPS · 4K"
        sw = draw.textlength(spec, font=f_rec)
        draw.text((w - m - 24 - sw, y_top + 22), spec, font=f_rec, fill=white)
    elif kind == "vox_paper":
        img = Image.new("RGBA", (w, h), _hex_rgba("#F4F2EC", 255))
        draw = ImageDraw.Draw(img)
        # Subtle editorial graph grid lines
        grid_col = _hex_rgba("#DCE2EA", 160)
        for gx in range(0, w, 64):
            draw.line([(gx, 0), (gx, h)], fill=grid_col, width=1)
        for gy in range(0, h, 64):
            draw.line([(0, gy), (w, gy)], fill=grid_col, width=1)
        win = template.content_windows[0]
        # Yellow highlighter header strip + editorial title
        f_b = ImageFont.truetype(font_path, 26)
        btxt = badge_text or "DOCUMENTARY BRIEF"
        bw = draw.textlength(btxt, font=f_b)
        draw.rectangle([(80, 52), (80 + bw + 28, 92)], fill=_hex_rgba("#FFE600", 255))
        draw.text((94, 58), btxt, font=f_b, fill=_hex_rgba("#1A1A1A", 255))
        if header_text:
            f_h = ImageFont.truetype(font_path, 48)
            draw.text((80, 108), header_text.splitlines()[0], font=f_h, fill=_hex_rgba("#1A1A1A", 255))
        draw.rectangle([(win.x - 4, win.y - 4), (win.x + win.width + 4, win.y + win.height + 4)], outline=_hex_rgba("#1A1A1A", 220), width=3)
        _punch_window(img, win, radius=4)
    elif kind == "vox_chalkboard":
        img = Image.new("RGBA", (w, h), _hex_rgba("#141615", 255))
        draw = ImageDraw.Draw(img)
        win = template.content_windows[0]
        f_b = ImageFont.truetype(font_path, 24)
        draw.text((96, 56), badge_text or "DATA ANALYSIS · SOURCE VERIFIED", font=f_b, fill=_hex_rgba("#A8ACA9", 255))
        if header_text:
            f_h = ImageFont.truetype(font_path, 46)
            draw.text((96, 94), header_text.splitlines()[0], font=f_h, fill=_hex_rgba("#F2F2F0", 255))
        draw.line([(96, 162), (w - 96, 162)], fill=_hex_rgba("#A8ACA9", 120), width=2)
        _punch_window(img, win, radius=6)
    elif kind == "jp_vertical_margin":
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        # Right-margin vertical telop backing rail above caption band (y 13%-52%, x 78%-93%)
        rx0, rx1 = int(w * 0.78), int(w * 0.93)
        ry0, ry1 = int(h * 0.13), int(h * 0.52)
        draw.rounded_rectangle([(rx0, ry0), (rx1, ry1)], radius=14, fill=_hex_rgba("#FFFFFF", 220))
        if header_text:
            chars = [ch for ch in header_text.replace("\n", "") if ch.strip()][:8]
            if chars:
                f_v = ImageFont.truetype(font_path, 52)
                step_y = min(72, max(44, (ry1 - ry0 - 60) // max(1, len(chars))))
                start_y = ry0 + max(28, ((ry1 - ry0) - step_y * len(chars)) // 2)
                cx = (rx0 + rx1) // 2
                for idx_c, ch in enumerate(chars):
                    bbox = draw.textbbox((0, 0), ch, font=f_v)
                    cw = bbox[2] - bbox[0]
                    draw.text((cx - cw // 2, start_y + idx_c * step_y), ch, font=f_v, fill=_hex_rgba("#1A1E4A", 255))
        if badge_text:
            f_b = ImageFont.truetype(font_path, 28)
            draw.rounded_rectangle([(64, 150), (260, 202)], radius=10, fill=_hex_rgba("#1A1E4A", 230))
            draw.text((84, 160), badge_text, font=f_b, fill=_hex_rgba("#FFFFFF", 255))
    else:
        raise InputError("unsupported_template_renderer", kind)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png)
    return out_png


def render_safezone_overlay(canvas: tuple[int, int], out_png: Path) -> Path:
    """Generate a semi-transparent QA safe-zone guide PNG (never burned into final master)."""
    w, h = canvas
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    danger = (255, 50, 50, 90)
    caution = (255, 200, 0, 75)
    if h > w:
        # 9:16 Shorts/Reels/TikTok measured UI dead zones
        draw.rectangle([(0, 0), (w, int(h * 0.13))], fill=danger)
        draw.rectangle([(0, int(h * 0.78)), (w, h)], fill=danger)
        draw.rectangle([(int(w * 0.85), int(h * 0.38)), (w, int(h * 0.78))], fill=danger)
        draw.rectangle([(0, int(h * 0.31)), (w, int(h * 0.42))], fill=caution)
    else:
        # 16:9 Longform title-safe 5% margin
        mx, my = int(w * 0.05), int(h * 0.05)
        draw.rectangle([(0, 0), (w, my)], fill=caution)
        draw.rectangle([(0, h - my), (w, h)], fill=caution)
        draw.rectangle([(0, my), (mx, h - my)], fill=caution)
        draw.rectangle([(w - mx, my), (w, h - my)], fill=caution)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png)
    return out_png
