"""Run one pytest command as several file shards in parallel processes (no plugin install), then verify nothing was lost.

Why: the postproduction suite is dominated by real native renders in module-scoped fixtures; whole files are independent, so file
shards run safely side by side (measured 2.7x with 4 shards, 545/545 passed). Constraints learned in that experiment:
  * /tmp is a small tmpfs shared with other sessions -> shards get a dedicated TMPDIR on disk, removed afterwards;
  * a shard split must not lose tests -> the merged JUnit count must equal `pytest --collect-only` over the same files;
  * JUnit from shards is merged into one file (duplicates rejected) so the acceptance snapshot procedure can consume it.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class ParallelResult:
    ok: bool
    summary: str
    junit_path: Path


def load_weights(path: Path) -> tuple[dict[str, float], float]:
    if not path.is_file():
        return {}, 4.0
    data = json.loads(path.read_text(encoding="utf-8"))
    return {k: float(v) for k, v in data.get("files", {}).items()}, float(data.get("default", 4.0))


def partition(files: Sequence[str], weights: dict[str, float], default: float, k: int) -> list[list[str]]:
    """Longest-processing-time-first assignment. Deterministic; never returns an empty shard."""
    k = max(1, min(k, len(files)))
    shards: list[list[str]] = [[] for _ in range(k)]
    loads = [0.0] * k
    for f in sorted(files, key=lambda f: (-weights.get(f, default), f)):
        i = loads.index(min(loads))
        shards[i].append(f)
        loads[i] += weights.get(f, default)
    return [sorted(s) for s in shards if s]


def merge_junit(paths: Sequence[Path], out: Path) -> None:
    root = ET.Element("testsuites")
    seen: set[tuple[str, str]] = set()
    for path in paths:
        for suite in ET.fromstring(path.read_bytes()).iter("testsuite"):
            for case in suite.iter("testcase"):
                key = (case.get("classname", ""), case.get("name", ""))
                if key in seen:
                    raise ValueError(f"duplicate testcase across shards: {key}")
                seen.add(key)
            root.append(suite)
    out.write_bytes(ET.tostring(root))


def count_collected(cwd: Path, cmd: Sequence[str], files: Sequence[str], env: dict[str, str]) -> int:
    done = subprocess.run([*cmd, "--collect-only", "-q", *files], cwd=cwd, env=env, capture_output=True, text=True, check=False)
    total = 0
    for line in done.stdout.splitlines():
        per_file = re.fullmatch(r"(\S+\.py): (\d+)", line.strip())     # -qq format: "tests/test_a.py: 12"
        if per_file:
            total += int(per_file.group(2))
        elif "::" in line:                                              # -q format: one node id per line
            total += 1
    return total


def _counts(junit: Path) -> tuple[int, int]:
    cases = list(ET.fromstring(junit.read_bytes()).iter("testcase"))
    bad = sum(1 for c in cases if c.find("failure") is not None or c.find("error") is not None)
    return len(cases), bad


def run_parallel(cwd: Path, files: Sequence[str], cmd: Sequence[str], k: int, weights: dict[str, float], default: float,
                 tmp_root: Path, log_dir: Path, name: str, *, extra_env: dict[str, str] | None = None,
                 collect_all: bool = False, _collect_override: Callable[[], int] | None = None) -> ParallelResult:
    """collect_all: take the expected count from the project's default collection (testpaths) instead of only the sharded files,
    so a test file outside the shard glob is reported as lost rather than silently skipped."""
    log_dir.mkdir(parents=True, exist_ok=True)
    tmp_root.mkdir(parents=True, exist_ok=True)
    shards = partition(files, weights, default, k)
    work = Path(tempfile.mkdtemp(prefix="gate-", dir=tmp_root))
    env = {**os.environ, **(extra_env or {}), "TMPDIR": str(work)}
    try:
        def run(i: int) -> tuple[int, Path]:
            junit = work / f"shard{i}.xml"
            done = subprocess.run([*cmd, *shards[i], f"--junitxml={junit}"], cwd=cwd, env=env, capture_output=True, text=True, check=False)
            (log_dir / f"{name}.shard{i}.log").write_text(done.stdout + done.stderr, encoding="utf-8")
            return done.returncode, junit

        with ThreadPoolExecutor(max_workers=len(shards)) as pool:
            outcomes = list(pool.map(run, range(len(shards))))
        junits = [j for _, j in outcomes if j.is_file()]
        merged = log_dir / f"{name}.junit.xml"
        if junits:
            merge_junit(junits, merged)
        total, failed = _counts(merged) if junits else (0, 0)
        expected = _collect_override() if _collect_override else count_collected(cwd, cmd, () if collect_all else files, env)
        notes = []
        if any(rc != 0 for rc, _ in outcomes) or failed:
            notes.append(f"{failed} FAILED/ERROR in shards {[i for i, (rc, _) in enumerate(outcomes) if rc != 0]}")
        if total != expected:
            notes.append(f"ran {total} tests but collected {expected} (tests lost or shard crashed)")
        passed = total - failed
        summary = f"{passed} passed in {len(shards)} shards" + ("" if not notes else "; " + "; ".join(notes))
        if notes and total != expected:
            summary = f"collected {expected}, ran {total}; " + summary
        return ParallelResult(not notes, summary, merged)
    finally:
        shutil.rmtree(work, ignore_errors=True)
