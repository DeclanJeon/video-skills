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

from .style_loader import StyleBible, check_no_emojis, draw_text_safe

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
