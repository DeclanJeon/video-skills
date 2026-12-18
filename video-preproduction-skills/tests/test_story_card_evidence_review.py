"""DES-72 §2.7: a review list for story-writer card evidence. It proposes; it never edits a card."""
from __future__ import annotations

import csv
import hashlib
import subprocess
import sys
from pathlib import Path

import yaml

PRE = Path(__file__).resolve().parents[1]
ROOT = PRE.parent
sys.path.insert(0, str(PRE / "scripts"))

import story_card_evidence_review as rv  # noqa: E402

CARDS = PRE / "genre-cards"


def direct_scan() -> int:
    n = 0
    for f in sorted(CARDS.glob("*.yaml")):
        try:
            data = yaml.safe_load(f.read_text(encoding="utf-8"))
        except yaml.YAMLError:
            continue
        if isinstance(data, dict):
            n += sum(1 for d in data.get("directives") or [] if isinstance(d, dict) and d.get("dept") == "story-writer")
    return n


def test_one_row_per_story_writer_directive():
    rows = rv.build_review(CARDS)
    assert len(rows) == direct_scan() and len(rows) > 0
    assert len({r["id"] for r in rows}) == len(rows)
    for r in rows:
        assert set(r) >= {"id", "card", "key", "rule", "confidence", "current_evidence", "suggested", "basis"}


def test_suggestions_are_registered_ids():
    with (ROOT / "references/knowledge-source-registry.csv").open(encoding="utf-8", newline="") as fh:
        registered = {r["source_id"] for r in csv.DictReader(fh)}
    positions = set(yaml.safe_load((ROOT / "references/story-structure-profiles.yaml").read_text(encoding="utf-8"))["positions"])
    for r in rv.build_review(CARDS):
        for sid in r["suggested"]:
            assert sid in registered or sid in positions, (r["id"], sid)


def test_position_cards_get_their_position_id():
    rows = {r["id"]: r for r in rv.build_review(CARDS)}
    revenge = rows["GDC-subgenre.revenge_betrayal.D01"]
    assert "POS-revenge-peak" in revenge["suggested"] and "60" in revenge["basis"]
    twist = next(r for r in rows.values() if r["card"].startswith("device.twist_end") and r["key"] == "story.reveal_timing")
    assert "POS-twist-end" in twist["suggested"]
    delayed = next(r for r in rows.values() if r["card"].startswith("device.delayed_reveal"))
    assert "POS-delayed-title" in delayed["suggested"]


def test_rows_without_a_match_are_listed_with_none():
    rows = rv.build_review(CARDS)
    none = [r for r in rows if not r["suggested"]]
    assert none and all(r["basis"] for r in none)
    assert any(r["key"] == "story.cast_size" for r in none)


def test_review_never_touches_cards(tmp_path):
    before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in CARDS.glob("*.yaml")}
    out = tmp_path / "review.md"
    proc = subprocess.run([sys.executable, str(PRE / "scripts/story_card_evidence_review.py"), "--write", str(out)], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    after = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in CARDS.glob("*.yaml")}
    assert before == after and out.is_file()


def test_markdown_has_approval_columns(tmp_path):
    out = tmp_path / "review.md"
    subprocess.run([sys.executable, str(PRE / "scripts/story_card_evidence_review.py"), "--write", str(out)], check=True, capture_output=True)
    text = out.read_text(encoding="utf-8")
    header = next(ln for ln in text.splitlines() if ln.startswith("| 지시 ID"))
    assert "제안 근거" in header and "승인" in header
    body = [ln for ln in text.splitlines() if ln.startswith("| GDC-")]
    assert len(body) == direct_scan() and all(ln.rstrip().endswith("|  |") for ln in body)
    assert "적용하지 않았다" in text
