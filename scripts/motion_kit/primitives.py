"""Theme-swappable 30fps procedural motion-graphics primitives (DES-30).

Parameterized strictly by StyleBible (no hardcoded colors, fonts, or personas):
- Cached uint8 radial glow + cv2.add SIMD (or fast uint8 fallback)
- Direct ImageDraw.Draw(im, "RGBA") cards (no slow crop/alpha_composite)
- Zero-occlusion rounded monitor B-roll inset
- Single focal headline + top progress bar + >=24px waveform-clock margin
- Live WAV RMS envelope loader
"""

from __future__ import annotations

import math
import wave
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

try:
    import cv2  # type: ignore
except ImportError:  # pragma: no cover
    cv2 = None

from .style_loader import StyleBible, check_no_emojis, draw_text_in_box, draw_text_safe

BOLD_FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/nanum/NanumSquareNeo-cBd.ttf",
    "/home/declan/.local/share/fonts/Nanum/NanumSquareNeo-cBd.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
)

REG_FONT_CANDIDATES = (
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
)


def hex_to_rgb(hex_str: str, fallback: tuple[int, int, int] = (240, 244, 250)) -> tuple[int, int, int]:
    s = hex_str.strip().lstrip("#")
    if len(s) != 6:
        return fallback
    try:
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
    except ValueError:
        return fallback


@lru_cache(maxsize=64)
def load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    cands = BOLD_FONT_CANDIDATES if bold else REG_FONT_CANDIDATES
    for p in cands:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def load_wav_envelope(wav_path: str | Path, fps: int = 30) -> np.ndarray:
    """Compute normalized per-frame RMS audio amplitude [0..1] for live waveform visuals."""
    with wave.open(str(wav_path), "rb") as wf:
        sr = wf.getframerate()
        ch = wf.getnchannels()
        raw = wf.readframes(wf.getnframes())
    samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32)
    if ch > 1:
        samples = samples.reshape(-1, ch).mean(axis=1)
    samples /= 32768.0
    hop = max(1, int(round(sr / max(1, fps))))
    n_out = max(1, int(math.ceil(len(samples) / hop)))
    env = np.zeros(n_out, dtype=np.float32)
    for i in range(n_out):
        seg = samples[i * hop : (i + 1) * hop]
        if len(seg):
            env[i] = math.sqrt(float(np.mean(seg * seg)))
    p95 = float(np.percentile(env, 95)) if len(env) else 0.1
    scale = max(p95, 1e-4)
    env = np.clip(env / (scale * 1.15), 0.0, 1.0)
    if len(env) >= 3:
        env = np.convolve(env, np.array([0.2, 0.6, 0.2], dtype=np.float32), mode="same")
    return env


@lru_cache(maxsize=32)
def radial_glow_patch(radius: int, color: tuple[int, int, int], strength_q: int) -> np.ndarray:
    """Precompute an additive uint8 RGB glow patch (2r x 2r x 3) for fast SIMD blending."""
    strength = strength_q / 100.0
    d = radius * 2
    y, x = np.ogrid[-radius:radius, -radius:radius]
    dist2 = (x * x + y * y) / float(max(1, radius * radius))
    falloff = np.exp(-3.2 * dist2) * np.clip(1.0 - dist2, 0.0, 1.0)
    patch = np.zeros((d, d, 3), dtype=np.float32)
    for c in range(3):
        patch[:, :, c] = falloff * color[c] * strength
    return np.clip(patch, 0, 255).astype(np.uint8)


def add_glow_simd(
    canvas: np.ndarray,
    cx: int,
    cy: int,
    radius: int,
    color: tuple[int, int, int],
    strength: float,
) -> None:
    h, w, _ = canvas.shape
    patch = radial_glow_patch(radius, color, int(round(strength * 20)) * 5)
    x0, y0 = cx - radius, cy - radius
    x1, y1 = x0 + 2 * radius, y0 + 2 * radius
    sx0, sy0 = max(0, -x0), max(0, -y0)
    dx0, dy0 = max(0, x0), max(0, y0)
    dx1, dy1 = min(w, x1), min(h, y1)
    if dx1 <= dx0 or dy1 <= dy0:
        return
    sx1, sy1 = sx0 + (dx1 - dx0), sy0 + (dy1 - dy0)
    roi = canvas[dy0:dy1, dx0:dx1]
    p_roi = patch[sy0:sy1, sx0:sx1]
    if cv2 is not None:
        canvas[dy0:dy1, dx0:dx1] = cv2.add(roi, p_roi)
    else:
        canvas[dy0:dy1, dx0:dx1] = np.minimum(255, roi.astype(np.uint16) + p_roi.astype(np.uint16)).astype(np.uint8)


@lru_cache(maxsize=8)
def _base_gradient(w: int, h: int, bg_rgb: tuple[int, int, int]) -> np.ndarray:
    y = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    x = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
    r = bg_rgb[0] + 6 * (1.0 - y) + 3 * x
    g = bg_rgb[1] + 7 * (1.0 - y) + 4 * (1.0 - x)
    b = bg_rgb[2] + 10 * (1.0 - y) + 6 * x
    return np.clip(np.stack([r, g, b], axis=-1), 0, 255).astype(np.uint8)


def make_backdrop(
    w: int,
    h: int,
    t_global: float,
    style: StyleBible,
    grid_step: int = 64,
) -> Image.Image:
    """Create a continuously animated StyleBible-themed backdrop (drifting dot grid + breathing glow orbs)."""
    bg_rgb = hex_to_rgb(style.palette.get("bg", "#0A0E17"), (10, 14, 23))
    accent_a = hex_to_rgb(style.palette.get("accent_primary", "#38BDF8"), (56, 189, 248))
    accent_b = hex_to_rgb(style.palette.get("accent_secondary", "#FBBF24"), (251, 191, 36))

    arr = _base_gradient(w, h, bg_rgb).copy()
    cx1 = int(w * (0.22 + 0.05 * math.sin(t_global * 0.45)))
    cy1 = int(h * (0.28 + 0.04 * math.cos(t_global * 0.37)))
    cx2 = int(w * (0.78 + 0.05 * math.cos(t_global * 0.41)))
    cy2 = int(h * (0.68 + 0.04 * math.sin(t_global * 0.53)))
    rad = int(min(w, h) * 0.40)
    add_glow_simd(arr, cx1, cy1, rad, accent_a, 0.20 + 0.05 * math.sin(t_global * 0.85))
    add_glow_simd(arr, cx2, cy2, rad, accent_b, 0.18 + 0.05 * math.cos(t_global * 0.72))

    ox = int((t_global * 18.0) % grid_step)
    oy = int((t_global * 11.0) % grid_step)
    ys = np.arange(oy, h, grid_step)
    xs = np.arange(ox, w, grid_step)
    if len(ys) and len(xs):
        gy, gx = np.meshgrid(ys, xs, indexing="ij")
        arr[gy, gx] = np.clip(arr[gy, gx].astype(np.int16) + 20, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, mode="RGB")


def draw_rgba_card(
    canvas_im: Image.Image,
    box: tuple[int, int, int, int],
    style: StyleBible,
    *,
    radius: int = 16,
    alpha: int = 215,
    border_color: tuple[int, int, int] | None = None,
) -> None:
    """Fast translucent card via direct RGBA ImageDraw (avoids slow crop + alpha_composite)."""
    surf = hex_to_rgb(style.palette.get("surface", "#121928"), (18, 25, 40))
    bcol = border_color or hex_to_rgb(style.palette.get("muted", "#94A3B8"), (148, 163, 184))
    draw = ImageDraw.Draw(canvas_im, "RGBA")
    draw.rounded_rectangle(
        box,
        radius=radius,
        fill=(surf[0], surf[1], surf[2], alpha),
        outline=(bcol[0], bcol[1], bcol[2], 140),
        width=2,
    )


def draw_monitor_inset(
    canvas_im: Image.Image,
    broll_frame: Image.Image,
    style: StyleBible,
    *,
    top_label: str = "",
    zoom: float = 1.0,
) -> tuple[int, int, int, int]:
    """Zero-occlusion rounded monitor B-roll inset (1376x774 default). Zero pixels occluded inside frame."""
    if top_label and check_no_emojis(top_label):
        raise ValueError(f"Unsupported emoji in top_label: {top_label!r}")

    ix, iy, iw, ih = style.safe_zones.get("landscape_inset", [272, 144, 1376, 750])
    accent = hex_to_rgb(style.palette.get("accent_primary", "#38BDF8"), (56, 189, 248))
    muted = hex_to_rgb(style.palette.get("muted", "#94A3B8"), (148, 163, 184))

    src = broll_frame.convert("RGB")
    if zoom > 1.001:
        sw, sh = src.size
        cw, ch = int(round(sw / zoom)), int(round(sh / zoom))
        x0, y0 = (sw - cw) // 2, (sh - ch) // 2
        src = src.crop((x0, y0, x0 + cw, y0 + ch))
    fitted = src.resize((iw, ih), Image.Resampling.LANCZOS)

    # Rounded mask + subtle outer bezel strictly outside B-roll pixels
    mask = Image.new("L", (iw, ih), 0)
    mdraw = ImageDraw.Draw(mask)
    mdraw.rounded_rectangle((0, 0, iw - 1, ih - 1), radius=14, fill=255)
    canvas_im.paste(fitted, (ix, iy), mask)

    draw = ImageDraw.Draw(canvas_im, "RGBA")
    draw.rounded_rectangle((ix - 2, iy - 2, ix + iw + 1, iy + ih + 1), radius=16, outline=(accent[0], accent[1], accent[2], 190), width=2)

    if top_label:
        font = load_font(20, bold=True)
        draw_text_safe(draw, (ix, max(108, iy - 30)), top_label, font=font, fill=muted)

    return (ix, iy, ix + iw, iy + ih)


def draw_single_headline_hud(
    canvas_im: Image.Image,
    chapter_tag: str,
    headline: str,
    progress: float,
    style: StyleBible,
    *,
    rms_val: float = 0.0,
    clock_str: str = "",
) -> None:
    """Minimal top HUD: 4px progress bar, 1 chapter pill, 1 headline, waveform + >=24px clock margin."""
    if check_no_emojis(chapter_tag) or check_no_emojis(headline):
        raise ValueError("Unsupported emoji glyph in HUD text")

    w, _ = canvas_im.size
    accent = hex_to_rgb(style.palette.get("accent_primary", "#38BDF8"), (56, 189, 248))
    text_main = hex_to_rgb(style.palette.get("text", "#F8FAFC"), (248, 250, 252))
    muted = hex_to_rgb(style.palette.get("muted", "#94A3B8"), (148, 163, 184))
    surf = hex_to_rgb(style.palette.get("surface", "#121928"), (18, 25, 40))

    draw = ImageDraw.Draw(canvas_im, "RGBA")
    # 4px top progress bar
    pw = int(w * max(0.0, min(1.0, progress)))
    draw.rectangle((0, 0, w, 4), fill=(surf[0], surf[1], surf[2], 220))
    if pw > 0:
        draw.rectangle((0, 0, pw, 4), fill=(accent[0], accent[1], accent[2], 255))

    # Left: compact chapter tag + single bold headline (strictly y=14..102 so y>=110 stays clean)
    f_tag = load_font(19, bold=True)
    f_head = load_font(min(40, int(style.typography.get("headline_size", 40))), bold=True)
    if chapter_tag:
        draw.rounded_rectangle((48, 14, 240, 46), radius=8, fill=(accent[0], accent[1], accent[2], 42), outline=(accent[0], accent[1], accent[2], 180), width=1)
        draw_text_safe(draw, (62, 19), chapter_tag, font=f_tag, fill=accent)
    if headline:
        draw_text_safe(draw, (48, 54), headline, font=f_head, fill=text_main)

    # Right: compact live waveform + >=24px gap before clock text
    clock_x = w - 128
    wave_right = clock_x - 28  # >=24px guaranteed margin
    bars = 10
    bar_w, gap = 5, 4
    wave_start = wave_right - bars * (bar_w + gap)
    amp = max(0.12, min(1.0, rms_val))
    for i in range(bars):
        bh = int(6 + 22 * amp * (0.45 + 0.55 * abs(math.sin((i + 1) * 0.9 + progress * 12.0))))
        bx = wave_start + i * (bar_w + gap)
        by = 38 - bh // 2
        draw.rounded_rectangle((bx, by, bx + bar_w, by + bh), radius=2, fill=(accent[0], accent[1], accent[2], 220))

    if clock_str:
        draw_text_safe(draw, (clock_x, 26), clock_str, font=f_tag, fill=muted)


MONO_FONT_CANDIDATES = (
    "/home/declan/.local/share/fonts/JetBrainsMono/JetBrainsMono-Medium.ttf",
    "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Medium.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
)
SERIF_FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/nanum/NanumMyeongjoBold.ttf",
    "/usr/share/fonts/truetype/nanum/NanumMyeongjo.ttf",
)


def has_korean(text: str) -> bool:
    """Return True if text contains Korean Hangul syllables or Jamo."""
    return any("\uac00" <= ch <= "\ud7a3" or "\u3131" <= ch <= "\u318e" for ch in text)


@lru_cache(maxsize=64)
def _load_mono_raw(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for p in MONO_FONT_CANDIDATES:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size=size)
            except OSError:
                continue
    return load_font(size, bold=False)


def font_mono_safe(size: int, text: str = "") -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Use monospace for ASCII-only strings; automatically fall back to CJK font if Korean is present."""
    if text and has_korean(text):
        return load_font(size, bold=False)
    return _load_mono_raw(size)


@lru_cache(maxsize=64)
def load_serif_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for p in SERIF_FONT_CANDIDATES:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size=size)
            except OSError:
                continue
    return load_font(size, bold=True)


@lru_cache(maxsize=4)
def _vignette_mask(w: int, h: int) -> np.ndarray:
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dx = (xx - w * 0.5) / (w * 0.55)
    dy = (yy - h * 0.5) / (h * 0.55)
    r = np.sqrt(dx * dx + dy * dy)
    v = np.clip(1.0 - 0.55 * (r ** 2), 0.25, 1.0)
    return v[:, :, None]


def draw_broll_graded(
    rgb_frame: np.ndarray,
    *,
    grade: str = "dark",
    out_size: tuple[int, int] = (1920, 1080),
) -> Image.Image:
    """Resize and apply dark-archive cinematic color grade + vignette to an RGB B-roll frame."""
    ow, oh = out_size
    if rgb_frame.shape[1] != ow or rgb_frame.shape[0] != oh:
        if cv2 is not None:
            img = cv2.resize(rgb_frame, (ow, oh), interpolation=cv2.INTER_LINEAR)
        else:
            img = np.asarray(Image.fromarray(rgb_frame).resize((ow, oh), Image.Resampling.BILINEAR))
    else:
        img = rgb_frame.copy()

    if cv2 is not None:
        hsv = cv2.cvtColor(img, cv2.COLOR_RGB2HSV).astype(np.float32)
        hsv[:, :, 1] *= 0.42 if grade == "dark" else (0.55 if grade == "cool" else 0.35)
        hsv[:, :, 2] *= 0.52 if grade != "bright" else 0.85
        graded = cv2.cvtColor(np.clip(hsv, 0, 255).astype(np.uint8), cv2.COLOR_HSV2RGB).astype(np.float32)
    else:
        graded = img.astype(np.float32) * (0.52 if grade != "bright" else 0.85)

    if grade == "red_alert":
        graded[:, :, 0] = np.clip(graded[:, :, 0] * 1.25 + 14.0, 0.0, 255.0)
        graded[:, :, 1] *= 0.72
        graded[:, :, 2] *= 0.72
    elif grade == "cool":
        graded[:, :, 2] = np.clip(graded[:, :, 2] * 1.12 + 8.0, 0.0, 255.0)

    graded *= _vignette_mask(ow, oh)
    return Image.fromarray(np.clip(graded, 0, 255).astype(np.uint8), mode="RGB")


def draw_reference_card(
    canvas_im: Image.Image,
    ref_image: Image.Image,
    title: str,
    meta_lines: list[str],
    style: StyleBible,
    *,
    source_label: str = "",
    badge: str = "ARCHIVE REF",
    highlight_quote: str = "",
    t_local: float = 1.0,
) -> tuple[int, int, int, int]:
    """Zero-occlusion cultural/film/person reference card with overflow-proof text boxes & subtle Ken Burns."""
    for txt in (title, source_label, badge, highlight_quote, *meta_lines):
        if txt and check_no_emojis(txt):
            raise ValueError(f"Unsupported emoji glyph in reference card: {txt!r}")

    accent = hex_to_rgb(style.palette.get("accent_primary", "#39FF6A"), (57, 255, 106))
    text_main = hex_to_rgb(style.palette.get("text", "#EDEDE6"), (237, 237, 230))
    muted = hex_to_rgb(style.palette.get("muted", "#94A3B8"), (148, 163, 184))

    # Card outer bounds: x=140..1780, y=130..865 (leaves y>=900 completely clear for subtitles)
    cx0, cy0, cx1, cy1 = 140, 130, 1780, 865
    draw_rgba_card(canvas_im, (cx0, cy0, cx1, cy1), style, radius=18, alpha=235, border_color=accent)

    # Left frame for uncropped aspect-preserved poster/portrait + gentle 3% live zoom
    fx0, fy0, fw, fh = cx0 + 40, cy0 + 40, 520, 655
    src = ref_image.convert("RGB")
    iw, ih = src.size
    zoom = 1.0 + 0.03 * min(1.0, max(0.0, t_local / 6.0))
    if zoom > 1.002:
        cw_z, ch_z = int(round(iw / zoom)), int(round(ih / zoom))
        zx0, zy0 = (iw - cw_z) // 2, (ih - ch_z) // 2
        src = src.crop((zx0, zy0, zx0 + cw_z, zy0 + ch_z))
        iw, ih = src.size
    scale = min(fw / max(1, iw), fh / max(1, ih))
    nw, nh = max(1, int(round(iw * scale))), max(1, int(round(ih * scale)))
    resized = src.resize((nw, nh), Image.Resampling.LANCZOS)
    ox = fx0 + (fw - nw) // 2
    oy = fy0 + (fh - nh) // 2
    canvas_im.paste(resized, (ox, oy))

    draw = ImageDraw.Draw(canvas_im, "RGBA")
    draw.rounded_rectangle((ox - 2, oy - 2, ox + nw + 2, oy + nh + 2), radius=10, outline=(accent[0], accent[1], accent[2], 170), width=2)

    # Right structured metadata panel (all strictly bounded by draw_text_in_box -> 0px overflow)
    rx = fx0 + fw + 56
    rx1 = cx1 - 48
    ry = cy0 + 48
    draw.rounded_rectangle((rx, ry, rx + 230, ry + 40), radius=6, fill=(accent[0], accent[1], accent[2], 35), outline=(accent[0], accent[1], accent[2], 180), width=1)
    draw_text_in_box(draw, (rx, ry, rx + 230, ry + 40), badge, lambda sz: font_mono_safe(sz, badge), fill=accent, max_size=20, min_size=14, pad_x=10, pad_y=4)

    ry += 56
    draw_text_in_box(draw, (rx, ry, rx1, ry + 92), title, lambda sz: load_font(sz, True), fill=text_main, max_size=44, min_size=24, align="left", pad_x=2, pad_y=4)
    ry += 102
    draw.line([(rx, ry), (rx1, ry)], fill=(muted[0], muted[1], muted[2], 90), width=2)
    ry += 20

    meta_block_h = 220 if highlight_quote else 360
    meta_text = "\n".join(meta_lines[:5])
    if meta_text:
        draw_text_in_box(draw, (rx, ry, rx1, ry + meta_block_h), meta_text, lambda sz: load_font(sz, False), fill=muted, max_size=28, min_size=18, align="left", valign="top", pad_x=2, pad_y=4, spacing=12)

    if highlight_quote:
        qy0 = ry + meta_block_h + 14
        qy1 = min(cy1 - 76, qy0 + 150)
        draw.rounded_rectangle((rx, qy0, rx1, qy1), radius=10, fill=(255, 255, 255, 10), outline=(accent[0], accent[1], accent[2], 90), width=1)
        draw_text_in_box(draw, (rx, qy0, rx1, qy1), highlight_quote, load_serif_font, fill=text_main, max_size=30, min_size=18, align="left", pad_x=22, pad_y=12)

    if source_label:
        draw_text_in_box(draw, (rx, cy1 - 62, rx1, cy1 - 22), source_label, lambda sz: font_mono_safe(sz, source_label), fill=muted, max_size=20, min_size=14, align="left", pad_x=2, pad_y=2)

    return (ox, oy, ox + nw, oy + nh)


def draw_archive_doc(
    canvas_im: Image.Image,
    doc_title: str,
    doc_body: str,
    *,
    stamp: str = "",
    stamp_alpha: float = 1.0,
) -> tuple[int, int, int, int]:
    """Render aged scanned archival document card with overflow-proof text & optional red stamp."""
    if check_no_emojis(doc_title) or check_no_emojis(doc_body) or check_no_emojis(stamp):
        raise ValueError("Unsupported emoji glyph in archive document")
    w, _ = canvas_im.size
    pw, ph = 1140, 620
    px, py = (w - pw) // 2, 165
    draw = ImageDraw.Draw(canvas_im, "RGBA")
    draw.rounded_rectangle((px, py, px + pw, py + ph), radius=10, fill=(223, 214, 190, 248))
    for yy in range(py + 12, py + ph - 12, 6):
        draw.line([(px + 16, yy), (px + pw - 16, yy)], fill=(0, 0, 0, 8), width=1)
    ink = (34, 30, 24)
    draw_text_in_box(draw, (px + 56, py + 36, px + pw - 56, py + 122), doc_title, load_serif_font, fill=ink, max_size=44, min_size=24, align="left", pad_x=10, pad_y=6)
    draw.line([(px + 66, py + 128), (px + pw - 66, py + 128)], fill=(90, 75, 55, 110), width=2)
    draw_text_in_box(draw, (px + 56, py + 144, px + pw - 56, py + ph - 124), doc_body, load_serif_font, fill=ink, max_size=32, min_size=18, align="left", valign="top", pad_x=10, pad_y=10, spacing=12)
    if stamp and stamp_alpha > 0.01:
        a = int(max(0, min(255, 220 * stamp_alpha)))
        sx, sy = px + pw - 340, py + ph - 110
        draw.rounded_rectangle((sx, sy, sx + 280, sy + 64), radius=6, outline=(175, 28, 28, a), width=4)
        draw_text_in_box(draw, (sx, sy, sx + 280, sy + 64), stamp, lambda sz: font_mono_safe(sz, stamp), fill=(175, 28, 28, a), max_size=26, min_size=16, pad_x=8, pad_y=4)
    return (px, py, px + pw, py + ph)


def draw_split_collage(
    canvas_im: Image.Image,
    cards: list[str],
    t_local: float,
    style: StyleBible,
    *,
    title: str = "",
    stagger_s: float = 0.25,
) -> None:
    """Render 2- or 3-pane sequential comparison cards with guaranteed 0px text overflow."""
    w, _ = canvas_im.size
    draw = ImageDraw.Draw(canvas_im, "RGBA")
    accent = hex_to_rgb(style.palette.get("accent_primary", "#39FF6A"), (57, 255, 106))
    danger = hex_to_rgb(style.palette.get("danger", "#EB4444"), (235, 68, 68))
    text_main = hex_to_rgb(style.palette.get("text", "#EDEDE6"), (237, 237, 230))
    if title:
        draw_text_in_box(draw, (140, 96, w - 140, 184), title, lambda sz: load_font(sz, True), fill=text_main, max_size=46, min_size=24, pad_x=12, pad_y=4)
    n = len(cards)
    if n == 3:
        cw, ch, gap = 460, 420, 48
        sx = (w - (3 * cw + 2 * gap)) // 2
        cy = 240
        for i, txt in enumerate(cards):
            if t_local >= i * stagger_s:
                x0 = sx + i * (cw + gap)
                draw_rgba_card(canvas_im, (x0, cy, x0 + cw, cy + ch), style, radius=14, alpha=245, border_color=accent)
                draw_text_safe(draw, (x0 + 32, cy + 44), f"0{i+1}", font=font_mono_safe(28), fill=accent)
                draw_text_in_box(draw, (x0 + 18, cy + 88, x0 + cw - 18, cy + ch - 24), txt, lambda sz: load_font(sz, True), fill=text_main, max_size=40, min_size=20, pad_x=16, pad_y=12)
    elif n == 2:
        cw, ch, gap = 640, 440, 64
        sx = (w - (2 * cw + gap)) // 2
        cy = 230
        for i, txt in enumerate(cards):
            if t_local >= i * stagger_s:
                x0 = sx + i * (cw + gap)
                bcol = danger if i == 1 else accent
                draw_rgba_card(canvas_im, (x0, cy, x0 + cw, cy + ch), style, radius=14, alpha=245, border_color=bcol)
                draw_text_in_box(draw, (x0 + 24, cy + 28, x0 + cw - 24, cy + ch - 28), txt, lambda sz: load_font(sz, True), fill=text_main, max_size=36, min_size=20, pad_x=20, pad_y=16)
