#!/usr/bin/env python3
"""Lint-code registry (DES-62 §4.17): one place that owns every lint code, so codes never collide silently.

  scan   list codes emitted by the code (add('XX01', ...), {"code": "XX01"}, code="XX01") and codes named in design docs
  check  verify `references/lint-code-registry.csv` against the scan (exit 1 on errors)
  add    register one code (--code --owner --tool --severity --summary [--status])
  init   write an initial registry from the scan (existing codes `legacy=true`, owner `unreviewed`); never overwrites

Namespaces: `lint` (codes tools emit) and `rule_id` (ids inside matrices/catalogs). A new lint code may not equal a rule id.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = "references/lint-code-registry.csv"
COLUMNS = ["code", "family", "owner_doc", "tool", "severity_default", "namespace", "status", "legacy", "message_summary"]
SEVERITIES = {"error", "warning", "unverified", "info"}
STATUSES = {"active", "reserved", "deprecated"}
CODE = r"[A-Z]{1,4}(?:-[A-Z])?\d{1,3}[a-z]?"
NEW_FORMAT = re.compile(r"^[A-Z]{2,3}[0-9]{2}$")
EMIT = re.compile(r"""(?:\badd\w*\(\s*|["']code["']\s*:\s*|\bcode\s*=\s*)["'](%s)["']""" % CODE)
DOC_CODE = re.compile(r"`(%s)`" % CODE)
SHORTHAND = re.compile(r"`[A-Z]{2,3}\d{2}/\d{2}")
SCAN_DIRS = ("video-preproduction-skills/scripts", "video-production-skills/production", "video-production-skills/scripts",
             "video-postproduction-skills/postproduction", "scripts")
SKIP = ("/tests/", "/vendor/", "__pycache__", "/.ultragoal/", "/node_modules/", "/tmp/")
RULE_ID_FILES = {  # matrix csv -> id column; values are rule ids, not lint codes
    "video-preproduction-skills/film-editor/references/transition-mitigation-matrix.csv": "transition_rule",
    "video-preproduction-skills/story-writer/references/hook-ending-matrix.csv": "hook_rule",
    "video-preproduction-skills/sound-designer/references/sound-emotion-matrix.csv": "sound_rule",
    "video-preproduction-skills/lighting-director/references/light-color-matrix.csv": "light_color_rule",
    "video-preproduction-skills/costume-designer/references/makeup-continuity-matrix.csv": "makeup_rule",
    "video-preproduction-skills/production-designer/references/environment-extras-matrix.csv": "extras_rule",
    "video-preproduction-skills/performance-director/references/emotion-direction-matrix.csv": "emotion_id",
    "video-preproduction-skills/cinematographer/references/shot-grammar-matrix.csv": "rule_id",
}
# Planned codes (DES-61/62): reserved before implementation so nothing else can take them.
RESERVED = {
    "TE": ("DES-62", "target emotion"), "ST": ("DES-62", "short structure"), "CZ": ("DES-62", "caption zones"),
    "SB": ("DES-62", "silence beat"), "PA": ("DES-62", "palette"), "CB": ("DES-62", "costume/background contrast"),
    "DA": ("DES-61/62", "emotion arc / in-cut curve"), "HB": ("DES-62", "hand business"), "LT": ("DES-62", "lighting technique"),
    "PS": ("DES-62", "prop symbol"), "TN": ("DES-62", "tone references"), "FF": ("DES-62", "first frame / cover"),
    "MX": ("DES-62", "mix preset"), "DE": ("DES-61", "environment state"), "DS": ("DES-61", "acoustic profile"),
    "DG": ("DES-61", "direction gate"), "CT": ("DES-62", "cut timing"), "RD": ("DES-62", "relationship dynamics"),
    "LR": ("DES-62", "lint registry"), "DD": ("DES-62", "design doc status"),
}


def _files(root: Path, dirs, suffix):
    for d in dirs:
        base = root / d
        if base.is_dir():
            for p in sorted(base.rglob(f"*{suffix}")):
                s = "/" + p.relative_to(root).as_posix()   # skip patterns apply to the repo-relative path only
                if not any(x in s for x in SKIP):
                    yield p


def scan(root: Path = ROOT) -> dict:
    emitted: dict[str, set[str]] = {}
    for p in _files(root, SCAN_DIRS, ".py"):
        for m in EMIT.finditer(p.read_text(encoding="utf-8", errors="ignore")):
            emitted.setdefault(m.group(1), set()).add(p.relative_to(root).as_posix())
    documented: dict[str, set[str]] = {}
    shorthand: list[str] = []
    for d in ("video-preproduction-skills/docs/design", "docs/superpowers/plans"):
        for p in _files(root, (d,), ".md"):
            text = p.read_text(encoding="utf-8", errors="ignore")
            for m in DOC_CODE.finditer(text):
                documented.setdefault(m.group(1), set()).add(p.relative_to(root).as_posix())
            if any(SHORTHAND.search(ln) and not re.search(r"속기|shorthand|금지", ln) for ln in text.splitlines()):
                shorthand.append(p.relative_to(root).as_posix())
    rule_ids: dict[str, str] = {}
    for rel, col in RULE_ID_FILES.items():
        path = root / rel
        if path.is_file():
            with path.open(newline="", encoding="utf-8") as f:
                for row in csv.DictReader(f):
                    if row.get(col):
                        rule_ids[row[col].strip()] = rel
    return {"emitted": {k: sorted(v) for k, v in emitted.items()}, "documented": {k: sorted(v) for k, v in documented.items()},
            "rule_ids": rule_ids, "shorthand_docs": shorthand}


def load_registry(root: Path = ROOT, path: str = REGISTRY) -> list[dict]:
    p = root / path
    if not p.is_file():
        return []
    with p.open(newline="", encoding="utf-8") as f:
        rd = csv.DictReader(f)
        if rd.fieldnames != COLUMNS:
            raise ValueError(f"registry header must be {COLUMNS}, got {rd.fieldnames}")
        return list(rd)


def check(root: Path = ROOT, sc: dict | None = None, rows: list[dict] | None = None) -> list[dict]:
    sc = sc if sc is not None else scan(root)
    rows = rows if rows is not None else load_registry(root)
    out: list[dict] = []

    def err(code, msg, severity="error"):
        out.append({"code": code, "message": msg, "severity": severity})

    by_code: dict[str, list[dict]] = {}
    for r in rows:
        by_code.setdefault(r["code"], []).append(r)
    for code, rs in by_code.items():
        if len(rs) > 1:
            err("LR01", f"{code} is registered {len(rs)} times (owners: {[r['owner_doc'] for r in rs]})")
    for r in rows:
        code = r["code"]
        if r["severity_default"] not in SEVERITIES:
            err("LR02", f"{code}: severity_default {r['severity_default']!r} not in {sorted(SEVERITIES)}")
        if r["status"] not in STATUSES:
            err("LR02", f"{code}: status {r['status']!r} not in {sorted(STATUSES)}")
        if r["namespace"] not in ("lint", "rule_id"):
            err("LR02", f"{code}: namespace {r['namespace']!r}")
        if r["legacy"] not in ("true", "false"):
            err("LR02", f"{code}: legacy must be true|false")
        if r["legacy"] == "false" and r["namespace"] == "lint" and not NEW_FORMAT.fullmatch(code):
            err("LR03", f"{code}: new lint codes must match ^[A-Z]{{2,3}}[0-9]{{2}}$ (legacy formats need legacy=true)")
    lint_codes = {c for c, rs in by_code.items() if any(r["namespace"] == "lint" for r in rs)}
    for code in sc["emitted"]:
        if code not in lint_codes:
            err("LR04", f"{code} is emitted by {sc['emitted'][code][:2]} but not registered")
    registered_lint = {r["code"]: r for r in rows if r["namespace"] == "lint"}
    for code, r in registered_lint.items():
        if r["status"] == "reserved" and code in sc["emitted"]:
            err("LR05", f"{code} is reserved but emitted by {sc['emitted'][code][:2]}: mark it active")
    for code in lint_codes:
        if code in sc["rule_ids"] and registered_lint[code]["legacy"] != "true":
            err("LR06", f"new lint code {code} collides with rule id in {sc['rule_ids'][code]}")
    for code in sc["rule_ids"]:
        if code in registered_lint and registered_lint[code]["status"] == "active" and registered_lint[code]["legacy"] != "true":
            err("LR06", f"lint code {code} equals a rule id ({sc['rule_ids'][code]})")
    reserved_owner = {r["family"]: r["owner_doc"] for r in rows if r["code"].endswith("00") and r["status"] == "reserved"}
    for r in rows:
        if r["legacy"] == "false" and not r["code"].endswith("00") and r["family"] in reserved_owner:
            if r["owner_doc"] != reserved_owner[r["family"]]:
                err("LR08", f"{r['code']}: prefix {r['family']} is reserved for {reserved_owner[r['family']]}, not {r['owner_doc']!r}")
    for doc in sc["shorthand_docs"]:
        err("LR07", f"{doc}: shorthand like `TE02/03` is not allowed; write `TE02`–`TE03` or a range with an en dash")
    return out


def init(root: Path = ROOT, path: str = REGISTRY) -> int:
    target = root / path
    if target.exists():
        raise FileExistsError(f"{path} exists; edit it by hand or delete it first")
    sc = scan(root)
    rows = []
    for code, files in sorted(sc["emitted"].items()):
        rows.append({"code": code, "family": re.sub(r"[-\d].*$", "", code), "owner_doc": "unreviewed", "tool": files[0],
                     "severity_default": "warning", "namespace": "lint", "status": "active", "legacy": "true",
                     "message_summary": ""})
    for prefix, (doc, what) in RESERVED.items():
        rows.append({"code": f"{prefix}00", "family": prefix, "owner_doc": doc, "tool": "(planned)", "severity_default": "warning",
                     "namespace": "lint", "status": "reserved", "legacy": "false",
                     "message_summary": f"prefix reservation: {what}; real codes {prefix}01.. are registered as they are implemented"})
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    return len(rows)


def add_row(root: Path, code: str, owner: str, tool: str, severity: str, summary: str, status: str = "active", legacy: bool = False) -> None:
    """Register one code (the only supported way to add rows, so format and uniqueness are always checked)."""
    rows = load_registry(root)
    if any(r["code"] == code for r in rows):
        raise ValueError(f"{code} is already registered")
    new = {"code": code, "family": re.sub(r"[-\d].*$", "", code), "owner_doc": owner, "tool": tool, "severity_default": severity,
           "namespace": "lint", "status": status, "legacy": "true" if legacy else "false", "message_summary": summary}
    rows.append(new)
    problems = [f for f in check(root, scan(root), rows) if f["severity"] == "error" and code in f["message"] and f["code"] in ("LR02", "LR03", "LR06", "LR08")]
    if problems:
        raise ValueError(problems[0]["message"])
    with (root / REGISTRY).open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("scan", "check", "init", "add"))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--code")
    ap.add_argument("--owner")
    ap.add_argument("--tool")
    ap.add_argument("--severity", default="warning")
    ap.add_argument("--summary", default="")
    ap.add_argument("--status", default="active")
    a = ap.parse_args(argv)
    if a.cmd == "add":
        if not (a.code and a.owner and a.tool):
            ap.error("add needs --code --owner --tool")
        add_row(ROOT, a.code, a.owner, a.tool, a.severity, a.summary, a.status)
        print(f"registered {a.code}")
        return 0
    if a.cmd == "scan":
        sc = scan()
        print(json.dumps(sc, ensure_ascii=False, indent=1) if a.json else
              f"emitted={len(sc['emitted'])} documented={len(sc['documented'])} rule_ids={len(sc['rule_ids'])} shorthand_docs={len(sc['shorthand_docs'])}")
        return 0
    if a.cmd == "init":
        print(f"wrote {init()} rows to {REGISTRY}")
        return 0
    found = check()
    errors = [f for f in found if f["severity"] == "error"]
    for f in found:
        print(f"{f['severity']:7s} {f['code']} {f['message']}", file=sys.stderr if f["severity"] == "error" else sys.stdout)
    print(json.dumps({"ok": not errors, "errors": len(errors)}) if a.json else f"{'OK' if not errors else 'FAIL'}: {len(errors)} error(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
