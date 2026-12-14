"""DES-62 §4.17: lint codes are owned, unique, well-formed, and never equal a rule id."""
import csv
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import lint_code_registry as lcr  # noqa: E402


def row(code, **kw):
    base = {"code": code, "family": code[:2], "owner_doc": "X", "tool": "t.py", "severity_default": "warning", "namespace": "lint",
            "status": "active", "legacy": "false", "message_summary": ""}
    return {**base, **kw}


def sc(**kw):
    base = {"emitted": {}, "documented": {}, "rule_ids": {}, "shorthand_docs": []}
    return {**base, **kw}


def codes(found):
    return {f["code"] for f in found}


def test_real_repository_registry_is_consistent():
    assert [f for f in lcr.check() if f["severity"] == "error"] == []


def test_every_emitted_code_must_be_registered():
    assert "LR04" in codes(lcr.check(sc=sc(emitted={"ZZ01": ["a.py"]}), rows=[row("ZZ00", status="reserved")]))
    assert lcr.check(sc=sc(emitted={"ZZ01": ["a.py"]}), rows=[row("ZZ01")]) == []


def test_duplicate_registration_is_rejected():
    assert "LR01" in codes(lcr.check(sc=sc(), rows=[row("ZZ01"), row("ZZ01", owner_doc="Y")]))


def test_new_lint_codes_need_the_new_format_but_legacy_codes_do_not():
    assert "LR03" in codes(lcr.check(sc=sc(), rows=[row("Z1")]))
    assert lcr.check(sc=sc(), rows=[row("BN-P01", legacy="true")]) == []


def test_reserved_code_must_not_be_emitted():
    assert "LR05" in codes(lcr.check(sc=sc(emitted={"ZZ01": ["a.py"]}), rows=[row("ZZ01", status="reserved")]))


def test_lint_code_equal_to_rule_id_is_a_collision_unless_legacy():
    ids = {"ZZ01": "m.csv"}
    assert "LR06" in codes(lcr.check(sc=sc(rule_ids=ids), rows=[row("ZZ01")]))
    assert lcr.check(sc=sc(rule_ids=ids), rows=[row("ZZ01", legacy="true")]) == []


def test_bad_vocabulary_is_rejected():
    assert "LR02" in codes(lcr.check(sc=sc(), rows=[row("ZZ01", severity_default="warn")]))
    assert "LR02" in codes(lcr.check(sc=sc(), rows=[row("ZZ01", status="live")]))
    assert "LR02" in codes(lcr.check(sc=sc(), rows=[row("ZZ01", namespace="other")]))


def test_prefix_reservation_protects_the_owner():
    rows = [row("TE00", family="TE", status="reserved", owner_doc="DES-62"), row("TE01", family="TE", owner_doc="DES-99")]
    assert "LR08" in codes(lcr.check(sc=sc(), rows=rows))
    rows[1]["owner_doc"] = "DES-62"
    assert lcr.check(sc=sc(), rows=rows) == []


def test_shorthand_in_docs_is_reported():
    assert "LR07" in codes(lcr.check(sc=sc(shorthand_docs=["d.md"]), rows=[]))


def test_scan_ignores_explanatory_shorthand_and_finds_emitted_codes(tmp_path):
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "tool.py").write_text("add('ZZ01', 'x')\nfindings.append({'code': 'ZZ02'})\n", encoding="utf-8")
    d = tmp_path / "docs/superpowers/plans"
    d.mkdir(parents=True)
    (d / "p.md").write_text("속기 `TE02/03` 금지\n`ZZ01`\n", encoding="utf-8")
    got = lcr.scan(tmp_path)
    assert set(got["emitted"]) == {"ZZ01", "ZZ02"} and got["shorthand_docs"] == [] and "ZZ01" in got["documented"]


def test_registry_header_is_fixed(tmp_path):
    (tmp_path / "references").mkdir()
    (tmp_path / "references/lint-code-registry.csv").write_text("code,x\n", encoding="utf-8")
    with pytest.raises(ValueError):
        lcr.load_registry(tmp_path)


def test_init_never_overwrites(tmp_path):
    (tmp_path / "references").mkdir()
    (tmp_path / "references/lint-code-registry.csv").write_text("x", encoding="utf-8")
    with pytest.raises(FileExistsError):
        lcr.init(tmp_path)
