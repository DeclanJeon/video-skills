#!/usr/bin/env python3
"""Review list for the evidence of story-writer card directives (DES-72 §2.7). It proposes; a person approves; it never edits a card.

Most story-writer directives (96 of 105 on 2026-12-18) carry confidence `I` with the evidence "관행 기반(공개 연출 상식)". This tool lists, for
each directive, craft sources (registry `SRC-…`) or position ids (`POS-…`, references/story-structure-profiles.yaml) that *may* back it, with
the matched keyword as the basis. A directive without a plausible craft principle is listed with no suggestion: nothing is attached by force.
After a person fills the `승인` column, a separate change adds the approved ids to each card's `evidence` (only additions; rule, value,
confidence and strength stay as they are).

Usage: story_card_evidence_review.py [--cards DIR] --write OUT.md
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml

PRE = Path(__file__).resolve().parents[1]
CARDS = PRE / "genre-cards"

# (key or None for any, regex over card name + rule, suggested ids, human basis)
RULES: list[tuple[str | None, str, list[str], str]] = [
    ("story.reveal_timing", r"80\s*[~–-]\s*90\s*%", ["POS-delayed-title"], "80~90% 지연 공개"),
    ("story.reveal_timing", r"70\s*[~–-]\s*85\s*%", ["POS-rofan-reveal"], "70–85% 리빌(창작 가설)"),
    ("story.reveal_timing", r"마지막\s*10\s*[~–-]\s*15\s*%", ["POS-twist-end"], "마지막 10~15% 재해석 반전"),
    ("story.trope_beat", r"60\s*[~–-]\s*70\s*%", ["POS-revenge-peak"], "60~70% 정점"),
    ("story.reveal_timing", r"단서|정보 비대칭|재해석|오해", ["SRC-MCKEE-STORY"], "단서·재해석 = 기대와 결과의 간극"),
    ("story.reveal_timing", r"복선", ["SRC-MCKEE-STORY"], "복선 = 심기와 회수"),
    ("story.trope_beat", r"복선|회수", ["SRC-MCKEE-STORY"], "복선 = 심기와 회수"),
    ("structure.act_structure", r"3막", ["SRC-YORK-WOODS", "SRC-FIELD-SCREENPLAY"], "3막 구조"),
    ("structure.act_structure", r"콜드\s*오픈|되감기", ["SRC-SNYDER-STC"], "결말 이미지 선공개(오프닝 이미지)"),
    ("structure.act_structure", r"갈등.*고조|고조.*반격|반격", ["SRC-MCKEE-STORY"], "고조와 전환"),
    ("structure.subplot", r".", ["SRC-TRUBY-ANATOMY"], "서브플롯"),
    ("hook.first_second", r".", ["SRC-DES17"], "첫 컷 갈등·이상 신호(DES-17)"),
    ("structure.cliffhanger_end", r".", ["SRC-DES17"], "회차 끝 새 질문(DES-17)"),
    ("structure.rehook", r".", ["SRC-DES17"], "재훅 배치(DES-17)"),
]
NO_MATCH = "맞는 작법 원칙을 찾지 못해 제안 없음"


def directives(cards_dir: Path):
    for f in sorted(Path(cards_dir).glob("*.yaml")):
        try:
            data = yaml.safe_load(f.read_text(encoding="utf-8"))
        except yaml.YAMLError:
            continue
        if not isinstance(data, dict):
            continue
        for d in data.get("directives") or []:
            if isinstance(d, dict) and d.get("dept") == "story-writer":
                yield f.stem, d


def build_review(cards_dir: Path = CARDS) -> list[dict]:
    rows = []
    for card, d in directives(cards_dir):
        rule = str(d.get("rule") or "")
        key = str(d.get("key") or "")
        suggested: list[str] = []
        basis: list[str] = []
        for rkey, pattern, ids, why in RULES:
            if (rkey is None or rkey == key) and re.search(pattern, f"{card} {rule}"):
                for i in ids:
                    if i not in suggested:
                        suggested.append(i)
                basis.append(why)
        rows.append({
            "id": str(d.get("id") or f"{card}:?"), "card": card, "key": key, "rule": rule,
            "confidence": str(d.get("confidence") or ""), "current_evidence": [str(e) for e in (d.get("evidence") or [])],
            "suggested": suggested, "basis": "; ".join(basis) or NO_MATCH,
        })
    return rows


def render_markdown(rows: list[dict]) -> str:
    matched = sum(1 for r in rows if r["suggested"])
    lines = [
        "# 장르 카드 story-writer 지시 근거 검토 목록 (DES-72 §2.7)", "",
        f"생성: `python3 video-preproduction-skills/scripts/story_card_evidence_review.py --write <이 파일>` · 지시 {len(rows)}개 중 제안이 있는 것 {matched}개.", "",
        "이 목록은 **제안**이다. 카드는 수정하지 않았고(`rule`·`value`·`confidence`·`strength` 포함) 아무 근거도 적용하지 않았다. 사람이 `승인` 열에 `Y`를 적은 행만 "
        "별도 변경에서 해당 카드의 `evidence`에 **추가**한다(작법서 근거는 실측이 아니므로 `confidence`는 올리지 않는다). 제안이 없는 행은 억지로 붙이지 않는다.", "",
        "| 지시 ID | 키 | 규칙(요약) | 현재 근거 | 제안 근거 | 판단 기준 | 승인 |", "|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        rule = (r["rule"][:60] + "…") if len(r["rule"]) > 60 else r["rule"]
        cur = "; ".join(e[:40] for e in r["current_evidence"]) or "-"
        lines.append(f"| {r['id']} | {r['key']} | {rule.replace('|', '/')} | {cur.replace('|', '/')} | {', '.join(r['suggested']) or '-'} | {r['basis']} |  |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--cards", type=Path, default=CARDS)
    ap.add_argument("--write", type=Path, required=True)
    a = ap.parse_args(argv)
    rows = build_review(a.cards)
    a.write.parent.mkdir(parents=True, exist_ok=True)
    a.write.write_text(render_markdown(rows), encoding="utf-8")
    print(f"wrote {a.write} ({len(rows)} rows)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
