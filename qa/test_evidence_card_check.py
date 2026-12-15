"""DES-61 D0: an evidence card is one rule with a source, a real locator and a transfer risk; unverified cards are never citable."""
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import evidence_card_check as ec  # noqa: E402

GOOD = {"card_id": "EV-AFFECT-0001", "source_id": "SRC-X", "claim": "정서는 두 축 평면에 놓을 수 있다", "kind": "model",
        "locator": "p.1161 Fig.1", "transfer_risk": "자기보고 기반", "license_boundary": "요약+링크", "status": "read"}


def put(root, card, domain="affect", name=None):
    d = root / ec.CARD_DIR / domain
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{name or card['card_id']}.yaml").write_text(yaml.safe_dump(card, allow_unicode=True), encoding="utf-8")


def reg(root, ids=("SRC-X",)):
    (root / "references").mkdir(exist_ok=True)
    (root / ec.SOURCES).write_text("source_id,domain\n" + "\n".join(f"{i},d" for i in ids) + "\n", encoding="utf-8")


def test_good_card_passes(tmp_path):
    reg(tmp_path)
    put(tmp_path, GOOD)
    assert ec.validate_all(tmp_path) == []


@pytest.mark.parametrize("field", ec.REQUIRED)
def test_every_required_field_is_enforced(field):
    card = {k: v for k, v in GOOD.items() if k != field}
    assert any(field in e for e in ec.validate_card(card))


def test_claim_over_limit_is_treated_as_copying():
    assert any("summarize" in e for e in ec.validate_card({**GOOD, "claim": "x" * 301}))


def test_unverified_card_cannot_invent_a_page_and_read_card_needs_one():
    assert any("start its locator" in e for e in ec.validate_card({**GOOD, "status": "unverified", "locator": "p.12"}))
    assert ec.validate_card({**GOOD, "status": "unverified", "locator": "unverified: from memory"}) == []
    assert any("real locator" in e for e in ec.validate_card({**GOOD, "status": "read", "locator": "unverified: x"}))


def test_card_id_format_domain_directory_and_file_name(tmp_path):
    reg(tmp_path)
    assert any("must match" in e for e in ec.validate_card({**GOOD, "card_id": "EV-1"}))
    put(tmp_path, GOOD, domain="sound")
    errs = ec.validate_all(tmp_path)
    assert any("directory named 'affect'" in e for e in errs)
    put(tmp_path, GOOD, name="other")
    assert any("file name" in e for e in ec.validate_all(tmp_path))


def test_unknown_source_and_duplicate_ids(tmp_path):
    reg(tmp_path, ids=("SRC-Y",))
    put(tmp_path, GOOD)
    assert any("not in" in e for e in ec.validate_all(tmp_path))
    reg(tmp_path)
    (tmp_path / ec.CARD_DIR / "affect" / "copy.yaml").write_text(yaml.safe_dump({**GOOD}, allow_unicode=True), encoding="utf-8")
    assert any("duplicate" in e for e in ec.validate_all(tmp_path))


def test_is_citable_only_for_read_or_cross_checked(tmp_path):
    reg(tmp_path)
    put(tmp_path, GOOD)
    put(tmp_path, {**GOOD, "card_id": "EV-AFFECT-0002", "status": "unverified", "locator": "unverified: memory"})
    assert ec.is_citable("EV-AFFECT-0001", tmp_path) and not ec.is_citable("EV-AFFECT-0002", tmp_path) and not ec.is_citable("EV-AFFECT-9999", tmp_path)


def test_real_repository_cards_validate_and_papers_are_bibliographic_only_until_read():
    assert ec.validate_all() == []
    import csv
    rows = {r["source_id"]: r for r in csv.DictReader((ec.ROOT / ec.SOURCES).open(encoding="utf-8"))}
    for sid in ("SRC-RUSSELL-CIRCUMPLEX", "SRC-EKMAN-FACS", "SRC-GROSS-1998"):
        assert rows[sid]["access"] in ("unverified", "bibliographic_verified")
        if rows[sid]["access"] == "bibliographic_verified":                  # checked against a bibliographic database, never read: it must carry a DOI link and a date
            assert rows[sid]["url"].startswith("https://doi.org/") and rows[sid]["last_checked"] != "unchecked"
        else:
            assert rows[sid]["last_checked"] == "unchecked"
    for sid in ("SRC-HALL-HIDDEN", "SRC-LABAN-EFFORT", "SRC-MURCH-DENSE"):     # weak or no database match: stay unverified
        assert rows[sid]["access"] == "unverified"


def test_a_read_card_cannot_cite_a_source_that_was_only_matched_bibliographically(tmp_path):
    (tmp_path / "references").mkdir()
    (tmp_path / "references/knowledge-source-registry.csv").write_text("source_id,access\nSRC-A,bibliographic_verified\nSRC-B,reachable\n", encoding="utf-8")
    put(tmp_path, {**GOOD, "card_id": "EV-AFFECT-0001", "source_id": "SRC-A", "status": "read", "locator": "p.3"})
    put(tmp_path, {**GOOD, "card_id": "EV-AFFECT-0002", "source_id": "SRC-B", "status": "read", "locator": "p.3"})
    errs = ec.validate_all(tmp_path)
    assert any("EV-AFFECT-0001" in e and "was not opened" in e or "only 'bibliographic_verified'" in e for e in errs)
    assert not any("0002" in e and "was not opened" in e for e in errs)
