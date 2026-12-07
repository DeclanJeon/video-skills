#!/usr/bin/env python3
"""Compile & validate references/genre-master-catalog.xlsx -> references/genre-catalog.json.

Single source of truth sync: Excel is human-authored master; JSON is deterministic runtime snapshot.
Usage:
  python3 scripts/catalog_sync.py           # regenerate JSON from Excel
  python3 scripts/catalog_sync.py --check   # verify JSON matches Excel (exit 1 on drift)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parent.parent
XLSX_PATH = ROOT / "references" / "genre-master-catalog.xlsx"
JSON_PATH = ROOT / "references" / "genre-catalog.json"


def _rows(ws, start_row: int, ncols: int) -> list[list[str]]:
    out = []
    for r in range(start_row, ws.max_row + 1):
        vals = [ws.cell(r, c).value for c in range(1, ncols + 1)]
        if not any(v is not None and str(v).strip() for v in vals):
            continue
        out.append(["" if v is None else str(v).strip() for v in vals])
    return out


def parse_xlsx(path: Path = XLSX_PATH) -> dict:
    wb = openpyxl.load_workbook(path, data_only=False)

    ws0 = wb["00_대분류_요약"]
    categories = []
    for r in range(5, ws0.max_row + 1):
        cid = ws0.cell(r, 1).value
        if not cid or not str(cid).startswith("C"):
            continue
        categories.append({
            "id": str(cid).strip(),
            "name": str(ws0.cell(r, 2).value or "").strip(),
            "bucket": str(ws0.cell(r, 6).value or "").strip(),
            "summary": str(ws0.cell(r, 7).value or "").strip(),
            "intake_prompt": str(ws0.cell(r, 8).value or "").strip(),
        })

    ws1 = wb["01_장르_마스터"]
    items = []
    for vals in _rows(ws1, 2, 19):
        items.append({
            "id": vals[0],
            "category": vals[1],
            "mid": vals[2],
            "sub": vals[3],
            "origin": vals[4],
            "keywords": vals[5],
            "platform_len": vals[6],
            "route": vals[7],
            "contracts": vals[8],
            "bucket": vals[9],
            "status": vals[10],
            "pre": {
                "scr_plt": vals[11],
                "look": vals[12],
                "cam_trans": vals[13],
                "rhythm_asl": vals[14],
                "audio_voc": vals[15],
                "delivery_cap": vals[16],
                "dir_emphasis": vals[17],
                "qa_guard": vals[18],
            },
        })

    ws2 = wb["02_화풍_매체_매트릭스"]
    styles = [
        {
            "id": v[0], "name": v[1], "family": v[2], "look": v[3],
            "motion": v[4], "best_for": v[5], "guard": v[6],
        }
        for v in _rows(ws2, 2, 7)
    ]

    ws3 = wb["03_공통_연출모듈"]
    devices = [
        {
            "id": v[0], "name": v[1], "applicable": v[2], "pre_rule": v[3],
            "platform_len": v[4], "retention": v[5],
        }
        for v in _rows(ws3, 2, 6)
    ]

    ws4 = wb["04_오케스트레이터_진입흐름"]
    intake_flow = [
        {"step": v[0], "name": v[1], "trigger": v[2], "action": v[3]}
        for v in _rows(ws4, 2, 4)
    ]

    # Attach exact counts to categories
    cat_counts: dict[str, dict[str, int]] = {}
    for it in items:
        d = cat_counts.setdefault(it["category"], {"total": 0, "built_in": 0, "new": 0})
        d["total"] += 1
        if it["origin"] == "신규 발굴":
            d["new"] += 1
        else:
            d["built_in"] += 1
    for c in categories:
        c["counts"] = cat_counts.get(c["name"], {"total": 0, "built_in": 0, "new": 0})

    payload = {
        "schema_version": 1,
        "source_xlsx": "references/genre-master-catalog.xlsx",
        "counts": {
            "categories": len(categories),
            "items": len(items),
            "styles": len(styles),
            "devices": len(devices),
        },
        "categories": categories,
        "items": items,
        "styles": styles,
        "devices": devices,
        "intake_flow": intake_flow,
    }
    blob = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    payload["catalog_version"] = "cat-" + hashlib.sha256(blob.encode("utf-8")).hexdigest()[:7]
    return payload


def validate_catalog(data: dict) -> list[str]:
    errs: list[str] = []
    cat_names = {c["name"] for c in data["categories"]}
    seen_ids: set[str] = set()
    for it in data["items"]:
        if it["id"] in seen_ids:
            errs.append(f"중복 소분류 ID: {it['id']}")
        seen_ids.add(it["id"])
        if it["category"] not in cat_names:
            errs.append(f"{it['id']}: 미등록 대분류 {it['category']!r}")
        for k, v in it["pre"].items():
            if not v:
                errs.append(f"{it['id']}: 프리 연출 스펙 누락({k})")
    if len(data["styles"]) < 28:
        errs.append(f"화풍 수 부족: {len(data['styles'])} < 28")
    if len(data["devices"]) < 24:
        errs.append(f"연출모듈 수 부족: {len(data['devices'])} < 24")
    return errs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Sync genre-master-catalog.xlsx -> genre-catalog.json")
    ap.add_argument("--check", action="store_true", help="Verify JSON is in sync with Excel")
    a = ap.parse_args(argv)

    data = parse_xlsx()
    errs = validate_catalog(data)
    if errs:
        print(json.dumps({"ok": False, "errors": errs}, ensure_ascii=False, indent=1))
        return 1

    rendered = json.dumps(data, ensure_ascii=False, indent=1) + "\n"
    if a.check:
        if not JSON_PATH.exists():
            print(json.dumps({"ok": False, "error": "genre-catalog.json missing"}, ensure_ascii=False))
            return 1
        cur = JSON_PATH.read_text(encoding="utf-8")
        if cur != rendered:
            print(json.dumps({"ok": False, "error": "genre-catalog.json out of sync with xlsx — run scripts/catalog_sync.py"}, ensure_ascii=False))
            return 1
        print(json.dumps({"ok": True, "catalog_version": data["catalog_version"], "counts": data["counts"]}, ensure_ascii=False))
        return 0

    JSON_PATH.write_text(rendered, encoding="utf-8")
    print(json.dumps({"ok": True, "written": str(JSON_PATH), "catalog_version": data["catalog_version"], "counts": data["counts"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
