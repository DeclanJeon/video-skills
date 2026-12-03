"""Declarative gate list (qa/gates.toml) and the test-directory coverage rule used by qa/run_gates.py."""
from __future__ import annotations

import re
import subprocess
import tomllib
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / "qa" / "gates.toml"
TEST_FILE = re.compile(r"(^|/)(test_[^/]*\.py|[^/]*_test\.py|[^/]*\.test\.mjs)$")


@dataclass(frozen=True, slots=True)
class Gate:
    name: str
    tier: str            # quick | full
    cwd: str             # relative to the repo root
    cmd: tuple[str, ...]
    covers: tuple[str, ...]
    parallel: int = 1        # >1: run `cmd` as that many file shards (needs shard_glob); see qa/parallel_pytest.py
    shard_glob: str = ""     # files (relative to cwd) to shard, e.g. "tests/test_*.py"
    weights: str = ""        # repo-relative JSON of per-file seconds used to balance shards


def load_gates(path: Path = DEFAULT) -> tuple[Gate, ...]:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    return tuple(Gate(g["name"], g["tier"], g["cwd"], tuple(g["cmd"]), tuple(g.get("covers", ())),
                      int(g.get("parallel", 1)), g.get("shard_glob", ""), g.get("weights", "")) for g in data.get("gate", ()))


def load_excluded(path: Path = DEFAULT) -> dict[str, str]:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    out: dict[str, str] = {}
    for item in data.get("excluded", ()):
        if not str(item.get("reason", "")).strip():
            raise ValueError(f"excluded path {item.get('path')!r} needs a reason")
        out[item["path"]] = item["reason"]
    return out


def tracked_test_dirs(root: Path) -> set[str]:
    """Directories (repo-relative, '.' for the root) holding tracked test files."""
    out = subprocess.run(["git", "-c", "core.quotepath=off", "ls-files", "-z"], cwd=root, check=True, capture_output=True, text=True).stdout
    dirs: set[str] = set()
    for rel in (p for p in out.split("\0") if p and TEST_FILE.search(p)):
        parent = rel.rsplit("/", 1)[0] if "/" in rel else "."
        dirs.add(parent)
    return dirs


def _inside(directory: str, base: str) -> bool:
    """`base` covers exactly that directory; `base/**` also covers everything below it (explicit, never implicit)."""
    if base.endswith("/**"):
        stem = base[:-3]
        return directory == stem or directory.startswith(stem + "/")
    return directory == base


def uncovered(root: Path, gates: tuple[Gate, ...], excluded: dict[str, str]) -> list[str]:
    bases = [c for g in gates for c in g.covers] + list(excluded)
    return sorted(d for d in tracked_test_dirs(root) if not any(_inside(d, b) for b in bases))
