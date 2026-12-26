"""컷별 행동·효과음·연기가 조립 결과에 실제로 실리는지 (2026-12 EP02 회귀)."""
import csv
import json
from pathlib import Path

from cp2 import prompt_assemble as pa

FIELDS = ["cut", "t_start", "t_end", "scene", "location", "characters_visible", "shot_size", "camera_motion",
          "sfx", "sound_rule", "emotion_tag", "note", "dialogue", "dialogue_text", "speakers_onscreen"]


def _project(tmp_path: Path, rows: list[dict], *, cnt: str = "", direction: dict | None = None) -> str:
    for d in ("01_story", "02_bible", "03_conti", "04_board", "06_prompt"):
        (tmp_path / d).mkdir(parents=True, exist_ok=True)
    (tmp_path / "01_story/SCR.md").write_text("", encoding="utf-8")
    (tmp_path / "02_bible/CHR-01.md").write_text("# CHR-01 — 서연\n\n## anchor\n17세 여고생.\n", encoding="utf-8")
    (tmp_path / "02_bible/SND.md").write_text(
        "| ID | 명칭 | 회차 | 질감 및 연출 지침 | `use_stage` |\n|---|---|---|---|---|\n"
        "| `SFX-05` | 유압 집게 | EP02 | 강철 압착음 | `post_or_native` |\n", encoding="utf-8")
    if cnt:
        (tmp_path / "03_conti/CNT.md").write_text(cnt, encoding="utf-8")
    if direction:
        (tmp_path / "06_prompt/scene-direction.json").write_text(json.dumps(direction, ensure_ascii=False), encoding="utf-8")
    (tmp_path / "04_board/index-header.json").write_text(
        json.dumps({"target_model": "seedance-2.6-flash", "aspect": "16:9", "audio_path": "native"}), encoding="utf-8")
    with (tmp_path / "04_board/index.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for i, r in enumerate(rows):
            w.writerow({"cut": f"S01-C0{i + 1}", "t_start": i * 3, "t_end": i * 3 + 3, "scene": "S01",
                        "characters_visible": "CHR-01", "shot_size": "MS", "camera_motion": "track", **r})
    res = pa.assemble_project_prompts(tmp_path, prompt_language="ko")
    _project.last = res
    return "\n".join(Path(p["vpr_path"]).read_text(encoding="utf-8") for p in res["packets"])


def test_board_note_becomes_action_without_production_prefix(tmp_path):
    vpr = _project(tmp_path, [{"note": "[S02-TRK-01] 하운드가 담장에서 뛰어내려 집게로 바닥을 찍는다."}])
    assert "하운드가 담장에서 뛰어내려" in vpr
    assert "S02-TRK-01" not in vpr
    assert "Hold posture with subtle breathing" not in vpr


def test_conti_content_line_wins_over_note(tmp_path):
    vpr = _project(tmp_path, [{"note": "메모"}], cnt="## S01-C01\n- 구간: 0-3s\n- 내용: 서연이 벽을 짚고 일어선다.\n")
    assert "서연이 벽을 짚고 일어선다" in vpr


def test_backticked_sound_bible_ids_reach_sound_line(tmp_path):
    vpr = _project(tmp_path, [{"sfx": "SFX-05@v1", "note": "타격"}])
    assert "강철 압착음" in vpr


def test_rule_ids_do_not_leak_into_rhythm(tmp_path):
    vpr = _project(tmp_path, [{"sound_rule": "SND-EMO-05", "note": "타격"}])
    assert "SND-" not in vpr


def test_emotion_tag_is_written_as_performance(tmp_path):
    vpr = _project(tmp_path, [{"emotion_tag": "공포·보호", "note": "타격"}])
    assert "Performance: fear, protective" in vpr


def test_scene_direction_overrides_camera_action_performance_sfx(tmp_path):
    vpr = _project(tmp_path, [{"note": "보드 메모", "emotion_tag": "긴장"}], direction={"cuts": {"S01-C01": {
        "camera": "저각 28mm push-in", "action": "집게가 벽을 찍는다", "performance": "눈을 질끈 감는다",
        "sfx": "벽돌 파쇄음"}}})
    for text in ("저각 28mm push-in", "집게가 벽을 찍는다", "Performance: 눈을 질끈 감는다", "벽돌 파쇄음"):
        assert text in vpr
    assert "보드 메모" not in vpr


def test_cut_without_any_action_is_reported(tmp_path):
    _project(tmp_path, [{}])
    assert any("S01-C01" in w and "action" in w for w in _project.last["warnings"])


def test_korean_subject_particle(tmp_path):
    vpr = _project(tmp_path, [{"note": "말한다", "dialogue": "D001", "dialogue_text": '{"D001": "가자."}',
                               "speakers_onscreen": "CHR-01"}])
    assert "서연가" not in vpr


def test_cut_numbers_repeated_across_scenes_are_not_crossed(tmp_path):
    scr = tmp_path / "SCR.md"
    scr.write_text("## S01\n[컷 1]\n학교 복도를 걷는다.\n## S02\n[컷 1]\n골목을 달린다.\n", encoding="utf-8")
    _, actions = pa._parse_screenplay(scr)
    assert 1 not in actions
