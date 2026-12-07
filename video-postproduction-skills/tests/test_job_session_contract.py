"""Async/remote job-session contract: 재연결 가능한 상태와 승인 envelope."""
from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from postproduction import job_session as js  # noqa: E402


def valid_session():
    return {"version": 1, "job_id": "job-20261207-001", "state": "input_needed",
            "resume_token": "resume-abc", "output_tail": ["render proxy 1/3"],
            "input_needed": {"kind": "approval", "prompt": "clip_plan 승인", "payload_schema": "clip_plan.approval/1"},
            "approval": None}


def test_valid_input_needed_session_passes():
    assert js.validate_job_session(valid_session()) == []


def test_input_needed_requires_schema_and_resume_token():
    session = valid_session(); session["resume_token"] = ""; session["input_needed"]["payload_schema"] = ""
    errors = js.validate_job_session(session)
    assert any("resume_token" in e for e in errors)
    assert any("payload_schema" in e for e in errors)


def test_approval_must_match_requested_schema_and_include_actor():
    session = valid_session()
    session["approval"] = {"schema": "other/1", "decision": "approve"}
    errors = js.validate_job_session(session)
    assert any("approval.schema" in e for e in errors)
    assert any("approved_by" in e for e in errors)


def test_terminal_states_cannot_request_more_input():
    session = valid_session(); session["state"] = "completed"
    assert any("terminal" in e for e in js.validate_job_session(session))
