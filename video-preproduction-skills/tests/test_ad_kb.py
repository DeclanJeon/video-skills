"""ad-kb corpus files are repository text assets: UTF-8 without BOM and LF line endings."""
import csv
from pathlib import Path

KB = Path(__file__).resolve().parents[1] / "ad-kb"


def test_ad_corpus_csvs_have_portable_text_encoding():
    for name, rows_expected in (("ad_corpus_ledger.csv", 48), ("ad_corpus_rhythm.csv", 48)):
        data = (KB / name).read_bytes()
        assert not data.startswith(b"\xef\xbb\xbf"), name
        assert b"\r" not in data, name
        rows = list(csv.DictReader((KB / name).open(encoding="utf-8", newline="")))
        assert len(rows) == rows_expected
        assert rows[0]["id"] == "AD01"
