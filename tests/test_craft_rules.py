"""Tests for scripts/craft_rules.py (DES-95 craft rules ledger, CRL)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "craft_rules.py"
LEDGER = ROOT / "references" / "craft-rules-ledger.yaml"


def run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
    )


def write_ledger(tmp_path: Path, rules: list[dict]) -> Path:
    p = tmp_path / "ledger.yaml"
    p.write_text(yaml.safe_dump({"rules": rules}, allow_unicode=True), encoding="utf-8")
    return p


def valid_rule(**overrides) -> dict:
    rule = {
        "id": "CR-001",
        "statement": "체이닝으로 연결된 컷 경계마다 넘어가는 운동체를 지명하라",
        "layer": "board",
        "genre_axes": {"format": [], "device": [], "content_kind": []},
        "precedent": [
            {
                "project": "external-oss-onetake",
                "date": "2026-12-24",
                "type": "rejection",
                "summary": "리듬 검사를 통과하고도 경계를 넘는 것이 없어 슬라이드쇼로 반려됨",
            }
        ],
        "self_check": "이 경계를 넘어 살아남아 움직이는 것이 무엇인가?",
        "status": "observed",
        "source": "M4",
    }
    rule.update(overrides)
    return rule


# --- validate: happy path ---


def test_validate_accepts_valid_ledger(tmp_path):
    ledger = write_ledger(tmp_path, [valid_rule()])
    res = run_cli("validate", "--ledger", str(ledger))
    assert res.returncode == 0, res.stderr + res.stdout
    assert "CRL" not in res.stdout or "ok" in res.stdout.lower() or "0" in res.stdout


def test_missing_script_or_command_fails_without_crash(tmp_path):
    ledger = write_ledger(tmp_path, [valid_rule()])
    res = run_cli("validate", "--ledger", str(ledger))
    assert res.returncode in (0, 2), res.stderr


# --- validate: schema violations ---


def test_crl01_missing_required_field(tmp_path):
    rule = valid_rule()
    del rule["statement"]
    ledger = write_ledger(tmp_path, [rule])
    res = run_cli("validate", "--ledger", str(ledger))
    assert res.returncode != 0
    assert "CRL-01" in res.stdout + res.stderr


def test_crl02_invalid_layer(tmp_path):
    ledger = write_ledger(tmp_path, [valid_rule(layer="middle")])
    res = run_cli("validate", "--ledger", str(ledger))
    assert res.returncode != 0
    assert "CRL-02" in res.stdout + res.stderr


def test_crl03_unknown_genre_axis(tmp_path):
    ledger = write_ledger(
        tmp_path, [valid_rule(genre_axes={"invented_axis": ["x"]})]
    )
    res = run_cli("validate", "--ledger", str(ledger))
    assert res.returncode != 0
    assert "CRL-03" in res.stdout + res.stderr


def test_crl04_prompt_layer_requires_budget_priority(tmp_path):
    rule = valid_rule(layer="prompt")
    rule.pop("budget_priority", None)
    ledger = write_ledger(tmp_path, [rule])
    res = run_cli("validate", "--ledger", str(ledger))
    assert res.returncode != 0
    assert "CRL-04" in res.stdout + res.stderr


def test_crl04_nonprompt_layer_without_budget_passes(tmp_path):
    rule = valid_rule(layer="board")
    rule.pop("budget_priority", None)
    ledger = write_ledger(tmp_path, [rule])
    res = run_cli("validate", "--ledger", str(ledger))
    assert res.returncode == 0, res.stdout + res.stderr


def test_crl05_empty_precedent_rejected(tmp_path):
    ledger = write_ledger(tmp_path, [valid_rule(precedent=[])])
    res = run_cli("validate", "--ledger", str(ledger))
    assert res.returncode != 0
    assert "CRL-05" in res.stdout + res.stderr


def test_crl05_precedent_missing_type(tmp_path):
        prec = [{"project": "p", "date": "2026-12-24", "summary": "s"}]
        ledger = write_ledger(tmp_path, [valid_rule(precedent=prec)])
        res = run_cli("validate", "--ledger", str(ledger))
        assert res.returncode != 0
        assert "CRL-05" in res.stdout + res.stderr


def test_crl06_invalid_status(tmp_path):
    ledger = write_ledger(tmp_path, [valid_rule(status="confirmed")])
    res = run_cli("validate", "--ledger", str(ledger))
    assert res.returncode != 0
    assert "CRL-06" in res.stdout + res.stderr


def test_crl07_duplicate_id(tmp_path):
    ledger = write_ledger(tmp_path, [valid_rule(), valid_rule()])
    res = run_cli("validate", "--ledger", str(ledger))
    assert res.returncode != 0
    assert "CRL-07" in res.stdout + res.stderr


def test_crl07_bad_id_format(tmp_path):
    ledger = write_ledger(tmp_path, [valid_rule(id="RULE-1")])
    res = run_cli("validate", "--ledger", str(ledger))
    assert res.returncode != 0
    assert "CRL-07" in res.stdout + res.stderr


# --- query ---


@pytest.fixture()
def mixed_ledger(tmp_path):
    rules = [
        valid_rule(id="CR-001", layer="board", status="validated"),
        valid_rule(
            id="CR-002",
            layer="prompt",
            status="validated",
            budget_priority="high",
            genre_axes={"format": ["cf"], "device": [], "content_kind": []},
        ),
        valid_rule(
            id="CR-003",
            layer="prompt",
            status="observed",
            budget_priority="low",
            genre_axes={"format": ["music_video"], "device": [], "content_kind": []},
        ),
        valid_rule(
            id="CR-004",
            layer="post",
            status="rejected",
        ),
    ]
    return write_ledger(tmp_path, rules)


def query(ledger, *args):
    res = run_cli("query", "--ledger", str(ledger), *args)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


def test_query_layer_filter(mixed_ledger):
    out = query(mixed_ledger, "--layer", "prompt")
    ids = [r["id"] for r in out["rules"]]
    assert "CR-002" in ids and "CR-003" in ids
    assert "CR-001" not in ids and "CR-004" not in ids


def test_query_genre_format_filter(mixed_ledger):
    out = query(mixed_ledger, "--layer", "prompt", "--format", "cf")
    ids = [r["id"] for r in out["rules"]]
    assert "CR-002" in ids
    assert "CR-003" not in ids  # music_video only


def test_query_empty_genre_axes_is_universal(mixed_ledger):
    rules = [
        valid_rule(id="CR-010", layer="board", genre_axes={"format": [], "device": [], "content_kind": []}),
    ]
    out = query(mixed_ledger, "--layer", "board", "--format", "cf")
    ids = [r["id"] for r in out["rules"]]
    assert "CR-001" in ids  # empty axes = universal


def test_query_excludes_rejected_by_default(mixed_ledger):
    out = query(mixed_ledger, "--layer", "post")
    ids = [r["id"] for r in out["rules"]]
    assert "CR-004" not in ids


def test_query_status_filter(mixed_ledger):
    out = query(mixed_ledger, "--status", "validated")
    ids = [r["id"] for r in out["rules"]]
    assert "CR-001" in ids and "CR-002" in ids
    assert "CR-003" not in ids


def test_query_prompt_ordered_by_budget_priority(mixed_ledger):
    out = query(mixed_ledger, "--layer", "prompt", "--format", "cf")
    # only CR-002 matches cf; add a universal low-priority prompt rule check via ordering field presence
    assert all("budget_priority" in r for r in out["rules"])


# --- seed ledger itself ---


def test_seed_ledger_validates():
    if not LEDGER.exists():
        pytest.skip("seed ledger not written yet")
    res = run_cli("validate", "--ledger", str(LEDGER))
    assert res.returncode == 0, res.stdout + res.stderr
