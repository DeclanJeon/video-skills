#!/usr/bin/env python3
"""Judge a package check script's JSON output: fail on a non-zero exit, `ok: false`, or non-empty `findings` / `issues`.

Usage: python3 qa/gate_checks.py check-skills|check-package|check-acceptance <package-dir>
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = {"check-skills": "check_skills.py", "check-package": "check_package.py", "check-acceptance": "check_acceptance.py"}


def judge(payload: object) -> list[str]:
    if not isinstance(payload, dict):
        return ["output is not a JSON object"]
    problems: list[str] = []
    if payload.get("ok") is False:
        problems.append("ok=false")
    for key in ("findings", "issues"):
        if payload.get(key):
            problems.append(f"{key}={payload[key]}")
    return problems


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 2 or args[0] not in SCRIPTS:
        print(__doc__, file=sys.stderr)
        return 2
    package = Path(args[1])
    package = package if package.is_absolute() else ROOT / package
    done = subprocess.run([sys.executable, f"scripts/{SCRIPTS[args[0]]}", "--json"], cwd=package, capture_output=True, text=True, check=False)
    try:
        problems = judge(json.loads(done.stdout))
    except json.JSONDecodeError:
        problems = [f"unparsable output (exit {done.returncode}): {done.stdout[-200:]}{done.stderr[-200:]}"]
    if done.returncode != 0 and not problems:
        problems.append(f"exit code {done.returncode}")
    print(f"{args[0]} {package.name}: " + ("OK" if not problems else "; ".join(problems)))
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
