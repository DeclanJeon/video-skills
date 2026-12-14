#!/usr/bin/env python3
"""Overall progress of the DES-61/DES-62 work orders, computed from the plans' checkboxes (single source of truth).

`- [x]` done, `- [ ]` open. An open task whose line carries the warning sign (⚠) needs an approval/external input and
is reported as `blocked`, never as done. Percentages are task counts, not effort estimates.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLANS = ("docs/superpowers/plans/2026-12-14-direction-realization-loop-phases.md",
         "docs/superpowers/plans/2026-12-14-shortform-gaps-phases.md")
HEAD = re.compile(r"^#{2,3} ((?:D|E)\d+(?:[A-D])?|최종 인수)\b")
TASK = re.compile(r"^- \[( |x)\] ((?:D|E|ACC)\d*-?\d+[A-Za-z]?)\b")


def parse(paths=PLANS, root: Path = ROOT) -> dict:
    phases: dict[str, dict] = {}
    for rel in paths:
        phase = None
        for line in (root / rel).read_text(encoding="utf-8").splitlines():
            m = HEAD.match(line)
            if m:
                phase = m.group(1).replace("최종 인수", "ACC")
            t = TASK.match(line)
            if t and phase:
                d = phases.setdefault(phase, {"tasks": 0, "done": 0, "blocked": 0, "open": []})
                d["tasks"] += 1
                if t.group(1) == "x":
                    d["done"] += 1
                else:
                    d["open"].append(t.group(2))
                    if "⚠" in line:
                        d["blocked"] += 1
    return phases


def summary(phases: dict) -> dict:
    n = sum(p["tasks"] for p in phases.values())
    done = sum(p["done"] for p in phases.values())
    blocked = sum(p["blocked"] for p in phases.values())
    return {"tasks": n, "done": done, "blocked": blocked, "open_unblocked": n - done - blocked,
            "percent": round(100 * done / n, 1) if n else 0.0,
            "percent_of_unblocked": round(100 * done / (n - blocked), 1) if n - blocked else 0.0}


def mark(ids: list[str], paths=PLANS, root: Path = ROOT, allow_blocked: bool = False) -> list[str]:
    """Tick tasks by id. A task carrying the blocked sign (⚠) is refused unless `allow_blocked` (needs approval evidence)."""
    done: list[str] = []
    pending = set(ids)
    for rel in paths:
        p = root / rel
        out = []
        for line in p.read_text(encoding="utf-8").splitlines():
            t = TASK.match(line)
            if t and t.group(2) in pending and t.group(1) == " ":
                if "⚠" in line and not allow_blocked:
                    raise ValueError(f"{t.group(2)} is blocked (⚠): pass allow_blocked only with approval/external evidence")
                line = line.replace("- [ ]", "- [x]", 1)
                done.append(t.group(2))
                pending.discard(t.group(2))
            out.append(line)
        p.write_text("\n".join(out) + "\n", encoding="utf-8")
    if pending:
        raise KeyError(f"unknown or already done task ids: {sorted(pending)}")
    return done


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--mark", nargs="+", metavar="ID", help="tick tasks (refuses ⚠ tasks)")
    ap.add_argument("--allow-blocked", action="store_true", help="tick ⚠ tasks too (only with approval/external evidence)")
    a = ap.parse_args(argv)
    if a.mark:
        print("marked:", ", ".join(mark(a.mark, allow_blocked=a.allow_blocked)))
    ph = parse()
    s = summary(ph)
    if a.json:
        print(json.dumps({"summary": s, "phases": ph}, ensure_ascii=False, indent=1))
        return 0
    for k, v in ph.items():
        bar = "#" * round(20 * v["done"] / v["tasks"]) if v["tasks"] else ""
        print(f"{k:5s} {v['done']:3d}/{v['tasks']:<3d} {bar:<20s} blocked={v['blocked']}")
    print(f"TOTAL {s['done']}/{s['tasks']} = {s['percent']}%  | blocked(⚠)={s['blocked']}  | excl. blocked: {s['percent_of_unblocked']}%")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
