#!/usr/bin/env python3
"""Direction observers (DES-61 D4): measure a take and write take-observations-v1.json. Read-only: the take is never modified.

Failure contract: an observer that raises, lacks a tool or cannot see its subject yields `unmeasured` (with a reason) for every metric it owns.
A value is never written for a failure, and no observer claims the take is good; the numbers are inputs to direction_compare (D5) and a person's review.
"""
from __future__ import annotations

import argparse
import importlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
SCHEMA = "take-observations-v1"
OBSERVERS = ("light", "color", "sound", "roomtone", "expression", "crowd")


def _module(name: str):
    return importlib.import_module(f"observers.{name}")


def observe(video: Path, names: tuple[str, ...] | list[str] | None = None, ctx: dict | None = None) -> dict:
    ctx = ctx or {}
    names = list(names or OBSERVERS)
    unknown = [n for n in names if n not in OBSERVERS]
    if unknown:
        raise ValueError(f"unknown observer(s) {unknown}; known: {list(OBSERVERS)}")
    result: dict = {"schema": SCHEMA, "video": video.name, "observers": {}}
    for name in names:
        mod = _module(name)
        if not Path(video).is_file():
            obs = [{"metric": m, "value": None, "status": "unmeasured", "reason": f"file not found: {video.name}"} for m in mod.METRICS]
        else:
            try:
                obs = mod.run(Path(video), ctx)
            except Exception as exc:  # noqa: BLE001 - the contract: a failure is an unmeasured metric, not a crash
                obs = [{"metric": m, "value": None, "status": "unmeasured", "reason": f"{type(exc).__name__}: {exc}"} for m in mod.METRICS]
        result["observers"][name] = obs
    return result


def flatten(result: dict) -> dict[str, dict]:
    """metric -> first observation (a per-boundary metric such as roomtone_distance keeps its first value only)."""
    out: dict[str, dict] = {}
    for obs in result["observers"].values():
        for o in obs:
            out.setdefault(o["metric"], o)
    return out


def unmeasured_metrics(result: dict) -> list[str]:
    return sorted({o["metric"] for obs in result["observers"].values() for o in obs if o.get("status") == "unmeasured"})


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--video", type=Path, required=True)
    ap.add_argument("--observers", nargs="*", choices=OBSERVERS)
    ap.add_argument("--cuts", help="comma separated cut boundary seconds (room-tone distance)")
    ap.add_argument("--dx", type=Path)
    ap.add_argument("--mx", type=Path)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    ctx = {"cut_times": [float(x) for x in a.cuts.split(",")] if a.cuts else None, "dx": a.dx, "mx": a.mx}
    res = observe(a.video, a.observers, ctx)
    text = json.dumps(res, ensure_ascii=False, indent=1, default=str)
    if a.out:
        a.out.write_text(text, encoding="utf-8")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
