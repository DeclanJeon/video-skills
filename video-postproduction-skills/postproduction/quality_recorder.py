"""One writer/CAS publishes exact computed current review; caller cannot provide precomputed local gate results."""
from dataclasses import dataclass

from postproduction.ledger_io import cas_commit
from postproduction.quality import review_artifact
from postproduction.quality_models import QualityReport, QualitySubmission
from postproduction.state_models import PostState
from postproduction.store_port import WriterPort


@dataclass(frozen=True,slots=True)
class QualityRecorder:
    store: WriterPort

    def record(self, submission: QualitySubmission, expected_revision: int) -> QualityReport:
        def _apply(state: PostState) -> tuple[PostState, QualityReport]:
            updated = review_artifact(state, submission, self.store.path)
            return updated, updated.reviews[-1]

        return cas_commit(self.store, expected_revision, "review compare-and-swap failed", _apply)
