"""Typed postproduction music cue sheet contract for BGM rights, Content ID status, timecodes, and timeline digest."""
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, model_validator

from postproduction.common import Digest, Frozen, Nonempty, Pin
from postproduction.edit_models import ALLOWED_CONTENT_ID_STATUSES, ContentIdStatus, RightsStatus

# Round 15: license_type is a controlled vocabulary, not free text. Raw terms
# stay pinned in license_evidence; the vocabulary is what judgement reads.
LICENSE_TYPES = (
    "CC0", "PD", "CC-BY", "CC-BY-SA", "CC-BY-NC", "CC-BY-NC-SA", "CC-other",
    "licensed_commercial", "site_license", "per_item", "own_work",
    "client_supplied", "generated_output", "unknown",
)
NC_LICENSE_TYPES = ("CC-BY-NC", "CC-BY-NC-SA")
COMMERCIAL_INTENDED_USES = ("monetized", "ad", "client_delivery")
from postproduction.errors import ContractError
from postproduction.files import verified_file
from postproduction.timeline import timeline_digest
from postproduction.timeline_models import PostTimeline


class MusicCueEntry(Frozen):
    cue_id: Nonempty
    stem_id: Nonempty | None = None
    title: Nonempty
    credit_text: Nonempty
    source: Pin
    license_type: Nonempty
    license_evidence: Pin
    content_id_status: ContentIdStatus = "unknown"
    # Round 15: honest rights record. Default "unverified" (legacy cues did
    # not record it) — allowed to exist, surfaced at the delivery gate.
    rights_status: RightsStatus = "unverified"
    intended_use: Literal["personal", "monetized", "ad", "client_delivery", "internal"] = "monetized"
    attribution_placement: Literal["description", "on_screen", "credits", "metadata", "none"] | None = None
    license_expiry: str | None = None
    territory: Nonempty | None = None
    timeline_in_s: float = Field(ge=0.0)
    timeline_out_s: float = Field(gt=0.0)
    source_in_s: float = Field(ge=0.0)
    source_out_s: float | None = Field(default=None, gt=0.0)
    # W8-1 unified creative metadata (optional for backward compatibility)
    reference_profile: dict[str, str] | None = None
    sampled_reference: bool = False
    sync_point_s: float | None = None
    perceptual_peak_s: float | None = None
    duck_dialogue: bool | None = None
    under_dialogue: bool = False

    @model_validator(mode="after")
    def check_timecodes(self) -> Self:
        if self.timeline_out_s <= self.timeline_in_s:
            raise ValueError("timeline_out_s must exceed timeline_in_s")
        if self.source_out_s is not None and self.source_out_s <= self.source_in_s:
            raise ValueError("source_out_s must exceed source_in_s")
        if self.sampled_reference:
            raise ValueError("sampling the reference soundtrack is forbidden — compose/record an original cue")
        if self.reference_profile is not None:
            missing = [k for k in ("tempo_groove", "instrumentation", "emotional_arc") if not str(self.reference_profile.get(k) or "").strip()]
            if missing:
                raise ValueError(f"reference_profile must define all three traits, missing {missing}")
        if self.duck_dialogue is False and self.under_dialogue:
            raise ValueError("cues under dialogue must preserve it (duck_dialogue != false)")
        return self


class CueSheet(Frozen):
    format: Literal["post-cuesheet/1"] = "post-cuesheet/1"
    project_id: Nonempty
    timeline_id: Nonempty
    timeline_digest: Digest
    cues: tuple[MusicCueEntry, ...] = ()

    @model_validator(mode="after")
    def check_unique_cues(self) -> Self:
        ids = [cue.cue_id for cue in self.cues]
        if len(set(ids)) != len(ids):
            raise ValueError("cue_id values must be unique within CueSheet")
        return self


def validate_cue_sheet(
    cue_sheet: CueSheet,
    *,
    timeline: PostTimeline | None = None,
    root: Path | None = None,
) -> None:
    """Validate CueSheet timeline binding, Content ID status, and optional asset/license files."""
    if timeline is not None:
        if cue_sheet.project_id != timeline.project_id or cue_sheet.timeline_digest != timeline_digest(timeline):
            raise ContractError("cue_sheet", "cue sheet project_id or timeline_digest does not match current PostTimeline")
    for cue in cue_sheet.cues:
        # An honestly-unverified cue may exist; it surfaces via
        # cue_sheet_rights_findings at the delivery gate instead of blocking
        # intake. A cue claiming cleared/conditional must be Content-ID clear.
        if cue.content_id_status not in ALLOWED_CONTENT_ID_STATUSES and cue.rights_status != "unverified":
            raise ContractError(
                "cue_sheet",
                f"cue {cue.cue_id!r} has non-cleared content_id_status={cue.content_id_status!r}",
            )
        if root is not None:
            _ = verified_file(root, cue.source)
            _ = verified_file(root, cue.license_evidence)


def cue_sheet_rights_findings(cue_sheet: CueSheet, *, today: object = None) -> tuple[dict[str, str], ...]:
    """Warning-mode rights findings for a cue sheet (round 15).

    severity "delivery_block" = surface right before delivery/publish
    (unverified/blocked/NC-on-commercial/unknown-license/expired);
    "warning" = incomplete record. Nothing here blocks intake.
    """
    import datetime

    resolved_today = today if isinstance(today, datetime.date) else datetime.date.today()
    out: list[dict[str, str]] = []
    for cue in cue_sheet.cues:
        def add(severity: Literal["warning", "delivery_block"], message: str) -> None:
            out.append({"severity": severity, "cue_id": cue.cue_id, "message": message})

        if cue.license_type not in LICENSE_TYPES:
            add("warning", f"license_type {cue.license_type!r} outside vocabulary {LICENSE_TYPES}; "
                           + "record the vocabulary value and pin raw terms in license_evidence")
        if cue.license_type in NC_LICENSE_TYPES and cue.intended_use in COMMERCIAL_INTENDED_USES:
            add("delivery_block", f"{cue.license_type} (non-commercial) with intended_use={cue.intended_use}")
        if cue.license_type == "unknown":
            add("delivery_block", "license_type=unknown: terms not confirmed")
        if cue.rights_status in ("unverified", "blocked"):
            add("delivery_block", f"rights_status={cue.rights_status}: confirm terms before delivery/publish")
        if cue.content_id_status not in ALLOWED_CONTENT_ID_STATUSES:
            add("delivery_block", f"content_id_status={cue.content_id_status} not cleared")
        if cue.license_expiry:
            try:
                expiry = datetime.date.fromisoformat(cue.license_expiry)
            except ValueError:
                add("warning", f"license_expiry {cue.license_expiry!r} is not an ISO date")
            else:
                if expiry < resolved_today:
                    add("delivery_block", f"license expired {cue.license_expiry}")
    return tuple(out)
