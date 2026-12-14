#!/usr/bin/env python3
"""Prop symbol design checks (DES-62 §4.11). Design-stage only: props are never detected in generated video.

PRP carries an optional `## symbol` JSON block:
  {"meaning": "...", "prop_kind": "ring", "motif_id": "MOT-01"?, "introduced_cut": "S01-C03", "readable_cuts": ["S01-C03"],
   "transformations": [{"cut": "S01-C09", "state": "broken", "meaning_shift": "..."}], "payoff_cut": "S01-C14",
   "audio_link": {"sfx": "...", "mus_motif": "..."}?, "cultural_note": "..."}

  PS01  introduced/readable exposure missing or not before the payoff cut (at least MIN_PRIOR_EXPOSURES earlier readable cut)
  PS02  the payoff cut is wider than `readable_shot_min` or shorter than `readable_duration_s` of the prop kind
  PS03  the prop's state changes on the board (`props_state` column) with no matching `transformations` entry
  PS04  `audio_link.mus_motif` is not among the known score motifs (only checked when the motif list is given)

The meanings in `prop-symbol-matrix.csv` are candidates; a row without culture notes is `unverified` and never suggested.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
MATRIX = Path(__file__).resolve().parents[1] / "production-designer/references/prop-symbol-matrix.csv"
MIN_PRIOR_EXPOSURES = 1          # starting value (hypothesis): the payoff prop must have been readable at least once earlier
SIZE_ORDER = ["macro", "ecu", "cu", "mcu", "ms", "fs", "ws", "ews"]
CUT = re.compile(r"^S\d+-C\d+$")


def load_matrix(path: Path = MATRIX) -> dict[str, dict]:
    with path.open(newline="", encoding="utf-8") as f:
        return {r["prop_kind"]: r for r in csv.DictReader(f)}


def verified(row: dict) -> bool:
    return bool(row.get("culture_notes", "").strip())


def candidates(prop_kind: str, matrix: dict[str, dict] | None = None) -> dict | None:
    """Candidate meanings for a prop kind: None when unknown or when the row has no culture notes (then unverified)."""
    row = (matrix or load_matrix()).get(prop_kind)
    if row is None or not verified(row):
        return None
    return {"meanings": row["common_meanings"].split("|") if "|" in row["common_meanings"] else [row["common_meanings"]], "culture_notes": row["culture_notes"],
            "cliche_risk": row["cliche_risk"], "status": "candidate", "confidence": row["confidence"]}


def validate_symbol(data: dict) -> list[str]:
    errs = []
    for k in ("meaning", "introduced_cut", "payoff_cut"):
        if not str(data.get(k) or "").strip():
            errs.append(f"symbol.{k} is required")
    for k in ("introduced_cut", "payoff_cut"):
        if data.get(k) and not CUT.match(str(data[k])):
            errs.append(f"symbol.{k} must look like S01-C03")
    rc = data.get("readable_cuts", [])
    if not isinstance(rc, list) or any(not CUT.match(str(c)) for c in rc):
        errs.append("symbol.readable_cuts must be a list of cut ids")
    tr = data.get("transformations", [])
    if not isinstance(tr, list):
        errs.append("symbol.transformations must be a list")
    else:
        for i, t in enumerate(tr):
            if not isinstance(t, dict) or not CUT.match(str(t.get("cut", ""))) or not str(t.get("state") or "").strip():
                errs.append(f"symbol.transformations[{i}] needs cut and state")
    if "prop_kind" in data and data["prop_kind"] not in load_matrix():
        errs.append(f"symbol.prop_kind {data['prop_kind']!r} is not in the convention table (leave it out to skip kind-based checks)")
    return errs


def _order(rows: list[dict]) -> dict[str, int]:
    return {r["cut"]: i for i, r in enumerate(rows)}


def check_board(rows: list[dict], symbols: dict[str, dict], matrix: dict[str, dict] | None = None, known_motifs: set[str] | None = None) -> list[dict]:
    matrix = matrix or load_matrix()
    pos = _order(rows)
    by_cut = {r["cut"]: r for r in rows}
    out: list[dict] = []
    for prp, sym in symbols.items():
        if validate_symbol(sym):
            out.append({"code": "PS01", "severity": "info", "prop": prp, "message": f"{prp}: symbol block invalid ({'; '.join(validate_symbol(sym))}): checks skipped"})
            continue
        payoff = sym["payoff_cut"]
        if payoff not in pos:
            out.append({"code": "PS01", "severity": "warning", "prop": prp, "message": f"{prp}: payoff_cut {payoff} is not on the board"})
            continue
        prior = [c for c in [sym["introduced_cut"], *sym.get("readable_cuts", [])] if c in pos and pos[c] < pos[payoff]]
        if len(set(prior)) < MIN_PRIOR_EXPOSURES:
            out.append({"code": "PS01", "severity": "warning", "prop": prp, "message": f"{prp}: no introduction or readable exposure before the payoff cut {payoff}"})
        row = matrix.get(sym.get("prop_kind", ""))
        if row:
            r = by_cut[payoff]
            size = (r.get("shot_size") or "").strip().lower()
            if size in SIZE_ORDER and SIZE_ORDER.index(size) > SIZE_ORDER.index(row["readable_shot_min"]):
                out.append({"code": "PS02", "severity": "warning", "prop": prp, "message": f"{prp}: payoff cut {payoff} is {size}, a {sym['prop_kind']} needs {row['readable_shot_min']} or tighter to read"})
            try:
                dur = float(r["t_end"]) - float(r["t_start"])
                if dur < float(row["readable_duration_s"]):
                    out.append({"code": "PS02", "severity": "warning", "prop": prp, "message": f"{prp}: payoff cut {payoff} lasts {dur:g}s, under the {row['readable_duration_s']}s a {sym['prop_kind']} needs to read"})
            except (KeyError, ValueError):
                pass
        motif = (sym.get("audio_link") or {}).get("mus_motif")
        if known_motifs is not None and motif and motif not in known_motifs:
            out.append({"code": "PS04", "severity": "info", "prop": prp, "message": f"{prp}: mus_motif {motif} is not in the score map"})
        out += _state_changes(prp, sym, rows)
    return out


def _state_changes(prp: str, sym: dict, rows: list[dict]) -> list[dict]:
    declared = {t["cut"] for t in sym.get("transformations", [])}
    out, last = [], None
    for r in rows:
        states = dict(kv.split("=", 1) for kv in (r.get("props_state") or "").split(";") if "=" in kv)
        if prp not in states:
            continue
        if last is not None and states[prp] != last and r["cut"] not in declared:
            out.append({"code": "PS03", "severity": "warning", "prop": prp, "cut": r["cut"], "message": f"{prp}: state changes {last!r} -> {states[prp]!r} at {r['cut']} with no `transformations` entry"})
        last = states[prp]
    return out


def read_symbols(prp_texts: dict[str, str]) -> dict[str, dict]:
    import bible_blocks
    out = {}
    for prp, text in prp_texts.items():
        try:
            data = bible_blocks.extract(text, "symbol")
        except ValueError:
            continue
        if data is not None:
            out[prp] = data
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("check"); p.add_argument("--board", type=Path, required=True); p.add_argument("--prp", type=Path, nargs="+", required=True, help="PRP-nn.md files")
    p = sub.add_parser("candidates"); p.add_argument("prop_kind")
    a = ap.parse_args(argv)
    if a.cmd == "candidates":
        print(json.dumps(candidates(a.prop_kind), ensure_ascii=False, indent=1))
        return 0
    with a.board.open(newline="", encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f) if (r.get("cut") or "").strip()]
    syms = read_symbols({m.group(0): p.read_text(encoding="utf-8") for p in a.prp if (m := re.search(r"PRP-\d+", p.name))})
    found = check_board(rows, syms)
    print("\n".join(f"{f['severity']} {f['code']} {f['message']}" for f in found) or "OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
