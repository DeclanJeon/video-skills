#!/usr/bin/env python3
"""Run the declared quality gates (qa/gates.toml) and print one result table.

  python3 qa/run_gates.py --quick          fast gates (a few minutes)
  python3 qa/run_gates.py --full           every gate (post pytest alone is ~25-45 min)
  python3 qa/run_gates.py --full --only post-pytest caption-pytest
  python3 qa/run_gates.py --list
  python3 qa/run_gates.py --full --serial  one process per gate (debugging); --jobs N overrides the shard count

Sharded gates (post-pytest) run N pytest processes over file shards with a dedicated TMPDIR (default ~/.cache/video-skills-gates,
override with VIDEO_SKILLS_GATE_TMP) and fail if the merged test count differs from `--collect-only`. The merged JUnit is kept at
qa/.gate-logs/<name>.junit.xml for the acceptance snapshot procedure.

All gates run even after a failure; exit code is 1 if any failed. Logs go to qa/.gate-logs/<name>.log.
Gates never rewrite tracked files.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gate_config import DEFAULT, ROOT, Gate, load_gates  # noqa: E402
import parallel_pytest  # noqa: E402

DEFAULT_GATE_TMP = Path.home() / ".cache" / "video-skills-gates"


@dataclass(frozen=True, slots=True)
class GateResult:
    name: str
    ok: bool
    seconds: float
    log_path: Path
    summary: str


def run_gate_parallel(gate: Gate, root: Path, log_dir: Path, jobs: int) -> GateResult:
    started = time.monotonic()
    cwd = root / gate.cwd
    files = sorted(str(p.relative_to(cwd)) for p in cwd.glob(gate.shard_glob))
    weights, default = parallel_pytest.load_weights(root / gate.weights) if gate.weights else ({}, 4.0)
    tmp_root = Path(os.environ.get("VIDEO_SKILLS_GATE_TMP", DEFAULT_GATE_TMP))
    res = parallel_pytest.run_parallel(cwd, files, gate.cmd, jobs, weights, default, tmp_root, log_dir, gate.name, collect_all=True)
    log = log_dir / f"{gate.name}.log"
    log.write_text(res.summary + "\n", encoding="utf-8")
    return GateResult(gate.name, res.ok, time.monotonic() - started, log, res.summary[:120])


def run_gate(gate: Gate, root: Path, log_dir: Path, jobs: int | None = None) -> GateResult:
    log_dir.mkdir(parents=True, exist_ok=True)
    shards = gate.parallel if jobs is None else jobs
    if shards > 1 and gate.shard_glob:
        return run_gate_parallel(gate, root, log_dir, shards)
    log = log_dir / f"{gate.name}.log"
    started = time.monotonic()
    try:
        done = subprocess.run(gate.cmd, cwd=root / gate.cwd, capture_output=True, text=True, check=False)
        text, ok = done.stdout + done.stderr, done.returncode == 0
    except OSError as exc:
        text, ok = f"could not run {gate.cmd[0]}: {exc}", False
    log.write_text(text, encoding="utf-8")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return GateResult(gate.name, ok, time.monotonic() - started, log, (lines[-1] if lines else "")[:120])


def select(gates: tuple[Gate, ...], tier: str, only: list[str] | None, without: list[str] | None = None) -> list[Gate]:
    chosen = [g for g in gates if tier == "full" or g.tier == "quick"]
    if only:
        known = {g.name for g in gates}
        unknown = sorted(set(only) - known)
        if unknown:
            raise SystemExit(f"unknown gate(s): {', '.join(unknown)} (known: {', '.join(sorted(known))})")
        chosen = [g for g in gates if g.name in only]
    if without:
        known = {g.name for g in gates}
        unknown = sorted(set(without) - known)
        if unknown:
            raise SystemExit(f"unknown gate(s): {', '.join(unknown)} (known: {', '.join(sorted(known))})")
        chosen = [g for g in chosen if g.name not in without]
    return chosen


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or " ").splitlines()[0])
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--quick", action="store_true")
    mode.add_argument("--full", action="store_true")
    mode.add_argument("--list", action="store_true")
    ap.add_argument("--only", nargs="+")
    ap.add_argument("--without", nargs="+", help="exclude named gates (e.g. ones needing private tools absent on CI)")
    ap.add_argument("--serial", action="store_true", help="run every gate as a single process (no sharding)")
    ap.add_argument("--jobs", type=int, help="override the shard count of sharded gates")
    ap.add_argument("--config", type=Path, default=DEFAULT)
    ap.add_argument("--root", type=Path, default=ROOT)
    ap.add_argument("--log-dir", type=Path, default=ROOT / "qa" / ".gate-logs")
    args = ap.parse_args(argv)
    gates = load_gates(args.config)
    if args.list:
        for g in gates:
            print(f"{g.name:22} {g.tier:6} {g.cwd}")
        return 0
    jobs = 1 if args.serial else args.jobs
    results = [run_gate(g, args.root, args.log_dir, jobs) for g in select(gates, "full" if args.full else "quick", args.only, args.without)]
    width = max((len(r.name) for r in results), default=4)
    for r in results:
        print(f"{'PASS' if r.ok else 'FAIL'}  {r.name:{width}}  {r.seconds:7.1f}s  {r.summary}")
    failed = [r.name for r in results if not r.ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} gates passed" + (f"; failed: {', '.join(failed)} (logs: {args.log_dir})" if failed else ""))

    skip_notes = []
    for r in results:
        texts = []
        try:
            texts.append(r.log_path.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            pass
        junit = args.log_dir / f"{r.name}.junit.xml"
        if junit.is_file():
            try:
                texts.append(junit.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                pass
        skipped = sum(int(m) for text in texts for m in re.findall(r"(\d+) skipped", text))
        skipped += sum(int(m) for text in texts for m in re.findall(r'skipped="(\d+)"', text))
        if skipped:
            skip_notes.append(f"{r.name}: {skipped}")
    if skip_notes:
        print("environment-dependent skips (these tests measured nothing in this run): " + "; ".join(skip_notes))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
