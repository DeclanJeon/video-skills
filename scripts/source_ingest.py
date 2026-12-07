"""Longform text ingestion (P1, rule-based v1): chapters/scenes + character/location/prop asset index.

The point is not summarization — it is feeding the series-bible and continuity lint with a
structured asset index so episode planning can track who/what/where across scenes.
Rule-based v1: no LLM calls, deterministic, honest about confidence. Korean+English.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

Record = dict[str, object]

CHAPTER_RE = re.compile(r"^(?:#{1,3}\s+|(?:제\s*)?\d+\s*(?:화|장|부|챕터)\b|chapter\s+\d+)", re.IGNORECASE)
LOCATION_HINTS = ("에서", "으로", "로", "에")
PROP_WORDS = ("검", "칼", "반지", "편지", "열쇠", "지도", "상자", "책", "돌", "구슬", "sword", "ring", "letter", "key", "map", "box", "book", "stone")
LOCATION_WORDS = ("숲", "마을", "성", "집", "방", "길", "산", "바다", "강", "학교", "병원", "사무실", "forest", "village", "castle", "house", "room", "road", "mountain", "sea", "river", "school", "hospital", "office")
STOPWORDS = {"그는", "그녀는", "나는", "그리고", "하지만", "그것은", "이것은", "the", "and", "but", "that", "this", "그", "그녀", "나는", "우리는"}


def split_scenes(text: str) -> list[Record]:
    """Split into scenes at chapter markers or blank-line-separated blocks. Deterministic."""
    lines = text.splitlines()
    scenes: list[list[str]] = [[]]
    for line in lines:
        if CHAPTER_RE.match(line.strip()) and any(scenes[-1]):
            scenes.append([])
        scenes[-1].append(line)
    out: list[Record] = []
    cursor = 0
    for index, block in enumerate(scenes):
        body = "\n".join(block).strip()
        if not body:
            continue
        title_line = block[0].strip() if block and CHAPTER_RE.match(block[0].strip()) else None
        out.append({"scene_id": f"SC-{index + 1:02d}", "title": title_line,
                    "char_count": len(body), "preview": body[:80].replace("\n", " ")})
        cursor += 1
    return out


def extract_assets(text: str) -> Record:
    """Frequency-based proper-noun-ish extraction with role hints. Confidence is explicit:
    these are candidates for human review, not verified facts."""
    words = re.findall(r"[가-힣]{2,4}|[A-Z][a-z]{2,}", text)
    counts = Counter(w for w in words if w not in STOPWORDS and len(w) >= 2)
    characters: list[Record] = []
    locations: list[Record] = []
    props: list[Record] = []
    for word, count in counts.most_common(60):
        if count < 2:
            continue
        if any(word.endswith(hint) or hint in word for hint in LOCATION_WORDS):
            locations.append({"name": word, "mentions": count, "confidence": "low-rule-v1"})
        elif any(word.endswith(prop) or prop in word for prop in PROP_WORDS):
            props.append({"name": word, "mentions": count, "confidence": "low-rule-v1"})
        elif re.fullmatch(r"[A-Z][a-z]{2,}", word) or (re.fullmatch(r"[가-힣]{2,4}", word) and count >= 3):
            characters.append({"name": word, "mentions": count, "confidence": "low-rule-v1"})
    return {"characters": characters[:15], "locations": locations[:10], "props": props[:10]}


def ingest(text_path: Path, out_path: Path) -> Record:
    text = text_path.read_text(encoding="utf-8")
    if len(text.strip()) < 50:
        raise SystemExit("source text too short to ingest meaningfully")
    scenes = split_scenes(text)
    assets = extract_assets(text)
    result = {"format": "source-ingest/1", "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "source": str(text_path), "method": "rule-based-v1",
              "confidence_note": "candidates for human review — rule-based extraction is not comprehension",
              "scenes": scenes, "asset_index": assets,
              "handoff": {"series_bible": "use asset_index as seed candidates for cast/prop/location continuity",
                          "continuity_lint": "scene order and asset mentions feed consistency checks"}}
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="longform text -> scene split + asset index (rule-based v1)")
    parser.add_argument("text", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    result = ingest(args.text, args.out)
    print(json.dumps({"ok": True, "scenes": len(result["scenes"]),
                      "characters": len(result["asset_index"]["characters"]),
                      "out": str(args.out)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
