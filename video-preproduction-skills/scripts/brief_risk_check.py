#!/usr/bin/env python3
"""Early risk register for the BRF (DES-74 §3.2). Warning mode: it only points at things the user or reviewer must decide.

The BRF carries a `## risk` JSON block with `risk_contract: 1` and one item per category (13: real person, minor, religion, medical, real case,
music, violence, political, brand, culture/history, AI disclosure, privacy, flash safety). `present` is yes/no/unknown; `yes` needs a mitigation.
Genre-card axes and request keywords only ever pre-fill `unknown` ("look here"), never `yes`.

  RK01 contract declared but the risk block is absent, unreadable or misses a category
  RK02 unknown category or `present` value
  RK03 `present: yes` without `mitigation`
  RK04 a signal implies a category that the register marks `present: no`
  RK05 (--stage qa2) real_person / music_audio is `yes` and the ledger has no REF-*-rights artifact

Usage: brief_risk_check.py --project ROOT [--stage p0|qa1|qa2] [--json] | --prefill
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

import yaml

SIGNALS_PATH = Path(__file__).resolve().parents[2] / "references" / "risk-signals.yaml"
PRESENT = ("yes", "no", "unknown")
MAX_QUESTIONS = 2


def signals() -> dict[str, Any]:
    return yaml.safe_load(SIGNALS_PATH.read_text(encoding="utf-8"))


def find_brf(project: Path) -> Path | None:
    hits = sorted((Path(project) / "00_brief").glob("BRF*.md"))
    return hits[0] if hits else None


def parse_risk(text: str) -> tuple[dict | None, str | None]:
    """First fenced JSON block under the `## risk` heading. `(None, None)` means there is no such heading."""
    head = re.search(r"^#{1,6}\s*risk\b", text or "", re.M)
    if not head:
        return None, None
    nxt = re.search(r"^#{1,6}\s", text[head.end():], re.M)
    body = text[head.end(): head.end() + nxt.start()] if nxt else text[head.end():]
    fence = re.search(r"```json\s*\n(.*?)\n```", body, re.S)
    if not fence:
        return None, "risk: no ```json block under the risk heading"
    try:
        data = json.loads(fence.group(1))
    except json.JSONDecodeError as exc:
        return None, f"risk: invalid JSON ({exc.msg}, line {exc.lineno})"
    return (data, None) if isinstance(data, dict) else (None, "risk: top level must be an object")


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def request_text(project: Path) -> str:
    parts = []
    gpr = _read_json(Path(project) / "00_brief" / "GPR.json")
    if isinstance(gpr, dict):
        parts.append(str(gpr.get("request") or ""))
    brief = _read_json(Path(project) / "00_brief" / "direction-brief.json")
    if isinstance(brief, dict):
        parts.append(str(brief.get("request_raw") or ""))
    return " ".join(parts)


def implied(project: Path) -> dict[str, str]:
    """`{category: reason}` from axis signals (GPR) and request keywords."""
    sig = signals()
    gpr = _read_json(Path(project) / "00_brief" / "GPR.json")
    axes = (gpr.get("axes") if isinstance(gpr, dict) else None) or {}
    text = request_text(project)
    out: dict[str, str] = {}
    for s in sig["signals"]:
        reason = None
        if "axis" in s:
            values = (axes.get(s["axis"]) or {}).get("values") or []
            if s["value"] in values:
                reason = f"{s['axis']}={s['value']}"
        elif re.search(s["keyword"], text):
            reason = f"keyword /{s['keyword']}/"
        if reason:
            for c in s["categories"]:
                out.setdefault(c, reason)
    return out


def prefill(project: Path) -> dict[str, Any]:
    sig = signals()
    imp = implied(project)
    rows = []
    for c in sig["priority"]:
        if c in imp:
            rows.append({"category": c, "present": "unknown", "source": imp[c]})
    for r in rows[:MAX_QUESTIONS]:
        r["question_ko"] = sig["categories"][r["category"]]["ask_ko"]
    return {"categories": rows, "max_questions": MAX_QUESTIONS}


def _has_rights_pin(project: Path) -> bool:
    ledger = _read_json(Path(project) / "ledger.json")
    arts = ledger.get("artifacts") if isinstance(ledger, dict) else None
    return isinstance(arts, dict) and any(re.fullmatch(r"REF-.*-rights", k) and v for k, v in arts.items())


def check(project: Path, stage: str = "p0") -> list[dict[str, str]]:
    out: list[dict[str, str]] = []

    def add(code: str, target: str, message: str) -> None:
        out.append({"code": code, "severity": "warning", "target": target, "message": message})

    brf = find_brf(project)
    text = brf.read_text(encoding="utf-8", errors="replace") if brf else ""
    data, err = parse_risk(text)
    header_contract = bool(re.search(r"^\s*risk_contract\s*:\s*1\b", text, re.M))
    declared = header_contract or (isinstance(data, dict) and data.get("risk_contract") == 1) or (err is not None)
    if not declared:
        return out                                    # legacy BRF: nothing to check
    if err or data is None:
        add("RK01", "risk", err or "risk_contract is declared but the BRF has no `## risk` block")
        return out
    sig = signals()
    cats = sig["categories"]
    items = [i for i in data.get("items") or [] if isinstance(i, dict)]
    seen: dict[str, dict] = {}
    for i in items:
        cat = i.get("category")
        if cat not in cats:
            add("RK02", str(cat), f"unknown risk category {cat!r}")
            continue
        if i.get("present") not in PRESENT:
            add("RK02", cat, f"present must be one of {list(PRESENT)}, got {i.get('present')!r}")
            continue
        seen[cat] = i
    missing = [c for c in cats if c not in seen and c not in {i.get('category') for i in items}]
    if missing:
        add("RK01", "risk", "risk block misses categories: " + ", ".join(missing))
    for cat, i in seen.items():
        if i["present"] == "yes" and not str(i.get("mitigation") or "").strip():
            add("RK03", cat, f"{cat} is present but has no mitigation")
    for cat, reason in implied(project).items():
        if cat in seen and seen[cat]["present"] == "no":
            add("RK04", cat, f"{reason} suggests {cat}, but the register says present: no — confirm or mark unknown/yes")
    if stage == "qa2" and not _has_rights_pin(project):
        for cat in ("real_person", "music_audio"):
            if cat in seen and seen[cat]["present"] == "yes":
                add("RK05", cat, f"{cat} is present but the ledger has no REF-*-rights artifact")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--project", required=True, type=Path)
    ap.add_argument("--stage", choices=("p0", "qa1", "qa2"), default="p0")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--prefill", action="store_true")
    a = ap.parse_args(argv)
    if not a.project.is_dir():
        print(f"error: project directory not found: {a.project}", file=sys.stderr)
        return 2
    if a.prefill:
        print(json.dumps(prefill(a.project), ensure_ascii=False, indent=1))
        return 0
    findings = check(a.project, a.stage)
    if a.json:
        print(json.dumps({"ok": True, "stage": a.stage, "findings": findings}, ensure_ascii=False, indent=1))
    else:
        for f in findings:
            print(f"{f['severity']:7} {f['code']} {f['target']}: {f['message']}")
        print(f"risk register: {len(findings)} finding(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
