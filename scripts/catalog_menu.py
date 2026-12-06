#!/usr/bin/env python3
"""Orchestrator S0/S0b intake menu helper backed by references/genre-catalog.json.

Usage:
  python3 scripts/catalog_menu.py --categories [--json]
  python3 scripts/catalog_menu.py --category C02 [--json]
  python3 scripts/catalog_menu.py --item C02-01 [--json]
  python3 scripts/catalog_menu.py --styles [--json]
  python3 scripts/catalog_menu.py --devices [--json]
  python3 scripts/catalog_menu.py --match "그리스 신화 쇼츠" [--top 5] [--json]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JSON_PATH = ROOT / "references" / "genre-catalog.json"


def _norm(s: str) -> str:
    return unicodedata.normalize("NFKC", s).lower()


def load_catalog() -> dict:
    return json.loads(JSON_PATH.read_text(encoding="utf-8"))


def match_items(data: dict, query: str, top: int = 5) -> list[dict]:
    q = _norm(query)
    toks = [t for t in re.split(r"[\s,./·\-()]+", q) if len(t) >= 2]
    scored = []
    for it in data["items"]:
        hay = _norm(" ".join([it["category"], it["mid"], it["sub"], it["keywords"], it["pre"]["look"]]))
        score = 0
        for t in toks:
            if t in _norm(it["sub"]):
                score += 5
            elif t in _norm(it["keywords"]):
                score += 3
            elif t in hay:
                score += 1
        if score > 0:
            scored.append((score, it))
    scored.sort(key=lambda x: (-x[0], x[1]["id"]))
    return [{"score": s, "id": it["id"], "category": it["category"], "mid": it["mid"], "sub": it["sub"],
             "route": it["route"], "contracts": it["contracts"], "bucket": it["bucket"]} for s, it in scored[:top]]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Query video-skills genre master catalog for S0/S0b intake.")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--categories", action="store_true")
    g.add_argument("--category", help="Category ID (e.g. C02) or name substring")
    g.add_argument("--item", help="Sub-genre ID (e.g. C02-01)")
    g.add_argument("--styles", action="store_true")
    g.add_argument("--devices", action="store_true")
    g.add_argument("--match", help="Free-text query to suggest matching sub-genres")
    ap.add_argument("--top", type=int, default=5)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)

    data = load_catalog()
    if a.categories:
        res = data["categories"]
        if a.json:
            print(json.dumps(res, ensure_ascii=False, indent=1))
        else:
            for c in res:
                print(f"{c['id']}  {c['name']} ({c['counts']['total']}종) — {c['intake_prompt']}")
        return 0

    if a.category:
        q = _norm(a.category)
        cat = next((c for c in data["categories"] if _norm(c["id"]) == q or q in _norm(c["name"])), None)
        if not cat:
            print(f"category not found: {a.category}", file=sys.stderr)
            return 2
        items = [it for it in data["items"] if it["category"] == cat["name"]]
        res = {"category": cat, "items": items}
        if a.json:
            print(json.dumps(res, ensure_ascii=False, indent=1))
        else:
            print(f"[{cat['id']}] {cat['name']} ({len(items)}종)")
            for it in items:
                print(f"  {it['id']} [{it['mid']}] {it['sub']}  ({it['route']} | {it['contracts']})")
        return 0

    if a.item:
        hit = next((it for it in data["items"] if it["id"].upper() == a.item.upper()), None)
        if not hit:
            print(f"item not found: {a.item}", file=sys.stderr)
            return 2
        if a.json:
            print(json.dumps(hit, ensure_ascii=False, indent=1))
        else:
            print(f"{hit['id']} {hit['category']} > {hit['mid']} > {hit['sub']}")
            print(f"  경로: {hit['route']} | 계약: {hit['contracts']} | 버킷: {hit['bucket']}")
            for k, v in hit["pre"].items():
                print(f"  - {k}: {v}")
        return 0

    if a.styles:
        res = data["styles"]
        if a.json:
            print(json.dumps(res, ensure_ascii=False, indent=1))
        else:
            for s in res:
                print(f"{s['id']} [{s['family']}] {s['name']} — {s['best_for']}")
        return 0

    if a.devices:
        res = data["devices"]
        if a.json:
            print(json.dumps(res, ensure_ascii=False, indent=1))
        else:
            for d in res:
                print(f"{d['id']} {d['name']} ({d['applicable']}) — {d['retention']}")
        return 0

    if a.match:
        res = match_items(data, a.match, top=a.top)
        if a.json:
            print(json.dumps(res, ensure_ascii=False, indent=1))
        else:
            for m in res:
                print(f"{m['id']} (score={m['score']}) {m['category']} > {m['sub']} [{m['route']}]")
        return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())
