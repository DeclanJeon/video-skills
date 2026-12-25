#!/usr/bin/env python3
"""DES-99 Pillar 4: Non-destructive SVG overlay builder & validator for storyboard panels (panel-annotations-v1).

Never modifies clean panel PNGs used for AI generation. Emits inline SVG (`viewBox="0 0 100 100"`) layered over
cropped panel images inside HTML/PDF documents.

Validation codes:
  AN00  warning  unexpected annotations schema
  AN01  error    coordinate outside normalized [0.0, 1.0] range
  AN02  warning  unknown overlay kind (allowed: camera_move, actor_move, gaze_vector, vfx_zone)
  AN03  warning  unknown aspect_guide value (allowed: 2.39:1, 1.85:1, 16:9, 9:16, 1:1)
"""
from __future__ import annotations

import argparse
import json
import sys
from html import escape
from pathlib import Path
from typing import Any

ALLOWED_KINDS = frozenset({"camera_move", "actor_move", "gaze_vector", "vfx_zone"})
ALLOWED_ASPECTS: dict[str, float] = {
    "2.39:1": 2.39,
    "1.85:1": 1.85,
    "16:9": 16.0 / 9.0,
    "9:16": 9.0 / 16.0,
    "1:1": 1.0,
}

_KIND_STYLE: dict[str, tuple[str, str, str]] = {
    "camera_move": ("#1d4ed8", "1.6", ""),
    "actor_move": ("#dc2626", "1.5", "3,2"),
    "gaze_vector": ("#d97706", "1.1", "1.5,2"),
}


def validate_annotations(data: dict[str, Any]) -> dict[str, Any]:
    findings: list[dict[str, str]] = []
    if data.get("schema") != "panel-annotations-v1":
        findings.append({"code": "AN00", "severity": "warning", "target": "schema", "message": f"unexpected schema {data.get('schema')!r}"})
    panels = data.get("panels")
    if not isinstance(panels, dict):
        findings.append({"code": "AN01", "severity": "error", "target": "panels", "message": "panels must be an object"})
        return {"schema": "panel-annotations-check-v1", "ok": False, "findings": findings}

    def _chk_pt(pt: Any, target: str) -> None:
        if not isinstance(pt, list) or len(pt) != 2:
            findings.append({"code": "AN01", "severity": "error", "target": target, "message": "point must be [x, y]"})
            return
        x, y = float(pt[0]), float(pt[1])
        if not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0):
            findings.append({"code": "AN01", "severity": "error", "target": target, "message": f"normalized coord out of [0,1]: ({x}, {y})"})

    for pid, spec in panels.items():
        if not isinstance(spec, dict):
            continue
        ag = spec.get("aspect_guide")
        if ag and str(ag) not in ALLOWED_ASPECTS:
            findings.append({"code": "AN03", "severity": "warning", "target": pid, "message": f"unknown aspect_guide {ag!r}"})
        for idx, ov in enumerate(spec.get("overlays") or []):
            kind = str(ov.get("kind") or "")
            if kind not in ALLOWED_KINDS:
                findings.append({"code": "AN02", "severity": "warning", "target": f"{pid}[{idx}]", "message": f"unknown overlay kind {kind!r}"})
                continue
            if kind == "vfx_zone":
                box = ov.get("box")
                if not isinstance(box, list) or len(box) != 4:
                    findings.append({"code": "AN01", "severity": "error", "target": f"{pid}[{idx}]", "message": "vfx_zone requires box [x0,y0,x1,y1]"})
                else:
                    x0, y0, x1, y1 = (float(v) for v in box)
                    if not (0.0 <= x0 < x1 <= 1.0 and 0.0 <= y0 < y1 <= 1.0):
                        findings.append({"code": "AN01", "severity": "error", "target": f"{pid}[{idx}]", "message": f"invalid box {box}"})
            else:
                _chk_pt(ov.get("from"), f"{pid}[{idx}].from")
                _chk_pt(ov.get("to"), f"{pid}[{idx}].to")

    return {
        "schema": "panel-annotations-check-v1",
        "ok": not any(f["severity"] == "error" for f in findings),
        "clean": len(findings) == 0,
        "findings": findings,
    }


def render_overlay_svg(spec: dict[str, Any], *, panel_id: str = "panel", frame_aspect: float = 16.0 / 9.0) -> str:
    """Emit a self-contained inline SVG overlay (`viewBox="0 0 100 100"`) for one panel."""
    if not isinstance(spec, dict):
        return ""
    uid = "".join(ch if ch.isalnum() else "_" for ch in panel_id)
    elems: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" preserveAspectRatio="none" class="panel-overlay-svg" aria-hidden="true">',
        "<defs>"
        f'<marker id="pa-cam-{uid}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#1d4ed8"/></marker>'
        f'<marker id="pa-act-{uid}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#dc2626"/></marker>'
        f'<marker id="pa-gaze-{uid}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="4" markerHeight="4" orient="auto-start-reverse"><path d="M 0 2 L 10 5 L 0 8 z" fill="#d97706"/></marker>'
        "</defs>",
    ]
    ag = str(spec.get("aspect_guide") or "").strip()
    if ag in ALLOWED_ASPECTS:
        target_ratio = ALLOWED_ASPECTS[ag]
        if target_ratio > frame_aspect:
            h_pct = (frame_aspect / target_ratio) * 100.0
            y0 = (100.0 - h_pct) / 2.0
            elems.append(f'<rect x="0.5" y="{y0:.2f}" width="99" height="{h_pct:.2f}" fill="none" stroke="#0f172a" stroke-opacity="0.55" stroke-width="0.6" stroke-dasharray="2,2"/>')
        elif target_ratio < frame_aspect:
            w_pct = (target_ratio / frame_aspect) * 100.0
            x0 = (100.0 - w_pct) / 2.0
            elems.append(f'<rect x="{x0:.2f}" y="0.5" width="{w_pct:.2f}" height="99" fill="none" stroke="#0f172a" stroke-opacity="0.55" stroke-width="0.6" stroke-dasharray="2,2"/>')
        elems.append(f'<text x="97.5" y="6.5" font-size="3.6" font-weight="700" text-anchor="end" fill="#0f172a" fill-opacity="0.75">{escape(ag)}</text>')

    marker_map = {"camera_move": f"pa-cam-{uid}", "actor_move": f"pa-act-{uid}", "gaze_vector": f"pa-gaze-{uid}"}
    for ov in spec.get("overlays") or []:
        kind = str(ov.get("kind") or "")
        lbl = str(ov.get("label") or "").strip()
        if kind == "vfx_zone" and isinstance(ov.get("box"), list) and len(ov["box"]) == 4:
            x0, y0, x1, y1 = (float(v) * 100.0 for v in ov["box"])
            elems.append(
                f'<rect x="{x0:.2f}" y="{y0:.2f}" width="{x1 - x0:.2f}" height="{y1 - y0:.2f}" '
                f'fill="#15803d" fill-opacity="0.16" stroke="#15803d" stroke-width="0.9" stroke-dasharray="2.5,1.5"/>'
            )
            if lbl:
                elems.append(f'<text x="{x0 + 1.5:.2f}" y="{y0 + 4.5:.2f}" font-size="3.6" font-weight="700" fill="#14532d">VFX: {escape(lbl)}</text>')
        elif kind in _KIND_STYLE and isinstance(ov.get("from"), list) and isinstance(ov.get("to"), list):
            x1, y1 = float(ov["from"][0]) * 100.0, float(ov["from"][1]) * 100.0
            x2, y2 = float(ov["to"][0]) * 100.0, float(ov["to"][1]) * 100.0
            color, sw, dash = _KIND_STYLE[kind]
            dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
            elems.append(
                f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" '
                f'stroke="{color}" stroke-width="{sw}"{dash_attr} marker-end="url(#{marker_map[kind]})"/>'
            )
            if lbl:
                mx, my = (x1 + x2) / 2.0, (y1 + y2) / 2.0 - 2.0
                elems.append(f'<text x="{mx:.2f}" y="{my:.2f}" font-size="3.6" font-weight="700" text-anchor="middle" fill="{color}">{escape(lbl)}</text>')

    elems.append("</svg>")
    return "\n".join(elems)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="DES-99 non-destructive panel annotations validator")
    ap.add_argument("input", type=Path)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    data = json.loads(args.input.read_text(encoding="utf-8"))
    res = validate_annotations(data)
    print(json.dumps(res, ensure_ascii=False, indent=2) if args.json else ("OK" if res["clean"] else str(res["findings"])))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
