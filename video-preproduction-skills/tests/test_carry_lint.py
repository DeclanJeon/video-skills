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


# --- CSV mode: real board artifacts (index.csv, DES-03 §4.2) ---

def write_csv(tmp_path: Path, rows: list[dict], extra_cols: tuple = ()) -> Path:
    cols = ["cut", "join_relation", "segments", *extra_cols]
    lines = [",".join(cols)]
    for r in rows:
        lines.append(",".join(r.get(c, "") for c in cols))
    p = tmp_path / "index.csv"
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def test_csv_chained_row_without_carry_warns(tmp_path):
    p = write_csv(tmp_path, [
        {"cut": "S01-C01"},
        {"cut": "S01-C02", "join_relation": "continuous_action"},
    ])
    res = run_cli(str(p))
    assert res.returncode == 0  # advisory never blocks
    assert "CRY-01" in res.stdout
    assert "S01-C02" in res.stdout


def test_csv_chained_row_with_carry_column_is_clean(tmp_path):
    p = write_csv(tmp_path, [
        {"cut": "S01-C01"},
        {"cut": "S01-C02", "join_relation": "continuous_action", "carry": "카메라 푸시인"},
    ], extra_cols=("carry",))
    res = run_cli(str(p))
    assert res.returncode == 0
    assert "CRY-01" not in res.stdout


def test_csv_time_elision_is_exempt(tmp_path):
    p = write_csv(tmp_path, [
        {"cut": "S01-C01"},
        {"cut": "S02-C01", "join_relation": "time_elision"},
    ])
    res = run_cli(str(p))
    assert res.returncode == 0
    assert "CRY-01" not in res.stdout


def test_csv_missing_join_relation_column_is_unexaminable(tmp_path):
    # false-pass lesson: input that cannot be examined must never pass silently
    p = tmp_path / "index.csv"
    p.write_text("cut,scene\nS01-C01,SCR@v1.S01\n", encoding="utf-8")
    res = run_cli(str(p))
    assert res.returncode == 2


def test_csv_lcut_segments_counts_as_named_carry(tmp_path):
    # lcut:D001>S01-C02 on the dialogue owner's row means audio crosses into S01-C02
    p = write_csv(tmp_path, [
        {"cut": "S01-C01", "segments": "lcut:D001>S01-C02"},
        {"cut": "S01-C02", "join_relation": "continuous_action"},
    ])
    res = run_cli(str(p))
    assert res.returncode == 0
    assert "CRY-01" not in res.stdout


def test_csv_lcut_pointing_elsewhere_does_not_satisfy(tmp_path):
    p = write_csv(tmp_path, [
        {"cut": "S01-C01", "segments": "lcut:D001>S01-C99"},
        {"cut": "S01-C02", "join_relation": "continuous_action"},
    ])
    res = run_cli(str(p))
    assert "CRY-01" in res.stdout


def test_csv_angle_change_and_reaction_and_spatial_move_warn(tmp_path):
    p = write_csv(tmp_path, [
        {"cut": "S01-C01"},
        {"cut": "S01-C02", "join_relation": "angle_change"},
        {"cut": "S01-C03", "join_relation": "reaction"},
        {"cut": "S01-C04", "join_relation": "spatial_move"},
    ])
    res = run_cli(str(p))
    assert res.stdout.count("CRY-01") == 3
