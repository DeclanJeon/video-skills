"""DES-94 generation-unit partition: normal GENs and standalone previs units."""
import pytest

from scene_generation_units import partition_units


def _row(cut: str, gen: str = "GEN-01@v1", **extra):
    row = {"cut": cut, "gen": gen, "t_start": "0", "t_end": "3"}
    row.update(extra)
    return row


def test_partition_groups_normal_rows_by_base_gen():
    units, errors = partition_units([
        _row("S01-C01"),
        _row("S01-C02"),
        _row("S02-C01", gen="GEN-02@v3"),
    ])

    assert errors == []
    assert [u["unit_id"] for u in units] == ["GEN-01", "GEN-02"]
    assert units[0]["kind"] == "normal"
    assert units[0]["gen"] == "GEN-01"
    assert [r["cut"] for r in units[0]["cuts"]] == ["S01-C01", "S01-C02"]
    assert units[0]["previs_usage"] is None


def test_previs_row_becomes_standalone_pv_unit_and_leaves_normal_gen():
    units, errors = partition_units([
        _row("S01-C01"),
        _row("S01-C02", render_mode="previs_v2v"),
    ])

    assert errors == []
    assert [u["unit_id"] for u in units] == ["GEN-01", "PV-S01-C02"]
    assert [r["cut"] for r in units[0]["cuts"]] == ["S01-C01"]
    pv = units[1]
    assert pv["kind"] == "previs"
    assert pv["gen"] == "PV-S01-C02"
    assert pv["source_gen"] == "GEN-01"
    assert pv["previs_usage"] == "source_edit"
    assert [r["cut"] for r in pv["cuts"]] == ["S01-C02"]


def test_explicit_motion_reference_usage_is_preserved():
    units, errors = partition_units([
        _row("S01-C01", render_mode="previs_v2v", previs_usage="motion_reference"),
    ])

    assert errors == []
    assert units[0]["unit_id"] == "PV-S01-C01"
    assert units[0]["previs_usage"] == "motion_reference"


def test_every_cut_is_assigned_exactly_once_or_reported():
    units, errors = partition_units([
        _row("S01-C01"),
        _row("S01-C01"),
        _row("S01-C02", gen=""),
    ])

    assert units == []
    assert any("duplicate" in e and "S01-C01" in e for e in errors)
    assert any("missing gen" in e and "S01-C02" in e for e in errors)


def test_invalid_previs_usage_is_an_error():
    units, errors = partition_units([
        _row("S01-C01", render_mode="previs_v2v", previs_usage="copy_colors"),
    ])

    assert units == []
    assert any("previs_usage" in e for e in errors)
