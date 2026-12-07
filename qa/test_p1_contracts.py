"""B8: P1 contract-level implementations — source ingest, director bible, camera matrix scaffold."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from director_bible import validate_bible  # noqa: E402
from source_ingest import extract_assets, ingest, split_scenes  # noqa: E402

SAMPLE = """제1화 숲의 시작

민수는 깊은 숲으로 들어갔다. 숲은 어두웠다. 민수는 낡은 지도를 꺼냈다.

제2화 마을의 경고

민수는 마을에 도착했다. 마을 사람들은 성에 가지 말라고 했다. 지도에는 성이 표시되어 있었다.
민수는 지도를 다시 확인했다. 마을 광장에서 노인을 만났다.

제3화 성의 문

성은 거대했다. 민수는 성 문 앞에 섰다. 열쇠가 필요했다. 지도의 뒷면에 열쇠 그림이 있었다.
"""


def test_scene_split_finds_chapters():
    scenes = split_scenes(SAMPLE)
    assert len(scenes) == 3
    assert scenes[0]["title"] and "제1화" in scenes[0]["title"]


def test_asset_extraction_is_deterministic_and_hinted(tmp_path: Path):
    assets = extract_assets(SAMPLE * 2)
    names = [c["name"] for c in assets["characters"]]
    assert "민수는" in names or "민수" in names
    assert any("지도" in p["name"] for p in assets["props"])
    assert any(("숲" in l["name"]) or ("마을" in l["name"]) or ("성" in l["name"]) for l in assets["locations"])
    for group in assets.values():
        for entry in group:
            assert entry["confidence"] == "low-rule-v1", "rule-based v1 must never claim comprehension"


def test_ingest_writes_handoff_document(tmp_path: Path):
    src = tmp_path / "novel.txt"
    src.write_text(SAMPLE, encoding="utf-8")
    out = tmp_path / "ingest.json"
    result = ingest(src, out)
    assert result["format"] == "source-ingest/1"
    assert "series_bible" in result["handoff"]
    assert len(result["scenes"]) == 3


def _bible(**overrides) -> dict:
    base = {
        "format": "director-bible/1", "channel": "test",
        "visual_style": {"rule": "x"}, "lighting_policy": {"rule": "x"},
        "performance_policy": {"rule": "x"}, "first_frame_policy": {"rule": "establish the threat"},
        "camera_language": {"allowed_moves": ["static", "push-in"]},
        "pacing_policy": {"avg_cut_s": 4.0, "max_static_s": 8.0},
        "forbidden_cliches": ["meaningless slow zoom"],
    }
    base.update(overrides)
    return base


def test_valid_bible_passes():
    assert validate_bible(_bible()) == []


def test_missing_sections_and_empty_cliches_are_errors():
    bad = _bible(forbidden_cliches=[])
    assert any("forbids nothing" in e for e in validate_bible(bad))
    incomplete = {"format": "director-bible/1"}
    errors = validate_bible(incomplete)
    assert sum("missing section" in e for e in errors) == 7


def test_pacing_contradiction_is_caught():
    bad = _bible()
    bad["pacing_policy"] = {"avg_cut_s": 6.0, "max_static_s": 3.0}
    assert any("contradiction" in e for e in validate_bible(bad))


def test_unknown_camera_moves_referred_to_lexicon():
    bad = _bible()
    bad["camera_language"] = {"allowed_moves": ["invented-move"]}
    assert any("camera-motion-lexicon" in e for e in validate_bible(bad))


def test_camera_matrix_scaffold_is_unverified_by_design():
    matrix = json.loads((ROOT / "qa/camera-lexicon-matrix.json").read_text())
    assert matrix["cells"] == [], "cells fill only after real render evidence — never pre-populated"
    assert "unverified" in matrix["note"]
    assert {"move", "model", "verdict", "evidence"} <= set(matrix["cell_schema"])
