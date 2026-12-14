"""Structured JSON blocks inside bible documents (DES-61 §4.4-§4.6): `## expression-profile` (CHR), `## state` (ENV),
`## acoustic` (LOC). The blocks live inside the existing artifacts so they are versioned, registered and stale-checked with them."""
from __future__ import annotations

import json
import re

BLOCK = {"CHR": "expression-profile", "ENV": "state", "LOC": "acoustic", "PRP": "symbol"}


def extract(text: str, heading: str) -> dict | None:
    """The first fenced JSON block under `## <heading>`; None when the section is absent. Raises ValueError on bad JSON."""
    m = re.search(rf"^##[ \t]+{re.escape(heading)}[ \t]*\r?\n(.*?)(?=^##[ \t]|\Z)", text, re.M | re.S)
    if not m:
        return None
    f = re.search(r"```(?:json)?[ \t]*\r?\n(.*?)```", m.group(1), re.S)
    if not f:
        raise ValueError(f"## {heading} has no fenced JSON block")
    try:
        data = json.loads(f.group(1))
    except json.JSONDecodeError as exc:
        raise ValueError(f"## {heading} JSON is invalid: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"## {heading} JSON must be an object")
    return data


def validate(kind: str, text: str) -> list[str]:
    """Problems for the block of this bible kind (empty when the section is absent: the block is optional)."""
    heading = BLOCK.get(kind)
    if heading is None:
        return []
    extra = validate_relations(text) if kind == "CHR" else []
    try:
        data = extract(text, heading)
    except ValueError as exc:
        return [str(exc)]
    if data is None:
        return extra
    if kind == "CHR":
        import expression_profile as mod
        return mod.validate(data) + extra
    if kind == "ENV":
        import envstate as mod
        return mod.validate(data)
    if kind == "PRP":
        import prop_symbol_check as mod
        return mod.validate_symbol(data)
    import acoustic_profile as mod
    return mod.validate(data)


def extract_any(text: str, heading: str):
    """Like `extract` but returns any JSON value (object or list); used where a list is itself a finding."""
    m = re.search(rf"^##[ \t]+{re.escape(heading)}[ \t]*\r?\n(.*?)(?=^##[ \t]|\Z)", text, re.M | re.S)
    if not m:
        return None
    f = re.search(r"```(?:json)?[ \t]*\r?\n(.*?)```", m.group(1), re.S)
    if not f:
        raise ValueError(f"## {heading} has no fenced JSON block")
    try:
        return json.loads(f.group(1))
    except json.JSONDecodeError as exc:
        raise ValueError(f"## {heading} JSON is invalid: {exc}") from exc


RELATION_INITIALS_NOTE = "initial is one power_relation value from the emotion matrix or 'equal'"


def validate_relations(text: str) -> list[str]:
    """`## relations` (DES-62 §4.16): {"relations": [{"with": "CHR-02", "initial": <power_relation>, "basis": "..."}]}. Optional section."""
    try:
        data = extract(text, "relations")
    except ValueError as exc:
        return [str(exc)]
    if data is None:
        return []
    import csv
    from pathlib import Path
    pmap_path = Path(__file__).resolve().parents[1] / "performance-director/references/power-relation-map.csv"
    with pmap_path.open(newline="", encoding="utf-8") as f:
        known = {r["power_relation"]: r["interpersonal"] for r in csv.DictReader(f)}
    items = data.get("relations")
    if not isinstance(items, list) or not items:
        return ["## relations needs a non-empty 'relations' list"]
    problems = []
    for i, r in enumerate(items):
        if not isinstance(r, dict) or not re.fullmatch(r"CHR-\d+", str(r.get("with", ""))):
            problems.append(f"relations[{i}].with must be a CHR id")
            continue
        if r.get("initial") not in known:
            problems.append(f"relations[{i}].initial {r.get('initial')!r} is not a known power_relation ({RELATION_INITIALS_NOTE})")
        elif known[r["initial"]] != "true":
            problems.append(f"relations[{i}].initial {r['initial']!r} is not interpersonal and cannot start a relation")
        if not str(r.get("basis", "")).strip():
            problems.append(f"relations[{i}].basis is required")
    return problems
