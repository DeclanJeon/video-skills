"""Pure-Python strict validators & canonical sha256 helpers for R-BRANDED-SHORTS-EDIT."""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from . import AXIS_BY_PREFIX, VALID_AXES

CARD_ID_RE = re.compile(r"^(LY|TY|TM|TR|CM|CL|FR|RH|SP|BR|GR|SD)[0-9]{2}$")
HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
ASPECT_RE = re.compile(r"^[0-9]+:[0-9]+$")


def compute_canonical_sha256(doc: dict[str, Any], *, exclude_keys: tuple[str, ...] = ("sha256",)) -> str:
    payload = {k: v for k, v in doc.items() if k not in exclude_keys}
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def validate_branded_request(doc: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if doc.get("format") != "branded-edit-request/1":
        errors.append("format must be 'branded-edit-request/1'")
    if not str(doc.get("source_video") or "").strip():
        errors.append("source_video is required")
    rights = doc.get("rights_declaration")
    if not isinstance(rights, dict):
        errors.append("rights_declaration must be an object")
    else:
        if rights.get("confirmed") is not True:
            errors.append("rights_declaration.confirmed must be true")
        if not str(rights.get("statement") or "").strip():
            errors.append("rights_declaration.statement is required")
    target = doc.get("target")
    if not isinstance(target, dict):
        errors.append("target must be an object")
    else:
        if not str(target.get("platform") or "").strip():
            errors.append("target.platform is required")
        dur = target.get("duration_s")
        if not isinstance(dur, (int, float)) or dur <= 0:
            errors.append("target.duration_s must be > 0")
        if not ASPECT_RE.fullmatch(str(target.get("aspect_ratio") or "")):
            errors.append("target.aspect_ratio must match N:M (e.g. 9:16)")
    if not isinstance(doc.get("brand_direction"), dict):
        errors.append("brand_direction must be an object")
    else:
        refs = doc["brand_direction"].get("reference_shorts")
        if refs is not None and (not isinstance(refs, list) or len(refs) > 5):
            errors.append("brand_direction.reference_shorts must have at most 5 items")
    if not isinstance(doc.get("asset_generation_allowed"), bool):
        errors.append("asset_generation_allowed must be boolean")
    if not str(doc.get("receiver") or "").strip():
        errors.append("receiver is required")
    if not isinstance(doc.get("absent_context"), list):
        errors.append("absent_context must be a list")
    return errors


def validate_style_component(doc: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if doc.get("format") != "style-component/1":
        errors.append("format must be 'style-component/1'")
    cid = str(doc.get("id") or "")
    if not CARD_ID_RE.fullmatch(cid):
        errors.append(f"id '{cid}' must match <2-letter axis prefix><2 digits> (e.g. TY01)")
    axis = doc.get("axis")
    if axis not in VALID_AXES:
        errors.append(f"axis '{axis}' must be one of {VALID_AXES}")
    elif CARD_ID_RE.fullmatch(cid) and AXIS_BY_PREFIX[cid[:2]][0] != axis:
        errors.append(f"id prefix '{cid[:2]}' does not match axis '{axis}'")
    for key in ("category", "title", "implementation_hint", "source_reference"):
        if not str(doc.get(key) or "").strip():
            errors.append(f"{key} is required")
    measured = doc.get("measured")
    if not isinstance(measured, dict) or not isinstance(measured.get("evidence_frames"), list):
        errors.append("measured must be an object containing evidence_frames list")
    if not isinstance(doc.get("adopted"), bool):
        errors.append("adopted must be boolean")
    return errors


def validate_style_lock(doc: dict[str, Any], *, verify_digest: bool = True) -> list[str]:
    errors: list[str] = []
    if doc.get("format") != "style-lock/1":
        errors.append("format must be 'style-lock/1'")
    rev = doc.get("revision")
    if not isinstance(rev, int) or rev < 1:
        errors.append("revision must be integer >= 1")
    for key in (
        "approved_by", "approved_at", "font_family", "emphasis_treatment",
        "caption_hierarchy", "broll_texture_rule", "tone_frame_ref", "easing_in", "easing_out",
    ):
        if not str(doc.get(key) or "").strip():
            errors.append(f"{key} is required")
    sel = doc.get("selected_ids")
    if not isinstance(sel, list) or not sel:
        errors.append("selected_ids must be a non-empty list")
    else:
        for cid in sel:
            if not CARD_ID_RE.fullmatch(str(cid)):
                errors.append(f"invalid selected_id: {cid}")
    forb = doc.get("forbidden_ids")
    if not isinstance(forb, list):
        errors.append("forbidden_ids must be a list")
    elif isinstance(sel, list) and set(sel) & set(forb):
        errors.append(f"selected_ids and forbidden_ids overlap: {sorted(set(sel) & set(forb))}")
    for hex_key in ("primary_hex", "accent_hex"):
        if not HEX_RE.fullmatch(str(doc.get(hex_key) or "")):
            errors.append(f"{hex_key} must be #RRGGBB")
    if not isinstance(doc.get("gradient_vignette"), bool):
        errors.append("gradient_vignette must be boolean")
    if not isinstance(doc.get("forbidden_styles"), list):
        errors.append("forbidden_styles must be a list")
    if not isinstance(doc.get("caption_lead_frames"), int):
        errors.append("caption_lead_frames must be integer")
    sha = str(doc.get("sha256") or "")
    if not SHA256_RE.fullmatch(sha):
        errors.append("sha256 must be 64-char hex")
    elif verify_digest:
        expected = compute_canonical_sha256(doc)
        if sha != expected:
            errors.append(f"sha256 mismatch: expected {expected}, got {sha}")
    return errors
