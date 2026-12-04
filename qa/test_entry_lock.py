"""DES-36 B4 entry lock (criterion 15) and single-judgement consistency (criterion 21)."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

import pytest

import pre_fixtures as fx
from cp2 import stage_gate
from cp2.ledger import Ledger, StageLockError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import project_pre_to_pro  # noqa: E402
import stage_bridge  # noqa: E402

pytestmark = pytest.mark.stage_lock


def test_direct_projection_is_blocked_when_preproduction_incomplete(tmp_path: Path) -> None:
    fx.build(tmp_path, "P6", register=True)                  # QAR-4 missing
    code, result = project_pre_to_pro.project_pre_to_pro(tmp_path)
    assert code == 2
    blocker = result["blockers"][0]
    assert blocker["code"] == "pre_incomplete" and blocker["current"] == "QA4"
    assert not (tmp_path / "production-input-v1.json").exists()


def test_projection_cli_blocks_with_json(tmp_path: Path) -> None:
    fx.build(tmp_path, "P1", register=True)
    proc = subprocess.run([sys.executable, str(ROOT / "scripts/project_pre_to_pro.py"), "--project", str(tmp_path), "--json"],
                          capture_output=True, text=True)
    assert proc.returncode == 2 and json.loads(proc.stdout)["blockers"][0]["code"] == "pre_incomplete"


def test_projection_gate_lets_complete_project_reach_the_existing_lints(tmp_path: Path) -> None:
    fx.build(tmp_path, "QA4", register=True)
    code, result = project_pre_to_pro.project_pre_to_pro(tmp_path)
    codes = {b.get("code") for b in result.get("blockers", [])}
    assert "pre_incomplete" not in codes                      # past the gate; later lints may still apply


def test_three_scripts_agree_on_the_same_project(tmp_path: Path) -> None:
    fx.build(tmp_path, "P1", register=True)
    fx.write_stage(tmp_path, "P2")                            # QAR-1 missing
    payload = stage_bridge.build_bridge_payload(project=tmp_path, stage="auto", goal="final", genre=None)
    assert payload["stage"] == "QA1" and payload["gate"]["current"] == "QA1"
    with pytest.raises(StageLockError) as err:
        Ledger.load(tmp_path).register("WLD", "02_bible/WLD.md", 1, [])
    assert err.value.blocker["blocked_by"] == payload["gate"]["current"]
    code, result = project_pre_to_pro.project_pre_to_pro(tmp_path)
    assert result["blockers"][0]["current"] == payload["gate"]["current"]
    assert stage_gate.evaluate(tmp_path)["current"] == "QA1"


def test_bridge_never_registers_without_the_bridge_having_run(tmp_path: Path) -> None:
    """Acceptance 16: a model that skips stage_bridge.py is still stopped by the ledger itself."""
    fx.build(tmp_path, "P1", register=True)
    fx.write_stage(tmp_path, "P2")
    fx.write_stage(tmp_path, "P3")
    for artifact, path in (("WLD", "02_bible/WLD.md"), ("CNT", "03_conti/CNT.md")):
        with pytest.raises(StageLockError):
            Ledger.load(tmp_path).register(artifact, path, 1, [])
    assert Ledger.load(tmp_path).status("CNT") == "missing"
