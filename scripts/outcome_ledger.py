#!/usr/bin/env python3
"""Outcome ledger (DES-61 D6): one JSON line per reviewed take, joining the rules that shaped it with what was observed and what the reviewer decided.

Append-only JSONL at `04_board/direction/outcome-ledger.jsonl`. No personal data and no original media paths: a record that carries a path, URL, e-mail or a
forbidden key is refused, not scrubbed. A take is written once per (take_id, revision).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

LEDGER = "04_board/direction/outcome-ledger.jsonl"
VERDICTS = ("accepted", "conditional", "rejected")
REQUIRED = ("take_id", "revision", "cut", "model", "genre", "project_id", "rule_ids", "reviewer_verdict")
FORBIDDEN_KEYS = {"path", "file", "video", "url", "email", "reviewer", "reviewer_name", "author", "username", "channel_id"}
PATHLIKE = re.compile(r"(^|[\s\"'])(/[\w.-]+/|[A-Za-z]:\\|https?://|www\.)|[\w.+-]+@[\w-]+\.[\w.]+|\.(mp4|mov|mkv|wav|mp3|webm)\b", re.I)


def _walk(value, key=""):
    if isinstance(value, dict):
        for k, v in value.items():
            yield from _walk(v, k)
    elif isinstance(value, list):
        for v in value:
            yield from _walk(v, key)
    else:
        yield key, value


def validate(rec: dict) -> list[str]:
    errs = [f"missing {k}" for k in REQUIRED if k not in rec or rec[k] in (None, "")]
    if rec.get("reviewer_verdict") not in VERDICTS:
        errs.append(f"reviewer_verdict must be one of {VERDICTS}")
    if not isinstance(rec.get("rule_ids", []), list):
        errs.append("rule_ids must be a list")
    if not isinstance(rec.get("revision", 0), int) or isinstance(rec.get("revision"), bool):
        errs.append("revision must be an integer")
    if "regenerations" in rec and (not isinstance(rec["regenerations"], int) or rec["regenerations"] < 0):
        errs.append("regenerations must be a non-negative integer")
    for k, v in _walk(rec):
        if k in FORBIDDEN_KEYS:
            errs.append(f"field {k!r} is not allowed (no personal data or media paths in the ledger)")
        if isinstance(v, str) and PATHLIKE.search(v):
            errs.append(f"value of {k!r} looks like a path, URL, e-mail or media file name")
    return errs


def key(rec: dict) -> tuple:
    return rec["take_id"], rec["revision"]


def read(project: Path) -> list[dict]:
    p = Path(project) / LEDGER
    if not p.is_file():
        return []
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


def append(project: Path, rec: dict) -> str:
    """'appended' or 'duplicate'. Raises ValueError for an invalid record (nothing is written)."""
    errs = validate(rec)
    if errs:
        raise ValueError("; ".join(errs))
    if any(key(r) == key(rec) for r in read(project)):
        return "duplicate"
    p = Path(project) / LEDGER
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")
    return "appended"


def from_review(review: dict, comparison: dict | None = None, observations: dict | None = None, **ctx) -> dict:
    """Build a record from a take-reviewer result and the D5 comparison. `ctx` supplies model, genre, project_id, rule_ids, cut, emotion_id, length_class."""
    obs = {}
    for metric, o in (observations or {}).items():
        obs[metric] = None if o.get("status") == "unmeasured" else o.get("value")
    rec = {"take_id": review["take_id"], "revision": review.get("revision", 1), "reviewer_verdict": review["verdict"],
           "reported_defects": list(review.get("reported_defects", [])), "regenerations": int(review.get("regenerations", 0)),
           "observed": obs, "expected": (comparison or {}).get("expect", {}),
           "mismatch_codes": sorted({m["code"] for m in (comparison or {}).get("mismatches", [])}), **ctx}
    return rec


def summary(project: Path) -> dict | None:
    recs = read(project)
    if not recs:
        return None
    n = len(recs)
    return {"takes": n, "rejected": sum(1 for r in recs if r["reviewer_verdict"] == "rejected"), "advisory": True,
            "note": "counts only; thresholds and rule promotion need the pre-registered minimum n (references/calibration-plan.yaml)"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("append"); p.add_argument("--project", type=Path, required=True); p.add_argument("--record", type=Path, required=True)
    p = sub.add_parser("summary"); p.add_argument("--project", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.cmd == "append":
        print(append(a.project, json.loads(a.record.read_text(encoding="utf-8"))))
    else:
        print(json.dumps(summary(a.project), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
