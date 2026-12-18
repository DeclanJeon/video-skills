#!/usr/bin/env python3
"""Review list for visual craft evidence on shot-grammar and emotion-direction matrices (DES-75 §2.3).

It proposes verified visual-craft sources (`SRC-*` from references/knowledge-source-registry.csv,
excluding incomplete copies) for each matrix row; a person approves before any matrix is edited.

Usage: visual_matrix_evidence_review.py --write OUT.md
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

PRE = Path(__file__).resolve().parents[1]
ROOT = PRE.parent
REGISTRY = ROOT / "references" / "knowledge-source-registry.csv"
SHOT_MATRIX = PRE / "cinematographer" / "references" / "shot-grammar-matrix.csv"
EMO_MATRIX = PRE / "performance-director" / "references" / "emotion-direction-matrix.csv"

# (category_or_None, regex_over_text, suggested_ids, basis)
# Incomplete copies (SRC-MATEU-FRAMEDINK, SRC-MALKIEWICZ-LIGHTING, SRC-MINTO-PYRAMID) are NEVER proposed.
RULES: list[tuple[str | None, str, list[str], str]] = [
    ("dialogue_conflict", r"위압|권위|호통|분노|반격|지위|대치|협상|속삭|거짓|질투", ["SRC-KENWORTHY-MASTERSHOTS", "SRC-HOOKS-ACTING"], "장면 스테이징 패턴 · 장면은 협상"),
    ("dialogue_exposition", r"대화|전달|인정|친밀|자부심", ["SRC-KENWORTHY-MASTERSHOTS", "SRC-LUMET-MAKING"], "대화 스테이징 · 렌즈/시각 의도"),
    ("internal_psychology", r"충격|불안|고립|압도|공포|혐오|슬픔|죄책|향수|관찰", ["SRC-ALTON-PAINTING", "SRC-LUMET-MAKING"], "명암 대비·렌즈 심리"),
    ("scene_environment", r"동선|추격|전신|동작|퍼포먼스", ["SRC-WILLIAMS-SURVIVAL", "SRC-STANCHFIELD-DRAWN"], "타이밍·제스처·스테이징"),
    ("scene_environment", r"공간|위압|등장|규모|경이|소품|인서트|클리프|안도|해소", ["SRC-KENWORTHY-MASTERSHOTS", "SRC-ALTON-PAINTING"], "스테이징·명암 구성"),
    (None, r"컷|전환|타이밍|리듬|반전|클리프", ["SRC-PEARLMAN-RHYTHM", "SRC-REISZ-EDITING", "SRC-MURCH-CONVERSATIONS"], "편집 리듬·전환 원리"),
    (None, r"스토리보드|패널|시선|블로킹|프레이밍", ["SRC-CRISTIANO-STORYBOARD", "SRC-PAEZ-STORYBOARD"], "패널 표기·시선/블로킹"),
]
NO_MATCH = "맞는 시각 작법 원칙을 찾지 못해 제안 없음"


def incomplete_sources(registry_path: Path = REGISTRY) -> set[str]:
    if not registry_path.is_file():
        return set()
    with registry_path.open(encoding="utf-8") as fh:
        return {r["source_id"] for r in csv.DictReader(fh) if "사본 불완전" in (r.get("notes") or "")}


def _match(category: str, text: str, current: str, blocked: set[str]) -> tuple[list[str], str]:
    suggested: list[str] = []
    basis: list[str] = []
    for rcat, pattern, ids, why in RULES:
        if (rcat is None or rcat == category) and re.search(pattern, text):
            added = False
            for sid in ids:
                if sid in blocked or sid in current or sid in suggested:
                    continue
                suggested.append(sid)
                added = True
            if added:
                basis.append(why)
    return suggested, "; ".join(basis) or NO_MATCH


def build_review(registry_path: Path = REGISTRY) -> list[dict[str, str]]:
    blocked = incomplete_sources(registry_path)
    rows: list[dict[str, str]] = []
    with SHOT_MATRIX.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            cur = (r.get("sources") or "").strip()
            text = " ".join([r.get("beat_name_ko", ""), r.get("blocking_and_eyeline", ""), r.get("lighting_contrast_cue", ""), r.get("cut_transition_next", "")])
            sug, why = _match(r.get("category", ""), text, cur, blocked)
            rows.append({
                "matrix": "shot-grammar", "id": r["rule_id"], "label": r["beat_name_ko"],
                "current": cur or "-", "suggested": ", ".join(sug) or "-", "basis": why,
            })
    with EMO_MATRIX.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            cur = (r.get("evidence_refs") or "").strip()
            text = " ".join([r.get("emotion_ko", ""), r.get("scene_function", ""), r.get("action_verb", ""), r.get("body_action", "")])
            sug, why = _match(r.get("category", ""), text, cur, blocked)
            rows.append({
                "matrix": "emotion-direction", "id": r["emotion_id"], "label": r["emotion_ko"],
                "current": cur or "-", "suggested": ", ".join(sug) or "-", "basis": why,
            })
    return rows


def render_markdown(rows: list[dict[str, str]]) -> str:
    matched = sum(1 for r in rows if r["suggested"] != "-")
    lines = [
        "# 시각 매트릭스(shot-grammar · emotion-direction) 근거 검토 목록 (DES-75 §2.3)", "",
        f"생성: `python3 video-preproduction-skills/scripts/visual_matrix_evidence_review.py --write <이 파일>` · 전체 {len(rows)}행 중 제안 {matched}행.", "",
        "이 목록은 **제안**이다. 매트릭스 CSV(`shot-grammar-matrix.csv`, `emotion-direction-matrix.csv`)의 규칙·수치·근거는 수정하지 않았다. "
        "사본 불완전 책(`SRC-MATEU-FRAMEDINK`, `SRC-MALKIEWICZ-LIGHTING`)은 제안에서 제외했다. 사람이 `승인` 열에 `Y`를 적은 행만 별도 변경에서 `evidence_refs`/`sources`에 추가한다.", "",
        "| 매트릭스 | 행 ID | 항목 | 현재 근거 | 제안 근거 | 판단 기준 | 승인 |", "|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        cur = (r["current"][:50] + "…") if len(r["current"]) > 50 else r["current"]
        lines.append(f"| {r['matrix']} | {r['id']} | {r['label']} | {cur.replace('|', '/')} | {r['suggested']} | {r['basis']} |  |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--write", type=Path, required=True)
    a = ap.parse_args(argv)
    rows = build_review()
    a.write.parent.mkdir(parents=True, exist_ok=True)
    a.write.write_text(render_markdown(rows), encoding="utf-8")
    print(f"wrote {a.write} ({len(rows)} rows)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
