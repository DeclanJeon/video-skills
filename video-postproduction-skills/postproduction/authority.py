"""Match current exact edit inputs; no permission is inferred from tool capability."""
from pathlib import Path

from postproduction.cue_sheet_models import CueSheet, validate_cue_sheet
from postproduction.edit_models import ALLOWED_CONTENT_ID_STATUSES
from postproduction.errors import ContractError
from postproduction.files import read_model, verified_file
from postproduction.intake_models import PostIntake


def authorize(intake: PostIntake, root: Path) -> None:
    """Validate the declared grant and its physical evidence, not issuer authenticity."""
    authority, request = intake.authority, intake.request
    expected = (request.project_id, intake.handoff.receiver, request.handoff.sha256,
                intake.snapshot.batch.scope_revision, request.brief.sha256, request.profile.sha256)
    actual = (authority.project_id, authority.receiver, authority.handoff_digest,
              authority.scope_revision, authority.brief_digest, authority.profile_digest)
    if actual != expected or intake.brief.project_id != request.project_id:
        raise ContractError("authority", "grant is not bound to these exact project/edit inputs")
    _ = verified_file(root, authority.evidence)
    granted_audio_pins = tuple(p for grant in authority.audio_grants for p in (grant.asset, grant.license_evidence))
    for grant in authority.audio_grants:
        if grant.content_id_status not in ALLOWED_CONTENT_ID_STATUSES:
            raise ContractError("authority", f"audio_grant {grant.id!r} does not have cleared content_id_status")
        _ = verified_file(root, grant.asset)
        _ = verified_file(root, grant.license_evidence)
    allowed_pins = (*authority.assets, *granted_audio_pins)
    extras = (
        *request.upstream,
        *(p for stem in request.stems for p in (stem.asset, stem.independence_evidence)),
    )
    if any(pin not in allowed_pins for pin in extras):
        raise ContractError("authority", "additional supplied media/provenance is not in the exact edit asset grant")
    if intake.brief.cue_sheet is not None:
        sheet = read_model(root, intake.brief.cue_sheet, CueSheet)
        validate_cue_sheet(sheet, root=root)
