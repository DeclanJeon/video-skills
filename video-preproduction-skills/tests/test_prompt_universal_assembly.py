"""Comprehensive regression tests for universal preproduction-to-model prompt assembly (DES-47)."""
from __future__ import annotations

import csv
import datetime
import json
import sys
from pathlib import Path

import yaml

PRE = Path(__file__).resolve().parents[1]
ROOT = PRE.parent
for p in (PRE / "scripts", ROOT / "scripts", ROOT / "qa"):
    sp = str(p)
    if sp not in sys.path:
        sys.path.insert(0, sp)

import direction_compile as dc  # noqa: E402
import model_prompt_adapter as mpa  # noqa: E402
import prompt_lint  # noqa: E402
from cp2 import prompt_assemble as pa  # noqa: E402
from cp2 import prompt_dialects as pd  # noqa: E402
from cp2 import prompt_restructure as rs  # noqa: E402
from cp2.prompt_compile import compile_for_model, resolve_prompt_limit  # noqa: E402


def _load_profile(name: str) -> dict:
    return yaml.safe_load((ROOT / "references" / "prompt-profiles" / f"{name}.yaml").read_text(encoding="utf-8"))


def test_seedance_26_braced_dialogue_sfx_and_tail_controls():
    prof = _load_profile("bytedance_seedance")
    vpr = (
        "[B1]\n9:16 실사 시네마틱 숏드라마, 비 오는 밤 편의점 앞.\n\n"
        "[B2]\n삼색이의 지친 밤을 담는다.\n\n"
        "[B3]\n삼색이: 작은 삼색 고양이, 귀와 꼬리가 긴 체형.\n\n"
        "[B4]\n편의점 앞 젖은 아스팔트.\n\n"
        "[B5]\nShot 1\nAxis: 삼색이 화면 왼쪽.\nLight: 네온 반사광.\nBeat 1\n"
        "Action: 삼색이가 젖은 골목을 바라보며 느리게 앉는다.\n"
        "Props: 손에 든 것 없음.\n"
        '삼색이: "오늘도 힘들었다."\n\n'
        "[B6]\n빗소리와 문이 열리는 종소리. 배경음악 없음.\n\n"
        "[B7]\nno slow motion\n\n"
        "[B8]\n고양이의 고개가 살짝 숙여지며 끝난다.\n"
    )
    side = {
        "gen": "GEN-01",
        "duration_s": 18.0,
        "aspect": "9:16",
        "audio_path": "native",
        "prompt_language": "ko",
        "dialogue_language": "ko",
        "labels": {"CHR-01": "삼색이"},
        "shots": [{
            "cut": "S01-C01", "t": [0.0, 18.0],
            "characters_visible": ["CHR-01"],
            "segments": [{"t": [0.0, 18.0], "dialogue": ["D001"], "speaker": "CHR-01", "onscreen": True}],
        }],
        "references": [{
            "ref": "REF-CHR-01-sheet", "label": "삼색이", "role": "identity_ref",
            "attach": "character_sheet", "imports": ["identity", "face"], "excludes": ["background"],
        }],
        "voice_references": {"CHR-01": {"kind": "voice_sample", "ref": "REF-VOICE-01@v1"}},
    }
    refplan = {
        "mode": "r2v",
        "elements": [
            {"element": "삼색이", "delivery": "reference", "asset": "REF-CHR-01-sheet@v1", "slot_index": 1,
             "role": "identity_ref", "attach": "character_sheet", "imports": ["identity", "face"], "excludes": ["background"]},
            {"element": "삼색이 보이스", "delivery": "reference", "asset": "REF-VOICE-01@v1", "slot_index": 1,
             "role": "voice_sample", "imports": ["audio_voice"], "excludes": ["text"]},
        ],
    }
    res = compile_for_model(vpr, side, model_profile=prof, refplan=refplan, target_model="star-video2.6-flash")
    out = res["compiled_prompt"]
    assert "speaks in Korean: {오늘도 힘들었다.}" in out
    assert "<빗소리와 문이 열리는 종소리>" in out
    assert "no subtitles, no BGM" in out
    assert "character sheet grid" in out
    assert res["provider_params"]["prompt_language"] == "en"
    assert res["provider_params"]["resolution"] == "720p"
    assert res["compatibility"]["ok"] is True
    assert not any("duration_s" in w for w in res["compatibility"]["warnings"])


def test_seedance_26_silent_strips_b6_and_emits_no_audio():
    prof = _load_profile("bytedance_seedance")
    vpr = (
        "[B1]\n9:16 silent visual insert.\n\n[B2]\nPure mood.\n\n[B3]\nNo cast.\n\n[B4]\nEmpty alley.\n\n"
        "[B5]\nShot 1\nAxis: left.\nLight: neon.\nBeat 1\nAction: Raindrops ripple in a puddle.\nProps: None.\n\n"
        "[B6]\nHeavy rain sound and footsteps.\n\n[B7]\nno flicker\n\n[B8]\nHold on ripples.\n"
    )
    side = {
        "gen": "GEN-01", "duration_s": 5.0, "aspect": "9:16", "audio_path": "silent",
        "shots": [{"cut": "S01-C01", "t": [0.0, 5.0], "cut_audio_path": "silent"}],
        "references": [],
    }
    res = compile_for_model(vpr, side, model_profile=prof, target_model="seedance-2.6-flash")
    out = res["compiled_prompt"]
    assert "Heavy rain sound" not in out
    assert "<" not in out
    assert "no subtitles, no audio" in out


def test_korean_particle_binding_and_empty_excludes_and_media_tokens():
    side = {
        "prompt_language": "ko",
        "reference_token_style": "spaced",
        "references": [
            {"ref": "CHR-01", "label": "한서윤", "role": "identity_ref", "imports": ["face"], "excludes": []},
            {"ref": "AUD-01", "label": "서윤음성", "role": "voice_sample", "imports": ["audio_voice"], "excludes": ["text"]},
        ],
    }
    bound = pd.bind_inline_references("한서윤이 천천히 고개를 들어 창밖을 바라본다.", side, dialect="seedance")
    assert "한서윤 (@Image 1)이" in bound

    lines_sd = pd.render_slot_mappings(side, dialect="seedance", lang="ko")
    assert "는 가져오지 마라" not in lines_sd[0]
    assert "@Audio 1" in lines_sd[1]

    lines_veo = pd.render_slot_mappings(side, dialect="flow_r2v", lang="en")
    assert "[Audio 1]" in lines_veo[1]

    lines_kling = pd.render_slot_mappings(side, dialect="kling", lang="en")
    assert "<<<audio_1>>>" in lines_kling[1]

    lines_gen = pd.render_slot_mappings({"prompt_language": "en", "references": [side["references"][1]]}, dialect="generic")
    assert lines_gen == []


def test_korean_b3_pruning_bible_meta_and_nonhuman_scale_retention():
    b3 = (
        "한서윤: 스물네 살 여성, 네이비 블레이저 착용.\n"
        "LOCKED: 얼굴 구조.\nFREE: 표정.\n"
        "삼색이: 작은 삼색 고양이, 흰 바탕에 갈색 털 무늬, 긴 꼬리, 상대적으로 작은 크기.\n"
        "공통 규칙: 모든 인물은 같은 얼굴과 의상을 유지한다."
    )
    pruned, dropped = rs.prune_cast(b3, {"CHR-01": "한서윤", "CHR-02": "삼색이"}, {"CHR-02"})
    assert "한서윤" not in pruned and "CHR-01" in dropped
    assert "삼색이" in pruned
    assert "LOCKED:" not in pruned and "FREE:" not in pruned
    assert "공통 규칙:" in pruned

    ess = rs.cast_essentials("Miso: cat mascot, calico fur pattern, curved tail, smaller than adult human.", {"CHR-02": "Miso"})
    assert "fur pattern" in ess and "tail" in ess and "smaller" in ess


def test_bilingual_direction_compile_and_sonic_clauses_consumption(tmp_path, monkeypatch):
    monkeypatch.delenv("CP2_DIRECTION", raising=False)
    monkeypatch.delenv("CP2_SONIC_DRAMATURGY", raising=False)
    (tmp_path / "04_board").mkdir()
    with (tmp_path / "04_board/index.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["cut", "t_start", "t_end", "dialogue", "emotion_id", "scene"])
        w.writeheader()
        w.writerow({"cut": "S01-C01", "t_start": 0, "t_end": 4, "dialogue": "D001", "emotion_id": "EMO-09", "scene": "S01"})
    pk = dc.compile_project(tmp_path)
    en = dc.render_for_cuts(pk, ["S01-C01"], budget_chars=4000, language="en")
    assert "acting:" in en["text"]
    assert "lighting:" in en["text"]
    assert "background extras:" in en["text"]
    assert "표정:" not in en["text"] and en["skipped"]

    # sonic_audio_clauses flow into B6 in compile_for_model
    vpr = (
        "[B1]\n9:16 drama.\n\n[B2]\nIntent.\n\n[B3]\nHero.\n\n[B4]\nHallway.\n\n"
        "[B5]\nShot 1 (0-4s): Action: Hero stops beside the door.\n\n"
        "[B6]\nSoft room tone.\n\n[B7]\nno subtitles, no watermark\n\n[B8]\nEnd on Hero.\n"
    )
    side = {
        "gen": "GEN-01", "duration_s": 4.0, "aspect": "9:16", "audio_path": "native",
        "shots": [{"cut": "S01-C01", "t": [0.0, 4.0]}],
        "sonic_audio_clauses": [{"cut": "S01-C01", "clause": "two crisp cane taps on marble", "negative_constraints": ["no echo"]}],
    }
    res = compile_for_model(vpr, side, model_profile=_load_profile("kling"), target_model="kling-3.0")
    assert "two crisp cane taps on marble" in res["compiled_prompt"]
    assert "no echo" in res["negative_prompt"]


def test_cjk_token_limit_wan_neg_cap_runway_mute_and_sora_deprecation():
    veo = _load_profile("google_veo")
    today = datetime.date(2026, 12, 20)
    lim_en = resolve_prompt_limit(veo, None, today, target_model="veo-3.1", sample_text="A quiet hallway at night.")
    lim_ko = resolve_prompt_limit(veo, None, today, target_model="veo-3.1", sample_text="조용한 밤 복도에 네온 불빛이 비친다.")
    assert lim_ko["chars"] < lim_en["chars"]
    assert lim_ko["chars"] == int(1024 * 1.6)

    # Wan API negative prompt capped at 500 chars
    wan_vpr = (
        "[B1]\n9:16 shot.\n\n[B2]\nIntent.\n\n[B3]\nHero.\n\n[B4]\nRoom.\n\n"
        "[B5]\nShot 1 (0-5s): Action: Hero speaks.\n\n"
        "[B6]\nRoom tone.\n\n[B7]\n" + ", ".join(f"no artifact {i}" for i in range(80)) + "\n\n[B8]\nEnd.\n"
    )
    wan_res = compile_for_model(
        wan_vpr,
        {"gen": "GEN-01", "duration_s": 5.0, "aspect": "9:16", "audio_path": "native", "dialogue_language": "ko",
         "shots": [{"cut": "S01-C01", "t": [0.0, 5.0]}]},
        model_profile=_load_profile("alibaba_wan"), target_model="wan-3.0",
    )
    assert len(wan_res["negative_prompt"]) <= 500
    assert "Natural Korean speech" in wan_res["compiled_prompt"]

    # Runway strips buzzwords and mutes quoted dialogue
    rw_vpr = (
        "[B1]\nUltra-photorealistic 4K 8K shot.\n\n[B2]\nIntent.\n\n[B3]\nHero.\n\n[B4]\nRoom.\n\n"
        '[B5]\nShot 1\nAction: Hero pauses.\nHero: "Do not leave."\n\n'
        "[B6]\nRoom.\n\n[B7]\nno text\n\n[B8]\nEnd.\n"
    )
    rw_res = compile_for_model(
        rw_vpr,
        {"gen": "GEN-01", "duration_s": 5.0, "aspect": "16:9", "audio_path": "native", "generation_mode": "t2v",
         "labels": {"CHR-01": "Hero"},
         "shots": [{"cut": "S01-C01", "t": [0.0, 5.0], "segments": [{"t": [0.0, 5.0], "dialogue": ["D001"], "speaker": "CHR-01", "onscreen": True}]}]},
        model_profile=_load_profile("runway"), target_model="runway-gen4.5",
    )
    assert "Do not leave." not in rw_res["compiled_prompt"]
    assert "photorealistic" not in rw_res["compiled_prompt"].lower()
    assert "4k" not in rw_res["compiled_prompt"].lower()

    # Sora is penalized in compare_models
    score_sora, _, s_warns = mpa._score_model_for_packets("sora-2-pro", _load_profile("openai_sora"), [], None)
    score_sd, _, _ = mpa._score_model_for_packets("seedance-2.6-flash", _load_profile("bytedance_seedance"), [], None)
    assert score_sora < score_sd
    assert any("deprecated" in w for w in s_warns)


def test_prompt_assemble_e2e_and_vpc_lints(tmp_path):
    (tmp_path / "01_story").mkdir(parents=True)
    (tmp_path / "02_bible").mkdir(parents=True)
    (tmp_path / "04_board").mkdir(parents=True)
    (tmp_path / "01_story/SCR.md").write_text('D001: 서윤: 오늘 회의 시작하죠.\n', encoding="utf-8")
    (tmp_path / "02_bible/CHR-01.md").write_text(
        "# CHR-01 — 서윤\n\n## anchor\n스물네 살 여성, 네이비 블레이저.\nLOCKED: 얼굴.\nFREE: 표정.\n", encoding="utf-8"
    )
    (tmp_path / "02_bible/LOC-01.md").write_text("# LOC-01\n\n## anchor\n유리벽 회의실.\n", encoding="utf-8")
    (tmp_path / "04_board/index-header.json").write_text(json.dumps({"target_model": "seedance-2.6-flash", "aspect": "9:16", "audio_path": "native"}), encoding="utf-8")
    with (tmp_path / "04_board/index.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["cut", "t_start", "t_end", "scene", "location", "characters_visible", "shot_size", "camera_motion", "dialogue", "props", "action"])
        w.writeheader()
        w.writerow({"cut": "S01-C01", "t_start": 0, "t_end": 5, "scene": "S01", "location": "LOC-01", "characters_visible": "CHR-01", "shot_size": "MCU", "camera_motion": "slow push in", "dialogue": "D001", "props": "right hand holds a pen", "action": "서윤이 정면을 응시하며 말한다."})
        w.writerow({"cut": "S01-C02", "t_start": 5, "t_end": 10, "scene": "S01", "location": "LOC-01", "characters_visible": "CHR-01", "shot_size": "CU", "camera_motion": "static", "dialogue": "", "props": "", "action": "서윤이 조용히 숨을 고른다."})

    res = pa.assemble_project_prompts(tmp_path, prompt_language="ko")
    assert res["ok"] is True and res["gen_count"] == 1
    assert res["prompt_language"] == "en"
    c_txt = Path(res["packets"][0]["compiled_txt"]).read_text(encoding="utf-8")
    assert "LOCKED:" not in c_txt
    assert "speaks in Korean: {오늘 회의 시작하죠.}" in c_txt
    assert "no subtitles" in c_txt.lower() and "no bgm" in c_txt.lower()

    # VPC01, VPC02, VPC03 lint checks
    vpr_lint = (
        "[B1]\n9:16.\n\n[B2]\nIntent.\n\n[B3]\nNo cast.\n\n[B4]\nRoom.\n\n"
        "[B5]\nShot 1\nAction: push in while doing a fast orbit around the table <glass shatter>\n"
        "Shot 2\nAction: hold.\nShot 3\nAction: blink.\n\n"
        "[B6]\nSILENT.\n\n[B7]\nno subtitles, no audio\n\n[B8]\nEnd.\n"
    )
    side_lint = {
        "gen": "GEN-01", "duration_s": 4.0, "aspect": "9:16", "audio_path": "silent",
        "block_markers": {f"B{i}": f"[B{i}]" for i in range(1, 9)},
        "shots": [
            {"cut": "S01-C01", "t": [0.0, 2.5], "cut_audio_path": "silent"},
            {"cut": "S01-C02", "t": [2.5, 3.2], "cut_audio_path": "silent"},
            {"cut": "S01-C03", "t": [3.2, 4.0], "cut_audio_path": "silent"},
        ],
    }
    findings = prompt_lint.lint("video", vpr_lint, side_lint, tmp_path)
    codes = {f["code"] for f in findings}
    assert {"VPC01", "VPC02", "VPC03"} <= codes


def test_real_project_harvester_scr_conti_wrd_ledger_refplan(tmp_path):
    (tmp_path / "01_story").mkdir(parents=True)
    (tmp_path / "02_bible").mkdir(parents=True)
    (tmp_path / "03_conti").mkdir(parents=True)
    (tmp_path / "04_board").mkdir(parents=True)
    (tmp_path / "05_sheet/REF").mkdir(parents=True)
    (tmp_path / "05_sheet/REF/REF-CHR-01-front.png").write_bytes(b"PNG1")
    (tmp_path / "05_sheet/REF/REF-LOC-01.png").write_bytes(b"PNG2")
    (tmp_path / "ledger.json").write_text(json.dumps({
        "artifacts": {
            "REF-CHR-01-front": [{"version": 1, "status": "current", "path": "05_sheet/REF/REF-CHR-01-front.png"}],
            "REF-LOC-01": [{"version": 1, "status": "current", "path": "05_sheet/REF/REF-LOC-01.png"}],
        }
    }), encoding="utf-8")
    (tmp_path / "01_story/SCR.md").write_text(
        "[컷 1 | 0.0~3.0s | OTS-MCU]\n종이 한 장이 책상 위로 미끄러지듯 떨어진다.\n\n"
        "- D001: 오늘까지만 나와.\n"
        "전달 메타: CHR-01 / 빠름·단호 / \"오늘\" / 0.2s / 온\n",
        encoding="utf-8",
    )
    (tmp_path / "02_bible/CHR-01.md").write_text(
        "# CHR-01 — 김서연 (주인공)\n\n## anchor\nKorean woman 30-33, slender oval face.\n", encoding="utf-8"
    )
    (tmp_path / "02_bible/WRD-01a.md").write_text(
        "# WRD-01a\n\n## prompt\nFaded cool-gray wool cardigan.\n\n- **인물 핀**: `CHR-01`\n", encoding="utf-8"
    )
    (tmp_path / "02_bible/WRD-01b.md").write_text(
        "# WRD-01b\n\n## prompt\nTailored deep-navy blazer.\n\n- **인물 핀**: `CHR-01`\n", encoding="utf-8"
    )
    (tmp_path / "02_bible/LOC-01.md").write_text("# LOC-01\n\n## anchor\nModern Seoul office.\n", encoding="utf-8")
    (tmp_path / "03_conti/CAM-01.md").write_text("# CAM-01\n\n- 카메라 셋업: OTS-MCU / 50mm / handheld subtle drift\n", encoding="utf-8")
    (tmp_path / "04_board/index-header.json").write_text(json.dumps({"target_model": "omni-1.2-flash", "aspect": "9:16", "audio_path": "native"}), encoding="utf-8")
    with (tmp_path / "04_board/index.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["cut", "t_start", "t_end", "scene", "location", "characters_visible", "wardrobe", "camera", "panel_scale", "dialogue", "dialogue_text", "speakers_onscreen", "end_state"])
        w.writeheader()
        w.writerow({
            "cut": "S01-C01", "t_start": 0.0, "t_end": 5.0, "scene": "S01",
            "location": "LOC-01@v1", "characters_visible": "CHR-01@v1", "wardrobe": "WRD-01a@v1",
            "camera": "CAM-01@v1", "panel_scale": "OTS", "dialogue": "D001",
            "dialogue_text": '{"D001": "오늘까지만 나와."}', "speakers_onscreen": "CHR-01@v1",
            "end_state": '{"position": "frame_center", "hands": "resting"}',
        })

    res = pa.assemble_project_prompts(tmp_path, target_model="omni-1.2-flash", prompt_language="en")
    assert res["ok"] is True and res["gen_count"] == 1
    pkt = res["packets"][0]
    rp = json.loads(Path(pkt["refplan_path"]).read_text(encoding="utf-8"))
    assert len(rp["uploads"]) == 2
    assert rp["uploads"][0]["path"] == "05_sheet/REF/REF-CHR-01-front.png"
    assert rp["uploads"][1]["path"] == "05_sheet/REF/REF-LOC-01.png"

    compiled = Path(pkt["compiled_txt"]).read_text(encoding="utf-8")
    assert "cool-gray wool cardigan" in compiled
    assert "deep-navy blazer" not in compiled
    assert "미끄러지듯 떨어진다" in compiled
    assert "오늘까지만 나와." in compiled
    assert "[Image 1]" in compiled and "[Image 2]" in compiled
    assert "handheld subtle drift" in compiled
