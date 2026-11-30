"""DES-17 serial lint behaviour.

Each fixture reproduces one 2026-11-30 failure mode:
- bad-hook: episode opens on scenery (no hook_type)
- bad-cliff: episode ends on a conclusion (no new_info / open_question)
- bad-stasis: world state identical at start and end, caption leaks schedule
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "serial_lint.py"
FIXTURES = ROOT / "evals" / "serial" / "fixtures"


def run(project: Path) -> tuple[int, dict]:
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--project", str(project), "--json"],
        capture_output=True, text=True, check=False,
    )
    return proc.returncode, json.loads(proc.stdout or "{}")


def codes(payload: dict) -> set[str]:
    return {item["code"] for item in payload.get("findings", [])}


def test_good_episode_passes():
    code, payload = run(FIXTURES / "good")
    assert code == 0, payload
    assert payload["ok"] is True


def test_missing_hook_fails():
    code, payload = run(FIXTURES / "bad-hook")
    assert code == 1
    assert "EP01" in codes(payload)


def test_missing_cliffhanger_fails():
    code, payload = run(FIXTURES / "bad-cliff")
    assert code == 1
    assert "EP02" in codes(payload)


def test_stasis_and_caption_leak_fail():
    code, payload = run(FIXTURES / "bad-stasis")
    assert code == 1
    found = codes(payload)
    assert "EP03" in found
    assert "EP05" in found


def test_missing_board_returns_error():
    code, payload = run(FIXTURES / "does-not-exist")
    assert code == 2
    assert payload["findings"][0]["code"] == "EP01"
