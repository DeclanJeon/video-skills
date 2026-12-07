"""Dynamic motion-graphics primitives, default Stamp impact physics, animated infographics, and cut transitions."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

from .primitives import (
    draw_broll_graded,
    draw_rgba_card,
    font_mono_safe,
    hex_to_rgb,
    load_font,
)
from .style_loader import StyleBible, check_no_emojis, draw_text_in_box, draw_text_safe, ease_out_back, ease_out_expo


def compute_stamp_shake(t_since_hit: float, duration: float = 0.16, amp_px: int = 8) -> tuple[int, int]:
    """Return subtle (dx, dy) micro camera-shake offset right after a Stamp Slam impact."""
    if t_since_hit < 0.0 or t_since_hit > duration:
        return (0, 0)
    decay = (1.0 - t_since_hit / duration) ** 2
    dx = int(round(math.sin(t_since_hit * 95.0) * amp_px * decay))
    dy = int(round(math.cos(t_since_hit * 125.0) * amp_px * 0.7 * decay))
    return (dx, dy)


def draw_stamp_slam(
    canvas_im: Image.Image,
    center: tuple[int, int],
    label: str,
    t_local: float,
    *,
    trigger_t: float = 0.12,
    slam_dur: float = 0.22,
    color: tuple[int, int, int] = (235, 68, 68),
    angle_deg: float = -7.0,
    box_size: tuple[int, int] = (340, 84),
) -> tuple[int, int]:
    """Default Stamp Slam effect: scale 2.3 -> 0.94 -> 1.0 overshoot + rotated stamp + impact glow.

    Returns (dx, dy) micro camera-shake offset to apply or inspect.
    """
    if check_no_emojis(label):
        raise ValueError(f"Unsupported emoji in stamp label: {label!r}")
    if t_local < trigger_t:
        return (0, 0)

    dt = t_local - trigger_t
    p = min(1.0, dt / max(0.05, slam_dur))
    # Scale drops fast from 2.35 to 1.0 with slight bounce overshoot
    if p < 0.75:
        scale = 2.35 - (2.35 - 0.92) * ease_out_expo(p / 0.75)
    else:
        scale = 0.92 + 0.08 * ease_out_back((p - 0.75) / 0.25)
    alpha = min(1.0, p * 2.2)

    bw, bh = box_size
    pad = 24
    stamp_im = Image.new("RGBA", (bw + pad * 2, bh + pad * 2), (0, 0, 0, 0))
    sd = ImageDraw.Draw(stamp_im, "RGBA")
    a_fill = int(38 * alpha)
    a_edge = int(235 * alpha)
    sd.rounded_rectangle((pad, pad, pad + bw, pad + bh), radius=10, fill=(color[0], color[1], color[2], a_fill), outline=(color[0], color[1], color[2], a_edge), width=5)
    sd.rounded_rectangle((pad + 7, pad + 7, pad + bw - 7, pad + bh - 7), radius=6, outline=(color[0], color[1], color[2], int(140 * alpha)), width=2)
    draw_text_in_box(
        sd,
        (pad + 10, pad + 10, pad + bw - 10, pad + bh - 10),
        label,
        lambda sz: font_mono_safe(sz, label),
        fill=(color[0], color[1], color[2], a_edge),
        max_size=34,
        min_size=16,
        pad_x=10,
        pad_y=6,
    )

    # Rotate + scale
    rot = stamp_im.rotate(angle_deg, resample=Image.Resampling.BICUBIC, expand=True)
    rw = max(1, int(round(rot.width * scale)))
    rh = max(1, int(round(rot.height * scale)))
    scaled = rot.resize((rw, rh), Image.Resampling.BILINEAR)

    cx, cy = center
    # Impact flash ring right at landing
    if 0.65 <= p <= 1.0 or (p >= 1.0 and dt <= slam_dur + 0.14):
        flash_p = max(0.0, 1.0 - max(0.0, dt - slam_dur * 0.7) / 0.22)
        if flash_p > 0.05:
            cd = ImageDraw.Draw(canvas_im, "RGBA")
            rad = int(max(bw, bh) * (0.45 + 0.35 * (1.0 - flash_p)))
            cd.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), outline=(color[0], color[1], color[2], int(110 * flash_p)), width=3)

    canvas_im.paste(scaled, (cx - rw // 2, cy - rh // 2), scaled)
    return compute_stamp_shake(dt - slam_dur * 0.72)


def draw_highlighter_sweep(
    canvas_im: Image.Image,
    box: tuple[int, int, int, int],
    t_local: float,
    *,
    start_t: float = 0.25,
    sweep_dur: float = 0.45,
    color: tuple[int, int, int] = (57, 255, 106),
    alpha: int = 68,
) -> None:
    """Draw a left-to-right animated translucent highlighter marker sweep over `box`."""
    if t_local < start_t:
        return
    p = ease_out_expo(min(1.0, (t_local - start_t) / max(0.05, sweep_dur)))
    x0, y0, x1, y1 = box
    cur_x1 = int(x0 + (x1 - x0) * p)
    if cur_x1 <= x0:
        return
    d = ImageDraw.Draw(canvas_im, "RGBA")
    d.rounded_rectangle((x0, y0, cur_x1, y1), radius=4, fill=(color[0], color[1], color[2], alpha))


def draw_infographic_bar_chart(
    canvas_im: Image.Image,
    items: list[tuple[str, float, str]],
    t_local: float,
    style: StyleBible,
    *,
    title: str = "",
    highlight_idx: int = 0,
    box: tuple[int, int, int, int] = (180, 160, 1740, 840),
) -> None:
    """Animated horizontal bar chart with rolling values & overflow-proof labels.

    items: [(label, value_0_to_100, display_unit), ...]
    """
    x0, y0, x1, y1 = box
    accent = hex_to_rgb(style.palette.get("accent_primary", "#39FF6A"), (57, 255, 106))
    danger = hex_to_rgb(style.palette.get("danger", "#EB4444"), (235, 68, 68))
    text_main = hex_to_rgb(style.palette.get("text", "#EDEDE6"), (237, 237, 230))
    muted = hex_to_rgb(style.palette.get("muted", "#808A9A"), (128, 138, 154))

    draw_rgba_card(canvas_im, box, style, radius=16, alpha=230, border_color=accent)
    d = ImageDraw.Draw(canvas_im, "RGBA")

    cur_y = y0 + 26
    if title:
        draw_text_in_box(d, (x0 + 32, cur_y, x1 - 32, cur_y + 62), title, lambda sz: load_font(sz, True), fill=text_main, max_size=38, min_size=22, align="left", pad_x=8, pad_y=4)
        cur_y += 74

    if not items:
        return
    max_v = max((v for _, v, _ in items), default=1.0) or 1.0
    n = len(items)
    avail_h = (y1 - 32) - cur_y
    row_h = max(48, min(105, avail_h // max(1, n)))
    label_w = int((x1 - x0) * 0.28)
    val_w = 140
    bar_x0 = x0 + 36 + label_w
    bar_max_w = max(80, (x1 - 36 - val_w) - bar_x0)

    for i, (lbl, val, unit) in enumerate(items):
        ry = cur_y + i * row_h
        stagger = max(0.0, t_local - i * 0.14)
        p = ease_out_expo(min(1.0, stagger / 0.65))
        col = danger if i == highlight_idx else accent

        draw_text_in_box(d, (x0 + 28, ry + 6, bar_x0 - 16, ry + row_h - 6), lbl, lambda sz: load_font(sz, True), fill=text_main if i == highlight_idx else muted, max_size=26, min_size=16, align="right", pad_x=6, pad_y=4)
        # Track
        bh = max(20, int(row_h * 0.44))
        by0 = ry + (row_h - bh) // 2
        d.rounded_rectangle((bar_x0, by0, bar_x0 + bar_max_w, by0 + bh), radius=6, fill=(255, 255, 255, 18))
        # Animated fill
        bw = max(4, int(bar_max_w * (val / max_v) * p))
        d.rounded_rectangle((bar_x0, by0, bar_x0 + bw, by0 + bh), radius=6, fill=(col[0], col[1], col[2], 220))
        # Rolling value
        cur_val = val * p
        v_str = f"{cur_val:.0f}{unit}" if val >= 10 else f"{cur_val:.1f}{unit}"
        draw_text_safe(d, (bar_x0 + bar_max_w + 18, ry + row_h // 2), v_str, font=font_mono_safe(26, v_str), fill=col, anchor="lm")


def draw_infographic_donut_gauge(
    canvas_im: Image.Image,
    percent: float,
    label: str,
    t_local: float,
    style: StyleBible,
    *,
    center: tuple[int, int] = (960, 460),
    radius: int = 210,
    sub_label: str = "",
    danger_mode: bool = True,
) -> None:
    """Animated ring/donut gauge sweeping from -90 deg clockwise with rolling percentage."""
    accent = hex_to_rgb(style.palette.get("danger" if danger_mode else "accent_primary", "#EB4444"), (235, 68, 68))
    text_main = hex_to_rgb(style.palette.get("text", "#EDEDE6"), (237, 237, 230))
    muted = hex_to_rgb(style.palette.get("muted", "#808A9A"), (128, 138, 154))

    p = ease_out_expo(min(1.0, t_local / 0.85))
    cur_pct = max(0.0, min(100.0, percent * p))
    cx, cy = center
    d = ImageDraw.Draw(canvas_im, "RGBA")
    bbox = (cx - radius, cy - radius, cx + radius, cy + radius)
    # Track ring
    d.arc(bbox, start=0, end=360, fill=(255, 255, 255, 26), width=32)
    # Active sweep arc
    if cur_pct > 0.2:
        d.arc(bbox, start=-90, end=-90 + 3.6 * cur_pct, fill=(accent[0], accent[1], accent[2], 240), width=32)
    draw_text_safe(d, (cx, cy - 14), f"{int(round(cur_pct))}%", font=load_font(104, True), fill=accent, anchor="mm")
    if sub_label:
        draw_text_in_box(d, (cx - radius + 36, cy + 44, cx + radius - 36, cy + 108), sub_label, lambda sz: font_mono_safe(sz, sub_label), fill=muted, max_size=22, min_size=14, pad_x=4, pad_y=2)
    if label:
        draw_text_in_box(d, (cx - 480, cy + radius + 24, cx + 480, cy + radius + 110), label, lambda sz: load_font(sz, True), fill=text_main, max_size=38, min_size=22, pad_x=12, pad_y=4)


def draw_infographic_network_spread(
    canvas_im: Image.Image,
    t_local: float,
    dur: float,
    style: StyleBible,
    *,
    title: str = "",
    node_count: int = 22,
    box: tuple[int, int, int, int] = (180, 155, 1740, 835),
) -> None:
    """Animated node-edge viral spread graph cascading outward from a central origin node."""
    x0, y0, x1, y1 = box
    accent = hex_to_rgb(style.palette.get("accent_primary", "#39FF6A"), (57, 255, 106))
    danger = hex_to_rgb(style.palette.get("danger", "#EB4444"), (235, 68, 68))
    text_main = hex_to_rgb(style.palette.get("text", "#EDEDE6"), (237, 237, 230))
    muted = hex_to_rgb(style.palette.get("muted", "#808A9A"), (128, 138, 154))

    draw_rgba_card(canvas_im, box, style, radius=16, alpha=230, border_color=danger)
    d = ImageDraw.Draw(canvas_im, "RGBA")
    if title:
        draw_text_in_box(d, (x0 + 28, y0 + 18, x1 - 28, y0 + 76), title, lambda sz: load_font(sz, True), fill=text_main, max_size=36, min_size=20, align="left", pad_x=8, pad_y=4)

    cx, cy = (x0 + x1) // 2, (y0 + 70 + y1) // 2
    rx, ry = (x1 - x0) * 0.40, (y1 - y0 - 110) * 0.40
    # Deterministic multi-ring node layout
    nodes: list[tuple[int, int, int]] = [(cx, cy, 0)]  # (x, y, ring)
    ring1 = min(6, node_count - 1)
    for i in range(ring1):
        ang = (2 * math.pi * i) / max(1, ring1) - math.pi / 2
        nodes.append((int(cx + math.cos(ang) * rx * 0.48), int(cy + math.sin(ang) * ry * 0.52), 1))
    rem = max(0, node_count - 1 - ring1)
    for i in range(rem):
        ang = (2 * math.pi * i) / max(1, rem) + 0.25
        nodes.append((int(cx + math.cos(ang) * rx * 0.92), int(cy + math.sin(ang) * ry * 0.90), 2))

    prog = min(1.0, t_local / max(0.8, dur * 0.72))
    infected_n = max(1, int(round(len(nodes) * ease_out_expo(prog))))

    # Draw edges first
    for idx in range(1, len(nodes)):
        nx, ny, ring = nodes[idx]
        parent_idx = 0 if ring == 1 else (1 + ((idx - 1 - ring1) * ring1) // max(1, rem))
        px, py, _ = nodes[parent_idx]
        active = idx < infected_n
        col = (danger[0], danger[1], danger[2], 195) if active else (muted[0], muted[1], muted[2], 55)
        d.line([(px, py), (nx, ny)], fill=col, width=3 if active else 1)

    # Draw nodes
    pulse = 3 * math.sin(t_local * 8.0)
    for idx, (nx, ny, ring) in enumerate(nodes):
        active = idx < infected_n
        r = (20 if idx == 0 else (14 if ring == 1 else 10)) + (int(pulse) if idx == infected_n - 1 else 0)
        col = danger if active else muted
        d.ellipse((nx - r, ny - r, nx + r, ny + r), fill=(col[0], col[1], col[2], 230 if active else 90), outline=(255, 255, 255, 160 if active else 40), width=2)

    badge = f"NODES INFECTED: {infected_n:02d} / {len(nodes):02d}"
    draw_text_safe(d, (x1 - 36, y1 - 36), badge, font=font_mono_safe(24, badge), fill=danger, anchor="rb")


def draw_infographic_timeline_bar(
    canvas_im: Image.Image,
    milestones: list[tuple[str, str, float]],
    t_local: float,
    dur: float,
    style: StyleBible,
    *,
    title: str = "",
    gap_badge: str = "",
    box: tuple[int, int, int, int] = (140, 175, 1780, 820),
) -> None:
    """Animated timeline with sliding playhead, stamp-popped milestone pins, and gap highlight."""
    x0, y0, x1, y1 = box
    accent = hex_to_rgb(style.palette.get("accent_primary", "#39FF6A"), (57, 255, 106))
    danger = hex_to_rgb(style.palette.get("danger", "#EB4444"), (235, 68, 68))
    text_main = hex_to_rgb(style.palette.get("text", "#EDEDE6"), (237, 237, 230))
    muted = hex_to_rgb(style.palette.get("muted", "#808A9A"), (128, 138, 154))

    draw_rgba_card(canvas_im, box, style, radius=16, alpha=230, border_color=accent)
    d = ImageDraw.Draw(canvas_im, "RGBA")
    if title:
        draw_text_in_box(d, (x0 + 36, y0 + 24, x1 - 36, y0 + 92), title, lambda sz: load_font(sz, True), fill=text_main, max_size=40, min_size=22, pad_x=10, pad_y=4)

    lx0, lx1 = x0 + 130, x1 - 130
    ly = (y0 + y1) // 2 + 25
    prog = ease_out_expo(min(1.0, t_local / max(0.8, dur * 0.65)))
    cur_lx = int(lx0 + (lx1 - lx0) * prog)

    d.line([(lx0, ly), (lx1, ly)], fill=(muted[0], muted[1], muted[2], 90), width=6)
    d.line([(lx0, ly), (cur_lx, ly)], fill=(accent[0], accent[1], accent[2], 235), width=6)

    for idx, (date_s, desc, pos) in enumerate(milestones):
        px = int(lx0 + (lx1 - lx0) * pos)
        if prog >= pos - 0.02:
            is_last = idx == len(milestones) - 1
            col = danger if is_last else accent
            d.ellipse((px - 16, ly - 16, px + 16, ly + 16), fill=col, outline=(255, 255, 255, 220), width=3)
            draw_text_in_box(d, (px - 140, ly - 105, px + 140, ly - 32), date_s, lambda sz: font_mono_safe(sz, date_s), fill=col, max_size=30, min_size=16, pad_x=6, pad_y=2)
            draw_text_in_box(d, (px - 150, ly + 32, px + 150, ly + 122), desc, lambda sz: load_font(sz, False), fill=text_main, max_size=24, min_size=15, pad_x=6, pad_y=2)

    if gap_badge and prog > 0.6:
        draw_stamp_slam(canvas_im, ((lx0 + lx1) // 2, y0 + 165), gap_badge, t_local, trigger_t=max(0.2, dur * 0.38), color=danger, angle_deg=-5.0, box_size=(300, 72))


def draw_broll_split_panel(
    rgb_frame: np.ndarray,
    headline: str,
    bullets: list[str],
    t_local: float,
    style: StyleBible,
    *,
    grade: str = "dark",
    stamp: str = "",
) -> Image.Image:
    """Dynamic asymmetric collage: 58% graded B-roll left + 42% kinetic keyword/stat panel right."""
    W, H = 1920, 1080
    bg_rgb = hex_to_rgb(style.palette.get("bg", "#07090C"), (7, 9, 12))
    accent = hex_to_rgb(style.palette.get("accent_primary", "#39FF6A"), (57, 255, 106))
    danger = hex_to_rgb(style.palette.get("danger", "#EB4444"), (235, 68, 68))
    text_main = hex_to_rgb(style.palette.get("text", "#EDEDE6"), (237, 237, 230))

    canvas = Image.new("RGB", (W, H), bg_rgb)
    # Left B-roll pane (x=48..1120, y=104..876)
    bw, bh = 1072, 772
    graded = draw_broll_graded(rgb_frame, grade=grade, out_size=(bw, bh))
    canvas.paste(graded, (48, 104))

    d = ImageDraw.Draw(canvas, "RGBA")
    bcol = danger if grade == "red_alert" else accent
    d.rounded_rectangle((46, 102, 48 + bw + 2, 104 + bh + 2), radius=10, outline=(bcol[0], bcol[1], bcol[2], 160), width=2)

    # Right kinetic panel (x=1156..1872, y=104..876)
    draw_rgba_card(canvas, (1156, 104, 1872, 876), style, radius=14, alpha=235, border_color=bcol)
    draw_text_in_box(d, (1180, 130, 1848, 250), headline, lambda sz: load_font(sz, True), fill=bcol, max_size=42, min_size=22, align="left", pad_x=10, pad_y=6)
    d.line([(1190, 260), (1838, 260)], fill=(bcol[0], bcol[1], bcol[2], 110), width=2)

    cur_y = 285
    for i, item in enumerate(bullets[:4]):
        appear = 0.15 + i * 0.45
        if t_local >= appear:
            p = ease_out_expo(min(1.0, (t_local - appear) / 0.35))
            dx = int((1.0 - p) * 28)
            box = (1186 + dx, cur_y, 1842, cur_y + 110)
            d.rounded_rectangle(box, radius=10, fill=(255, 255, 255, 14), outline=(bcol[0], bcol[1], bcol[2], 90), width=1)
            draw_text_in_box(d, box, item, lambda sz: load_font(sz, True), fill=text_main, max_size=28, min_size=16, align="left", pad_x=16, pad_y=8)
        cur_y += 126

    if stamp:
        draw_stamp_slam(canvas, (1690, 815), stamp, t_local, trigger_t=0.3, color=danger if grade == "red_alert" else accent, angle_deg=-6.0, box_size=(260, 64))
    return canvas


def apply_cut_transition(im: Image.Image, f_local: int, *, kind: str = "punch", frames: int = 5) -> Image.Image:
    """Apply fast 4-6 frame dynamic entry transition (punch zoom, whip slide, or scan flash)."""
    if f_local >= frames or frames <= 0:
        return im
    p = ease_out_expo((f_local + 1) / float(frames))
    w, h = im.size
    if kind == "punch":
        scale = 1.0 + 0.08 * (1.0 - p)
        nw, nh = int(round(w / scale)), int(round(h / scale))
        x0, y0 = (w - nw) // 2, (h - nh) // 2
        return im.crop((x0, y0, x0 + nw, y0 + nh)).resize((w, h), Image.Resampling.BILINEAR)
    if kind == "whip_left":
        shift = int(round(w * 0.12 * (1.0 - p)))
        out = Image.new("RGB", (w, h), (7, 9, 12))
        out.paste(im, (shift, 0))
        return out
    if kind == "flash":
        arr = np.asarray(im, dtype=np.float32)
        boost = (1.0 - p) * 42.0
        arr = np.clip(arr + boost, 0.0, 255.0).astype(np.uint8)
        return Image.fromarray(arr, mode="RGB")
    return im

def morph_frames(im_from: Image.Image, im_to: Image.Image, p: float) -> Image.Image:
    """HyperFrames-style morphing transition: content of the outgoing frame contracts toward
    its center while the incoming frame expands from that same center — geometry interpolates,
    nothing crossfades. `p` in [0, 1] is eased progress across the transition."""
    p = min(max(p, 0.0), 1.0)
    w, h = im_from.size
    canvas = Image.new("RGB", (w, h), (7, 9, 12))
    if p < 0.5:
        # first half: outgoing shrinks into center
        q = 1.0 - ease_out_expo(p * 2.0) * 0.55
        nw, nh = max(int(round(w * q)), 1), max(int(round(h * q)), 1)
        shrunk = im_from.resize((nw, nh), Image.Resampling.BILINEAR)
        canvas.paste(shrunk, ((w - nw) // 2, (h - nh) // 2))
    else:
        # second half: incoming grows out of the same center to full frame
        q = 0.45 + ease_out_expo((p - 0.5) * 2.0) * 0.55
        nw, nh = max(int(round(w * q)), 1), max(int(round(h * q)), 1)
        grown = im_to.resize((nw, nh), Image.Resampling.BILINEAR)
        canvas.paste(grown, ((w - nw) // 2, (h - nh) // 2))
    return canvas


def apply_morph_transition(im_from: Image.Image, im_to: Image.Image, f_local: int, *, frames: int = 6) -> Image.Image:
    """Frame-indexed morph driver matching apply_cut_transition's calling convention."""
    if frames <= 0:
        return im_to
    return morph_frames(im_from, im_to, ease_out_expo(min((f_local + 1) / float(frames), 1.0)))

