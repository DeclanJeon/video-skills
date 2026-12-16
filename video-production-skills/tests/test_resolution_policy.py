"""Tests for production draft-first / 480p-second resolution policy."""
from __future__ import annotations

import pytest

from production.bindings import prepare_request
from production.models import Binding, ContractError
from production.resolution_policy import (
    POST_UPSCALE_TARGET,
    enforce_production_resolution,
    is_480p_or_lower,
    is_draft_mode,
    select_production_generation_spec,
    target_480p_dimensions,
)
from tests.conftest import configurations


def test_select_prefers_draft_first_then_480p_then_lowest_supported() -> None:
    draft_spec = select_production_generation_spec(
        supports_draft=True,
        supported_resolutions=["540p", "720p", "1080p"],
        aspect="16:9",
    )
    assert draft_spec["policy"] == "draft_preferred"
    assert draft_spec["draft"] is True
    assert draft_spec["quality_tier"] == "draft"
    assert draft_spec["post_upscale_target"] == POST_UPSCALE_TARGET

    spec_480 = select_production_generation_spec(
        supports_draft=False,
        supported_resolutions=["480p", "720p", "1080p"],
        aspect="9:16",
    )
    assert spec_480["policy"] == "480p_default"
    assert spec_480["draft"] is False
    assert spec_480["resolution"] == "480p"
    assert (spec_480["width"], spec_480["height"]) == (480, 854)
    assert spec_480["post_upscale_target"] == POST_UPSCALE_TARGET

    fallback_spec = select_production_generation_spec(
        supports_draft=False,
        supported_resolutions=["720p", "1080p"],
        aspect="16:9",
    )
    assert fallback_spec["policy"] == "fallback_lowest_supported"
    assert fallback_spec["resolution"] == "720p"
    assert "480p unsupported" in str(fallback_spec["fallback_reason"])
    assert fallback_spec["post_upscale_target"] == POST_UPSCALE_TARGET


def test_explicit_override_requires_reason() -> None:
    no_reason = select_production_generation_spec(
        supports_draft=False,
        supported_resolutions=["480p", "1080p"],
        override_resolution="1080p",
        override_reason="",
    )
    assert no_reason["policy"] == "480p_default"
    assert no_reason["resolution"] == "480p"

    with_reason = select_production_generation_spec(
        supports_draft=False,
        supported_resolutions=["480p", "1080p"],
        override_resolution="1080p",
        override_reason="client explicitly requested native 1080p hero plate",
    )
    assert with_reason["policy"] == "explicit_override"
    assert with_reason["resolution"] == "1080p"
    assert with_reason["post_upscale_target"] == "none_already_1080p"


def test_helpers_and_dimensions() -> None:
    assert is_draft_mode("draft_i2v") is True
    assert is_draft_mode("r2v", {"draft": True}) is True
    assert is_draft_mode("r2v", {"quality_tier": "draft"}) is True
    assert is_draft_mode("r2v", {"quality_tier": "480p"}) is False
    assert is_480p_or_lower(854, 480) is True
    assert is_480p_or_lower(480, 854) is True
    assert is_480p_or_lower(1280, 720) is False
    assert target_480p_dimensions("16:9") == (854, 480)
    assert target_480p_dimensions("9:16") == (480, 854)
    assert target_480p_dimensions("1:1") == (480, 480)


def test_prepare_request_blocks_high_res_non_draft_when_480p_policy_set(tmp_path, seed, capability, authority) -> None:
    clip0 = seed.batch.clips[0].model_copy(
        update={
            "provider_params": {
                "production_resolution_policy": "480p_default",
                "resolution": "480p",
                "post_upscale_target": "1080p",
            }
        }
    )
    state = seed.model_copy(
        update={"batch": seed.batch.model_copy(update={"clips": (clip0, *seed.batch.clips[1:])})}
    )
    auth_720 = authority.model_copy(update={"configurations": configurations(state, capability)})
    binding = Binding(
        pin=clip0.assets[0],
        role="asset",
        modality="image",
        imports=("identity",),
        native_asset_id="na-1",
        native_reference_id="nr-1",
        ready=True,
    )
    with pytest.raises(ContractError, match="resolution_policy"):
        prepare_request(state, clip0.id, capability, auth_720, (binding,), tmp_path)

    cap_480 = capability.model_copy(update={"width": 854, "height": 480})
    auth_480 = authority.model_copy(update={"configurations": configurations(state, cap_480)})
    prepared = prepare_request(state, clip0.id, cap_480, auth_480, (binding,), tmp_path)
    assert prepared.capability.height == 480

    cap_draft = capability.model_copy(update={"mode": "draft", "observed_mode": "draft"})
    auth_draft = authority.model_copy(
        update={"mode": "draft", "configurations": configurations(state, cap_draft)}
    )
    prepared_draft = prepare_request(state, clip0.id, cap_draft, auth_draft, (binding,), tmp_path)
    assert prepared_draft.capability.mode == "draft"


def test_enforce_allows_explicit_override_and_fallback(seed, capability) -> None:
    override_clip = seed.batch.clips[0].model_copy(
        update={
            "provider_params": {
                "production_resolution_policy": "explicit_override",
                "resolution_override_reason": "user approved native 720p",
            }
        }
    )
    assert enforce_production_resolution(capability, override_clip)["policy"] == "explicit_override"

    fallback_clip = seed.batch.clips[0].model_copy(
        update={"provider_params": {"production_resolution_policy": "fallback_lowest_supported"}}
    )
    assert enforce_production_resolution(capability, fallback_clip)["policy"] == "fallback_lowest_supported"
