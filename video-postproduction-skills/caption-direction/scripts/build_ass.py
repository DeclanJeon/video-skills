#!/usr/bin/env python3
"""자막 ASS 생성기 — 실측 프로필 33종 기반.

정본 프로필과 검증 규칙은 caption_design.profiles 를 공유한다.

사용:
    python3 build_ass.py cues.json out.ass --profile shorts-ko-impact-vo --mode vo
    python3 build_ass.py cues.json out.ass --profile longform-ko-tech-scrim
    python3 build_ass.py --list-profiles
"""
from __future__ import annotations

import argparse
from dataclasses import replace
import json
import sys
from pathlib import Path
from typing import Any, Literal

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parent / "assets"
if str(ASSETS) not in sys.path:
    sys.path.insert(0, str(ASSETS))

from caption_design.motion_presets import MotionPreset, load_motion_preset  # noqa: E402
from caption_design.profiles import (  # noqa: E402
    CaptionStyleProfile,
    extract_page_emphasis,
    list_profiles,
    load_profile,
    normalize_emphasis,
    validate_pages,
)


def hex_to_ass_style(h: str, alpha_hex: str = "00") -> str:
    """Style-line ASS color (`&HAABBGGRR`, no trailing &)."""
    h = h.lstrip("#")
    r, g, b = h[0:2], h[2:4], h[4:6]
    return f"&H{alpha_hex}{b}{g}{r}".upper()


def hex_to_ass_tag(h: str) -> str:
    """Inline override ASS color (`&H00BBGGRR&`, with mandatory trailing &)."""
    h = h.lstrip("#")
    r, g, b = h[0:2], h[2:4], h[4:6]
    return f"&H00{b}{g}{r}&".upper()


def opacity_to_ass_alpha(opacity: float) -> str:
    """Convert 0.0 (transparent) .. 1.0 (opaque) into ASS alpha byte (FF..00)."""
    alpha = max(0, min(255, round((1.0 - opacity) * 255)))
    return f"{alpha:02X}"


def ass_time(t: float) -> str:
    cs = round(t * 100)
    h = cs // 360000
    m = (cs // 6000) % 60
    s = (cs // 100) % 60
    rem = cs % 100
    return f"{h}:{m:02d}:{s:02d}.{rem:02d}"


def apply_emphasis(line: str, emphs: list[str], accent_tag: str, fill_tag: str) -> str:
    """Apply up to N non-overlapping inline ASS color tags safely."""
    if not emphs:
        return line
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
        return line
    spans.sort()
    parts: list[str] = []
    cursor = 0
    for s, e in spans:
        if s > cursor:
            parts.append(line[cursor:s])
        parts.append(f"{{\\c{accent_tag}}}{line[s:e]}{{\\c{fill_tag}}}")
        cursor = e
    if cursor < len(line):
        parts.append(line[cursor:])
    return "".join(parts)


def build_motion_tags(
    motion: MotionPreset | None,
    *,
    an: int,
    cx: int,
    cy: int,
    w: int,
    h: int,
    fade_ms: int,
    band_range: tuple[float, float],
) -> str:
    """Emit deterministic libass position + motion tags for the selected MotionPreset."""
    if motion is None:
        return f"\\an{an}\\pos({cx},{cy})\\fad({fade_ms},0)"
    if "ass" not in motion.supported_renderers:
        raise ValueError(
            f"motion '{motion.id}' does not support ASS renderer (supported: {motion.supported_renderers})"
        )

    ent = motion.entrance_ms
    recipe = motion.primary_recipe
    override = motion.ass_entrance_override
    scale_pct = round(motion.max_scale * 100, 1)

    if override == "whip_blur":
        dx = max(120, round(w * 0.14))
        return f"\\an{an}\\move({cx - dx},{cy},{cx},{cy},0,{ent})\\fscx155\\blur6\\fad({min(80, ent)},0)\\t(0,{ent},\\fscx100\\blur0)"
    if override == "flip_3d":
        return f"\\an{an}\\pos({cx},{cy})\\fry-85\\fad({min(80, ent)},0)\\t(0,{ent},\\fry0)"
    if override == "gravity_drop":
        dy = max(40, round(h * 0.035))
        return f"\\an{an}\\move({cx},{cy - dy},{cx},{cy},0,{ent})\\frz-8\\fscy92\\t(0,{ent},\\frz0\\fscy100)"
    if override == "squash_snap":
        return f"\\an{an}\\pos({cx},{cy})\\fscy15\\fscx118\\t(0,{ent},\\fscy100\\fscx100)"
    if override == "glitch_jitter":
        return f"\\an{an}\\pos({cx},{cy})\\fad({min(60, ent)},0)\\t(0,40,\\fscx104\\frz1)\\t(40,80,\\fscx98\\frz-1)\\t(80,{ent},\\fscx100\\frz0)"
    if override == "highlighter_wipe":
        y0 = max(0, int(round(h * band_range[0])) - 20)
        y1 = min(h, int(round(h * band_range[1])) + 20)
        return f"\\an{an}\\pos({cx},{cy})\\clip(0,{y0},0,{y1})\\t(0,{max(80, ent)},\\clip(0,{y0},{w},{y1}))"
    if override == "tsukkomi_slam":
        return f"\\an{an}\\pos({cx},{cy})\\frz-6\\fscx135\\fscy135\\t(0,{ent},\\fscx100\\fscy100\\frz-4)"
    if override == "huazi_pop":
        settle = ent + 90
        return f"\\an{an}\\pos({cx},{cy})\\fscx75\\fscy75\\t(0,{ent},\\fscx114\\fscy114)\\t({ent},{settle},\\fscx100\\fscy100)"
    if override == "typewriter_docu":
        return f"\\an{an}\\pos({cx},{cy})\\fad({min(60, ent)},0)"

    if recipe == "hold":
        return f"\\an{an}\\pos({cx},{cy})"
    if recipe == "slide":
        dy = max(18, round(h * 0.018))
        return f"\\an{an}\\move({cx},{cy + dy},{cx},{cy},0,{ent})\\fad({ent},0)"
    if recipe == "phrase_pop":
        settle = ent + 100
        return (
            f"\\an{an}\\pos({cx},{cy})\\fscx90\\fscy90"
            f"\\t(0,{ent},\\fscx{scale_pct}\\fscy{scale_pct})"
            f"\\t({ent},{settle},\\fscx100\\fscy100)"
        )
    if recipe == "bounce":
        settle = ent + 120
        return (
            f"\\an{an}\\pos({cx},{cy})\\fscx88\\fscy88"
            f"\\t(0,{ent},\\fscx{scale_pct}\\fscy{scale_pct})"
            f"\\t({ent},{settle},\\fscx100\\fscy100)"
        )
    if recipe == "blur_focus":
        return f"\\an{an}\\pos({cx},{cy})\\blur8\\fad({ent},0)\\t(0,{ent},\\blur0)"
    if recipe == "wipe_reveal":
        y0 = max(0, int(round(h * band_range[0])) - 20)
        y1 = min(h, int(round(h * band_range[1])) + 20)
        return f"\\an{an}\\pos({cx},{cy})\\clip(0,{y0},0,{y1})\\t(0,{max(40, ent)},\\clip(0,{y0},{w},{y1}))"
    return f"\\an{an}\\pos({cx},{cy})\\fad({ent},0)"


def build_ass_text(
    cues: dict[str, Any],
    prof: CaptionStyleProfile,
    *,
    mode: Literal["auto", "silent", "vo"] = "auto",
    motion: MotionPreset | None = None,
    strict_orphan_guard: bool = False,
) -> tuple[str, list[str]]:
    pages = cues.get("pages", [])
    errors, warns = validate_pages(
        pages,
        prof,
        mode=mode,
        check_ass_syntax=True,
        strict_orphan_guard=strict_orphan_guard,
    )
    if errors:
        raise ValueError("\n  ".join(errors))

    style = cues.get("style", {})
    font = style.get("font", "NanumSquare Neo")
    fill_hex = style.get("fill", prof.palette.base)
    outline_hex = style.get("outline", prof.palette.outline)
    accent_hex = style.get("accent", prof.palette.accent)
    backing_hex = style.get("backing", prof.backing_color)
    radio_hex = style.get("radio_color", "#FFD580")
    monologue_hex = style.get("monologue_color", "#E6E6F2")

    fill_style = hex_to_ass_style(fill_hex)
    accent_style = hex_to_ass_style(accent_hex)
    outline_style = hex_to_ass_style(outline_hex)
    back_alpha = opacity_to_ass_alpha(prof.backing_opacity if prof.backing_mode != "none" else 0.5)
    back_style = hex_to_ass_style(backing_hex if prof.backing_mode != "none" else "#000000", back_alpha)
    fill_tag = hex_to_ass_tag(fill_hex)
    accent_tag = hex_to_ass_tag(accent_hex)
    radio_tag = hex_to_ass_tag(radio_hex)
    monologue_tag = hex_to_ass_tag(monologue_hex)

    is_karaoke = motion is not None and motion.primary_recipe == "karaoke_highlight"
    is_typewriter = motion is not None and motion.ass_entrance_override == "typewriter_docu"
    primary_style = accent_style if is_karaoke else fill_style
    secondary_style = "&HFF000000" if is_typewriter else fill_style

    w, h = prof.canvas
    cy = int(round(h * prof.band_center_y))
    if prof.alignment == "left":
        an = 4
        cx = prof.margin_side_px
    else:
        an = 5
        cx = w // 2

    # BorderStyle=3 draws an opaque/translucent box behind tight scrim text;
    # full_bar / fixed_bar draw an explicit vector rectangle on Layer 0.
    border_style = 3 if prof.backing_mode == "tight_scrim" else 1
    outline_w = max(8, round(prof.font_px * 0.22)) if border_style == 3 else prof.outline_px
    style_outline_color = back_style if border_style == 3 else outline_style
    style_name = prof.name

    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: {style_name},{font},{prof.font_px},{primary_style},{secondary_style},{style_outline_color},{back_style},-1,0,0,0,100,100,0,0,{border_style},{outline_w},{prof.shadow_px},{an},{prof.margin_side_px},{prof.margin_side_px},0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events: list[str] = []
    fade = prof.fade_in_ms
    for p in pages:
        start_s = ass_time(float(p["start"]))
        end_s = ass_time(float(p["end"]))
        emphs, _ = extract_page_emphasis(p)

        if prof.backing_mode in ("fixed_bar", "full_bar"):
            bar_x = 0 if prof.backing_mode == "full_bar" else int(w * 0.20)
            bar_w = w if prof.backing_mode == "full_bar" else int(w * 0.60)
            bar_y0 = int(round(h * prof.band_range[0]))
            bar_h = int(round(h * (prof.band_range[1] - prof.band_range[0])))
            bar_alpha = opacity_to_ass_alpha(prof.backing_opacity)
            bar_color_tag = hex_to_ass_tag(backing_hex)
            drawing = (
                f"{{\\an7\\pos({bar_x},{bar_y0})\\bord0\\shad0"
                f"\\1c{bar_color_tag}\\1a&H{bar_alpha}&\\fad({fade},0)\\p1}}"
                f"m 0 0 l {bar_w} 0 l {bar_w} {bar_h} l 0 {bar_h}{{\\p0}}"
            )
            events.append(f"Dialogue: 0,{start_s},{end_s},{style_name},,0,0,0,,{drawing}")

        variant = str(p.get("style_variant") or "default").strip().lower()
        page_fill_tag = fill_tag
        variant_prefix = ""
        if variant in ("radio", "offscreen"):
            page_fill_tag = radio_tag
            variant_prefix = f"\\i1\\2c{radio_tag}" if is_karaoke else f"\\i1\\c{radio_tag}"
        elif variant == "monologue":
            page_fill_tag = monologue_tag
            variant_prefix = f"\\i1\\2c{monologue_tag}" if is_karaoke else f"\\i1\\c{monologue_tag}"

        rendered_lines = [apply_emphasis(ln, emphs, accent_tag, page_fill_tag) for ln in p["lines"]]
        if is_karaoke:
            total_cs = max(1, round((float(p["end"]) - float(p["start"])) * 100))
            words_meta = p.get("words") if isinstance(p.get("words"), list) else None
            if words_meta:
                k_parts = []
                for wm in words_meta:
                    w_txt = str(wm.get("text") or wm.get("word") or "")
                    w_cs = max(1, round((float(wm["end"]) - float(wm["start"])) * 100)) if ("start" in wm and "end" in wm) else max(1, total_cs // max(1, len(words_meta)))
                    tok_rendered = apply_emphasis(w_txt, emphs, accent_tag, page_fill_tag)
                    k_parts.append(f"{{\\kf{w_cs}}}{tok_rendered}")
                if len(p["lines"]) > 1:
                    # Preserve original multi-line breaks across supplied words
                    line_out: list[str] = []
                    w_idx = 0
                    for ln in p["lines"]:
                        n_words_in_line = max(1, len(ln.split()))
                        chunk = k_parts[w_idx:w_idx + n_words_in_line]
                        w_idx += n_words_in_line
                        line_out.append(" ".join(chunk) if chunk else apply_emphasis(ln, emphs, accent_tag, page_fill_tag))
                    if w_idx < len(k_parts) and line_out:
                        line_out[-1] = line_out[-1] + " " + " ".join(k_parts[w_idx:])
                    rendered_lines = line_out
                else:
                    rendered_lines = [" ".join(k_parts)]
            else:
                all_tokens = [tok for ln in p["lines"] for tok in ln.split()]
                n_tok = max(1, len(all_tokens))
                per_cs = max(1, total_cs // n_tok)
                rem_cs = max(0, total_cs - per_cs * n_tok)
                k_lines: list[str] = []
                tok_idx = 0
                for ln in p["lines"]:
                    toks = ln.split()
                    if not toks:
                        k_lines.append(ln)
                        continue
                    l_parts = []
                    for tok in toks:
                        cs = per_cs + (rem_cs if tok_idx == n_tok - 1 else 0)
                        tok_rendered = apply_emphasis(tok, emphs, accent_tag, page_fill_tag)
                        l_parts.append(f"{{\\kf{cs}}}{tok_rendered}")
                        tok_idx += 1
                    k_lines.append(" ".join(l_parts))
                rendered_lines = k_lines
        elif is_typewriter:
            total_cs = max(1, round((float(p["end"]) - float(p["start"])) * 100))
            reveal_cs = max(1, min(total_cs, round(total_cs * 0.75)))
            all_chars = [ch for ln in p["lines"] for ch in ln]
            n_ch = max(1, len(all_chars))
            per_ch = max(1, reveal_cs // n_ch)
            rendered_lines = [
                "".join(f"{{\\k{per_ch}}}{ch}" for ch in ln) if ln else ""
                for ln in p["lines"]
            ]
        if prof.name == "shorts-ko-clean-bilingual" and len(rendered_lines) == 2:
            sec_px = max(24, int(round(prof.font_px * 0.79)))
            rendered_lines[1] = f"{{\\fs{sec_px}\\c&H00E8E8E8&}}{rendered_lines[1]}"
        body = "\\N".join(rendered_lines)
        pos_tags = build_motion_tags(
            motion,
            an=an,
            cx=cx,
            cy=cy,
            w=w,
            h=h,
            fade_ms=fade,
            band_range=prof.band_range,
        )
        events.append(f"Dialogue: 1,{start_s},{end_s},{style_name},,0,0,0,,{{{pos_tags}{variant_prefix}}}{body}")

    return header + "\n".join(events) + "\n", warns


def build(
    cues: dict[str, Any],
    out_path: str | Path,
    prof: CaptionStyleProfile,
    *,
    mode: Literal["auto", "silent", "vo"] = "auto",
    motion: MotionPreset | None = None,
    strict_orphan_guard: bool = False,
) -> None:
    try:
        ass_text, warns = build_ass_text(
            cues,
            prof,
            mode=mode,
            motion=motion,
            strict_orphan_guard=strict_orphan_guard,
        )
    except ValueError as exc:
        print(f"실패:\n  {exc}", file=sys.stderr)
        sys.exit(1)
    for w in warns:
        print(f"경고: {w}")
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(ass_text, encoding="utf-8")
    pages = cues["pages"]
    print(f"→ {out} ({len(pages)} pages, profile={prof.name}, mode={prof.default_mode if mode == 'auto' else mode})")
    for i, p in enumerate(pages, 1):
        n = len("".join(p["lines"]).replace(" ", ""))
        d = float(p["end"]) - float(p["start"])
        print(f"  p{i}: {n:2d}자 / {d:.2f}s / {n / d:.1f} CPS")


SIZE_PRESET_SHORTS_PX: dict[str, int] = {
    "small": 64, "작게": 64,
    "medium": 80, "보통": 80,
    "large": 96, "크게": 96,
    "xlarge": 112, "특대": 112,
}
SIZE_PRESET_SCALE: dict[str, float] = {
    "small": 0.85, "작게": 0.85,
    "medium": 1.00, "보통": 1.00,
    "large": 1.25, "크게": 1.25,
    "xlarge": 1.45, "특대": 1.45,
}


def apply_size_override(
    prof: CaptionStyleProfile,
    *,
    size_preset: str | None = None,
    font_size: int | None = None,
) -> CaptionStyleProfile:
    """Apply user-selected subtitle size preset (small/medium/large/xlarge) or explicit pixel size."""
    if font_size is not None:
        new_px = max(24, min(200, int(font_size)))
    elif size_preset:
        key = size_preset.strip().lower()
        if key not in SIZE_PRESET_SCALE:
            raise ValueError(f"알 수 없는 size_preset: {size_preset!r} (허용: small/medium/large/xlarge, 작게/보통/크게/특대)")
        w, h = prof.canvas
        if (w, h) == (1080, 1920):
            new_px = SIZE_PRESET_SHORTS_PX[key]
        else:
            new_px = max(24, int(round(prof.font_px * SIZE_PRESET_SCALE[key])))
    else:
        return prof
    ratio = new_px / max(1, prof.font_px)
    new_outline = max(2, int(round(prof.outline_px * ratio)))
    new_shadow = max(0, int(round(prof.shadow_px * ratio)))
    updates = {"font_px": new_px, "outline_px": new_outline, "shadow_px": new_shadow}
    if hasattr(prof, "model_copy"):
        return prof.model_copy(update=updates)
    return replace(prof, **updates)


def main() -> None:
    ap = argparse.ArgumentParser(description="실측 프로필 기반 ASS 자막 생성기")
    ap.add_argument("cues", nargs="?", help="입력 cues.json 경로")
    ap.add_argument("out", nargs="?", help="출력 .ass 경로")
    ap.add_argument("--profile", default=None, help="프로필 ID, 별칭 또는 JSON 경로")
    ap.add_argument("--motion", default=None, help="모션 프리셋 ID 또는 JSON 경로")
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

    if not args.cues or not args.out:
        ap.error("cues와 out 경로가 필요합니다 (--list-profiles 제외)")

    cues = json.loads(Path(args.cues).read_text(encoding="utf-8"))
    prof_arg = args.profile or cues.get("profile")
    prof = load_profile(prof_arg)
    prof = apply_size_override(
        prof,
        size_preset=args.size_preset or cues.get("size_preset"),
        font_size=args.font_size if args.font_size is not None else cues.get("font_size"),
    )
    mot_arg = args.motion or cues.get("motion")
    mot = load_motion_preset(mot_arg) if mot_arg else None
    build(cues, args.out, prof, mode=args.mode, motion=mot, strict_orphan_guard=args.strict_orphan)


if __name__ == "__main__":
    main()
