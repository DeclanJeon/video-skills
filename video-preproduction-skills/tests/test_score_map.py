"""DES-59: music score maps validate before they compile into native/post instructions."""
from __future__ import annotations

import copy
import csv
import sys
from pathlib import Path

PRE_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = PRE_ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import pytest  # noqa: E402
from cp2.ids import parse_ref  # noqa: E402

import score_map  # noqa: E402
from music_prompt import lint_mpr  # noqa: E402
from prompt_lint import has_bgm_request  # noqa: E402


def board_rows() -> list[dict[str, str]]:
    return [
        {"cut": "S01-C01", "dialogue": "none"},
        {"cut": "S01-C02", "dialogue": "D001"},
        {"cut": "S01-C03", "dialogue": "D002"},
        {"cut": "S01-C04", "dialogue": "none"},
    ]


def valid_score() -> dict:
    return {
        "format": "pre-music-score-map/1",
        "score_ref": "MSC-01@v1",
        "score_mode": "picture_led",
        "native_music_policy": "diegetic_only",
        "cues": [
            {
                "mus_id": "MUS-01@v1",
                "motif_id": "pressure_theme",
                "role": "under_dialogue",
                "narrative_function": "hold restrained pressure as anger becomes resolve",
                "scope": {"scene": "S01", "cuts": ["S01-C02", "S01-C03"]},
                "entry": {"cut": "S01-C02", "event": "the door closes", "offset_s": 0.0},
                "exit": {"cut": "S01-C03", "event": "before the final decision line", "offset_s": -1.0},
                "sync_points": [
                    {"cut": "S01-C02", "event": "door closes", "intent": "low pulse starts"},
                    {"cut": "S01-C03", "event": "fist tightens", "intent": "texture drops out"},
                ],
                "intensity_curve": [
                    {"cut": "S01-C02", "level": 1},
                    {"cut": "S01-C03", "level": 2},
                ],
                "density_curve": [
                    {"t": 0.0, "level": 1},
                    {"t": 20.0, "level": 2},
                ],
                "tempo_bpm": [60, 68],
                "key_mode_hint": "minor",
                "genre": "sparse chamber underscore",
                "instruments": ["low string pad", "upright piano"],
                "dynamics": "warm and restrained",
                "ending": "clean_tail",
                "silence_policy": "remove music before the final decision line",
                "ducking_intent": "enter late and stay under dialogue",
                "loop_or_bridge_behavior": "do not bridge into the next scene",
                "native_music_mode": "none",
                "post_music_mode": "gemflow",
                "diegetic_source": None,
                "approval_ref": None,
                "edit_plan": {"strategy": "trim_and_fade", "loop_region_required": False},
                "exclusions": ["drums", "choir"],
                "mood_refs": ["restrained", "warm"],
                "evidence_refs": [],
            }
        ],
        "no_music_zones": [
            {"cuts": ["S01-C01"], "reason": "establish silence and room tone"},
            {"cuts": ["S01-C04"], "reason": "leave the final image unresolved"},
        ],
    }


def codes(findings: list[dict], severity: str = "error") -> set[str]:
    return {finding["code"] for finding in findings if finding["severity"] == severity}


def mutate_score(**updates) -> dict:
    score = valid_score()
    cue_updates = updates.pop("cue", {})
    score.update(updates)
    score["cues"][0].update(cue_updates)
    return score


def test_msc_is_a_valid_artifact_id() -> None:
    assert parse_ref("MSC-01@v1").prefix == "MSC"


def test_valid_score_map_has_no_errors() -> None:
    findings = score_map.validate_score_map(valid_score(), board_rows())
    assert not codes(findings), findings


def test_load_score_map_reads_json_and_load_board_rows_reads_csv(tmp_path: Path) -> None:
    path = tmp_path / "MSC-01.map.json"
    score = valid_score()
    path.write_text(__import__("json").dumps(score), encoding="utf-8")
    assert score_map.load_score_map(path)["score_ref"] == "MSC-01@v1"

    board = tmp_path / "index.csv"
    with board.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["cut", "dialogue"])
        writer.writeheader()
        writer.writerow({"cut": "S01-C01", "dialogue": "none"})
    assert score_map.load_board_rows(board) == [{"cut": "S01-C01", "dialogue": "none"}]


@pytest.mark.parametrize(
    "field,value",
    [
        ("format", "wrong"),
        ("score_mode", "music_first"),
        ("native_music_policy", "open"),
    ],
)
def test_invalid_top_level_enums_or_format_are_rejected(field: str, value: str) -> None:
    findings = score_map.validate_score_map(mutate_score(**{field: value}), board_rows())
    assert "S0" in codes(findings)


def test_invalid_execution_mode_is_rejected() -> None:
    findings = score_map.validate_score_map(mutate_score(cue={"native_music_mode": "background"}), board_rows())
    assert "S0" in codes(findings)


def test_unknown_board_cut_is_rejected() -> None:
    findings = score_map.validate_score_map(
        mutate_score(cue={"scope": {"scene": "S01", "cuts": ["S01-C02", "S01-C99"]}}),
        board_rows(),
    )
    assert "S1" in codes(findings)


def test_malformed_cut_or_reference_is_rejected() -> None:
    findings = score_map.validate_score_map(mutate_score(cue={"mus_id": "MUS-1", "scope": {"scene": "S01", "cuts": ["bad"]}}), board_rows())
    assert "S1" in codes(findings)


def test_entry_after_exit_is_rejected() -> None:
    findings = score_map.validate_score_map(
        mutate_score(cue={"entry": {"cut": "S01-C03", "event": "late", "offset_s": 0.0}, "exit": {"cut": "S01-C02", "event": "early", "offset_s": 0.0}}),
        board_rows(),
    )
    assert "S2" in codes(findings)


def test_no_music_zone_overlap_is_rejected() -> None:
    score = mutate_score(no_music_zones=[{"cuts": ["S01-C02"], "reason": "silence"}])
    findings = score_map.validate_score_map(score, board_rows())
    assert "S2" in codes(findings)


def test_diegetic_native_music_needs_a_visible_source() -> None:
    findings = score_map.validate_score_map(
        mutate_score(cue={"native_music_mode": "diegetic", "post_music_mode": "none", "diegetic_source": None}),
        board_rows(),
    )
    assert "S3" in codes(findings)


def test_texture_experiment_needs_explicit_approval() -> None:
    findings = score_map.validate_score_map(mutate_score(cue={"native_music_mode": "texture_experiment", "approval_ref": None}), board_rows())
    assert "S3" in codes(findings)


def test_texture_experiment_with_approval_is_unverified_not_a_normal_path() -> None:
    findings = score_map.validate_score_map(
        mutate_score(cue={"native_music_mode": "texture_experiment", "approval_ref": "RUL-01@v1"}),
        board_rows(),
    )
    assert "S5" in codes(findings, "unverified")


def test_under_dialogue_music_needs_ducking_intent_when_dialogue_exists() -> None:
    findings = score_map.validate_score_map(mutate_score(cue={"ducking_intent": ""}), board_rows())
    assert "S3" in codes(findings)


def test_cue_with_no_native_or_post_execution_is_meaningless() -> None:
    findings = score_map.validate_score_map(mutate_score(cue={"post_music_mode": "none"}), board_rows())
    assert "S3" in codes(findings)


def test_gemflow_cue_needs_the_mpr_source_fields() -> None:
    score = valid_score()
    score["cues"][0]["instruments"] = []
    findings = score_map.validate_score_map(score, board_rows())
    assert "S0" in codes(findings)


def test_loop_cue_must_use_a_des38_loop_edit_strategy() -> None:
    score = valid_score()
    cue = score["cues"][0]
    cue["role"] = "loop"
    cue["edit_plan"] = {"strategy": "trim_and_fade", "loop_region_required": True}
    findings = score_map.validate_score_map(score, board_rows())
    assert "S0" in codes(findings)

    cue["edit_plan"] = {"strategy": "loop_and_fade", "loop_region_required": True}
    findings = score_map.validate_score_map(score, board_rows())
    assert "S0" not in codes(findings)


def test_overlapping_music_cues_are_warning_not_error() -> None:
    score = valid_score()
    second = copy.deepcopy(score["cues"][0])
    second["mus_id"] = "MUS-02@v1"
    score["cues"].append(second)
    findings = score_map.validate_score_map(score, board_rows())
    assert "S4" in codes(findings, "warning")
    assert "S2" not in codes(findings)


def diegetic_score() -> dict:
    score = valid_score()
    cue = score["cues"][0]
    cue["native_music_mode"] = "diegetic"
    cue["diegetic_source"] = {"description": "small kitchen radio", "source_prop": "PRP-04@v1"}
    return score


def test_compile_is_deterministic() -> None:
    first = score_map.compile_score_map(valid_score(), board_rows())
    second = score_map.compile_score_map(valid_score(), board_rows())
    assert first == second


def test_compile_has_the_music_score_compile_format() -> None:
    compiled = score_map.compile_score_map(valid_score(), board_rows())
    assert compiled["format"] == "music-score-compile/1"
    assert compiled["score_ref"] == "MSC-01@v1"
    assert set(compiled) >= {"native_clauses", "post_deferred_cues", "mpr_briefs", "warnings"}


def test_diegetic_native_clause_is_l21_exemption_compatible() -> None:
    compiled = score_map.compile_score_map(diegetic_score(), board_rows())
    assert len(compiled["native_clauses"]) == 1
    clause = compiled["native_clauses"][0]
    assert clause["mode"] == "diegetic"
    assert clause["cuts"] == ["S01-C02", "S01-C03"]
    assert "Diegetic small kitchen radio music only" in clause["clause"]
    assert "no background score/bgm" in clause["clause"].lower()
    assert not has_bgm_request({"B6": clause["clause"]}, {"diegetic_music": True}, [])


def test_native_none_produces_no_native_clause() -> None:
    compiled = score_map.compile_score_map(valid_score(), board_rows())
    assert compiled["native_clauses"] == []


def test_texture_experiment_does_not_compile_as_a_normal_prompt_clause() -> None:
    score = valid_score()
    score["cues"][0]["native_music_mode"] = "texture_experiment"
    score["cues"][0]["approval_ref"] = "RUL-01@v1"
    compiled = score_map.compile_score_map(score, board_rows())
    assert compiled["native_clauses"] == []
    assert any("texture_experiment" in warning for warning in compiled["warnings"])


def test_post_deferred_cue_preserves_timeline_and_music_intent() -> None:
    compiled = score_map.compile_score_map(valid_score(), board_rows())
    assert len(compiled["post_deferred_cues"]) == 1
    cue = compiled["post_deferred_cues"][0]
    assert cue["mus_id"] == "MUS-01@v1"
    assert cue["use_stage"] == "post_only"
    assert cue["post_music_mode"] == "gemflow"
    assert cue["cuts"] == ["S01-C02", "S01-C03"]
    assert cue["entry"]["event"] == "the door closes"
    assert cue["exit"]["event"] == "before the final decision line"
    assert cue["sync_points"][1]["intent"] == "texture drops out"
    assert cue["ducking_intent"] == "enter late and stay under dialogue"
    assert cue["silence_policy"] == "remove music before the final decision line"


def test_post_music_mode_none_produces_no_post_deferred_cue_or_mpr() -> None:
    score = diegetic_score()
    score["cues"][0]["post_music_mode"] = "none"
    compiled = score_map.compile_score_map(score, board_rows())
    assert compiled["post_deferred_cues"] == []
    assert compiled["mpr_briefs"] == []


def test_mpr_brief_is_des38_compatible_and_duration_is_post_owned() -> None:
    compiled = score_map.compile_score_map(valid_score(), board_rows())
    assert len(compiled["mpr_briefs"]) == 1
    package = compiled["mpr_briefs"][0]
    assert package["mpr_id"] == "MPR-01@v1"
    brief = package["brief"]
    assert brief["mus_id"] == "MUS-01@v1"
    assert brief["target_duration_s"] == {"value": None, "source": "post:picture_lock"}
    assert brief["spec"]["function"] == "hold restrained pressure as anger becomes resolve"
    assert brief["dialogue_overlap"] == [
        {"cut": "S01-C02", "intent": "enter late and stay under dialogue"},
        {"cut": "S01-C03", "intent": "enter late and stay under dialogue"},
    ]
    assert brief["edit_plan"] == {"strategy": "trim_and_fade", "loop_region_required": False}
    findings = lint_mpr(brief)
    assert not codes(findings), findings
    assert codes(findings, "warning") == {"M9"}


def test_stock_or_existing_cues_do_not_invent_gemflow_briefs() -> None:
    score = valid_score()
    score["cues"][0]["post_music_mode"] = "stock"
    compiled = score_map.compile_score_map(score, board_rows())
    assert len(compiled["post_deferred_cues"]) == 1
    assert compiled["mpr_briefs"] == []
    score["cues"][0]["post_music_mode"] = "existing"
    compiled = score_map.compile_score_map(score, board_rows())
    assert len(compiled["post_deferred_cues"]) == 1
    assert compiled["mpr_briefs"] == []


def test_score_map_template_exists_and_validates() -> None:
    template = PRE_ROOT / "sound-designer" / "assets" / "score-map-template.json"
    assert template.is_file()
    score = score_map.load_score_map(template)
    assert not codes(score_map.validate_score_map(score, board_rows()))


def write_project_score(project: Path, score: dict) -> None:
    bible = project / "02_bible"
    bible.mkdir(parents=True)
    (bible / "MSC-01.map.json").write_text(__import__("json").dumps(score), encoding="utf-8")
    board = project / "04_board"
    board.mkdir(parents=True)
    with (board / "index.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["cut", "dialogue"])
        writer.writeheader()
        writer.writerows(board_rows())


def test_audit_project_without_score_map_is_absent(tmp_path: Path) -> None:
    audit = score_map.audit_project(tmp_path)
    assert audit["status"] == "absent"
    assert audit["files"] == []


def test_audit_project_valid_score_is_pass(tmp_path: Path) -> None:
    write_project_score(tmp_path, valid_score())
    audit = score_map.audit_project(tmp_path)
    assert audit["status"] == "pass"
    assert audit["files"][0]["score_ref"] == "MSC-01@v1"
    assert audit["errors"] == 0


def test_audit_project_invalid_score_is_blocked(tmp_path: Path) -> None:
    score = mutate_score(cue={"scope": {"scene": "S01", "cuts": ["S01-C99"]}})
    write_project_score(tmp_path, score)
    audit = score_map.audit_project(tmp_path)
    assert audit["status"] == "blocked"
    assert audit["errors"] > 0
    assert audit["files"][0]["findings"]


def test_audit_project_unverified_experiment_is_warn(tmp_path: Path) -> None:
    score = mutate_score(cue={"native_music_mode": "texture_experiment", "approval_ref": "RUL-01@v1"})
    write_project_score(tmp_path, score)
    audit = score_map.audit_project(tmp_path)
    assert audit["status"] == "warn"
    assert audit["unverified"] == 1


def test_cli_validate_compile_and_audit(tmp_path: Path, capsys) -> None:
    write_project_score(tmp_path, valid_score())
    map_path = tmp_path / "02_bible" / "MSC-01.map.json"
    board_path = tmp_path / "04_board" / "index.csv"
    assert score_map.main(["validate", "--map", str(map_path), "--board", str(board_path), "--json"]) == 0
    out_path = tmp_path / "score-compile.json"
    assert score_map.main(["compile", "--map", str(map_path), "--board", str(board_path), "--out", str(out_path)]) == 0
    assert __import__("json").loads(out_path.read_text(encoding="utf-8"))["format"] == "music-score-compile/1"
    assert score_map.main(["audit", "--project", str(tmp_path), "--json"]) == 0
    capsys.readouterr()


def test_des59_skill_and_contract_integration() -> None:
    repo = PRE_ROOT.parent
    sound_skill = (PRE_ROOT / "sound-designer" / "SKILL.md").read_text(encoding="utf-8")
    storyboard_skill = (PRE_ROOT / "storyboard-artist" / "SKILL.md").read_text(encoding="utf-8")
    prompt_skill = (PRE_ROOT / "video-prompt-engineer" / "SKILL.md").read_text(encoding="utf-8")
    mixer_skill = (repo / "video-postproduction-skills" / "sound-editor-mixer" / "SKILL.md").read_text(encoding="utf-8")
    roster = (PRE_ROOT / "docs" / "design" / "02-crew-roster.md").read_text(encoding="utf-8")
    artifact_index = (PRE_ROOT / "docs" / "design" / "03-artifact-index.md").read_text(encoding="utf-8")

    assert "score-map-template.json" in sound_skill
    assert "score_map.py validate" in sound_skill
    assert "score_map.py compile" in sound_skill
    assert "59-music-score-map-and-score-audit.md" in sound_skill

    for text in ("score_ref", "native_music_mode", "post_music_mode"):
        assert text in storyboard_skill
    assert "59-music-score-map-and-score-audit.md" in storyboard_skill

    assert "native_clauses" in prompt_skill
    assert "music-score-compile/1" in prompt_skill
    assert "texture_experiment" in prompt_skill

    assert "post_deferred_cues" in mixer_skill
    assert "mpr_briefs" in mixer_skill
    assert "music-score-compile/1" in mixer_skill

    assert "`MSC-nn`" in roster
    assert "`MSC-nn`" in artifact_index
    assert "music score map" in artifact_index.lower()
    assert "native_music_mode" in artifact_index
    assert "post_music_mode" in artifact_index


def test_board_template_contains_des59_score_columns() -> None:
    header = (PRE_ROOT / "storyboard-artist" / "assets" / "index-template.csv").read_text(encoding="utf-8").splitlines()[0]
    columns = header.split(",")
    for column in ("score_ref", "native_music_mode", "post_music_mode"):
        assert column in columns
    assert columns.index("music") < columns.index("score_ref")


def test_invalid_score_compile_does_not_crash_or_emit_executable_instructions() -> None:
    score = valid_score()
    score["cues"][0]["mus_id"] = "bad"
    score["cues"][0]["instruments"] = []
    score["cues"][0]["ending"] = "unknown"
    compiled = score_map.compile_score_map(score, board_rows())
    assert compiled["post_deferred_cues"] == []
    assert compiled["mpr_briefs"] == []
    assert any(finding["severity"] == "error" for finding in compiled["validation_findings"])


def test_non_object_score_is_validation_error_not_compile_or_audit_crash(tmp_path: Path) -> None:
    compiled = score_map.compile_score_map([], board_rows())
    assert compiled["post_deferred_cues"] == []
    assert compiled["mpr_briefs"] == []
    assert any(finding["code"] == "S0" and finding["severity"] == "error" for finding in compiled["validation_findings"])

    bible = tmp_path / "02_bible"
    bible.mkdir(parents=True)
    (bible / "MSC-01.map.json").write_text("[]", encoding="utf-8")
    audit = score_map.audit_project(tmp_path)
    assert audit["status"] == "blocked"
    assert audit["errors"] > 0
    assert audit["files"][0]["compiled_counts"] == {"native_clauses": 0, "post_deferred_cues": 0, "mpr_briefs": 0}


def test_uncovered_first_or_last_board_cut_is_a_continuity_warning() -> None:
    score = valid_score()
    score["no_music_zones"] = []
    findings = score_map.validate_score_map(score, board_rows())
    messages = [finding["message"] for finding in findings if finding["code"] == "S4" and finding["severity"] == "warning"]
    assert any("first board cut" in message for message in messages)
    assert any("last board cut" in message for message in messages)


def test_board_score_mode_mismatch_is_a_compile_warning_not_a_silent_override() -> None:
    rows = board_rows()
    rows[1].update({"score_ref": "MSC-01@v1", "native_music_mode": "diegetic", "post_music_mode": "stock"})
    rows[2].update({"score_ref": "MSC-02@v1", "native_music_mode": "none", "post_music_mode": "gemflow"})
    findings = score_map.validate_score_map(valid_score(), rows)
    messages = [finding["message"] for finding in findings if finding["code"] == "S4" and finding["severity"] == "warning"]
    assert any("score_ref" in message and "MSC-02@v1" in message for message in messages)
    assert any("native_music_mode" in message and "diegetic" in message for message in messages)
    assert any("post_music_mode" in message and "stock" in message for message in messages)


def test_malformed_edit_plan_is_validation_error_not_a_crash() -> None:
    score = valid_score()
    score["cues"][0]["role"] = "loop"
    score["cues"][0]["edit_plan"] = "trim_and_fade"
    findings = score_map.validate_score_map(score, board_rows())
    assert "S0" in codes(findings)


def test_non_numeric_entry_or_exit_offset_is_rejected() -> None:
    score = valid_score()
    score["cues"][0]["entry"]["offset_s"] = "soon"
    score["cues"][0]["exit"]["offset_s"] = True
    findings = score_map.validate_score_map(score, board_rows())
    messages = [finding["message"] for finding in findings if finding["code"] == "S0"]
    assert any("entry.offset_s" in message for message in messages)
    assert any("exit.offset_s" in message for message in messages)


def test_non_string_cut_values_are_validation_errors_not_crashes() -> None:
    score = valid_score()
    score["cues"][0]["scope"]["cuts"] = ["S01-C02", {"bad": "cut"}]
    findings = score_map.validate_score_map(score, board_rows())
    assert "S1" in codes(findings)


def test_non_string_entry_or_exit_cut_is_validation_error_not_crash() -> None:
    score = valid_score()
    score["cues"][0]["entry"]["cut"] = {"bad": "cut"}
    score["cues"][0]["exit"]["cut"] = ["S01-C03"]
    findings = score_map.validate_score_map(score, board_rows())
    assert "S1" in codes(findings)


def test_non_string_music_prompt_lists_are_validation_errors_not_render_crashes() -> None:
    score = valid_score()
    score["cues"][0]["instruments"] = ["low string pad", 7]
    score["cues"][0]["exclusions"] = ["drums", {"bad": "exclusion"}]
    score["cues"][0]["mood_refs"] = ["warm", 3]
    findings = score_map.validate_score_map(score, board_rows())
    assert "S0" in codes(findings)
    compiled = score_map.compile_score_map(score, board_rows())
    assert compiled["mpr_briefs"] == []


@pytest.mark.parametrize(
    "field",
    ["motif_id", "narrative_function", "genre", "dynamics", "key_mode_hint", "silence_policy", "ducking_intent", "loop_or_bridge_behavior"],
)
def test_non_string_scalar_music_fields_are_validation_errors_not_prompt_text(field: str) -> None:
    score = valid_score()
    score["cues"][0][field] = {"bad": "type"}
    findings = score_map.validate_score_map(score, board_rows())
    assert "S0" in codes(findings), (field, findings)
    compiled = score_map.compile_score_map(score, board_rows())
    assert compiled["post_deferred_cues"] == []
    assert compiled["mpr_briefs"] == []


def test_non_string_nested_event_and_reason_fields_are_validation_errors() -> None:
    score = valid_score()
    score["cues"][0]["entry"]["event"] = {"bad": "type"}
    score["cues"][0]["exit"]["event"] = ["bad"]
    score["cues"][0]["sync_points"][0]["intent"] = 7
    score["no_music_zones"][0]["reason"] = {"bad": "type"}
    findings = score_map.validate_score_map(score, board_rows())
    messages = [finding["message"] for finding in findings if finding["code"] == "S0"]
    assert any("entry.event" in message for message in messages)
    assert any("exit.event" in message for message in messages)
    assert any("sync point" in message for message in messages)
    assert any("no_music zone" in message for message in messages)


def test_wrong_type_sync_or_curve_collections_are_rejected_not_silently_dropped() -> None:
    score = valid_score()
    score["cues"][0]["sync_points"] = "door closes"
    score["cues"][0]["intensity_curve"] = {"cut": "S01-C02", "level": 1}
    findings = score_map.validate_score_map(score, board_rows())
    messages = [finding["message"] for finding in findings if finding["code"] == "S0"]
    assert any("sync_points must be a list" in message for message in messages)
    assert any("intensity_curve must be a list" in message for message in messages)
