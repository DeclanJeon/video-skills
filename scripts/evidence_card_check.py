#!/usr/bin/env python3
"""Validate evidence cards (DES-61 §3.1). One card = one decision rule with a source, a locator and a transfer risk.

An `unverified` card may exist (we know the reference, we have not read it) but can never be cited; `is_citable` is the
single gate other tools use before accepting a card id in an `evidence_refs` field.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CARD_DIR = "references/evidence-cards"
SOURCES = "references/knowledge-source-registry.csv"
KINDS = {"model", "measured_range", "craft_rule", "case"}
STATUSES = {"unverified", "read", "cross_checked"}
DOMAINS = {"affect", "expression", "proxemics", "regulation", "sound", "music", "light", "color", "environment", "platform", "craft"}
CARD_ID = re.compile(r"^EV-([A-Z]+)-\d{4}$")
MAX_CLAIM = 300
REQUIRED = ("card_id", "source_id", "claim", "kind", "locator", "transfer_risk", "license_boundary", "status")


def source_ids(root: Path = ROOT) -> set[str]:
    p = root / SOURCES
    if not p.is_file():
        return set()
    with p.open(newline="", encoding="utf-8") as f:
        return {r["source_id"] for r in csv.DictReader(f)}


def load_cards(root: Path = ROOT) -> list[tuple[Path, dict]]:
    out = []
    base = root / CARD_DIR
    for p in sorted(base.rglob("*.yaml")) if base.is_dir() else []:
        data = yaml.safe_load(p.read_text(encoding="utf-8"))
        out.append((p, data))
    return out


def validate_card(card, path: Path | None = None, sources: set[str] | None = None) -> list[str]:
    errors: list[str] = []
    if not isinstance(card, dict):
        return ["card must be a mapping"]
    for k in REQUIRED:
        if not str(card.get(k) or "").strip():
            errors.append(f"{k} is required")
    cid = str(card.get("card_id") or "")
    m = CARD_ID.match(cid)
    if cid and not m:
        errors.append(f"card_id {cid!r} must match EV-<DOMAIN>-<4 digits>")
    elif m:
        if m.group(1).lower() not in DOMAINS:
            errors.append(f"card_id domain {m.group(1)!r} not in {sorted(DOMAINS)}")
        if path is not None and path.parent.name.lower() != m.group(1).lower():
            errors.append(f"card {cid} must live in a directory named {m.group(1).lower()!r}, not {path.parent.name!r}")
        if path is not None and path.stem != cid:
            errors.append(f"file name {path.stem!r} must equal card_id {cid!r}")
    if card.get("kind") and card["kind"] not in KINDS:
        errors.append(f"kind {card['kind']!r} not in {sorted(KINDS)}")
    if card.get("status") and card["status"] not in STATUSES:
        errors.append(f"status {card['status']!r} not in {sorted(STATUSES)}")
    claim = str(card.get("claim") or "")
    if len(claim) > MAX_CLAIM:
        errors.append(f"claim is {len(claim)} chars (> {MAX_CLAIM}): summarize, do not copy the source")
    status, locator = card.get("status"), str(card.get("locator") or "")
    if status == "unverified" and locator and not locator.lower().startswith("unverified"):
        errors.append("an unverified card must start its locator with 'unverified' (do not invent a page)")
    if status in ("read", "cross_checked") and locator.lower().startswith("unverified"):
        errors.append(f"status {status} needs a real locator, not {locator!r}")
    if sources is not None and card.get("source_id") and card["source_id"] not in sources:
        errors.append(f"source_id {card['source_id']} is not in {SOURCES}")
    if "parameters" in card and not isinstance(card["parameters"], dict):
        errors.append("parameters must be a mapping")
    return errors


def validate_all(root: Path = ROOT) -> list[str]:
    sources = source_ids(root)
    access = source_access(root)
    errors, seen = [], {}
    for path, card in load_cards(root):
        rel = path.relative_to(root).as_posix()
        errors += [f"{rel}: {e}" for e in validate_card(card, path, sources)]
        if isinstance(card, dict) and card.get("status") in ("read", "cross_checked") and access.get(card.get("source_id")) in ("unverified", "bibliographic_verified"):
            errors.append(f"{rel}: status {card['status']} but source {card['source_id']} is only {access[card['source_id']]!r}: a source that was not opened cannot back a read card")
        cid = (card or {}).get("card_id")
        if cid in seen:
            errors.append(f"{rel}: duplicate card_id {cid} (also {seen[cid]})")
        seen[cid] = rel
    return errors


def source_access(root: Path = ROOT) -> dict[str, str]:
    p = root / SOURCES
    if not p.is_file():
        return {}
    with p.open(newline="", encoding="utf-8") as f:
        return {r["source_id"]: r.get("access", "") for r in csv.DictReader(f)}


def is_citable(card_id: str, root: Path = ROOT) -> bool:
    for _, card in load_cards(root):
        if isinstance(card, dict) and card.get("card_id") == card_id:
            return card.get("status") in ("read", "cross_checked")
    return False


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cmd", choices=("validate", "list"))
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "list":
        rows = [{"card_id": c.get("card_id"), "status": c.get("status"), "source_id": c.get("source_id")} for _, c in load_cards() if isinstance(c, dict)]
        print(json.dumps(rows, ensure_ascii=False, indent=1) if a.json else "\n".join(f"{r['card_id']} {r['status']} {r['source_id']}" for r in rows) or "(no cards)")
        return 0
    errors = validate_all()
    print("\n".join(errors) if errors else f"OK ({len(load_cards())} cards)", file=sys.stderr if errors else sys.stdout)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
