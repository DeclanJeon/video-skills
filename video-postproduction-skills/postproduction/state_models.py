"""Canonical postproduction namespace; native files remain projections, not competing registries."""
from typing import Literal, Self

from pydantic import model_validator

from postproduction.audio_models import StemAsset
from postproduction.common import Frame, Frozen, Nonempty
from postproduction.edit_models import AudioRightsGrant
from postproduction.errors import ContractError
from postproduction.environment.observation_models import EnvironmentObservation
from postproduction.intake_models import PostIntake
from postproduction.invalidation_models import Invalidation
from postproduction.quality_models import QualityReport
from postproduction.delivery_models import DeliveryRecord
from postproduction.job_models import ArtifactRef, PostJob
from postproduction.work_models import WorkOrder
from postproduction.timeline_models import PostTimeline


class PostState(Frozen):
    format: Literal["post-state/1"] = "post-state/1"
    revision: Frame = 0
    intake: PostIntake
    intake_history: tuple[PostIntake, ...] = ()
    timelines: tuple[PostTimeline, ...]
    timeline_history: tuple[PostTimeline, ...] = ()
    orders: tuple[WorkOrder, ...] = ()
    jobs: tuple[PostJob, ...] = ()
    artifacts: tuple[ArtifactRef, ...] = ()
    environment_events: tuple[EnvironmentObservation, ...] = ()
    invalidations: tuple[Invalidation, ...] = ()
    reviews: tuple[QualityReport, ...] = ()
    deliveries: tuple[DeliveryRecord, ...] = ()
    notes: tuple[Nonempty, ...] = ()
    observed_input_issues: tuple[Nonempty, ...] = ()
    post_stems: tuple[StemAsset, ...] = ()
    audio_grants: tuple[AudioRightsGrant, ...] = ()

    @model_validator(mode="after")
    def unique_audio_grants(self) -> Self:
        if len({g.id for g in self.audio_grants}) != len(self.audio_grants):
            raise ContractError("state", "duplicate audio_grant id")
        if len({g.stem_id for g in self.audio_grants}) != len(self.audio_grants):
            raise ContractError("state", "duplicate audio_grant stem_id")
        return self
