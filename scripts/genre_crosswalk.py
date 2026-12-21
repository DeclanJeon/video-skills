"""Resolve canonical cross-stage genre_context from GPR.json and references/genre-crosswalk.yaml."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
CROSSWALK_PATH = ROOT / "references" / "genre-crosswalk.yaml"
VERTICAL_LAYOUT_VOCAB_PATH = ROOT / "references" / "vertical-layout-vocabulary.yaml"
VERTICAL_LAYOUT_ALLOWED_ROUTES = {
    "R-REMIX-SHORTS",
    "R-BRANDED-SHORTS-EDIT",
    "R-LONG-TO-SHORTS",
    "R-CODE-MOTION",
    "R-REVIEW",
}
VERTICAL_LAYOUT_EXCLUDED_ROUTES = {"R-LIVE", "R-HYBRID"}


def load_crosswalk(path: Path | None = None) -> dict[str, Any]:
    target = path or CROSSWALK_PATH
    if not target.is_file():
        return {}
    return yaml.safe_load(target.read_text(encoding="utf-8")) or {}


def resolve_genre_context(gpr: dict[str, Any] | None, *, crosswalk: dict[str, Any] | None = None) -> dict[str, Any]:
    """Merge GPR.json axes with genre-crosswalk.yaml defaults -> canonical genre_context."""
    cw = crosswalk if crosswalk is not None else load_crosswalk()
    defaults = dict(cw.get("defaults") or {})
    ctx: dict[str, Any] = {
        "rhythm_profile": defaults.get("rhythm_profile", "standard_drama"),
        "prompt_profile": defaults.get("prompt_profile", "full_8block"),
        "motion_kit_preset": defaults.get("motion_kit_preset", "ai_tech_explainer"),
        "caption_genre": defaults.get("caption_genre", "drama"),
        "color_profile": dict(defaults.get("color_profile") or {"look": "docu_neutral", "max_clip_pct": 5.0, "delta_e_max": 8.0}),
        "audio_profile": dict(defaults.get("audio_profile") or {"target_lufs": -14.0, "jl_cut_min_ratio": 0.25}),
        "model_affinity": list(defaults.get("model_affinity") or []),
        "thumbnail_card": None,
        "axes_summary": {},
        "overlays": list((gpr or {}).get("overlays") or []),
        "route": (gpr or {}).get("route"),
    }
    if not isinstance(gpr, dict) or not gpr:
        return ctx

    cover = (gpr.get("delivery") or {}).get("cover_frame") if isinstance(gpr.get("delivery"), dict) else None
    if isinstance(cover, dict) and cover.get("mode") in ("first_frame", "picked_frame"):      # DES-62: optional; the key is absent when GPR has none
        ctx["cover_frame"] = {k: cover[k] for k in ("mode", "t_s") if k in cover}

    axes = gpr.get("axes") or {}
    summary: dict[str, list[str]] = {}
    for axis_name in ("genre", "format", "subgenre", "medium_family", "anim_style", "culture_style", "visual_aesthetic"):
        vals = (axes.get(axis_name) or {}).get("values") or []
        if vals:
            summary[axis_name] = [str(v) for v in vals]
    ctx["axes_summary"] = summary

    def _apply(section_name: str, key: str) -> None:
        sec = cw.get(section_name) or {}
        ov = sec.get(key)
        if not isinstance(ov, dict):
            return
        for k in ("rhythm_profile", "prompt_profile", "motion_kit_preset", "caption_genre", "thumbnail_card", "prompt_style_lock", "lookdev_preset"):
            if ov.get(k):
                ctx[k] = ov[k]
        if isinstance(ov.get("color_profile"), dict):
            ctx["color_profile"].update(ov["color_profile"])
        if isinstance(ov.get("audio_profile"), dict):
            ctx["audio_profile"].update(ov["audio_profile"])
        if isinstance(ov.get("model_affinity"), list) and ov["model_affinity"]:
            ctx["model_affinity"] = list(ov["model_affinity"])

    for g in summary.get("genre", []):
        _apply("by_genre", g)
    for fmt in summary.get("format", []):
        _apply("by_format", fmt)
    for sub in summary.get("subgenre", []):
        _apply("by_subgenre", sub)
    for mf in summary.get("medium_family", []):
        _apply("by_medium_family", mf)
    for st in summary.get("anim_style", []):
        _apply("by_anim_style", st)

    # DES-63 §2.2 & §5.3: Activate 16-layout vertical vocabulary ONLY for 9:16 informational/ad/remix/branded/code-motion routes.
    # NEVER auto-inject into narrative drama routes (R-LIVE, R-HYBRID; DES-18 letterbox_16x9).
    delivery = gpr.get("delivery") if isinstance(gpr.get("delivery"), dict) else {}
    delivery_aspect = str(delivery.get("delivery_aspect") or delivery.get("aspect") or "").strip()
    route = str(ctx.get("route") or "").strip()
    overlays = set(str(o) for o in (ctx.get("overlays") or []))
    if (
        delivery_aspect == "9:16"
        and route not in VERTICAL_LAYOUT_EXCLUDED_ROUTES
        and (route in VERTICAL_LAYOUT_ALLOWED_ROUTES or "O-AD" in overlays)
    ):
        ctx["vertical_layout_vocab"] = {
            "enabled": True,
            "vocabulary_path": "references/vertical-layout-vocabulary.yaml",
            "reason": f"9:16 {route or 'O-AD'} eligible for DES-63 vertical layout vocabulary",
        }

    return ctx
