#!/usr/bin/env python3
"""Design-time carry lint (DES-95 carry contract, catalog G1).

The continuity-reviewer verifies, after generation, whether adjacent cuts
actually continue (motion phase, eyeline, props). This lint is the forward
counterpart: at board time, every chained cut boundary must NAME what survives
and moves across it — a moving body, a camera vector, a travelling light.
A sequence where nothing crosses any boundary is a slideshow with transitions,
no matter how correct each cut is (the onetake precedent behind CR-001).

Input: a JSON file with a ``links`` list — the same shape validate_sequence
consumes: ``{from_cut_id, to_cut_id, relation, carry?}``. Chaining relations
(``continuous_action``/``angle_change``/``reaction``/``spatial_move``) require
a non-empty ``carry`` string on the link. ``time_elision``/``cross_cut``/
``flashback``/``intentional_discontinuity`` are exempt — they are deliberate
breaks, not chains.

Advisory only: findings are warnings and the exit code is 0 even with
findings. Exit 2 means the input could not be examined at all — an
unexamined sequence is never a pass.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

CHAINING_RELATIONS = frozenset(("continuous_action", "angle_change", "reaction", "spatial_move"))


def lint(data: dict) -> list[dict]:
    findings: list[dict] = []
    links = data.get("links")
    if not isinstance(links, list):
        return findings
    for link in links:
        if not isinstance(link, dict):
            continue
        if link.get("relation") not in CHAINING_RELATIONS:
            continue
        carry = link.get("carry")
        if not isinstance(carry, str) or not carry.strip():
            key = f"{link.get('from_cut_id', '?')}->{link.get('to_cut_id', '?')}"
            findings.append(
                {
                    "code": "CRY-01",
                    "severity": "warning",
                    "target": key,
                    "message": (
                        f"chained boundary ({link['relation']}) names no carry — "
                        "what survives and moves across this cut? (DES-95)"
                    ),
                }
            )
    return findings


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="design-time carry lint (DES-95)")
    parser.add_argument("file", help="JSON file with a links list")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args(argv)

    try:
        data = json.loads(Path(args.file).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"cannot examine {args.file}: {exc}", file=sys.stderr)
        if args.json:
            print(json.dumps({"unexamined": True, "findings": []}, ensure_ascii=False))
        else:
            print("unexamined: input unreadable — this is never a pass", file=sys.stderr)
        return 2
    if not isinstance(data, dict):
        print("cannot examine: top level must be an object", file=sys.stderr)
        return 2
    if not isinstance(data.get("links"), list):
        print("cannot examine: no links list in input — an unexamined sequence is never a pass", file=sys.stderr)
        if args.json:
            print(json.dumps({"unexamined": True, "findings": []}, ensure_ascii=False))
        return 2

    findings = lint(data)
    if args.json:
        print(json.dumps({"unexamined": False, "findings": findings, "count": len(findings)}, ensure_ascii=False, indent=1))
    else:
        for f in findings:
            print(f"{f['severity']:7} {f['code']} {f['target']}: {f['message']}")
        if not findings:
            print("carry lint: ok — every chained boundary names its carry")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
