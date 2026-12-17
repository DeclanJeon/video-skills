"""Round 18 P0: reserved/observed timestamps, old-state compatibility."""
from production.execution import observe, reserve
from production.models import Attempt, AttemptId, Phase, Receipt
from test_execution import reserved


def test_reserve_stamps_reserved_at(seed, capability, authority, tmp_path):
    state, _packet = reserved(seed, capability, authority, tmp_path)
    attempt = state.attempts[0]
    assert attempt.reserved_at is not None
    assert attempt.observed_at is None and attempt.terminal_observed_at is None


def test_terminal_failure_records_observed_at(seed, capability, authority, tmp_path):
    state, packet = reserved(seed, capability, authority, tmp_path)
    state = observe(state, "ATT-1", Receipt(
        phase=Phase.FAILED, job_id="j1", evidence="remote failed",
        request_hash=packet.request_hash, observed_at="2026-12-18T01:00:00+00:00"))
    attempt = state.attempts[0]
    assert attempt.terminal_observed_at == "2026-12-18T01:00:00+00:00"
    assert attempt.observed_at == "2026-12-18T01:00:00+00:00"


def test_download_does_not_overwrite_terminal_observed_at(seed, capability, authority, tmp_path):
    state, packet = reserved(seed, capability, authority, tmp_path)
    state = observe(state, "ATT-1", Receipt(
        phase=Phase.SUCCEEDED, job_id="j1", evidence="done",
        request_hash=packet.request_hash, observed_at="2026-12-18T01:00:00+00:00"))
    state = observe(state, "ATT-1", Receipt(
        phase=Phase.DOWNLOADED, job_id="j1", evidence="downloaded",
        request_hash=packet.request_hash, observed_at="2026-12-18T01:10:00+00:00"))
    attempt = state.attempts[0]
    assert attempt.terminal_observed_at == "2026-12-18T01:00:00+00:00"
    assert attempt.observed_at == "2026-12-18T01:10:00+00:00"


def test_old_attempt_json_without_timestamps_still_loads(seed, capability, authority, tmp_path):
    state, _packet = reserved(seed, capability, authority, tmp_path)
    data = state.attempts[0].model_dump(mode="json")
    for field in ("reserved_at", "observed_at", "terminal_observed_at"):
        data.pop(field)
    loaded = Attempt.model_validate(data)
    assert loaded.reserved_at is None  # null = unrecorded, not zero
