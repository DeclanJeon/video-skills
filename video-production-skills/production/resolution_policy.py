"""Production draft-first / 480p-second resolution policy; postproduction owns 1080p upscale."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
import os
import re

from pydantic import JsonValue

from production.models import Capability, Clip, ContractError

PRODUCTION_MAX_SHORT_EDGE = 480
# DES-63 round 6 exception table: cuts whose detail 480p->upscale cannot recover.
# Native-resolution override should reference one of these (warning mode first).
RESOLUTION_EXCEPTIONS = (
    "face_closeup", "onscreen_text", "hero", "product_detail",
    "model_native_min_720p", "multishot_consistency", "none",
)
QUALITY_REVIEW_EXCEPTIONS = ("face_closeup", "onscreen_text")


def valid_resolution_exception(value: object) -> str | None:
    """Normalize a resolution_exception value; None when absent/invalid."""
    if isinstance(value, str) and value.strip().lower() in RESOLUTION_EXCEPTIONS:
        return value.strip().lower()
    return None


def _override_warnings(exception: str | None) -> list[str]:
    if exception and exception != "none":
        return []
    return [
        "resolution override without a resolution_exception reference "
        + f"({'|'.join(RESOLUTION_EXCEPTIONS)}); record which exception-table row justifies native resolution"
    ]
POST_UPSCALE_TARGET = "1080p"
POST_UPSCALE_SHORT_EDGE = 1080

_RES_P_RE = re.compile(r"(\d{3,4})\s*p\b", re.IGNORECASE)
_RES_WH_RE = re.compile(r"(\d{3,4})\s*[x×]\s*(\d{3,4})", re.IGNORECASE)


def parse_short_edge(label: str) -> int | None:
    """Parse short-edge pixel size from labels like '480p', '1080P', or '854x480'."""
    text = label.strip().lower()
    if match := _RES_P_RE.search(text):
        return int(match.group(1))
    if match_wh := _RES_WH_RE.search(text):
        return min(int(match_wh.group(1)), int(match_wh.group(2)))
    return None


def is_draft_mode(mode: str, provider_params: Mapping[str, JsonValue] | None = None) -> bool:
    """True when either capability.mode or clip provider_params selects draft mode."""
    if "draft" in mode.strip().lower():
        return True
    if not provider_params:
        return False
    if provider_params.get("draft") is True:
        return True
    tier = provider_params.get("quality_tier")
    return isinstance(tier, str) and tier.strip().lower() == "draft"


def is_480p_or_lower(width: int, height: int) -> bool:
    """True when the short edge of the generation resolution is <= 480px."""
    return min(width, height) <= PRODUCTION_MAX_SHORT_EDGE


def target_480p_dimensions(aspect: str = "16:9") -> tuple[int, int]:
    """Canonical even 480p generation dimensions for standard aspect ratios."""
    norm = aspect.strip()
    if norm == "9:16":
        return (480, 854)
    if norm == "1:1":
        return (480, 480)
    if norm == "4:5":
        return (480, 600)
    return (854, 480)


def select_production_generation_spec(
    *,
    supports_draft: bool,
    supported_resolutions: Sequence[str] = (),
    aspect: str = "16:9",
    override_resolution: str | None = None,
    override_reason: str | None = None,
    resolution_exception: str | None = None,
    recommended_resolution: str | None = None,
) -> dict[str, object]:
    """Deterministically choose draft mode first, else 480p, else model-recommended 720p, else lowest supported."""
    cleaned = [r.strip().lower() for r in supported_resolutions if r.strip()]
    ordered = sorted(cleaned, key=lambda r: (parse_short_edge(r) or 99999, r))
    supports_480p = (not ordered) or any((parse_short_edge(r) or 99999) <= PRODUCTION_MAX_SHORT_EDGE for r in ordered)
    lowest = ordered[0] if ordered else "480p"
    w480, h480 = target_480p_dimensions(aspect)

    if override_resolution and override_reason and override_reason.strip():
        edge = parse_short_edge(override_resolution)
        exception = valid_resolution_exception(resolution_exception)
        return {
            "policy": "explicit_override",
            "resolution_exception": exception or "none",
            "warnings": _override_warnings(exception),
            "draft": False,
            "quality_tier": override_resolution.strip().lower(),
            "resolution": override_resolution.strip().lower(),
            "override_reason": override_reason.strip(),
            "post_upscale_target": (
                POST_UPSCALE_TARGET
                if (edge is None or edge < POST_UPSCALE_SHORT_EDGE)
                else "none_already_1080p"
            ),
        }

    if supports_draft:
        res = "480p" if supports_480p else lowest
        out: dict[str, object] = {
            "policy": "draft_preferred",
            "draft": True,
            "quality_tier": "draft",
            "resolution": res,
            "post_upscale_target": POST_UPSCALE_TARGET,
        }
        if res == "480p":
            out["width"] = w480
            out["height"] = h480
        return out

    if supports_480p:
        return {
            "policy": "480p_default",
            "draft": False,
            "quality_tier": "480p",
            "resolution": "480p",
            "width": w480,
            "height": h480,
            "post_upscale_target": POST_UPSCALE_TARGET,
        }

    if recommended_resolution and recommended_resolution.strip().lower() == "720p":
        return {
            "policy": "model_recommended_720p",
            "draft": False,
            "quality_tier": "720p",
            "resolution": "720p",
            "resolution_exception": "model_native_min_720p",
            "post_upscale_target": POST_UPSCALE_TARGET,
        }

    low_edge = parse_short_edge(lowest)
    return {
        "policy": "fallback_lowest_supported",
        "draft": False,
        "quality_tier": "lowest_supported",
        "resolution": lowest,
        "fallback_reason": f"draft mode and 480p unsupported by model; selected lowest supported resolution ({lowest})",
        "post_upscale_target": (
            POST_UPSCALE_TARGET
            if (low_edge is None or low_edge < POST_UPSCALE_SHORT_EDGE)
            else "none_already_1080p"
        ),
    }


def enforce_production_resolution(capability: Capability, clip: Clip) -> dict[str, object]:
    """Fail-closed check in prepare_request: production uses draft mode or <=480p unless justified."""
    lock = os.environ.get("CP2_PRODUCTION_RESOLUTION_LOCK", "auto").strip().lower()
    if lock == "off":
        # Recorded in the returned dict so the generation log shows the lock was off.
        return {
            "ok": True,
            "policy": "disabled",
            "env_lock_off": True,
            "warnings": ["CP2_PRODUCTION_RESOLUTION_LOCK=off: production resolution policy disabled for this generation"],
        }

    params = clip.provider_params
    raw_policy = params.get("production_resolution_policy")
    policy = raw_policy if isinstance(raw_policy, str) else None

    if is_draft_mode(capability.mode, params):
        return {"ok": True, "policy": "draft", "post_upscale_target": POST_UPSCALE_TARGET}
    if is_480p_or_lower(capability.width, capability.height):
        return {"ok": True, "policy": "480p", "post_upscale_target": POST_UPSCALE_TARGET}

    override_reason = params.get("resolution_override_reason")
    if isinstance(override_reason, str) and override_reason.strip():
        exception = valid_resolution_exception(params.get("resolution_exception"))
        return {
            "ok": True,
            "policy": "explicit_override",
            "reason": override_reason.strip(),
            "resolution_exception": exception or "none",
            "warnings": _override_warnings(exception),
        }
    if policy in ("fallback_lowest_supported", "model_recommended_720p"):
        return {"ok": True, "policy": policy, "post_upscale_target": POST_UPSCALE_TARGET}

    if lock == "on" or policy in ("draft_preferred", "480p_default"):
        msg = (
            f"{clip.id}: production requires draft mode or <=480p resolution "
            + f"(got mode={capability.mode!r}, {capability.width}x{capability.height}); "
            + "postproduction handles 1080p upscale (provide resolution_override_reason to override)"
        )
        raise ContractError("resolution_policy", msg)
    return {
        "ok": True,
        "policy": "legacy_unpinned",
        "warnings": [
            f"{clip.id}: production resolution policy unpinned (legacy_unpinned); "
            + f"{capability.width}x{capability.height} passed without draft/480p pinning"
        ],
    }
