"""Regression gate: production and postproduction strict typecheck stay at zero errors."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _errors(project: str) -> int:
    result = subprocess.run(
        ["basedpyright", "production" if project == "video-production-skills" else "postproduction"],
        cwd=ROOT / project,
        capture_output=True,
        text=True,
        timeout=120,
    )
    match = re.search(r"^(\d+) errors?,", result.stdout + result.stderr, re.MULTILINE)
    assert match, result.stdout + result.stderr
    return int(match.group(1))


def test_production_basedpyright_has_zero_errors():
    assert _errors("video-production-skills") == 0


def test_postproduction_basedpyright_has_zero_errors():
    assert _errors("video-postproduction-skills") == 0
