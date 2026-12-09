"""Unified 3-axis selector: Frame Template + Caption Style Profile + Motion Graphics Preset."""
from __future__ import annotations

from typing import Literal

from .motion_presets import MotionPreset, load_motion_preset
from .profiles import (
    CaptionPlacementMode,
    CaptionStyleProfile,
    load_profile,
    resolve_caption_placement,
)
from .templates import FrameTemplate, load_template
from .values import InputError, Model, Renderer

Genre = Literal[
    "info",
    "story",
    "drama",
    "variety",
    "food_review",
    "vlog",
    "bilingual",
    "news",
    "tech_review",
    "explainer",
    "compare",
    "rapid_tip",
    "cinema",
    "docu",
    "tsukkomi",
    "huazi",
    "pov_mastery",
    "anti_ad",
    "historical_storybook",
]
Region = Literal["kr", "us_global", "jp", "cn_tw", "eu_broadcast"]
Audience = Literal["kr", "global"]
CaptionLanguageMode = Literal["ko", "ko+en", "en_only", "region_default"]


class ProductionKit(Model):
    """Validated 3-axis combination selected from the caption-direction libraries."""

    template: FrameTemplate
    profile: CaptionStyleProfile
    motion: MotionPreset
    audio_mode: Literal["vo", "silent"]
    renderer: Renderer
    caption_language_mode: CaptionLanguageMode = "ko"
    caption_placement_mode: CaptionPlacementMode = "template_margin"
    reasons: tuple[str, ...]
    warnings: tuple[str, ...] = ()


# Deterministic genre-to-kit routing table (non-duplicate archetypes)
SHORTS_ROUTING: dict[str, tuple[str, str, str]] = {
    "info": ("shorts-top-hook-bar", "shorts-ko-impact-vo", "motion-punch-pop"),
    "story": ("shorts-cinema-filmstrip", "shorts-ko-silent-story", "motion-cinema-blur"),
    "drama": ("shorts-clean-fullbleed", "shorts-ko-drama-split", "motion-minimal-fade"),
    "variety": ("shorts-clean-fullbleed", "shorts-ko-variety-speaker", "motion-variety-burst"),
    "food_review": ("shorts-clean-fullbleed", "shorts-ko-horizon-review", "motion-minimal-fade"),
    "vlog": ("shorts-rec-viewfinder", "shorts-ko-clean-bilingual", "motion-minimal-fade"),
    "bilingual": ("shorts-clean-fullbleed", "shorts-ko-clean-bilingual", "motion-minimal-fade"),
    "news": ("shorts-breaking-news", "shorts-ko-impact-vo", "motion-news-cut"),
    "tech_review": ("shorts-browser-window", "shorts-ko-impact-vo", "motion-editorial-slide"),
    "explainer": ("shorts-cardnews-editorial", "shorts-ko-impact-vo", "motion-editorial-slide"),
    "compare": ("shorts-split-compare", "shorts-ko-impact-vo", "motion-karaoke-flow"),
    "rapid_tip": ("shorts-top-hook-bar", "shorts-ko-impact-vo", "motion-karaoke-flow"),
    "cinema": ("shorts-cinema-filmstrip", "shorts-ko-silent-story", "motion-cinema-blur"),
    "docu": ("shorts-cardnews-editorial", "shorts-ko-pill-per-line", "motion-typewriter-docu"),
    "tsukkomi": ("shorts-clean-fullbleed", "shorts-ko-variety-speaker", "motion-tsukkomi-slam"),
    "huazi": ("shorts-clean-fullbleed", "shorts-ko-dual-pop", "motion-huazi-pop-sticker"),
    "pov_mastery": ("shorts-clean-fullbleed", "shorts-ko-insider-dry", "motion-minimal-fade"),
    "anti_ad": ("shorts-clean-fullbleed", "shorts-ko-insider-dry", "motion-minimal-fade"),
    "historical_storybook": ("shorts-clean-fullbleed", "shorts-ko-storybook-singleline", "motion-minimal-fade"),
}

LONGFORM_ROUTING: dict[str, tuple[str, str, str]] = {
    "info": ("longform-clean-16x9", "longform-ko-explainer-bar", "motion-editorial-slide"),
    "explainer": ("longform-clean-16x9", "longform-ko-explainer-bar", "motion-editorial-slide"),
    "tech_review": ("longform-clean-16x9", "longform-ko-tech-scrim", "motion-editorial-slide"),
    "vlog": ("longform-clean-16x9", "longform-ko-cozy-vlog", "motion-minimal-fade"),
    "food_review": ("longform-clean-16x9", "longform-ko-cozy-vlog", "motion-minimal-fade"),
    "news": ("longform-clean-16x9", "longform-ko-news-ticker", "motion-news-cut"),
    "rapid_tip": ("longform-clean-16x9", "longform-ko-rapid-impact", "motion-punch-pop"),
    "story": ("longform-clean-16x9", "longform-ko-cozy-vlog", "motion-cinema-blur"),
    "drama": ("longform-clean-16x9", "longform-ko-cozy-vlog", "motion-minimal-fade"),
    "variety": ("longform-clean-16x9", "longform-ko-tech-scrim", "motion-variety-burst"),
    "bilingual": ("longform-clean-16x9", "longform-ko-tech-scrim", "motion-minimal-fade"),
    "compare": ("longform-clean-16x9", "longform-ko-explainer-bar", "motion-editorial-slide"),
    "cinema": ("longform-clean-16x9", "longform-ko-cozy-vlog", "motion-minimal-fade"),
    "docu": ("longform-vox-paper", "longform-en-vox-paper", "motion-highlighter-wipe"),
    "tsukkomi": ("longform-clean-16x9", "longform-jp-tsukkomi-plate", "motion-tsukkomi-slam"),
    "huazi": ("longform-clean-16x9", "longform-cn-huazi-variety", "motion-huazi-pop-sticker"),
    "pov_mastery": ("longform-clean-16x9", "longform-ko-insider-dry", "motion-minimal-fade"),
    "anti_ad": ("longform-clean-16x9", "longform-ko-insider-dry", "motion-minimal-fade"),
    "historical_storybook": ("longform-clean-16x9", "longform-ko-storybook-singleline", "motion-minimal-fade"),
}

REGION_OVERRIDES: dict[tuple[str, str], tuple[str | None, str | None, str | None]] = {
    ("us_global", "shorts"): (None, "shorts-en-hormozi-pop", "motion-punch-pop"),
    ("us_global", "longform"): ("longform-vox-paper", "longform-en-vox-paper", "motion-highlighter-wipe"),
    ("eu_broadcast", "longform"): ("longform-clean-16x9", "longform-eu-bbc-access", "motion-minimal-fade"),
    ("jp", "shorts"): ("shorts-jp-vertical-margin", "shorts-jp-vertical-telop", "motion-minimal-fade"),
    ("jp", "longform"): ("longform-clean-16x9", "longform-jp-variety-telop", "motion-tsukkomi-slam"),
    ("cn_tw", "shorts"): ("shorts-clean-fullbleed", "shorts-cn-microdrama", "motion-minimal-fade"),
    ("cn_tw", "longform"): ("longform-clean-16x9", "longform-cn-huazi-variety", "motion-huazi-pop-sticker"),
}


def validate_kit_compatibility(
    template: FrameTemplate,
    profile: CaptionStyleProfile,
    motion: MotionPreset,
    *,
    genre: str,
    renderer: Renderer,
) -> list[str]:
    """Fail loudly on incompatible template/profile/motion combinations; return non-fatal warnings."""
    if template.format_kind != profile.format_kind:
        raise InputError(
            "format_mismatch",
            f"template '{template.id}' ({template.format_kind}) != profile '{profile.name}' ({profile.format_kind})",
        )
    if template.canvas != profile.canvas:
        raise InputError(
            "canvas_mismatch",
            f"template canvas {template.canvas} != profile canvas {profile.canvas}",
        )
    if renderer not in motion.supported_renderers:
        raise InputError(
            "motion_renderer_unsupported",
            f"motion '{motion.id}' requires {motion.supported_renderers}, got '{renderer}'",
        )
    if genre in motion.forbidden_genres:
        raise InputError(
            "motion_genre_conflict",
            f"motion '{motion.id}' is forbidden for genre '{genre}'",
        )
    # Prevent horizon-review (center 49-57%) from overlapping a non-fullbleed frame's middle content window
    warnings: list[str] = []
    if template.renderer_kind == "top_hook_bar" and profile.name == "shorts-ko-horizon-review":
        raise InputError(
            "template_profile_band_conflict",
            "shorts-top-hook-bar places video in the middle; use a lower-band profile (y 65-77%), not horizon-review (49-57%)",
        )
    if genre == "cinema":
        warnings.append("시네마틱 극영화는 기본 무번인(클린 마스터 + SRT/VTT 사이드카)을 권장합니다.")
    if profile.name not in template.recommended_profiles and template.recommended_profiles:
        warnings.append(
            f"프로필 '{profile.name}'은 템플릿 '{template.id}' 기본 추천 목록({', '.join(template.recommended_profiles)}) 외 사용자 선택입니다."
        )
    return warnings


_VERTICAL_MODE_ASPECT = {"letterbox_16x9": "16:9", "native_9x16": "9:16", "dual": "dual"}


def source_aspect_for_vertical_mode(vertical_mode: str | None) -> Literal["9:16", "16:9", "dual"] | None:
    """Preproduction `vertical_mode` (DES-18 §5.0) -> caption `source_aspect` (letterbox is a 16:9 source repurposed to 9:16)."""
    if vertical_mode is None:
        return None
    if vertical_mode not in _VERTICAL_MODE_ASPECT:
        raise ValueError(f"unknown vertical_mode: {vertical_mode}")
    return _VERTICAL_MODE_ASPECT[vertical_mode]  # type: ignore[return-value]


def select_kit(
    *,
    format_kind: Literal["shorts", "longform"],
    genre: Genre,
    region: Region = "kr",
    source_aspect: Literal["9:16", "16:9", "4:5", "dual"] | None = None,
    audio_mode: Literal["vo", "silent"] | None = None,
    has_speech: bool | None = None,
    audience: Audience = "kr",
    pace: Literal["slow", "even", "fast"] = "even",
    renderer: Renderer = "ass",
    template_id: str | None = None,
    profile_id: str | None = None,
    motion_id: str | None = None,
) -> ProductionKit:
    """Select and validate a coordinated (template, caption profile, motion preset) kit."""
    resolved_audio_mode: Literal["vo", "silent"] = (
        audio_mode if audio_mode is not None else ("silent" if has_speech is False else "vo")
    )
    is_speech = bool(has_speech)
    table = SHORTS_ROUTING if format_kind == "shorts" else LONGFORM_ROUTING
    default_tpl, default_prof, default_mot = table[genre]
    reasons: list[str] = [f"format={format_kind}, genre={genre}, region={region}"]

    if region != "kr" and (region, format_kind) in REGION_OVERRIDES:
        rtpl, rprof, rmot = REGION_OVERRIDES[(region, format_kind)]
        if rtpl and template_id is None:
            default_tpl = rtpl
        if rprof and profile_id is None:
            default_prof = rprof
        if rmot and motion_id is None:
            rmot_preset = load_motion_preset(rmot)
            if genre not in rmot_preset.forbidden_genres:
                default_mot = rmot
        reasons.append(f"region={region} 지역 규격 적용")

    # Smart overrides based on source aspect, audio mode, speech/audience, pace, and renderer
    chosen_tpl = template_id or default_tpl
    if template_id is None and format_kind == "shorts":
        if source_aspect == "dual":
            chosen_tpl = "shorts-split-compare"
            reasons.append("dual 소스 → 상하 2분할 비교 템플릿 선택")
        elif source_aspect == "16:9" and chosen_tpl in ("shorts-clean-fullbleed", "shorts-rec-viewfinder"):
            chosen_tpl = "shorts-top-hook-bar"
            reasons.append("16:9→9:16 리퍼포즈 → 상단 훅 바 + 하단 62px+ 자막 존 선택 (38px 축소 방지)")

    caption_language_mode: CaptionLanguageMode = "ko" if region == "kr" else "region_default"
    chosen_prof = profile_id or default_prof
    if is_speech:
        if audience == "kr":
            caption_language_mode = "ko+en"
            if profile_id is None:
                chosen_prof = "shorts-ko-clean-bilingual" if format_kind == "shorts" else "longform-ko-tech-scrim"
                reasons.append("발화 영상 + 한국인 대상 → 한국어+영어 2줄 자막 프로필 선택")
        else:
            caption_language_mode = "en_only"
            if profile_id is None:
                if format_kind == "shorts":
                    chosen_prof = (
                        "shorts-en-editorial-pill"
                        if pace == "slow" or genre in ("docu", "story", "cinema")
                        else "shorts-en-hormozi-pop"
                    )
                else:
                    chosen_prof = "longform-eu-bbc-access" if region == "eu_broadcast" else "longform-en-vox-paper"
                reasons.append("발화 영상 + 해외 대상 → 영어 단독 자막 프로필 선택")
    elif profile_id is None and format_kind == "shorts" and resolved_audio_mode == "silent" and chosen_prof == "shorts-ko-impact-vo":
        chosen_prof = "shorts-ko-silent-story"
        reasons.append("무음(자막 주도형) → shorts-ko-silent-story (3-6 CPS) 전환")

    chosen_mot = motion_id or default_mot
    if motion_id is None:
        if renderer == "effectcraft" and genre in ("explainer", "compare", "tech_review"):
            chosen_mot = "motion-data-explainer"
            reasons.append("EffectCraft + 설명/비교 장르 → 데이터 그래픽 모션 팩 선택")
        elif pace == "fast" and genre in ("info", "rapid_tip"):
            chosen_mot = "motion-karaoke-flow"
            reasons.append("빠른 템포 → 카라오케 하이라이트 모션 선택")
        elif pace == "slow" and chosen_mot in ("motion-punch-pop", "motion-karaoke-flow"):
            chosen_mot = "motion-minimal-fade"
            reasons.append("느린 템포 → 미니멀 페이드로 절제")

    template = load_template(chosen_tpl)
    raw_profile = load_profile(chosen_prof)
    motion = load_motion_preset(chosen_mot)
    warnings = validate_kit_compatibility(template, raw_profile, motion, genre=genre, renderer=renderer)
    placement = resolve_caption_placement(raw_profile, template)
    if placement.reason:
        reasons.append(placement.reason)
    if placement.warning:
        warnings.append(placement.warning)

    return ProductionKit(
        template=template,
        profile=placement.profile,
        motion=motion,
        audio_mode=resolved_audio_mode,
        renderer=renderer,
        caption_language_mode=caption_language_mode,
        caption_placement_mode=placement.mode,
        reasons=tuple(reasons),
        warnings=tuple(warnings),
    )


def select_from_gpr(
    gpr_or_genre_context: dict[str, object],
    *,
    format_kind: FormatKind = "longform",
    region: Region = "ko",
    has_narration: bool = True,
) -> ProductionKit:
    """Resolve GPR.json or genre_context (via references/genre-crosswalk.yaml) into a ProductionKit."""
    from pathlib import Path
    from typing import cast
    import yaml

    raw_cap = gpr_or_genre_context.get("caption_genre")
    if not isinstance(raw_cap, str):
        crosswalk_path = Path(__file__).resolve().parents[4] / "references" / "genre-crosswalk.yaml"
        cw = yaml.safe_load(crosswalk_path.read_text(encoding="utf-8")) if crosswalk_path.is_file() else {}
        axes = gpr_or_genre_context.get("axes")
        raw_cap = "drama"
        if isinstance(axes, dict):
            for ax_name, sec_name in (("genre", "by_genre"), ("format", "by_format"), ("subgenre", "by_subgenre")):
                ax = axes.get(ax_name)
                vals = ax.get("values") if isinstance(ax, dict) else None
                if isinstance(vals, list) and vals:
                    ov = (cw.get(sec_name) or {}).get(str(vals[0]))
                    if isinstance(ov, dict) and isinstance(ov.get("caption_genre"), str):
                        raw_cap = ov["caption_genre"]
    valid_genres = set(SHORTS_ROUTING.keys())
    chosen = cast("Genre", raw_cap if raw_cap in valid_genres else "drama")
    return select_kit(format_kind=format_kind, genre=chosen, region=region, audio_mode="vo" if has_narration else "silent")
