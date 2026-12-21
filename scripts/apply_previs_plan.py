#!/usr/bin/env python3
"""Apply a previs plan to the board (DES-60 §5.5). Director-only single writer; dry-run by default.

Only `required` and `recommended` cuts whose camera spec is ready are patched, and only the two board fields
`render_mode` and `previs_ref`. `risk_review`, `unsupported` and `not_needed` cuts are never touched, no risk is
accepted and nothing is generated or spent. A stale plan (inputs changed since it was written) is refused.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "video-preproduction-skills" / "scripts")]

from previs_v2v import planner  # noqa: E402

APPLICABLE = ("required", "recommended")


def compute(project: Path, *, host: str | None = None) -> dict:
    """Re-plan, compare to the written plan, and list exactly which board cells would change."""
    project = Path(project)
    fresh = planner.plan_project(project, host=host)
    written_path = project / "04_board" / "previs" / planner.PLAN_NAME
    stale = False
    if written_path.is_file():
        stale = json.loads(written_path.read_text(encoding="utf-8")).get("plan_sha256") != fresh["plan_sha256"]
    with (project / "04_board" / "index.csv").open(newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    by_cut = {r["cut"].strip(): r for r in rows}
    changes, skipped = [], []
    for cut in fresh["cuts"]:
        patch = cut["board_patch"]
        if cut["verdict"] not in APPLICABLE or not patch:
            if cut["verdict"] in ("risk_review", "unsupported") or cut.get("requires"):
                skipped.append({"cut": cut["cut"], "verdict": cut["verdict"], "why": "; ".join(cut["reasons"][-2:])})
            continue
        if "camera_spec" in cut["requires"]:
            skipped.append({"cut": cut["cut"], "verdict": cut["verdict"], "why": "camera spec is not confirmed yet (previs_ref needs a CAM-nn@vN spec)"})
            continue
        row = by_cut[cut["cut"]]
        for field, value in patch.items():
            if (row.get(field) or "").strip() != value:
                changes.append({"cut": cut["cut"], "field": field, "from": (row.get(field) or "").strip(), "to": value})
    return {"plan_sha256": fresh["plan_sha256"], "stale_written_plan": stale, "changes": changes, "skipped": skipped}


def apply(project: Path, *, host: str | None = None, write: bool = False, lint=None, require_written: bool = False) -> dict:
    project = Path(project)
    result = compute(project, host=host)
    written_path = project / "04_board" / "previs" / planner.PLAN_NAME
    if write and require_written and not written_path.is_file():
        return {**result, "applied": False, "error": "written previs plan missing: run planner with --write and review it before --apply"}
    if result["stale_written_plan"]:
        return {**result, "applied": False, "error": "written previs plan is stale: re-run the planner with --write, review it, then apply"}
    if not result["changes"] or not write:
        return {**result, "applied": False}
    path = project / "04_board" / "index.csv"
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        fields = list(reader.fieldnames or [])
        rows = list(reader)
    original = path.read_bytes()
    for field in {c["field"] for c in result["changes"]} - set(fields):
        fields.append(field)
    for change in result["changes"]:
        next(r for r in rows if r["cut"].strip() == change["cut"])[change["field"]] = change["to"]
    with path.open("w", newline="", encoding="utf-8") as stream:
        w = csv.DictWriter(stream, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    if lint is not None:
        findings = [f for f in lint(project) if f.get("severity", "error") == "error"]
        if findings:
            path.write_bytes(original)       # never leave a board that fails lint
            return {**result, "applied": False, "error": "board lint failed after patch; reverted", "lint": findings[:5]}
    return {**result, "applied": True}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project", type=Path, required=True)
    ap.add_argument("--host")
    ap.add_argument("--apply", action="store_true", help="write the board (default: dry run)")
    ap.add_argument("--require-written", action="store_true", help="refuse --apply unless previs-plan-v1.json exists on disk")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    from index_lint import lint_project  # noqa: PLC0415
    result = apply(a.project, host=a.host, write=a.apply, lint=lambda p: lint_project(p, "board"), require_written=a.require_written)
    print(json.dumps(result, indent=1, ensure_ascii=False) if a.json else
          f"{'applied' if result['applied'] else 'dry-run'}: {len(result['changes'])} change(s), {len(result['skipped'])} skipped"
          + (f"\nERROR: {result['error']}" if result.get("error") else ""))
    return 1 if result.get("error") else 0


if __name__ == "__main__":
    raise SystemExit(main())
