"""Unified measured caption style profiles and shared validation for Shorts and Longform."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal

from pydantic import Field

from .values import Bounds, ChannelProfile, HexColor, InputError, Model, Palette

PROFILES_DIR = Path(__file__).resolve().parents[2] / "profiles"

PROFILE_ALIASES: dict[str, str] = {
    "shorts-ko-1080x1920": "shorts-ko-impact-vo",
    "longform-ko-1920x1080": "longform-ko-tech-scrim",
    "shorts": "shorts-ko-impact-vo",
    "longform": "longform-ko-tech-scrim",
}

FORBIDDEN_EMPHASIS_TOKENS: frozenset[str] = frozenset({
    # Korean particles / endings / fillers
    "은", "는", "이", "가", "을", "를", "에", "에서", "의", "로", "으로",
    "와", "과", "도", "만", "까지", "부터", "처럼", "보다",
    "요", "다", "죠", "네", "까", "는데", "지만", "하면",
    "그냥", "좀", "되게", "진짜", "약간", "막",
    # English articles / fillers
    "the", "a", "an", "and", "or", "of", "to", "in", "on", "at", "just", "like", "really",
})


class CaptionStyleProfile(Model):
    """Measured preset binding visual geometry, readability budgets, and rendering defaults."""

    name: str = Field(min_length=1)
    format_kind: Literal["shorts", "longform"]
    region: Literal["kr", "us_global", "jp", "cn_tw", "eu_broadcast"] = "kr"
    archetype: str = Field(min_length=1)
    canvas: tuple[int, int]
    band_center_y: float = Field(gt=0, lt=1)
    band_range: tuple[float, float]
    font_px: int = Field(ge=16, le=220)
    font_style_hint: str = Field(min_length=1)
    outline_px: int = Field(ge=0, le=32)
    shadow_px: int = Field(ge=0, le=20)
    backing_mode: Literal["none", "tight_scrim", "fixed_bar", "full_bar"] = "none"
    backing_color: HexColor = "#080D14"
    backing_opacity: float = Field(default=0.0, ge=0.0, le=1.0)
    alignment: Literal["center", "left"] = "center"
    max_chars_per_line: int = Field(ge=2, le=60)
    max_chars_per_page: int = Field(ge=2, le=120)
    max_lines: int = Field(ge=1, le=3)
    cps_silent: tuple[float, float]
    cps_vo: tuple[float, float]
    default_mode: Literal["silent", "vo"] = "vo"
    max_emphasis_per_page: int = Field(default=2, ge=0, le=3)
    fade_in_ms: int = Field(default=150, ge=0, le=1000)
    margin_side_px: int = Field(ge=20, le=400)
    face_avoid_y: tuple[int, int] | None = None
    punctuation_policy: Literal["strip", "keep", "expressive"] = "strip"
    palette: Palette = Palette()
    secondary_zone: str | None = None
    source: str = Field(min_length=1)
    verified: bool = True

    def to_channel_profile(self, *, locked_palette: bool = True) -> ChannelProfile:
        """Convert this measured preset into a caption_design ChannelProfile."""
        width, height = self.canvas
        band_top = round(height * self.band_range[0], 2)
        band_height = round(height * (self.band_range[1] - self.band_range[0]), 2)
        # Ensure room for full multi-line glyph + stroke height inside the safe box.
        min_height = round(self.font_px * 1.25 * self.max_lines + max(16, 2 * self.outline_px), 2)
        box_height = min(float(height), max(band_height, min_height))
        center_y = height * self.band_center_y
        y0 = max(0.0, min(float(height) - box_height, round(center_y - box_height / 2, 2)))
        safe = Bounds(
            x=float(self.margin_side_px),
            y=y0,
            width=float(width - 2 * self.margin_side_px),
            height=box_height,
        )
        return ChannelProfile(
            id=self.name,
            version="2",
            reference_width=width,
            reference_height=height,
            font_px=self.font_px,
            max_lines=self.max_lines,
            safe=safe,
            palette=self.palette,
            entrance_ms=self.fade_in_ms,
            max_scale=1.06 if self.format_kind == "shorts" else 1.03,
            locked_palette=locked_palette,
        )


def list_profiles(directory: Path | None = None) -> tuple[CaptionStyleProfile, ...]:
    """Return all canonical profiles sorted by format_kind and name."""
    root = directory or PROFILES_DIR
    loaded = [
        CaptionStyleProfile.model_validate_json(path.read_text(encoding="utf-8"))
        for path in sorted(root.glob("*.json"))
    ]
    return tuple(sorted(loaded, key=lambda p: (0 if p.format_kind == "shorts" else 1, p.name)))


def resolve_profile_path(name_or_path: str | Path | None, directory: Path | None = None) -> Path:
    """Resolve a profile ID, backward-compatible alias, or explicit JSON file path."""
    root = directory or PROFILES_DIR
    if name_or_path is None:
        return root / "shorts-ko-impact-vo.json"
    candidate = Path(name_or_path)
    if candidate.is_file():
        return candidate.resolve()
    stem = candidate.stem if candidate.suffix == ".json" else str(name_or_path)
    canonical = PROFILE_ALIASES.get(stem, stem)
    resolved = root / f"{canonical}.json"
    if resolved.is_file():
        return resolved.resolve()
    available = ", ".join(p.stem for p in sorted(root.glob("*.json")))
    raise InputError("profile_not_found", f"{name_or_path} (available: {available})")


def load_profile(name_or_path: str | Path | None = None, directory: Path | None = None) -> CaptionStyleProfile:
    """Load and validate a measured CaptionStyleProfile."""
    path = resolve_profile_path(name_or_path, directory=directory)
    return CaptionStyleProfile.model_validate_json(path.read_text(encoding="utf-8"))


def normalize_emphasis(raw: Any) -> list[str]:
    """Normalize cues page `emph` field (`None`, `str`, or `list[str]`) to a list."""
    if raw is None:
        return []
    if isinstance(raw, str):
        return [raw] if raw.strip() else []
    if isinstance(raw, (list, tuple)):
        return [str(x) for x in raw if str(x).strip()]
    raise InputError("invalid_emphasis_type", repr(raw))


def extract_page_emphasis(page: dict[str, Any]) -> tuple[list[str], str | None]:
    """Read canonical `emph` or alias `emphasis` from a cue page.

    Accepts `emphasis` as an alias with a recommendation warning so emphasis tokens
    are never silently dropped; raises InputError if both keys conflict.
    """
    has_emph = "emph" in page and page.get("emph") is not None
    has_alias = "emphasis" in page and page.get("emphasis") is not None
    if has_emph and has_alias:
        emphs = normalize_emphasis(page.get("emph"))
        alias_emphs = normalize_emphasis(page.get("emphasis"))
        if emphs != alias_emphs:
            raise InputError(
                "conflicting_emphasis_keys",
                f"'emph'({emphs})와 'emphasis'({alias_emphs}) 키 충돌 — 정본 키 'emph'만 사용하세요",
            )
        return emphs, "'emphasis' 중복 키 감지 — 정본 키 'emph'만 사용하세요"
    if has_emph:
        return normalize_emphasis(page.get("emph")), None
    if has_alias:
        return (
            normalize_emphasis(page.get("emphasis")),
            "'emphasis' 키를 'emph' 별칭으로 처리함 (정본 키 'emph' 사용 권장)",
        )
    return [], None


def _visual_width_units(text: str) -> float:
    """Measure visual width in Hangul/CJK-equivalent units (CJK=1.0, Latin/ASCII=0.55, spaces excluded)."""
    total = 0.0
    for ch in text:
        if ch.isspace():
            continue
        total += 1.0 if ord(ch) >= 0x1100 else 0.55
    return round(total, 2)


def _check_orphan_last_line(lines: list[str]) -> str | None:
    """Detect awkward 1-token orphan wraps on the final line (e.g. '마.', '와요?', '거예요?')."""
    if len(lines) < 2:
        return None
    last = str(lines[-1]).strip()
    prev = str(lines[-2]).strip()
    tokens = last.split()
    if len(tokens) != 1:
        return None
    core = "".join(ch for ch in tokens[0] if ch.isalnum())
    if not core:
        return None
    core_units = _visual_width_units(core)
    prev_units = _visual_width_units("".join(ch for ch in prev if ch.isalnum()))
    if core_units <= 2.0 or (core_units <= 3.0 and len(prev.split()) >= 2 and prev_units >= core_units * 3.0):
        return f"고아 단어 줄바꿈('{last}'): 앞 줄과 균형을 맞추거나 1줄로 병합하세요"
    return None


def validate_pages(
    pages: list[dict[str, Any]],
    profile: CaptionStyleProfile,
    *,
    mode: Literal["auto", "silent", "vo"] = "auto",
    check_ass_syntax: bool = False,
    strict_orphan_guard: bool = False,
) -> tuple[list[str], list[str]]:
    """Validate cue pages against a measured CaptionStyleProfile.

    Shared by both ASS and PNG renderers so both enforce identical contracts.
    """
    errors: list[str] = []
    warns: list[str] = []
    if not pages:
        errors.append("pages: 비어 있음 (최소 1페이지 필요)")
        return errors, warns

    effective_mode = profile.default_mode if mode == "auto" else mode
    cps_lo, cps_hi = profile.cps_vo if effective_mode == "vo" else profile.cps_silent

    # Verify profile band does not collide with face_avoid_y if specified.
    if profile.face_avoid_y is not None:
        _, h = profile.canvas
        band_y0 = h * profile.band_range[0]
        band_y1 = h * profile.band_range[1]
        face_y0, face_y1 = profile.face_avoid_y
        if band_y0 < face_y1 and face_y0 < band_y1:
            errors.append(
                f"profile '{profile.name}': 자막 밴드 y({band_y0:.0f}-{band_y1:.0f})가 "
                f"얼굴 회피 구간({face_y0}-{face_y1})과 겹침"
            )

    prev_end = -1.0
    for idx, page in enumerate(pages, 1):
        lines = page.get("lines") or []
        if not lines or any(not str(ln).strip() for ln in lines):
            errors.append(f"p{idx}: 빈 줄이 포함됨")
            continue
        if len(lines) > profile.max_lines:
            errors.append(f"p{idx}: {len(lines)}줄 (프로필 최대 {profile.max_lines})")

        text = "".join(lines)
        use_visual_width = profile.region not in ("us_global", "eu_broadcast")
        char_count = _visual_width_units(text) if use_visual_width else float(len(text.replace(" ", "")))
        if char_count > profile.max_chars_per_page:
            errors.append(f"p{idx}: 글자 {char_count:g}자 환산 (프로필 최대 {profile.max_chars_per_page})")

        for ln in lines:
            ln_chars = _visual_width_units(ln) if use_visual_width else float(len(ln.replace(" ", "")))
            if ln_chars > profile.max_chars_per_line:
                errors.append(f"p{idx}: '{ln}' 줄당 {ln_chars:g}자 환산 (프로필 최대 {profile.max_chars_per_line})")
            if check_ass_syntax and any(ch in ln for ch in "{}\\"):
                errors.append(f"p{idx}: ASS 예약 문자({{, }}, \\) 포함 — '{ln}'")

        orphan_msg = _check_orphan_last_line(lines)
        if orphan_msg:
            if strict_orphan_guard:
                errors.append(f"p{idx}: {orphan_msg}")
            else:
                warns.append(f"p{idx}: {orphan_msg}")

        start = float(page["start"])
        end = float(page["end"])
        dur = end - start
        if start < 0:
            errors.append(f"p{idx}: 시작 시각 음수 ({start})")
        if dur <= 0:
            errors.append(f"p{idx}: 종료({end})가 시작({start})보다 빠르거나 같음")
            continue

        cps = char_count / dur
        if cps > cps_hi * 1.15:
            errors.append(f"p{idx}: {cps:.1f} CPS (모드={effective_mode}, 상한 {cps_hi})")
        elif cps > cps_hi:
            warns.append(f"p{idx}: {cps:.1f} CPS (모드={effective_mode}, 권장 상한 {cps_hi} 초과)")
        if cps < cps_lo:
            warns.append(f"p{idx}: {cps:.1f} CPS (모드={effective_mode}, 권장 하한 {cps_lo} 미만)")

        if start < prev_end - 0.001:
            errors.append(f"p{idx}: 이전 페이지({prev_end:.2f}s)와 겹침 (시작 {start:.2f}s)")
        prev_end = end

        try:
            emphs, emph_warn = extract_page_emphasis(page)
        except InputError as exc:
            errors.append(f"p{idx}: {exc}")
            continue
        if emph_warn:
            warns.append(f"p{idx}: {emph_warn}")
        if len(emphs) > profile.max_emphasis_per_page:
            errors.append(
                f"p{idx}: 강조어 {len(emphs)}개 (프로필 최대 {profile.max_emphasis_per_page})"
            )
        for token in emphs:
            if token not in text:
                errors.append(f"p{idx}: 강조어 '{token}' 가 본문에 없음")
            if token.strip().lower() in FORBIDDEN_EMPHASIS_TOKENS:
                errors.append(f"p{idx}: 조사·어미·필러 단독 강조 금지 ('{token}')")

    return errors, warns


CaptionPlacementMode = Literal["template_margin", "fullbleed_overlay", "unavoidable_video_overlap"]


class CaptionPlacement(Model):
    """Resolved caption profile band and placement mode relative to a FrameTemplate."""

    profile: CaptionStyleProfile
    mode: CaptionPlacementMode
    reason: str | None = None
    warning: str | None = None


def resolve_caption_placement(
    profile: CaptionStyleProfile,
    template: Any,
    *,
    allow_video_overlap: bool = True,
) -> CaptionPlacement:
    """Place captions in the dedicated template margin, falling back to video overlap only when space is insufficient."""
    w, h = template.canvas
    wins = getattr(template, "content_windows", ())
    is_fullbleed = len(wins) == 1 and (wins[0].x, wins[0].y, wins[0].width, wins[0].height) == (0, 0, w, h)
    if is_fullbleed or not wins:
        return CaptionPlacement(profile=profile, mode="fullbleed_overlay")

    max_win_bottom = max(win.y + win.height for win in wins)
    safe_bottom_ratio = 0.775 if template.format_kind == "shorts" else 0.94
    safe_bottom_px = int(round(h * safe_bottom_ratio))
    available_margin_px = safe_bottom_px - max_win_bottom
    min_needed_px = min(220, max(120, int(round(profile.font_px * 1.1 * min(profile.max_lines, 2)))))
    lo, hi = template.caption_band_range

    if available_margin_px >= min_needed_px and (lo * h) >= max_win_bottom:
        center = round((lo + hi) / 2.0, 3)
        aligned = profile.model_copy(update={"band_range": (lo, hi), "band_center_y": center})
        reason = (
            f"프레임 템플릿 영역({lo:.2f}-{hi:.2f})으로 자막 밴드 정렬"
            if aligned.band_range != profile.band_range
            else None
        )
        return CaptionPlacement(profile=aligned, mode="template_margin", reason=reason)

    if not allow_video_overlap:
        raise InputError(
            "template_margin_insufficient",
            f"template '{template.id}' has only {available_margin_px}px safe margin (< {min_needed_px}px needed)",
        )

    fallback_band = (0.66, 0.76) if template.format_kind == "shorts" else (0.84, 0.92)
    fallback_center = round((fallback_band[0] + fallback_band[1]) / 2.0, 3)
    updates: dict[str, Any] = {"band_range": fallback_band, "band_center_y": fallback_center}
    if profile.backing_mode == "none" and profile.outline_px < 4:
        updates["backing_mode"] = "tight_scrim"
        updates["backing_opacity"] = max(profile.backing_opacity, 0.72)
    overlapped = profile.model_copy(update=updates)
    msg = (
        f"템플릿 전용 여백({available_margin_px}px < 최소 {min_needed_px}px)이 부족해 "
        f"예외적으로 영상 하단 안전 영역({fallback_band[0]:.2f}-{fallback_band[1]:.2f})에 자막을 겹쳐 배치합니다."
    )
    return CaptionPlacement(
        profile=overlapped,
        mode="unavoidable_video_overlap",
        reason="여백 부족 예외 → 영상 하단 안전 영역 겹침 허용",
        warning=msg,
    )


def align_profile_to_template(profile: CaptionStyleProfile, template: Any) -> CaptionStyleProfile:
    """Align caption band to the template's dedicated margin (or safe fallback if space is insufficient)."""
    return resolve_caption_placement(profile, template).profile
