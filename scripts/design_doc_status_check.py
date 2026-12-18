#!/usr/bin/env python3
"""Design-document status lifecycle and approval records (DES-62 §4.18).

Status vocabulary: draft -> review -> approved -> active -> superseded | deprecated. Legacy spellings `draft-rN`/`active-rN`
are accepted as `draft`/`active` with a revision. A document that has no `## 승인 기록` section is `legacy_unrecorded`
(reported, never a failure): the rules bind documents from the moment they carry a record.

  check   validate every design doc (exit 1 on errors)
  index   write the generated status table (docs/design/STATUS.md); do not edit it by hand
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESIGN_DIR = "video-preproduction-skills/docs/design"
STATUS_FILE = f"{DESIGN_DIR}/STATUS.md"
STATUSES = ("draft", "review", "approved", "active", "superseded", "deprecated")
ALLOWED = {("new", "draft"), ("draft", "review"), ("review", "draft"), ("review", "approved"), ("approved", "active"),
           ("approved", "review"), ("active", "superseded"), ("active", "review")}
STATUS_LINE = re.compile(r"상태:\s*`([a-z0-9\-]+)`")
SECTION = re.compile(r"^##\s+승인 기록\s*$", re.M)
TRANSITION = re.compile(r"`?([a-z0-9\-]+|\(신규\))`?\s*→\s*`?([a-z0-9\-]+)`?")
COMMIT = re.compile(r"\b[0-9a-f]{7,40}\b")
EVIDENCE_DOC = re.compile(r"[A-Za-z0-9_\-./]+(?:acceptance|인수)[A-Za-z0-9_\-./]*\.md|[A-Za-z0-9_\-./]*report[A-Za-z0-9_\-./]*\.md")
SUCCESSOR = re.compile(r"DES-\d+")


def normalize(raw: str) -> tuple[str, int | None]:
    m = re.fullmatch(r"(draft|active)-r(\d+)", raw)
    return (m.group(1), int(m.group(2))) if m else (raw, None)


def parse_records(text: str) -> list[dict]:
    m = SECTION.search(text)
    if not m:
        return []
    rows = []
    for line in text[m.end():].splitlines():
        if line.startswith("## "):
            break
        if line.startswith("|") and not re.match(r"^\|[\s\-|]+\|?$", line) and "날짜" not in line:
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) >= 4:
                t = TRANSITION.search(cells[1])
                rows.append({"date": cells[0], "from": ("new" if t and t.group(1) == "(신규)" else t.group(1)) if t else None,
                             "to": t.group(2) if t else None, "approver": cells[2], "evidence": cells[3],
                             "note": cells[4] if len(cells) > 4 else ""})
    return rows


def check_doc(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    m = STATUS_LINE.search(text)
    raw = m.group(1) if m else None
    status, revision = normalize(raw) if raw else (None, None)
    rec = {"doc": path.name, "status": status, "raw": raw, "revision": revision, "findings": [], "legacy_unrecorded": False}

    def add(code, msg, sev="error"):
        rec["findings"].append({"code": code, "message": msg, "severity": sev})

    if status is None or status not in STATUSES:
        add("DD01", f"unknown or missing status {raw!r} (expected one of {STATUSES})", "warning")
    rows = parse_records(text)
    if not rows and not SECTION.search(text):
        rec["legacy_unrecorded"] = status in ("approved", "active")
        return rec
    transitions = [r for r in rows if r["from"] and r["to"]]
    if status in ("approved", "active") and not transitions:
        add("DD02", f"status {status} but the approval record has no transition rows")
    if transitions:
        last = transitions[-1]
        if status and last["to"] != status:
            add("DD03", f"last recorded transition ends in {last['to']!r} but the document says {status!r}")
        prev = None
        for r in transitions:
            if prev is not None and r["from"] != prev:
                add("DD05", f"record is not continuous: {prev!r} then a row starting at {r['from']!r}")
            if (r["from"], r["to"]) not in ALLOWED and r["to"] != "deprecated":
                add("DD05", f"transition {r['from']} -> {r['to']} is not allowed")
            if r["to"] == "approved" and r["approver"].lower() not in ("user",) and "독립" not in r["evidence"] and "review" not in r["evidence"].lower():
                add("DD07", "approved needs approver `user` or an independent review in the evidence", "warning")
            if r["approver"].lower() == "user" and len(r["evidence"].strip()) < 4:
                add("DD07", "a `user` row needs evidence (a short summary of what was approved)")
            prev = r["to"]
        if last["to"] == "active" and not (COMMIT.search(last["evidence"]) or EVIDENCE_DOC.search(last["evidence"])):
            add("DD04", "active needs evidence: a commit hash or an acceptance/report document link")
        if last["to"] == "superseded" and not SUCCESSOR.search(last["evidence"] + " " + last["note"]):
            add("DD06", "superseded needs the successor document id (DES-nn)")
    return rec


DOC_ID = re.compile(r"문서 ID[:*` ]*\s*`?DES-(\d+[a-z]?)(?:-([A-Z0-9]+(?:-[A-Z0-9]+)*))?")


def doc_id(path: Path) -> tuple[str, str] | None:
    """`(number, suffix)` from the header line `문서 ID: DES-nn[-SUFFIX]`; None when the header has no parsable id."""
    head = "\n".join(path.read_text(encoding="utf-8").splitlines()[:14])
    m = DOC_ID.search(head)
    return (m.group(1), m.group(2) or "") if m else None


def check(root: Path = ROOT) -> dict:
    paths = sorted((root / DESIGN_DIR).glob("[0-9]*.md"))
    docs = [check_doc(p) for p in paths]
    # DD08 (DES-75 §2.4): two documents may share a number only through distinct `-SUFFIX` ids (DES-42 / DES-42-HOME)
    groups: dict[tuple[str, str], list[dict]] = {}
    for path, rec in zip(paths, docs):
        key = doc_id(path)
        if key is not None:
            groups.setdefault(key, []).append(rec)
    for (number, suffix), recs in groups.items():
        if len(recs) > 1:
            label = f"DES-{number}" + (f"-{suffix}" if suffix else "")
            for rec in recs:
                rec["findings"].append({"code": "DD08", "severity": "warning",
                                        "message": f"{label} is used by {len(recs)} documents; give variants a `-SUFFIX` id"})
    return {"docs": docs, "errors": sum(1 for d in docs for f in d["findings"] if f["severity"] == "error"),
            "legacy_unrecorded": [d["doc"] for d in docs if d["legacy_unrecorded"]]}


def index_text(result: dict) -> str:
    lines = ["# 설계 문서 상태 (자동 생성 — 직접 수정 금지)", "",
             "생성: `python3 scripts/design_doc_status_check.py index`", "",
             "| 문서 | 상태 | 원본 표기 | 승인 기록 |", "|---|---|---|---|"]
    for d in result["docs"]:
        rec = "legacy(기록 없음)" if d["legacy_unrecorded"] else ("있음" if not d["findings"] else "점검 필요")
        lines.append(f"| {d['doc']} | {d['status'] or '?'} | `{d['raw'] or '-'}` | {rec} |")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("check", "index"))
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    result = check()
    if a.cmd == "index":
        (ROOT / STATUS_FILE).write_text(index_text(result), encoding="utf-8")
        print(f"wrote {STATUS_FILE}")
        return 0
    if a.json:
        print(json.dumps(result, ensure_ascii=False, indent=1))
    else:
        for d in result["docs"]:
            for f in d["findings"]:
                print(f"{f['severity']:7s} {f['code']} {d['doc']}: {f['message']}", file=sys.stderr if f["severity"] == "error" else sys.stdout)
        print(f"{'OK' if not result['errors'] else 'FAIL'}: {result['errors']} error(s); legacy_unrecorded={len(result['legacy_unrecorded'])}")
    return 1 if result["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
