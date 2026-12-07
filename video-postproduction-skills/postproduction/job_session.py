"""Provider-neutral async/remote job session validation.

A session is only a portable contract. It does not imply that a remote runner
exists; adapters may map it to terminal multiplexers, mobile approval surfaces,
or queue workers after separate review.
"""
from __future__ import annotations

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
    return errors
