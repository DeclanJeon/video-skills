#!/usr/bin/env python3
"""Recommend ad archetypes (DES-40 §3) from content_kind, device(s) and request text.

Deterministic, offline. The score is a transparent sum: content_kind rank (first listed = 3, second 2, third 1),
device match +2 each, keyword hit +1 each. The director makes the final choice.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

KB = Path(__file__).resolve().parents[1] / "ad-kb"
DEFAULTS = ["A1", "A2", "A5"]


def _load() -> dict[str, Any]:
    return json.loads((KB / "ad_archetypes.json").read_text(encoding="utf-8"))["archetypes"]


def recommend(content_kind: str | None, devices: list[str] | None = None, request_text: str = "", k: int = 3) -> list[dict[str, Any]]:
    arch = _load()
    devices = devices or []
    text = request_text or ""
    scored: list[tuple[int, int, str, list[str]]] = []
    for idx, (code, a) in enumerate(arch.items()):
        score, why = 0, []
        kinds = a.get("content_kinds", [])
        if content_kind in kinds:
            pts = max(1, 3 - kinds.index(content_kind))
            score += pts; why.append(f"content_kind={content_kind}(+{pts})")
        for d in devices:
            if d in a.get("devices", []):
                score += 2; why.append(f"device={d}(+2)")
        for kw in a.get("keywords", []):
            if kw and kw in text:
                score += 1; why.append(f"keyword={kw}(+1)")
        scored.append((-score, idx, code, why))
    scored.sort()
    top = [(s, c, w) for s, _, c, w in scored if s < 0][:k]
    if not top:
        top = [(0, c, ["default"]) for c in DEFAULTS[:k]]
    return [dict(id=c, name=arch[c]["name"], score=-s, why=w) for s, c, w in top]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--content-kind"); ap.add_argument("--device", action="append", default=[])
    ap.add_argument("--request", default=""); ap.add_argument("-k", type=int, default=3)
    ap.add_argument("--json", action="store_true", dest="as_json")
    a = ap.parse_args(argv)
    out = recommend(a.content_kind, a.device, a.request, a.k)
    if a.as_json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        for r in out:
            print(f"{r['id']} {r['name']} (score {r['score']}): {', '.join(r['why'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
