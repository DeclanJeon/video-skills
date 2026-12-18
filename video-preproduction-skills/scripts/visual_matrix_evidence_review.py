#!/usr/bin/env python3
"""Review list for visual craft evidence on shot-grammar and emotion-direction matrices (DES-75 §2.3).

It proposes verified visual-craft sources (`SRC-*` from references/knowledge-source-registry.csv,
excluding incomplete copies) for each matrix row; a person approves before any matrix is edited.

Usage: visual_matrix_evidence_review.py --write OUT.md
       visual_matrix_evidence_review.py --apply REVIEW.md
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
SHOT_YAML = PRE / "cinematographer" / "references" / "shot-grammar-matrix.yaml"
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


def parse_approved_review(review_path: Path) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    """Return ({sg_id: [ids]}, {emo_id: [ids]}) for rows where `승인` == 'Y'."""
    sg: dict[str, list[str]] = {}
    emo: dict[str, list[str]] = {}
    blocked = incomplete_sources()
    for line in Path(review_path).read_text(encoding="utf-8").splitlines():
        if not (line.startswith("| shot-grammar |") or line.startswith("| emotion-direction |")):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 7:
            continue
        matrix, row_id, suggested_raw, approved = cells[0], cells[1], cells[4], cells[6]
        if approved.upper() != "Y" or not suggested_raw or suggested_raw == "-":
            continue
        ids = [s.strip() for s in suggested_raw.split(",") if s.strip() and s.strip() != "-" and s.strip() not in blocked]
        if not ids:
            continue
        if matrix == "shot-grammar":
            sg[row_id] = ids
        elif matrix == "emotion-direction":
            emo[row_id] = ids
    return sg, emo


def _apply_shot_yaml(yaml_path: Path, approved_sg: dict[str, list[str]]) -> int:
    """Append missing quoted SRC-* IDs into each approved rule's inline `sources: [...]` line."""
    import json
    lines = yaml_path.read_text(encoding="utf-8").splitlines(keepends=True)
    cur_rule: str | None = None
    added = 0
    for i, ln in enumerate(lines):
        m_rule = re.match(r"^\s*-\s+rule_id:\s*(\S+)\s*$", ln)
        if m_rule:
            cur_rule = m_rule.group(1)
            continue
        if cur_rule and cur_rule in approved_sg:
            m_src = re.match(r"^(\s*sources:\s*)(\[.*\])(\s*)$", ln.rstrip("\r\n"))
            if m_src:
                nl = "\r\n" if ln.endswith("\r\n") else "\n"
                cur_list = json.loads(m_src.group(2))
                new_items = [s for s in approved_sg[cur_rule] if s not in cur_list]
                if new_items:
                    cur_list.extend(new_items)
                    lines[i] = f"{m_src.group(1)}{json.dumps(cur_list, ensure_ascii=False)}{nl}"
                    added += len(new_items)
                cur_rule = None
    if added:
        yaml_path.write_text("".join(lines), encoding="utf-8")
    return added


FROZEN_EMO_IDS = {f"EMO-{i:02d}" for i in range(1, 23)}  # DES-61 D1: first 22 rows are byte-frozen


def _apply_emotion_csv(csv_path: Path, approved_emo: dict[str, list[str]]) -> int:
    """Append missing SRC-* IDs into `evidence_refs` of non-frozen rows (EMO-23+) preserving prior bytes."""
    raw_lines = csv_path.read_text(encoding="utf-8").splitlines(keepends=True)
    if not raw_lines:
        return 0
    header = next(csv.reader([raw_lines[0]]))
    ev_idx = header.index("evidence_refs")
    added = 0
    for i in range(1, len(raw_lines)):
        nl = "\r\n" if raw_lines[i].endswith("\r\n") else ("\n" if raw_lines[i].endswith("\n") else "")
        row = next(csv.reader([raw_lines[i].rstrip("\r\n")]))
        if not row:
            continue
        eid = row[0]
        if eid in FROZEN_EMO_IDS or eid not in approved_emo:
            continue
        existing = [x.strip() for x in row[ev_idx].split("|") if x.strip()]
        new_items = [s for s in approved_emo[eid] if s not in existing]
        if new_items:
            row[ev_idx] = "|".join(existing + new_items)
            import io
            buf = io.StringIO()
            csv.writer(buf, lineterminator=nl or "\n").writerow(row)
            raw_lines[i] = buf.getvalue()
            added += len(new_items)
    if added:
        csv_path.write_text("".join(raw_lines), encoding="utf-8")
    return added


def apply_review(review_path: Path, shot_yaml: Path = SHOT_YAML, shot_csv: Path = SHOT_MATRIX,
                 emo_csv: Path = EMO_MATRIX) -> dict[str, int]:
    approved_sg, approved_emo = parse_approved_review(review_path)
    sg_added = _apply_shot_yaml(shot_yaml, approved_sg) if approved_sg else 0
    if sg_added:
        import shot_grammar  # noqa: PLC0415
        shot_grammar.export_csv(shot_yaml, shot_csv)
    emo_added = _apply_emotion_csv(emo_csv, approved_emo) if approved_emo else 0
    return {"approved_sg": len(approved_sg), "sg_added": sg_added,
            "approved_emo": len(approved_emo), "emo_added": emo_added}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--write", type=Path)
    ap.add_argument("--apply", type=Path)
    a = ap.parse_args(argv)
    if bool(a.write) == bool(a.apply):
        ap.error("specify exactly one of --write or --apply")
    if a.write:
        rows = build_review()
        a.write.parent.mkdir(parents=True, exist_ok=True)
        a.write.write_text(render_markdown(rows), encoding="utf-8")
        print(f"wrote {a.write} ({len(rows)} rows)")
        return 0
    stats = apply_review(a.apply)
    print(f"applied {a.apply}: {stats}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
