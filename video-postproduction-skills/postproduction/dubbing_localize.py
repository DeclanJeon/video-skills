"""Validation contracts for translation, dubbing, and localization plans."""
from __future__ import annotations

from typing import Any

OPTIONAL_STATUSES = {"not_evaluated", "evaluating", "approved", "omitted", "rejected"}


def validate_localization_plan(plan: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if plan.get("version") != 1:
        errors.append("localization_plan.version must be 1")
    if not plan.get("source"):
        errors.append("localization_plan.source is required")
    if not plan.get("target_language"):
        errors.append("localization_plan.target_language is required")
    if plan.get("rights_confirmed") is not True:
        errors.append("localization_plan: source rights must be confirmed")
    if plan.get("voice_consent_confirmed") is not True:
        errors.append("localization_plan: voice consent must be confirmed")
    speakers = plan.get("speakers")
    if not isinstance(speakers, list) or not speakers:
        errors.append("localization_plan.speakers must be a non-empty list")
    else:
        for index, speaker in enumerate(speakers):
            sid = str(speaker.get("speaker_id") or f"speaker[{index}]")
            if speaker.get("consent") != "explicit":
                errors.append(f"{sid}: explicit voice consent is required")
            if not speaker.get("voice_backend"):
                errors.append(f"{sid}: voice_backend is required")
    backend = plan.get("backend")
    if not isinstance(backend, dict):
        errors.append("localization_plan.backend is required")
    else:
        if backend.get("selection") != "optional_adapter":
            errors.append("localization_plan.backend must remain an optional_adapter, not a required canonical dependency")
        status = backend.get("status")
        if status not in OPTIONAL_STATUSES:
            errors.append("localization_plan.backend.status must be not_evaluated/evaluating/approved/omitted/rejected")
        if status == "omitted" and not backend.get("omission_reason"):
            errors.append("localization_plan.backend omission requires an omission_reason")
    qa = plan.get("qa")
    if not isinstance(qa, dict):
        errors.append("localization_plan.qa is required")
    else:
        for key in ("loudness", "timing_alignment", "translation_review"):
            if qa.get(key) is not True:
                errors.append(f"localization_plan.qa.{key} must be true")
    return errors
