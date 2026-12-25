"""DES-94 host-specific video-reference capability evidence.

Rows in ``references/host-capabilities.yaml`` are execution-surface facts, not
prompt-card grammar. Missing rows fail closed; this module never infers a host
capability from a similarly named model card.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

import model_bindings as mb

CAPABILITIES = Path(__file__).resolve().parents[1] / "references" / "host-capabilities.yaml"
SEMANTICS = {"edit_source", "guided_reference", "transform_only", "unknown"}
EVIDENCE_LEVELS = {"vendor_spec", "higgsfield_catalog", "creator_report", "local_verified", "unverified"}
DURATION_POLICIES = {"fixed", "inherits_source", "bounded_output", "unknown"}
ORDER_SEMANTICS = {"modality_namespaces", "left_order", "unknown"}
USAGE_VALUES = {"source_edit", "motion_reference"}

_REQUIRED = {
    "host", "target_model", "prompt_card", "generation_mode", "previs_usage",
    "video_reference_semantics", "evidence_level", "verified", "source_video_required",
    "max_video_refs", "max_image_refs", "max_audio_refs", "duration", "aspects",
    "resolutions", "native_audio", "credit_cost", "prompt_limit_chars",
    "reference_order_semantics", "evidence",
}
_DURATION_KEYS = {"policy", "min_s", "max_s", "max_source_s"}


def _bad(index: int, message: str) -> ValueError:
    return ValueError(f"host capability #{index}: {message}")


def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _optional_number(value: Any, *, positive: bool = False) -> bool:
    if value is None:
        return True
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return False
    return value > 0 if positive else True


def _validate_duration(index: int, value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise _bad(index, "duration must be a mapping")
    unknown = sorted(set(value) - _DURATION_KEYS)
    if unknown:
        raise _bad(index, f"unknown duration field(s): {', '.join(unknown)}")
    missing = sorted(_DURATION_KEYS - set(value))
    if missing:
        raise _bad(index, f"duration missing field(s): {', '.join(missing)}")
    policy = value.get("policy")
    if policy not in DURATION_POLICIES:
        raise _bad(index, f"unknown duration policy {policy}")
    for key in ("min_s", "max_s", "max_source_s"):
        if not _optional_number(value.get(key), positive=True):
            raise _bad(index, f"duration.{key} must be null or a positive number")
    return dict(value)


def _validate(index: int, row: Any) -> dict[str, Any]:
    if not isinstance(row, dict):
        raise _bad(index, "mapping required")
    unknown = sorted(set(row) - _REQUIRED)
    if unknown:
        raise _bad(index, f"unknown field(s): {', '.join(unknown)}")
    missing = sorted(_REQUIRED - set(row))
    if missing:
        raise _bad(index, f"missing field(s): {', '.join(missing)}")

    out: dict[str, Any] = {}
    for key in ("host", "target_model", "prompt_card", "generation_mode", "previs_usage", "evidence"):
        value = row.get(key)
        if not _nonempty(value):
            raise _bad(index, f"{key} is required")
        out[key] = str(value).strip()
    if "<" in out["target_model"] or ">" in out["target_model"]:
        raise _bad(index, "placeholder target_model is forbidden")
    out["host"] = mb.normalize_host(out["host"])
    out["prompt_card"] = mb.normalize_model(out["prompt_card"])
    if out["previs_usage"] not in USAGE_VALUES:
        raise _bad(index, f"unknown previs_usage {out['previs_usage']}")

    semantics = row.get("video_reference_semantics")
    if semantics not in SEMANTICS:
        raise _bad(index, f"unknown video_reference_semantics {semantics}")
    out["video_reference_semantics"] = semantics
    evidence_level = row.get("evidence_level")
    if evidence_level not in EVIDENCE_LEVELS:
        raise _bad(index, f"unknown evidence_level {evidence_level}")
    out["evidence_level"] = evidence_level
    verified = row.get("verified")
    if not isinstance(verified, bool):
        raise _bad(index, "verified must be a boolean")
    if verified and evidence_level != "local_verified":
        raise _bad(index, "verified=true requires local_verified evidence")
    out["verified"] = verified
    if not isinstance(row.get("source_video_required"), bool):
        raise _bad(index, "source_video_required must be a boolean")
    out["source_video_required"] = row["source_video_required"]

    for key in ("max_video_refs", "max_image_refs", "max_audio_refs"):
        value = row.get(key)
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise _bad(index, f"{key} must be a non-negative integer")
        out[key] = value
    if out["max_video_refs"] < 1:
        raise _bad(index, "max_video_refs must be at least one for a video-reference capability")
    if semantics in {"edit_source", "guided_reference"} and not out["source_video_required"]:
        raise _bad(index, f"source_video_required must be true for {semantics}")
    out["duration"] = _validate_duration(index, row.get("duration"))
    for key in ("aspects", "resolutions"):
        value = row.get(key)
        if not isinstance(value, list) or any(not _nonempty(item) for item in value):
            raise _bad(index, f"{key} must be a list of non-empty strings")
        out[key] = [str(item).strip() for item in value]
    native_audio = row.get("native_audio")
    if not (isinstance(native_audio, bool) or native_audio == "unknown"):
        raise _bad(index, "native_audio must be true, false, or unknown")
    out["native_audio"] = native_audio
    credit_cost = row.get("credit_cost")
    if isinstance(credit_cost, (int, float)) and not isinstance(credit_cost, bool) and credit_cost < 0:
        raise _bad(index, "credit_cost must be non-negative")
    if not (_optional_number(credit_cost) or credit_cost == "unknown"):
        raise _bad(index, "credit_cost must be a number or unknown")
    out["credit_cost"] = credit_cost
    prompt_limit = row.get("prompt_limit_chars")
    if prompt_limit is not None and (not isinstance(prompt_limit, int) or isinstance(prompt_limit, bool) or prompt_limit <= 0):
        raise _bad(index, "prompt_limit_chars must be null or a positive integer")
    out["prompt_limit_chars"] = prompt_limit
    ordering = row.get("reference_order_semantics")
    if ordering not in ORDER_SEMANTICS:
        raise _bad(index, f"unknown reference_order_semantics {ordering}")
    out["reference_order_semantics"] = ordering
    return out


def _check_model_binding(index: int, row: dict[str, Any], bindings: list[dict[str, str]]) -> None:
    try:
        binding = mb.resolve_binding(row["prompt_card"], row["host"], bindings)
    except KeyError as exc:
        raise _bad(index, f"missing model binding for prompt_card={row['prompt_card']} host={row['host']}") from exc
    if binding["target_model"] != row["target_model"]:
        raise _bad(index, "model binding target_model differs from host capability target_model")


def load_capabilities(path: Path = CAPABILITIES, *, bindings_path: Path = mb.BINDINGS) -> list[dict[str, Any]]:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError("host capabilities must be a top-level list")
    rows = [_validate(i + 1, row) for i, row in enumerate(raw)]
    seen: set[tuple[str, str]] = set()
    bindings = mb.load_bindings(bindings_path)
    for i, row in enumerate(rows, 1):
        key = (row["host"], row["target_model"])
        if key in seen:
            raise ValueError(f"duplicate host capability for {key[1]} on {key[0]}")
        seen.add(key)
        _check_model_binding(i, row, bindings)
    return rows


def resolve_capability(host: str, target_model: str, rows: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    capabilities = load_capabilities() if rows is None else rows
    key = (mb.normalize_host(host), str(target_model).strip())
    for row in capabilities:
        if (row["host"], row["target_model"]) == key:
            return {**row, "duration": dict(row["duration"])}
    raise KeyError(f"no host capability for host={key[0]} target_model={key[1]}")


def public_evidence(row: dict[str, Any]) -> dict[str, Any]:
    """Return the immutable evidence subset safe to carry in sidecars/provider params."""
    keys = (
        "host", "target_model", "prompt_card", "generation_mode", "previs_usage",
        "video_reference_semantics", "evidence_level", "verified", "source_video_required",
        "max_video_refs", "max_image_refs", "max_audio_refs", "duration", "aspects",
        "resolutions", "native_audio", "credit_cost", "prompt_limit_chars",
        "reference_order_semantics", "evidence",
    )
    return {key: (dict(row[key]) if key == "duration" else row[key]) for key in keys}
