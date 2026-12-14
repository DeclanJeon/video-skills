#!/usr/bin/env python3
"""Direction gate (DES-61 §5): do dialogue cuts carry an emotion, and is the compiled direction packet current?

  DG01  a dialogue cut has neither `emotion_id` nor `emotion_tag`
  DG02  the direction packet is older than its inputs (board, matrices, CHR/ENV/LOC)

Mode comes from CP2_DIRECTION=off|warning|on (default warning). Only `on` on a dialogue route (R-LIVE, R-HYBRID) makes a
finding an error; other routes only warn. A waiver file (04_board/direction/waiver.json) or a project created before
`legacy_before` turns findings into `info` so existing projects are never broken by introducing the gate.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import direction_compile as dc  # noqa: E402

DIALOGUE_ROUTES = ("R-LIVE", "R-HYBRID")
WAIVER = "04_board/direction/waiver.json"


def _route(project: Path) -> str | None:
    p = project / "00_brief/GPR.json"
    try:
        return json.loads(p.read_text(encoding="utf-8")).get("route") if p.is_file() else None
    except ValueError:
        return None


def waiver(project: Path) -> dict | None:
    p = project / WAIVER
    if p.is_file():
        try:
            w = json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            return None
        if w.get("reason") and w.get("approved_by"):
            return {"kind": "waiver", **w}
    return None


def legacy_waiver(project: Path, legacy_before: str | None) -> dict | None:
    if not legacy_before:
        return None
    h = project / "04_board/index-header.json"
    try:
        created = json.loads(h.read_text(encoding="utf-8")).get("created") if h.is_file() else None
    except ValueError:
        created = None
    if created and str(created) < legacy_before:
        return {"kind": "legacy_before", "legacy_before": legacy_before, "created": created}
    return None


def evaluate(project: Path, route: str | None = None, legacy_before: str | None = None) -> dict:
    project = Path(project)
    m = dc.mode()
    if m == "off":
        return {"mode": "off", "route": route, "findings": [], "waived": None}
    route = route or _route(project)
    with (project / "04_board/index.csv").open(newline="", encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f) if (r.get("cut") or "").strip()]
    w = waiver(project) or legacy_waiver(project, legacy_before)
    base = "error" if (m == "on" and route in DIALOGUE_ROUTES) else "warning"
    sev = "info" if w else base
    findings = []
    if route in DIALOGUE_ROUTES or route in ("R-NARRATION", "R-WEBTOON-SHORTS", "R-STILLS", "R-REMIX-SHORTS"):
        for r in rows:
            if re.search(r"\bD\d{3}\b", r.get("dialogue") or "") and not (r.get("emotion_id") or "").strip() and not (r.get("emotion_tag") or "").strip():
                findings.append({"code": "DG01", "severity": sev if route in DIALOGUE_ROUTES else "warning", "cut": r["cut"],
                                 "message": f"{r['cut']}: dialogue cut has no emotion_id (or emotion_tag)"})
    packet_path = project / dc.PACKET
    if packet_path.is_file():
        stored = json.loads(packet_path.read_text(encoding="utf-8")).get("inputs_sha256")
        if stored != dc.inputs_digest(project, rows):
            findings.append({"code": "DG02", "severity": sev, "message": "direction packet is stale: inputs changed after it was compiled; recompile"})
    return {"mode": m, "route": route, "findings": findings, "waived": w}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", type=Path, required=True)
    ap.add_argument("--legacy-before")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    res = evaluate(a.project, legacy_before=a.legacy_before)
    errors = [f for f in res["findings"] if f["severity"] == "error"]
    print(json.dumps(res, ensure_ascii=False, indent=1) if a.json else "\n".join(f"{f['severity']} {f['code']} {f['message']}" for f in res["findings"]) or f"OK (mode {res['mode']})")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
