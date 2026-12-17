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


def test_progress_fields_optional_and_validated():
    session = valid_session()
    assert js.validate_job_session(session) == []  # absent = fine
    session.update({"started_at": "2026-12-18T00:00:00+00:00", "completed_cuts": 5,
                    "total_cuts": 12, "last_reported_at": None, "eta_s": None})
    assert js.validate_job_session(session) == []
    session["completed_cuts"] = 13
    assert any("completed_cuts" in e for e in js.validate_job_session(session))
    session["completed_cuts"] = 5; session["started_at"] = "not-a-time"
    assert any("started_at" in e for e in js.validate_job_session(session))


def test_progress_report_template_and_trigger():
    from datetime import datetime, timezone
    session = valid_session()
    session.update({"started_at": "2026-12-18T00:00:00+00:00",
                    "completed_cuts": 5, "total_cuts": 12})
    now = datetime(2026, 12, 18, 0, 8, tzinfo=timezone.utc)
    assert js.progress_report(session, now=now) == "12컷 중 5컷 완료, 8분 경과, 남은 시간 미산출"
    session["eta_s"] = 600
    assert js.progress_report(session, now=now).endswith("남은 시간 약 10분")
    assert js.should_report_progress(session, last_reported_completed=4)
    assert not js.should_report_progress(session, last_reported_completed=5)


def test_finish_records_elapsed_evidence(tmp_path, monkeypatch):
    """Round 18 P1: finish execution stamps measured elapsed_s into OpResult."""
    from postproduction import cli_finish
    from postproduction.finish_ops import OpResult
    spec = cli_finish.FinishSpec(op="export_otio", source="a.mp4", output="b.otio")
    monkeypatch.setattr(cli_finish, "input_model", lambda *a, **k: spec)
    monkeypatch.setattr(cli_finish, "_run_op", lambda root, value: OpResult(
        op="export_otio", input_sha256="0" * 64, output_sha256="1" * 64,
        command=("export_otio",), measurements={}))
    emitted = {}
    monkeypatch.setattr(cli_finish, "emit", lambda result: emitted.update(result.measurements))
    cli_finish.finish(tmp_path / "project.json", tmp_path / "spec.json")
    assert emitted["elapsed_s"] >= 0
