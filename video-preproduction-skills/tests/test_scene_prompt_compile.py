"""씬 프롬프트 공식 컴파일러: 컷·대사·참조 싱크."""
import csv
import json
from pathlib import Path

import pytest

import scene_prompt_compile as spc
from cp2 import prompt_assemble as pa

FIELDS = ["cut", "t_start", "t_end", "scene", "gen", "location", "characters_visible", "wardrobe", "props",
          "ambience", "panels", "dialogue", "dialogue_text", "speakers_onscreen", "speakers_offscreen"]


def _project(tmp_path: Path, *, direction_cuts=("S01-C01", "S01-C02"), line="가자.", model="seedance-2.6-flash") -> Path:
    for d in ("01_story", "02_bible", "04_board", "05_sheet/REF", "05_sheet/IMG", "06_prompt"):
        (tmp_path / d).mkdir(parents=True, exist_ok=True)
    timing = [{"ids": ["D001"], "start": 0.5, "end": 2.5, "text": "가자."}]
    (tmp_path / "01_story/SCR.md").write_text(
        "- D001: 가자.\n  meta: 서연 | 빠름 | 단호 | 0.2s | ON\n\n```speech-timing\n"
        + json.dumps(timing, ensure_ascii=False) + "\n```\n", encoding="utf-8")
    (tmp_path / "02_bible/CHR-01.md").write_text("# CHR-01 — 서연 (Seoyeon)\n\n## anchor\n17세 여고생.\n", encoding="utf-8")
    (tmp_path / "02_bible/CHR-02.md").write_text("# CHR-02 — 만복\n\n## anchor\n72세 노인.\n", encoding="utf-8")
    for name in ("REF-CHR-01-canon", "REF-CHR-02-canon", "REF-LOC-02-alley"):
        (tmp_path / f"05_sheet/REF/{name}.png").write_bytes(b"png")
    for name in ("S01-C01-P1", "S01-C02-P1"):
        (tmp_path / f"05_sheet/IMG/{name}.png").write_bytes(b"png")
    with (tmp_path / "04_board/index.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        base = {"scene": "S01", "gen": "GEN-01@v1", "location": "LOC-02@v1", "characters_visible": "CHR-01@v1"}
        w.writerow({**base, "cut": "S01-C01", "t_start": 0, "t_end": 3, "panels": "S01-C01-P1", "dialogue": "D001",
                    "dialogue_text": json.dumps({"D001": line}, ensure_ascii=False), "speakers_onscreen": "CHR-01@v1"})
        w.writerow({**base, "cut": "S01-C02", "t_start": 3, "t_end": 3.5, "panels": "S01-C02-P1"})
    cut = {"camera": "MCU 35mm push-in", "action": "서연이 벽을 짚는다", "performance": "이를 악문다", "sfx": "벽 긁힘"}
    (tmp_path / "06_prompt/scene-direction.json").write_text(json.dumps({
        "model": model,
        "cuts": {c: cut for c in direction_cuts},
        "gens": {"GEN-01": {"handoff": "첫 장면", "space": "네온 골목", "end": "벽 앞 정지", "ban": "미소"}},
    }, ensure_ascii=False), encoding="utf-8")
    return tmp_path


def test_prompt_carries_formula_sections_dialogue_and_only_present_cast(tmp_path):
    res = spc.compile_project(_project(tmp_path))
    assert res["errors"] == []
    text = (tmp_path / "06_prompt/VPR-01.seedance_2_6_flash.compiled.txt").read_text(encoding="utf-8")
    for section in ("[FORMAT]", "[CONTINUITY IN]", "[REFERENCE ROLES]", "[CAST LOCK]", "[SHOTS]", "[END FRAME]",
                    "[AUDIO]", "[DO NOT]"):
        assert section in text
    assert '대사 D001 [0.5–2.5s]' in text and '{가자.}' in text and '한국어로' in text
    assert "만복" not in text
    assert "MCU 35mm push-in" in text and "이를 악문다" in text and "벽 긁힘" in text


def test_sub_second_cut_is_merged_into_previous_shot(tmp_path):
    spc.compile_project(_project(tmp_path))
    text = (tmp_path / "06_prompt/VPR-01.seedance_2_6_flash.compiled.txt").read_text(encoding="utf-8")
    assert "SHOT 1 | 0.0–3.5s | S01-C01, S01-C02" in text
    assert "SHOT 2" not in text


def test_missing_direction_and_changed_dialogue_block_writing(tmp_path):
    res = spc.compile_project(_project(tmp_path, direction_cuts=("S01-C01",), line="다른 말."))
    assert any("S01-C02" in e for e in res["errors"])
    assert any("D001" in e for e in res["errors"])
    assert not list((tmp_path / "06_prompt").glob("VPR-*"))


def test_refplan_less_transitional_compile_does_not_sweep_payload(tmp_path):
    root = _project(tmp_path)
    (root / "06_prompt/VPR-01.payload.json").write_text("{}", encoding="utf-8")
    spc.compile_project(root)
    assert (root / "06_prompt/VPR-01.payload.json").exists()
    assert not (root / "06_prompt/_stale/VPR-01.payload.json").exists()


def test_stale_sweep_preserves_production_refplan_and_batch(tmp_path):
    root = _project(tmp_path)
    refplan = root / "06_prompt/VPR-01.refplan.json"
    batch = root / "06_prompt/batch.json"
    refplan.write_text('{"schema":"refplan-v1"}', encoding="utf-8")
    batch.write_text('{"packets":[]}', encoding="utf-8")
    spc.compile_project(root)
    assert refplan.read_text(encoding="utf-8") == '{"schema":"refplan-v1"}'
    assert batch.read_text(encoding="utf-8") == '{"packets":[]}'
    assert not (root / "06_prompt/_stale/VPR-01.refplan.json").exists()


def test_previs_cut_is_excluded_from_normal_scene_prompt(tmp_path):
    root = _project(tmp_path)
    rows = list(csv.DictReader((root / "04_board/index.csv").open(encoding="utf-8")))
    fields = list(rows[0]) + ["render_mode"]
    for row in rows:
        row["render_mode"] = "previs_v2v" if row["cut"] == "S01-C02" else ""
    with (root / "04_board/index.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    res = spc.compile_project(root)

    assert res["errors"] == []
    text = (root / "06_prompt/VPR-01.seedance_2_6_flash.compiled.txt").read_text(encoding="utf-8")
    assert "S01-C01" in text
    assert "S01-C02" not in text
    assert "SHOT 1 | 0.0–3.0s | S01-C01" in text
    assert "PV-S01-C02" in res["previs_units"]


def test_compiler_with_ledger_rejects_unregistered_reference_files(tmp_path):
    root = _project(tmp_path)
    (root / "ledger.json").write_text('{"schema_version":1,"artifacts":{}}', encoding="utf-8")

    res = spc.compile_project(root)

    assert not res["ok"]
    assert any("not registered" in e for e in res["errors"])


def test_assembler_warns_when_compression_drops_cut_action(tmp_path):
    for d in ("01_story", "02_bible", "04_board"):
        (tmp_path / d).mkdir()
    (tmp_path / "01_story/SCR.md").write_text("", encoding="utf-8")
    (tmp_path / "04_board/index-header.json").write_text(json.dumps({"target_model": "happywan"}), encoding="utf-8")
    with (tmp_path / "04_board/index.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["cut", "t_start", "t_end", "scene", "shot_size", "camera_motion", "action"])
        w.writeheader()
        for i in range(8):
            w.writerow({"cut": f"S01-C0{i}", "t_start": i, "t_end": i + 1, "scene": "S01", "shot_size": "MS",
                        "camera_motion": "track", "action": f"행동{i} " + "길고 자세한 동작 설명 " * 30})
    res = pa.assemble_project_prompts(tmp_path)
    assert any("scene_prompt_compile" in w for w in res["warnings"])


def test_wardrobe_text_is_locked_and_mouthless_speaker_gets_no_lipsync(tmp_path):
    root = _project(tmp_path)
    (root / "02_bible/WRD-01b.md").write_text("# WRD-01b\n\n## prompt\n연회색 후드집업.\n", encoding="utf-8")
    d = json.loads((root / "06_prompt/scene-direction.json").read_text(encoding="utf-8"))
    d["extra_cast"] = {"S01-C01": ["WRD-01b"]}
    d["no_lipsync"] = ["CHR-01"]
    (root / "06_prompt/scene-direction.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    assert spc.compile_project(root)["errors"] == []
    text = (root / "06_prompt/VPR-01.seedance_2_6_flash.compiled.txt").read_text(encoding="utf-8")
    assert "연회색 후드집업" in text
    assert "립싱크" not in text and "입은 움직이지 않음" in text


def test_legacy_markdown_keeps_human_review_wrapper_without_ledger(tmp_path):
    root = _project(tmp_path)
    assert spc.compile_project(root)["errors"] == []
    text = (root / "06_prompt/VPR-01.md").read_text(encoding="utf-8")
    assert text.startswith("# GEN-01 (VPR-01)")
    assert "## 업로드 순서" in text
    assert "## 제출 프롬프트" in text
