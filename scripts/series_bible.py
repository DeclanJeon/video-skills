#!/usr/bin/env python3
"""Series continuity + reference-plan validators (warning mode).

series-bible.json (project root): cross-episode continuity ledger.
  {"series": str,
   "entities": [{"id": "CHR-01", "name": ..., "aliases": [...]} | "LOC-01" | ...],
   "final_episode": "EP06", "season_carryover": ["EPQ-02"],
   "fixed_terms": {"canonical": ["alias", ...]},
   "forbidden_changes": [{"entity": "CHR-01", "forbidden_state": "dead"[, "axis": ...]}],
   "open_questions": [{"id": "EPQ-01", "opened_ep": "EP01", "answered_ep": null}],
   "foreshadow": [{"id": "FS-01", "planted_ep": "EP01", "payoff_ep": null, "status": "planted"}],
   "episodes": [{"id": "EP01", "events": [...], "cliffhanger": str, "hook_type": "H1",
                 "season": 1, "gap_days": 7, "recap_required": bool,
                 "state_start": {axis: [entry, ...]},
                 "state_delta": {"knowledge": [{"entity": "audience", "fact": "...",
                                                "audience_only": true, "keywords": [...]}],
                                 "possession": [{"entity": "PRP-01", "holder": "CHR-01"}],
                                 "location_state": [{"entity": "LOC-01", "state": "burned"}],
                                 "appearance": [{"entity": "CHR-01", "state": "WRD-02"}],
                                 "relationship": [{"entity": "CHR-01", "with": "CHR-02",
                                                   "state": "estranged"}],
                                 "memo": "free notes"},
                 "dialogue": [{"speaker": "CHR-01", "text": "..."}]}]}
  A state entry may carry "event": the causal basis that makes an otherwise
  unexplained reversal pass.  Legacy free-form state_changes /
  forbidden_changes strings are read as warnings, never force-migrated.

Serial verdict: derived from episode_structure (serial_episode|compilation)
in 00_brief/GPR.json or 00_brief/index.json; `pin-serial` writes it back to
00_brief/index.json with its basis (manual override needs --reason).  A
serial project without series-bible.json warns; it never blocks creation.
Single/anthology projects are unchecked.

reference-plan.json (project root, optional): as before.

CLI:
  series_bible.py [check] PROJECT [--json] [--strict]
  series_bible.py pin-serial PROJECT [--override true|false --reason TEXT]
  series_bible.py draft --board 04_board/index.csv [--series NAME] [--out FILE]
Exit: 0 ok/warnings only, 1 errors (or warnings under --strict), 2 usage.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

_PRE_SCRIPTS = Path(__file__).resolve().parents[1] / "video-preproduction-skills" / "scripts"
if str(_PRE_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_PRE_SCRIPTS))
import serial_continuity as sc  # noqa: E402

__all__ = ["lint_series_bible", "lint_reference_plan", "check_series_bible",
           "derive_serial", "pin_serial", "main"]

derive_serial = sc.derive_serial
pin_serial = sc.pin_serial


def check_series_bible(project: Path) -> dict:
    """Full report: serial verdict, findings (error|warning), badges, review queue, plus optional DES-104 narrative graph."""
    report = sc.check_project_bible(Path(project))
    try:
        import narrative_arc_engine as nae  # noqa: PLC0415

        na_res = nae.check_project(Path(project))
        if na_res.get("present"):
            report["narrative_graph"] = na_res
            for f in na_res.get("findings") or []:
                if f.get("severity") in ("error", "warning"):
                    report["findings"].append({
                        "kind": f["code"].lower(),
                        "severity": f["severity"],
                        "entity": f["target"],
                        "message": f"[{f['code']}] {f['message']}",
                    })
    except Exception:
        pass
    return report


def lint_series_bible(project: Path) -> list[str]:
    """Backward-compatible error list; continuity problems are warnings and
    live in check_series_bible(), so they never block creation."""
    report = check_series_bible(project)
    return [f"series-bible: {f['message']}" for f in report["findings"]
            if f["severity"] == "error"]


def lint_reference_plan(project: Path) -> list[str]:
    path = Path(project) / "reference-plan.json"
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        return [f"reference-plan.json unreadable: {error}"]
    errors = []
    if not data.get("reference_url"):
        errors.append("reference-plan: missing reference_url")
    analysis = data.get("analysis") or {}
    for key in ("pacing", "hook", "structure"):
        if not analysis.get(key):
            errors.append(f"reference-plan: analysis.{key} required before planning from a reference")
    if not data.get("keep") and not data.get("change"):
        errors.append("reference-plan: must state what to keep or what to change")
    return errors


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd")
    p_check = sub.add_parser("check")
    p_check.add_argument("project", type=Path)
    p_check.add_argument("--strict", action="store_true", help="warnings also fail")
    p_pin = sub.add_parser("pin-serial")
    p_pin.add_argument("project", type=Path)
    p_pin.add_argument("--override", choices=("true", "false"))
    p_pin.add_argument("--reason")
    p_draft = sub.add_parser("draft")
    p_draft.add_argument("--board", required=True, type=Path)
    p_draft.add_argument("--series", default="")
    p_draft.add_argument("--out", type=Path, help="write draft here (refuses to overwrite)")
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] not in ("check", "pin-serial", "draft", "-h", "--help"):
        argv.insert(0, "check")  # legacy: series_bible.py PROJECT
    args = parser.parse_args(argv)

    if args.cmd == "pin-serial":
        try:
            verdict = pin_serial(args.project,
                                 override=None if args.override is None else args.override == "true",
                                 reason=args.reason)
        except ValueError as error:
            print(json.dumps({"ok": False, "error": str(error)}, ensure_ascii=False))
            return 2
        print(json.dumps({"ok": True, **verdict}, ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "draft":
        with args.board.open(newline="", encoding="utf-8-sig") as stream:
            rows = list(csv.DictReader(stream))
        draft = sc.draft_bible_from_board(rows, series=args.series)
        if args.out:
            if args.out.exists():
                print(json.dumps({"ok": False, "error": f"refusing to overwrite {args.out}"},
                                 ensure_ascii=False))
                return 2
            args.out.write_text(json.dumps(draft, ensure_ascii=False, indent=2) + "\n",
                                encoding="utf-8")
            print(json.dumps({"ok": True, "out": str(args.out),
                              "episodes": [e["id"] for e in draft["episodes"]]},
                             ensure_ascii=False))
        else:
            print(json.dumps(draft, ensure_ascii=False, indent=2))
        return 0

    project = args.project
    if project is None:
        parser.error("project is required (or use pin-serial / draft)")
    report = check_series_bible(project)
    ref_errors = lint_reference_plan(project)
    errors = [f["message"] for f in report["findings"] if f["severity"] == "error"] + ref_errors
    warnings = [f for f in report["findings"] if f["severity"] == "warning"]
    payload = {"ok": not errors, "errors": errors, "warnings": warnings,
               "serial": report["serial"], "bible_present": report["bible_present"],
               "badges": report["badges"], "review_queue": report["review_queue"]}
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    if errors or (getattr(args, "strict", False) and warnings):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
