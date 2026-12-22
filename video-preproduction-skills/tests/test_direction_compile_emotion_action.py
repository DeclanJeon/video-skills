"""DES-92 Task 2: direction packets consume FACS rows and project scene locks."""
from __future__ import annotations

import csv
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import direction_compile as dc  # noqa: E402
import emotion_action_data as ead  # noqa: E402


LOCKS = {
    "schema": "scene-lock-v1",
    "locks": [
        {
            "scene": "S02",
            "characters": ["CHR-01"],
            "protected_partner": "CHR-09",
            "partner_visibility": "concealed_allowed",
            "physical_lock": "후드집업은 가슴 중간까지 잠겨 있고, 왼손은 항상 왼쪽 주머니 속 아기 쥐를 감싸 쥐며 한 손만 자유롭다.",
            "physical_lock_en": "hoodie zipped to mid-chest; her left hand constantly shields the infant mouse inside the left pocket, leaving only one free hand",
            "resistance": "추격 속도와 벽·상자·비탈이 자유로운 파쿠르를 방해한다.",
            "forbidden_motion": ["parkour flourish", "open fluttering hoodie", "both arms spread wide", "direct camera gaze", "smile"],
            "threat_visibility": "위협 실루엣·그림자·파편 중 하나가 같은 프레임 또는 직접 원인 컷에 남는다",
            "applies_to": {"segments": ["action", "crisis"], "cut_ranges": ["S02-C07..S02-C20"]},
        }
    ],
}


def write_project(tmp_path: Path, facs_subject_scope: str = "") -> Path:
    project = tmp_path / "proj"
    board = project / "04_board"
    direction = board / "direction"
    direction.mkdir(parents=True)
    fields = [
        "cut", "scene", "segment", "emotion_id", "emotion_tag", "sg_rule", "sound_rule", "light_color_rule",
        "makeup_rule", "extras_rule", "technique_id", "location", "speakers_onscreen", "characters_visible",
        "facs_subject_scope", "shot_size", "camera_motion",
    ]
    with (board / "index.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerow({
            "cut": "S02-C07",
            "scene": "SCR@v1.S02",
            "segment": "action",
            "emotion_id": "EMO-05",
            "characters_visible": "CHR-01",
            "facs_subject_scope": facs_subject_scope,
            "shot_size": "MS",
            "camera_motion": "lateral tracking",
        })
    (direction / "scene-locks.json").write_text(json.dumps(LOCKS, ensure_ascii=False, indent=1), encoding="utf-8")
    return project


def test_scene_lock_loader_and_row_matcher(tmp_path: Path) -> None:
    project = write_project(tmp_path)
    locks = ead.load_scene_locks(project)
    assert locks[0]["physical_lock_en"].startswith("hoodie zipped")
    row = {"cut": "S02-C07", "scene": "SCR@v1.S02", "segment": "action", "characters_visible": "CHR-01"}
    assert ead.scene_lock_for_row(locks, row) is locks[0]
    outside = dict(row, cut="S02-C21")
    assert ead.scene_lock_for_row(locks, outside) is None


def test_compile_includes_facs_physical_lock_and_merged_never(tmp_path: Path) -> None:
    project = write_project(tmp_path)
    packet = dc.compile_project(project)
    cut = packet["cuts"]["S02-C07"]
    clauses = cut["clauses"]
    assert "upper eyelids" in clauses["facs_expression_en"]["text"]
    assert "left hand" in clauses["physical_lock_en"]["text"]
    assert "left pocket" in clauses["physical_lock_en"]["text"]
    assert any("no smile" in item for item in cut["never"])
    assert any("direct camera gaze" in item for item in cut["never"])
    assert any("parkour flourish" in item for item in cut["never"])
    assert cut["emotion"]["facs_rule"] == "EMO-05"


def test_scene_lock_bytes_are_part_of_inputs_digest(tmp_path: Path) -> None:
    project = write_project(tmp_path)
    before = dc.compile_project(project)["inputs_sha256"]
    changed = json.loads(json.dumps(LOCKS, ensure_ascii=False))
    changed["locks"][0]["physical_lock_en"] += "; grip remains tight"
    (project / "04_board/direction/scene-locks.json").write_text(json.dumps(changed, ensure_ascii=False), encoding="utf-8")
    after = dc.compile_project(project)["inputs_sha256"]
    assert before != after


def test_off_mode_skips_compile_entrypoint(tmp_path: Path, monkeypatch, capsys) -> None:
    project = write_project(tmp_path)
    monkeypatch.setenv("CP2_DIRECTION", "off")
    assert dc.main(["compile", "--project", str(project)]) == 0
    assert not (project / "04_board/direction/direction-packet-v1.json").exists()
    assert "skipped" in capsys.readouterr().out


def test_nonhuman_subject_scope_omits_human_facial_and_makeup_clauses(tmp_path: Path) -> None:
    project = write_project(tmp_path, facs_subject_scope="nonhuman")
    cut = dc.compile_project(project)["cuts"]["S02-C07"]
    clauses = cut["clauses"]
    assert cut["emotion"]["id"] == "EMO-05"
    assert "facs_expression" not in clauses and "facs_expression_en" not in clauses
    assert "expression" not in clauses and "expression_en" not in clauses
    assert "makeup" not in clauses
    assert clauses["camera"]["source_rule"] == "board-camera" and "panicked expression" not in clauses["camera"]["text"]
