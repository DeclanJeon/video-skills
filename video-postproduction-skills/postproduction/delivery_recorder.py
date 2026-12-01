"""Canonical known local delivery facts follow durable bundle publication; no competing package decision registry."""
from dataclasses import dataclass

from postproduction.delivery import build_delivery
from postproduction.delivery_models import DeliveryContract, DeliveryRecord
from postproduction.errors import ContractError
from postproduction.ledger_io import cas_commit
from postproduction.state_models import PostState
from postproduction.store_port import WriterPort


@dataclass(frozen=True,slots=True)
class DeliveryRecorder:
    store: WriterPort

    def record(self, contract: DeliveryContract, expected_revision: int) -> DeliveryRecord:
        def _apply(state: PostState) -> tuple[PostState, DeliveryRecord]:
            if any(d.contract.id == contract.id for d in state.deliveries):
                raise ContractError("delivery", "known delivery identity already exists; observe/version instead of replay")
            bundle = build_delivery(state, contract, self.store.path)
            record = DeliveryRecord(contract=contract, bundle=bundle)
            return state.model_copy(update={"deliveries": (*state.deliveries, record)}), record

        return cas_commit(self.store, expected_revision, "delivery compare-and-swap failed", _apply)
