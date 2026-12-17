"""Provider-neutral async/remote job session validation.

A session is only a portable contract. It does not imply that a remote runner
exists; adapters may map it to terminal multiplexers, mobile approval surfaces,
or queue workers after separate review.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import cast

Record = dict[str, object]

STATES = {"queued", "running", "input_needed", "completed", "failed", "cancelled"}
TERMINAL = {"completed", "failed", "cancelled"}


def validate_job_session(session: Record) -> list[str]:
    errors: list[str] = []
    if session.get("version") != 1:
        errors.append("job_session.version must be 1")
    if not session.get("job_id"):
        errors.append("job_session.job_id is required")
    state_obj = session.get("state")
    state = state_obj if isinstance(state_obj, str) else ""
    if state not in STATES:
        errors.append("job_session.state is unknown")
    if not session.get("resume_token"):
        errors.append("job_session.resume_token is required")
    if not isinstance(session.get("output_tail"), list):
        errors.append("job_session.output_tail must be a list")
    input_obj = session.get("input_needed")
    input_needed = cast(Record, input_obj) if isinstance(input_obj, dict) else None
    if state == "input_needed":
        if input_needed is None:
            errors.append("job_session.input_needed is required in input_needed state")
        else:
            if not input_needed.get("payload_schema"):
                errors.append("job_session.input_needed.payload_schema is required")
            if not input_needed.get("prompt"):
                errors.append("job_session.input_needed.prompt is required")
    elif input_needed is not None and state in TERMINAL:
        errors.append("job_session terminal states cannot request more input")
    approval_obj = session.get("approval")
    if approval_obj is not None:
        if not isinstance(approval_obj, dict):
            errors.append("job_session.approval must be an object")
        else:
            approval = cast(Record, approval_obj)
            expected = input_needed.get("payload_schema") if input_needed is not None else None
            if expected and approval.get("schema") != expected:
                errors.append("job_session.approval.schema must match input_needed.payload_schema")
            if not approval.get("approved_by"):
                errors.append("job_session.approval.approved_by is required")
            if approval.get("decision") not in {"approve", "reject", "revise"}:
                errors.append("job_session.approval.decision must be approve/reject/revise")
    # Round 18 progress fields (all optional; absence is not an error).
    for field in ("started_at", "last_reported_at"):
        value = session.get(field)
        if value is not None and _parse_ts(value) is None:
            errors.append(f"job_session.{field} must be an ISO-8601 timestamp or null")
    completed, total = session.get("completed_cuts"), session.get("total_cuts")
    for field, value in (("completed_cuts", completed), ("total_cuts", total)):
        if value is not None and (not isinstance(value, int) or isinstance(value, bool) or value < 0):
            errors.append(f"job_session.{field} must be a non-negative integer or null")
    if isinstance(completed, int) and isinstance(total, int) and completed > total:
        errors.append("job_session.completed_cuts must not exceed total_cuts")
    eta = session.get("eta_s")
    if eta is not None and (not isinstance(eta, (int, float)) or isinstance(eta, bool) or eta < 0):
        errors.append("job_session.eta_s must be a non-negative number or null")
    return errors


def _parse_ts(value: object) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _span(seconds: float) -> str:
    return f"{seconds / 60:.0f}분" if seconds >= 90 else f"{seconds:.0f}초"


def progress_report(session: Record, *, now: datetime | None = None) -> str:
    """Fixed template from state fields only; no invented ETA.

    eta_s empty -> "남은 시간 미산출" verbatim, so the host cannot fill the
    gap with a guess. Trigger: call on cut-completion events (see
    should_report_progress), not on a ratio+time dual condition.
    """
    completed = session.get("completed_cuts")
    total = session.get("total_cuts")
    started = _parse_ts(session.get("started_at"))
    current = now or datetime.now(timezone.utc)
    elapsed = f"{_span(max(0.0, (current - started).total_seconds()))} 경과" if started else "경과 시간 미기록"
    eta = session.get("eta_s")
    eta_part = f"남은 시간 약 {_span(float(eta))}" if isinstance(eta, (int, float)) and not isinstance(eta, bool) and eta >= 0 else "남은 시간 미산출"
    counts = f"{total}컷 중 {completed}컷 완료" if isinstance(completed, int) and isinstance(total, int) else "컷 수 미기록"
    return f"{counts}, {elapsed}, {eta_part}"


def should_report_progress(session: Record, *, last_reported_completed: int | None = None) -> bool:
    """Cut-completion event trigger with duplicate suppression."""
    completed = session.get("completed_cuts")
    if not isinstance(completed, int) or isinstance(completed, bool):
        return False
    if last_reported_completed is None:
        return completed > 0
    return completed > last_reported_completed
