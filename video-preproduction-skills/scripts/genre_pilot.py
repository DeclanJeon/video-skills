"""Genre card promotion state machine: seed -> pilot -> calibrated.

seed       a card distilled from reference observation, never exercised
pilot      at least one real production used the card AND the workbook + QA evidence exist
calibrated at least one directive was revised or confirmed with production evidence
           (evidence-backed rule, not opinion)

The validator checks transition requests only — it never edits cards itself, so a card
cannot be promoted by opinion or by editing the status field without evidence.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CARDS = ROOT / "genre-cards"
STATES = ("seed", "pilot", "calibrated")


def load_card(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def validate_transition(card_path: Path, target: str, *, workbook: Path | None, evidence: list[str]) -> list[str]:
    """Return errors blocking the requested transition. Empty list = transition allowed."""
    errors: list[str] = []
    if target not in STATES:
        return [f"target must be one of {STATES}"]
    if not card_path.is_file():
        return [f"card not found: {card_path}"]
    card = load_card(card_path)
    current = str(card.get("status") or "seed")
    order = STATES.index
    if order(target) <= order(current) if current in STATES else False:
        errors.append(f"card is already {current}; cannot transition backwards or sideways to {target}")
    if order(target) - order(current) > 1 if current in STATES else False:
        errors.append(f"no skipping: {current} -> {target} must pass through the intermediate state")

    if target in ("pilot", "calibrated"):
        if workbook is None or not workbook.is_file():
            errors.append(f"{target} promotion requires a filled pilot workbook (see pilot-workbook-template.md)")
        elif workbook.is_file():
            text = workbook.read_text(encoding="utf-8")
            if "{genre_card_id}" in text:
                errors.append("workbook is still the unfilled template")
            for required in ("파일럿 작품", "QA 증거"):
                if required not in text:
                    errors.append(f"workbook missing section: {required}")
        if not evidence:
            errors.append(f"{target} promotion requires at least one evidence reference (render receipt, QA result)")
        for ref in evidence:
            if not (ROOT / ref).exists() and not ref.startswith(("REF-", "http")):
                errors.append(f"evidence reference not resolvable: {ref}")

    if target == "calibrated":
        backed = 0
        for directive in card.get("directives") or []:
            confidence = str(directive.get("confidence") or "")
            if confidence in ("E", "A") and directive.get("evidence"):
                backed += 1
        if backed == 0:
            errors.append("calibrated requires at least one directive with evidence and confidence E/A "
                          "(an evidence-backed rule, not observation-level I)")
    return errors


def audit_cards(cards_dir: Path = CARDS) -> dict:
    """Report the promotion state of every card — seeds stay seeds until evidence exists."""
    report: dict[str, list[str]] = {state: [] for state in STATES}
    unknown: list[str] = []
    for path in sorted(cards_dir.glob("*.yaml")):
        try:
            status = str(load_card(path).get("status") or "seed")
        except yaml.YAMLError:
            unknown.append(path.name)
            continue
        if status in report:
            report[status].append(path.name)
        else:
            unknown.append(f"{path.name} (status={status})")
    return {"counts": {k: len(v) for k, v in report.items()}, "by_state": report, "unknown": unknown}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="genre card promotion validator")
    sub = parser.add_subparsers(dest="command", required=True)

    t = sub.add_parser("check-transition")
    t.add_argument("card", type=Path)
    t.add_argument("target", choices=STATES)
    t.add_argument("--workbook", type=Path, default=None)
    t.add_argument("--evidence", action="append", default=[])

    a = sub.add_parser("audit")
    a.add_argument("--cards-dir", type=Path, default=CARDS)

    args = parser.parse_args(argv)
    if args.command == "audit":
        print(json.dumps(audit_cards(args.cards_dir), ensure_ascii=False, indent=2))
        return 0
    errors = validate_transition(args.card, args.target, workbook=args.workbook, evidence=args.evidence)
    print(json.dumps({"ok": not errors, "errors": errors}, ensure_ascii=False, indent=2))
    return 0 if not errors else 2


if __name__ == "__main__":
    sys.exit(main())
