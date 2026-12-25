"""Pure Prepared→host-call conversion.

This module never uploads, submits, estimates cost, or creates remote state.  It
only builds an unsubmitted `sequence-generation-call/1` envelope from an already
prepared packet.  Prompt bytes and binding order are authoritative inputs, never
material for rewriting or reordering.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from typing import cast

from pydantic import JsonValue

from production.adapters import NativeAudit, NativeCall
from production.files import packet_hash
from production.models import ContractError, Prepared


def _canonical_host(value: str) -> str:
    aliases = {"newtake_canvas": "newtake", "fake_host": "fake"}
    return aliases.get(value.strip().lower(), value.strip().lower())


def _canonical_digest(tool: str, arguments: dict[str, JsonValue]) -> str:
    payload = {"tool": tool, "arguments": arguments}
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _native_call(tool: str, arguments: dict[str, JsonValue]) -> dict[str, JsonValue]:
    return {
        "format": "sequence-generation-call/1",
        "tool": tool,
        "arguments": arguments,
        "call_sha256": _canonical_digest(tool, arguments),
        "submitted": False,
    }


def _str_param(packet: Prepared, key: str) -> str:
    value = packet.provider_params.get(key)
    return value if isinstance(value, str) else ""


def _validate_identity(packet: Prepared) -> None:
    if packet_hash(packet) != packet.request_hash:
        raise ContractError("request", "prepared packet has been modified")
    params = packet.provider_params
    if params.get("target_model") and params["target_model"] != packet.capability.model:
        raise ContractError("target_model", "prepared target_model differs from capability model")
    if params.get("host") and params["host"] != packet.capability.transport:
        raise ContractError("host", "prepared host differs from capability transport")
    if params.get("generation_mode") and params["generation_mode"] != packet.capability.mode:
        raise ContractError("generation_mode", "prepared generation_mode differs from capability mode")
    evidence = params.get("model_binding")
    if evidence is not None:
        if not isinstance(evidence, dict):
            raise ContractError("model_binding", "model_binding evidence must be an object")
        if evidence.get("target_model") != packet.capability.model:
            raise ContractError("target_model", "model_binding target_model differs")
        if evidence.get("host") != packet.capability.transport:
            raise ContractError("host", "model_binding host differs")
        if params.get("prompt_card") != evidence.get("prompt_card"):
            raise ContractError("prompt_card", "model_binding prompt_card differs")


def _reference_ids(packet: Prepared) -> list[str]:
    return [str(binding.native_reference_id) for binding in packet.bindings]


def _aspect_ratio(packet: Prepared) -> str:
    width = int(packet.capability.width)
    height = int(packet.capability.height)
    divisor = math.gcd(width, height)
    return f"{width // divisor}:{height // divisor}"


def _host_profile(profile: dict[str, JsonValue] | None) -> dict[str, JsonValue]:
    if profile is None:
        return {}
    return dict(profile)


def _profile_str(profile: dict[str, JsonValue], key: str) -> str:
    if key not in profile:
        return ""
    value = profile[key]
    if not isinstance(value, str):
        raise ContractError(key, f"host profile field {key} must be a string")
    return value


_PROFILE_KEYS = {
    "fake": {"host"},
    "standard_api": {"host"},
    "newtake": {"host", "projectId", "projectContext", "resolution"},
    "higgsfield": {"host", "resolution"},
}


def _simple_envelope(packet: Prepared, *, tool: str) -> dict[str, JsonValue]:
    args: dict[str, JsonValue] = {
        "model": packet.capability.model,
        "prompt": packet.prompt_text,
        "duration_s": packet.duration_s,
        "audio": packet.audio_requested,
        "reference_ids": cast(JsonValue, _reference_ids(packet)),
        "roles": cast(JsonValue, [str(binding.role) for binding in packet.bindings]),
        "modalities": cast(JsonValue, [str(binding.modality) for binding in packet.bindings]),
    }
    usage = _str_param(packet, "previs_usage")
    if usage:
        args["previs_usage"] = usage
    return _native_call(tool, args)


def _newtake_intent(packet: Prepared) -> str:
    usage = _str_param(packet, "previs_usage")
    if usage == "source_edit":
        return "edit"
    if usage == "motion_reference":
        return "reference"
    mode = packet.capability.mode
    if mode == "video_edit":
        return "edit"
    if mode == "r2v":
        return "reference"
    return "generate"


def _newtake_envelope(packet: Prepared, profile: dict[str, JsonValue]) -> dict[str, JsonValue]:
    intent = _newtake_intent(packet)
    if not float(packet.duration_s).is_integer():
        raise ContractError("duration", "Newtake duration uses a whole-second quantum; refusing to round the prepared duration")
    params: dict[str, JsonValue] = {
        "duration": int(packet.duration_s),
        "aspectRatio": _aspect_ratio(packet),
    }
    packet_resolution = _str_param(packet, "resolution")
    profile_resolution = _profile_str(profile, "resolution")
    if profile_resolution and not packet_resolution:
        raise ContractError("resolution", "host profile cannot inject an unapproved resolution")
    if packet_resolution and profile_resolution and packet_resolution != profile_resolution:
        raise ContractError("resolution", "host profile resolution differs from prepared provider params")
    if packet_resolution:
        params["resolution"] = packet_resolution
    safe_clip = re.sub(r"[^A-Za-z0-9._:-]+", "-", packet.clip_id).strip("-") or "clip"
    args: dict[str, JsonValue] = {
        "name": packet.clip_id,
        "nodeType": "video",
        "idempotencyKey": f"prod-{safe_clip}-{packet.request_hash[:16]}",
        "intent": intent,
        "model": packet.capability.model,
        "prompt": packet.prompt_text,
        "params": cast(JsonValue, params),
        "run": False,
    }
    for key in ("projectId", "projectContext"):
        value = _profile_str(profile, key)
        if value:
            args[key] = value
    refs = _reference_ids(packet)
    if intent == "generate":
        first_index = next((idx for idx, binding in enumerate(packet.bindings) if binding.role in ("first_frame", "start_frame")), None)
        if first_index is not None:
            args["startFrameNode"] = refs[first_index]
            refs = [ref for idx, ref in enumerate(refs) if idx != first_index]
    if refs:
        args["left"] = cast(JsonValue, refs)
    return _native_call("mcp:newtake/create_node", args)



# Higgsfield model-card execution facts used at the final fail-closed boundary.
# `roles` in the MCP call remain `image`/`video`; these caps are the catalog's
# image/video input groups, not alternate MCP role literals.
_GENJUTSU_IMAGE_CAPS = {
    "hf_mult_motion_control": 49,
    "hf_mult_motion_control_flash": 10,
}


def _confirmed_media_value(value: str) -> bool:
    return re.fullmatch(r"[A-Za-z0-9_-]{8,128}", value) is not None


def _higgsfield_envelope(packet: Prepared, profile: dict[str, JsonValue]) -> dict[str, JsonValue]:
    model = packet.capability.model
    image_cap = _GENJUTSU_IMAGE_CAPS.get(model)
    if image_cap is None:
        raise ContractError("model", f"unsupported Higgsfield model for the offline executor: {model}")
    ids = _reference_ids(packet)
    bad = next((value for value in ids if not _confirmed_media_value(value)), None)
    if bad is not None:
        raise ContractError("media", f"Higgsfield requires confirmed media/job IDs, not local paths or URLs: {bad}")
    if packet.audio_requested:
        raise ContractError("audio", "Genjutsu motion-control envelopes do not carry generated-audio approval")
    video_count = sum(1 for binding in packet.bindings if binding.modality == "video")
    image_count = sum(1 for binding in packet.bindings if binding.modality == "image")
    if video_count != 1:
        raise ContractError("media", "Genjutsu motion control requires exactly one driving video")
    if image_count < 1:
        raise ContractError("media", "Genjutsu motion control requires at least one reference image")
    if image_count > image_cap:
        raise ContractError("media", f"{model} accepts at most {image_cap} reference images")
    if any(binding.modality == "audio" for binding in packet.bindings):
        raise ContractError("media", "Genjutsu motion control does not accept audio reference media")
    medias: list[dict[str, JsonValue]] = []
    for binding in packet.bindings:
        if binding.modality == "video":
            role = "video"
        elif binding.modality == "image":
            role = "image"
        elif binding.modality == "audio":
            role = "audio"
        else:
            raise ContractError("media", f"unsupported Higgsfield media modality {binding.modality}")
        medias.append({"value": str(binding.native_reference_id), "role": role})
    packet_resolution = _str_param(packet, "resolution")
    profile_resolution = _profile_str(profile, "resolution")
    if profile_resolution and not packet_resolution:
        raise ContractError("resolution", "host profile cannot inject an unapproved resolution")
    if packet_resolution and profile_resolution and packet_resolution != profile_resolution:
        raise ContractError("resolution", "host profile resolution differs from prepared provider params")
    resolution = packet_resolution
    params: dict[str, JsonValue] = {
        "model": packet.capability.model,
        "prompt": packet.prompt_text,
        "count": 1,
        "medias": cast(JsonValue, medias),
    }
    if resolution:
        if resolution not in ("480p", "720p", "1080p"):
            raise ContractError("resolution", "Genjutsu resolution must be 480p, 720p, or 1080p")
        params["resolution"] = resolution
    return _native_call("mcp:higgsfield/generate_video", {"params": cast(JsonValue, params)})


def prepare_host_call(packet: Prepared, host_profile: dict[str, JsonValue] | None = None) -> dict[str, JsonValue]:
    """Build the deterministic unsubmitted host envelope for one Prepared packet.

    `host_profile` may supply execution context (for example a Newtake project
    ID or an already approved resolution), but it may not select another host,
    model, prompt, or reference order.
    """
    _validate_identity(packet)
    profile = _host_profile(host_profile)
    host = _canonical_host(packet.capability.transport)
    profile_host = _profile_str(profile, "host")
    if profile_host and _canonical_host(profile_host) != host:
        raise ContractError("host", "host profile differs from prepared capability transport")
    allowed = _PROFILE_KEYS.get(host)
    if allowed is None:
        raise ContractError("host", f"unsupported host executor transport: {packet.capability.transport}")
    unknown = sorted(set(profile) - allowed)
    if unknown:
        raise ContractError("host_profile", f"unsupported host profile fields for {host}: {', '.join(unknown)}")
    if host == "fake":
        return _simple_envelope(packet, tool="fake-host/generate")
    if host == "standard_api":
        return _simple_envelope(packet, tool="standard-api/generate-video")
    if host == "newtake":
        return _newtake_envelope(packet, profile)
    if host == "higgsfield":
        return _higgsfield_envelope(packet, profile)
    raise ContractError("host", f"unsupported host executor transport: {packet.capability.transport}")


def audit_host_call(packet: Prepared, envelope: JsonValue, host_profile: dict[str, JsonValue] | None = None) -> NativeAudit:
    """Compare a supplied unsubmitted envelope with this packet's deterministic conversion."""
    expected = prepare_host_call(packet, host_profile)
    required_keys = {"format", "tool", "arguments", "call_sha256", "submitted"}
    if not isinstance(envelope, dict) or set(envelope) != required_keys:
        raise ContractError("executor", "host envelope must contain exactly the sequence-generation-call keys")
    call = NativeCall.model_validate(envelope)
    supplied = {
        "format": "sequence-generation-call/1",
        "tool": call.tool,
        "arguments": call.arguments,
        "call_sha256": call.call_sha256,
        "submitted": False,
    }
    if supplied != expected:
        raise ContractError("executor", "supplied host envelope differs from the deterministic Prepared conversion")
    return NativeAudit(
        submitted=False,
        reference_ids=tuple(_reference_ids(packet)),
        call_sha256=str(expected["call_sha256"]),
    )
