"""DES-92 Task 4: static emotion/action continuity lint."""
from __future__ import annotations

import csv
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import emotion_action_lint as eal  # noqa: E402


def board_row(cut: str, t0: float, t1: float, **overrides) -> dict:
    row = {
        "cut": cut,
        "t_start": str(t0),
        "t_end": str(t1),
        "scene": f"SCR@v1.{cut.split('-C')[0]}",
        "segment": "action",
        "continuity": "continuous_action",
        "has_speech": "false",
        "characters_visible": "CHR-01",
        "emotion_id": "EMO-05",
        "emotion_tag": "",
        "note": "",
        "scene_note": "",
        "end_state": "",
    }
    row.update(overrides)
    return row


def write_project(tmp_path: Path, rows: list[dict], locks: dict | None = None) -> Path:
    project = tmp_path / "proj"
    direction = project / "04_board/direction"
    direction.mkdir(parents=True)
    fields = sorted({key for row in rows for key in row})
    with (project / "04_board/index.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    if locks is not None:
        (direction / "scene-locks.json").write_text(json.dumps(locks, ensure_ascii=False), encoding="utf-8")
    return project


def lock(*, visibility: str = "required", threat: str = "하운드 실루엣이 남는다") -> dict:
    return {
        "schema": "scene-lock-v1",
        "locks": [{
            "scene": "S02", "characters": ["CHR-01"], "protected_partner": "CHR-09",
            "partner_visibility": visibility,
            "physical_lock": "왼손은 주머니 속 제로를 보호한다", "physical_lock_en": "left hand shields the partner",
            "forbidden_motion": ["smile"], "threat_visibility": threat,
            "applies_to": {"segments": ["action"], "cut_ranges": ["S02-C01..S02-C20"]},
        }],
    }


def codes(report: dict) -> set[str]:
    return {finding["code"] for finding in report["findings"]}


def test_eal01_three_short_silent_continuous_action_rows(tmp_path: Path) -> None:
    rows = [board_row(f"S02-C0{i}", i, i + 1.2) for i in (1, 2, 3)]
    report = eal.evaluate(write_project(tmp_path, rows))
    assert "EAL01" in codes(report)


def test_eal02_strict_action_row_without_exact_emotion_is_error(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("CP2_EMOTION_ACTION", "on")
    rows = [board_row("S02-C01", 0, 2.5, emotion_id="", emotion_tag="긴장")]
    report = eal.evaluate(write_project(tmp_path, rows))
    finding = next(f for f in report["findings"] if f["code"] == "EAL02")
    assert finding["severity"] == "error"
    assert finding["cut"] == "S02-C01"


def test_eal03_required_protected_partner_must_be_visible(tmp_path: Path) -> None:
    rows = [board_row("S02-C01", 0, 2.5, characters_visible="CHR-01")]
    report = eal.evaluate(write_project(tmp_path, rows, lock(visibility="required")))
    finding = next(f for f in report["findings"] if f["code"] == "EAL03")
    assert "CHR-09" in finding["message"]


def test_eal03_concealed_partner_accepts_declared_protection_action(tmp_path: Path) -> None:
    protected = json.dumps({"hands": "왼손은 왼쪽 주머니 속 아기 쥐를 감싸 보호한다"}, ensure_ascii=False)
    rows = [board_row("S02-C01", 0, 2.5, characters_visible="CHR-01", end_state=protected)]
    report = eal.evaluate(write_project(tmp_path, rows, lock(visibility="concealed_allowed")))
    assert "EAL03" not in codes(report)
    rows[0]["end_state"] = json.dumps({"hands": "자유롭게 흔든다"}, ensure_ascii=False)
    report = eal.evaluate(write_project(tmp_path / "missing", rows, lock(visibility="concealed_allowed")))
    assert "EAL03" in codes(report)


def test_eal04_physiology_ratchet_cannot_drop_without_exception(tmp_path: Path) -> None:
    high = json.dumps({"physiology": {"sweat_level": 3, "breathlessness": 2}}, ensure_ascii=False)
    low = json.dumps({"physiology": {"sweat_level": 1, "breathlessness": 2}}, ensure_ascii=False)
    rows = [board_row("S02-C01", 0, 2, end_state=high), board_row("S02-C02", 2, 4, end_state=low)]
    report = eal.evaluate(write_project(tmp_path, rows))
    finding = next(f for f in report["findings"] if f["code"] == "EAL04")
    assert "sweat_level" in finding["message"]


def test_eal04_absent_physiology_keys_are_not_invented(tmp_path: Path) -> None:
    rows = [board_row("S02-C01", 0, 2), board_row("S02-C02", 2, 4)]
    report = eal.evaluate(write_project(tmp_path, rows))
    assert "EAL04" not in codes(report)


def test_eal05_threat_evidence_cannot_vanish_for_five_continuous_rows(tmp_path: Path) -> None:
    rows = [board_row(f"S02-C0{i}", i * 2, i * 2 + 2, note="몸을 숙이고 달린다") for i in range(1, 6)]
    report = eal.evaluate(write_project(tmp_path, rows, lock()))
    assert "EAL05" in codes(report)


def test_calm_dialogue_scene_has_no_emotion_action_findings(tmp_path: Path) -> None:
    rows = [board_row("S01-C01", 0, 4, segment="dialogue", continuity="", has_speech="true", emotion_id="EMO-01")]
    report = eal.evaluate(write_project(tmp_path, rows))
    assert report["findings"] == []


def test_cli_accepts_json_flag_and_exits_strictly(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("CP2_EMOTION_ACTION", "on")
    rows = [board_row("S02-C01", 0, 2.5, emotion_id="", emotion_tag="긴장")]
    project = write_project(tmp_path, rows)
    assert eal.main(["--project", str(project), "--json"]) == 1


def test_ep02_style_none_silent_dialogue_and_join_relation_are_read(tmp_path: Path) -> None:
    rows = [
        board_row(f"S02-C0{i}", i, i + 1.2, continuity="", join_relation="continuous_action", dialogue="none(silent_action)")
        for i in (1, 2, 3)
    ]
    report = eal.evaluate(write_project(tmp_path, rows))
    assert "EAL01" in codes(report)


def reaction_lock() -> dict:
    return {
        "schema": "scene-lock-v1",
        "locks": [{
            "scene": "S04",
            "threat_visibility": "Hound damage remains visible",
            "reaction_requirement": {"character": "CHR-01", "window": 3, "markers": ["OTS", "CU", "reaction"]},
            "applies_to": {"segments": ["action"], "cut_ranges": ["S04-C01..S04-C10"]},
        }],
    }


def test_eal06_action_window_without_declared_protagonist_reaction(tmp_path: Path) -> None:
    rows = [board_row(f"S04-C0{i}", i * 2, i * 2 + 1.8, characters_visible="CHR-15", emotion_id="EMO-18", note="mecha impact") for i in (1, 2, 3)]
    report = eal.evaluate(write_project(tmp_path, rows, reaction_lock()))
    finding = next(f for f in report["findings"] if f["code"] == "EAL06")
    assert finding["severity"] == "warning"


def test_eal06_ots_or_cu_reaction_satisfies_window(tmp_path: Path) -> None:
    rows = [board_row(f"S04-C0{i}", i * 2, i * 2 + 1.8, characters_visible="CHR-15", emotion_id="EMO-18", note="mecha impact") for i in (1, 2, 3)]
    rows[1]["characters_visible"] = "CHR-01;CHR-15"
    rows[1]["note"] = "OTS reaction: Seoyeon scans the impact"
    report = eal.evaluate(write_project(tmp_path, rows, reaction_lock()))
    assert "EAL06" not in codes(report)


def test_eal06_marker_match_respects_token_boundaries(tmp_path: Path) -> None:
    # Legacy EP02 rows can carry words like "continuous" or "MCU" that contain a marker as a substring.
    rows = [board_row(f"S04-C0{i}", i * 2, i * 2 + 1.8, characters_visible="CHR-01;CHR-15", emotion_id="EMO-18", note="continuous circuit scan") for i in (1, 2, 3)]
    report = eal.evaluate(write_project(tmp_path, rows, reaction_lock()))
    assert "EAL06" in codes(report)


def test_eal06_exact_marker_token_still_counts(tmp_path: Path) -> None:
    rows = [board_row(f"S04-C0{i}", i * 2, i * 2 + 1.8, characters_visible="CHR-01;CHR-15", emotion_id="EMO-18", note="MCU shot") for i in (1, 2, 3)]
    rows[1]["note"] = "CU reaction"
    report = eal.evaluate(write_project(tmp_path, rows, reaction_lock()))
    assert "EAL06" not in codes(report)
