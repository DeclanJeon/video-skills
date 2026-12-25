"""DES-94 W12: compiled provider identity must match the exact Capability being prepared."""
import pytest

from production.models import Binding, ContractError
from conftest import configurations, require


def native(seed):
    asset = seed.batch.clips[0].assets[0]
    return Binding(pin=asset, role="asset", modality="image", imports=("identity",), native_asset_id="local-fixture-asset", native_reference_id="local-fixture-ref", ready=True)


def _state_with_params(seed, params):
    clip = seed.batch.clips[0].model_copy(update={"provider_params": params})
    return seed.model_copy(update={"batch": seed.batch.model_copy(update={"clips": (clip, *seed.batch.clips[1:])})})


def _authority_for(state, capability, authority):
    return authority.model_copy(update={
        "configurations": configurations(state, capability),
        "account": capability.account,
        "model": capability.model,
        "transport": capability.transport,
        "mode": capability.mode,
    })


def _prepare_with_params(seed, capability, authority, tmp_path, params):
    state = _state_with_params(seed, params)
    auth = _authority_for(state, capability, authority)
    return require("bindings", "prepare_request")(state, "C1", capability, auth, (native(state),), tmp_path)


def test_matching_provider_identity_and_binding_evidence_prepare(seed, capability, authority, tmp_path):
    packet = _prepare_with_params(seed, capability, authority, tmp_path, {
        "target_model": "fixture-model",
        "host": "offline-receipt",
        "generation_mode": "unlimited",
        "prompt_card": "fixture-card",
        "model_binding": {
            "prompt_card": "fixture-card",
            "host": "offline-receipt",
            "target_model": "fixture-model",
            "status": "unverified",
            "evidence": "fixture-binding",
        },
    })
    assert packet.provider_params["target_model"] == "fixture-model"


@pytest.mark.parametrize("params,match", [
    ({"target_model": "other-model"}, "target_model"),
    ({"host": "other-host"}, "host"),
    ({"generation_mode": "video_edit"}, "generation_mode"),
    ({"previs_usage": "source_edit"}, "generation_mode"),
])
def test_provider_identity_mismatch_fails_closed(seed, capability, authority, tmp_path, params, match):
    with pytest.raises(ContractError, match=match):
        _prepare_with_params(seed, capability, authority, tmp_path, params)


@pytest.mark.parametrize("binding,match", [
    ({"prompt_card": "fixture-card", "host": "offline-receipt", "target_model": "other"}, "target_model"),
    ({"prompt_card": "fixture-card", "host": "other", "target_model": "fixture-model"}, "host"),
    ({"prompt_card": "other", "host": "offline-receipt", "target_model": "fixture-model"}, "prompt_card"),
    ({"host": "offline-receipt", "target_model": "fixture-model"}, "prompt_card"),
])
def test_model_binding_evidence_must_match_packet_identity(seed, capability, authority, tmp_path, binding, match):
    params = {
        "target_model": "fixture-model",
        "host": "offline-receipt",
        "generation_mode": "unlimited",
        "prompt_card": "fixture-card",
        "model_binding": binding,
    }
    with pytest.raises(ContractError, match=match):
        _prepare_with_params(seed, capability, authority, tmp_path, params)


def test_generic_compiled_target_accepts_any_production_time_model(seed, capability, authority, tmp_path):
    """DES-47: a project that chose no model compiles the host-agnostic generic shape, so the
    production-time capability is the model decision — 'generic' must not be treated as a specific
    compiled model that mismatches. Specific compiled models still fail closed (see mismatch tests)."""
    packet = _prepare_with_params(seed, capability, authority, tmp_path, {
        "target_model": "generic",
        "generation_mode": "unlimited",
    })
    assert packet.provider_params["target_model"] == "generic"
