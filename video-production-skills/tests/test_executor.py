"""DES-94 W14: Prepared packets become deterministic, unsubmitted host call envelopes."""
import hashlib
import json
from pathlib import Path

import pytest

from conftest import configurations, pin, require
from production.models import Binding, ContractError, ModeReferenceCap, ModeReferenceCaps


def _digest(tool: str, arguments: dict) -> str:
    return hashlib.sha256(json.dumps({"tool": tool, "arguments": arguments}, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _motion_state(seed, tmp_path: Path, *, model: str, host: str, usage: str = "source_edit", provider_extra: dict | None = None, duration_s: float | None = None, extra_images: int = 0):
    plate = pin(tmp_path, "plate_C1.mp4", "synthetic plate bytes; not a video")
    clip = seed.batch.clips[0]
    binding_evidence = {
        "prompt_card": model,
        "host": host,
        "target_model": model,
        "status": "unverified",
        "evidence": "fixture-binding",
    }
    provider_params = {
        "generation_mode": "video_edit",
        "previs_usage": usage,
        "target_model": model,
        "host": host,
        "prompt_card": model,
        "model_binding": binding_evidence,
    }
    if provider_extra:
        provider_params.update(provider_extra)
    extras = tuple(pin(tmp_path, f"extra-{idx}.txt", f"synthetic extra identity {idx}") for idx in range(extra_images))
    updates = {"assets": (plate, *clip.assets, *extras), "provider_params": provider_params}
    if duration_s is not None:
        updates["duration_s"] = duration_s
    clip = clip.model_copy(update=updates)
    state = seed.model_copy(update={"batch": seed.batch.model_copy(update={"clips": (clip, *seed.batch.clips[1:])})})
    return state, plate


def _motion_capability(capability, *, model: str, host: str, duration_s: float = 2.0, image_cap: int = 4):
    caps = ModeReferenceCaps(video_edit=ModeReferenceCap(images=image_cap, videos=1))
    return capability.model_copy(update={
        "account": f"{host}-account",
        "model": model,
        "transport": host,
        "mode": "video_edit",
        "observed_mode": "video_edit",
        "roles": ("asset", "camera_motion"),
        "modalities": ("image", "video"),
        "mode_reference_caps": caps,
        "max_references": image_cap + 1,
        "durations": (duration_s,),
    })


def _motion_authority(state, cap, authority):
    hashes = tuple(p.sha256 for c in state.batch.clips for p in (c.prompt, *c.assets))
    return authority.model_copy(update={
        "account": cap.account,
        "model": cap.model,
        "transport": cap.transport,
        "mode": cap.mode,
        "configurations": configurations(state, cap),
        "allowed_hashes": hashes,
    })


def _motion_bindings(state, plate, *, video_id: str = "video-ref-1", image_id: str = "image-ref-1"):
    clip = state.batch.clips[0]
    image_assets = tuple(asset for asset in clip.assets if asset.id != plate.id)
    return (
        Binding(pin=plate, role="camera_motion", modality="video", imports=("camera_motion",),
                native_asset_id="plate-asset", native_reference_id=video_id, ready=True),
        *(Binding(pin=asset, role="asset", modality="image", imports=("identity",),
                  native_asset_id=f"face-asset-{idx}", native_reference_id=image_id if idx == 0 else f"{image_id}-{idx}", ready=True)
          for idx, asset in enumerate(image_assets)),
    )


def _prepare_motion(seed, capability, authority, tmp_path, *, model: str, host: str, usage: str = "source_edit", video_id: str = "video-ref-1", image_id: str = "image-ref-1", provider_extra: dict | None = None, duration_s: float = 2.0, extra_images: int = 0, image_cap: int = 4):
    state, plate = _motion_state(seed, tmp_path, model=model, host=host, usage=usage, provider_extra=provider_extra, duration_s=duration_s, extra_images=extra_images)
    cap = _motion_capability(capability, model=model, host=host, duration_s=duration_s, image_cap=image_cap)
    auth = _motion_authority(state, cap, authority)
    bindings = _motion_bindings(state, plate, video_id=video_id, image_id=image_id)
    return require("bindings", "prepare_request")(state, "C1", cap, auth, bindings, tmp_path)


def test_fake_host_envelope_preserves_prompt_bytes_and_reference_order(seed, capability, authority, tmp_path):
    packet = _prepare_motion(seed, capability, authority, tmp_path, model="fixture-edit", host="fake")

    envelope = require("executor", "prepare_host_call")(packet)

    assert envelope["format"] == "sequence-generation-call/1"
    assert envelope["submitted"] is False
    assert envelope["arguments"]["prompt"] == packet.prompt_text
    assert hashlib.sha256(envelope["arguments"]["prompt"].encode()).hexdigest() == packet.prompt.sha256
    assert envelope["arguments"]["reference_ids"] == ["video-ref-1", "image-ref-1"]
    assert envelope["arguments"]["model"] == "fixture-edit"
    require("executor", "audit_host_call")(packet, envelope)


@pytest.mark.parametrize("field,value", [
    ("prompt", "rewritten by executor"),
    ("reference_ids", ["image-ref-1", "video-ref-1"]),
    ("model", "other-model"),
])
def test_audit_host_call_rejects_tampered_prompt_order_or_model(seed, capability, authority, tmp_path, field, value):
    packet = _prepare_motion(seed, capability, authority, tmp_path, model="fixture-edit", host="fake")
    envelope = require("executor", "prepare_host_call")(packet)
    envelope = json.loads(json.dumps(envelope))
    envelope["arguments"][field] = value
    envelope["call_sha256"] = _digest(envelope["tool"], envelope["arguments"])

    with pytest.raises(ContractError, match="executor|prompt|selection|model"):
        require("executor", "audit_host_call")(packet, envelope)


@pytest.mark.parametrize("usage,intent", [("source_edit", "edit"), ("motion_reference", "reference")])
def test_newtake_envelope_maps_previs_usage_without_reordering(seed, capability, authority, tmp_path, usage, intent):
    packet = _prepare_motion(seed, capability, authority, tmp_path, model="seedance_2_6_flash", host="newtake", usage=usage)

    envelope = require("executor", "prepare_host_call")(packet, {"projectId": "project-1"})
    args = envelope["arguments"]

    assert envelope["tool"] == "mcp:newtake/create_node"
    assert args["projectId"] == "project-1"
    assert args["model"] == "seedance_2_6_flash"
    assert args["intent"] == intent
    assert args["prompt"] == packet.prompt_text
    assert args["left"] == ["video-ref-1", "image-ref-1"]
    assert args["run"] is False
    require("executor", "audit_host_call")(packet, envelope, {"projectId": "project-1"})


def test_higgsfield_envelope_uses_confirmed_media_ids_and_genjutsu_roles(seed, capability, authority, tmp_path):
    video_id = "11111111-1111-4111-8111-111111111111"
    image_id = "22222222-2222-4222-8222-222222222222"
    packet = _prepare_motion(seed, capability, authority, tmp_path, model="hf_mult_motion_control", host="higgsfield", video_id=video_id, image_id=image_id, provider_extra={"resolution": "720p"})

    envelope = require("executor", "prepare_host_call")(packet)
    params = envelope["arguments"]["params"]

    assert envelope["tool"] == "mcp:higgsfield/generate_video"
    assert params["model"] == "hf_mult_motion_control"
    assert params["prompt"] == packet.prompt_text
    assert params["count"] == 1
    assert params["resolution"] == "720p"
    assert "duration" not in params
    assert [m["value"] for m in params["medias"]] == [video_id, image_id]
    assert [m["role"] for m in params["medias"]] == ["video", "image"]
    require("executor", "audit_host_call")(packet, envelope)


def test_higgsfield_envelope_rejects_local_paths_instead_of_confirmed_media(seed, capability, authority, tmp_path):
    packet = _prepare_motion(
        seed, capability, authority, tmp_path,
        model="hf_mult_motion_control", host="higgsfield",
        video_id="04_board/previs/C1/plate.mp4",
    )

    with pytest.raises(ContractError, match="confirmed media"):
        require("executor", "prepare_host_call")(packet)


def test_executor_fails_closed_for_unknown_host(seed, capability, authority, tmp_path):
    packet = _prepare_motion(seed, capability, authority, tmp_path, model="fixture-edit", host="unknown-host")

    with pytest.raises(ContractError, match="unsupported host"):
        require("executor", "prepare_host_call")(packet)


def test_executor_rejects_generation_semantics_injected_only_by_host_profile(seed, capability, authority, tmp_path):
    video_id = "11111111-1111-4111-8111-111111111111"
    packet = _prepare_motion(seed, capability, authority, tmp_path, model="hf_mult_motion_control", host="higgsfield", video_id=video_id)

    with pytest.raises(ContractError, match="resolution"):
        require("executor", "prepare_host_call")(packet, {"resolution": "1080p"})


def test_newtake_refuses_fractional_duration_instead_of_rounding(seed, capability, authority, tmp_path):
    packet = _prepare_motion(seed, capability, authority, tmp_path, model="seedance_2_6_flash", host="newtake", duration_s=2.5)

    with pytest.raises(ContractError, match="duration"):
        require("executor", "prepare_host_call")(packet)


def test_higgsfield_executor_rejects_unimplemented_models_fail_closed(seed, capability, authority, tmp_path):
    packet = _prepare_motion(seed, capability, authority, tmp_path, model="hf_mult_replace_object", host="higgsfield")

    with pytest.raises(ContractError, match="unsupported Higgsfield model"):
        require("executor", "prepare_host_call")(packet)


def test_genjutsu_flash_enforces_its_ten_image_model_card_cap(seed, capability, authority, tmp_path):
    packet = _prepare_motion(
        seed, capability, authority, tmp_path,
        model="hf_mult_motion_control_flash", host="higgsfield",
        extra_images=10, image_cap=11,
    )

    with pytest.raises(ContractError, match="at most 10 reference images"):
        require("executor", "prepare_host_call")(packet)


def test_audit_host_call_rejects_top_level_executor_fields_the_model_would_ignore(seed, capability, authority, tmp_path):
    packet = _prepare_motion(seed, capability, authority, tmp_path, model="fixture-edit", host="fake")
    envelope = require("executor", "prepare_host_call")(packet)
    envelope = json.loads(json.dumps(envelope))
    envelope["run"] = True

    with pytest.raises(ContractError, match="executor"):
        require("executor", "audit_host_call")(packet, envelope)


def test_executor_rejects_unknown_host_profile_keys_instead_of_ignoring_them(seed, capability, authority, tmp_path):
    packet = _prepare_motion(seed, capability, authority, tmp_path, model="seedance_2_6_flash", host="newtake")

    with pytest.raises(ContractError, match="host_profile"):
        require("executor", "prepare_host_call")(packet, {"project_id": "wrong-key"})


def test_executor_rejects_wrong_type_for_newtake_project_context(seed, capability, authority, tmp_path):
    packet = _prepare_motion(seed, capability, authority, tmp_path, model="seedance_2_6_flash", host="newtake")

    with pytest.raises(ContractError, match="projectId"):
        require("executor", "prepare_host_call")(packet, {"projectId": 123})
