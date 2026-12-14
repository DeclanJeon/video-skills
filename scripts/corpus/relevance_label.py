#!/usr/bin/env python3
"""Relevance labelling for short-form corpora (DES-62 §3.2): metadata prefilter, review sheets, label schema, ratio report.

The 2026-12-14 pilot found ~22% of a hashtag sample was not scripted drama at all, so every corpus study labels first and
reports the non-drama share. Labels come from a reader (agent or human) looking at the sheet; this tool never decides.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import cv2
import numpy as np

LABELS = ("scripted_drama", "ai_drama", "non_drama")
KEYWORDS = re.compile(r"드라마|사이다|반전|복수|로맨스|드라마틱|단편|영화|이야기|사연|drama|revenge|romance|short film|story", re.I)
MIN_S, MAX_S = 12, 90


def prefilter(row: dict) -> tuple[bool, list[str]]:
    reasons = []
    d = row.get("duration")
    if d is None:
        reasons.append("no duration (enrich first)")
    elif not (MIN_S <= d <= MAX_S):
        reasons.append(f"duration {d:g}s outside {MIN_S}-{MAX_S}s")
    text = f"{row.get('title') or ''} {row.get('tag') or ''}"
    if not KEYWORDS.search(text):
        reasons.append("no drama keyword in title/tag")
    return (not reasons), reasons


def make_sheet(video: Path, out_png: Path, fractions=(0.15, 0.5, 0.85), width=270) -> Path:
    cap = cv2.VideoCapture(str(video))
    n = cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0
    tiles = []
    for fr in fractions:
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(n * fr))
        ok, f = cap.read()
        if not ok:
            f = np.zeros((480, 270, 3), np.uint8)
        f = cv2.resize(f, (width, int(f.shape[0] * width / f.shape[1])))
        tiles.append(f)
    cap.release()
    h = max(t.shape[0] for t in tiles)
    tiles = [cv2.copyMakeBorder(t, 0, h - t.shape[0], 0, 0, cv2.BORDER_CONSTANT) for t in tiles]
    out_png.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out_png), np.hstack(tiles))
    return out_png


def validate_labels(labels: list[dict], selection_ids: list[str] | None = None) -> list[str]:
    errors, seen = [], set()
    for i, l in enumerate(labels):
        where = f"label[{i}]"
        if l.get("label") not in LABELS:
            errors.append(f"{where}: label must be one of {LABELS}, got {l.get('label')!r}")
        for k in ("id", "labeler", "basis"):
            if not str(l.get(k) or "").strip():
                errors.append(f"{where}: {k} is required")
        if l.get("id") in seen:
            errors.append(f"{where}: duplicate id {l.get('id')}")
        seen.add(l.get("id"))
    if selection_ids is not None:
        missing = sorted(set(selection_ids) - seen)
        if missing:
            errors.append(f"{len(missing)} selected video(s) have no label: {missing[:5]}")
    return errors


def report(labels: list[dict], selection: list[dict]) -> dict:
    by_id = {s["id"]: s for s in selection}
    counts = {k: 0 for k in LABELS}
    for l in labels:
        if l.get("label") in counts:
            counts[l["label"]] += 1
    n = sum(counts.values())
    kept = [by_id[l["id"]] for l in labels if l.get("label") != "non_drama" and l.get("id") in by_id]
    by_stratum: dict[str, int] = {}
    for r in kept:
        by_stratum[r.get("stratum", "?")] = by_stratum.get(r.get("stratum", "?"), 0) + 1
    return {"labeled": n, "counts": counts, "non_drama_share": round(counts["non_drama"] / n, 3) if n else None,
            "kept": len(kept), "kept_by_stratum": by_stratum, "labelers": sorted({l.get("labeler") for l in labels})}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("sheets"); p.add_argument("--videos", type=Path, required=True); p.add_argument("--out", type=Path, required=True)
    p = sub.add_parser("validate"); p.add_argument("--labels", type=Path, required=True); p.add_argument("--manifest", type=Path)
    p = sub.add_parser("report"); p.add_argument("--labels", type=Path, required=True); p.add_argument("--manifest", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.cmd == "sheets":
        for v in sorted(a.videos.glob("*.mp4")):
            make_sheet(v, a.out / f"{v.stem}.png")
        print(f"sheets -> {a.out}")
        return 0
    labels = json.loads(a.labels.read_text(encoding="utf-8"))
    sel = json.loads(a.manifest.read_text(encoding="utf-8"))["selected"] if a.manifest else None
    if a.cmd == "validate":
        errs = validate_labels(labels, [s["id"] for s in sel] if sel else None)
        print("\n".join(errs) or "OK")
        return 1 if errs else 0
    print(json.dumps(report(labels, sel), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
