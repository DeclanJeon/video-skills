#!/usr/bin/env python3
"""Story pitch cards (DES-71): validate, show, record the user's choice, and summarise the confirmed story.

The agent writes 2-3 pitch cards (JSON, schema `story-pitches-v1`); this tool only validates, renders and records. Nothing here judges
quality or calls a network. A choice is `choice` (picked from the cards), `explicit` (the user wrote their own) or `delegated`
(the user said "알아서" and a default rule picked the card); `assumed` is never recorded.

  validate (--project ROOT | --file F) [--json]     PC01-PC05 findings, exit 1 on an error
  render   (--project ROOT | --file F) [--mode beginner|guided]
  select   (--project | --file) --card ID [--mix "A:first_3s,C:ending"] --source choice|delegated|explicit --raw TEXT [--rule N]
  persist  --file F --project ROOT [--force]        move the S0b file into 00_brief/ and fill direction-brief axis 4
  summary  --project ROOT [--json]                  the story card reported once the script is confirmed
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

SCHEMA = "story-pitches-v1"
ENDING_TYPES = ("up", "down", "ironic", "open")
SOURCES = ("choice", "delegated", "explicit")
MIX_FIELDS = ("first_3s", "emotion_flow", "ending", "key_scene", "message", "central_conflict", "logline")
CARD_TEXT_FIELDS = ("id", "title", "logline", "first_3s", "key_scene", "message", "central_conflict")


def pitches_path(project: Path) -> Path:
    return Path(project) / "00_brief" / "story-pitches.json"


def load_pitches(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read story pitches {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("story pitches must be a JSON object")
    return data


def _finding(code: str, target: str, message: str) -> dict[str, str]:
    return {"code": code, "severity": "error", "target": target, "message": message}


def _norm(text: str) -> str:
    return re.sub(r"[\W_]+", "", str(text or "").lower())


def validate(data: Any) -> list[dict[str, str]]:
    if not isinstance(data, dict) or data.get("schema") != SCHEMA or not isinstance(data.get("cards"), list):
        return [_finding("PC01", "schema", f"schema must be {SCHEMA} with a cards list")]
    out: list[dict[str, str]] = []
    cards = data["cards"]
    if not 2 <= len(cards) <= 3:
        out.append(_finding("PC02", "cards", f"{len(cards)} cards; show 2-3 so the user can compare"))
    seen: dict[str, str] = {}
    for i, c in enumerate(cards):
        if not isinstance(c, dict):
            out.append(_finding("PC04", f"cards[{i}]", "card must be an object"))
            continue
        cid = str(c.get("id") or f"cards[{i}]")
        for f in CARD_TEXT_FIELDS:
            if not str(c.get(f) or "").strip():
                out.append(_finding("PC04", cid, f"required field {f} is empty"))
        flow = c.get("emotion_flow")
        if not (isinstance(flow, list) and len([x for x in flow if str(x).strip()]) >= 2):
            out.append(_finding("PC04", cid, "emotion_flow needs at least 2 steps"))
        ending = c.get("ending") if isinstance(c.get("ending"), dict) else {}
        if ending.get("type") not in ENDING_TYPES:
            out.append(_finding("PC04", cid, f"ending.type must be one of {list(ENDING_TYPES)}"))
        if not str(ending.get("cost") or "").strip():
            out.append(_finding("PC04", cid, "ending.cost is empty"))
        key = _norm(c.get("central_conflict"))
        if key:
            if key in seen:
                out.append(_finding("PC03", cid, f"central_conflict repeats {seen[key]}; cards must differ in their central conflict"))
            else:
                seen[key] = cid
    sel = data.get("selection")
    if sel:
        out.extend(_validate_selection(data, sel))
    return out


def _validate_selection(data: dict, sel: Any) -> list[dict[str, str]]:
    ids = {str(c.get("id")) for c in data.get("cards", []) if isinstance(c, dict)}
    if not isinstance(sel, dict) or sel.get("card") not in ids:
        return [_finding("PC05", "selection", f"selection.card must be one of {sorted(ids)}")]
    if sel.get("source") not in SOURCES:
        return [_finding("PC05", "selection", f"selection.source must be one of {list(SOURCES)}")]
    if sel["source"] == "delegated" and not str(sel.get("rule") or "").strip():
        return [_finding("PC05", "selection", "a delegated choice records the default rule that picked the card")]
    return []


def _short(card: dict) -> str:
    return f"{card.get('title', '')}: {card.get('logline', '')}".strip(": ")


def render(data: dict, mode: str = "guided") -> str:
    blocks = []
    for c in data.get("cards", []):
        if not isinstance(c, dict):
            continue
        ending = c.get("ending") if isinstance(c.get("ending"), dict) else {}
        label = str(c.get("id", "")).replace("PITCH-", "")
        lines = [
            f"[{label}] {c.get('title', '')}",
            f"  한 줄 이야기 : {c.get('logline', '')}",
            f"  첫 3초        : {c.get('first_3s', '')}",
            f"  감정 흐름     : {' → '.join(str(x) for x in c.get('emotion_flow') or [])}",
            f"  결말 느낌     : {ending.get('type', '')} (대가: {ending.get('cost', '')})",
        ]
        if mode != "beginner":
            lines += [f"  핵심 장면     : {c.get('key_scene', '')}", f"  하고 싶은 말  : {c.get('message', '')}"]
        blocks.append("\n".join(lines))
    text = "\n\n".join(blocks)
    if mode == "beginner":
        text += "\n\n모르겠음 = 추천으로 (골라 주시지 않아도 됩니다)"
    return text


def _resolve_path(args: argparse.Namespace) -> Path:
    if getattr(args, "file", None):
        return Path(args.file)
    return pitches_path(Path(args.project))


def _print_findings(findings: list[dict], as_json: bool) -> None:
    if as_json:
        print(json.dumps({"ok": not findings, "findings": findings}, ensure_ascii=False, indent=1))
    else:
        for f in findings:
            print(f"{f['severity']:5} {f['code']} {f['target']}: {f['message']}")
        if not findings:
            print("story pitches: OK")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("validate", "render"):
        p = sub.add_parser(name)
        g = p.add_mutually_exclusive_group(required=True)
        g.add_argument("--project")
        g.add_argument("--file")
        if name == "validate":
            p.add_argument("--json", action="store_true")
        else:
            p.add_argument("--mode", choices=("beginner", "guided"), default="guided")
    args = ap.parse_args(argv)
    try:
        data = load_pitches(_resolve_path(args))
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.cmd == "validate":
        findings = validate(data)
        _print_findings(findings, args.json)
        return 1 if findings else 0
    print(render(data, args.mode))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
