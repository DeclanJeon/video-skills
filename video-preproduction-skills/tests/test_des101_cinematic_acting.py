"""Tests for DES-101: cinematic acting sub-beats, FACS AU dual notation, listener reaction & vocal dynamics."""
from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PRE_SCRIPTS = REPO_ROOT / "video-preproduction-skills" / "scripts"
if str(PRE_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(PRE_SCRIPTS))

from cp2 import cinematic_acting as ca  # noqa: E402
from cp2 import prompt_compile  # noqa: E402
from cp2.prompt_parse import INTERNAL_ID  # noqa: E402
import scene_production_emit  # noqa: E402


BASE_VPR = (
    "[B1]\n85mm portrait close-up, 20:9, 24fps, subtle 35mm film grain.\n"
    "[B2]\nRestrained domestic confrontation.\n"
    "[B3]\nMan in worn brown pinstripe work shirt and woman in beige plaid house dress.\n"
    "[B4]\nMid-century wooden porch with warm late-afternoon backlight. Keep 180-degree axis.\n"
    "[B5]\n0.0-4.0s: Man holds eye contact across the porch.\n"
    "[B6]\nNatural porch room tone and distant summer insects.\n"
    "[B7]\nno subtitles, no BGM.\n"
    "[B8]\nHard cut cleanly at final word.\n"
)


def test_noop_when_des101_absent() -> None:
    profile = {"id": "generic", "dialect": "generic", "models": ["gen-1"], "max_prompt_chars": 4000}
    side = {"generation_mode": "i2v", "duration_s": 5, "prompt_language": "ko", "audio_path": "native", "shots": []}
    res = prompt_compile.compile_for_model(BASE_VPR, side, model_profile=profile)
    assert "cinematic_acting_applied" not in res["provider_params"]
    assert "acting_split_plan" not in res["provider_params"]
    assert "[FACS:" not in res["compiled_prompt"]


def test_facs_acting_csv_lookup_and_no_internal_id_leak() -> None:
    facs_map = ca.load_facs_map()
    assert "EMO-04" in facs_map

    profile = {"id": "seedance_2_6", "dialect": "seedance", "models": ["seedance_2_6"], "max_prompt_chars": 8000, "max_duration_s": 30}
    side = {
        "generation_mode": "r2v",
        "duration_s": 4,
        "prompt_language": "ko",
        "audio_path": "native",
        "shots": [],
        "facs_acting": {
            "emotion_id": "EMO-04",
            "end_au_codes": ["AU25", "AU26"],
            "include_au_codes": True,
            "suppress_overacting": True,
        },
    }
    res = prompt_compile.compile_for_model(BASE_VPR, side, model_profile=profile)
    prompt = res["compiled_prompt"]

    assert res["provider_params"]["cinematic_acting_applied"] is True
    assert res["provider_params"]["prompt_language"] == "en"
    assert "AU4" in prompt and "AU25" in prompt and "AU26" in prompt
    assert "brows lowered" in prompt
    assert "no sobbing" in prompt
    assert "EMO-04" not in prompt
    assert INTERNAL_ID.search(prompt) is None


def test_sub_beats_long_clip_vs_short_clip_split_plan() -> None:
    sub_beats = [
        {
            "t": [0.0, 4.0],
            "phase": "anger_counterattack",
            "physical_action": "몸을 앞으로 기울이고 턱을 내민다",
            "facial_muscle": "눈썹 하압, 콧등 주름, 윗입술 올림",
            "facs_au": ["AU4", "AU5", "AU9", "AU10", "AU20"],
            "hold_restrain": "아직 울지 않는다",
        },
        {
            "t": [4.0, 9.0],
            "phase": "self_defense",
            "physical_action": "오른손으로 가슴을 짧게 한 번 가리킨다",
            "facial_muscle": "눈꺼풀 아래 수광이 맺힌다",
            "facs_au": ["AU1", "AU4"],
            "vocal_dynamics": {"pace": "fast", "emphasis": ["my life"]},
        },
        {
            "t": [9.0, 15.0],
            "phase": "fracture",
            "physical_action": "0.5초 고개를 숙였다가 다시 눈을 든다",
            "facial_muscle": "아랫입술이 미세하게 떨린다",
            "facs_au": ["AU1", "AU15", "AU17"],
            "hold_restrain": "눈물이 고이지만 아직 흘리지 않는다",
        },
        {
            "t": [15.0, 20.0],
            "phase": "vocal_break",
            "physical_action": "짧게 숨을 들이쉰 뒤 다시 시선을 고정한다",
            "facial_muscle": "눈시울이 붉어지고 입술이 떨린다",
            "facs_au": ["AU1", "AU4", "AU25"],
        },
    ]

    # Long-clip 30s model (e.g. Seedance 2.6): renders all sub-beats inline, no split_plan
    long_profile = {"id": "seedance_2_6", "dialect": "seedance", "models": ["seedance_2_6"], "max_prompt_chars": 12000, "max_duration_s": 30}
    side_long = {
        "generation_mode": "r2v",
        "duration_s": 20,
        "prompt_language": "ko",
        "audio_path": "native",
        "shots": [],
        "acting_sub_beats": sub_beats,
    }
    res_long = prompt_compile.compile_for_model(BASE_VPR, side_long, model_profile=long_profile)
    assert "acting_split_plan" not in res_long["provider_params"]
    assert "0-4s:" in res_long["compiled_prompt"]
    assert "15-20s:" in res_long["compiled_prompt"]
    assert "AU20" in res_long["compiled_prompt"]

    # Short-clip 8s model (e.g. Veo 3.1): generates prev_tail split_plan and windows to [0, 8s]
    veo_profile = {
        "id": "veo3_1",
        "dialect": "flow_r2v",
        "models": ["veo3_1"],
        "max_prompt_chars": 5000,
        "max_duration_s": 8,
        "negative_prompt_mode": "positive_rewrite",
    }
    side_short = {
        "generation_mode": "i2v",
        "duration_s": 8,
        "global_offset_s": 0.0,
        "prompt_language": "ko",
        "audio_path": "native",
        "shots": [],
        "acting_sub_beats": sub_beats,
        "acting_restraints": ["intimate_drama"],
    }
    res_short = prompt_compile.compile_for_model(BASE_VPR, side_short, model_profile=veo_profile)
    split_plan = res_short["provider_params"].get("acting_split_plan")
    assert isinstance(split_plan, list) and len(split_plan) >= 3
    assert split_plan[0]["start_source"] == "initial"
    assert split_plan[1]["start_source"] == "prev_tail"
    assert split_plan[1]["carry_au"] == ["AU4", "AU5", "AU9", "AU10", "AU20"]
    assert all(c["duration_s"] <= 8.01 for c in split_plan)
    assert any("acting_sub_beats span exceeds" in w for w in res_short["compatibility"]["warnings"])
    assert "15-20s:" not in res_short["compiled_prompt"]
    assert res_short["negative_rewrite_notes"]


def test_listener_reaction_offscreen_lcut_and_no_lipsync_guard() -> None:
    profile = {"id": "kling_4_0", "dialect": "kling", "models": ["kling_4_0"], "max_prompt_chars": 8000, "negative_prompt_mode": "separate_field"}
    side = {
        "generation_mode": "r2v",
        "duration_s": 6,
        "prompt_language": "ko",
        "audio_path": "native",
        "shots": [],
        "listener_reaction": {
            "listener": "남자",
            "offscreen_speaker": "여자",
            "offscreen_direction": "right",
            "silent_constraint": "전 구간 무발화, 울지 않는다",
            "stages": [
                {"t": [0.0, 2.0], "state": "방어", "detail": "입을 살짝 벌려 반박하려다 멈춤"},
                {"t": [2.0, 4.0], "state": "동요", "detail": "눈 표면 습기 반사광, 억제된 침 삼킴"},
                {"t": [4.0, 6.0], "state": "시선회피", "detail": "처음으로 우상단으로 시선 회피, 코로 천천히 호기", "facs_au": ["AU1", "AU4"]},
            ],
        },
        "acting_restraints": ["intimate_drama", "no_celebrity_likeness"],
    }
    res = prompt_compile.compile_for_model(BASE_VPR, side, model_profile=profile)
    prompt = res["compiled_prompt"]
    neg = res["negative_prompt"]

    assert "[Silent Listener Reaction]" in prompt
    assert "억제된 침 삼킴" in prompt
    assert "시선회피" in prompt
    assert "off-screen" in prompt
    assert "no lip movement or lip-sync on silent listener" in neg
    assert "no theatrical stage overacting" in neg
    assert "no real actor or celebrity likeness" in neg


def test_vocal_dynamics_runway_compact_and_silent_audio_skip() -> None:
    # Native vocal dynamics rendered on Seedance
    seedance_profile = {"id": "seedance_2_6", "dialect": "seedance", "models": ["seedance_2_6"], "max_prompt_chars": 8000}
    side = {
        "generation_mode": "r2v",
        "duration_s": 10,
        "prompt_language": "ko",
        "audio_path": "native",
        "shots": [],
        "vocal_dynamics": {
            "arc": "분노 반격 → 희생 자증 → 목소리 균열 → 눈물 고백",
            "word_emphasis": [
                {"phrase": "my life", "style": "강세"},
                {"phrase": "What about me", "style": "더 작고 느리게, 직전 짧은 흡기"},
            ],
            "nonverbal_audio": ["실제 호흡 전환", "침 삼킴", "울먹임"],
            "tail_hold_s": 0.3,
        },
    }
    res = prompt_compile.compile_for_model(BASE_VPR, side, model_profile=seedance_profile)
    assert "Vocal emotional arc:" in res["compiled_prompt"]
    assert '"my life"(강세)' in res["compiled_prompt"]
    assert "0.3s" in res["compiled_prompt"]

    # Separate audio skips B6 vocal dynamics
    side_sep = {**side, "audio_path": "separate"}
    res_sep = prompt_compile.compile_for_model(BASE_VPR, side_sep, model_profile=seedance_profile)
    assert "Vocal emotional arc:" not in res_sep["compiled_prompt"]

    # Runway compact dialect drops verbose AU Korean glosses and uses compact AU4+AU7+AU23
    runway_profile = {"id": "runway_gen4", "dialect": "runway", "models": ["runway_gen4"], "max_prompt_chars": 1000}
    side_rw = {
        "generation_mode": "i2v",
        "duration_s": 5,
        "prompt_language": "en",
        "audio_path": "silent",
        "shots": [],
        "facs_acting": {"au_codes": ["AU4", "AU7", "AU23"]},
    }
    res_rw = prompt_compile.compile_for_model(BASE_VPR, side_rw, model_profile=runway_profile)
    assert "AU4+AU7+AU23" in res_rw["compiled_prompt"]
    assert len(res_rw["compiled_prompt"]) <= 1000


def test_validate_and_scene_production_emit_preservation(tmp_path: Path) -> None:
    bad_side = {
        "acting_sub_beats": [
            {"t": [0.0, 5.0], "facs_au": ["AU4"]},
            {"t": [4.0, 8.0], "facs_au": ["AU99"]},
        ],
        "listener_reaction": {"stages": []},
    }
    errs = ca.validate(bad_side)
    assert any("overlaps" in e for e in errs)
    assert any("AU99" in e for e in errs)
    assert any("stages" in e for e in errs)

    # build_sidecar preserves DES-101 fields
    proj = tmp_path / "proj"
    proj.mkdir()
    sidecar = scene_production_emit.build_sidecar(
        proj,
        {
            "id": "VPR-01",
            "gen": "GEN-01",
            "target_model": "seedance_2_6",
            "duration_s": 10.0,
            "aspect": "20:9",
            "acting_sub_beats": [{"t": [0.0, 5.0], "facs_au": ["AU4"]}],
            "facs_acting": {"emotion_id": "EMO-04"},
            "listener_reaction": {"listener": "남자", "stages": [{"t": [0.0, 2.0], "state": "방어", "detail": "침묵"}]},
            "vocal_dynamics": {"tail_hold_s": 0.3},
            "acting_restraints": ["intimate_drama"],
            "word_triggers": [{"phrase": "laugh", "when": "after", "action": "hard cut"}],
            "shot_continuity_anchors": [{"shot_index": 3, "match_shot": 1}],
            "core_mandate": {"not_this": "stage acting", "but_this": "real conflict", "power_source": "micro-expressions"},
            "spatial_identity_lock": {"distance_m": 1.0, "left": "Man", "right": "Woman"},
            "shots": [{"a": 0.0, "b": 10.0, "ids": ["S01-C01"], "lines": {}}],
        },
        [],
        ("prompt", {"dialogue": {}}),
        {"gen": "GEN-01", "kind": "normal"},
    )
    for key in ca.DES101_KEYS:
        assert key in sidecar
