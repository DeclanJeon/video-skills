"""DES-72 §2.3: a serial series-bible names the engine that renews the story every episode (warning mode)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "video-preproduction-skills" / "scripts"))

import serial_continuity as sc  # noqa: E402

ENGINE = {"recurring_conflict": "매 회 새 의뢰인이 숨긴 거짓말을 주인공이 밝힌다", "why_it_renews": "의뢰인은 바뀌고 과거 사건은 한 겹씩만 드러난다",
          "pilot_type": "premise", "pilot_promise": "매 회 한 사람의 거짓이 벗겨진다"}


def project(tmp: Path, index: dict, bible: dict | None) -> Path:
    (tmp / "00_brief").mkdir(parents=True, exist_ok=True)
    (tmp / "00_brief/index.json").write_text(json.dumps(index), encoding="utf-8")
    if bible is not None:
        (tmp / "series-bible.json").write_text(json.dumps(bible, ensure_ascii=False), encoding="utf-8")
    return tmp


SERIAL = {"serial": True, "serial_basis": {"source": "test"}}


def kinds(root: Path) -> list[str]:
    return [f["kind"] for f in sc.check_project_bible(root)["findings"]]


def engine_findings(root: Path) -> list[dict]:
    return [f for f in sc.check_project_bible(root)["findings"] if f["kind"].startswith("series_engine")]


def test_engine_warning_only_for_serial_non_compilation_without_engine(tmp_path):
    missing = engine_findings(project(tmp_path / "a", SERIAL, {"series": "x"}))
    assert [(f["kind"], f["severity"]) for f in missing] == [("series_engine_missing", "warning")]
    assert engine_findings(project(tmp_path / "b", SERIAL, {"series": "x", "engine": ENGINE})) == []
    assert engine_findings(project(tmp_path / "c", {"episode_structure": "compilation"}, {"series": "x"})) == []
    assert engine_findings(project(tmp_path / "d", {}, {"series": "x"})) == []        # not serial


def test_incomplete_engine_lists_missing_fields(tmp_path):
    engine = {**ENGINE, "why_it_renews": "", "pilot_promise": "  "}
    del engine["recurring_conflict"]
    got = engine_findings(project(tmp_path, SERIAL, {"series": "x", "engine": engine}))
    assert [f["kind"] for f in got] == ["series_engine_incomplete"]
    for name in ("recurring_conflict", "why_it_renews", "pilot_promise"):
        assert name in got[0]["message"]


def test_invalid_pilot_type(tmp_path):
    got = engine_findings(project(tmp_path, SERIAL, {"series": "x", "engine": {**ENGINE, "pilot_type": "reboot"}}))
    assert [f["kind"] for f in got] == ["series_engine_pilot_type"]


def test_engine_is_not_an_object(tmp_path):
    got = engine_findings(project(tmp_path, SERIAL, {"series": "x", "engine": "매 회 새 사건"}))
    assert [f["kind"] for f in got] == ["series_engine_incomplete"]


def test_engine_does_not_change_existing_findings(tmp_path):
    base = [k for k in kinds(project(tmp_path / "a", SERIAL, {"series": "x", "engine": ENGINE}))]
    without = [k for k in kinds(project(tmp_path / "b", SERIAL, {"series": "x"})) if not k.startswith("series_engine")]
    assert base == without


def test_missing_bible_gets_no_engine_warning(tmp_path):
    assert engine_findings(project(tmp_path, SERIAL, None)) == []         # the missing-bible warning already covers it
