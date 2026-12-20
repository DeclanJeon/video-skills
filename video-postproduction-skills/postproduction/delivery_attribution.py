"""Receiver-facing supplied credits from actual main/variant consumption; no legal-issuer or on-screen compliance fiction."""
from pathlib import Path
from typing import Literal, cast

from postproduction.artifact_graph import artifact_union
from postproduction.backends.effect_models import EffectPlan
from postproduction.backends.sound_models import SoundPlan
from postproduction.backends.text_models import TextRecipe
from postproduction.common import Frozen, Nonempty, Pin
from postproduction.cue_sheet_models import CueSheet, cue_sheet_rights_findings, validate_cue_sheet
from postproduction.delivery_models import DeliveryContract
from postproduction.edit_models import ALLOWED_CONTENT_ID_STATUSES, AudioRightsGrant, ContentIdStatus
from postproduction.environment.models import Tool
from postproduction.errors import ContractError
from postproduction.files import read_model, verified_file
from postproduction.state_models import PostState
from postproduction.style_models import StyleRecipe


class AttributionRecord(Frozen):
    artifact_id: Nonempty
    asset_kind: Literal["caption_style", "audio_music", "audio_stem"] = "caption_style"
    style: Pin | None = None
    cue_id: Nonempty | None = None
    content_id_status: ContentIdStatus | None = None
    credits: tuple[Nonempty, ...]
    presentation: Literal["receiver_record"] = "receiver_record"
    reference_use: Literal["concept_only", "licensed_pixels"] | None = None
    references: tuple[Pin, ...] = ()
    license_evidence: tuple[Pin, ...]


class AttributionFinding(Frozen):
    # Round 15: rights gaps surface here instead of silently vanishing.
    # severity "delivery_block" = confirm before delivery/publish (warning
    # mode: collecting attribution never blocks on these alone).
    severity: Literal["warning", "delivery_block"]
    kind: Literal["missing_stem_rights", "unverified_grant", "unverified_cue", "missing_credit_text"]
    subject: Nonempty
    message: Nonempty


class AttributionManifest(Frozen):
    format: Literal["post-attributions/1"] = "post-attributions/1"
    receiver: Nonempty
    issuer_authenticated: Literal[False] = False
    records: tuple[AttributionRecord, ...]
    findings: tuple[AttributionFinding, ...] = ()


def _scan(state: PostState, artifact_ids: tuple[str, ...], root: Path) -> tuple[tuple[AttributionRecord, ...], tuple[AttributionFinding, ...]]:
    records: list[AttributionRecord] = []
    findings: list[AttributionFinding] = []
    seen_findings: set[tuple[str, str, str]] = set()

    def finding(
        severity: Literal["warning", "delivery_block"],
        kind: Literal["missing_stem_rights", "unverified_grant", "unverified_cue", "missing_credit_text"],
        subject: str,
        message: str,
    ) -> None:
        if (kind, subject, message) not in seen_findings:
            seen_findings.add((kind, subject, message))
            findings.append(AttributionFinding(severity=severity, kind=kind, subject=subject, message=message))
    seen_cues: set[tuple[str, str, str]] = set()
    cue_sheet: CueSheet | None = None
    primary_id = artifact_ids[0]
    primary_artifact = next(a for a in state.artifacts if a.id == primary_id)
    primary_job = next(j for j in state.jobs if j.id == primary_artifact.job_id)
    primary_timeline = next((t for t in state.timelines if t.branch == primary_job.packet.order.branch), state.timelines[0])
    if state.intake.brief.cue_sheet is not None:
        cue_sheet = read_model(root, state.intake.brief.cue_sheet, CueSheet)
        validate_cue_sheet(cue_sheet, timeline=primary_timeline, root=root)
        for f in cue_sheet_rights_findings(cue_sheet):
            sev = cast(Literal["warning", "delivery_block"], f["severity"])
            finding(sev, "unverified_cue", f["cue_id"], f["message"])

    grants_by_stem: dict[str, AudioRightsGrant] = {
        grant.stem_id: grant for grant in (*state.intake.authority.audio_grants, *state.audio_grants)
    }

    for artifact in artifact_union(state, artifact_ids):
        producer = next(j for j in state.jobs if j.id == artifact.job_id)
        if producer.packet.order.backend == Tool.EFFECTCRAFT:
            plan = EffectPlan.model_validate_json(producer.packet.payload)
            if not isinstance(plan.recipe, TextRecipe):
                continue
            style = read_model(root, plan.recipe.style, StyleRecipe)
            if style.attribution_presentation == "on_screen":
                raise ContractError(
                    "attribution",
                    "on-screen credit requires an explicitly verified presentation route; receiver metadata is not fulfillment",
                )
            if not style.attribution:
                continue
            evidence = (
                style.font.license_evidence,
                *((style.asset_license_evidence,) if style.asset_license_evidence is not None else ()),
            )
            for pin in (*evidence, *style.references):
                _ = verified_file(root, pin)
            records.append(
                AttributionRecord(
                    artifact_id=artifact.id,
                    asset_kind="caption_style",
                    style=plan.recipe.style,
                    credits=style.attribution,
                    reference_use=style.reference_use,
                    references=style.references,
                    license_evidence=evidence,
                )
            )
        elif producer.packet.order.backend == Tool.SOUNDCRAFT:
            sound_plan = SoundPlan.model_validate_json(producer.packet.payload)
            stem_ids = {s.id for s in sound_plan.stems}
            stem_hashes = {s.asset.sha256 for s in sound_plan.stems}
            if cue_sheet is not None:
                for cue in cue_sheet.cues:
                    if cue.stem_id in stem_ids or cue.source.sha256 in stem_hashes:
                        key = (artifact.id, "cue", cue.cue_id)
                        if key not in seen_cues:
                            seen_cues.add(key)
                            records.append(
                                AttributionRecord(
                                    artifact_id=artifact.id,
                                    asset_kind="audio_music",
                                    cue_id=cue.cue_id,
                                    content_id_status=cue.content_id_status,
                                    credits=(cue.credit_text,),
                                    license_evidence=(cue.license_evidence,),
                                )
                            )
            cue_stem_ids: set[str] = {c.stem_id for c in cue_sheet.cues if c.stem_id} if cue_sheet else set()
            cue_hashes: set[str] = {c.source.sha256 for c in cue_sheet.cues} if cue_sheet else set()
            for stem_asset in sound_plan.stems:
                grant = grants_by_stem.get(stem_asset.id)
                if grant is None:
                    # Round 15 + DES-78: flag MX/FX/VO/AMBIENCE/DX_FX stems with neither grant nor cue.
                    if stem_asset.role in ("MX", "FX", "VO", "AMBIENCE", "DX_FX") and stem_asset.id not in cue_stem_ids \
                            and stem_asset.asset.sha256 not in cue_hashes:
                        finding("delivery_block", "missing_stem_rights", stem_asset.id,
                                f"{stem_asset.role} stem {stem_asset.id!r} has no audio grant and no cue-sheet entry: "
                                + "rights unrecorded, confirm before delivery/publish")
                    continue
                if grant.content_id_status not in ALLOWED_CONTENT_ID_STATUSES and grant.rights_status != "unverified":
                    raise ContractError("attribution", f"audio_grant {grant.id!r} has non-cleared content_id_status")
                if grant.rights_status in ("unverified", "blocked"):
                    finding("delivery_block", "unverified_grant", grant.id,
                            f"audio grant {grant.id!r} rights_status={grant.rights_status}: confirm terms before delivery/publish")
                if not grant.credit_text:
                    finding("warning", "missing_credit_text", grant.id,
                            f"audio grant {grant.id!r} has no credit_text: credits fall back to the internal id")
                _ = verified_file(root, grant.license_evidence)
                key = (artifact.id, "grant", grant.id)
                if key not in seen_cues:
                    seen_cues.add(key)
                    records.append(
                        AttributionRecord(
                            artifact_id=artifact.id,
                            asset_kind="audio_stem",
                            cue_id=grant.id,
                            content_id_status=grant.content_id_status,
                            credits=(grant.credit_text or grant.id,),
                            license_evidence=(grant.license_evidence,),
                        )
                    )

    if cue_sheet is not None:
        recorded_cue_ids = {cid for _, kind, cid in seen_cues if kind == "cue"}
        for cue in cue_sheet.cues:
            if cue.cue_id not in recorded_cue_ids:
                records.append(
                    AttributionRecord(
                        artifact_id=primary_id,
                        asset_kind="audio_music",
                        cue_id=cue.cue_id,
                        content_id_status=cue.content_id_status,
                        credits=(cue.credit_text,),
                        license_evidence=(cue.license_evidence,),
                    )
                )
    return tuple(records), tuple(findings)


def attribution_records(state: PostState, artifact_ids: tuple[str, ...], root: Path) -> tuple[AttributionRecord, ...]:
    return _scan(state, artifact_ids, root)[0]


def attribution_findings(state: PostState, artifact_ids: tuple[str, ...], root: Path) -> tuple[AttributionFinding, ...]:
    """Rights gaps (missing MX/FX stem rights, unverified grant/cue) as findings, warning mode."""
    return _scan(state, artifact_ids, root)[1]


# Hard rights blocks at delivery time (round 15): blocked/disputed Content
# ID, blocked rights, NC-on-commercial, expired license. Merely-unverified
# records and MX/FX stems with no rights record collect with findings
# (warning mode, delivery-block candidates) instead of blocking, so legacy
# projects are surfaced, not retro-forced.
HARD_BLOCK_MARKERS = ("content_id_status=blocked", "content_id_status=disputed",
                      "rights_status=blocked", "non-commercial", "license expired")


def hard_block_findings(findings: tuple[AttributionFinding, ...]) -> tuple[AttributionFinding, ...]:
    return tuple(f for f in findings if f.severity == "delivery_block"
                 and any(h in f.message for h in HARD_BLOCK_MARKERS))


def collect_attribution(state: PostState, contract: DeliveryContract, root: Path) -> AttributionManifest:
    records, findings = _scan(state, (contract.artifact_id, *contract.variants), root)
    hard = hard_block_findings(findings)
    if hard:
        raise ContractError("attribution",
                            "delivery blocked by rights findings: "
                            + "; ".join(f"{f.subject}: {f.message}" for f in hard))
    return AttributionManifest(receiver=contract.receiver, records=records, findings=findings)
