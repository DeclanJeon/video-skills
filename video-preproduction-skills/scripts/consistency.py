#!/usr/bin/env python3
"""DES-96 consistency loop: synopsis → plot → script → assets → board → panels → sheets.

  consistency.py init|check|next|packet|record|accept --project ROOT
Exit: 0 closed (100% of required items) · 1 open items / rejected submission · 2 input error · 3 ask the user.
Scopes are cumulative: story ⊂ board ⊂ images (default images).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import consistency_gate as gate  # noqa: E402
from consistency_obligations import SCOPES  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("init", "check", "next", "packet", "record", "accept"))
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--scope", choices=SCOPES, default="images")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--limit", type=int, default=40, help="items per review packet")
    parser.add_argument("--all", action="store_true", help="packet: include downstream layers too")
    parser.add_argument("--packet")
    parser.add_argument("--verdicts", type=Path)
    parser.add_argument("--oid")
    parser.add_argument("--quote")
    args = parser.parse_args(argv)
    root = args.project.resolve()
    if not root.is_dir():
        print(f"not a project folder: {args.project}", file=sys.stderr)
        return 2
    try:
        if args.command == "init":
            print(gate.init(root))
            return 0
        if args.command == "packet":
            packet = gate.make_packet(root, args.scope, limit=args.limit, every_layer=args.all)
            if not packet["packet_id"]:
                print(json.dumps(packet, ensure_ascii=False))
                return 0 if packet["next"]["action"] == "done" else 1
            print(f"{gate.home(root) / 'packets' / (packet['packet_id'] + '.json')} ({len(packet['items'])} items)")
            return 0
        if args.command == "record":
            if not (args.packet and args.verdicts):
                parser.error("record needs --packet and --verdicts")
            state = gate.record(root, args.packet, json.loads(args.verdicts.read_text(encoding="utf-8")))
        elif args.command == "accept":
            if not (args.oid and args.quote):
                parser.error("accept needs --oid and --quote")
            state = gate.accept(root, args.oid, args.quote, args.scope)
        else:
            state = gate.status(root, args.scope)
            if args.command == "check":
                gate.write_report(root, state)
    except gate.Rejected as error:
        print(f"REJECTED: {error}", file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError) as error:
        print(f"input error: {error}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(state["next"] if args.command == "next" else state, ensure_ascii=False, indent=1))
    else:
        layers = " · ".join(f"{k} {v['score']}%" for k, v in state["layers"].items())
        print(f"consistency {state['scope']}: {state['score']}% ({state['passed']}/{state['total']}), open {len(state['open'])}")
        print(layers)
        upcoming = state["next"]
        print(f"next: {upcoming['action']} {upcoming.get('layer', '')} " + ", ".join(upcoming["items"][:8])
              + (f" (+{len(upcoming['items']) - 8})" if len(upcoming["items"]) > 8 else ""))
    return 3 if state["escalated"] else 1 if state["open"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
