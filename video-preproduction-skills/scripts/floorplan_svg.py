#!/usr/bin/env python3
"""DES-99 Pillar 3: 2D overhead floor-plan SVG renderer & 180-degree axis linter (floorplan-v1).

Zero external dependencies; safe inline SVG suitable for Chrome headless PDF CSP (`default-src 'none'`).
Lint codes:
  FP01  warning  consecutive cameras cross the declared 180-degree axis_line without `axis_cross_reason`
  FP02  warning  actor or camera coordinate lies outside room `bounds_m`
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from html import escape
from pathlib import Path
from typing import Any


def _side_of_line(pt: tuple[float, float], a: tuple[float, float], b: tuple[float, float]) -> float:
    return (b[0] - a[0]) * (pt[1] - a[1]) - (b[1] - a[1]) * (pt[0] - a[0])


def check_floorplan(data: dict[str, Any]) -> dict[str, Any]:
    findings: list[dict[str, str]] = []
    if data.get("schema") != "floorplan-v1":
        findings.append({"code": "FP00", "severity": "warning", "target": "schema", "message": f"unexpected schema {data.get('schema')!r}"})
    bounds = data.get("bounds_m") or [10.0, 8.0]
    w_m, h_m = float(bounds[0]), float(bounds[1])

    def _in_bounds(pt: list[float] | tuple[float, float], label: str) -> None:
        if not (0.0 <= float(pt[0]) <= w_m and 0.0 <= float(pt[1]) <= h_m):
            findings.append({
                "code": "FP02",
                "severity": "warning",
                "target": label,
                "message": f"{label} 좌표 ({pt[0]}, {pt[1]})가 공간 경계 [0..{w_m}, 0..{h_m}] 밖이다",
            })

    for actor in data.get("actors") or []:
        aid = str(actor.get("id") or actor.get("label") or "actor")
        if actor.get("start"):
            _in_bounds(actor["start"], f"{aid}.start")
        if actor.get("end"):
            _in_bounds(actor["end"], f"{aid}.end")

    cams = data.get("cameras") or []
    for cam in cams:
        cid = str(cam.get("cut") or "camera")
        if cam.get("pos"):
            _in_bounds(cam["pos"], cid)

    axis = data.get("axis_line")
    if isinstance(axis, list) and len(axis) == 2 and len(cams) >= 2:
        a = (float(axis[0][0]), float(axis[0][1]))
        b = (float(axis[1][0]), float(axis[1][1]))
        prev_side: float | None = None
        prev_cut: str | None = None
        for cam in cams:
            pos = cam.get("pos")
            if not pos:
                continue
            cut = str(cam.get("cut") or "camera")
            side = _side_of_line((float(pos[0]), float(pos[1])), a, b)
            if abs(side) < 1e-6:
                continue
            if prev_side is not None and (side * prev_side < 0) and not str(cam.get("axis_cross_reason") or "").strip():
                findings.append({
                    "code": "FP01",
                    "severity": "warning",
                    "target": cut,
                    "message": f"{prev_cut} → {cut} 카메라가 180° 시선 축(axis_line) 반대편으로 넘어갔으나 axis_cross_reason 이 없다",
                })
            prev_side = side
            prev_cut = cut

    return {
        "schema": "floorplan-check-v1",
        "scene": data.get("scene") or "",
        "ok": len(findings) == 0,
        "findings": findings,
    }


def render_floorplan_svg(data: dict[str, Any], *, width_px: int = 520, height_px: int = 300) -> str:
    """Render a clean technical overhead blocking diagram as self-contained inline SVG."""
    bounds = data.get("bounds_m") or [10.0, 8.0]
    w_m = max(float(bounds[0]), 0.1)
    h_m = max(float(bounds[1]), 0.1)
    pad = 28.0
    header_h = 24.0
    scale = min((width_px - 2 * pad) / w_m, (height_px - header_h - 2 * pad) / h_m)
    ox = (width_px - w_m * scale) / 2.0
    oy = header_h + (height_px - header_h - h_m * scale) / 2.0

    def tx(x: float) -> float:
        return ox + float(x) * scale

    def ty(y: float) -> float:
        return oy + float(y) * scale

    scene = escape(str(data.get("scene") or "S00"))
    title = escape(str(data.get("title") or "2D 탑뷰 동선·카메라 배치도"))
    elems: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width_px} {height_px}" class="floorplan-svg" role="img" aria-label="{scene} {title}">',
        '<defs>'
        '<marker id="fp-arrow-actor" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">'
        '<path d="M 0 1 L 10 5 L 0 9 z" fill="#b91c1c"/></marker>'
        '</defs>',
        f'<rect x="0" y="0" width="{width_px}" height="{height_px}" fill="#fafbfc" stroke="#cbd5e1" stroke-width="1"/>',
        f'<text x="12" y="18" font-size="11" font-weight="700" fill="#142b3d">{scene} FLOOR PLAN · {title} ({w_m:g}m × {h_m:g}m)</text>',
        f'<rect x="{ox:.1f}" y="{oy:.1f}" width="{w_m * scale:.1f}" height="{h_m * scale:.1f}" fill="#ffffff" stroke="#1e293b" stroke-width="1.6"/>',
    ]

    # Fixtures (doors, tables, walls)
    for fx in data.get("fixtures") or []:
        pos = fx.get("pos") or [0, 0]
        sz = fx.get("size") or [1, 0.5]
        x1, y1 = tx(pos[0]), ty(pos[1])
        fw, fh = max(float(sz[0]) * scale, 4.0), max(float(sz[1]) * scale, 4.0)
        kind = str(fx.get("kind") or "prop")
        fill = "#e2e8f0" if kind != "door" else "#fef3c7"
        elems.append(f'<rect x="{x1:.1f}" y="{y1:.1f}" width="{fw:.1f}" height="{fh:.1f}" fill="{fill}" stroke="#475569" stroke-width="1"/>')
        if fx.get("label"):
            elems.append(f'<text x="{x1 + fw / 2:.1f}" y="{y1 + fh / 2 + 3:.1f}" font-size="8.5" text-anchor="middle" fill="#334155">{escape(str(fx["label"]))}</text>')

    # 180-degree axis line
    axis = data.get("axis_line")
    if isinstance(axis, list) and len(axis) == 2:
        ax1, ay1 = tx(axis[0][0]), ty(axis[0][1])
        ax2, ay2 = tx(axis[1][0]), ty(axis[1][1])
        elems.append(f'<line x1="{ax1:.1f}" y1="{ay1:.1f}" x2="{ax2:.1f}" y2="{ay2:.1f}" stroke="#d97706" stroke-width="1.2" stroke-dasharray="5,4"/>')
        elems.append(f'<text x="{(ax1 + ax2) / 2:.1f}" y="{(ay1 + ay2) / 2 - 5:.1f}" font-size="8" text-anchor="middle" fill="#b45309">180° AXIS</text>')

    # Cameras + FOV cones
    for cam in data.get("cameras") or []:
        pos = cam.get("pos")
        if not pos:
            continue
        cx, cy = tx(pos[0]), ty(pos[1])
        aim = math.radians(float(cam.get("aim_deg") or 0.0))
        fov = math.radians(float(cam.get("fov_deg") or 40.0))
        cone_r = max(18.0, min(w_m, h_m) * scale * 0.28)
        lx = cx + math.cos(aim - fov / 2) * cone_r
        ly = cy + math.sin(aim - fov / 2) * cone_r
        rx = cx + math.cos(aim + fov / 2) * cone_r
        ry = cy + math.sin(aim + fov / 2) * cone_r
        elems.append(f'<polygon points="{cx:.1f},{cy:.1f} {lx:.1f},{ly:.1f} {rx:.1f},{ry:.1f}" fill="#1d4ed8" fill-opacity="0.14" stroke="#1d4ed8" stroke-width="0.8"/>')
        elems.append(f'<rect x="{cx - 4:.1f}" y="{cy - 4:.1f}" width="8" height="8" fill="#1d4ed8"/>')
        cut_lbl = str(cam.get("cut") or "CAM")
        lens = f" {cam['lens_mm']}mm" if cam.get("lens_mm") else ""
        elems.append(f'<text x="{cx:.1f}" y="{cy + 14:.1f}" font-size="8.5" font-weight="600" text-anchor="middle" fill="#1e3a8a">{escape(cut_lbl + lens)}</text>')

    # Actors + motion vectors
    for actor in data.get("actors") or []:
        st = actor.get("start")
        if not st:
            continue
        sx, sy = tx(st[0]), ty(st[1])
        en = actor.get("end")
        if en and (abs(float(en[0]) - float(st[0])) > 1e-3 or abs(float(en[1]) - float(st[1])) > 1e-3):
            ex, ey = tx(en[0]), ty(en[1])
            elems.append(f'<line x1="{sx:.1f}" y1="{sy:.1f}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="#b91c1c" stroke-width="1.4" stroke-dasharray="3,2" marker-end="url(#fp-arrow-actor)"/>')
            elems.append(f'<circle cx="{ex:.1f}" cy="{ey:.1f}" r="5" fill="none" stroke="#b91c1c" stroke-width="1.2"/>')
        elems.append(f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="7" fill="#fee2e2" stroke="#991b1b" stroke-width="1.5"/>')
        lbl = str(actor.get("label") or actor.get("id") or "A")
        elems.append(f'<text x="{sx:.1f}" y="{sy - 10:.1f}" font-size="8.5" font-weight="600" text-anchor="middle" fill="#7f1d1d">{escape(lbl)}</text>')

    elems.append("</svg>")
    return "\n".join(elems)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="DES-99 2D floorplan SVG renderer & 180-deg linter")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_chk = sub.add_parser("check")
    p_chk.add_argument("input", type=Path)
    p_chk.add_argument("--json", action="store_true")
    p_ren = sub.add_parser("render")
    p_ren.add_argument("input", type=Path)
    p_ren.add_argument("--out", type=Path, required=True)
    args = ap.parse_args(argv)
    data = json.loads(args.input.read_text(encoding="utf-8"))
    if args.cmd == "check":
        res = check_floorplan(data)
        print(json.dumps(res, ensure_ascii=False, indent=2) if args.json else ("OK" if res["ok"] else str(res["findings"])))
        return 0 if res["ok"] else 1
    svg = render_floorplan_svg(data)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(svg, encoding="utf-8")
    print(json.dumps({"ok": True, "out": str(args.out), "bytes": len(svg.encode("utf-8"))}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
