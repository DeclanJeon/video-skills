"""DES-92 Task 1: FACS emotion map and Korean action-tag synonyms."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

PRE_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = PRE_ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import direction_matrix  # noqa: E402


def test_facs_map_csv_exists_with_required_headers_and_core_emotions() -> None:
    path = PRE_ROOT / "performance-director/references/emotion-facs-map.csv"
    assert path.is_file(), "emotion-facs-map.csv is missing"
    with path.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        rows = list(reader)
    assert reader.fieldnames == [
        "emotion_id",
        "intensity_min",
        "intensity_max",
        "facs_au",
        "facial_microaction_ko",
        "facial_microaction_en",
        "gaze_rule",
        "breath_rule",
        "physiology_rule",
        "negative_constraints",
        "evidence_refs",
        "confidence",
    ]
    covered = {row["emotion_id"] for row in rows}
    assert {"EMO-04", "EMO-05", "EMO-09", "EMO-11", "EMO-18", "EMO-25"} <= covered
    for row in rows:
        assert row["facial_microaction_ko"].strip()
        assert row["facial_microaction_en"].strip()
        assert row["gaze_rule"].strip()
        assert row["negative_constraints"].strip()


def test_load_facs_map_indexes_rows_by_emotion_id() -> None:
    facs = direction_matrix.load_facs_map()
    assert "EMO-05" in facs
    assert facs["EMO-05"][0]["facs_au"]


def test_validate_matrices_includes_facs_map_without_unknown_emotions() -> None:
    res = direction_matrix.validate_matrices()
    assert res["ok"] is True, res["errors"]
    assert res["counts"]["facs_map"] >= 6


def test_action_synonym_bakjingam_maps_to_kinetic_chase() -> None:
    res = direction_matrix.suggest_emotions("박진감 넘치는 추격")
    assert res["ok"] is True, res["errors"]
    assert res["matches"][0]["emotion_id"] == "EMO-18"


def test_action_synonym_desperate_escape_maps_to_panic_or_chase() -> None:
    res = direction_matrix.suggest_emotions("절박한 탈출")
    assert res["ok"] is True, res["errors"]
    assert res["matches"][0]["emotion_id"] in {"EMO-05", "EMO-18"}
