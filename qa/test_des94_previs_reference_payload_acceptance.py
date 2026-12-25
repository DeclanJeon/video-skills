"""DES-94 W18/AT09: exact previs reference payload order through production preparation."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [
    str(ROOT / "scripts"),
    str(ROOT / "video-preproduction-skills" / "scripts"),
    str(ROOT / "video-production-skills"),
    str(ROOT / "qa"),
]

import scene_prompt_compile as spc  # noqa: E402
from generation_manifest import compile_state, freeze_gmf  # noqa: E402
from production.approval import clip_configuration_hash, requested_audio  # noqa: E402
from production.bindings import prepare_request  # noqa: E402
from production.executor import audit_host_call, prepare_host_call  # noqa: E402
from production.models import (  # noqa: E402
    ApprovedConfig,
    Authority,
    Binding,
    Capability,
    ContractError,
    ModeReferenceCap,
    ModeReferenceCaps,
    Pin,
)
from test_des94_scene_emitter_freeze import (  # noqa: E402
    make_fixture,
    register_file,
    sha,
    write_coverage,
    write_ledger,
    write_previs_bundle,
)

CUT = "S01-C03"
GEN = f"PV-{CUT}"
EXPECTED_ORDER = (
    "REF-S01-C03-plate",
    "REF-CHR-01-front",
    "REF-WRD-01b-costume",
    "REF-LOC-02",
)


def _frozen_state(root: Path):
    artifacts = make_fixture(root)
    write_previs_bundle(root, artifacts)
    first = spc.compile_project(root)
    assert first["ok"], first
    register_file(artifacts, root, "GEN-01", "06_prompt/GEN-01.json")
    write_ledger(root, artifacts)
    compiled = spc.compile_project(root)
    assert compiled["ok"], compiled
    write_coverage(root, artifacts)
    result = freeze_gmf(root, root / "06_prompt/batch.json")
    assert result["ok"], result
    return compile_state(root)


def _write_pin(root: Path, pin_id: str, rel: str, text: str) -> Pin:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return Pin(id=pin_id, version="1", sha256=sha(path), path=rel)


def _capability(root: Path, clip) -> Capability:
    return Capability(
        account="fixture-higgsfield-account",
        model="hf_mult_motion_control",
        transport="higgsfield",
        mode="video_edit",
        observed_mode="video_edit",
        roles=("camera_motion", "identity_ref", "costume_ref", "location_ref"),
        modalities=("video", "image"),
        max_references=4,
        max_active=1,
        durations=(clip.duration_s,),
        width=854,
        height=480,
        audio=False,
        evidence=_write_pin(root, "hf-capability", "production-evidence/hf-capability.txt", "offline Higgsfield capability fixture"),
        mode_reference_caps=ModeReferenceCaps(video_edit=ModeReferenceCap(images=3, videos=1, audio=0, entities=True)),
    )


def _authority(root: Path, state, clip, capability: Capability) -> Authority:
    grant = ApprovedConfig(
        clip_id=clip.id,
        scope_revision=state.batch.scope_revision,
        coverage_hash=state.coverage_source.sha256,
        clip_hash=clip_configuration_hash(clip),
        duration_s=clip.duration_s,
        width=capability.width,
        height=capability.height,
        audio_requested=requested_audio(state, clip.id),
        audio_path=clip.audio_path,
    )
    return Authority(
        id="AP-PV-C03",
        clips=(clip.id,),
        allowed_hashes=tuple([clip.prompt.sha256, *(pin.sha256 for pin in clip.assets)]),
        configurations=(grant,),
        account=capability.account,
        model=capability.model,
        transport=capability.transport,
        mode=capability.mode,
        max_attempts=1,
        max_active=1,
        upload=True,
        generation=True,
        evidence=_write_pin(root, "hf-authority", "production-evidence/hf-authority.txt", "offline approval fixture; not a provider consent"),
    )


def _refplan(root: Path) -> dict:
    return json.loads((root / f"06_prompt/{GEN}.refplan.json").read_text(encoding="utf-8"))


def _ordered_bindings(clip, refplan: dict, *, order: tuple[str, ...] | None = None) -> tuple[Binding, ...]:
    elements = {str(item["asset"]).split("@", 1)[0]: item for item in refplan["elements"] if item["delivery"] == "reference"}
    pins = {pin.id: pin for pin in clip.assets}
    ordered_ids = order or tuple(pin.id for pin in clip.assets)
    bindings = []
    for pin_id in ordered_ids:
        pin = pins[pin_id]
        element = elements[pin_id]
        native = f"media-{pin.sha256[:16]}"
        bindings.append(Binding(
            pin=pin,
            role=element["role"],
            modality=next(item["kind"] for item in refplan["uploads"] if str(item["asset"]).split("@", 1)[0] == pin_id),
            imports=tuple(element.get("imports") or ()),
            excludes=tuple(element.get("excludes") or ()),
            native_asset_id=f"asset-{pin.sha256[:16]}",
            native_reference_id=native,
            ready=True,
        ))
    return tuple(bindings)


def _prepare(root: Path):
    state = _frozen_state(root)
    clip = next(item for item in state.batch.clips if item.id == GEN)
    capability = _capability(root, clip)
    authority = _authority(root, state, clip, capability)
    refplan = _refplan(root)
    bindings = _ordered_bindings(clip, refplan)
    packet = prepare_request(state, clip.id, capability, authority, bindings, root)
    return state, clip, refplan, bindings, packet


def test_previs_reference_payload_order_and_hashes_reach_the_host_envelope(tmp_path):
    root = tmp_path
    state, clip, refplan, bindings, packet = _prepare(root)

    uploads = refplan["uploads"]
    assert tuple(str(item["asset"]).split("@", 1)[0] for item in uploads) == EXPECTED_ORDER
    assert uploads[0]["kind"] == "video"
    assert uploads[0]["role"] == "camera_motion"
    assert uploads[0]["slot_index"] == 1
    assert [item["slot_index"] for item in uploads[1:]] == [1, 2, 3]
    assert [item["role"] for item in uploads[1:]] == ["identity_ref", "costume_ref", "location_ref"]

    pins = {pin.id: pin for pin in clip.assets}
    assert tuple(pin.id for pin in clip.assets) == EXPECTED_ORDER
    for item in uploads:
        asset_id = str(item["asset"]).split("@", 1)[0]
        assert sha(root / item["path"]) == pins[asset_id].sha256

    assert tuple(binding.pin.id for binding in bindings) == EXPECTED_ORDER
    assert tuple(binding.pin.sha256 for binding in bindings) == tuple(pin.sha256 for pin in clip.assets)
    assert tuple(binding.pin.id for binding in packet.bindings) == EXPECTED_ORDER
    assert hashlib.sha256(packet.prompt_text.encode("utf-8")).hexdigest() == clip.prompt.sha256

    envelope = prepare_host_call(packet)
    assert envelope["format"] == "sequence-generation-call/1"
    assert envelope["submitted"] is False
    assert envelope["tool"] == "mcp:higgsfield/generate_video"
    params = envelope["arguments"]["params"]
    assert params["model"] == "hf_mult_motion_control"
    expected_media = [f"media-{pin.sha256[:16]}" for pin in clip.assets]
    assert [media["value"] for media in params["medias"]] == expected_media
    assert [media["role"] for media in params["medias"]] == ["video", "image", "image", "image"]
    assert params["prompt"] == packet.prompt_text
    audit = audit_host_call(packet, envelope)
    assert audit.reference_ids == tuple(expected_media)
    assert audit.submitted is False


def test_out_of_order_previs_bindings_are_rejected_at_prepare_time(tmp_path):
    root = tmp_path
    state = _frozen_state(root)
    clip = next(item for item in state.batch.clips if item.id == GEN)
    capability = _capability(root, clip)
    authority = _authority(root, state, clip, capability)
    refplan = _refplan(root)
    out_of_order = (
        "REF-S01-C03-plate",
        "REF-LOC-02",
        "REF-WRD-01b-costume",
        "REF-CHR-01-front",
    )
    bindings = _ordered_bindings(clip, refplan, order=out_of_order)

    with pytest.raises(ContractError, match="order"):
        prepare_request(state, clip.id, capability, authority, bindings, root)


def test_previs_binding_role_and_attributes_must_match_frozen_refplan(tmp_path):
    root = tmp_path
    state, clip, refplan, bindings, _packet = _prepare(root)
    capability = _capability(root, clip)
    authority = _authority(root, state, clip, capability)
    drifted = []
    for binding in bindings:
        if binding.pin.id == "REF-CHR-01-front":
            binding = binding.model_copy(update={"role": "location_ref", "imports": ("background",), "excludes": ("text",)})
        drifted.append(binding)

    with pytest.raises(ContractError, match="reference contract"):
        prepare_request(state, clip.id, capability, authority, tuple(drifted), root)


def test_previs_target_model_cannot_be_rebound_after_freeze(tmp_path):
    root = tmp_path
    state, clip, _refplan, bindings, _packet = _prepare(root)
    wrong_model = "hf_mult_motion_control_flash"
    provider_params = dict(clip.provider_params)
    provider_params["target_model"] = wrong_model
    provider_params["prompt_card"] = wrong_model
    if isinstance(provider_params.get("model_binding"), dict):
        provider_params["model_binding"] = {
            **provider_params["model_binding"],
            "target_model": wrong_model,
            "prompt_card": wrong_model,
        }
    tampered_clip = clip.model_copy(update={"provider_params": provider_params})
    tampered_batch = state.batch.model_copy(update={"clips": tuple(tampered_clip if item.id == clip.id else item for item in state.batch.clips)})
    tampered_state = state.model_copy(update={"batch": tampered_batch})
    capability = _capability(root, clip).model_copy(update={"model": wrong_model})
    authority = _authority(root, tampered_state, tampered_clip, capability)

    with pytest.raises(ContractError, match="frozen target_model"):
        prepare_request(tampered_state, tampered_clip.id, capability, authority, bindings, root)
