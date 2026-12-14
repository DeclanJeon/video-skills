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
    assert res["counts"]["emotion"] >= 34 and res["counts"]["family_map"] == res["counts"]["emotion"]
    assert res["counts"]["sound"] >= 34
    assert res["counts"]["light_color"] >= 34
    assert res["counts"]["makeup"] == 19
    assert res["counts"]["extras"] == 17
    assert res["counts"]["transition"] == 13
    assert res["counts"]["hook"] == 14
    assert res["counts"]["sources"] >= 25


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


import hashlib  # noqa: E402
import shutil  # noqa: E402

ORIGINAL = {  # DES-61 D1: the first 22 rows (bytes) of each matrix are frozen; new rows are append-only
    "performance-director/references/emotion-direction-matrix.csv": (14831, "feacf03d4130d04c6d34c9eccafbcd34b4a6f7d26c000de3d745438fa1456a12"),
    "sound-designer/references/sound-emotion-matrix.csv": (18255, "9bb147a06e2f85de26cf2f11839dbc1de6ffc76159ddff804c594b651f0a764f"),
    "lighting-director/references/light-color-matrix.csv": (18379, "72ed0d5cdee5d89ef74e41e994465208a7f137202ab03df8c41b8d885c289403"),
}


def test_original_rows_are_frozen_and_new_rows_are_append_only() -> None:
    root = Path(direction_matrix.__file__).resolve().parents[1]
    for rel, (size, digest) in ORIGINAL.items():
        raw = (root / rel).read_bytes()
        assert hashlib.sha256(raw[:size]).hexdigest() == digest, rel
        assert len(raw) > size, f"{rel}: new rows expected after the original bytes"


def test_every_emotion_has_one_family_row_and_new_emotions_cover_the_gap_families() -> None:
    res = direction_matrix.validate_matrices()
    assert res["ok"] is True, res["errors"]
    fam = {r["emotion_id"]: r for r in direction_matrix.load_matrices()["family_map"]}
    families = {r["family"] for r in fam.values()}
    assert {"humor", "awe", "disgust", "joy", "shame_guilt", "pride"} <= families
    micro = [e for e in direction_matrix.load_matrices()["emotion"] if e["intensity"] == "1"]
    assert len(micro) >= 3 and all(fam[e["emotion_id"]]["intensity_levels"] == "1" for e in micro)


def _copy_tree(tmp_path: Path) -> Path:
    src = Path(direction_matrix.__file__).resolve().parents[1]
    dst = tmp_path / "video-preproduction-skills"
    for rel in [m["path"] for m in direction_matrix.MATRIX_SPECS.values() if not m["path"].startswith("..")] + ["cinematographer/references/shot-grammar-matrix.csv"]:
        (dst / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(src / rel, dst / rel)
    (tmp_path / "references").mkdir()
    shutil.copy(src.parent / "references/knowledge-source-registry.csv", tmp_path / "references/knowledge-source-registry.csv")
    return dst


def test_family_map_rejects_orphans_missing_rows_and_bad_values(tmp_path: Path) -> None:
    dst = _copy_tree(tmp_path)
    path = dst / "performance-director/references/emotion-family-map.csv"
    lines = path.read_text(encoding="utf-8").splitlines()
    lines = lines[:-1]                                                  # drop the last emotion's row -> missing
    lines.append("EMO-99,anger,2,0,0,3,,,unverified,I,SRC-DES61")        # orphan + PAD out of range
    lines.append("EMO-01,wonder,0,0,0,9,EMO-77,,unverified,I,SRC-DES61")  # bad family, bad levels, bad blend
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    res = direction_matrix.validate_matrices(root=tmp_path)
    text = " | ".join(res["errors"])
    assert res["ok"] is False
    for needle in ("has no family-map row", "orphan row", "pad_v must be", "family 'wonder'", "intensity_levels", "blend_with EMO-77", "duplicate"):
        assert needle in text, needle


def test_family_evidence_must_be_unverified_or_a_citable_card() -> None:
    errs = direction_matrix._validate_family_map({"family_map": [dict(emotion_id="EMO-01", family="anger", pad_v="0", pad_a="0", pad_d="0", intensity_levels="3", blend_with="", family_evidence="EV-AFFECT-9999")]}, {"EMO-01"})
    assert any("not a citable" in e for e in errs)


def test_micro_rows_rank_first_only_when_the_beat_asks_for_a_faint_signal() -> None:
    plain = direction_matrix.suggest_emotions("억눌린 분노로 주먹을 쥐고 결심한다")["matches"]
    faint = direction_matrix.suggest_emotions("억눌린 분노가 미세하게 티가 안 나는 첫 신호로 보인다", top=5)["matches"]
    assert plain[0]["emotion_id"] == "EMO-04" and "EMO-33" in [m["emotion_id"] for m in faint][:2]


def test_new_non_drama_emotions_are_suggested_for_their_beats() -> None:
    comic = direction_matrix.suggest_emotions("웃음을 참는 어이없는 정지 표정, 반전 직후 한 박자 정적")["matches"]
    awe = direction_matrix.suggest_emotions("거대한 세계 앞에서 숨을 멈추고 멈춰 선 인물, 경이")["matches"]
    assert "EMO-23" in [m["emotion_id"] for m in comic] and "EMO-24" in [m["emotion_id"] for m in awe]
