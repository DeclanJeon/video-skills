"""Validate hash-bound post-generation QA evidence for DES-94 previs takes."""
from __future__ import annotations

import math
from dataclasses import asdict
from pathlib import Path
from typing import NoReturn

from production.files import verified_file
from production.media import probe_media
from production.models import Binding, Clip, ContractError, Pin, Prepared, PrevisQAReport, Review, Take, Verdict

_ALWAYS_REQUIRED = frozenset({"camera_motion", "no_blockout_leak"})
_ROLE_CHECKS = {
    "identity_ref": "identity",
    "costume_ref": "costume",
    "location_ref": "location",
    "set_ref": "location",
    "prop_state": "props",
}
_CAMERA_STATUSES = frozenset({"auto_pass", "REVIEW", "auto_na"})


def _fail(detail: str) -> NoReturn:
    raise ContractError("previs_qa", detail)


def _verified_evidence(root: Path, pin: Pin, label: str) -> None:
    try:
        _ = verified_file(root, pin)
    except ContractError as exc:
        raise ContractError("previs_qa", f"{label} pin cannot be verified: {exc}") from exc


def required_visual_checks(bindings: tuple[Binding, ...]) -> frozenset[str]:
    """Human visual confirmations required by the actual prepared reference set."""
    required = set(_ALWAYS_REQUIRED)
    for binding in bindings:
        check = _ROLE_CHECKS.get(binding.role)
        if check:
            required.add(check)
    return frozenset(required)


def load_previs_qa_report(root: Path, pin: Pin) -> PrevisQAReport:
    """Load the exact pinned report bytes; a hash/path escape is a contract failure."""
    try:
        path = verified_file(root, pin)
        return PrevisQAReport.model_validate_json(path.read_bytes())
    except ContractError:
        raise
    except Exception as exc:
        raise ContractError("previs_qa", f"pinned report is not valid previs-generation-qa/1: {exc}") from exc


def validate_previs_qa_report(root: Path, report: PrevisQAReport, *, clip: Clip, take: Take, review: Review, prepared: Prepared) -> None:
    """Fail closed unless the report describes this exact clip, take, prepared request, plate, and review decision."""
    qa_pin = review.previs_qa
    if qa_pin is None:
        _fail("review has no pinned previs QA report")
    _verified_evidence(root, qa_pin, "review previs QA report")
    if report.clip_id != clip.id:
        _fail("report clip does not match the clip being accepted")
    if report.take_id != take.id or report.take_asset_sha256 != take.asset.sha256:
        _fail("report does not describe the exact take bytes")
    if report.prepared_request_hash != prepared.request_hash:
        _fail("report is bound to a different prepared request")
    if not math.isclose(report.duration_s, clip.duration_s, rel_tol=0.0, abs_tol=1e-9):
        _fail("report duration differs from the approved clip duration")

    plate_bindings = [binding for binding in prepared.bindings if binding.role == "camera_motion" and binding.modality == "video"]
    if len(plate_bindings) != 1:
        _fail("prepared request must contain exactly one camera_motion video plate binding")
    if report.plate_asset_sha256 != plate_bindings[0].pin.sha256:
        _fail("report plate differs from the prepared camera_motion binding")

    actual_probe = asdict(probe_media(root, take.asset))
    if report.probe != actual_probe:
        _fail("report probe does not match actual decoded take bytes")
    camera_status = report.camera.get("status")
    if camera_status not in _CAMERA_STATUSES:
        _fail("camera comparison status is missing or unknown")
    if not isinstance(report.camera.get("metrics"), dict) or not report.camera["metrics"]:
        _fail("camera comparison metrics are missing")
    _verified_evidence(root, report.comparison, "camera comparison evidence")
    _verified_evidence(root, report.visual_evidence, "human visual evidence")

    required = required_visual_checks(prepared.bindings)
    if set(report.visual_checks) != set(required):
        _fail(f"visual checklist keys must exactly match prepared reference roles: {sorted(required)}")
    if review.verdict in {Verdict.ACCEPTED, Verdict.CONDITIONAL}:
        if report.visual_verdict != "PASS":
            _fail("final acceptance requires a PASS human visual verdict")
        missing = sorted(key for key, passed in report.visual_checks.items() if not passed)
        if missing:
            _fail(f"final acceptance has incomplete visual checks: {', '.join(missing)}")
    elif review.verdict == Verdict.REJECTED:
        if report.visual_verdict == "REVIEW":
            _fail("a rejected/accepted production decision cannot use an unfinished REVIEW visual verdict")
