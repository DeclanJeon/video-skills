"""DES-98: Newtake mediakit craft, lighting, palette, FLF2V, 9-grid, lock-vs-localize, 12s SFX ad & MKQ QA guards."""
from __future__ import annotations

import re
from pathlib import Path

import yaml

PRE = Path(__file__).resolve().parents[1]
ROOT = PRE.parent
HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _load_yaml(*parts: str) -> dict:
    return yaml.safe_load(ROOT.joinpath(*parts).read_text(encoding="utf-8"))


def test_emotion_distance_matrix_schema():
    data = _load_yaml("video-preproduction-skills/performance-director/references/emotion-distance-matrix.yaml")
    assert data["schema"] == "emotion-distance-matrix-v1"
    assert data["confidence"] == "I"
    assert data["axes"]["neutral_center"] == [3, 3]
    ids = set()
    for a in data["anchors"]:
        assert a["id"] not in ids
        ids.add(a["id"])
        assert 1 <= a["coord"]["distance"] <= 5
        assert 1 <= a["coord"]["arousal"] <= 5
        assert a["micro_acting"]
    assert any(a.get("compound_blend") for a in data["anchors"])
    assert any(a.get("residual_carry") for a in data["anchors"])
    assert "comedic_observer_payoff" in data["rules"]


def test_flf2v_includes_des98_five_new_archetypes():
    cat = _load_yaml("references/flf2v-transition-archetypes.yaml")
    arch = cat["archetypes"]
    new_five = {
        "same_pose_relight",
        "doorframe_wipe_warp",
        "momentum_match_cut",
        "axial_center_snap",
        "pose_locked_outfit_snap",
    }
    assert new_five <= set(arch.keys())
    for name in new_five:
        cfg = arch[name]
        for key in ("aliases", "allow_multi_location", "recommended_duration_s", "reference_basis",
                    "camera_path_en", "camera_path_ko", "phase_templates_en", "phase_templates_ko",
                    "peak_sfx_en", "peak_sfx_ko", "negative_guards"):
            assert cfg.get(key) is not None, f"{name}.{key}"
        assert cfg["phase_templates_en"]["departure"] and cfg["phase_templates_en"]["midpoint"] and cfg["phase_templates_en"]["arrival"]
    assert arch["same_pose_relight"]["allow_multi_location"] is False
    assert arch["doorframe_wipe_warp"]["allow_multi_location"] is True
    assert arch["pose_locked_outfit_snap"]["allow_multi_location"] is False


def test_lighting_prop_and_gobo_rules():
    data = _load_yaml("video-preproduction-skills/lighting-director/references/lighting-prop-and-gobo-rules.yaml")
    assert data["schema"] == "lighting-prop-gobo-v1"
    assert len(data["prop_state_coupling"]) >= 3
    assert len(data["gobo_patterns"]) >= 3
    assert len(data["specialty_setups"]) >= 3
    assert len(data["twilight_continuity_curve"]["stages"]) == 3
    assert data["practical_motivated_rim"]["rule"]


def test_color_palette_cards_and_newtake_canvas_metadata():
    pal = _load_yaml("references/color-palette-cards.yaml")
    assert pal["schema"] == "color-palette-cards-v1"
    assert len(pal["palettes"]) >= 6
    for pid, p in pal["palettes"].items():
        assert 5 <= len(p["swatches"]) <= 6, pid
        assert all(HEX.match(sw) for sw in p["swatches"]), pid
        assert p["ref_still_archetype"] and p["black_floor_behavior"] and p["wardrobe_shift_note"]

    canvas = _load_yaml("references/host-recipes/newtake_canvas.yaml")
    assert canvas["id"] == "newtake_canvas"
    opt = canvas["optional_specs"]
    assert opt["set_architecture_lock"] is True
    assert (ROOT / opt["color_palette_spec"]).is_file()
    assert (ROOT / opt["qa_guards"]).is_file()


def test_lock_vs_localize_schema():
    data = _load_yaml("video-preproduction-skills/concept-benchmark/references/lock-vs-localize-schema.yaml")
    assert data["schema"] == "lock-vs-localize-v1"
    assert {"screen_direction", "camera_distance_curve", "blocking_beat_timestamps", "sky_color_progression", "practical_light_anchor_role"} <= set(data["lock_axes"])
    assert {"landmark_swap", "wardrobe_palette_swap", "architecture_silhouette_swap", "functional_light_anchor_swap"} <= set(data["localize_axes"])


def test_md_specs_and_skill_wiring():
    nine = (PRE / "storyboard-artist/references/multicam-9grid-prompt.md").read_text(encoding="utf-8")
    assert "Block 1" in nine and "Block 2" in nine and "Block 3" in nine and "화면 추론" in nine
    ad = (PRE / "story-writer/references/sfx-ad-12s-template.md").read_text(encoding="utf-8")
    assert "12.3초" in ad and "10초 무대사 물리 개그" in ad
    qa = (PRE / "production-qa/references/mediakit-qa-guards.md").read_text(encoding="utf-8")
    for code in ("MKQ-01", "MKQ-02", "MKQ-03", "MKQ-04"):
        assert code in qa

    wiring = [
        ("performance-director/SKILL.md", "emotion-distance-matrix.yaml"),
        ("lighting-director/SKILL.md", "lighting-prop-and-gobo-rules.yaml"),
        ("storyboard-artist/SKILL.md", "multicam-9grid-prompt.md"),
        ("concept-benchmark/SKILL.md", "lock-vs-localize-schema.yaml"),
        ("story-writer/SKILL.md", "sfx-ad-12s-template.md"),
        ("production-qa/SKILL.md", "mediakit-qa-guards.md"),
    ]
    for rel, needle in wiring:
        assert needle in (PRE / rel).read_text(encoding="utf-8"), f"{rel} missing {needle}"


def test_design_doc_and_work_order_exist():
    assert (PRE / "docs/design/98-newtake-mediakit-craft-and-control-enhancements.md").is_file()
    assert (ROOT / "docs/plans/2026-12-25-des98-newtake-mediakit-work-order.md").is_file()


def test_paradigm_router_detects_and_validates_des98_flf2v_archetypes():
    import sys
    sys.path.insert(0, str(PRE / "scripts"))
    from cp2.paradigm_router import check_flf2v_pair_compatibility, infer_transition_archetype
    from cp2.prompt_compile import _resolve_flf2v_archetype

    assert infer_transition_archetype({"transition_rule": "same_pose_relight"}) == "same_pose_relight"
    assert infer_transition_archetype({"camera_motion": "doorframe wipe warp across eras"}) == "doorframe_wipe_warp"
    assert infer_transition_archetype({"transition_rule": "momentum_match_cut"}) == "momentum_match_cut"
    assert infer_transition_archetype({"camera_motion": "axial center snap 1-point corridor"}) == "axial_center_snap"
    assert infer_transition_archetype({"transition_rule": "pose_locked_outfit_snap"}) == "pose_locked_outfit_snap"

    # prompt_compile resolves new archetypes directly from YAML
    name, cfg = _resolve_flf2v_archetype({"transition_archetype": "same_pose_relight"})
    assert name == "same_pose_relight" and "first-frame camera framing" in cfg["phase_templates_en"]["departure"]

    # same_pose_relight allows intentional lighting shift when framing stays locked
    ok_relight = check_flf2v_pair_compatibility(
        {"shot_size": "MCU", "lighting": "LGT-01", "t_start": "0", "t_end": "3.0"},
        {"shot_size": "MCU", "lighting": "LGT-02"},
        {"aspect": "16:9"},
        {"aspect": "16:9"},
        transition_archetype="same_pose_relight",
    )
    assert ok_relight["issues"] == []

    # pose_locked_outfit_snap warns if scale drifts >= 2 ranks or lighting shifts unexpectedly
    bad_snap = check_flf2v_pair_compatibility(
        {"shot_size": "CU", "lighting": "LGT-01", "t_start": "0", "t_end": "3.0"},
        {"shot_size": "WS", "lighting": "LGT-02"},
        {"aspect": "16:9"},
        {"aspect": "16:9"},
        transition_archetype="pose_locked_outfit_snap",
    )
    codes = {i["code"] for i in bad_snap["issues"]}
    assert {"pose_lock_scale_drift", "lighting_shift_unbridged"} <= codes


def test_des98_controls_cli_and_helpers():
    import json
    import subprocess
    import sys

    sys.path.insert(0, str(PRE / "scripts"))
    import des98_controls as dc

    exact = dc.lookup_emotion_coord(distance=5, arousal=5)
    assert exact["match"] == "exact" and exact["anchor"]["id"] == "EDM-08"
    cue_hit = dc.lookup_emotion_coord(cue="울면서 웃어")
    assert cue_hit["anchor"]["compound_blend"] is True

    pal = dc.lookup_palette("sickly_green")
    assert pal["black_floor_behavior"] == "crushed_dark_emerald" and len(pal["swatches"]) == 6

    lgt = dc.lookup_lighting_spec("gobo_patterns")
    assert len(lgt["gobo_patterns"]) >= 3

    grid = dc.build_9grid_prompt(
        [{"name": "샤오메이", "wardrobe": "빨간 점프수트"}],
        stage_desc="약 40x25미터 모래 운동장",
        sun_vector="서쪽 낮은 오후 태양 -> 동쪽 긴 그림자",
        locks=["목 위만 회전하고 몸통은 남쪽 고정"],
    )
    assert "레이아웃과 흰 배경" in grid["prompt"]
    assert "【출력 형식】" in grid["prompt"]
    assert "【공통 설정·전 패널 엄수】" in grid["prompt"]
    assert "발바닥" in grid["prompt"]

    bad_era = dc.check_era_lock("1930년대 할리우드 드레스, 현대 유리 펜트하우스 배경")
    assert bad_era["ok"] is False and bad_era["findings"][0]["code"] == "MKQ-02"
    good_era = dc.check_era_lock("1930년대 할리우드 드레스, 아르데코 극장 로비 배경")
    assert good_era["ok"] is True

    proc = subprocess.run(
        [sys.executable, str(PRE / "scripts/des98_controls.py"), "check-era-lock", "--text", "1930년대 할리우드 · 현대 유리 펜트하우스"],
        capture_output=True, text=True, check=True,
    )
    parsed = json.loads(proc.stdout)
    assert parsed["ok"] is False and parsed["findings"][0]["code"] == "MKQ-02"


def test_prompt_compile_and_prompt_lint_auto_wire_des98(tmp_path):
    import sys

    sys.path.insert(0, str(PRE / "scripts"))
    from cp2.prompt_compile import _des98_clause, compile_for_model
    import prompt_lint as pl

    # Empty when no DES-98 fields are supplied (byte-for-byte backward compatible)
    assert _des98_clause({}, is_ko=True) == ""
    assert _des98_clause({}, is_ko=False) == ""

    # Populated when emotion_coord + palette_id + gobo_id are present
    clause_ko = _des98_clause({"emotion_coord": "5,1", "palette_id": "cool_blue", "gobo_id": "GOBO-WINDOW-MULLION"}, is_ko=True)
    assert "감정 좌표(거리 5/흥분 1)" in clause_ko
    assert "잔존:" in clause_ko
    assert "쿨 블루" in clause_ko and "crushed_navy" in clause_ko
    assert "window-mullion" in clause_ko

    # Full compile_for_model injects DES-98 clause into compiled prompt
    profile = yaml.safe_load((ROOT / "references/prompt-profiles/kling.yaml").read_text(encoding="utf-8"))
    vpr = (
        "[B1]\nMCU eye-level.\n"
        "[B2]\nTense hallway beat.\n"
        "[B3]\nWoman in pink hoodie.\n"
        "[B4]\nDim living room.\n"
        "[B5]\nShot 1 (0-4s): She turns slowly.\n"
        "[B6]\nQuiet room tone.\n"
        "[B7]\nno subtitles.\n"
    )
    base_side = {"duration_s": 4, "audio_path": "native", "dialogue_language": "ko", "shots": [{"t": [0, 4], "segments": [{"t": [0, 4]}]}]}
    r_plain = compile_for_model(vpr, base_side, model_profile=profile)
    r_wired = compile_for_model(
        vpr,
        {**base_side, "emotion_coord": "EDM-05", "palette_id": "sickly_green", "gobo_id": "GOBO-HARD-SLASH"},
        model_profile=profile,
    )
    assert "crushed_dark_emerald" not in r_plain["compiled_prompt"]
    assert "crushed_dark_emerald" in r_wired["compiled_prompt"]
    assert "razor-sharp diagonal hard sunlight" in r_wired["compiled_prompt"]

    # prompt_lint automatically emits MKQ-02 warning on anachronistic era + modern set
    img_side = {"block_markers": {"B1": "[B1]"}}
    img_findings = pl.lint("image", "[B1]\n1930년대 할리우드 실버 드레스, 현대 유리 펜트하우스 배경, no text, no watermark", img_side, tmp_path)
    assert any(f["code"] == "MKQ-02" and f["severity"] == "warning" for f in img_findings)

    # Respects explicit set_architecture_lock=False opt-out
    opt_out = pl.lint("image", "[B1]\n1930년대 할리우드 실버 드레스, 현대 유리 펜트하우스 배경, no text, no watermark", {**img_side, "set_architecture_lock": False}, tmp_path)
    assert not any(f["code"] == "MKQ-02" for f in opt_out)
