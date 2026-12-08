"""Load genre-adaptive STYLE_BIBLE.yaml configs, easing functions, emoji guards, and Pillow 12+ text helpers."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import yaml
from PIL import ImageDraw, ImageFont

PRESETS_DIR = Path(__file__).resolve().parent / "presets"

# Matches common Unicode emoji ranges that break Korean fonts into missing-glyph boxes
_EMOJI_RE = re.compile(
    "["
    "\U0001F300-\U0001F9FF"
    "\U0001FA00-\U0001FAFF"
    "\U00002600-\U000027BF"
    "\U0001F1E0-\U0001F1FF"
    "]+"
)


def ease_out_expo(t: float) -> float:
    t = max(0.0, min(1.0, float(t)))
    return 1.0 if t >= 1.0 else 1.0 - math.pow(2.0, -10.0 * t)


def ease_out_quart(t: float) -> float:
    t = max(0.0, min(1.0, float(t)))
    return 1.0 - math.pow(1.0 - t, 4)


def ease_in_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, float(t)))
    return 4 * t * t * t if t < 0.5 else 1.0 - math.pow(-2 * t + 2, 3) / 2.0


def ease_out_back(t: float) -> float:
    t = max(0.0, min(1.0, float(t)))
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * math.pow(t - 1.0, 3) + c1 * math.pow(t - 1.0, 2)


def ease_in_expo(t: float) -> float:
    """Asymmetric fast-exit curve (GUIDE §6: out: 0.4s expo.in)."""
    t = max(0.0, min(1.0, float(t)))
    return 0.0 if t <= 0.0 else math.pow(2.0, 10.0 * t - 10.0)


def ease_out_elastic(t: float) -> float:
    """Elastic overshoot curve for kinetic badges/callouts."""
    t = max(0.0, min(1.0, float(t)))
    if t <= 0.0:
        return 0.0
    if t >= 1.0:
        return 1.0
    c4 = (2.0 * math.pi) / 3.0
    return math.pow(2.0, -10.0 * t) * math.sin((t * 10.0 - 0.75) * c4) + 1.0


def ease_spring(t: float, damping: float = 0.65, freq: float = 2.2) -> float:
    """Damped spring curve for subtle bounce without harsh oscillation."""
    t = max(0.0, min(1.0, float(t)))
    if t <= 0.0:
        return 0.0
    if t >= 1.0:
        return 1.0
    decay = math.exp(-6.0 * max(0.1, damping) * t)
    return 1.0 - decay * math.cos(2.0 * math.pi * freq * t)


EASING_FUNCTIONS: dict[str, Callable[[float], float]] = {
    "ease_out_expo": ease_out_expo,
    "ease_out_quart": ease_out_quart,
    "ease_in_out_cubic": ease_in_out_cubic,
    "ease_out_back": ease_out_back,
    "ease_in_expo": ease_in_expo,
    "ease_out_elastic": ease_out_elastic,
    "ease_spring": ease_spring,
}


def check_no_emojis(text: str) -> list[str]:
    """Return any forbidden emoji matches that would render as broken boxes in Korean fonts."""
    return _EMOJI_RE.findall(text)


def draw_text_safe(
    draw: ImageDraw.ImageDraw,
    xy: tuple[float, float],
    text: str,
    *,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    fill: Any,
    anchor: str | None = None,
    spacing: int = 8,
    align: str = "left",
) -> None:
    """Pillow 12+ safe text drawer with accurate multiline anchor placement (mm/ma/lm/rm/la)."""
    if "\n" in text:
        eff_align = "center" if (anchor and anchor.startswith("m")) else ("right" if (anchor and anchor.startswith("r")) else align)
        bbox = draw.multiline_textbbox((0, 0), text, font=font, spacing=spacing, align=eff_align)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        x, y = float(xy[0]), float(xy[1])
        if anchor:
            h_anc, v_anc = anchor[0], anchor[1] if len(anchor) > 1 else "a"
            if h_anc == "m":
                x -= tw / 2.0
            elif h_anc == "r":
                x -= tw
            if v_anc == "m":
                y -= th / 2.0
            elif v_anc in ("b", "d", "s"):
                y -= th
        draw.multiline_text((x - bbox[0], y - bbox[1]), text, font=font, fill=fill, spacing=spacing, align=eff_align)
    else:
        kwargs: dict[str, Any] = {"font": font, "fill": fill}
        if anchor:
            kwargs["anchor"] = anchor
        draw.text(xy, text, **kwargs)


def _wrap_to_pixel_width(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    max_w: float,
) -> str:
    """Wrap text (preserving explicit newlines) so no rendered line exceeds max_w pixels."""
    out_lines: list[str] = []
    for raw_para in text.split("\n"):
        para = raw_para.strip()
        if not para:
            out_lines.append("")
            continue
        words = para.split(" ")
        cur = ""
        for w in words:
            cand = f"{cur} {w}".strip() if cur else w
            if draw.textlength(cand, font=font) <= max_w:
                cur = cand
            else:
                if cur:
                    out_lines.append(cur)
                # Break single overlong token by character if needed
                if draw.textlength(w, font=font) <= max_w:
                    cur = w
                else:
                    chunk = ""
                    for ch in w:
                        if chunk and draw.textlength(chunk + ch, font=font) > max_w:
                            out_lines.append(chunk)
                            chunk = ch
                        else:
                            chunk += ch
                    cur = chunk
        if cur:
            out_lines.append(cur)
    return "\n".join(out_lines)


def draw_text_in_box(
    draw: ImageDraw.ImageDraw,
    box: tuple[float, float, float, float],
    text: str,
    font_factory: Callable[[int], ImageFont.FreeTypeFont | ImageFont.ImageFont],
    *,
    fill: Any,
    max_size: int = 44,
    min_size: int = 18,
    pad_x: int = 20,
    pad_y: int = 16,
    align: str = "center",
    valign: str = "middle",
    spacing: int = 8,
) -> tuple[int, tuple[float, float, float, float]]:
    """Auto-wrap and dynamically shrink font size so text NEVER overflows `box`.

    Returns (chosen_font_size, actual_rendered_bbox).
    """
    x0, y0, x1, y1 = box
    inner_w = max(20.0, (x1 - x0) - 2 * pad_x)
    inner_h = max(20.0, (y1 - y0) - 2 * pad_y)

    chosen_size = min_size
    chosen_font = font_factory(min_size)
    chosen_wrapped = text
    chosen_bbox = (0.0, 0.0, 0.0, 0.0)

    for sz in range(max_size, min_size - 1, -2):
        fnt = font_factory(sz)
        wrapped = _wrap_to_pixel_width(draw, text, fnt, inner_w)
        bb = draw.multiline_textbbox((0, 0), wrapped, font=fnt, spacing=spacing, align=align)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        chosen_size, chosen_font, chosen_wrapped, chosen_bbox = sz, fnt, wrapped, bb
        if tw <= inner_w + 1.0 and th <= inner_h + 1.0:
            break

    tw = chosen_bbox[2] - chosen_bbox[0]
    th = chosen_bbox[3] - chosen_bbox[1]
    if align == "center":
        tx = x0 + pad_x + (inner_w - tw) / 2.0
    elif align == "right":
        tx = x1 - pad_x - tw
    else:
        tx = x0 + pad_x

    if valign == "middle":
        ty = y0 + pad_y + (inner_h - th) / 2.0
    elif valign == "bottom":
        ty = y1 - pad_y - th
    else:
        ty = y0 + pad_y

    draw.multiline_text(
        (tx - chosen_bbox[0], ty - chosen_bbox[1]),
        chosen_wrapped,
        font=chosen_font,
        fill=fill,
        spacing=spacing,
        align=align,
    )
    return chosen_size, (tx, ty, tx + tw, ty + th)


@dataclass(frozen=True)
class StyleBible:
    name: str
    genre: str
    sfx_pack: str
    easing_name: str
    target_cut_cv_min: float
    palette: dict[str, str]
    typography: dict[str, Any]
    safe_zones: dict[str, Any]

    @property
    def easing(self) -> Callable[[float], float]:
        return EASING_FUNCTIONS.get(self.easing_name, ease_out_expo)


def load_style_bible(source: str | Path) -> StyleBible:
    """Load a StyleBible from a YAML file path or a built-in preset name (e.g. 'ai_tech_explainer')."""
    p = Path(source)
    if not p.exists():
        candidate = PRESETS_DIR / f"{source}.yaml"
        if candidate.exists():
            p = candidate
        else:
            raise FileNotFoundError(f"StyleBible not found: {source}")
    data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    return StyleBible(
        name=str(data.get("name", p.stem)),
        genre=str(data.get("genre", "explainer")),
        sfx_pack=str(data.get("sfx_pack", "tech_editorial")),
        easing_name=str(data.get("easing", "ease_out_expo")),
        target_cut_cv_min=float(data.get("target_cut_cv_min", 0.22)),
        palette=dict(data.get("palette") or {}),
        typography=dict(data.get("typography") or {}),
        safe_zones=dict(data.get("safe_zones") or {}),
    )
