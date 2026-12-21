"""Local eased RGBA motion-insert plate renderer & compositor (DES-85).

Implements the 8 spoken-idea insert archetypes plus `lower_third` and `end_card` using pure
Pillow + FFmpeg (no font redistribution; discovers OS fonts via `fc-match` with safe fallback).
Follows DES-84 choreography rules: reading hold `0.6 + 0.25 * words`, role minimums,
MD3 Emphasized entrance (`ease-out`), and MD3 Accelerate exit (~71% of entrance duration).
Encodes straight-alpha ProRes 4444 (`yuva444p10le`) `.mov` plates and composites with BT.709 tags.
"""
from functools import lru_cache
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from typing import Literal, cast

from PIL import Image, ImageDraw, ImageFont

from postproduction.errors import ContractError
from postproduction.finish_ops import (
    OpResult,
    _BT709,  # pyright: ignore[reportPrivateUsage]
    _audio_codec,  # pyright: ignore[reportPrivateUsage]
    _even,  # pyright: ignore[reportPrivateUsage]
    _has_audio,  # pyright: ignore[reportPrivateUsage]
    _probe_streams,  # pyright: ignore[reportPrivateUsage]
    _require_file,  # pyright: ignore[reportPrivateUsage]
    _result,  # pyright: ignore[reportPrivateUsage]
    _run,  # pyright: ignore[reportPrivateUsage]
    _size,  # pyright: ignore[reportPrivateUsage]
    intermediate_pix_fmt,
    intermediate_video_codec,
    sha256_file,
)

InsertAnchor = Literal["auto", "top", "bottom"]

InsertArchetype = Literal[
    "stat_counter",
    "keyword",
    "checklist",
    "chat_bubbles",
    "search_bar",
    "proof_card",
    "icon_card",
    "quote_card",
    "lower_third",
    "end_card",
]

ROLE_MIN_HOLD_S: dict[str, float] = {
    "stat_counter": 1.0,
    "keyword": 1.0,
    "checklist": 1.0,
    "chat_bubbles": 1.0,
    "search_bar": 1.0,
    "proof_card": 1.0,
    "icon_card": 1.0,
    "quote_card": 1.0,
    "lower_third": 3.0,
    "end_card": 2.0,
}

ENTRANCE_S = 0.28
EXIT_S = 0.20  # ~71% of entrance per DES-84 asymmetry rule

_FONT_FALLBACK_PATHS = (
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
)


def _count_words(text: str) -> int:
    return len([w for w in text.replace("|", " ").split() if w.strip()])


def required_hold_s(
    archetype: InsertArchetype,
    title: str,
    subtitle: str = "",
    items: tuple[str, ...] = (),
) -> float:
    """DES-84 reading-hold rule: `max(role_min, 0.6 + 0.25 * words)` (entrance excluded)."""
    words = _count_words(title) + _count_words(subtitle) + sum(_count_words(i) for i in items)
    return round(max(ROLE_MIN_HOLD_S.get(archetype, 1.0), 0.6 + 0.25 * words), 2)


def _parse_hex_rgb(hex_color: str) -> tuple[int, int, int]:
    cleaned = hex_color.strip().lstrip("#")
    if len(cleaned) != 6:
        raise ContractError("spec", f"accent_hex must be #RRGGBB, got {hex_color!r}")
    try:
        return (int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))
    except ValueError as exc:
        raise ContractError("spec", f"invalid accent_hex: {hex_color!r}") from exc


@lru_cache(maxsize=32)
def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    fc = shutil.which("fc-match")
    if fc is not None:
        try:
            done = subprocess.run(
                [fc, "-f", "%{file}", "sans-serif:weight=bold:lang=ko"],
                capture_output=True, text=True, check=False, timeout=5,
            )
            cand = done.stdout.strip()
            if cand and Path(cand).is_file():
                return ImageFont.truetype(cand, size=size)
        except (OSError, subprocess.TimeoutExpired):
            pass
    for path_s in _FONT_FALLBACK_PATHS:
        if Path(path_s).is_file():
            try:
                return ImageFont.truetype(path_s, size=size)
            except OSError:
                continue
    return ImageFont.load_default(size=size)


def _bezier_axis(u: float, p1: float, p2: float) -> float:
    inv = 1.0 - u
    return (3.0 * inv * inv * u * p1) + (3.0 * inv * u * u * p2) + (u * u * u)


def _cubic_bezier_y(t: float, x1: float, y1: float, x2: float, y2: float) -> float:
    if t <= 0.0:
        return 0.0
    if t >= 1.0:
        return 1.0
    lo, hi = 0.0, 1.0
    u = t
    for _ in range(14):
        u = 0.5 * (lo + hi)
        x = _bezier_axis(u, x1, x2)
        if x < t:
            lo = u
        else:
            hi = u
    return _bezier_axis(u, y1, y2)


def _ease_progress(t_s: float, duration_s: float) -> tuple[float, float]:
    """Return `(alpha_factor, slide_px_factor)` using MD3 Emphasized enter and Accelerate exit."""
    ent = min(ENTRANCE_S, duration_s * 0.35)
    ext = min(EXIT_S, duration_s * 0.25)
    if t_s < ent:
        p = _cubic_bezier_y(t_s / max(ent, 1e-4), 0.05, 0.7, 0.1, 1.0)
        return (max(0.0, min(1.0, p)), 1.0 - p)
    if t_s > duration_s - ext:
        u = (t_s - (duration_s - ext)) / max(ext, 1e-4)
        p = _cubic_bezier_y(u, 0.3, 0.0, 1.0, 1.0)
        return (max(0.0, min(1.0, 1.0 - p)), -0.6 * p)
    return (1.0, 0.0)


def insert_bounding_box(
    archetype: InsertArchetype,
    *,
    width: int,
    height: int,
    items_count: int = 0,
    anchor: InsertAnchor = "auto",
) -> tuple[int, int, int, int]:
    """Compute exact settled `(x0, y0, x1, y1)` pixel box for an insert card."""
    if archetype == "end_card":
        return (0, 0, width, height)
    scale = min(width, height) / 1080.0
    is_vertical = height > width
    pad_x = int(width * (0.08 if is_vertical else 0.06))
    card_w = min(int(width * (0.80 if is_vertical else 0.44)), int(760 * scale))
    card_h = int(170 * scale)
    if archetype in ("checklist", "chat_bubbles") and items_count > 0:
        card_h = int((110 + 48 * min(4, items_count)) * scale)
    elif archetype == "quote_card":
        card_h = int(200 * scale)

    use_bottom = anchor == "bottom" or (anchor == "auto" and archetype == "lower_third")
    if use_bottom:
        y0 = int(height * (0.64 if is_vertical else 0.72))
    elif is_vertical:
        y0 = int(height * 0.18)
    else:
        y0 = int(height * 0.14)
    x0 = pad_x
    x1 = min(width - int(width * 0.06), x0 + card_w)
    y1 = min(height - int(height * 0.06), y0 + card_h)
    return (x0, y0, x1, y1)


def _animate_stat_title(title: str, progress_u: float) -> str:
    if progress_u >= 0.45:
        return title
    # Prefer metric numbers (%, 배, x, 원, 달러, 만, 억, 조, 점, 건, 명, 개, K, M, B, +) and skip 4-digit years (e.g. 2026년)
    unit_matches = [
        m for m in re.finditer(r"([+-]?)(\d[\d,]*(?:\.\d+)?)(?=\s*(?:%|배|[xX]|원|달러|만|억|조|점|건|명|개|[KMB]\b|\+))", title)
    ]
    if unit_matches:
        m = unit_matches[0]
    else:
        non_year = [
            m for m in re.finditer(r"([+-]?)(\d[\d,]*(?:\.\d+)?)", title)
            if not re.match(r"^(?:19|20)\d{2}\s*년", title[m.start():])
        ]
        m = non_year[-1] if non_year else re.search(r"([+-]?)(\d[\d,]*(?:\.\d+)?)", title)
    if m is None:
        return title
    prefix = title[: m.start()]
    sign, num_raw = m.group(1), m.group(2)
    suffix = title[m.end():]
    target = float(num_raw.replace(",", ""))
    p = max(0.0, min(1.0, progress_u / 0.45))
    eased = 1.0 - (1.0 - p) ** 3
    cur = target * eased
    has_comma = "," in num_raw
    if "." in num_raw:
        dec = len(num_raw.split(".", 1)[1])
        formatted = f"{cur:,.{dec}f}" if has_comma else f"{cur:.{dec}f}"
    else:
        iv = int(round(cur))
        formatted = f"{iv:,d}" if has_comma else f"{iv:d}"
    return f"{prefix}{sign}{formatted}{suffix}"


def _fit_font_and_lines(draw: ImageDraw.ImageDraw, text: str, base_size: int, max_px: int, *, min_size: int = 16) -> tuple[ImageFont.FreeTypeFont | ImageFont.ImageFont, str]:
    """Shrink or wrap text so long CJK titles never overflow their card boundary (DES-88)."""
    size = base_size
    while size >= min_size:
        fnt = _load_font(size)
        if draw.textlength(text, font=fnt) <= max_px:
            return fnt, text
        size -= 4
    fnt = _load_font(min_size)
    if draw.textlength(text, font=fnt) <= max_px:
        return fnt, text
    lines: list[str] = []
    cur = ""
    for ch in text:
        cand = cur + ch
        if cur and draw.textlength(cand, font=fnt) > max_px:
            lines.append(cur)
            cur = ch
            if len(lines) >= 2:
                break
        else:
            cur = cand
    if cur and len(lines) < 2:
        lines.append(cur)
    return fnt, "\n".join(lines[:2])


def _draw_insert_card(
    archetype: InsertArchetype,
    *,
    title: str,
    subtitle: str,
    items: tuple[str, ...],
    width: int,
    height: int,
    accent: tuple[int, int, int],
    alpha_f: float,
    slide_f: float,
    progress_u: float = 1.0,
    anchor: InsertAnchor = "auto",
) -> Image.Image:
    base = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    if alpha_f <= 0.005:
        return base

    draw = ImageDraw.Draw(base, "RGBA")
    scale = min(width, height) / 1080.0
    title_font = _load_font(max(18, int(round(44 * scale))))
    sub_font = _load_font(max(14, int(round(28 * scale))))
    big_font = _load_font(max(24, int(round(68 * scale))))
    a_bg = int(round(225 * alpha_f))
    a_fg = int(round(255 * alpha_f))
    a_sub = int(round(205 * alpha_f))
    fg = (248, 250, 252, a_fg)
    sub_fg = (203, 213, 225, a_sub)
    acc = (accent[0], accent[1], accent[2], a_fg)
    bg = (15, 23, 42, a_bg)
    offset_y = int(round(42 * scale * slide_f))

    if archetype == "end_card":
        draw.rectangle([(0, 0), (width, height)], fill=(10, 14, 24, int(round(245 * alpha_f))))
        cx, cy = width // 2, height // 2 + offset_y
        bar_w = int(width * 0.16)
        draw.rounded_rectangle([(cx - bar_w // 2, cy - int(72 * scale)), (cx + bar_w // 2, cy - int(62 * scale))], radius=4, fill=acc)
        draw.text((cx, cy - int(20 * scale)), title, fill=fg, font=big_font, anchor="mm")
        if subtitle:
            draw.text((cx, cy + int(56 * scale)), subtitle, fill=sub_fg, font=sub_font, anchor="mm")
        return base

    bx0, by0, bx1, by1 = insert_bounding_box(
        archetype, width=width, height=height, items_count=len(items), anchor=anchor,
    )
    x0, y0, x1, y1 = bx0, by0 + offset_y, bx1, by1 + offset_y
    radius = max(8, int(20 * scale))
    draw.rounded_rectangle([(x0, y0), (x1, y1)], radius=radius, fill=bg, outline=(255, 255, 255, int(48 * alpha_f)), width=max(1, int(2 * scale)))

    if archetype == "search_bar":
        full_q = title[:48]
        if progress_u >= 0.40:
            shown = full_q
            show_cursor = False
        else:
            chars = max(1, int(round(len(full_q) * (progress_u / 0.40))))
            shown = full_q[:chars]
            show_cursor = int(progress_u * 20.0) % 2 == 0
        draw.ellipse([(x0 + int(24 * scale), y0 + int(58 * scale)), (x0 + int(62 * scale), y0 + int(96 * scale))], outline=acc, width=max(2, int(4 * scale)))
        draw.text((x0 + int(84 * scale), (y0 + y1) // 2), shown, fill=fg, font=sub_font, anchor="lm")
        if show_cursor:
            tw = draw.textlength(shown, font=sub_font)
            cx_cur = int(x0 + int(86 * scale) + tw)
            draw.rectangle([(cx_cur, (y0 + y1) // 2 - int(18 * scale)), (cx_cur + max(2, int(3 * scale)), (y0 + y1) // 2 + int(18 * scale))], fill=acc)
        return base

    draw.rounded_rectangle([(x0, y0 + int(18 * scale)), (x0 + max(6, int(10 * scale)), y1 - int(18 * scale))], radius=4, fill=acc)
    tx = x0 + int(34 * scale)

    if archetype == "stat_counter":
        shown_stat = _animate_stat_title(title, progress_u)
        draw.text((tx, y0 + int(64 * scale)), shown_stat, fill=acc, font=big_font, anchor="lm")
        if subtitle:
            draw.text((tx, y0 + int(126 * scale)), subtitle, fill=sub_fg, font=sub_font, anchor="lm")
    elif archetype == "checklist":
        draw.text((tx, y0 + int(42 * scale)), title, fill=fg, font=title_font, anchor="lm")
        for idx, item in enumerate(items[:4]):
            delay_u = 0.08 * idx
            item_p = max(0.0, min(1.0, (progress_u - delay_u) / 0.16)) if progress_u < 0.99 else 1.0
            if item_p <= 0.01:
                continue
            item_dy = int(round(12 * scale * (1.0 - item_p)))
            ia_fg = int(round(a_sub * item_p))
            ia_acc = int(round(a_fg * item_p))
            iy = y0 + int((96 + 44 * idx) * scale) + item_dy
            draw.rounded_rectangle([(tx, iy - int(12 * scale)), (tx + int(24 * scale), iy + int(12 * scale))], radius=4, fill=(accent[0], accent[1], accent[2], ia_acc))
            draw.text((tx + int(38 * scale), iy), item, fill=(203, 213, 225, ia_fg), font=sub_font, anchor="lm")
    elif archetype == "chat_bubbles":
        draw.text((tx, y0 + int(38 * scale)), title, fill=acc, font=sub_font, anchor="lm")
        for idx, msg in enumerate(items[:4]):
            delay_u = 0.09 * idx
            item_p = max(0.0, min(1.0, (progress_u - delay_u) / 0.16)) if progress_u < 0.99 else 1.0
            if item_p <= 0.01:
                continue
            item_dy = int(round(14 * scale * (1.0 - item_p)))
            ia_bg = int(round(a_bg * item_p))
            ia_fg = int(round(a_fg * item_p))
            iy = y0 + int((88 + 46 * idx) * scale) + item_dy
            draw.rounded_rectangle([(tx, iy - int(16 * scale)), (x1 - int(28 * scale), iy + int(18 * scale))], radius=10, fill=(30, 41, 59, ia_bg))
            draw.text((tx + int(16 * scale), iy), msg, fill=(248, 250, 252, ia_fg), font=sub_font, anchor="lm")
    elif archetype == "quote_card":
        qf, qtxt = _fit_font_and_lines(draw, f"“{title}”", max(18, int(round(44 * scale))), max(80, x1 - tx - int(28 * scale)))
        draw.multiline_text((tx, y0 + int(76 * scale)), qtxt, fill=fg, font=qf, anchor="lm")
        if subtitle:
            draw.text((tx, y0 + int(146 * scale)), f"— {subtitle}", fill=acc, font=sub_font, anchor="lm")
    elif archetype == "icon_card":
        badge_r = max(16, int(28 * scale))
        bcx, bcy = tx + badge_r, (y0 + y1) // 2
        draw.ellipse([(bcx - badge_r, bcy - badge_r), (bcx + badge_r, bcy + badge_r)], fill=acc)
        draw.ellipse([(bcx - badge_r // 2, bcy - badge_r // 2), (bcx + badge_r // 2, bcy + badge_r // 2)], outline=bg, width=max(2, int(3 * scale)))
        itx = bcx + badge_r + int(18 * scale)
        tf, ttxt = _fit_font_and_lines(draw, title, max(18, int(round(44 * scale))), max(80, x1 - itx - int(28 * scale)))
        draw.multiline_text((itx, y0 + int(62 * scale)), ttxt, fill=fg, font=tf, anchor="lm")
        if subtitle:
            draw.text((itx, y0 + int(122 * scale)), subtitle, fill=sub_fg, font=sub_font, anchor="lm")
    elif archetype == "proof_card":
        tag_h = max(20, int(28 * scale))
        tag_w = max(84, int(116 * scale))
        draw.rounded_rectangle([(tx, y0 + int(18 * scale)), (tx + tag_w, y0 + int(18 * scale) + tag_h)], radius=6, fill=acc)
        draw.text((tx + tag_w // 2, y0 + int(18 * scale) + tag_h // 2), "VERIFIED", fill=bg, font=_load_font(max(11, int(16 * scale))), anchor="mm")
        tf, ttxt = _fit_font_and_lines(draw, title, max(18, int(round(44 * scale))), max(80, x1 - tx - int(28 * scale)))
        draw.multiline_text((tx, y0 + int(82 * scale)), ttxt, fill=fg, font=tf, anchor="lm")
        if subtitle:
            draw.text((tx, y0 + int(138 * scale)), subtitle, fill=sub_fg, font=sub_font, anchor="lm")
    else:
        tf, ttxt = _fit_font_and_lines(draw, title, max(18, int(round(44 * scale))), max(80, x1 - tx - int(28 * scale)))
        draw.multiline_text((tx, y0 + int(62 * scale)), ttxt, fill=fg, font=tf, anchor="lm")
        if subtitle:
            draw.text((tx, y0 + int(122 * scale)), subtitle, fill=sub_fg, font=sub_font, anchor="lm")
    return base


def _probe_fps_int(path: Path, ffprobe: str = "ffprobe") -> int:
    probe = _probe_streams(path, ffprobe)
    streams = cast(list[dict[str, object]], probe.get("streams", []))
    videos = [s for s in streams if s.get("codec_type") == "video"]
    if not videos:
        return 24
    raw = str(videos[0].get("avg_frame_rate") or videos[0].get("r_frame_rate") or "24/1")
    if "/" in raw:
        n_s, d_s = raw.split("/", 1)
        den = float(d_s)
        return max(1, round(float(n_s) / den)) if den > 0 else 24
    return max(1, round(float(raw)))


def render_motion_insert(
    dst: Path,
    *,
    archetype: InsertArchetype,
    title: str,
    subtitle: str = "",
    items: tuple[str, ...] = (),
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
    duration_s: float | None = None,
    accent_hex: str = "#38bdf8",
    anchor: InsertAnchor = "auto",
    allow_short_hold: bool = False,
    source_sha256: str | None = None,
    ffmpeg: str = "ffmpeg",
) -> OpResult:
    """Render an eased straight-alpha ProRes 4444 `.mov` motion-insert plate (or `.png` preview)."""
    if not title.strip():
        raise ContractError("spec", "motion insert requires a non-empty title")
    accent = _parse_hex_rgb(accent_hex)
    min_hold = required_hold_s(archetype, title, subtitle, items)
    eff_dur = min_hold if duration_s is None else duration_s
    if not allow_short_hold and eff_dur + 1e-6 < min_hold:
        raise ContractError(
            "readability",
            f"{archetype} duration {eff_dur:.2f}s below DES-84 reading-hold minimum {min_hold:.2f}s",
        )
    out_w, out_h = _even(float(width)), _even(float(height))
    ext = dst.suffix.lower()
    if ext not in (".mov", ".png"):
        raise ContractError("format", "render_motion_insert output must be .mov (ProRes 4444 alpha) or .png")

    if ext == ".png":
        img = _draw_insert_card(
            archetype, title=title, subtitle=subtitle, items=items,
            width=out_w, height=out_h, accent=accent, alpha_f=1.0, slide_f=0.0,
            progress_u=1.0, anchor=anchor,
        )
        img.save(dst, "PNG")
        digest = sha256_file(dst)
        return OpResult(
            op="render_insert", input_sha256=source_sha256 or digest, output_sha256=digest,
            command=("pillow", archetype),
            measurements={"width": float(out_w), "height": float(out_h), "frames": 1.0, "duration_s": round(eff_dur, 4)},
            details={"archetype": archetype, "alpha": "straight_rgba", "anchor": anchor},
        )

    frames = max(2, round(eff_dur * fps))
    denom = max(1, frames - 1)
    with tempfile.TemporaryDirectory() as tmpdir:
        tdir = Path(tmpdir)
        for i in range(frames):
            t_s = i / fps
            progress_u = min(1.0, t_s / 0.85) if eff_dur > 1.8 else (i / denom)
            alpha_f, slide_f = _ease_progress(t_s, eff_dur)
            frame = _draw_insert_card(
                archetype, title=title, subtitle=subtitle, items=items,
                width=out_w, height=out_h, accent=accent, alpha_f=alpha_f, slide_f=slide_f,
                progress_u=progress_u, anchor=anchor,
            )
            frame.save(tdir / f"f_{i:05d}.png", "PNG")
        cmd = [
            ffmpeg, "-hide_banner", "-nostats", "-y",
            "-framerate", str(fps), "-i", str(tdir / "f_%05d.png"),
            "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le",
            "-alpha_bits", "16", "-frames:v", str(frames), str(dst),
        ]
        _ = _run(cmd)
    out_sha = sha256_file(dst)
    return OpResult(
        op="render_insert", input_sha256=source_sha256 or out_sha, output_sha256=out_sha,
        command=tuple(cmd),
        measurements={
            "width": float(out_w), "height": float(out_h),
            "frames": float(frames), "fps": float(fps), "duration_s": round(eff_dur, 4),
        },
        details={"archetype": archetype, "alpha": "prores4444_yuva444p10le", "anchor": anchor},
    )


def composite_motion_insert(
    src: Path,
    dst: Path,
    *,
    archetype: InsertArchetype,
    title: str,
    subtitle: str = "",
    items: tuple[str, ...] = (),
    start_s: float = 0.0,
    duration_s: float | None = None,
    accent_hex: str = "#38bdf8",
    anchor: InsertAnchor = "auto",
    allow_short_hold: bool = False,
    ffmpeg: str = "ffmpeg",
) -> OpResult:
    """Render an eased alpha plate matched to `src` and composite it over `[start_s, start_s + duration_s]`."""
    _require_file(src)
    w, h = _size(src)
    fps = _probe_fps_int(src)
    min_hold = required_hold_s(archetype, title, subtitle, items)
    eff_dur = min_hold if duration_s is None else duration_s
    end_s = start_s + eff_dur
    has_aud = _has_audio(src)
    maps = ["-map", "[v]", *(["-map", "0:a:0"] if has_aud else [])]
    audio_args = _audio_codec(dst) if has_aud else ["-an"]
    pix_fmt = intermediate_pix_fmt(dst)

    with tempfile.TemporaryDirectory() as tmpdir:
        plate = Path(tmpdir) / "insert.mov"
        _ = render_motion_insert(
            plate, archetype=archetype, title=title, subtitle=subtitle, items=items,
            width=w, height=h, fps=fps, duration_s=eff_dur, accent_hex=accent_hex,
            anchor=anchor, allow_short_hold=allow_short_hold, ffmpeg=ffmpeg,
        )
        fc = (
            f"[1:v]setpts=PTS-STARTPTS+{start_s:.6f}/TB[ov];"
            + f"[0:v][ov]overlay=0:0:enable='between(t,{start_s:.6f},{end_s:.6f})':eof_action=pass,"
            + f"{_BT709},format={pix_fmt}[v]"
        )
        cmd = [
            ffmpeg, "-hide_banner", "-nostats", "-y",
            "-i", str(src), "-i", str(plate),
            "-filter_complex", fc, *maps,
            *intermediate_video_codec(dst, crf=14),
            "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv",
            *audio_args, str(dst),
        ]
        _ = _run(cmd)
    res = _result("composite_insert", src, dst, cmd, {
        "width": float(w), "height": float(h),
        "start_s": round(start_s, 4), "duration_s": round(eff_dur, 4),
    })
    return res.model_copy(update={"details": {"archetype": archetype, "anchor": anchor}})
