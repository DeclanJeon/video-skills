"""Regression tests for P0-2, P1-3, P1-4, P1-5, and P2-6 improvements."""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
for p in (
    REPO_ROOT / "video-preproduction-skills" / "scripts",
    REPO_ROOT / "video-production-skills",
    REPO_ROOT / "scripts",
):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import acting_planner  # noqa: E402
import image_prompt_compiler as ipc  # noqa: E402
import narrative_arc_engine as nae  # noqa: E402
import production_audio_assets as paa  # noqa: E402
from cp2 import prompt_assemble as pa  # noqa: E402
from cp2 import prompt_compile as pc  # noqa: E402
from production import retry_patch as rp  # noqa: E402


def _png(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (512, 288), (60, 80, 100)).save(path, format="PNG")


def test_p0_2_ad05_wired_and_english_bible_name_and_anchor_en(tmp_path: Path) -> None:
    for d in ("01_story", "02_bible", "04_board"):
        (tmp_path / d).mkdir(parents=True)
    (tmp_path / "01_story/SCR.md").write_text(
        "# SCR\n\n## S01\n- D001: 오늘 회의 시작하죠.\n  meta: 서연 | 보통 | 단호 | 0.2s | ON\n\n"
        '```speech-timing\n[{"ids": ["D001"], "start": 0.0, "end": 3.0, "text": "오늘 회의 시작하죠."}]\n```\n',
        encoding="utf-8",
    )
    (tmp_path / "02_bible/CHR-01.md").write_text(
        "# CHR-01 — 서연 (Seoyeon)\n\n## anchor\n24세 한국 여성, 네이비 블레이저.\n\n"
        "## anchor_en\n24-year-old Korean woman wearing a crisp navy wool blazer and dark hair in a low bun.\n",
        encoding="utf-8",
    )
    (tmp_path / "02_bible/LOC-01.md").write_text(
        "# LOC-01 — 회의실 (Conference Room)\n\n## anchor\n유리벽 회의실.\n\n"
        "## anchor_en\nGlass-walled modern conference room with cool overcast daylight.\n",
        encoding="utf-8",
    )
    (tmp_path / "04_board/index-header.json").write_text(
        json.dumps({"target_model": "seedance-2.6-flash", "aspect": "16:9", "audio_path": "native"}),
        encoding="utf-8",
    )
    with (tmp_path / "04_board/index.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["cut", "t_start", "t_end", "scene", "location", "characters_visible", "shot_size", "camera_motion", "dialogue", "action"])
        w.writeheader()
        w.writerow({"cut": "S01-C01", "t_start": 0, "t_end": 4, "scene": "S01", "location": "LOC-01", "characters_visible": "CHR-01", "shot_size": "MCU", "camera_motion": "slow push-in", "dialogue": "D001", "action": "Seoyeon sets her folder down and looks across the table."})

    # 1. acting_planner uses extracted English display name "Seoyeon" and anchor_en
    plan = acting_planner.plan_scene(tmp_path, model_id="seedance-2.6-flash", host="newtake")
    assert plan["acting_language"] == "en"
    assert plan["clips"][0]["shots"][0]["acting_sub_beats"][0]["speaker"] == "Seoyeon"

    # 2. prompt_assemble prefers Seoyeon + anchor_en and produces pure English compiled prompt with ad05_passed=True
    res = pa.assemble_project_prompts(tmp_path, prompt_language="ko")
    c_txt = Path(res["packets"][0]["compiled_txt"]).read_text(encoding="utf-8")
    assert "Seoyeon speaks in Korean: {오늘 회의 시작하죠.}" in c_txt
    assert "navy wool blazer" in c_txt
    assert "24세 한국 여성" not in c_txt

    # 3. compile_for_model AD05 hard blocker when strict_english_gate=True
    ko_vpr = "[B1]\n9:16 실사 드라마.\n[B2]\n남자가 분노를 억누른다.\n[B3]\n50대 남자.\n[B4]\n오래된 현관.\n[B5]\n남자가 고개를 숙이며 말한다.\n[B6]\n현장음.\n[B7]\nno subtitles\n[B8]\n정지.\n"
    prof = {"id": "generic", "dialect": "generic", "models": ["generic-v1"], "max_prompt_chars": 4000}
    r_strict = pc.compile_for_model(ko_vpr, {"generation_mode": "t2v", "duration_s": 5, "strict_english_gate": True, "shots": []}, model_profile=prof)
    assert r_strict["provider_params"]["ad05_passed"] is False
    assert r_strict["compatibility"]["ok"] is False
    assert any("AD05" in b for b in r_strict["compatibility"]["blockers"])


def test_p1_3_image_prompt_compiler_and_ip01_ip05_linter(tmp_path: Path) -> None:
    for d in ("02_bible", "04_board"):
        (tmp_path / d).mkdir(parents=True)
    (tmp_path / "02_bible/LOOK.md").write_text("# LOOK\n\n## anchor_en\n35mm film grain, moody tungsten practical lighting.\n", encoding="utf-8")
    (tmp_path / "02_bible/CHR-01.md").write_text("# CHR-01 — 마오마오 (Maomao)\n\n## anchor_en\n17-year-old apothecary girl with faint painted freckles and dark green silk robe.\n", encoding="utf-8")
    (tmp_path / "02_bible/LOC-01.md").write_text("# LOC-01 — 약방 (Apothecary)\n\n## anchor_en\nDim timber apothecary room lined with dried herb bundles and ceramic mortar jars.\n", encoding="utf-8")
    (tmp_path / "04_board/index-header.json").write_text(json.dumps({"aspect": "16:9"}), encoding="utf-8")
    with (tmp_path / "04_board/index.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["cut", "t_start", "t_end", "scene", "location", "characters_visible", "shot_size", "start_source", "end_state", "action"])
        w.writeheader()
        w.writerow({"cut": "S01-C01", "t_start": 0, "t_end": 4, "scene": "S01", "location": "LOC-01", "characters_visible": "CHR-01", "shot_size": "MCU", "start_source": "keyframe", "end_state": "Maomao lifts the poison vial to the candlelight", "action": "Maomao examines dried herbs at the wooden bench"})

    built = ipc.build_project_image_prompts(tmp_path, write=True)
    assert built["ok"] is True
    assert built["prompt_language"] == "en"
    assert built["reference_count"] == 2
    assert built["keyframe_count"] == 2  # start_frame + end_frame
    assert Path(built["written_path"]).is_file()

    # IP01-IP05 catch Korean text, internal ID, missing clean-frame guard, missing aspect, and video timeline verbs
    bad_findings = ipc.lint_image_prompt("0-3s: CHR-01 마오마오가 고개를 든다. speaks in Korean:", kind="keyframe", expected_aspect="16:9")
    codes = {f["code"] for f in bad_findings}
    assert {"IP01", "IP02", "IP03", "IP04", "IP05"} <= codes


def test_p1_4_production_audio_assets_auto_binds_compiled_voice_design(tmp_path: Path) -> None:
    (tmp_path / "02_bible/voices").mkdir(parents=True)
    (tmp_path / "06_prompt").mkdir(parents=True)
    voc = {
        "schema": "voice-design/1",
        "voc_id": "VOC-01",
        "character_ref": "CHR-01@v1",
        "language": "ko",
        "demographics": {"apparent_age_range": "17-20", "gender_presentation": "female"},
        "acoustics": {"register": "low_alto", "f0_hz_range": [175, 220], "timbre_tags": ["dry", "crisp"]},
        "delivery": {"baseline_wpm_ko": 230, "baseline_wpm_en": 140, "cadence_en": "dry analytical cadence"},
        "emotion_modulation": {"forbidden_ceiling_en": "never shrill screaming"},
        "provider_seed_assets": {"typecast_actor_id": "tc_actor_001"},
        "audition_lines": {"neutral": "약초의 독성을 확인한다. " * 6, "peak": "이건 독이다. " * 6, "crisis": "지금 당장 멈춰라. " * 6},
        "prohibitions": ["Never imitate any real actor or celebrity."],
    }
    (tmp_path / "02_bible/voices/VOC-01.voice-design.json").write_text(json.dumps(voc, ensure_ascii=False), encoding="utf-8")
    (tmp_path / "06_prompt/narration-plan-v1.json").write_text(
        json.dumps({"segments": [{"dialogue_id": "D001", "cut": "S01-C01", "speaker": "CHR-01", "character_voice_id": "CHR-01", "text": "독은 약이 되기도 한다.", "backend": "typecast"}]}),
        encoding="utf-8",
    )

    manifest = paa.plan_audio_assets(tmp_path)
    assert len(manifest["voice_jobs"]) == 1
    vdp = manifest["voice_jobs"][0].get("voice_design_providers")
    assert isinstance(vdp, dict)
    assert vdp["voc_id"] == "VOC-01"
    assert vdp["typecast"]["seed_actor_id"] == "tc_actor_001"
    assert vdp["typecast"]["synthesis_defaults"]["pitch"] == 0
    assert "dry analytical cadence" in vdp["elevenlabs"]["voice_description"]


def test_p1_5_retry_patch_engine_rules_and_max_retry_cap() -> None:
    base_prompt = "20:9 widescreen close-up, Man speaks in Korean: {십팔 년을 같은 자리에 서 있었어.}"

    # 1. Attempt 1 failure on face_drift + hand_deform -> deterministic English patch, dialogue intact
    p1 = rp.plan_retry_patch("S01-C01", ["face_drift", "hand_deform"], attempt=1, current_prompt=base_prompt)
    assert p1["action"] == "patch_and_retry"
    assert p1["new_submission"] is True
    assert p1["next_attempt"] == 2
    assert p1["prompt_language"] == "en"
    assert "{십팔 년을 같은 자리에 서 있었어.}" in p1["patched_prompt"]
    assert "no face drift" in p1["patched_prompt"]
    assert "no deformed hands" in p1["patched_prompt"]
    assert "identity_face_lock" in p1["changed_variables"]

    # 2. unwanted_bgm on attempt 1 -> next_attempt=2 triggers automatic separate audio fallback
    p_bgm = rp.plan_retry_patch("S01-C02", ["unwanted_bgm"], attempt=1, current_prompt=base_prompt)
    assert p_bgm["action"] == "fallback_separate_audio_and_retry"
    assert p_bgm["patched_params"]["audio_path"] == "separate"

    # 3. Attempt 2 failure (reached max_retry=2) -> hard stop & escalate (anti-gacha)
    p_stop = rp.plan_retry_patch("S01-C01", ["face_drift"], attempt=2, current_prompt=p1["patched_prompt"])
    assert p_stop["action"] == "stop_and_escalate"
    assert p_stop["new_submission"] is False
    assert p_stop["escalation_options"]


def test_p2_6_serial_previously_on_and_next_episode_teaser_handoff(tmp_path: Path) -> None:
    ep_dir = tmp_path / "series_x" / "s1" / "ep02"
    (ep_dir.parent / "00_season_bible").mkdir(parents=True)
    ep_dir.mkdir(parents=True)
    graph = {
        "schema": "series-narrative-graph/1",
        "series_title": "Palace Apothecary",
        "macro_arcs": [{"id": "ARC-01", "title": "Succession Poison Conspiracy"}],
        "foreshadows": [
            {"id": "FS-01", "horizon": "short", "plant_ep": "EP01", "payoff_ep": "EP02", "summary": "White lead cosmetic powder"},
            {"id": "FS-02", "horizon": "long", "plant_ep": "EP01", "clue_beats": ["EP02"], "payoff_ep": "EP06", "summary": "Eunuch royal lineage"},
        ],
        "episodes": [
            {"ep": "EP01", "case_summary": "Infant illness", "ending_hook": {"fallout": "Warning note caught by Eunuch", "next_ep_trigger": "Summoned to jade pavilion"}, "open_questions_at_end": ["Who poisoned the tea?", "Who is the Eunuch?"]},
            {"ep": "EP02", "case_summary": "Toxic face powder", "ending_hook": {"fallout": "Concubine confronted; poison source points to rival faction", "next_ep_trigger": "Midnight banquet poison test"}, "open_questions_at_end": ["Who supplied the powder?", "Why does the Eunuch test her?"]},
            {"ep": "EP03", "case_summary": "Banquet tasting", "ending_hook": {"fallout": "Silver needle tarnishes", "next_ep_trigger": "Lockdown"}, "open_questions_at_end": ["Who bribed the kitchen?"]},
        ],
    }
    (ep_dir.parent / "00_season_bible/series-narrative-graph.json").write_text(json.dumps(graph, ensure_ascii=False), encoding="utf-8")

    handoff = nae.export_post_handoff(ep_dir, write=True)
    assert handoff["ok"] is True
    assert handoff["episode"] == "EP02"
    assert handoff["previously_on"]["source_episode"] == "EP01"
    assert handoff["previously_on"]["foreshadows_paying_off_now"][0]["id"] == "FS-01"
    assert handoff["next_episode_teaser"]["next_episode"] == "EP03"
    assert handoff["next_episode_teaser"]["active_clue_threads"][0]["id"] == "FS-02"
    assert Path(handoff["written_path"]).is_file()
