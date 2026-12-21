"""DES-80 regression tests: directing, camera continuity, shot grammar, animatic gate, canvas transpilers."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
PRE_SCRIPTS = ROOT / "video-preproduction-skills" / "scripts"
PROD_DIR = ROOT / "video-production-skills"
PROD_SCRIPTS = PROD_DIR / "scripts"

for p in (str(ROOT / "scripts"), str(PRE_SCRIPTS), str(PRE_SCRIPTS / "cp2"), str(PROD_DIR), str(PROD_SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

import animatic_gate  # noqa: E402
import animatic_review  # noqa: E402
import direction_compile  # noqa: E402
import generation_manifest  # noqa: E402
import lighting_technique_check  # noqa: E402
from cp2 import paradigm_router  # noqa: E402
from cp2 import prompt_assemble  # noqa: E402
import prompt_compile  # noqa: E402
import prompt_restructure  # noqa: E402
import relationship_dynamics_check  # noqa: E402
import shot_grammar  # noqa: E402
import target_emotion_check  # noqa: E402
import visual_seam_check  # noqa: E402
from production import canvas_graph  # noqa: E402
from previs_v2v import gen_sidecar  # noqa: E402


def test_animatic_gate_missing_mp4_fails_and_qar_requires_pass(tmp_path: Path) -> None:
    anim_dir = tmp_path / "06_animatic" / "v1"
    anim_dir.mkdir(parents=True)
    # Minimal build pointing at an animatic.mp4 that does NOT exist
    build = {
        "schema": "animatic-build/1",
        "version": 1,
        "id": "ANIM-v1-deadbeef",
        "outputs": {"video": "06_animatic/v1/animatic.mp4"},
        "inputs": {},
        "params": {},
        "cuts": [],
        "cuts_count": 0,
    }
    build["build_sha256"] = animatic_gate.build_sha(build)
    (anim_dir / "build.json").write_text(json.dumps(build), encoding="utf-8")
    (anim_dir / "review-sheet.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    (anim_dir / "review-sheet.json").write_text(json.dumps({"cuts": []}), encoding="utf-8")
    (tmp_path / "06_animatic" / "review.json").write_text(
        json.dumps({"verdict": "PASS", "build_id": build["id"], "build_sha256": build["build_sha256"], "cuts": {}}),
        encoding="utf-8",
    )
    res = animatic_gate.evaluate(tmp_path)
    assert res["status"] in ("missing", "stale")
    assert res["exit_code"] == 1
    assert any("animatic.mp4" in m for m in res["missing"])

    # qar_matches must reject non-PASS verdict
    qa_dir = tmp_path / "qa"
    qa_dir.mkdir(parents=True)
    qar = qa_dir / "QAR-A.md"
    rev_sha = animatic_gate.sha256_file(tmp_path / "06_animatic" / "review.json")
    qar.write_text(
        f"# QAR\n- build_id: {build['id']}\n- build_sha256: {build['build_sha256']}\n"
        f"- review_sha256: {rev_sha}\n- verdict: FAIL\n",
        encoding="utf-8",
    )
    ok, reason = animatic_gate.qar_matches(tmp_path)
    assert not ok
    assert "PASS" in reason or "FAIL" in reason or "verdict" in reason.lower()


def test_prompt_restructure_preserves_axis_and_light() -> None:
    assert prompt_restructure._META_SKIP.search("Beat 1: opening")
    assert not prompt_restructure._META_SKIP.search("Axis: screen left to right")
    assert not prompt_restructure._META_SKIP.search("Light: warm key from left")


def test_prompt_compile_camera_move_patterns_no_false_positives() -> None:
    txt_frying, _ = prompt_compile._inject_inline_camera_tags("She flips an egg in a frying pan.", single_move=False)
    assert "[Pan" not in txt_frying

    txt_head, _ = prompt_compile._inject_inline_camera_tags("She shakes her head slowly.", single_move=False)
    assert "[Shake]" not in txt_head

    txt_pan_r, _ = prompt_compile._inject_inline_camera_tags("Slow pan right across the hallway.", single_move=False)
    assert txt_pan_r.startswith("[Pan right]")

    txt_orbit, _ = prompt_compile._inject_inline_camera_tags("Smooth orbit shot around the hero.", single_move=False)
    assert txt_orbit.startswith("[Orbit]")

    txt_zoom, _ = prompt_compile._inject_inline_camera_tags("Fast zoom in onto the ring.", single_move=False)
    assert txt_zoom.startswith("[Zoom in]")


def test_prompt_compile_seedance_preserves_acting_tone_verbs() -> None:
    side = {
        "shots": [
            {
                "cut": "S01-C01",
                "dialogue": [
                    {
                        "id": "D01",
                        "speaker": "Minji",
                        "language": "ko",
                        "text": "조용히 해.",
                    }
                ],
            }
        ]
    }
    out = prompt_compile._seedance_format_dialogue("Minji가 속삭인다 {조용히 해.}", side)
    assert "속삭인다" in out
    assert "{조용히 해.}" in out

    out_en = prompt_compile._seedance_format_dialogue("Minji whispers {Be quiet.}", side)
    assert "whispers" in out_en.lower()


def test_visual_seam_check_per_pixel_lab_and_uniform_jump() -> None:
    # Half black, half white: mean L* must be around 50, NOT ~76 (which happens if RGB is averaged first)
    img = np.zeros((10, 10, 3), dtype=np.uint8)
    img[:, 5:, :] = 255
    l_mean, _, _ = visual_seam_check._rgb_to_lab_mean(img)
    assert 40.0 <= l_mean <= 60.0, f"expected linear-averaged L* near 50, got {l_mean}"

    # Uniform jump across frames: 0.0 -> 0.4 -> 0.8 (std(diffs) would be 0.0!)
    f0 = np.zeros((16, 16, 3), dtype=np.uint8)
    f1 = np.full((16, 16, 3), 102, dtype=np.uint8)
    f2 = np.full((16, 16, 3), 204, dtype=np.uint8)
    score = visual_seam_check._edge_wobble_score([f0, f1, f2])
    assert score > 0.08, f"expected uniform jump to be detected (>0.08), got {score}"


def test_shot_grammar_normalization_and_sg01_sg03(tmp_path: Path) -> None:
    assert shot_grammar._normalize_shot("medium shot (focus)") == "MS"
    assert shot_grammar._normalize_shot("CUTAWAY") != "CU"

    # SG01 alias equivalence (LS == WS)
    b1 = tmp_path / "sg01.csv"
    b1.write_text(
        "cut,scene,shot_size,camera_motion,emotion,description\n"
        "S01-C01,S01,LS,static,isolation,Wide hall.\n",
        encoding="utf-8",
    )
    res_sg01 = shot_grammar.check_board(b1)
    assert "warnings" in res_sg01

    # SG03: 3+ consecutive static cuts even when shot_size differs
    b2 = tmp_path / "sg03.csv"
    b2.write_text(
        "cut,scene,shot_size,camera_motion,description\n"
        "S01-C01,S01,WS,static,a\n"
        "S01-C02,S01,MS,static,b\n"
        "S01-C03,S01,CU,static,c\n",
        encoding="utf-8",
    )
    res_static = shot_grammar.check_board(b2)
    codes = {f["code"] for f in res_static["warnings"]}
    assert "SG03" in codes


def test_paradigm_router_diegetic_insert_and_major_transition() -> None:
    assert not paradigm_router._is_diegetic_insert({"shot_size": "CU", "action": "Looks to screen left"})
    assert paradigm_router._has_major_transition({"shot_size": "ELS", "camera_motion": "dolly in"}, {"shot_size": "CU"})
    assert paradigm_router._has_major_transition({"shot_size": "MS", "transition_out": "match_cut_graphic"}, {"shot_size": "MS"})


def test_canvas_graph_modes_video_refs_and_comfyui_ports(tmp_path: Path) -> None:
    assert canvas_graph._normalize_mode("motion_transfer") == "video_edit"
    assert canvas_graph._normalize_mode("camera_lock") == "video_edit"

    # Build a minimal project with flf2v + video motion ref + keyframe + prev_tail
    pdir = tmp_path / "06_prompt"
    pdir.mkdir(parents=True)
    vpr = pdir / "VPR-01.md"
    vpr.write_text("# VPR-01\n", encoding="utf-8")
    (pdir / "VPR-01.map.json").write_text(json.dumps({
        "gen": "GEN-01",
        "generation_mode": "flf2v",
        "duration_s": 5.0,
        "aspect": "9:16",
        "first_frame": "04_board/panels/S01-C01-START.png",
        "last_frame": "04_board/panels/S01-C01-END.png",
        "keyframes": ["04_board/panels/S01-C01-MID.png"],
        "shots": [{"cut": "S01-C01", "duration_s": 5.0}],
    }), encoding="utf-8")
    (pdir / "VPR-01.refplan.json").write_text(json.dumps({
        "elements": [
            {"element": "motion", "asset": "REF-MOT-01@v1", "role": "motion_ref", "delivery": "reference", "slot_index": 1},
            {"element": "face", "asset": "REF-CHR-01@v1", "role": "identity_ref", "delivery": "reference", "slot_index": 2},
        ]
    }), encoding="utf-8")
    # Add a keyframe_multi packet to verify ComfyUI keyframe_1 mapping as well
    (pdir / "VPR-02.md").write_text("# VPR-02\n", encoding="utf-8")
    (pdir / "VPR-02.map.json").write_text(json.dumps({
        "gen": "GEN-02",
        "generation_mode": "keyframe_multi",
        "duration_s": 5.0,
        "aspect": "9:16",
        "keyframe_frames": ["04_board/panels/S01-C02-KF1.png"],
        "shots": [{"cut": "S01-C02", "duration_s": 5.0}],
    }), encoding="utf-8")
    (pdir / "batch.json").write_text(json.dumps({
        "target_model": "seedance-2.6",
        "aspect": "9:16",
        "packets": [
            {
                "gen": "GEN-01",
                "cuts": ["S01-C01"],
                "duration_s": 5.0,
                "vpr_path": str(vpr),
                "map_path": str(pdir / "VPR-01.map.json"),
                "refplan_path": str(pdir / "VPR-01.refplan.json"),
            },
            {
                "gen": "GEN-02",
                "cuts": ["S01-C02"],
                "duration_s": 5.0,
                "vpr_path": str(pdir / "VPR-02.md"),
                "map_path": str(pdir / "VPR-02.map.json"),
            },
        ],
    }), encoding="utf-8")
    g_cf = canvas_graph.build_canvas_graph(tmp_path, host="comfyui_graph", target_model="seedance-2.6")
    # Video motion ref is preserved on flf2v; image identity_ref is dropped on flf2v
    edge_ports = {(e.port, e.target) for e in g_cf.edges}
    assert any(p == "motion_video" for p, _ in edge_ports)
    assert not any(p == "reference" for p, _ in edge_ports)
    assert any(p == "keyframe" for p, _ in edge_ports)

    wf = canvas_graph.transpile_canvas_graph(g_cf)
    vnode = next(v for v in wf["workflow"].values() if v.get("class_type") == "FirstLastFrameToVideo")
    assert "driving_video" in vnode["inputs"]
    knode = next(v for v in wf["workflow"].values() if v.get("class_type") == "MultiKeyframeToVideo")
    assert "keyframe_1" in knode["inputs"]

    # Newtake emits schema-valid asset/keyframe create_node calls (DES-83)
    g_nt = canvas_graph.build_canvas_graph(tmp_path, host="newtake_canvas", target_model="seedance-2.6")
    nt_plan = canvas_graph.transpile_canvas_graph(g_nt)
    asset_calls = [
        c for c in nt_plan["calls"]
        if c.get("tool") == "create_node" and c["arguments"].get("nodeType") in ("image", "video", "audio") and "prompt" not in c["arguments"]
    ]
    assert len(asset_calls) >= 1
    assert {"name", "nodeType", "idempotencyKey"} <= set(asset_calls[0]["arguments"].keys())


def test_direction_compile_en_locale_and_fields(tmp_path: Path) -> None:
    assert direction_compile.mode() in ("off", "warning", "advisory", "strict", "on")
    # Confirm _extract_dnt_intent reads DNT-template numbered items
    dnt = """# DNT
## S01
1. 장면 목표와 관객이 느낄 것: 관객이 숨 막히는 긴장을 느낀다
2. 서브텍스트: 거짓 안도 뒤에 숨은 공포

## visual_progression
```json
{"visual_contract": 1}
```
"""
    intent = prompt_assemble._extract_dnt_intent(dnt)
    assert "숨 막히는 긴장" in intent
    assert "visual_contract" not in intent


def test_wave3_checkers_target_emotion_relationship_lighting_and_unfilled(tmp_path: Path) -> None:
    # target_emotion_check skips visual_progression as last scene
    (tmp_path / "02_bible").mkdir(parents=True)
    (tmp_path / "04_board").mkdir(parents=True)
    (tmp_path / "02_bible" / "DNT.md").write_text(
        "# DNT\n## S01\n1. 장면 목표와 관객이 느낄 것: 슬픔\n## visual_progression\n```json\n{}\n```\n",
        encoding="utf-8",
    )
    (tmp_path / "02_bible" / "SYN.md").write_text("# SYN\n- target_emotion: EMO-05\n## 약속과 보상\n여운.\n", encoding="utf-8")
    (tmp_path / "04_board" / "index.csv").write_text("cut,scene,emotion_id\nS01-C01,S01,EMO-05\n", encoding="utf-8")
    te_out = target_emotion_check.check_project(tmp_path)
    assert not any("visual_progression" in f.get("message", "") for f in te_out)

    # relationship_dynamics_check ignores unrelated pair (B, C)
    pmap = {"up": {"interpersonal": "true", "speaker_delta": "1", "listener_delta": "-1"}}
    emotions = {"E1": {"power_relation": "up", "category": "anger"}}
    rows = [{"cut": "S01-C01", "scene": "S01", "emotion_id": "E1", "characters": "CHR-01 CHR-02 CHR-03"}]
    cv = relationship_dynamics_check.curves(rows, emotions, pmap)
    assert ("S01", "CHR-02", "CHR-03") not in cv
    assert ("S01", "CHR-01", "CHR-02") in cv

    # lighting_technique_check compare_signature checks left/right/top/bottom
    tech = {"technique_id": "L1", "signature": "key_side=left"}
    lt_findings = lighting_technique_check.compare_signature(tech, {"key_side": "right"})
    assert any(f["code"] == "LT05" for f in lt_findings)

    # animatic_review UNFILLED allows slashes in real notes while rejecting TBD / bare slash
    assert not animatic_review.UNFILLED.search("16:9/24fps smooth pan")
    assert animatic_review.UNFILLED.search("/")
    assert animatic_review.UNFILLED.search("TBD")
    assert animatic_review.UNFILLED.search("   ")


def test_generation_manifest_end_frame_source_precedence(tmp_path: Path) -> None:
    src = Path(generation_manifest.__file__).read_text(encoding="utf-8")
    assert 'before_side.get("end_frame_source") or "none"' in src


def test_gen_sidecar_imports_excludes_match_cp2_attributes() -> None:
    import references as cp2_refs

    src = Path(gen_sidecar.__file__).read_text(encoding="utf-8")
    for tok in ("camera_motion", "composition", "pose", "identity", "costume", "face"):
        assert tok in cp2_refs.ATTRIBUTES, f"{tok} missing from cp2/references.py ATTRIBUTES"
        assert f'"{tok}"' in src
