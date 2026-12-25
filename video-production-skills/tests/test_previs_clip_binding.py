"""DES-60 P0 spike: a previs cut (BoneDry plate video + identity image) must prepare in `video_edit` mode."""
import pytest
from production.models import (
    Authority, Binding, ContractError, ModeReferenceCap, ModeReferenceCaps, State,
)
from conftest import configurations, pin, require


def _previs_state(seed, tmp_path):
    plate = pin(tmp_path, "plate_C1.mp4", "synthetic plate bytes; not a video")
    clip = seed.batch.clips[0]
    clip = clip.model_copy(update={"assets": (plate, *clip.assets), "provider_params": {"generation_mode": "video_edit", "previs_bundle": "04_board/previs/C1/motion-bundle.json"}})
    state = seed.model_copy(update={"batch": seed.batch.model_copy(update={"clips": (clip, *seed.batch.clips[1:])})})
    return state, plate


def _bindings(state, plate):
    face = next(asset for asset in state.batch.clips[0].assets if asset != plate)
    return (
        Binding(pin=plate, role="camera_motion", modality="video", imports=("camera", "blocking"),
                native_asset_id="plate-asset", native_reference_id="plate-ref", ready=True),
        Binding(pin=face, role="asset", modality="image", imports=("identity",),
                native_asset_id="face-asset", native_reference_id="face-ref", ready=True),
    )


def _cap(capability, **kw):
    caps = ModeReferenceCaps(video_edit=ModeReferenceCap(images=4, videos=1))
    return capability.model_copy(update={"mode": "video_edit", "observed_mode": "video_edit",
        "roles": ("asset", "state", "camera_motion"), "mode_reference_caps": caps, **kw})


def _auth(state, cap, plate, authority):
    hashes = tuple(p.sha256 for c in state.batch.clips for p in (c.prompt, *c.assets))
    return authority.model_copy(update={"mode": "video_edit", "configurations": configurations(state, cap), "allowed_hashes": hashes})


def test_previs_clip_prepares_with_plate_video_and_identity_image(seed, capability, authority, tmp_path):
    state, plate = _previs_state(seed, tmp_path)
    cap = _cap(capability)
    packet = require("bindings", "prepare_request")(state, "C1", cap, _auth(state, cap, plate, authority), _bindings(state, plate), tmp_path)
    assert {b.role for b in packet.bindings} == {"camera_motion", "asset"}
    assert packet.capability.mode == "video_edit"


def test_previs_clip_rejected_when_mode_has_no_video_slot(seed, capability, authority, tmp_path):
    state, plate = _previs_state(seed, tmp_path)
    cap = _cap(capability, mode_reference_caps=ModeReferenceCaps(video_edit=ModeReferenceCap(images=4, videos=0)))
    with pytest.raises(ContractError, match="slot_cap"):
        require("bindings", "prepare_request")(state, "C1", cap, _auth(state, cap, plate, authority), _bindings(state, plate), tmp_path)


def test_previs_clip_rejected_when_capability_mode_is_not_video_edit(seed, capability, authority, tmp_path):
    state, plate = _previs_state(seed, tmp_path)
    cap = _cap(capability, mode="r2v", observed_mode="r2v")
    with pytest.raises(ContractError, match="mode"):
        require("bindings", "prepare_request")(state, "C1", cap, _auth(state, cap, plate, authority), _bindings(state, plate), tmp_path)


def test_previs_usage_without_legacy_bundle_still_enforces_frozen_reference_order(seed, capability, authority, tmp_path):
    state, plate = _previs_state(seed, tmp_path)
    clip = state.batch.clips[0]
    reordered = tuple(reversed(clip.assets))
    clip = clip.model_copy(update={
        "assets": reordered,
        "provider_params": {"generation_mode": "video_edit", "previs_usage": "source_edit"},
    })
    state = state.model_copy(update={"batch": state.batch.model_copy(update={"clips": (clip, *state.batch.clips[1:])})})
    cap = _cap(capability)

    with pytest.raises(ContractError, match="order"):
        require("bindings", "prepare_request")(state, "C1", cap, _auth(state, cap, plate, authority), _bindings(state, plate), tmp_path)
