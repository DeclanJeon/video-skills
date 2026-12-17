#!/usr/bin/env python3
"""Per-generation credit spend ledger CLI (DES-28 D5 / enhancement W1).

  record   append one attempt's real credit cost to credit-spend.jsonl
  summary  print credits_spent / credits_per_accepted_second / estimate deviation
  attempts print how many paid attempts one GEN already has (retry-cap input)

Never calls a provider and never spends credits.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "video-preproduction-skills" / "scripts"))

from cp2 import credit_spend  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    rec = sub.add_parser("record")
    rec.add_argument("--project", type=Path, required=True)
    rec.add_argument("--gen", required=True)
    rec.add_argument("--credits", type=float)
    rec.add_argument("--status", required=True, choices=credit_spend.STATUSES)
    rec.add_argument("--model")
    rec.add_argument("--mode")
    rec.add_argument("--duration-s", type=float)
    rec.add_argument("--resolution")
    rec.add_argument("--attempt", type=int)
    rec.add_argument("--accepted-s", type=float, default=0.0)
    rec.add_argument("--job-id")
    rec.add_argument("--note")
    rec.add_argument("--ladder", choices=["draft", "final"])
    rec.add_argument("--credits-source", choices=list(credit_spend.CREDITS_SOURCES), default="manual")
    rec.add_argument("--kind", choices=list(credit_spend.KINDS), default="spend")
    rec.add_argument("--idempotency-key")
    for name in ("summary", "attempts"):
        p = sub.add_parser(name)
        p.add_argument("--project", type=Path, required=True)
        if name == "attempts":
            p.add_argument("--gen", required=True)
    args = parser.parse_args(argv)
    try:
        if args.cmd == "record":
            row = credit_spend.record(
                args.project, gen=args.gen, credits=args.credits, status=args.status,
                model=args.model, mode=args.mode, duration_s=args.duration_s,
                resolution=args.resolution, attempt=args.attempt,
                accepted_s=args.accepted_s, job_id=args.job_id, note=args.note, ladder=args.ladder,
                credits_source=args.credits_source, kind=args.kind, idempotency_key=args.idempotency_key)
            print(json.dumps({"ok": True, "record": row}, ensure_ascii=False))
            return 0
        if args.cmd == "summary":
            print(json.dumps(credit_spend.summary(args.project), ensure_ascii=False, indent=2))
            return 0
        print(json.dumps({"ok": True, "gen": args.gen,
                          "attempts": credit_spend.attempts_for(args.project, args.gen)}, ensure_ascii=False))
        return 0
    except (OSError, ValueError) as error:
        print(json.dumps({"ok": False, "error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
