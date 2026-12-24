"""Tests for scripts/carry_lint.py (DES-95 carry contract, G1 — design-time carry)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "carry_lint.py"


def run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
    )


def write_seq(tmp_path: Path, links: list[dict]) -> Path:
    p = tmp_path / "seq.json"
    p.write_text(json.dumps({"links": links}, ensure_ascii=False), encoding="utf-8")
    return p


def link(a: str, b: str, relation: str, **extra) -> dict:
    out = {"from_cut_id": a, "to_cut_id": b, "relation": relation}
    out.update(extra)
    return out


def test_chained_relation_without_carry_warns(tmp_path):
    seq = write_seq(tmp_path, [link("S01-C01", "S01-C02", "continuous_action")])
    res = run_cli(str(seq))
    assert res.returncode == 0  # advisory never blocks
    assert "CRY-01" in res.stdout


def test_chained_relation_with_carry_is_clean(tmp_path):
    seq = write_seq(
        tmp_path,
        [link("S01-C01", "S01-C02", "continuous_action", carry="카메라 푸시인이 경계를 넘는다")],
    )
    res = run_cli(str(seq))
    assert res.returncode == 0
    assert "CRY-01" not in res.stdout


def test_empty_carry_string_warns(tmp_path):
    seq = write_seq(tmp_path, [link("S01-C01", "S01-C02", "angle_change", carry="  ")])
    res = run_cli(str(seq))
    assert "CRY-01" in res.stdout


def test_non_chained_relation_exempt(tmp_path):
    # time jumps / flashbacks are not chaining relations — no carry required
    seq = write_seq(tmp_path, [link("S01-C01", "S01-C02", "time_jump")])
    res = run_cli(str(seq))
    assert res.returncode == 0
    assert "CRY-01" not in res.stdout


def test_all_chaining_relations_covered(tmp_path):
    links = [
        link("C1", "C2", "continuous_action"),
        link("C2", "C3", "angle_change"),
        link("C3", "C4", "reaction"),
        link("C4", "C5", "spatial_move"),
    ]
    seq = write_seq(tmp_path, links)
    res = run_cli(str(seq))
    assert res.stdout.count("CRY-01") == 4


def test_json_output(tmp_path):
    seq = write_seq(tmp_path, [link("C1", "C2", "continuous_action")])
    res = run_cli(str(seq), "--json")
    out = json.loads(res.stdout)
    assert out["findings"][0]["code"] == "CRY-01"
    assert out["findings"][0]["severity"] == "warning"
    assert out["unexamined"] is False or "unexamined" in out


def test_unreadable_input_reports_unexamined(tmp_path):
    res = run_cli(str(tmp_path / "missing.json"))
    assert res.returncode == 2
    assert "unexamined" in res.stdout + res.stderr or "cannot" in res.stdout + res.stderr


def test_missing_links_key_is_unexamined_not_ok(tmp_path):
    p = tmp_path / "wrong.json"
    p.write_text(json.dumps({"shots": []}), encoding="utf-8")
    res = run_cli(str(p))
    assert res.returncode == 2, "input without a links list is unexaminable, never a pass"
    assert "ok" not in res.stdout.lower() or "unexamined" in res.stdout + res.stderr


def test_links_not_a_list_is_unexamined(tmp_path):
    p = tmp_path / "bad.json"
    p.write_text(json.dumps({"links": "nope"}), encoding="utf-8")
    res = run_cli(str(p))
    assert res.returncode == 2
