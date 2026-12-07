"""DES-40 ad blueprint validator tests."""
import copy
import csv
import json
from pathlib import Path

import pytest

import ad_blueprint_check as abc

KB = Path(__file__).resolve().parents[1] / "ad-kb"


def base():
    return {
        "archetype": {"primary": "A2"},
        "duration_s": 30,
        "aspect": "16:9",
        "product_first_s": 1.0,
        "brand_first_s": 26.0,
        "product_exposure_mode": "immediate",
        "brand_exposure_mode": "end_reveal",
        "closing": {"start_s": 26.0, "duration_s": 4.0, "elements": ["lockup", "slogan"], "hold": True, "text_source": "post"},
        "disclosure": {"ai_label": True},
    }


def codes(rep, kind):
    return {f["code"] for f in rep[kind]}


def test_valid_blueprint_passes_clean():
    rep = abc.check(base())
    assert rep["verdict"] == "PASS" and not rep["errors"] and not rep["warnings"]


def test_ab01_missing_required():
    bp = base(); del bp["closing"]
    assert "AB01" in codes(abc.check(bp), "errors")


def test_ab02_enum_and_unknown_field():
    bp = base(); bp["aspect"] = "21:9"; bp["bogus"] = 1
    assert "AB02" in codes(abc.check(bp), "errors")


def test_ab03_null_exposure_requires_declaration():
    bp = base(); bp["brand_first_s"] = None; bp["brand_exposure_mode"] = "none"
    assert "AB03" in codes(abc.check(bp), "errors")
    bp["brandless"] = True
    assert not abc.check(bp)["errors"]


def test_ab05_generated_closing_text_is_error():
    bp = base(); bp["closing"]["text_source"] = "generated"
    assert "AB05" in codes(abc.check(bp), "errors")


def test_ab06_mode_time_mismatch_is_warning_only():
    bp = base(); bp["product_exposure_mode"] = "delayed_reveal"
    rep = abc.check(bp)
    assert "AB06" in codes(rep, "warnings") and rep["verdict"] == "PASS"
    bp = base(); bp["brand_first_s"] = 10.0
    assert "AB06" in codes(abc.check(bp), "warnings")


def test_ab04_closing_length_bounds():
    bp = base(); bp["closing"]["duration_s"] = 0.5; bp["closing"]["start_s"] = 29.0
    assert "AB04" in codes(abc.check(bp), "warnings")
    bp = base(); bp["closing"]["duration_s"] = 10.0; bp["closing"]["start_s"] = 20.0
    assert "AB04" in codes(abc.check(bp), "warnings")


def test_ab08_morph_needs_beats():
    bp = base(); bp["archetype"]["primary"] = "A8"
    assert "AB08" in codes(abc.check(bp), "warnings")
    bp["beats"] = [{"t": 0, "event": "a"}, {"t": 6, "event": "b"}, {"t": 12, "event": "c"}]
    assert "AB08" not in codes(abc.check(bp), "warnings")


def test_ab11_anti_ad_forbids_opening_overlay():
    bp = base(); bp["brand_exposure_mode"] = "overlay_from_start"; bp["brand_first_s"] = 0.0
    assert "AB11" in codes(abc.check(bp, anti_ad=True), "errors")
    assert "AB11" not in codes(abc.check(bp, anti_ad=False), "errors")


def test_ab07_takes_shorter_than_runtime():
    bp = base(); bp["takes"] = [{"id": "T1", "length_s": 5}]
    assert "AB07" in codes(abc.check(bp), "warnings")


def test_ab10_disclosure_missing_warns():
    bp = base(); del bp["disclosure"]
    assert "AB10" in codes(abc.check(bp), "warnings")


def test_cli_exit_codes(tmp_path):
    good = tmp_path / "g.json"; good.write_text(json.dumps(base()))
    assert abc.main(["--blueprint", str(good)]) == 0
    bad = base(); bad["closing"]["text_source"] = "generated"
    p = tmp_path / "b.json"; p.write_text(json.dumps(bad))
    assert abc.main(["--blueprint", str(p)]) == 1
    warn = base(); warn["product_exposure_mode"] = "delayed_reveal"
    w = tmp_path / "w.json"; w.write_text(json.dumps(warn))
    assert abc.main(["--blueprint", str(w)]) == 0
    assert abc.main(["--blueprint", str(w), "--strict"]) == 1
    assert abc.main(["--blueprint", str(tmp_path / "missing.json")]) == 2


def synth(row):
    """Build a blueprint from an observed corpus row. Calibration only: derived from the same data
    the thresholds came from, so passing proves schema/validator coherence, not predictive validity."""
    dur = float(row["duration_s"])
    pf = float(row["product_first_s"]) if row["product_first_s"] else None
    bf = float(row["brand_first_s"]) if row["brand_first_s"] else None
    pm = "none" if pf is None else ("immediate" if pf / dur <= 0.05 else ("mid" if pf / dur <= 0.40 else "delayed_reveal"))
    bm = "none" if bf is None else ("overlay_from_start" if bf <= 3.0 else ("end_reveal" if bf / dur >= 0.80 else "mid"))
    cl = float(row["closing_s"])
    return {
        "archetype": {"primary": row["archetype"].split()[0]},
        "duration_s": dur, "aspect": "16:9",
        "product_first_s": pf, "brand_first_s": bf,
        "productless": pf is None, "brandless": bf is None,
        "product_exposure_mode": pm, "brand_exposure_mode": bm,
        "closing": {"start_s": round(dur - cl, 1), "duration_s": cl, "elements": ["lockup"], "text_source": "post"},
        "disclosure": {"spec_ad_label": False},
        "beats": [{"t": 0, "event": "a"}, {"t": 1, "event": "b"}, {"t": 2, "event": "c"}],
    }


def test_reference_corpus_blueprints_have_no_errors():
    rows = list(csv.DictReader((KB / "ad_corpus_ledger.csv").open(encoding="utf-8-sig")))
    assert len(rows) == 48
    checked = 0
    for row in rows:
        if float(row["closing_s"]) <= 0:
            continue  # six ads have no closing block; AB04 would only warn
        rep = abc.check(synth(row))
        assert not rep["errors"], (row["id"], rep["errors"])
        checked += 1
    assert checked == 42
