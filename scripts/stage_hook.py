#!/usr/bin/env python3
"""Harness-neutral hook adapter (DES-36 B6).

Calls ``stage_bridge.py --project <ROOT> --strict --json`` and prints a short status for the agent.
It contains no stage judgement (that lives in cp2/stage_gate.py), is a no-op outside a project that has
a ledger.json, and never fails the agent's turn: it always exits 0. Blocking is the job of the
registration lock (ledger.py) and the entry lock (project_pre_to_pro.py), not of this adapter.

Wire it as a post-tool / end-of-turn hook in any harness that supports one, e.g.
  python3 <video-skills>/scripts/stage_hook.py
See references/harness-adapters.md.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def find_project(start: Path, limit: int = 6) -> Path | None:
    here = start.resolve()
    for _ in range(limit):
        if (here / "ledger.json").is_file():
            return here
        if here.parent == here:
            break
        here = here.parent
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, help="project root (default: nearest parent of cwd with ledger.json)")
    args = parser.parse_args(argv)
    project = args.project.resolve() if args.project else find_project(Path.cwd())
    if project is None or not (project / "ledger.json").is_file():
        return 0
    try:
        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts/stage_bridge.py"), "--project", str(project), "--strict", "--json"],
            capture_output=True, text=True, timeout=120, shell=False,
        )
        data = json.loads(proc.stdout) if proc.stdout.strip() else {}
    except (OSError, subprocess.TimeoutExpired, ValueError) as error:
        print(f"stage_hook: could not run stage_bridge ({error}); not blocking", file=sys.stderr)
        return 0
    gate = data.get("gate") or {}
    findings = data.get("strict_findings") or []
    print(f"stage_bridge: current={gate.get('current')} pre_complete={gate.get('pre_complete')} strict_findings={len(findings)}")
    for finding in findings:
        print(f"  - {finding}")
    if gate.get("current"):
        print(f"  next: python3 scripts/stage_bridge.py --project {project} --plan --json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
