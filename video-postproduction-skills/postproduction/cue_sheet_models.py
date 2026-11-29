"""Typed postproduction music cue sheet contract for BGM rights, Content ID status, timecodes, and timeline digest."""
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, model_validator

from postproduction.common import Digest, Frozen, Nonempty, Pin
from postproduction.edit_models import ALLOWED_CONTENT_ID_STATUSES, ContentIdStatus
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
    timeline_in_s: float = Field(ge=0.0)
    timeline_out_s: float = Field(gt=0.0)
    source_in_s: float = Field(ge=0.0)
    source_out_s: float | None = Field(default=None, gt=0.0)

    @model_validator(mode="after")
    def check_timecodes(self) -> Self:
        if self.timeline_out_s <= self.timeline_in_s:
            raise ValueError("timeline_out_s must exceed timeline_in_s")
        if self.source_out_s is not None and self.source_out_s <= self.source_in_s:
            raise ValueError("source_out_s must exceed source_in_s")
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
        if cue.content_id_status not in ALLOWED_CONTENT_ID_STATUSES:
            raise ContractError(
                "cue_sheet",
                f"cue {cue.cue_id!r} has non-cleared content_id_status={cue.content_id_status!r}",
            )
        if root is not None:
            _ = verified_file(root, cue.source)
            _ = verified_file(root, cue.license_evidence)
