"""Theme-swappable, genre-adaptive 30fps motion, rhythm linting, SFX, and forced-alignment caption kit."""

from .style_loader import StyleBible, load_style_bible, check_no_emojis, draw_text_safe, EASING_FUNCTIONS
from .rhythm_linter import lint_rhythm_sheet
from .sfx_engine import build_sfx_track, load_sfx_grammar, extract_silence_windows, build_bgm_silence_filter
from .forced_captions import align_clauses_to_wav, check_clauses_no_emoji, export_ass
from .primitives import (
    hex_to_rgb,
    load_wav_envelope,
    make_backdrop,
    draw_rgba_card,
    draw_monitor_inset,
    draw_single_headline_hud,
)

__all__ = [
    "StyleBible",
    "load_style_bible",
    "check_no_emojis",
    "draw_text_safe",
    "EASING_FUNCTIONS",
    "lint_rhythm_sheet",
    "build_sfx_track",
    "load_sfx_grammar",
    "extract_silence_windows",
    "build_bgm_silence_filter",
    "align_clauses_to_wav",
    "check_clauses_no_emoji",
    "export_ass",
    "hex_to_rgb",
    "load_wav_envelope",
    "make_backdrop",
    "draw_rgba_card",
    "draw_monitor_inset",
    "draw_single_headline_hud",
]
