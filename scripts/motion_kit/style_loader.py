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


EASING_FUNCTIONS: dict[str, Callable[[float], float]] = {
    "ease_out_expo": ease_out_expo,
    "ease_out_quart": ease_out_quart,
    "ease_in_out_cubic": ease_in_out_cubic,
    "ease_out_back": ease_out_back,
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
    spacing: int = 6,
    align: str = "left",
) -> None:
    """Pillow 12+ safe text drawer: branches multiline strings away from `anchor=` ValueError."""
    if "\n" in text:
        draw.multiline_text(xy, text, font=font, fill=fill, spacing=spacing, align=align)
    else:
        kwargs: dict[str, Any] = {"font": font, "fill": fill}
        if anchor:
            kwargs["anchor"] = anchor
        draw.text(xy, text, **kwargs)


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
