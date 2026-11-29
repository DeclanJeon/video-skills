"""Catch silent default-insertion migration of an old approved payload."""
from __future__ import annotations
import hashlib
from pathlib import Path


def test_legacy_inspection_preserves_raw_bytes_without_migration(tmp_path: Path) -> None:
    from caption_design.compat import inspect_legacy_plan
    raw=b'{ "schema_version": "2.0", "retained": [1, 2] }\n'
    path=tmp_path/'old.json'
    path.write_bytes(raw)
    result=inspect_legacy_plan(path)
    assert result is not None
    assert result.payload.encode()==raw
    assert result.source_sha256==hashlib.sha256(raw).hexdigest()
    assert result.finding.code=='plan_revision_required'
    assert result.finding.severity=='error'


def test_cli_old_check_reports_replan_and_preview_never_creates_output(tmp_path: Path) -> None:
    import subprocess
    import sys
    path=tmp_path/'old.json'
    path.write_text('{"schema_version":"2.0"}')
    command=[sys.executable,str(Path(__file__).resolve().parents[1]/'orchestrator.py')]
    checked=subprocess.run([*command,'check','--plan',str(path)],capture_output=True,text=True)
    assert checked.returncode==2 and 'plan_revision_required' in checked.stdout
    output=tmp_path/'forbidden'
    denied=subprocess.run([*command,'preview','--plan',str(path),'--accepted-plan-hash','old','--out',str(output)],capture_output=True,text=True)
    assert denied.returncode==2 and 'plan_revision_required' in denied.stderr
    assert not output.exists()


def test_current_plan_is_not_reinterpreted_as_legacy(tmp_path: Path) -> None:
    from caption_design.compat import inspect_legacy_plan
    path=tmp_path/'current.json'
    path.write_text('{"schema_version":"2.1"}')
    assert inspect_legacy_plan(path) is None
