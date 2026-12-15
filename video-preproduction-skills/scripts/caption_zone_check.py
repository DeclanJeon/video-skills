#!/usr/bin/env python3
"""Caption safe-zone checks (DES-62 §4.3).

  CZ01  a caption box enters a platform UI hard zone, or its position contradicts the declared `caption_layout`
  CZ02  the project has captions but declares no `caption_layout` (and no safe zone is chosen)
  CZ03  a cut marked `silent_readable` has dialogue that no caption cue covers

Zones are only used when their status is `verified`; an unverified platform gets an info finding, never a violation.
Boxes are (x0, y0, x1, y1) in pixels of a frame of the given size.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import yaml

ZONES = Path(__file__).resolve().parents[2] / "references" / "caption-safe-zones.yaml"


def load_zones(path: Path = ZONES) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def validate_zones(zones: dict) -> list[str]:
    """E1-3: every platform value carries source, verified_at, confidence and a status. `verified` needs a verification date and an evidence card id;
    an `unverified` value must not carry a verification date (a date would read as a verification that never happened)."""
    errs: list[str] = []
    for name, p in zones.get("platforms", {}).items():
        for k in ("status", "source", "verified_at", "confidence"):
            if k not in p:
                errs.append(f"{name}: missing {k}")
        if p.get("status") == "verified" and not (p.get("verified_at") and p.get("evidence_card")):
            errs.append(f"{name}: verified needs verified_at and an evidence_card")
        if p.get("status") == "verified" and p.get("evidence_card"):
            sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
            import evidence_card_check  # noqa: PLC0415
            if not evidence_card_check.is_citable(p["evidence_card"]):
                errs.append(f"{name}: evidence card {p['evidence_card']} is missing or not citable")
        if p.get("status") == "unverified" and p.get("verified_at"):
            errs.append(f"{name}: unverified value carries a verification date")
        if p.get("status") not in ("verified", "unverified"):
            errs.append(f"{name}: status must be verified or unverified")
        hard = p.get("hard")
        if hard is not None and any(not isinstance(hard.get(k), (int, float)) or not 0 <= hard[k] < 100 for k in ("top_pct", "bottom_pct", "right_pct") + (("left_pct",) if "left_pct" in hard else ())):
            errs.append(f"{name}: hard zones must be percentages in [0, 100)")
    return errs


def check_boxes(boxes: list[tuple[float, float, float, float]], size: tuple[int, int], platform: str, layout: str | None = None, zones: dict | None = None) -> list[dict]:
    zones = zones or load_zones()
    w, h = size
    out: list[dict] = []
    plat = zones["platforms"].get(platform)
    if plat is None:
        return [{"code": "CZ01", "severity": "info", "message": f"unknown platform {platform!r}; known: {sorted(zones['platforms'])}"}]
    hard = plat.get("hard")
    if plat.get("status") != "verified" or not hard:
        out.append({"code": "CZ01", "severity": "info", "message": f"{platform} zone not confirmed (status {plat.get('status')}): no violation can be reported"})
    else:
        top, bottom, right = hard["top_pct"] / 100 * h, h - hard["bottom_pct"] / 100 * h, w - hard["right_pct"] / 100 * w
        left = hard.get("left_pct", 0) / 100 * w
        for i, (x0, y0, x1, y1) in enumerate(boxes):
            if y0 < top or y1 > bottom or x1 > right or x0 < left:
                out.append({"code": "CZ01", "severity": "warning", "box": i, "message": f"caption box {i} enters the {platform} UI zone (top {hard['top_pct']}%, bottom {hard['bottom_pct']}%, right {hard['right_pct']}%, left {hard.get('left_pct', 0)}%)"})
    if layout:
        spec = zones["layouts"].get(layout)
        if spec is None:
            out.append({"code": "CZ01", "severity": "warning", "message": f"unknown caption_layout {layout!r}; expected one of {sorted(zones['layouts'])}"})
        elif spec.get("centre_y"):
            lo, hi = spec["centre_y"]
            for i, (x0, y0, x1, y1) in enumerate(boxes):
                cy = (y0 + y1) / 2 / h
                if not lo <= cy <= hi:
                    out.append({"code": "CZ01", "severity": "warning", "box": i, "message": f"caption box {i} is centred at {cy:.2f} of the height but layout {layout!r} expects {lo:g}-{hi:g}"})
    return out


def check_declaration(header: dict, has_captions: bool, zones: dict | None = None) -> list[dict]:
    zones = zones or load_zones()
    if not has_captions:
        return []
    layout = (header.get("caption_layout") or "").strip()
    if not layout:
        return [{"code": "CZ02", "severity": "warning", "message": f"captions exist but index-header declares no caption_layout (one of {sorted(zones['layouts'])})"}]
    if layout not in zones["layouts"]:
        return [{"code": "CZ02", "severity": "warning", "message": f"caption_layout {layout!r} is not one of {sorted(zones['layouts'])}"}]
    return []


def check_silent_readable(rows: list[dict], cue_dialogue_ids: set[str]) -> list[dict]:
    out = []
    for r in rows:
        if str(r.get("silent_readable", "")).strip().lower() not in ("true", "1", "yes", "y"):
            continue
        missing = [d for d in re.findall(r"\bD\d{3}\b", r.get("dialogue") or "") if d not in cue_dialogue_ids]
        if missing:
            out.append({"code": "CZ03", "severity": "warning", "cut": r["cut"], "message": f"{r['cut']} is silent_readable but {missing} have no caption cue"})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project", type=Path, required=True)
    ap.add_argument("--cues", type=Path, help="JSON list of caption cues with a dialogue_id field")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    import csv
    board = a.project / "04_board"
    header = json.loads((board / "index-header.json").read_text(encoding="utf-8"))
    with (board / "index.csv").open(newline="", encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f) if (r.get("cut") or "").strip()]
    cues = json.loads(a.cues.read_text(encoding="utf-8")) if a.cues else []
    found = check_declaration(header, bool(cues)) + check_silent_readable(rows, {c.get("dialogue_id") for c in cues})
    print(json.dumps(found, ensure_ascii=False, indent=1) if a.json else "\n".join(f"{f['severity']} {f['code']} {f['message']}" for f in found) or "OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
