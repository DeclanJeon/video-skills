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
    for name in ("report", "approve", "approve-bundle", "check", "actual", "badges", "bundle", "cache-price"):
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
    rep.add_argument("--line-items-json", help="JSON list of {stage,model,unit,unit_price,qty,known} for mixed models / draft-final ladder")
    rep.add_argument("--provider", help="balance provider pool name (balance comparison scope)")
    rep.add_argument("--max-active", type=int, help="parallel generation slots for the time-estimate band (round 18; never an approval condition)")
    rep.add_argument("--time-history-json", help="JSON list of attempt records for time estimation; default: project ledger production.attempts")
    sub.choices["cache-price"].add_argument("--model", required=True)
    sub.choices["cache-price"].add_argument("--unit-price", type=float, required=True)
    sub.choices["cache-price"].add_argument("--unit", default="credits")
    sub.choices["approve"].add_argument("--statement", required=True, help="the user's approval, verbatim")
    sub.choices["approve"].add_argument("--acknowledged-unknown", choices=credit_gate.UNKNOWN_CHOICES,
                                        help="unknown-price choice: trial_first (recommended) or full_proceed")
    sub.choices["approve-bundle"].add_argument("--statement", required=True, help="the user's bundled approval, verbatim")
    sub.choices["approve-bundle"].add_argument("--gates", nargs="*", choices=credit_gate.GATES,
                                               help="optional subset of gates to bundle-approve (default: all present)")
    sub.choices["approve-bundle"].add_argument("--acknowledged-unknown", choices=credit_gate.UNKNOWN_CHOICES,
                                               help="unknown-price choice: trial_first (recommended) or full_proceed")
    sub.choices["actual"].add_argument("--spent", type=float, required=True)
    args = parser.parse_args(argv)
    try:
        if args.cmd == "report":
            report = credit_gate.build_report(args.project, gate=args.gate, model=args.model, credits_per_clip=args.credits_per_clip,
                                              price_source=args.price_source, unit=args.unit, balance=args.balance,
                                              balance_source=args.balance_source, free_path=args.free_path,
                                              budget_cap=args.budget_cap, max_paid_retries_per_cut=args.max_retries_per_cut,
                                              resolution=args.resolution,
                                              line_items=json.loads(args.line_items_json) if args.line_items_json else None,
                                              provider=args.provider, max_active=args.max_active,
                                              time_history=json.loads(Path(args.time_history_json).read_text(encoding="utf-8")) if args.time_history_json else None)
            path = credit_gate.write_report(args.project, report)
            print(json.dumps({"report": report, "path": path.name}, ensure_ascii=False, indent=2))
            return 0
        if args.cmd == "approve":
            print(json.dumps(credit_gate.approve(args.project, args.statement, gate=args.gate, acknowledged_unknown=args.acknowledged_unknown), ensure_ascii=False))
            return 0
        if args.cmd == "approve-bundle":
            print(json.dumps(credit_gate.approve_bundle(args.project, args.statement, gates=args.gates, acknowledged_unknown=args.acknowledged_unknown), ensure_ascii=False, indent=2))
            return 0
        if args.cmd == "actual":
            print(json.dumps(credit_gate.actual(args.project, args.spent, gate=args.gate), ensure_ascii=False))
            return 0
        if args.cmd == "badges":
            print(json.dumps(credit_gate.gate_badges(args.project), ensure_ascii=False, indent=2))
            return 0
        if args.cmd == "bundle":
            print(json.dumps(credit_gate.build_bundle_summary(args.project), ensure_ascii=False, indent=2))
            return 0
        if args.cmd == "cache-price":
            print(json.dumps(credit_gate.record_observed_price(args.project, model=args.model, unit_price=args.unit_price, unit=args.unit), ensure_ascii=False))
            return 0
        result = credit_gate.check(args.project, gate=args.gate)
        print(json.dumps(result, ensure_ascii=False))
        return 0 if result["ok"] else 2
    except (OSError, ValueError) as error:
        print(json.dumps({"ok": False, "error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
