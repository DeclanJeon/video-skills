"""Validation contracts for translation, dubbing, and localization plans."""
from __future__ import annotations

from typing import cast

Record = dict[str, object]

OPTIONAL_STATUSES = {"not_evaluated", "evaluating", "approved", "omitted", "rejected"}


def validate_localization_plan(plan: Record) -> list[str]:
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
    speakers_obj = plan.get("speakers")
    if not isinstance(speakers_obj, list) or not speakers_obj:
        errors.append("localization_plan.speakers must be a non-empty list")
    else:
        for index, speaker_obj in enumerate(cast(list[object], speakers_obj)):
            if not isinstance(speaker_obj, dict):
                errors.append(f"speaker[{index}]: speaker must be an object")
                continue
            speaker = cast(Record, speaker_obj)
            sid_obj = speaker.get("speaker_id")
            sid = str(sid_obj) if sid_obj else f"speaker[{index}]"
            if speaker.get("consent") != "explicit":
                errors.append(f"{sid}: explicit voice consent is required")
            if not speaker.get("voice_backend"):
                errors.append(f"{sid}: voice_backend is required")
    backend_obj = plan.get("backend")
    if not isinstance(backend_obj, dict):
        errors.append("localization_plan.backend is required")
    else:
        backend = cast(Record, backend_obj)
        if backend.get("selection") != "optional_adapter":
            errors.append("localization_plan.backend must remain an optional_adapter, not a required canonical dependency")
        status = backend.get("status")
        if not isinstance(status, str) or status not in OPTIONAL_STATUSES:
            errors.append("localization_plan.backend.status must be not_evaluated/evaluating/approved/omitted/rejected")
        if status == "omitted" and not backend.get("omission_reason"):
            errors.append("localization_plan.backend omission requires an omission_reason")
    qa_obj = plan.get("qa")
    if not isinstance(qa_obj, dict):
        errors.append("localization_plan.qa is required")
    else:
        qa = cast(Record, qa_obj)
        for key in ("loudness", "timing_alignment", "translation_review"):
            if qa.get(key) is not True:
                errors.append(f"localization_plan.qa.{key} must be true")
    return errors
