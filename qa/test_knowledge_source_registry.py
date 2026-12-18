"""DES-72 §2.6: story-craft books are registered as concept-level sources (never as measured evidence)."""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "references" / "knowledge-source-registry.csv"
STORY_IDS = [
    "SRC-MCKEE-STORY", "SRC-TRUBY-ANATOMY", "SRC-VOGLER-JOURNEY", "SRC-NASH-STC-TV", "SRC-SNYDER-STC", "SRC-FIELD-SCREENPLAY",
    "SRC-YORK-WOODS", "SRC-CAMPBELL-HERO", "SRC-MOVSHOVITZ-PIXAR", "SRC-BLAZER-ANIM", "SRC-CULHANE-ANIM", "SRC-HOGAN-MIND",
    "SRC-HOOKS-ACTING", "SRC-BALDIE-24", "SRC-MINTO-PYRAMID", "SRC-KALIA-TED", "SRC-DUCA-DATASTORY",
]
BOUNDARY = "원문 복사 금지. 개념과 위치 메모만. 로컬 사본 재배포 금지"


def rows() -> list[dict]:
    with REGISTRY.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def test_registry_ids_unique_and_columns_complete():
    data = rows()
    ids = [r["source_id"] for r in data]
    assert len(ids) == len(set(ids))
    header = list(data[0].keys())
    assert all(None not in r and all(v is not None for v in r.values()) for r in data), "ragged row"
    assert header[:4] == ["source_id", "domain", "type", "title"]


def test_story_craft_sources_registered():
    by_id = {r["source_id"]: r for r in rows()}
    assert set(STORY_IDS) <= set(by_id)
    for sid in STORY_IDS:
        r = by_id[sid]
        assert r["type"] == "book" and r["access"] == "print_or_library"
        assert r["license_boundary"] == BOUNDARY, sid
        assert r["trust_tier"] in {"T1", "T2", "T3"} and r["last_checked"] == "2026-12-18"
        assert r["notes"].strip(), sid


def test_craft_books_never_claim_measured_trust():
    # craft convention only: the notes must say where the local copy lives or that it was not found, never a measured result
    for r in rows():
        if r["source_id"] in STORY_IDS:
            assert "measured" not in r["evidence_use"].lower()
