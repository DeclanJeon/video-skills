#!/usr/bin/env python3
"""Validate and query the craft rules ledger (DES-95, CRL).

The craft rules ledger accumulates production rejection/approval precedents
into executable craft rules that persist across projects. It is a package-level
artifact, not a project output — the same role DES-09's prompt pattern ledger
(PPL) plays for reference-derived prompt patterns. PPL records what we learn
from references; CRL records what production verdicts teach.

Commands:
    validate  — check a ledger file against the CRL-01..CRL-07 rules
    query     — list applicable rules filtered by layer / genre axes / status,
                prompt-layer rules ordered by budget_priority
    add       — append one rule from a YAML file (validated before writing)

Exit codes: 0 ok, 2 validation failure, 1 unusable ledger (missing/corrupt —
SystemExit message). Unusable is distinct from validation failure so callers
can tell a broken file from a broken rule set.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LEDGER = ROOT / "references" / "craft-rules-ledger.yaml"

LAYERS = ("prompt", "board", "post")
STATUSES = ("observed", "validated", "rejected")
PRECEDENT_TYPES = ("rejection", "approval", "measurement")
BUDGET_PRIORITIES = ("high", "medium", "low")
# DES-19 axis names (minimum enforced set; the taxonomy may grow, unknown axes
# are rejected so invented axis names cannot slip in — extend this tuple when
# DES-19 grows).
GENRE_AXES = (
    # DES-19 §2 canonical axis table (verified 2026-12-24 against
    # 19-genre-taxonomy.md) — extend when DES-19 grows, never invent.
    "format",
    "culture_style",
    "era",
    "genre",
    "subgenre",
    "production_method",
    "duration",
    "hook",
    "medium_family",
    "platform",
    "length_class",
    "target_orientation",
    "episode_structure",
    "style_era",
    "audience_rating",
    "locale",
    "anim_style",
    "content_kind",
    "device",
)

REQUIRED_FIELDS = ("id", "statement", "layer", "precedent", "self_check", "status")
ID_RE = re.compile(r"^CR-\d{3,}$")
_PRIORITY_ORDER = {"high": 0, "medium": 1, "low": 2, None: 3}


def _finding(code: str, target: str, message: str) -> dict:
    return {"code": code, "target": target, "message": message}


def load_ledger(path: Path) -> dict:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise SystemExit(f"ledger not found: {path}")
    except yaml.YAMLError as exc:
        raise SystemExit(f"ledger is not valid YAML: {exc}")
    if not isinstance(data, dict) or not isinstance(data.get("rules"), list):
        raise SystemExit("ledger must be a mapping with a 'rules' list")
    return data


def validate_rules(rules: list) -> list[dict]:
    findings: list[dict] = []
    seen_ids: set[str] = set()
    for i, rule in enumerate(rules):
        target = rule.get("id", f"rules[{i}]") if isinstance(rule, dict) else f"rules[{i}]"
        if not isinstance(rule, dict):
            findings.append(_finding("CRL-01", target, "rule entry is not a mapping"))
            continue

        # CRL-01 required fields
        for field in REQUIRED_FIELDS:
            if field not in rule or rule[field] in (None, ""):
                findings.append(_finding("CRL-01", target, f"required field {field} is missing or empty"))

        # CRL-02 layer vocabulary
        if rule.get("layer") and rule["layer"] not in LAYERS:
            findings.append(_finding("CRL-02", target, f"layer must be one of {list(LAYERS)}"))

        # CRL-03 genre axis names
        axes = rule.get("genre_axes")
        if axes is not None:
            if not isinstance(axes, dict):
                findings.append(_finding("CRL-03", target, "genre_axes must be a mapping of DES-19 axis names"))
            else:
                for axis in axes:
                    if axis not in GENRE_AXES:
                        findings.append(_finding("CRL-03", target, f"unknown genre axis {axis!r} — use DES-19 axis names only"))

        # CRL-04 prompt-layer budget priority
        if rule.get("layer") == "prompt":
            bp = rule.get("budget_priority")
            if not bp:
                findings.append(_finding("CRL-04", target, "prompt-layer rules require budget_priority"))
            elif bp not in BUDGET_PRIORITIES:
                findings.append(_finding("CRL-04", target, f"budget_priority must be one of {list(BUDGET_PRIORITIES)}"))

        # CRL-05 precedent presence and shape
        precedent = rule.get("precedent")
        if isinstance(precedent, list):
            if len(precedent) == 0 and "precedent" in rule:
                findings.append(_finding("CRL-05", target, "at least one precedent is required — rules without rejections are not adopted"))
            for j, prec in enumerate(precedent):
                if not isinstance(prec, dict):
                    findings.append(_finding("CRL-05", f"{target}/precedent[{j}]", "precedent entry is not a mapping"))
                    continue
                for field in ("project", "date", "type"):
                    if field not in prec or prec[field] in (None, ""):
                        findings.append(_finding("CRL-05", f"{target}/precedent[{j}]", f"precedent requires {field}"))
                if prec.get("type") and prec["type"] not in PRECEDENT_TYPES:
                    findings.append(_finding("CRL-05", f"{target}/precedent[{j}]", f"type must be one of {list(PRECEDENT_TYPES)}"))

        # CRL-06 status vocabulary
        if rule.get("status") and rule["status"] not in STATUSES:
            findings.append(_finding("CRL-06", target, f"status must be one of {list(STATUSES)}"))

        # CRL-07 id format and uniqueness
        rid = rule.get("id")
        if rid:
            if not ID_RE.match(str(rid)):
                findings.append(_finding("CRL-07", target, "id must match CR-nnn"))
            elif rid in seen_ids:
                findings.append(_finding("CRL-07", target, f"duplicate id {rid}"))
            seen_ids.add(rid)
    return findings


def cmd_validate(args) -> int:
    data = load_ledger(Path(args.ledger))
    findings = validate_rules(data["rules"])
    if findings:
        for f in findings:
            print(f"{f['code']} {f['target']}: {f['message']}")
        print(f"validate: {len(findings)} finding(s)")
        return 2
    print(f"validate: ok ({len(data['rules'])} rules, 0 findings)")
    return 0


def _genre_match(rule: dict, axis: str, value: str | None) -> bool:
    if value is None:
        return True
    axes = rule.get("genre_axes") or {}
    declared = axes.get(axis) or []
    if not declared:  # empty axis list = universal on that axis
        return True
    return value in declared


def cmd_query(args) -> int:
    data = load_ledger(Path(args.ledger))
    rules = data["rules"]
    out = []
    for rule in rules:
        if not isinstance(rule, dict):
            continue
        if args.status:
            if rule.get("status") != args.status:
                continue
        elif rule.get("status") == "rejected":
            continue  # rejected rules never apply unless explicitly requested
        if args.layer and rule.get("layer") != args.layer:
            continue
        if not _genre_match(rule, "format", getattr(args, "format")):
            continue
        if not _genre_match(rule, "device", args.device):
            continue
        if not _genre_match(rule, "content_kind", args.content_kind):
            continue
        out.append(rule)
    out.sort(key=lambda r: (_PRIORITY_ORDER.get(r.get("budget_priority"), 3), r.get("id", "")))
    print(json.dumps({"rules": out, "count": len(out)}, ensure_ascii=False, indent=2))
    return 0


def cmd_add(args) -> int:
    ledger_path = Path(args.ledger)
    data = load_ledger(ledger_path)
    new_rule = yaml.safe_load(Path(args.rule_file).read_text(encoding="utf-8"))
    if not isinstance(new_rule, dict):
        print("add: rule file must contain one mapping", file=sys.stderr)
        return 2
    candidate = data["rules"] + [new_rule]
    findings = validate_rules(candidate)
    if findings:
        for f in findings:
            print(f"{f['code']} {f['target']}: {f['message']}")
        print("add: rejected — ledger unchanged", file=sys.stderr)
        return 2
    data["rules"] = candidate
    ledger_path.write_text(
        yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    print(f"add: {new_rule.get('id')} appended ({len(candidate)} rules)")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="craft rules ledger tool (DES-95)")
    sub = parser.add_subparsers(dest="command", required=True)

    p_val = sub.add_parser("validate")
    p_val.add_argument("--ledger", default=str(DEFAULT_LEDGER))
    p_val.set_defaults(func=cmd_validate)

    p_q = sub.add_parser("query")
    p_q.add_argument("--ledger", default=str(DEFAULT_LEDGER))
    p_q.add_argument("--layer", choices=LAYERS)
    p_q.add_argument("--format", dest="format")
    p_q.add_argument("--device")
    p_q.add_argument("--content-kind", dest="content_kind")
    p_q.add_argument("--status", choices=STATUSES)
    p_q.set_defaults(func=cmd_query)

    p_add = sub.add_parser("add")
    p_add.add_argument("--ledger", default=str(DEFAULT_LEDGER))
    p_add.add_argument("rule_file")
    p_add.set_defaults(func=cmd_add)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
