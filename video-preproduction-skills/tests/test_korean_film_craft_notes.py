"""Korean film clip observation notes (2026-12-22): format, source, and conditional loads."""
from __future__ import annotations

import csv
import re
from pathlib import Path

PRE = Path(__file__).resolve().parents[1]
ROOT = PRE.parent
REGISTRY = ROOT / "references" / "knowledge-source-registry.csv"
BULLETS = ("- 무엇:", "- 언제:", "- 쓰지 않을 때:", "- 연결:")
NOTES = [
    (PRE / "cinematographer/references/korean-film-frame-notes.md", "cinematographer/SKILL.md"),
    (PRE / "cinematographer/references/korean-film-shot-notes.md", "cinematographer/SKILL.md"),
    (PRE / "lighting-director/references/korean-film-lighting-notes.md", "lighting-director/SKILL.md"),
    (PRE / "performance-director/references/korean-film-acting-notes.md", "performance-director/SKILL.md"),
    (PRE / "film-editor/references/korean-film-editing-notes.md", "film-editor/SKILL.md"),
]


def _registry() -> dict[str, dict]:
    with REGISTRY.open(encoding="utf-8", newline="") as fh:
        return {r["source_id"]: r for r in csv.DictReader(fh)}


def test_corpus_source_registered():
    reg = _registry()
    assert "SRC-KFILM-CLIPS-20261222" in reg
    assert reg["SRC-KFILM-CLIPS-20261222"]["trust_tier"] == "INT"


def test_notes_follow_four_line_format_and_cite_registered_source():
    reg = _registry()
    for path, _ in NOTES:
        text = path.read_text(encoding="utf-8")
        assert len(text.splitlines()) <= 160, path.name
        head = text.split("### ", 1)[0]
        assert "confidence: I" in head
        items = re.findall(r"^### (.+)\n((?:- .*\n?)+)", text, re.M)
        assert items, path.name
        for title, block in items:
            bullets = [ln for ln in block.splitlines() if ln.startswith("- ")]
            assert len(bullets) == 4 and all(b.startswith(p) for b, p in zip(bullets, BULLETS)), f"{path.name}: {title}"
        for sid in set(re.findall(r"SRC-[A-Z0-9-]+", text)):
            assert sid in reg, f"{path.name}: unknown source {sid}"


def test_department_skills_load_notes_conditionally():
    for path, skill in NOTES:
        body = (PRE / skill).read_text(encoding="utf-8")
        assert f"references/{path.name}" in body, f"{skill} must link {path.name}"
        assert "조건부 로드" in body


def test_observed_catalog_schema_and_wiring():
    path = PRE / "cinematographer/references/korean-film-observed-catalog.csv"
    with path.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert len({r["id"] for r in rows}) == len(rows) > 0
    for r in rows:
        assert all((v or "").strip() for v in r.values()), r["id"]
        assert r["area"] in {"shot", "act", "light", "edit"} and r["origin"] in {"korean_collection", "foreign"}
        assert "@" in r["evidence"] and r["source_id"] in _registry(), r["id"]
    for _, skill in NOTES:
        body = (PRE / skill).read_text(encoding="utf-8")
        links = re.findall(r"\(([^()\s]*korean-film-observed-catalog\.csv)\)", body)
        assert links and all(((PRE / skill).parent / x).resolve() == path for x in links), skill
