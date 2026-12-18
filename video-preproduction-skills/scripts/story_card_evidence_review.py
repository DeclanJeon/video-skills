#!/usr/bin/env python3
"""Review list for the evidence of story-writer card directives (DES-72 §2.7). It proposes; a person approves; it never edits a card.

Most story-writer directives (96 of 105 on 2026-12-18) carry confidence `I` with the evidence "관행 기반(공개 연출 상식)". This tool lists, for
each directive, craft sources (registry `SRC-…`) or position ids (`POS-…`, references/story-structure-profiles.yaml) that *may* back it, with
the matched keyword as the basis. A directive without a plausible craft principle is listed with no suggestion: nothing is attached by force.
After a person fills the `승인` column, a separate change adds the approved ids to each card's `evidence` (only additions; rule, value,
confidence and strength stay as they are).

Usage: story_card_evidence_review.py [--cards DIR] --write OUT.md
       story_card_evidence_review.py [--cards DIR] --apply REVIEW.md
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


def parse_approved_review(review_path: Path) -> list[tuple[str, list[str]]]:
    """Return [(directive_id, [suggested_ids])] for rows where `승인` == 'Y'."""
    out: list[tuple[str, list[str]]] = []
    for line in Path(review_path).read_text(encoding="utf-8").splitlines():
        if not line.startswith("| GDC-"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 7:
            continue
        did, suggested_raw, approved = cells[0], cells[4], cells[6]
        if approved.upper() != "Y" or not suggested_raw or suggested_raw == "-":
            continue
        ids = [s.strip() for s in suggested_raw.split(",") if s.strip() and s.strip() != "-"]
        if ids:
            out.append((did, ids))
    return out


def _insert_evidence_lines(text: str, directive_id: str, new_ids: list[str]) -> tuple[str, int]:
    """Insert missing `- <id>` lines into `directive_id`'s `evidence:` block without touching other fields."""
    lines = text.splitlines(keepends=True)
    id_re = re.compile(rf"^(\s*)-\s+id:\s*{re.escape(directive_id)}\s*$")
    start_idx = next((i for i, ln in enumerate(lines) if id_re.match(ln)), None)
    if start_idx is None:
        return text, 0
    # Find end of this directive item (next `- id:` at same indent or EOF)
    end_idx = len(lines)
    for i in range(start_idx + 1, len(lines)):
        if re.match(r"^\s*-\s+id:\s*\S+", lines[i]):
            end_idx = i
            break
    ev_idx = next((i for i in range(start_idx + 1, end_idx) if re.match(r"^\s*evidence:\s*$", lines[i])), None)
    if ev_idx is None:
        return text, 0
    ev_indent = re.match(r"^(\s*)evidence:", lines[ev_idx]).group(1)
    # Find existing items in evidence list
    item_re = re.compile(rf"^{re.escape(ev_indent)}-\s+(.*)$")
    existing: set[str] = set()
    insert_at = ev_idx + 1
    for i in range(ev_idx + 1, end_idx):
        m = item_re.match(lines[i].rstrip("\r\n"))
        if m:
            existing.add(m.group(1).strip().strip("'\""))
            insert_at = i + 1
        elif lines[i].strip() and not lines[i].startswith(ev_indent + " "):
            break
    to_add = [nid for nid in new_ids if nid not in existing]
    if not to_add:
        return text, 0
    nl = "\r\n" if lines[ev_idx].endswith("\r\n") else "\n"
    added_lines = [f"{ev_indent}- {nid}{nl}" for nid in to_add]
    updated = lines[:insert_at] + added_lines + lines[insert_at:]
    return "".join(updated), len(to_add)


def apply_review(review_path: Path, cards_dir: Path = CARDS) -> dict[str, int]:
    approved = parse_approved_review(review_path)
    want = dict(approved)
    files_changed = 0
    directives_updated = 0
    ids_added = 0
    for f in sorted(Path(cards_dir).glob("*.yaml")):
        if f.name == "keys.yaml":
            continue
        orig = f.read_text(encoding="utf-8")
        cur = orig
        for did, new_ids in want.items():
            if did in cur:
                cur, added = _insert_evidence_lines(cur, did, new_ids)
                if added:
                    directives_updated += 1
                    ids_added += added
        if cur != orig:
            f.write_text(cur, encoding="utf-8")
            files_changed += 1
    return {"approved_rows": len(approved), "files_changed": files_changed,
            "directives_updated": directives_updated, "ids_added": ids_added}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--cards", type=Path, default=CARDS)
    ap.add_argument("--write", type=Path)
    ap.add_argument("--apply", type=Path)
    a = ap.parse_args(argv)
    if bool(a.write) == bool(a.apply):
        ap.error("specify exactly one of --write or --apply")
    if a.write:
        rows = build_review(a.cards)
        a.write.parent.mkdir(parents=True, exist_ok=True)
        a.write.write_text(render_markdown(rows), encoding="utf-8")
        print(f"wrote {a.write} ({len(rows)} rows)")
        return 0
    stats = apply_review(a.apply, a.cards)
    print(f"applied {a.apply}: {stats}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
