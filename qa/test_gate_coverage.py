"""Every tracked test directory must belong to a declared gate (or be excluded with a reason)."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "qa"))

from gate_config import Gate, load_excluded, load_gates, tracked_test_dirs, uncovered  # noqa: E402


def _git_repo(tmp: Path, files: list[str]) -> None:
    subprocess.run(["git", "init", "-q"], cwd=tmp, check=True)
    for name in files:
        path = tmp / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=tmp, check=True)


def _gate(covers: list[str]) -> Gate:
    return Gate(name="g", tier="quick", cwd=".", cmd=("true",), covers=tuple(covers))


def test_tracked_test_dirs_and_uncovered(tmp_path: Path) -> None:
    _git_repo(tmp_path, ["a/tests/test_x.py", "b/tests/sub/test_y.py", "c/z_test.py", "d/qa.test.mjs", "e/readme.md", "top_test.py"])
    dirs = tracked_test_dirs(tmp_path)
    assert dirs == {"a/tests", "b/tests/sub", "c", "d", "."}
    assert uncovered(tmp_path, (_gate(["a/tests", "b/tests"]),), {"c": "reason"}) == [".", "b/tests/sub", "d"]
    assert uncovered(tmp_path, (_gate(["a/tests", "b/tests/**"]),), {"c": "reason"}) == [".", "d"]


def test_a_parent_directory_gate_does_not_cover_a_nested_test_directory(tmp_path: Path) -> None:
    _git_repo(tmp_path, ["assets/test_a.py", "assets/tests/test_b.py"])
    assert uncovered(tmp_path, (_gate(["assets"]),), {}) == ["assets/tests"]


def test_excluded_requires_a_reason(tmp_path: Path) -> None:
    path = tmp_path / "g.toml"
    path.write_text('[[excluded]]\npath = "x"\nreason = " "\n', encoding="utf-8")
    with pytest.raises(ValueError):
        load_excluded(path)


def test_every_tracked_test_directory_is_covered() -> None:
    assert uncovered(ROOT, load_gates(), load_excluded()) == []


def test_gate_definitions_are_consistent() -> None:
    gates = load_gates()
    assert len({g.name for g in gates}) == len(gates)
    for gate in gates:
        assert (ROOT / gate.cwd).is_dir(), gate.name
        assert gate.tier in ("quick", "full"), gate.name
        for covered in gate.covers:
            assert (ROOT / covered).exists(), (gate.name, covered)
