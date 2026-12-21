#!/usr/bin/env python3
"""Classify one Jev-shaped decision payload through the configured fallback chain."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import decision_backends


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("payload_json", nargs="?", help="decision payload as a JSON string")
    parser.add_argument("--payload-file", help="path to a UTF-8 JSON decision payload")
    parser.add_argument("--timeout-s", type=float, default=12.0, help="provider timeout in seconds")
    parser.add_argument("--gemini-model", help="override Gemini Decisions model id")
    parser.add_argument("--openrouter-model", help="override OpenRouter Jev model id")
    return parser


def _load_payload(args: argparse.Namespace) -> dict[str, Any]:
    if bool(args.payload_file) == bool(args.payload_json):
        raise ValueError("provide exactly one of --payload-file or positional payload_json")
    if args.payload_file:
        text = Path(args.payload_file).read_text(encoding="utf-8")
    else:
        text = args.payload_json
    payload = json.loads(text)
    if not isinstance(payload, dict):
        raise ValueError("payload root must be a JSON object")
    return payload


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        payload = _load_payload(args)
        result = decision_backends.classify_with_fallback(
            payload,
            timeout_s=args.timeout_s,
            openrouter_model=args.openrouter_model,
            gemini_model=args.gemini_model,
        )
    except (OSError, json.JSONDecodeError, ValueError) as error:
        print(f"invalid payload: {error}", file=sys.stderr)
        return 2

    print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
