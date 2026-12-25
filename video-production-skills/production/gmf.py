"""Generation Manifest (DES-37): production may only send what preproduction froze at QA4.

The manifest pins, per GEN, the exact prompt bytes and the exact reference files that passed
the preproduction gates. ``enforce_prepare`` refuses anything else, so an asset made during
production (new face, new voice, edited prompt) can never reach a paid generation call.
Nothing here calls a provider.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Literal, cast

from pydantic import JsonValue
from production.models import AudioPath, Binding, Clip, ContractError, Digest, Frozen, Nonempty, State

GMF_NAME = "generation-manifest-v1.json"
SOURCE_MAP_NAME = "production-source-map-v1.json"
CREDIT_NAME = "credit-estimate-v1.json"
FORBIDDEN = ("new_reference_assets", "prompts_not_in_vpr", "bgm_ost_in_pro")


class GmfGen(Frozen):
    gen: Nonempty
    vpr_path: Nonempty
    vpr_sha256: Digest
    map_path: Nonempty
    map_sha256: Digest
    refplan_path: Nonempty
    refplan_sha256: Digest
    duration_s: float
    audio_path: AudioPath
    reference_assets: tuple[tuple[str, Digest], ...] = ()
    compiled_path: str | None = None
    compiled_sha256: Digest | None = None
    target_model: str | None = None
    host: str | None = None
    prompt_card: str | None = None
    generation_mode: str | None = None
    payload_path: str | None = None
    payload_sha256: Digest | None = None


class Gmf(Frozen):
    format: Literal["generation-manifest/1"] = "generation-manifest/1"
    batch_id: Nonempty
    scope_revision: Nonempty
    gens: tuple[GmfGen, ...]
    approved_asset_sha256: tuple[Digest, ...]
    lint: dict[str, int]
    forbidden: tuple[str, ...] = FORBIDDEN
    target_model: str | None = None
    model_profile_sha256: Digest | None = None
    genre_context: dict[str, JsonValue] | None = None


def _artifact_base(ref: str) -> str:
    return ref.strip().split("(", 1)[0].strip().split("@", 1)[0]


def _read_object(path: Path) -> dict[str, object]:
    raw: object = json.loads(path.read_text(encoding="utf-8"))  # pyright: ignore[reportAny]
    if not isinstance(raw, dict):
        raise ValueError(f"{path.name} is not a JSON object")
    return cast("dict[str, object]", raw)


def _object_rows(value: object) -> list[dict[str, object]]:
    if not isinstance(value, list):
        return []
    rows = cast("list[object]", value)
    return [cast("dict[str, object]", item) for item in rows if isinstance(item, dict)]


def _string_tuple(value: object) -> tuple[str, ...]:
    if not isinstance(value, (list, tuple)):
        return ()
    items = cast("list[object] | tuple[object, ...]", value)
    return tuple(str(item) for item in items)


def gmf_sha256(root: Path) -> str | None:
    path = root / GMF_NAME
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def armed(root: Path) -> bool:
    """On when a manifest exists or projection declared one required; never on for legacy projects."""
    if os.environ.get("CP2_GMF_LOCK", "auto").strip().lower() == "off":
        print("warning: generation manifest lock disabled (CP2_GMF_LOCK=off)", file=sys.stderr)
        return False
    if (root / GMF_NAME).is_file():
        return True
    try:
        return _read_object(root / SOURCE_MAP_NAME).get("gmf_required") is True
    except (OSError, ValueError):
        return False


def load_gmf(root: Path) -> Gmf:
    try:
        return Gmf.model_validate_json((root / GMF_NAME).read_bytes())
    except (OSError, ValueError) as error:
        raise ContractError("gmf_missing", f"generation manifest unreadable: {error}") from error


def enforce_prepare(state: State, clip: Clip, bindings: tuple[Binding, ...], root: Path) -> None:
    if not armed(root):
        return
    if not (root / GMF_NAME).is_file():
        raise ContractError("gmf_missing", f"{SOURCE_MAP_NAME} requires {GMF_NAME}; freeze it before generation")
    gmf = load_gmf(root)
    if state.batch.scope_revision != gmf.scope_revision:
        raise ContractError("gmf_scope_mismatch", "batch scope differs from the frozen generation manifest")
    gen = next((g for g in gmf.gens if g.gen == clip.id), None)
    if gen is None:
        raise ContractError("undesigned_generation", f"{clip.id} is not a GEN in the generation manifest")
    frozen_route = {"target_model": gen.target_model, "host": gen.host,
                    "prompt_card": gen.prompt_card, "generation_mode": gen.generation_mode}
    for field, frozen in frozen_route.items():
        if frozen and clip.provider_params.get(field) != frozen:
            raise ContractError("gmf_route_mismatch", f"{clip.id}: provider_params.{field} differs from frozen {field}")
    expected_prompt_sha = gen.compiled_sha256 or gen.vpr_sha256
    if clip.prompt.sha256 != expected_prompt_sha:
        raise ContractError("prompt_not_qa4_approved", f"{clip.id}: prompt bytes differ from the QA4-approved VPR")
    if gen.compiled_sha256:
        # the submitted text is the compiled prompt, but its QA4-approved source must not move either
        vfile = root / gen.vpr_path
        if not vfile.is_file() or hashlib.sha256(vfile.read_bytes()).hexdigest() != gen.vpr_sha256:
            raise ContractError("prompt_not_qa4_approved", f"{clip.id}: the VPR changed after the QA4 freeze")
    refplan_file = root / gen.refplan_path
    if not refplan_file.is_file() or hashlib.sha256(refplan_file.read_bytes()).hexdigest() != gen.refplan_sha256:
        raise ContractError("refplan_not_qa4_approved", f"{clip.id}: the refplan changed after the QA4 freeze")
    map_file = root / gen.map_path
    if not map_file.is_file() or hashlib.sha256(map_file.read_bytes()).hexdigest() != gen.map_sha256:
        raise ContractError("map_not_qa4_approved", f"{clip.id}: the map changed after the QA4 freeze")
    if gen.payload_path and gen.payload_sha256:
        pfile = root / gen.payload_path
        if not pfile.is_file() or hashlib.sha256(pfile.read_bytes()).hexdigest() != gen.payload_sha256:
            raise ContractError("payload_not_qa4_approved", f"{clip.id}: compiled payload bytes differ from QA4 freeze")
    if abs(clip.duration_s - gen.duration_s) > 1e-6:
        raise ContractError("duration_mismatch", f"{clip.id}: clip duration {clip.duration_s}s != frozen {gen.duration_s}s")
    if clip.audio_path != gen.audio_path:
        if not any(t.clip_id == clip.id and t.new_path == clip.audio_path for t in state.audio_history):
            raise ContractError("audio_path_mismatch", f"{clip.id}: clip audio_path {clip.audio_path!r} != frozen {gen.audio_path!r}")
    planned = set(gen.reference_assets)
    approved = set(gmf.approved_asset_sha256)
    used = {(b.pin.id, b.pin.sha256) for b in bindings if b.source_clip is None}
    for asset_id, sha in sorted(used - planned):
        if sha in approved:
            raise ContractError("refplan_mismatch", f"{clip.id}: {asset_id} is approved for another GEN, not this one")
        raise ContractError("undesigned_generation",
                            f"{clip.id}: {asset_id} bytes were not in the frozen manifest (made after QA4?)")
    for asset_id, _ in sorted(planned - used):
        raise ContractError("delivery_downgrade_unapproved",
                            f"{clip.id}: planned reference {asset_id} is not bound; downgrades are decided in preproduction")
    refplan = _read_object(root / gen.refplan_path)
    elements = {
        _artifact_base(str(element.get("asset") or "")): element
        for element in _object_rows(refplan.get("elements"))
        if element.get("delivery") == "reference"
    }
    uploads = {
        _artifact_base(str(upload.get("asset") or "")): upload
        for upload in _object_rows(refplan.get("uploads"))
    }
    for binding in bindings:
        if binding.source_clip is not None:
            continue
        element = elements.get(binding.pin.id)
        if element is None:
            continue  # already reported as an unplanned or missing design asset above
        if (binding.role != element.get("role")
                or tuple(binding.imports) != _string_tuple(element.get("imports"))
                or tuple(binding.excludes) != _string_tuple(element.get("excludes"))):
            raise ContractError("refplan_mismatch",
                                f"{clip.id}: {binding.pin.id} binding role/imports/excludes differ from the frozen reference contract")
        upload = uploads.get(binding.pin.id)
        if upload is not None and binding.modality != upload.get("kind"):
            raise ContractError("refplan_mismatch",
                                f"{clip.id}: {binding.pin.id} binding modality differs from the frozen reference contract")
    report = root / CREDIT_NAME
    if report.is_file():
        try:
            rep_data = _read_object(report)
            if rep_data.get("gate", "AP-VID") != "AP-VID":
                rep_data = None
            bound = rep_data.get("gmf_sha256") if rep_data is not None else None
        except (OSError, ValueError) as exc:
            raise ContractError("gmf_credit_unbound", f"credit estimate unreadable: {exc}") from exc
        if rep_data is not None and bound != gmf_sha256(root):
            raise ContractError("gmf_credit_unbound", "credit estimate was not made for this generation manifest")
