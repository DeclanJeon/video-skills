"""Tests for the DES-58 direction matching matrices and compiler."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

PRE_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = PRE_ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import direction_matrix  # noqa: E402
import shot_grammar  # noqa: E402


def test_validate_direction_matrices() -> None:
    res = direction_matrix.validate_matrices()
    assert res["ok"] is True, res["errors"]
    assert res["counts"]["emotion"] == 22
    assert res["counts"]["sound"] == 22
    assert res["counts"]["light_color"] == 22
    assert res["counts"]["makeup"] == 19
    assert res["counts"]["extras"] == 17
    assert res["counts"]["transition"] == 13
    assert res["counts"]["hook"] == 14
    assert res["counts"]["sources"] == 25


def test_every_shot_grammar_rule_has_a_unified_emotion_row() -> None:
    matrices = direction_matrix.load_matrices()
    emotion_sg = {row["sg_rule"] for row in matrices["emotion"]}
    shot_sg = {row["rule_id"] for row in direction_matrix.load_shot_rules()}
    assert shot_sg - emotion_sg == set()


def test_validate_reports_shot_rules_without_unified_emotion_rows(monkeypatch) -> None:
    real_load_shot_rules = direction_matrix.load_shot_rules

    def with_fake_rule(root=None):
        return real_load_shot_rules(root) + [{"rule_id": "SG-99"}]

    monkeypatch.setattr(direction_matrix, "load_shot_rules", with_fake_rule)
    res = direction_matrix.validate_matrices()
    assert res["ok"] is False
    assert any("SG-99" in error and "without unified emotion row" in error for error in res["errors"])


def test_suggest_emotion_maps_natural_language_to_emotion_row() -> None:
    res = direction_matrix.suggest_emotions("억눌린 분노로 주먹을 쥐고 결심한다")
    assert res["ok"] is True, res["errors"]
    assert res["matches"][0]["emotion_id"] == "EMO-04"
    assert res["matches"][0]["sg_rule"] == "SG-04"
    assert res["matches"][0]["rules"]["sound_rule"] == "SND-EMO-04"


def test_suggest_emotion_prefers_specific_entrance_over_generic_space_tone() -> None:
    res = direction_matrix.suggest_emotions("위압적인 인물이 문을 열고 들어와 공간을 제압한다")
    assert res["ok"] is True, res["errors"]
    assert res["matches"][0]["emotion_id"] == "EMO-19"


def test_suggest_emotion_queries_all_shot_rules_before_reranking(monkeypatch) -> None:
    captured: dict[str, int] = {}
    original = shot_grammar.match_query

    def spy(query: str, top: int = 5):
        captured["top"] = top
        return original(query, top=top)

    monkeypatch.setattr(shot_grammar, "match_query", spy)
    res = direction_matrix.suggest_emotions("위압적인 인물이 문을 열고 들어와 공간을 제압한다")
    assert res["ok"] is True, res["errors"]
    assert captured["top"] >= len(direction_matrix.load_shot_rules())


def test_suggest_emotion_includes_direct_match_when_camera_rules_do_not_hit(monkeypatch) -> None:
    monkeypatch.setattr(shot_grammar, "match_query", lambda query, top=5: {"matches": []})
    res = direction_matrix.suggest_emotions("위압적인 인물이 문을 열고 들어와 공간을 제압한다")
    assert res["ok"] is True, res["errors"]
    assert res["matches"][0]["emotion_id"] == "EMO-19"
    assert res["matches"][0]["shot_score"] == 0
    assert res["matches"][0]["emotion_score"] > 0


def test_full_body_movement_is_not_a_duplicate_of_kinetic_chase() -> None:
    matrices = direction_matrix.load_matrices()
    emotions = {row["emotion_id"]: row for row in matrices["emotion"]}
    sounds = {row["sound_rule"]: row for row in matrices["sound"]}
    chase = emotions["EMO-18"]
    full_body = emotions["EMO-22"]
    assert int(full_body["intensity"]) < int(chase["intensity"])
    assert "실루엣" in full_body["scene_function"] or "자세" in full_body["scene_function"]
    full_body_sound = sounds[full_body["sound_rule"]]
    assert "충격" not in full_body_sound["sfx_layer"]
    assert "타격" not in full_body_sound["stinger_rule"]


def test_narrative_prop_insert_preserves_hand_continuity_detail() -> None:
    matrices = direction_matrix.load_matrices()
    emotions = {row["emotion_id"]: row for row in matrices["emotion"]}
    makeup = {row["makeup_rule"]: row for row in matrices["makeup"]}
    prop_focus = emotions["EMO-20"]
    rule = makeup[prop_focus["makeup_rule"]]
    assert "손" in rule["state_name"]
    assert "손톱" in rule["prompt_lock"]


def test_match_emotion_compiles_linked_rules() -> None:
    res = direction_matrix.match_emotion("EMO-04")
    assert res["ok"] is True, res["errors"]
    emotion = res["emotion"]
    assert emotion["sg_rule"] == "SG-04"
    assert res["linked"]["sound"]["sound_rule"] == "SND-EMO-04"
    assert res["linked"]["light_color"]["light_color_rule"] == "LCM-EMO-04"
    assert res["linked"]["makeup"]["makeup_rule"] == "MKP-fatigue-suppressed"
    assert res["linked"]["extras"]["extras_rule"] == "XTR-social-freeze"
    assert res["linked"]["hook"]["hook_rule"] == "HKM-irreversible-event"
    assert "침묵" in res["linked"]["sound"]["silence_policy"]
    assert "proxemics" in emotion


def test_compile_cut_resolves_rule_ids() -> None:
    row = {
        "cut": "S01-C03",
        "emotion_tag": "억누른 분노",
        "emotion_id": "EMO-04",
        "sg_rule": "SG-04",
        "sound_rule": "SND-EMO-04",
        "light_color_rule": "LCM-EMO-04",
        "makeup_rule": "MKP-fatigue-suppressed",
        "extras_rule": "XTR-social-freeze",
        "transition_rule": "TSM-emotional-tone-jump",
        "hook_rule": "HKM-irreversible-event",
    }
    res = direction_matrix.compile_cut(row)
    assert res["ok"] is True, res["errors"]
    assert res["packet"]["direction"]["sound"]["sound_rule"] == "SND-EMO-04"
    assert res["packet"]["direction"]["transition"]["problem_type"] == "감정 톤 급변"
    assert res["warnings"] == []


def test_compile_cut_warns_when_rule_overrides_emotion_default() -> None:
    row = {
        "cut": "S01-C03",
        "emotion_id": "EMO-04",
        "sound_rule": "SND-EMO-05",
    }
    res = direction_matrix.compile_cut(row)
    assert res["ok"] is True, res["errors"]
    assert any("sound_rule" in warning and "SND-EMO-04" in warning for warning in res["warnings"])


def test_compile_cut_unknown_rule_is_error() -> None:
    res = direction_matrix.compile_cut({"cut": "S01-C03", "sound_rule": "SND-NOPE"})
    assert res["ok"] is False
    assert any("SND-NOPE" in error for error in res["errors"])


def test_board_template_has_direction_columns() -> None:
    template = PRE_ROOT / "storyboard-artist" / "assets" / "index-template.csv"
    with template.open(newline="", encoding="utf-8") as stream:
        headers = next(csv.reader(stream))
    expected = {
        "emotion_tag",
        "emotion_id",
        "sg_rule",
        "sound_rule",
        "light_color_rule",
        "makeup_rule",
        "extras_rule",
        "transition_rule",
        "hook_rule",
        "evidence_refs",
    }
    assert expected <= set(headers)


def test_transition_matrix_covers_core_seam_problems() -> None:
    matrices = direction_matrix.load_matrices()
    problems = {row["problem_type"] for row in matrices["transition"]}
    assert {
        "포즈/위치 점프",
        "시선/축 붕괴",
        "조명 방향/대비 플립",
        "배경 인물/군중 점프",
        "감정 톤 급변",
        "오디오 클릭/팝",
        "인물 얼굴/정체성 표류",
    } <= problems


def test_knowledge_registry_covers_all_evidence_refs() -> None:
    matrices = direction_matrix.load_matrices()
    registry_ids = {row["source_id"] for row in matrices["sources"]}
    used = set()
    for section in ("emotion", "sound", "light_color", "makeup", "extras", "transition", "hook"):
        for row in matrices[section]:
            used.update(ref for ref in row.get("evidence_refs", "").split("|") if ref)
    missing = used - registry_ids
    assert not missing, f"missing source registry entries: {sorted(missing)}"


def test_knowledge_registry_uses_controlled_trust_tiers() -> None:
    rows = direction_matrix.load_matrices()["sources"]
    assert {row["trust_tier"] for row in rows} <= {"INT", "T1", "T2", "T3"}


def test_hook_matrix_names_detailed_tactic_without_board_hook_type_collision() -> None:
    path = PRE_ROOT / "story-writer" / "references" / "hook-ending-matrix.csv"
    with path.open(newline="", encoding="utf-8") as stream:
        headers = next(csv.reader(stream))
    assert "h_type" in headers
    assert "hook_tactic" in headers
    assert "hook_type" not in headers


def test_hook_seed_h_types_follow_des17_definitions() -> None:
    rows = {row["hook_rule"]: row for row in direction_matrix.load_matrices()["hook"]}
    expected = {
        "HKM-conflict-in-progress": "H1",
        "HKM-threat-arrival": "H1",
        "HKM-impossible-image": "H1",
        "HKM-consequence-first": "H1",
        "HKM-secret-witness": "H3",
        "HKM-observed-secret": "H3",
        "HKM-reversal-partial-answer": "H1",
        "HKM-false-resolution": "H3",
        "HKM-time-lock": "H2",
        "HKM-irreversible-event": "H4",
        "HKM-object-reveal": "H1",
        "HKM-status-inversion": "H4",
        "HKM-loop-return": "H1",
        "HKM-cost-retained-resolution": "H5",
    }
    assert {rule: rows[rule]["h_type"] for rule in expected} == expected


def test_storyboard_skill_documents_direction_columns_and_compile_cut() -> None:
    text = (PRE_ROOT / "storyboard-artist" / "SKILL.md").read_text(encoding="utf-8")
    assert "emotion_id" in text
    assert "sound_rule" in text
    assert "direction_matrix.py suggest-emotion" in text
    assert "direction_matrix.py compile-cut" in text
    assert "hook_type" in text and "hook_rule" in text
