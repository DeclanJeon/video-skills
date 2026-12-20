"""Per-project edit authority and delivery inputs are not installation grants."""
from enum import StrEnum
from typing import Literal, Self

from pydantic import model_validator

from postproduction.common import ClockRate, Digest, Frozen, Nonempty, Pin, Positive
from postproduction.errors import ContractError
from postproduction.loudness_models import LoudnessPolicy


class Change(StrEnum):
    TRIM = "trim"
    REORDER = "reorder"
    OVERLAP = "overlap"
    RETIME = "retime"
    COMPOSITE = "composite"
    AUDIO = "audio"
    CAPTIONS = "captions"
    COLOR = "color"
    BRANCH = "branch"


# Scaffolded brief/profile drafts carry status="draft_unapproved" (warning mode);
# a draft_unapproved EditAuthority is rejected at intake from the start (DES-63 r6).
type ApprovalStatus = Literal["approved", "draft_unapproved"]


class DeliveryProfile(Frozen):
    id: Nonempty
    width: Positive
    height: Positive
    fps: ClockRate
    sample_rate: Positive
    channels: Positive
    container: Literal["mp4", "mov", "mkv"]
    video_codec: Nonempty
    audio_codec: Nonempty
    loudness: LoudnessPolicy | None = None
    status: ApprovalStatus = "approved"


type RightsStatus = Literal["cleared", "conditional", "unverified", "blocked"]


class AudioRightsGrant(Frozen):
    id: Nonempty
    stem_id: Nonempty
    role: Literal["DX", "VO", "MX", "FX", "AMBIENCE", "MIX", "DX_FX"] = "MX"
    asset: Pin
    license_evidence: Pin
    content_id_status: Literal["clear", "claim_cleared", "allowlisted", "disputed", "blocked", "unknown"] = "unknown"
    # Round 15: the actual credit wording (not the internal grant id) and an
    # honest rights status. "unverified" = terms not confirmed yet; it is
    # allowed to exist and surfaces at the delivery gate, never as cleared.
    credit_text: Nonempty | None = None
    rights_status: RightsStatus = "unverified"


type ContentIdStatus = Literal["clear", "claim_cleared", "allowlisted", "disputed", "blocked", "unknown"]
ALLOWED_CONTENT_ID_STATUSES: tuple[ContentIdStatus, ...] = ("clear", "claim_cleared", "allowlisted")


class GradeIntent(Frozen):
    """Direction-layer colour intent (DES-61 §5). Carried by the brief; applied only if the authority allows colour changes."""
    color_temp: Nonempty | None = None
    palette_role: Nonempty | None = None
    contrast_ratio: Nonempty | None = None
    saturation: Nonempty | None = None


class EditBrief(Frozen):
    project_id: Nonempty
    intent: Nonempty
    required_assets: tuple[Nonempty, ...] = ()
    required_stems: tuple[Nonempty, ...] = ()
    bgm_policy: Literal["none", "post_mix_required", "licensed_library", "custom_stem"] = "none"
    cue_sheet: Pin | None = None
    beat_locked_edit: bool = False
    grade_intent: GradeIntent | None = None
    status: ApprovalStatus = "approved"


class EditAuthority(Frozen):
    id: Nonempty
    project_id: Nonempty
    receiver: Nonempty
    handoff_digest: Digest
    scope_revision: Nonempty
    brief_digest: Digest
    profile_digest: Digest
    allowed_changes: tuple[Change, ...] = ()
    assets: tuple[Pin, ...] = ()
    audio_grants: tuple[AudioRightsGrant, ...] = ()
    evidence: Pin
    status: ApprovalStatus = "approved"

    @model_validator(mode="after")
    def unique_audio_grants(self) -> Self:
        if len({g.id for g in self.audio_grants}) != len(self.audio_grants):
            raise ContractError("authority", "duplicate audio_grant id")
        if len({g.stem_id for g in self.audio_grants}) != len(self.audio_grants):
            raise ContractError("authority", "duplicate audio_grant stem_id")
        return self
