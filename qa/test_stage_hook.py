"""DES-36 B6: the harness adapter is thin, non-blocking and judgement-free."""
from __future__ import annotations

from pathlib import Path
import subprocess
import sys

import pre_fixtures as fx

ROOT = Path(__file__).resolve().parents[1]
HOOK = [sys.executable, str(ROOT / "scripts/stage_hook.py")]


def run(cwd: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([*HOOK, *args], cwd=cwd, capture_output=True, text=True)


def test_noop_outside_a_ledger_project(tmp_path: Path) -> None:
    proc = run(tmp_path)
    assert proc.returncode == 0 and proc.stdout == "" and proc.stderr == ""


def test_reports_status_and_never_blocks(tmp_path: Path) -> None:
    fx.write_stage(tmp_path, "P3")                       # orphaned CNT, then register something to create the ledger
    fx.build(tmp_path, "P0", register=True)
    proc = run(tmp_path)
    assert proc.returncode == 0
    assert "current=P1" in proc.stdout and "--plan" in proc.stdout
    assert any("orphaned" in line for line in proc.stdout.splitlines())


def test_finds_project_from_a_subdirectory(tmp_path: Path) -> None:
    fx.build(tmp_path, "P1", register=True)
    proc = run(tmp_path / "01_story")
    assert "current=QA1" in proc.stdout


def test_adapter_is_a_pure_caller() -> None:
    src = (ROOT / "scripts/stage_hook.py").read_text(encoding="utf-8")
    for forbidden in ("PRE_STAGES", "VERDICT_LINE", "qar_report", "PREFIX_STAGE", "evaluate("):
        assert forbidden not in src
    assert "stage_bridge.py" in src and "--strict" in src
