"""Receiver-facing supplied credits from actual main/variant consumption; no legal-issuer or on-screen compliance fiction."""
from pathlib import Path
from typing import Literal

from postproduction.artifact_graph import artifact_union
from postproduction.backends.effect_models import EffectPlan
from postproduction.backends.sound_models import SoundPlan
from postproduction.backends.text_models import TextRecipe
from postproduction.common import Frozen, Nonempty, Pin
from postproduction.cue_sheet_models import CueSheet, validate_cue_sheet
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


class AttributionManifest(Frozen):
    format: Literal["post-attributions/1"] = "post-attributions/1"
    receiver: Nonempty
    issuer_authenticated: Literal[False] = False
    records: tuple[AttributionRecord, ...]


def attribution_records(state: PostState, artifact_ids: tuple[str, ...], root: Path) -> tuple[AttributionRecord, ...]:
    records: list[AttributionRecord] = []
    seen_cues: set[tuple[str, str]] = set()
    cue_sheet: CueSheet | None = None
    primary_id = artifact_ids[0]
    primary_artifact = next(a for a in state.artifacts if a.id == primary_id)
    primary_job = next(j for j in state.jobs if j.id == primary_artifact.job_id)
    primary_timeline = next((t for t in state.timelines if t.branch == primary_job.packet.order.branch), state.timelines[0])
    if state.intake.brief.cue_sheet is not None:
        cue_sheet = read_model(root, state.intake.brief.cue_sheet, CueSheet)
        validate_cue_sheet(cue_sheet, timeline=primary_timeline, root=root)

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
                        key = (artifact.id, cue.cue_id)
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
            for stem_asset in sound_plan.stems:
                grant = grants_by_stem.get(stem_asset.id)
                if grant is None:
                    continue
                if grant.content_id_status not in ALLOWED_CONTENT_ID_STATUSES:
                    raise ContractError("attribution", f"audio_grant {grant.id!r} has non-cleared content_id_status")
                _ = verified_file(root, grant.license_evidence)
                key = (artifact.id, grant.id)
                if key not in seen_cues:
                    seen_cues.add(key)
                    records.append(
                        AttributionRecord(
                            artifact_id=artifact.id,
                            asset_kind="audio_stem",
                            cue_id=grant.id,
                            content_id_status=grant.content_id_status,
                            credits=(grant.id,),
                            license_evidence=(grant.license_evidence,),
                        )
                    )

    if cue_sheet is not None:
        recorded_cue_ids = {cid for _, cid in seen_cues}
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
    return tuple(records)


def collect_attribution(state: PostState, contract: DeliveryContract, root: Path) -> AttributionManifest:
    return AttributionManifest(receiver=contract.receiver,
        records=attribution_records(state,(contract.artifact_id,*contract.variants),root))
