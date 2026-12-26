"""Tests for DES-102: 5 bilingual acting DBs, model_fit unification, acting_planner, and AD01-AD08 lint."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
PRE_SCRIPTS = REPO_ROOT / "video-preproduction-skills" / "scripts"
if str(PRE_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(PRE_SCRIPTS))

import acting_planner  # noqa: E402
from cp2 import acting_density_lint as adl  # noqa: E402
from cp2 import cinematic_acting as ca  # noqa: E402
from cp2 import model_fit as mfit  # noqa: E402
from cp2 import prompt_compile  # noqa: E402
from cp2.prompt_dialects import render_slot_mappings  # noqa: E402


FENCES_SCR = """# SCR

## S01 후 backyard porch confrontation
1950년대 후반 뒷마당 현관. 남자와 여자가 마주 서 있다.

- D001: It's not easy for me to admit that I've been standing in the same place for eighteen years.
  meta: 남자 | 빠름 | 억눌린 분노
- D002: Well, I've been standing with you! I've been right here with you, Troy! I got a life, too.
  meta: 여자 | 빠름 | 반격 분노
- D003: I gave eighteen years of my life to stand in the same spot as you.
  meta: 여자 | 빠름 | 자증
- D004: Don't you think I ever wanted other things? Don't you think I had dreams and hopes?
  meta: 여자 | 보통 | 균열
- D005: What about my life? What about me?
  meta: 여자 | 느림 | 목소리 파열
- D006: That I wanted to lay up somewhere and forget about my responsibilities? That I wanted someone to make me laugh—
  meta: 여자 | 빠름 | 오프스크린 울먹임
- D007: so I could feel good?
  meta: 여자 | 아주 느림 | 눈물 붕괴

```speech-timing
[
  {"ids": ["D001"], "start": 0.0, "end": 3.7, "text": "It's not easy for me to admit that I've been standing in the same place for eighteen years."},
  {"ids": ["D002"], "start": 3.7, "end": 6.5, "text": "Well, I've been standing with you! I've been right here with you, Troy! I got a life, too."},
  {"ids": ["D003"], "start": 6.5, "end": 11.5, "text": "I gave eighteen years of my life to stand in the same spot as you."},
  {"ids": ["D004"], "start": 11.5, "end": 16.5, "text": "Don't you think I ever wanted other things? Don't you think I had dreams and hopes?"},
  {"ids": ["D005"], "start": 16.5, "end": 23.0, "text": "What about my life? What about me?"},
  {"ids": ["D006"], "start": 23.0, "end": 29.0, "text": "That I wanted to lay up somewhere and forget about my responsibilities? That I wanted someone to make me laugh—"},
  {"ids": ["D007"], "start": 29.0, "end": 30.0, "text": "so I could feel good?"}
]
```
"""


def test_five_bilingual_dbs_complete_coverage() -> None:
    # 1. All 34 emotions covered in emotion-facs-map.csv + 3-tier intensity lookup works
    rows = ca.load_facs_rows()
    expected = {f"EMO-{i:02d}" for i in range(1, 35)}
    assert expected <= set(rows.keys()), f"missing emotions: {expected - set(rows.keys())}"

    lv1 = ca.lookup_facs_row("EMO-09", intensity=1)
    lv3 = ca.lookup_facs_row("EMO-09", intensity=3)
    lv5 = ca.lookup_facs_row("EMO-09", intensity=5)
    assert lv1 and lv3 and lv5
    assert lv1["facial_microaction_ko"] != lv3["facial_microaction_ko"] != lv5["facial_microaction_ko"]
    assert "no tears yet" in lv1["negative_constraints"].lower()

    # 2. Arc recipes (12), listener catalog (8), vocal lexicon, restraint presets (6)
    recipes = ca.load_arc_recipes()
    assert len(recipes) >= 12
    assert all(r.get("label_ko") and r.get("label_en") and r.get("stages") for r in recipes)

    listeners = ca.load_listener_catalog()
    assert len(listeners) >= 8
    assert all(p.get("silent_constraint_ko") and p.get("silent_constraint_en") and len(p.get("stages") or []) == 3 for p in listeners)

    vocal = ca.load_vocal_lexicon()
    assert len(vocal.get("voice_timbres") or []) >= 8
    assert "double_question" in (vocal.get("punctuation_pacing_rules") or {})

    presets = ca.load_restraint_presets()
    assert len(presets) >= 6
    assert all(p.get("axis_rule_ko") and p.get("axis_rule_en") and p.get("restraint_flags") for p in presets)


def test_model_fit_resolves_hosts_advisory_duration_and_language_policy() -> None:
    # Newtake host override -> 30s Seedance 2.6 Flash & 45s HappyWan (all models enforce English prompts)
    fit_nt = mfit.resolve_fit("seedance_2_6_flash", host="newtake_canvas")
    assert fit_nt["max_duration_s"] == 30.0
    assert fit_nt["prompt_language_policy"] == "en_required"

    fit_hw = mfit.resolve_fit("happy_wan", host="newtake")
    assert fit_hw["max_duration_s"] == 45.0

    # Veo 3.1 -> 8s advisory max + en_required
    fit_veo = mfit.resolve_fit("veo-3.1")
    assert fit_veo["max_duration_s"] == 8.0
    assert fit_veo["prompt_language_policy"] == "en_required"
    assert fit_veo["negative_prompt_mode"] == "positive_rewrite"

    # Kling 4.0 -> 15s + 16000 chars + separate_field
    fit_k4 = mfit.resolve_fit("kling-4.0")
    assert fit_k4["max_duration_s"] == 15.0
    assert fit_k4["max_prompt_chars"] == 16000
    assert fit_k4["negative_prompt_mode"] == "separate_field"

    # Grok -> 0-based <IMAGE_0> tag
    fit_grok = mfit.resolve_fit("grok-video-v15")
    assert fit_grok["tag_base"] == 0
    lines = render_slot_mappings({"references": [{"ref": "CHR-01", "label": "Man", "slot_index": 1}]}, None, dialect="grok")
    assert any("<IMAGE_0>" in ln for ln in lines)


def test_q3_q4_q5_fixed_in_prompt_compile_for_veo_yaml() -> None:
    veo_yaml = yaml.safe_load((REPO_ROOT / "references/prompt-profiles/google_veo.yaml").read_text(encoding="utf-8"))
    vpr = (
        "[B1]\n85mm close-up, 20:9.\n"
        "[B2]\nQuiet domestic tension.\n"
        "[B3]\nMan and woman on wooden porch.\n"
        "[B4]\nLate afternoon sunlight. Keep 180-degree axis.\n"
        "[B5]\n0.0-8.0s: Confrontation across porch.\n"
        "[B6]\nNatural porch ambient sound.\n"
        "[B7]\nno subtitles, no BGM.\n"
        "[B8]\nHard cut cleanly.\n"
    )
    side = {
        "generation_mode": "i2v",
        "duration_s": 8,
        "global_offset_s": 0.0,
        "prompt_language": "ko",  # Even if caller leaves ko, Veo en_required switches acting blocks to English!
        "audio_path": "native",
        "shots": [],
        "facs_acting": {"emotion_id": "EMO-09", "intensity": 3},
        "acting_sub_beats": [
            {"t": [0.0, 6.0], "emotion_id": "EMO-01", "intensity": 5, "facs_au": ["AU4", "AU9", "AU20"]},
            {"t": [6.0, 14.0], "emotion_id": "EMO-09", "intensity": 3, "facs_au": ["AU1", "AU4", "AU15"]},
        ],
        "acting_restraints": ["intimate_drama", "no_early_tears"],
    }
    res = prompt_compile.compile_for_model(vpr, side, model_profile=veo_yaml, target_model="veo-3.1")

    # Q3: advisory_max_duration_s=8 triggered acting_split_plan automatically from real YAML!
    assert len(res["provider_params"].get("acting_split_plan") or []) >= 2
    assert res["provider_params"]["model_fit"]["max_duration_s"] == 8.0
    # Q5: en_required emitted English acting/FACS prose (zero AD05 CJK error!)
    assert res["provider_params"]["model_fit"]["acting_language"] == "en"
    assert "Facial FACS control" in res["compiled_prompt"]
    # Q4: positive_rewrite preserved acting/camera/skin/lip-sync restraints!
    notes_joined = " ".join(res["negative_rewrite_notes"]).lower()
    assert "naturalistic" in notes_joined
    assert "locked-off" in notes_joined
    assert "unretouched" in notes_joined
    assert "controlled emotional restraint" in notes_joined

    # AD01-AD08 lint on this properly compiled Veo prompt must have ZERO errors and ZERO AD07!
    findings = adl.lint_compiled_prompt(res, side, target_model="veo-3.1", model_profile=veo_yaml)
    assert not [f for f in findings if f["severity"] == "error"], findings
    assert not [f for f in findings if f["code"] == "AD07"], findings


def test_acting_planner_fences_30s_adapts_to_seedance_veo_kling(tmp_path: Path) -> None:
    proj = tmp_path / "fences_proj"
    (proj / "01_story").mkdir(parents=True)
    (proj / "01_story/SCR.md").write_text(FENCES_SCR, encoding="utf-8")

    # 1. Seedance 2.6 Flash on Newtake (30s) -> 1 single 30s multi-shot clip with OTS + L-Cut Listener + ECU!
    plan_nt = acting_planner.plan_scene(proj, model_id="seedance_2_6_flash", host="newtake")
    assert plan_nt["recipe_id"] == "anger_to_tearful_collapse"
    assert plan_nt["total_duration_s"] == 30.0
    assert plan_nt["clip_count"] == 1
    roles = [s["shot_role"] for s in plan_nt["clips"][0]["shots"]]
    assert "L_CUT_LISTENER" in roles
    assert "ECU_BREAK" in roles
    assert plan_nt["spatial_axis_180"] == {"남자": "left", "여자": "right"}

    # 2. Veo 3.1 (8s, en_required) -> English acting language + multiple prev_tail-chained clips!
    plan_veo = acting_planner.plan_scene(proj, model_id="veo-3.1")
    assert plan_veo["acting_language"] == "en"
    assert plan_veo["clip_count"] >= 4
    assert plan_veo["clips"][0]["start_source"] == "initial"
    assert all(c["start_source"] == "prev_tail" for c in plan_veo["clips"][1:])
    assert all(c["duration_s"] <= 8.01 for c in plan_veo["clips"])

    # 3. Kling 3.0 (10s) -> multiple clips <= 10s
    plan_k3 = acting_planner.plan_scene(proj, model_id="kling-3.0")
    assert plan_k3["clip_count"] >= 3
    assert all(c["duration_s"] <= 10.01 for c in plan_k3["clips"])


def test_acting_density_lint_catches_ad01_through_ad08() -> None:
    # AD01 (flat 12s clip), AD02 (abstract emotion only), AD03 (2 speakers no 180 axis),
    # AD04 (high intensity no restraints), AD05 (Korean prose to en_required Veo),
    # AD06 (sub_beats exceed 8s without split_plan), AD07 (positive_rewrite dropped), AD08 (EMO-04 leak)
    bad_side = {
        "duration_s": 12.0,
        "audio_path": "native",
        "facs_acting": {"intensity": 5},
        "shots": [
            {"segments": [{"speaker": "남자"}, {"speaker": "여자"}]},
        ],
    }
    bad_res = {
        "target_model": "veo-3.1",
        "compiled_prompt": "화난 표정으로 소리 지른다. 슬픈 표정으로 계속 말한다. EMO-04 S01-C01",
        "negative_prompt": "",
        "negative_rewrite_notes": ["clean natural photographic rendering"],
        "provider_params": {},
    }
    findings = adl.lint_compiled_prompt(bad_res, bad_side, target_model="veo-3.1")
    codes = {f["code"] for f in findings}
    assert {"AD01", "AD02", "AD03", "AD04", "AD05", "AD08"} <= codes, codes

    # Test AD06 + AD07 explicitly
    bad_side2 = {
        "duration_s": 8.0,
        "acting_sub_beats": [{"t": [0.0, 15.0], "facs_au": ["AU4"]}],
        "acting_restraints": ["intimate_drama"],
        "shots": [],
    }
    bad_res2 = {
        "target_model": "veo-3.1",
        "compiled_prompt": "Calm locked-off close-up with brow lowered AU4.",
        "negative_rewrite_notes": ["clean natural photographic rendering"],
        "provider_params": {},
    }
    codes2 = {f["code"] for f in adl.lint_compiled_prompt(bad_res2, bad_side2, target_model="veo-3.1")}
    assert {"AD06", "AD07"} <= codes2, codes2


def test_multi_scene_planner_chr_anchors_and_e2e_adapter_lint_wiring(tmp_path: Path) -> None:
    root_scripts = str(REPO_ROOT / "scripts")
    if root_scripts not in sys.path:
        sys.path.insert(0, root_scripts)
    import model_prompt_adapter  # noqa: PLC0415
    import prompt_lint  # noqa: PLC0415
    import stage_bridge  # noqa: PLC0415

    proj = tmp_path / "multi_scene"
    (proj / "01_story").mkdir(parents=True)
    (proj / "02_bible").mkdir(parents=True)
    (proj / "06_prompt").mkdir(parents=True)
    (proj / "02_bible/CHR-01.md").write_text(
        "# CHR-01 — 남자\n\n## anchor\n50대 중년 남성, 거칠고 피로한 인상.\n", encoding="utf-8"
    )
    (proj / "02_bible/CHR-02.md").write_text(
        "# CHR-02 — 여자\n\n## anchor\n40대 후반 성숙한 여성.\n\n## voice\n사아한 여중음\n", encoding="utf-8"
    )
    multi_scr = FENCES_SCR + "\n## S02 부엌 정적\n- D008: 미안해.\n  meta: 남자 | 느림 | 죄책감\n"
    (proj / "01_story/SCR.md").write_text(multi_scr, encoding="utf-8")

    # 1. Multi-scene planning + CHR anchor & voice timbre extraction
    proj_plan = acting_planner.plan_project(proj, model_id="seedance_2_6_flash", host="newtake")
    assert proj_plan["format"] == "acting-plan-project/1"
    assert proj_plan["scene_count"] == 2
    assert proj_plan["total_clip_count"] == 2
    assert "남자" in proj_plan["character_anchors"]
    assert proj_plan["character_anchors"]["여자"]["voice_timbre"] == "사아한 여중음"

    (proj / "06_prompt/acting-plan-v1.json").write_text(
        json.dumps(proj_plan, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    extracted = ca.load_acting_plan_for_gen(proj, "GEN-01", scene_ids=["S01"])
    assert extracted.get("acting_sub_beats")
    assert extracted.get("listener_reaction")
    assert extracted.get("vocal_dynamics")
    assert extracted.get("acting_restraints")

    # 2. model_prompt_adapter automatically runs AD01-AD08 and writes acting_density_findings
    vpr = (
        "[B1]\n85mm close-up, 20:9.\n[B2]\nQuiet tension.\n[B3]\nMan and woman.\n"
        "[B4]\nWooden porch, 180-degree axis.\n[B5]\n0.0-8.0s: Confrontation.\n"
        "[B6]\nPorch room tone.\n[B7]\nno subtitles, no BGM.\n[B8]\nHard cut.\n"
    )
    (proj / "06_prompt/VPR-01.md").write_text(vpr, encoding="utf-8")
    (proj / "06_prompt/VPR-01.map.json").write_text(
        json.dumps(
            {
                "id": "VPR-01",
                "gen": "GEN-01",
                "duration_s": 8.0,
                "audio_path": "native",
                "prompt_language": "ko",
                "block_markers": {f"B{i}": f"[B{i}]" for i in range(1, 9)},
                "shots": [{"t": [0.0, 8.0], "segments": []}],
                "facs_acting": {"emotion_id": "EMO-09", "intensity": 3},
                "acting_restraints": ["intimate_drama"],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    rc, manifest = model_prompt_adapter.compile_project_for_model(proj, "veo-3.1")
    assert rc == 0
    assert "acting_density_findings" in manifest["packets"][0]
    pay = json.loads((proj / "06_prompt/VPR-01.veo-3.1.payload.json").read_text(encoding="utf-8"))
    assert "acting_density_findings" in pay
    assert not [f for f in pay["acting_density_findings"] if f["severity"] == "error"]

    # 3. prompt_lint runs AD05/AD08 when DES-101 controls exist
    lint_findings = prompt_lint.lint(
        "video",
        "[B1]\n화난 표정으로 말한다.\n[B2]\n감정.\n[B3]\n남자.\n[B4]\n배경.\n"
        "[B5]\n화난 표정으로 소리 지른다.\n[B6]\n현장음.\n[B7]\nno subtitles, no BGM.\n[B8]\n끝.\n",
        {
            "duration_s": 8.0,
            "target_model": "veo-3.1",
            "prompt_profile": "multishot_compact",
            "audio_path": "native",
            "block_markers": {f"B{i}": f"[B{i}]" for i in range(1, 9)},
            "shots": [{"t": [0.0, 8.0], "segments": []}],
            "facs_acting": {"emotion_id": "EMO-04", "intensity": 4},
        },
        proj,
    )
    assert any(f["code"] == "AD05" for f in lint_findings)

    # 4. stage_bridge surfaces DES-102 doc on drama P6
    p6_payload = stage_bridge.build_bridge_payload(project=None, stage="P6", goal="final", genre="drama")
    assert any("102-acting-knowledge-dbs-auto-planner-and-model-fit-qa.md" in s for s in p6_payload["mandatory_read_skills"])


def test_four_finishing_craft_features_in_planner_and_compiler(tmp_path: Path) -> None:
    proj = tmp_path / "craft4"
    (proj / "01_story").mkdir(parents=True)
    (proj / "01_story/SCR.md").write_text(FENCES_SCR, encoding="utf-8")

    plan = acting_planner.plan_scene(proj, model_id="seedance_2_6_flash", host="newtake")
    shots = plan["clips"][0]["shots"]
    # 1. Word triggers extracted on eighteen years / my life / laugh— / good?
    lcut = next(s for s in shots if s["shot_role"] == "L_CUT_LISTENER")
    ecu = next(s for s in shots if s["shot_role"] == "ECU_BREAK")
    assert lcut["match_shot"] == 1
    assert ecu["closer_than_shot"] == 2
    assert any(
        tr["phrase"].lower() == "laugh" and tr["when"] == "after"
        for st in lcut["listener_reaction"]["stages"]
        for tr in st.get("word_triggers") or []
    )
    assert any(
        tr["phrase"].lower() == "good" and tr["when"] == "before"
        for sb in ecu["acting_sub_beats"]
        for tr in sb.get("word_triggers") or []
    )

    # 2. Extract and compile through prompt_compile (Korean Seedance & English Veo)
    extracted = ca.extract_acting_plan_for_gen(plan, "GEN-01")
    assert extracted["core_mandate"]["not_this"]
    assert extracted["spatial_identity_lock"]["distance_m"] == 1.0
    assert extracted["shot_continuity_anchors"]

    vpr = (
        "[B1]\n85mm close-up, 20:9.\n[B2]\nPorch confrontation.\n[B3]\nMan and woman.\n"
        "[B4]\nWooden porch.\n[B5]\n0.0-30.0s: Confrontation.\n"
        "[B6]\nPorch room tone.\n[B7]\nno subtitles, no BGM.\n[B8]\nHard cut.\n"
    )
    sd_prof = yaml.safe_load((REPO_ROOT / "references/prompt-profiles/bytedance_seedance.yaml").read_text(encoding="utf-8"))
    res_sd = prompt_compile.compile_for_model(
        vpr,
        {"generation_mode": "r2v", "duration_s": 30, "prompt_language": "ko", "audio_path": "native", "target_host": "newtake", "shots": [], **extracted},
        model_profile=sd_prof,
        target_model="seedance-2.6-flash",
    )
    p_sd = res_sd["compiled_prompt"]
    assert res_sd["provider_params"]["prompt_language"] == "en"
    assert res_sd["provider_params"]["model_fit"]["acting_language"] == "en"
    assert "1m apart" in p_sd
    assert "invariant face, age, wardrobe, hairstyle, standing_position with no drift" in p_sd
    assert "matching Shot 1's exact camera direction" in p_sd
    assert "tighter to the face than Shot 2" in p_sd
    assert 'immediately after "laugh"' in p_sd
    assert p_sd.strip().splitlines()[-1].startswith("Core mandate:")

    veo_prof = yaml.safe_load((REPO_ROOT / "references/prompt-profiles/google_veo.yaml").read_text(encoding="utf-8"))
    plan_en = acting_planner.plan_scene(proj, model_id="veo-3.1")
    ext_en = ca.extract_acting_plan_for_gen(plan_en, "GEN-01")
    res_en = prompt_compile.compile_for_model(
        vpr,
        {"generation_mode": "i2v", "duration_s": 8, "prompt_language": "ko", "audio_path": "native", "shots": [], **ext_en},
        model_profile=veo_prof,
        target_model="veo-3.1",
    )
    p_en = res_en["compiled_prompt"]
    assert "1m apart" in p_en
    assert p_en.strip().splitlines()[-1].startswith("Core mandate:")


def test_live_output_quality_fixes_chronology_sfx_dedup_lang_particle(tmp_path: Path) -> None:
    proj = tmp_path / "live_qa"
    (proj / "01_story").mkdir(parents=True)
    (proj / "01_story/SCR.md").write_text(FENCES_SCR, encoding="utf-8")

    plan_sd = acting_planner.plan_scene(proj, model_id="seedance_2_6_flash", host="newtake")
    ext_sd = ca.extract_acting_plan_for_gen(plan_sd, "GEN-01")
    sd_prof = yaml.safe_load((REPO_ROOT / "references/prompt-profiles/bytedance_seedance.yaml").read_text(encoding="utf-8"))
    vpr = (
        "[B1]\n20:9, 85mm close-up, 24fps.\n[B2]\nDomestic drama.\n"
        "[B3]\nMan and woman on porch.\n[B4]\nWooden porch, late afternoon light.\n"
        '[B5]\n0.0-3.7s: Man speaks "It\'s not easy."\n'
        "[B6]\n가벼운 여름 벌레 울음, 먼 새소리.\n[B7]\nno subtitles, no BGM.\n[B8]\nHard cut.\n"
    )
    side_sd = {
        "generation_mode": "r2v",
        "duration_s": 30,
        "prompt_language": "ko",
        "dialogue_language": "en",
        "audio_path": "native",
        "target_host": "newtake",
        "shots": [],
        **ext_sd,
    }
    res_sd = prompt_compile.compile_for_model(vpr, side_sd, model_profile=sd_prof, target_model="seedance-2.6-flash")
    prompt = res_sd["compiled_prompt"]

    # 1. Chronological order: 16.5-23s -> Shot 3 Listener (23-29s) -> Shot 4 ECU (29-30s, NOT 29.85-30s!)
    assert "29.85-30s:" not in prompt
    assert "29-30s:" in prompt
    assert prompt.index("16.5-23s:") < prompt.index("Shot 3:") < prompt.index("[Silent Listener Reaction]") < prompt.index("Shot 4:") < prompt.index("29-30s:")
    # Inline Seedance {dialogue} interleaved at exact beats with English framing
    assert "speaks in English: {It's not easy" in prompt
    assert "speaks in English: {That I wanted to lay up" in prompt
    assert "speaks in English: {so I could feel good?}" in prompt

    # 2. Seedance <...> wraps ambient sound ONLY, never vocal/offscreen directing clauses
    assert "<가벼운 여름 벌레 울음, 먼 새소리>" in prompt
    assert "<Off-screen voice" not in prompt
    assert "<Vocal arc" not in prompt
    assert "off-screen from the right" in prompt

    # 3. Semantic negative dedup keeps acting negatives crisp (< 15 items)
    assert len(ca.compile_acting_blocks(side_sd, is_ko=False, dialect="seedance")["b7_negatives"]) < 15

    # 4. All Seedance dialogue lines use pure English framing while preserving quoted spoken language verbatim
    mixed = prompt_compile._seedance_format_dialogue(
        'Man speaks: "Hello there."\n남자가 말한다: "Good morning."\n서윤이 속삭인다: "오늘 회의 시작하죠."',
        {"dialogue_language": "ko", "prompt_language": "ko"},
    )
    assert "Man speaks in Korean: {Hello there.}" in mixed
    assert "남자 speaks in Korean: {Good morning.}" in mixed
    assert "서윤 whispers in Korean: {오늘 회의 시작하죠.}" in mixed
    assert "한국어로 말한다" not in mixed
    assert "영어로 말한다" not in mixed

    # 5. Unconditional English acting prose (no raw Korean framing particles or listener role leaks)
    assert "이(가)" not in prompt
    assert "Not theatrical stage overacting, but" in prompt
    assert "Woman speaks off-screen" in prompt
    assert "on-screen Man does not move lips" in prompt
    assert "여자 speaks" not in prompt
    assert "on-screen 남자" not in prompt

    # 6. Veo 3.1 en_required uses pure English speaker label ("Man speaks:", not "남자 speaks:")
    veo_prof = yaml.safe_load((REPO_ROOT / "references/prompt-profiles/google_veo.yaml").read_text(encoding="utf-8"))
    plan_veo = acting_planner.plan_scene(proj, model_id="veo-3.1")
    ext_veo = ca.extract_acting_plan_for_gen(plan_veo, "GEN-01")
    res_veo = prompt_compile.compile_for_model(
        vpr,
        {"generation_mode": "i2v", "duration_s": plan_veo["clips"][0]["duration_s"], "prompt_language": "ko", "dialogue_language": "en", "audio_path": "native", "shots": [], **ext_veo},
        model_profile=veo_prof,
        target_model="veo-3.1",
    )
    assert 'Man speaks: "It\'s not easy' in res_veo["compiled_prompt"]
    assert "남자 speaks:" not in res_veo["compiled_prompt"]


def test_unconditional_english_video_prompts_across_models_and_ad05_guard(tmp_path: Path) -> None:
    import re
    import voice_design_compiler as vdc
    from cp2 import acting_density_lint as adl

    # 1. Every video model resolves to en_required policy
    for model_id in ("seedance-2.6-flash", "kling-4.0", "veo-3.1", "happywan", "runway-gen4", "generic"):
        assert mfit.resolve_fit(model_id)["prompt_language_policy"] == "en_required", model_id

    # 2. AD05 catches non-English prompt prose on Seedance too (not just Veo/Runway), while allowing Korean quoted dialogue
    korean_prose = "85mm 인물 클로즈업, 남자가 현관에 서서 눈썹을 찌푸리며 화를 억누른다. 남자가 말한다: {십팔 년을 같은 자리에 서 있었어.}"
    f_bad = adl.lint_compiled_prompt({"compiled_prompt": korean_prose}, {"duration_s": 5, "audio_path": "native", "shots": []}, target_model="seedance-2.6-flash")
    assert any(f["code"] == "AD05" and f["severity"] == "error" for f in f_bad)

    english_prose_ko_dialogue = (
        "85mm portrait close-up, 20:9, 24fps. Man stands on the wooden porch, brow lowered (AU4) and jaw clenched, "
        "restraining years of frustration. Man speaks in Korean: {십팔 년을 같은 자리에 서 있었어.}"
    )
    f_ok = adl.lint_compiled_prompt({"compiled_prompt": english_prose_ko_dialogue}, {"duration_s": 5, "audio_path": "native", "shots": []}, target_model="seedance-2.6-flash")
    assert not any(f["code"] == "AD05" for f in f_ok)

    # 3. voice_design_compiler never leaks Korean cadence/forbidden_ceiling into English voice/native anchors
    voc_spec = {
        "voc_id": "VOC-01",
        "character_ref": "CHR-01",
        "demographics": {"apparent_age_range": "20-25", "gender_presentation": "female"},
        "acoustics": {"register": "low_alto", "f0_hz_range": [175, 220], "timbre_tags": ["dry", "crisp"]},
        "delivery": {"baseline_wpm_en": 140, "cadence": "차분하고 건조한 어조"},
        "emotion_modulation": {"forbidden_ceiling": "과장된 비명 금지"},
        "audition_lines": {"neutral": "테스트 대사입니다." * 15},
    }
    el = vdc.compile_for_elevenlabs(voc_spec)
    nv = vdc.compile_for_native_video(voc_spec)
    assert not re.search(r"[\uac00-\ud7a3]", el["voice_description"])
    assert not re.search(r"[\uac00-\ud7a3]", nv["anchor_en"])


