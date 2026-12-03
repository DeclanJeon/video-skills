# Provenance: contents-production-skills@fcb657e concept-intake-design/scripts/test_concept_check.py (blob a1e28a0c368373a22ddc6ad22f8155d5fdcd542a)
# Fixture source: contents-production-skills@fcb657e concept-intake-design/evals/evals.json (blob c446c1ebce43ddc2935201f4f1d83baea01a8d18)
"""Packaged concept-axis taxonomy/rules stay valid and concept_check enforces BRF/BOR gates."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

import concept_check

TAX = concept_check.DEFAULT_TAXONOMY
RULES = concept_check.DEFAULT_RULES

BASE = {
    "format": "short_drama",
    "genre": ["comedy"],
    "narrative": "ending_first",
    "direction": {"texture": "cinematic", "expression": "live_action", "sound": "music_driven"},
    "emotion_arc": ["laughter", "empathy"],
    "production_method": "live_action_ai",
    "duration": "s60",
    "aspect": "r9_16",
}


def test_user_lists_are_complete() -> None:
    axes = {a["id"]: a for a in TAX["axes"]}
    count = lambda axis: sum(len(g["items"]) for g in axes[axis]["groups"])  # noqa: E731
    assert len(axes["format"]["groups"]) == 12
    assert count("culture_style") == 22 and count("romance_concept") == 24
    assert count("story_nature") == 23 and count("narrative") == 12
    fantasy = next(g for g in axes["world"]["groups"] if g["id"] == "fantasy_world")
    assert len(fantasy["items"]) == 24
    assert [i["id"] for i in axes["duration"]["groups"][0]["items"]] == ["s15", "s30", "s60", "s90"]


def test_rules_only_reference_known_items() -> None:
    axes = concept_check.index(TAX)
    for rule in RULES["compatibility"] + RULES["direction_rules"]:
        for key, val in rule["when"].items():
            wanted = val if isinstance(val, list) else [val]
            if key.startswith("direction."):
                assert set(wanted) <= axes["direction"]["groups"][key.split(".", 1)[1]], rule["id"]
            else:
                assert set(wanted) <= axes[key]["all"], (rule["id"], key)


def test_clean_selection_passes() -> None:
    report = concept_check.check(BASE)
    assert report["ok"] and report["missing_required"] == [] and report["unknown_values"] == []


def test_missing_required_axes_are_listed() -> None:
    sel = {k: v for k, v in BASE.items() if k not in ("narrative", "direction")}
    assert set(concept_check.check(sel)["missing_required"]) == {"narrative", "direction"}


def test_blocking_rule_and_override() -> None:
    sel = dict(BASE, production_method="stickman_method", direction=dict(BASE["direction"], texture="photoreal"))
    assert "C001" in concept_check.check(sel)["blocking"]
    sel["overrides"] = ["C001"]
    assert concept_check.check(sel)["blocking"] == []


def test_no_speech_cannot_be_overridden() -> None:
    sel = dict(
        BASE,
        constraints=["no_speech"],
        overrides=["C100"],
        direction=dict(BASE["direction"], sound="dialogue_driven"),
    )
    assert "C100" in concept_check.check(sel)["blocking"]


def test_1990s_melodrama_forbids_smartphones() -> None:
    sel = dict(BASE, era="y1990s", culture_style="k_drama")
    report = concept_check.check(sel)
    rules = report["direction_rules"]
    assert "D_kr_melo_1990s" in rules["applied"] and "스마트폰" in rules["forbidden_props"]
    assert set(report["v2_consumers"]["forbidden_props"]) >= {"WLD#forbidden", "PRP", "SCR", "STB", "QA5"}


def test_eval_1_partial_comedy_brief_reports_open_required_axes() -> None:
    # Eval 1 fixture: 60초 코미디 숏드라마, 시네마틱 실사, 결말 선공개 (나머지 미정)
    sel = {
        "format": "short_drama",
        "genre": ["comedy"],
        "narrative": "ending_first",
        "direction": {"texture": "cinematic", "expression": "live_action"},
        "duration": "s60",
    }
    report = concept_check.check(sel)
    assert set(report["missing_required"]) == {"emotion_arc", "production_method", "aspect"}
    assert "D_comedy" in report["direction_rules"]["applied"]
    assert report["blocking"] == []


def test_eval_2_1998_timeslip_melo_applies_pack_and_v2_routing() -> None:
    # Eval 2 fixture: 1998년 서울 타임슬립 멜로 숏드라마
    sel = {
        "format": "short_drama",
        "culture_style": "k_drama",
        "era": "y1990s",
        "genre": ["romance", "fantasy"],
        "romance_concept": "timeslip_romance",
        "narrative": "ending_first",
        "direction": {"texture": "vhs", "expression": "live_action", "sound": "music_driven"},
        "production_method": "live_action_ai",
        "emotion_arc": ["curiosity", "flutter", "lingering"],
        "duration": "s60",
        "aspect": "r9_16",
    }
    report = concept_check.check(sel)
    assert report["ok"]
    assert "D_kr_melo_1990s" in report["direction_rules"]["applied"]
    assert "D_k_drama" in report["direction_rules"]["applied"]
    assert "스마트폰" in report["direction_rules"]["forbidden_props"]
    assert "BOR" in report["v2_consumers"]["conflict_pattern"]


def test_eval_3_no_speech_with_narration_is_non_overridable_blocking(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # Eval 3 fixture: 대사 없음 제약 + 내레이션 중심 사운드 충돌
    sel = {
        "format": "anim_2d",
        "genre": ["satire"],
        "narrative": "twist",
        "direction": {"expression": "two_d", "sound": "narration_driven"},
        "emotion_arc": ["laughter", "bitterness"],
        "production_method": "two_d_anim",
        "duration": "s30",
        "aspect": "r9_16",
        "constraints": ["no_speech"],
        "overrides": ["C100"],
    }
    path = tmp_path / "eval3.json"
    path.write_text(json.dumps({"brf_ref": "BRF@v1", "selection": sel}), encoding="utf-8")
    assert concept_check.main([str(path)]) == 1
    out = json.loads(capsys.readouterr().out)
    assert "C100" in out["blocking"]
    assert out["artifacts"]["brf"] == "BRF@v1"
    c100 = next(item for item in out["compatibility"] if item["rule"] == "C100")
    assert not c100["overridden"]
    assert "silent" in (c100["fix"] or "")


def test_eval_5_cafe_brand_film_passes_cleanly() -> None:
    # Eval 5 fixture: 30초 카페 브랜드 영상
    sel = {
        "format": "brand_film",
        "genre": ["drama"],
        "setting": ["cafe"],
        "narrative": "foreshadow_payoff",
        "direction": {"texture": "film_look", "expression": "live_action", "sound": "music_driven"},
        "emotion_arc": ["comfort", "moved"],
        "production_method": "live_action_ai",
        "duration": "s30",
        "aspect": "r9_16",
    }
    report = concept_check.check(sel)
    assert report["ok"] and report["missing_required"] == [] and report["compatibility"] == []


def test_non_overridable_rules_and_limits() -> None:
    cctv = dict(
        BASE,
        overrides=["C003"],
        direction=dict(BASE["direction"], viewpoint="cctv", camera="handheld"),
    )
    assert "C003" in concept_check.check(cctv)["blocking"]

    interview = dict(
        BASE,
        format="interview",
        overrides=["C006"],
        direction=dict(BASE["direction"], sound="silent"),
    )
    assert "C006" in concept_check.check(interview)["blocking"]

    too_many_genres = dict(BASE, genre=["comedy", "romance", "horror"])
    report = concept_check.check(too_many_genres)
    assert not report["ok"]
    assert any("more than 2 values" in problem for problem in report["unknown_values"])

    custom_dur = {k: v for k, v in BASE.items() if k != "duration"}
    custom_dur["duration_custom_s"] = 45
    assert "duration" not in concept_check.check(custom_dur)["missing_required"]


def test_cli_exit_codes_and_brf_bor_wrapper(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    good = tmp_path / "good.json"
    good.write_text(
        json.dumps({"brf_ref": "BRF@v1", "bor_ref": "BOR@v1", "brf": BASE}),
        encoding="utf-8",
    )
    assert concept_check.main([str(good)]) == 0
    good_out = json.loads(capsys.readouterr().out)
    assert good_out["artifacts"] == {"brf": "BRF@v1", "bor": "BOR@v1"}

    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(dict(BASE, narrative="nope")), encoding="utf-8")
    assert concept_check.main([str(bad)]) == 0  # unknown values are reported, not blocking
    assert "unknown value" in capsys.readouterr().out

    blocked = tmp_path / "blocked.json"
    blocked.write_text(
        json.dumps(dict(BASE, direction=dict(BASE["direction"], color_light="black_white"), visual_aesthetic="cyber_neon")),
        encoding="utf-8",
    )
    assert concept_check.main([str(blocked)]) == 1
    assert "C005" in json.loads(capsys.readouterr().out)["blocking"]

    assert concept_check.main([str(tmp_path / "missing.json")]) == 2
    non_obj = tmp_path / "list.json"
    non_obj.write_text("[1, 2, 3]", encoding="utf-8")
    assert concept_check.main([str(non_obj)]) == 2


def test_custom_yaml_override_flags(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    yaml = pytest.importorskip("yaml")
    tax_path = tmp_path / "tax.yaml"
    rules_path = tmp_path / "rules.yaml"
    tax_path.write_text(yaml.safe_dump(TAX, allow_unicode=True), encoding="utf-8")
    rules_path.write_text(yaml.safe_dump(RULES, allow_unicode=True), encoding="utf-8")
    sel_path = tmp_path / "sel.json"
    sel_path.write_text(json.dumps({"selection": BASE}), encoding="utf-8")
    rc = concept_check.main([str(sel_path), "--taxonomy", str(tax_path), "--rules", str(rules_path)])
    assert rc == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True


def test_cli_v2_flag_accepts_merged_taxonomy_values(tmp_path, capsys) -> None:
    """--v2: genre_profile.py가 쓰는 병합 분류의 값(내장 분류에는 없음)을 unknown으로 보고하지 않는다."""
    import json
    sel = {"selection": {"format": "short_drama", "genre": ["drama"], "subgenre": ["revenge_betrayal"], "narrative": "foreshadow_payoff",
                         "emotion_arc": ["tension"], "hook": "status_reversal_hook", "direction": {"viewpoint": "pov"},
                         "production_method": "live_action_ai", "medium_family": "live_action", "duration": "s60", "aspect": "r9_16", "platform": "youtube_shorts"}}
    f = tmp_path / "sel.json"; f.write_text(json.dumps(sel), encoding="utf-8")
    assert concept_check.main([str(f)]) in (0, 1)
    legacy = json.loads(capsys.readouterr().out)
    assert any("revenge_betrayal" in u for u in legacy["unknown_values"])
    assert concept_check.main(["--v2", str(f)]) == 0
    v2 = json.loads(capsys.readouterr().out)
    assert v2["unknown_values"] == [] and v2["ok"] is True
    assert concept_check.main(["--v2", "--taxonomy", "x.yaml", str(f)]) == 2
