"""Comprehensive test suite verifying 100% of DES-105 implementation:
- Axis 1: 12 Harmony Stacking Recipes (STK-01..12) + 5 Counterpoint Recipes (CTP-01..05), DK01-DK03
- Axis 2: 4 new lighting techniques (LT-UNDERLIGHT/SHORT/BROAD/VOLUMETRIC) + CTP exemption + optical clauses in prompt_assemble
- Axis 3: Cinematography grammar linter CG01 (30-deg jump cut), CG02 (screen_direction), CG03 (Eye-Trace 3x3), CG04 (optical)
- Axis 4: Off-Screen Space Economy AI-slop advisor & completeness (OS01-OS02)
- Axis 5: Shape Language in image_prompt_compiler + Pixar Color Script Bar in preprod_lookbook_packager
- Axis 6: Walter Murch Rule-of-Six weighted QA triage + Kuleshov 3-cut pairing in acting_planner
- Axis 7: Hollywood Script Lock Color Revisions (RV01-RV02) + DOOD/Stripboard + SL21/SL22 + CP-PRE/stage_bridge integration
"""
from __future__ import annotations

import csv
import json
import os
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PRE_SCRIPTS = REPO_ROOT / "video-preproduction-skills" / "scripts"
ROOT_SCRIPTS = REPO_ROOT / "scripts"
PRO_ROOT = REPO_ROOT / "video-production-skills"
for _p in (str(PRE_SCRIPTS), str(ROOT_SCRIPTS), str(PRO_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import acting_planner  # noqa: E402
import checkpoint_report  # noqa: E402
import cinematography_grammar_lint as cgl  # noqa: E402
import directing_stack_engine as dse  # noqa: E402
import image_prompt_compiler as ipc  # noqa: E402
import lighting_technique_check as ltc  # noqa: E402
import preprod_lookbook_packager as lookbook  # noqa: E402
import production_schedule  # noqa: E402
import scene_breakdown_sheet as sbs  # noqa: E402
import script_revision_lock as srl  # noqa: E402
import stage_bridge  # noqa: E402
import story_lint  # noqa: E402
from production import retry_patch  # noqa: E402


def test_axis1_directing_stack_12_harmony_5_counterpoint_and_lint(tmp_path: Path) -> None:
    db = dse.load_recipes()
    assert len(db["harmony"]) == 12
    assert len(db["counterpoint"]) == 5
    for i in range(1, 13):
        assert f"STK-{i:02d}" in db["harmony"]
    for i in range(1, 6):
        assert f"CTP-{i:02d}" in db["counterpoint"]

    # Keyword match + optical compilation
    hit = dse.match_recipe("극도의 패닉과 심리적 붕괴 공포")
    assert hit is not None and hit["id"] == "STK-03"
    ctp_hit = dse.match_recipe("화창한 대낮 공포 미드소마 스타일")
    assert ctp_hit is not None and ctp_hit["id"] == "CTP-01"

    opt = dse.build_optical_clause({
        "directing_stack": "STK-03",
        "shutter_angle": "90deg",
        "catchlight_policy": "dead_eyes",
        "lookroom_policy": "short_sided",
        "blocking_geometry": "triangular_depth",
        "offscreen_economy": "reaction_plus_sound",
    })
    assert "STK-03" in opt["recipes_used"]
    assert "20-degree Dutch" in opt["compiled_optical_en"]
    assert "zero catchlight" in opt["compiled_optical_en"]
    assert "short-sided" in opt["compiled_optical_en"]
    assert "triangular" in opt["compiled_optical_en"]
    assert "off-screen" in opt["compiled_optical_en"]

    # Lint DK01 (unknown), DK02 (harmony lighting conflict), DK03 (CTP without rationale)
    (tmp_path / "04_board").mkdir(parents=True)
    rows = [
        {"cut": "S01-C01", "directing_stack": "STK-99", "counterpoint": "", "technique_id": "", "shot_size": "CU", "note": ""},
        {"cut": "S01-C02", "directing_stack": "STK-02", "counterpoint": "", "technique_id": "LT-HIGHKEY", "shot_size": "WS", "note": ""},
        {"cut": "S01-C03", "directing_stack": "STK-02", "counterpoint": "CTP-01", "technique_id": "LT-HIGHKEY", "shot_size": "WS", "note": ""},
    ]
    with (tmp_path / "04_board/index.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    audit = dse.lint_project(tmp_path)
    codes = {f["code"] for f in audit["findings"]}
    assert {"DK01", "DK02", "DK03"} <= codes
    # S01-C03 has CTP-01 -> no DK02 contradiction on C03!
    assert not any(f["code"] == "DK02" and f["target"] == "S01-C03" for f in audit["findings"])


def test_axis2_new_lighting_techniques_and_counterpoint_exemption() -> None:
    techs = ltc.load_techniques()
    for tid in ("LT-UNDERLIGHT", "LT-SHORT", "LT-BROAD", "LT-VOLUMETRIC"):
        assert tid in techs
        assert ltc.phrase(techs[tid], "en")

    # LT-HIGHKEY on TOD-night-ext normally fires LT02, but CTP-01 exempts LT02!
    r_normal = [{"cut": "S01-C01", "scene": "S01", "technique_id": "LT-HIGHKEY", "tod_rule": "TOD-night-ext"}]
    f_normal = ltc.check_cuts(r_normal, language="en")
    assert any(f["code"] == "LT02" for f in f_normal)

    r_ctp = [{"cut": "S01-C01", "scene": "S01", "technique_id": "LT-HIGHKEY", "tod_rule": "TOD-night-ext", "counterpoint": "CTP-01"}]
    f_ctp = ltc.check_cuts(r_ctp, language="en")
    assert not any(f["code"] == "LT02" for f in f_ctp)


def test_axes3_and_4_cinematography_grammar_and_offscreen_economy(tmp_path: Path) -> None:
    (tmp_path / "04_board").mkdir(parents=True)
    rows = [
        {
            "cut": "S01-C01", "scene": "S01", "t_start": "0.0", "t_end": "2.0",
            "shot_size": "MCU", "camera_angle": "eye_level", "camera_move": "static",
            "characters_visible": "CHR-01", "screen_direction": "L2R",
            "focal_zone_start": "TL", "focal_zone_end": "TL",
            "catchlight_policy": "dead_eyes", "technique_id": "LT-HIGHKEY",
            "shutter_angle": "180deg", "directing_stack": "", "counterpoint": "",
            "offscreen_economy": "", "note": "Normal talk", "sfx": "",
        },
        {
            # Identical MCU/eye_level/static on CHR-01 -> CG01; L2R->R2L -> CG02; TL->BR in 1.5s -> CG03
            "cut": "S01-C02", "scene": "S01", "t_start": "2.0", "t_end": "3.5",
            "shot_size": "MCU", "camera_angle": "eye_level", "camera_move": "static",
            "characters_visible": "CHR-01", "screen_direction": "R2L",
            "focal_zone_start": "BR", "focal_zone_end": "BR",
            "catchlight_policy": "", "technique_id": "",
            "shutter_angle": "90deg", "directing_stack": "STK-12", "counterpoint": "",
            "offscreen_economy": "", "note": "Fast cut", "sfx": "",
        },
        {
            # Wide crowd/monster shot without offscreen_economy -> OS01
            "cut": "S01-C03", "scene": "S01", "t_start": "3.5", "t_end": "8.0",
            "shot_size": "WS", "camera_angle": "high_angle", "camera_move": "pan",
            "characters_visible": "CHR-01", "screen_direction": "",
            "focal_zone_start": "MC", "focal_zone_end": "MC",
            "catchlight_policy": "", "technique_id": "",
            "shutter_angle": "", "directing_stack": "", "counterpoint": "",
            "offscreen_economy": "", "note": "Massive battle with hundreds of soldiers and building collapse", "sfx": "",
        },
        {
            # Offscreen economy declared but missing sound/visual pairing -> OS02
            "cut": "S01-C04", "scene": "S01", "t_start": "8.0", "t_end": "11.0",
            "shot_size": "MS", "camera_angle": "eye_level", "camera_move": "static",
            "characters_visible": "CHR-02", "screen_direction": "",
            "focal_zone_start": "MC", "focal_zone_end": "MC",
            "catchlight_policy": "", "technique_id": "",
            "shutter_angle": "", "directing_stack": "", "counterpoint": "",
            "offscreen_economy": "reaction_plus_sound", "note": "stands calmly", "sfx": "",
        },
    ]
    with (tmp_path / "04_board/index.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    res = cgl.check_project(tmp_path)
    codes = {f["code"] for f in res["findings"]}
    assert {"CG01", "CG02", "CG03", "CG04", "OS01", "OS02"} <= codes
    assert len(res["offscreen_recommendations"]) == 1
    assert res["offscreen_recommendations"][0]["cut"] == "S01-C03"


def test_axis5_shape_language_and_pixar_color_script_bar(tmp_path: Path) -> None:
    (tmp_path / "01_story").mkdir(parents=True)
    (tmp_path / "02_bible").mkdir(parents=True)
    (tmp_path / "04_board").mkdir(parents=True)
    (tmp_path / "06_prompt").mkdir(parents=True)

    (tmp_path / "02_bible/CHR-01.md").write_text(
        "# CHR-01 — 묘화 (Myohwa)\n\n"
        "## anchor_en\n18-year-old East Asian woman in celadon hanbok.\n\n"
        "## persona-architecture\n```json\n"
        '{"shape_language": {"primary_shape": "circle", "hidden_accent_shape": "triangle", '
        '"silhouette_hook": "rounded maid sleeves with sharp angular silver hairpin"}}\n```\n',
        encoding="utf-8",
    )
    img_res = ipc.compile_reference_prompt(tmp_path, "CHR-01")
    assert img_res["lint_ok"] is True
    assert "primary shape language (circle)" in img_res["prompt"]
    assert "hidden triangle accent" in img_res["prompt"]
    assert "angular silver hairpin" in img_res["prompt"]

    (tmp_path / "01_story/SYN.md").write_text("# Synopsis\n\n## Logline\nA palace mystery.\n", encoding="utf-8")
    (tmp_path / "01_story/SCR.md").write_text(
        "## S01 EXT. COURTYARD - NIGHT\nLOC-01. CHR-01 walks.\n\n"
        "## S02 INT. PAVILION - DAWN\nLOC-02. CHR-01 writes.\n",
        encoding="utf-8",
    )
    (tmp_path / "04_board/index-header.json").write_text(json.dumps({"runtime_s": 12, "aspect": "16:9", "audio_path": "native"}), encoding="utf-8")
    rows = [
        {"cut": "S01-C01", "scene": "S01", "t_start": "0", "t_end": "6", "shot_size": "CU", "start_source": "ref_frame", "location": "LOC-01", "characters_visible": "CHR-01", "props": "PRP-01", "directing_stack": "STK-04", "counterpoint": ""},
        {"cut": "S02-C01", "scene": "S02", "t_start": "6", "t_end": "12", "shot_size": "WS", "start_source": "ref_frame", "location": "LOC-02", "characters_visible": "CHR-01", "props": "", "directing_stack": "STK-02", "counterpoint": "CTP-01"},
    ]
    with (tmp_path / "04_board/index.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    sbs.build_breakdown(tmp_path, write=True)
    sched = production_schedule.build_schedule(tmp_path, write=True)
    assert sched["dood_matrix"], "expected DOOD asset matrix"
    assert sched["stripboard_clusters"], "expected stripboard location x TOD clusters"
    sched_md = (tmp_path / "04_board/PRODUCTION-SCHEDULE.md").read_text(encoding="utf-8")
    assert "Stripboard (Location × Time-of-Day Clusters)" in sched_md
    assert "DOOD — Asset Out of Waves" in sched_md

    lookbook.build_lookbook_package(tmp_path, write=True)
    html_txt = (tmp_path / "06_prompt/PREPROD-DECK.html").read_text(encoding="utf-8")
    assert "Scene Color Script Strip (DES-105)" in html_txt
    assert "cs-strip" in html_txt
    assert "STK-04" in html_txt and "CTP-01" in html_txt
    assert "DOOD — Asset Out of Waves" in html_txt


def test_axis6_murch_rule_of_six_triage_and_kuleshov_pairing(tmp_path: Path) -> None:
    # Tier 1: Emotion (51%) -> Must Retry
    t1 = retry_patch.triage_clip_defects("GEN-01", ["overacting"])
    assert t1["tier"] == "tier1_must_retry"
    assert t1["top_axis"] == "emotion"
    assert t1["murch_weight_sum"] == 51
    assert t1["recommended_action"] == "retry_generation"

    # Tier 2: Rhythm (10%) + Eye-Trace (7%) -> Fix in Post First
    t2 = retry_patch.triage_clip_defects("GEN-02", ["rhythm_tail_pad", "eye_trace_jump"])
    assert t2["tier"] == "tier2_post_fix_first"
    assert t2["murch_weight_sum"] == 17
    assert t2["recommended_action"] == "fix_in_post_first"

    # Tier 3: Minor 3D continuity (4%) while Emotion & Story >= 95% -> Protect performance, accept with residual!
    t3 = retry_patch.triage_clip_defects("GEN-03", ["minor_prop_position"], emotion_score=98.0, story_score=96.5)
    assert t3["tier"] == "tier3_accept_with_residual"
    assert t3["murch_weight_sum"] == 4
    assert t3["recommended_action"] == "accept_with_residual"

    # Kuleshov 3-cut pairing in acting_planner for high-intensity confrontation
    (tmp_path / "01_story").mkdir(parents=True)
    (tmp_path / "01_story/SCR.md").write_text(
        "## S01 INT. ROOM - NIGHT\n극도의 분노와 배신감 속에서 진실이 폭발한다.\n"
        "- D001: \"You hid the poison for eighteen years!\" [meta: Troy | fast | furious]\n"
        "- D002: \"I gave my entire life to stand beside you.\" [meta: Rose | cracking | heartbroken]\n",
        encoding="utf-8",
    )
    ap = acting_planner.plan_scene(tmp_path, scene_id="S01")
    assert ap["directing_stack_recommendation"] is not None
    assert ap["kuleshov_pairing"] is not None
    assert ap["kuleshov_pairing"]["enabled"] is True
    assert len(ap["kuleshov_pairing"]["sequence"]) == 3


def test_axis7_script_color_revisions_story_density_and_orchestrator_wiring(tmp_path: Path) -> None:
    (tmp_path / "01_story").mkdir(parents=True)
    (tmp_path / "02_bible").mkdir(parents=True)
    (tmp_path / "04_board").mkdir(parents=True)

    scr = tmp_path / "01_story/SCR.md"
    scr.write_text(
        "# SCR\n\n"
        "## S01 INT. OFFICE - DAY\n문을 두드리고 들어와서 인사한다. 안녕하세요.\n\n"
        "## S02 EXT. STREET - NIGHT\n대규모 폭발과 격투가 벌어진다.\n\n"
        "## S03 EXT. ROOFTOP - NIGHT\n칼을 들고 추격하며 비명이 울린다.\n\n"
        "## S04 INT. LAB - NIGHT\n독살 위기와 붕괴가 이어진다.\n\n"
        "## S05 EXT. BRIDGE - NIGHT\n총격과 살인 위기가 절정에 달한다.\n",
        encoding="utf-8",
    )
    (tmp_path / "01_story/SYN.md").write_text(
        "# SYN\n\n## story_core\n```json\n{\"story_contract\": 2, \"premise\": \"test\", \"controlling_idea\": {\"value\": \"truth\", \"cause\": \"courage\"}}\n```\n",
        encoding="utf-8",
    )
    (tmp_path / "01_story/PLT.md").write_text("# PLT\n- B01: S01\n", encoding="utf-8")

    # SL21 (Enter Late) & SL22 (4 consecutive high-tension scenes S02..S05)
    sl_res = story_lint.lint(tmp_path)
    sl_codes = {f["code"] for f in sl_res["findings"]}
    assert "SL21" in sl_codes
    assert "SL22" in sl_codes

    # Script Lock (White) -> Edit S02 only -> RV01 -> Revise (Blue, changed=['S02']) -> RV02 when board older
    (tmp_path / "04_board/index.csv").write_text(
        "cut,scene,t_start,t_end,shot_size,characters_visible,location,props\n"
        "S01-C01,S01,0,4,CU,CHR-01,LOC-01,\n"
        "S02-C01,S02,4,8,WS,CHR-01,LOC-02,\n",
        encoding="utf-8",
    )
    old_t = time.time() - 60
    os.utime(tmp_path / "04_board/index.csv", (old_t, old_t))

    w_doc = srl.lock_script(tmp_path)
    assert w_doc["current_color"] == "White"
    assert srl.check_revisions(tmp_path)["findings"] == []

    # Mutate S02 only
    scr.write_text(scr.read_text(encoding="utf-8").replace("대규모 폭발과 격투가 벌어진다.", "대규모 폭발과 추격전이 벌어진다."), encoding="utf-8")
    c_drift = srl.check_revisions(tmp_path)
    assert any(f["code"] == "RV01" for f in c_drift["findings"])
    assert c_drift["unrecorded_changed_scenes"] == ["S02"]

    b_doc = srl.record_revision(tmp_path, note="Tightened S02 action")
    assert b_doc["current_color"] == "Blue"
    assert b_doc["revisions"][-1]["changed_scenes"] == ["S02"]

    c_stale = srl.check_revisions(tmp_path)
    assert any(f["code"] == "RV02" for f in c_stale["findings"])

    # Surgical rollback impact map resolves script_revision -> only S02-C01 invalidated!
    imp = checkpoint_report.compute_impact_map(tmp_path, "pre", "script_revision")
    assert imp["resolved_targets"] == ["S02"]
    assert imp["invalidate_frame_locks"] == ["S02-C01"]

    # CP-PRE report + stage_bridge surface DES-105 commands and audit
    cp = checkpoint_report.build_pre_report(tmp_path)
    assert "des105_cinematic_audit" in cp
    assert cp["des105_cinematic_audit"]["script_revisions"]["current_color"] == "Blue"
    md = checkpoint_report.render_markdown(cp)
    assert "DES-105 시네마틱 문법" in md

    qa1 = stage_bridge.build_bridge_payload(project=tmp_path, stage="QA1", goal="full", genre="drama")
    p4 = stage_bridge.build_bridge_payload(project=tmp_path, stage="P4", goal="full", genre="drama")
    p6 = stage_bridge.build_bridge_payload(project=tmp_path, stage="P6", goal="full", genre="drama")
    assert any("script_revision_lock.py" in c for c in qa1["mandatory_commands"])
    assert any("cinematography_grammar_lint.py" in c for c in p4["mandatory_commands"])
    assert any("directing_stack_engine.py" in c for c in p6["mandatory_commands"])
