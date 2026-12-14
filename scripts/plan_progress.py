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


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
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
