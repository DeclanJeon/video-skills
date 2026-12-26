#!/usr/bin/env python3
"""DES-106 Axis G: Post-Mortem -> Preproduction Automatic Feedback Loop (`PM01`-`PM02`).

Captures postproduction bottlenecks (`09_delivery/postmortem-v1.json`) and deterministically
translates recurring or high-cost defects (>=1.5 hours lost or >=2 occurrences) into
concrete Preproduction constraint rules ready for promotion into `references/craft-rules-ledger.yaml` (DES-95).

Lint codes:
  PM01  info  delivered project has no postmortem-v1.json bottleneck record yet
  PM02  info  recurring/high-cost post bottleneck detected; promote preproduction constraint rule

Usage:
  python3 scripts/postmortem_feedback.py record --project <ROOT> --category hand_inpainting --hours 4.0 --note "..." [--write] [--json]
  python3 scripts/postmortem_feedback.py check --project <ROOT> [--json]
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

POSTMORTEM_REL = "09_delivery/postmortem-v1.json"

CONSTRAINT_CATALOG: dict[str, dict[str, str]] = {
    "hand_inpainting": {
        "target_stage": "P3/P4 (Conti & Board)",
        "preprod_constraint": "Forbid tight close-up multi-hand object interactions; replace with OTS separation or reaction CU + result insert (AC02/OS01).",
    },
    "color_shot_match": {
        "target_stage": "P6 (Video Prompt)",
        "preprod_constraint": "Mandate shared Scene Lock Anchor Block (last 20% of prompt) with fixed Kelvin color temperature and reverse-shot light mirroring.",
    },
    "shorts_caption_ui_overlap": {
        "target_stage": "P4/P5 (Board & Previs)",
        "preprod_constraint": "Keep 9:16 platform safe-zone overlay active from Previs; confine captions/graphics strictly inside bottom 25-35% center band.",
    },
    "face_drift_chaining": {
        "target_stage": "GEN (Production Continuity)",
        "preprod_constraint": "Enforce Anchor Re-injection (AR01) on every >=3rd prev_tail chained clip using Master Character Sheet.",
    },
    "paper_texture_boiling": {
        "target_stage": "P2/P7 (2D Stylized Pipeline)",
        "preprod_constraint": "Remove moving paper grain during AI video gen; composite static hanji/paper Multiply (15-25%) + 12fps posterize in Post.",
    },
    "logo_text_distortion": {
        "target_stage": "P6/P7 (Commercial Pipeline)",
        "preprod_constraint": "Generate blank clean packaging in I2V and lock real vector logo/label via Post planar tracking.",
    },
}


def record_postmortem(
    project: Path,
    *,
    bottlenecks: list[dict[str, Any]],
    write: bool = True,
) -> dict[str, Any]:
    """Record postproduction bottlenecks and synthesize next-project preproduction constraints."""
    root = project.resolve()
    dest = root / POSTMORTEM_REL
    existing: list[dict[str, Any]] = []
    if dest.is_file():
        try:
            old = json.loads(dest.read_text(encoding="utf-8"))
            if isinstance(old, dict) and isinstance(old.get("bottlenecks"), list):
                existing = list(old["bottlenecks"])
        except (OSError, json.JSONDecodeError):
            pass

    for b in bottlenecks:
        existing.append({
            "category": str(b.get("category") or "other").strip().lower(),
            "hours_spent": round(float(b.get("hours_spent") or 0.0), 2),
            "occurrences": int(b.get("occurrences") or 1),
            "note": str(b.get("note") or "").strip(),
            "recorded_at": datetime.now(timezone.utc).isoformat(),
        })

    promotions: list[dict[str, Any]] = []
    seen_cats: set[str] = set()
    for item in existing:
        cat = item["category"]
        if cat in seen_cats:
            continue
        tot_h = sum(x["hours_spent"] for x in existing if x["category"] == cat)
        tot_occ = sum(x["occurrences"] for x in existing if x["category"] == cat)
        if tot_h >= 1.5 or tot_occ >= 2:
            seen_cats.add(cat)
            tpl = CONSTRAINT_CATALOG.get(cat) or {
                "target_stage": "P4/P6 (Preproduction)",
                "preprod_constraint": f"Add preproduction guard preventing recurring `{cat}` defect ({item['note']}).",
            }
            promotions.append({
                "category": cat,
                "total_hours": round(tot_h, 2),
                "total_occurrences": tot_occ,
                "target_stage": tpl["target_stage"],
                "next_project_constraint": tpl["preprod_constraint"],
                "promote_to": "references/craft-rules-ledger.yaml",
            })

    doc: dict[str, Any] = {
        "format": "postmortem-feedback/1",
        "doc": "DES-106",
        "project": root.name,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "bottleneck_count": len(existing),
        "bottlenecks": existing,
        "promotion_candidates": promotions,
    }
    if write:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        doc["written_path"] = str(dest)
    return doc


def check_postmortem(project: Path) -> dict[str, Any]:
    """Check whether postmortem is recorded (PM01) and whether promotion candidates exist (PM02)."""
    root = project.resolve()
    dest = root / POSTMORTEM_REL
    if not dest.is_file():
        return {
            "format": "postmortem-check/1",
            "present": False,
            "promotion_count": 0,
            "findings": [{
                "code": "PM01",
                "severity": "info",
                "target": POSTMORTEM_REL,
                "message": "No 09_delivery/postmortem-v1.json recorded yet; log major bottlenecks to close the preproduction feedback loop",
            }],
        }
    doc = json.loads(dest.read_text(encoding="utf-8"))
    promos = doc.get("promotion_candidates") or []
    findings: list[dict[str, str]] = []
    for pr in promos:
        findings.append({
            "code": "PM02",
            "severity": "info",
            "target": str(pr.get("category") or "rule"),
            "message": f"Promote `{pr.get('category')}` ({pr.get('total_hours')}h) to {pr.get('promote_to')}: {pr.get('next_project_constraint')}",
        })
    return {
        "format": "postmortem-check/1",
        "present": True,
        "bottleneck_count": int(doc.get("bottleneck_count") or 0),
        "promotion_count": len(promos),
        "promotion_candidates": promos,
        "findings": findings,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    pr = sub.add_parser("record")
    pr.add_argument("--project", type=Path, required=True)
    pr.add_argument("--category", required=True)
    pr.add_argument("--hours", type=float, default=1.0)
    pr.add_argument("--occurrences", type=int, default=1)
    pr.add_argument("--note", default="")
    pr.add_argument("--json", action="store_true", dest="as_json")
    pc = sub.add_parser("check")
    pc.add_argument("--project", type=Path, required=True)
    pc.add_argument("--json", action="store_true", dest="as_json")
    args = ap.parse_args(argv)
    if args.cmd == "record":
        res = record_postmortem(
            args.project,
            bottlenecks=[{"category": args.category, "hours_spent": args.hours, "occurrences": args.occurrences, "note": args.note}],
            write=True,
        )
    else:
        res = check_postmortem(args.project)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
