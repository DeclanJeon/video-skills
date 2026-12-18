#!/usr/bin/env python3
"""Transition grammar check for the board (DES-73 §3.3). Warning mode: it reports, it never blocks.

Reads `04_board/index.csv` (`transition_in`, `transition_out`, `join_relation`, and the optional columns `match_on`, `cut_motive`) against
`film-editor/references/transition-catalog.yaml`.

  TR01 a `transition_in/out` part is not a catalog id or alias (legacy spellings such as hardcut, L-cut, 디졸브 are aliases)
  TR02 the transition is in the catalog's `join_warn` list for the cut's `join_relation`
  TR03 effect transitions are more than `density_guard.max_effect_share` of the cuts (drama, at least `min_cuts` cuts)
  TR04 a transition that needs a matched element has no `match_on`
  TR05 a key-beat cut (turn, reveal, climax, button) or any non-`cut` transition has no valid `cut_motive`
       (only when the board has a `cut_motive` column or the DNT declares `visual_contract: 1`)
  TR06 an ad-only transition is used outside story_mode ad

Usage: transition_grammar_check.py --project ROOT [--json]   (exit 0; 2 when the project is unreadable)
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path
from typing import Any

import yaml

PRE = Path(__file__).resolve().parents[1]
CATALOG = PRE / "film-editor" / "references" / "transition-catalog.yaml"
KEY_FUNCTIONS = {"turn", "reveal", "climax", "button"}
sys.path.insert(0, str(Path(__file__).resolve().parent))


def load_catalog(path: Path | None = None) -> dict[str, Any]:
    data = yaml.safe_load((path or CATALOG).read_text(encoding="utf-8"))
    index: dict[str, str] = {}
    for t in data["transitions"]:
        for name in [t["id"], *t["aliases"]["ad"], *t["aliases"]["legacy"]]:
            index.setdefault(str(name).lower(), t["id"])
    data["_index"] = index
    data["_by_id"] = {t["id"]: t for t in data["transitions"]}
    return data


def normalise(value: str) -> list[str]:
    text = re.sub(r"\(.*?\)", "", value or "")
    return [re.sub(r"\s+", " ", p).strip().lower() for p in re.split(r"[+;,]", text) if p.strip()]


def resolve(part: str, catalog: dict[str, Any]) -> str | None:
    idx = catalog["_index"]
    for cand in (part, part.replace(" ", "_"), part.replace("-", "_"), part.replace("_", " ")):
        if cand in idx:
            return idx[cand]
    return None


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _dnt_contract(project: Path) -> bool:
    for d in ("03_conti", "02_bible", "01_story", "00_brief"):
        for f in sorted((project / d).glob("DNT*.md")) if (project / d).is_dir() else []:
            if re.search(r'"visual_contract"\s*:\s*1\b', f.read_text(encoding="utf-8", errors="replace")):
                return True
    return False


def _beat_functions(project: Path) -> dict[str, str]:
    import story_doc  # noqa: PLC0415

    return {b.id: (b.function or "") for b in story_doc.load_story(project).beats}


def check_board(project: Path, catalog: dict[str, Any] | None = None) -> list[dict[str, str]]:
    project = Path(project)
    catalog = catalog or load_catalog()
    board = project / "04_board" / "index.csv"
    if not board.is_file():
        return []
    with board.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        columns = list(reader.fieldnames or [])
        rows = list(reader)
    index = _read_json(project / "00_brief" / "index.json")
    story_mode = (index.get("story_mode") if isinstance(index, dict) else None) or "drama"
    by_id = catalog["_by_id"]
    out: list[dict[str, str]] = []

    def add(code: str, target: str, message: str) -> None:
        out.append({"code": code, "severity": "warning", "target": target, "message": message})

    check_motive = "cut_motive" in columns or _dnt_contract(project)
    functions = _beat_functions(project) if check_motive else {}
    motives = set(catalog["cut_motives"])
    effect_cuts = 0
    prev_out: list[str] = []
    for row in rows:
        cut = row.get("cut") or "?"
        ids_in, ids_out = [], []
        for col, bucket in (("transition_in", ids_in), ("transition_out", ids_out)):
            for part in normalise(row.get(col) or ""):
                tid = resolve(part, catalog)
                if tid is None:
                    add("TR01", cut, f"{col} part {part!r} is not a catalog id or alias")
                else:
                    bucket.append(tid)
        here = ids_in + ids_out
        join = (row.get("join_relation") or "").strip()
        warn = set(catalog["join_warn"].get(join) or [])
        hit = sorted(warn & set(ids_in + prev_out))
        if hit:
            add("TR02", cut, f"join_relation {join} with transition {', '.join(hit)} is usually a mismatch (DES-48 vs DES-73 join_warn)")
        if any(by_id[t]["effect"] for t in here):
            effect_cuts += 1
        for tid in sorted(set(here)):
            if by_id[tid]["needs_match_on"] and not (row.get("match_on") or "").strip():
                add("TR04", cut, f"{tid} needs `match_on` (the matched element, e.g. 문 손잡이 위치)")
            if by_id[tid]["ad_only"] and story_mode != "ad":
                add("TR06", cut, f"{tid} is an advertising-only transition (story_mode={story_mode})")
        if check_motive:
            beat_ids = re.findall(r"B\d{2}", row.get("beats") or "")
            key = any(functions.get(b) in KEY_FUNCTIONS for b in beat_ids)
            non_cut = any(t != "cut" for t in here)
            motive = (row.get("cut_motive") or "").strip().lower()
            if (key or non_cut) and motive not in motives:
                why = "key-beat cut" if key else "non-cut transition"
                add("TR05", cut, f"{why} needs cut_motive in {sorted(motives)}" + (f" (got {motive!r})" if motive else ""))
        prev_out = ids_out
    guard = catalog["density_guard"]
    if story_mode == "drama" and len(rows) >= int(guard["min_cuts"]) and effect_cuts / len(rows) > float(guard["max_effect_share"]):
        add("TR03", "board", f"effect transitions on {effect_cuts}/{len(rows)} cuts exceed {guard['max_effect_share']:.0%}; effects lose their force when common")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--project", required=True, type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true", help="promote TR01 to error and exit 1 if any error")
    a = ap.parse_args(argv)
    if not a.project.is_dir():
        print(f"error: project directory not found: {a.project}", file=sys.stderr)
        return 2
    findings = check_board(a.project)
    if a.strict:
        for f in findings:
            if f["code"] == "TR01" and f["severity"] == "warning":
                f["severity"] = "error"
    has_err = any(f["severity"] == "error" for f in findings)
    if a.json:
        print(json.dumps({"ok": not has_err, "findings": findings}, ensure_ascii=False, indent=1))
    else:
        for f in findings:
            print(f"{f['severity']:7} {f['code']} {f['target']}: {f['message']}")
        print(f"transition grammar: {len(findings)} finding(s)")
    return 1 if has_err else 0


if __name__ == "__main__":
    sys.exit(main())
