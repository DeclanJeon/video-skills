#!/usr/bin/env python3
"""Estimated-credit notice, user approval record and spend report (DES-36 §8.3).

  report   write credit-estimate-v1.json (shown to the user before paid generation)
  approve  record the user's verbatim approval as a ledger RUL bound to the report hash
  check    exit 0 only when the approval matches the current report (used by production reserve)
  actual   print real spending next to the estimate (never blocks)

No caps or expiry exist. This script never calls a provider and never spends credits.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "video-preproduction-skills" / "scripts"))

from cp2 import credit_gate  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("report", "approve", "check", "actual"):
        p = sub.add_parser(name)
        p.add_argument("--project", type=Path, required=True)
        p.add_argument("--gate", choices=credit_gate.GATES, default="AP-VID")
    rep = sub.choices["report"]
    rep.add_argument("--model")
    rep.add_argument("--credits-per-clip", type=float)
    rep.add_argument("--price-source")
    rep.add_argument("--unit")
    rep.add_argument("--balance", type=float)
    rep.add_argument("--balance-source")
    rep.add_argument("--free-path", help="record that this gate uses a free path (no approval needed), with the reason")
    rep.add_argument("--resolution", help="target resolution (e.g. 480p/720p/1080p) for pricing resolution_multiplier")
    rep.add_argument("--budget-cap", type=float, help="optional hard cap on total recorded spend for this approval")
    rep.add_argument("--max-retries-per-cut", type=int, help="optional cap on paid attempts per GEN")
    sub.choices["approve"].add_argument("--statement", required=True, help="the user's approval, verbatim")
    sub.choices["actual"].add_argument("--spent", type=float, required=True)
    args = parser.parse_args(argv)
    try:
        if args.cmd == "report":
            report = credit_gate.build_report(args.project, gate=args.gate, model=args.model, credits_per_clip=args.credits_per_clip,
                                              price_source=args.price_source, unit=args.unit, balance=args.balance,
                                              balance_source=args.balance_source, free_path=args.free_path,
                                              budget_cap=args.budget_cap, max_paid_retries_per_cut=args.max_retries_per_cut,
                                              resolution=args.resolution)
            path = credit_gate.write_report(args.project, report)
            print(json.dumps({"report": report, "path": path.name}, ensure_ascii=False, indent=2))
            return 0
        if args.cmd == "approve":
            print(json.dumps(credit_gate.approve(args.project, args.statement, gate=args.gate), ensure_ascii=False))
            return 0
        if args.cmd == "actual":
            print(json.dumps(credit_gate.actual(args.project, args.spent, gate=args.gate), ensure_ascii=False))
            return 0
        result = credit_gate.check(args.project, gate=args.gate)
        print(json.dumps(result, ensure_ascii=False))
        return 0 if result["ok"] else 2
    except (OSError, ValueError) as error:
        print(json.dumps({"ok": False, "error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
