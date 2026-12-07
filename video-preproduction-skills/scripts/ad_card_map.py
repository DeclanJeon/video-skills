#!/usr/bin/env python3
"""Map the ad prompt cards (prompt-guides/cards/catalog/ad/*.md) to DES-40 archetypes without editing the cards.

Cards carry a `generated-sha`, so they stay untouched; the mapping lives in ad-kb/ad_card_archetypes.json.
Card id = `ad.ad-<content_kind>.<device>`; archetypes come from ad_archetype.recommend (deterministic).
usage: ad_card_map.py [--write] [--check]   (--check exits 1 when the committed JSON is stale)
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent))
import ad_archetype  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
CARDS = ROOT / "prompt-guides/cards/catalog/ad"
OUT = Path(__file__).resolve().parents[1] / "ad-kb/ad_card_archetypes.json"


def build() -> dict:
    arch = json.loads((ad_archetype.KB / "ad_archetypes.json").read_text(encoding="utf-8"))["archetypes"]
    cards = {}
    for f in sorted(CARDS.glob("ad.ad-*.md")):
        cid = f.stem  # ad.ad-auto.cinematic_grade
        head, _, device = cid.partition(".")[2].partition(".")  # 'ad-auto', '.', 'cinematic_grade'
        kind = head.removeprefix("ad-") if head.startswith("ad-") else head
        rec = ad_archetype.recommend(kind, [device])
        top = rec[0]["id"]
        cards[cid] = {
            "content_kind": kind, "device": device,
            "archetypes": [r["id"] for r in rec],
            "techniques": arch[top]["techniques"],
            "anti_ad": kind == "anti_ad",
        }
    return {"version": 1, "source": "scripts/ad_card_map.py", "cards": cards}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--write", action="store_true"); ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    data = build()
    text = json.dumps(data, ensure_ascii=False, indent=1) + "\n"
    if a.write:
        OUT.write_text(text, encoding="utf-8")
    if a.check and (not OUT.is_file() or OUT.read_text(encoding="utf-8") != text):
        print("ad_card_archetypes.json is stale; run ad_card_map.py --write", file=sys.stderr)
        return 1
    print(f"{len(data['cards'])} ad cards mapped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
