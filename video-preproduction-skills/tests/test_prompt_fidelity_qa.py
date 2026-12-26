"""Tests for non-OST sound default, mandatory character voice ref binding, and >=95% prompt fidelity QA gate (PQA01-PQA05)."""
from __future__ import annotations

import csv
import hashlib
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

import checkpoint_report  # noqa: E402
import project_pre_to_pro  # noqa: E402
import prompt_fidelity_qa as pqa  # noqa: E402
import voice_design_compiler as vdc  # noqa: E402
from cp2 import prompt_assemble as pa  # noqa: E402


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _png(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (512, 288), (45, 65, 85)).save(path, format="PNG")
    return path


def _build_full_english_project(tmp_path: Path, *, with_voice_wav: bool = True) -> Path:
    root = tmp_path / "pqa_proj"
    for d in ("00_brief", "01_story", "02_bible/refs", "02_bible/voices", "04_board", "06_prompt"):
        (root / d).mkdir(parents=True, exist_ok=True)
    _write(root / "00_brief/index.json", json.dumps({"route": "R-LIVE", "ready": True, "preprod_mode": "frame_driven", "autonomy_mode": "checkpoint_3"}))
    _write(root / "00_brief/GPR.json", json.dumps({"route": "R-LIVE", "axes": {}}))
    brf = _write(root / "00_brief/BRF.md", "# BRF\nBrief.\n")
    bor = _write(root / "00_brief/BOR.md", "# BOR\nBorrow.\n")
    b1 = _write(root / "00_brief/BMK-01.md", "# BMK-01\nRef 1.\n")
    b2 = _write(root / "00_brief/BMK-02.md", "# BMK-02\nRef 2.\n")
    b3 = _write(root / "00_brief/BMK-03.md", "# BMK-03\nRef 3.\n")
    syn = _write(root / "01_story/SYN.md", "# SYN\n\n## Logline\nA quiet confrontation in an overcast conference room.\n")
    plt = _write(root / "01_story/PLT.md", "# PLT\n\n## B01\n- scenes: S01\nConfrontation.\n")
    scr = _write(
        root / "01_story/SCR.md",
        "# SCR\n\n## S01 Conference Room\n"
        "- D001: 오늘 회의 시작하죠.\n"
        "  meta: 서연 | 보통 | 단호 | 0.2s | ON\n\n"
        '```speech-timing\n[{"ids": ["D001"], "start": 0.0, "end": 3.0, "text": "오늘 회의 시작하죠.", "lang": "ko"}]\n```\n',
    )
    qar1 = _write(root / "01_story/QAR-1.md", "# QAR-1\nreviewer_mode: subagent\nVerdict: PASS\n")
    wld = _write(root / "02_bible/WLD.md", "# WLD\nModern Seoul office.\n")
    chr1 = _write(
        root / "02_bible/CHR-01.md",
        "# CHR-01 — 서연 (Seoyeon)\n\n## anchor_en\n24-year-old Korean woman wearing a crisp navy wool blazer and dark hair in a low bun.\n",
    )
    loc1 = _write(
        root / "02_bible/LOC-01.md",
        "# LOC-01 — 회의실 (Conference Room)\n\n## anchor_en\nGlass-walled modern conference room with cool overcast daylight.\n",
    )
    snd1 = _write(root / "02_bible/SND.md", "# SND\n\n## ambience\nQuiet HVAC room tone and soft paper rustle.\n")
    _png(root / "02_bible/refs/CHR-01.png")
    _png(root / "02_bible/refs/LOC-01.png")
    if with_voice_wav:
        (root / "02_bible/voices/REF-CHR-01-voice.wav").write_bytes(b"RIFF\x24\x00\x00\x00WAVEfmt ")
        _write(
            root / "02_bible/voices/VOC-01.voice-design.json",
            json.dumps({
                "schema": "voice-design/1",
                "voc_id": "VOC-01",
                "character_ref": "CHR-01@v1",
                "language": "ko",
                "demographics": {"apparent_age_range": "22-26", "gender_presentation": "female"},
                "acoustics": {"register": "mid_alto", "f0_hz_range": [180, 230], "timbre_tags": ["clear", "composed"]},
                "delivery": {"baseline_wpm_ko": 230, "baseline_wpm_en": 145, "cadence_en": "measured executive cadence"},
                "emotion_modulation": {"forbidden_ceiling_en": "never shrill shouting"},
                "audition_lines": {
                    "neutral": "오늘 회의 자료부터 확인하겠습니다. " * 4,
                    "peak": "이 숫자는 설명이 필요합니다. " * 4,
                    "crisis": "지금 당장 보고서를 멈추세요. " * 4,
                },
                "prohibitions": ["Never imitate any real actor or celebrity."],
            }, ensure_ascii=False, indent=2),
        )

    _write(
        root / "02_bible/bible-inventory.json",
        json.dumps({
            "screenplay": "SCR@v1",
            "entries": [
                {"entity": "서연", "kind": "CHR", "ref": "CHR-01@v1"},
                {"entity": "회의실", "kind": "LOC", "ref": "LOC-01@v1"},
            ],
        }, ensure_ascii=False),
    )
    _write(
        root / "04_board/index-header.json",
        json.dumps({
            "BRF": "BRF@v1", "BOR": "BOR@v1", "SYN": "SYN@v1", "PLT": "PLT@v1", "SCR": "SCR@v1",
            "WLD": "WLD@v1", "SND": "SND@v1", "BMK": ["BMK-01@v1", "BMK-02@v1", "BMK-03@v1"], "QAR": ["QAR-1@v1"],
            "target_model": "seedance-2.6-flash", "runtime_s": 5, "aspect": "16:9", "fps": 24, "lang": "ko", "audio_path": "native",
            "preprod_mode": "frame_driven",
        }),
    )
    with (root / "04_board/index.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["cut", "scene", "beats", "location", "characters_visible", "props", "shot_size", "camera_motion", "dialogue", "dialogue_text", "emotion_tag", "action", "panel_scale", "start_source", "end_state"])
        w.writeheader()
        w.writerow({
            "cut": "S01-C01", "scene": "SCR@v1#S01", "beats": "PLT@v1#B01",
            "location": "LOC-01@v1", "characters_visible": "CHR-01@v1", "props": "none", "shot_size": "MCU", "camera_motion": "slow push-in",
            "dialogue": "D001", "dialogue_text": json.dumps({"D001": "오늘 회의 시작하죠."}, ensure_ascii=False),
            "emotion_tag": "긴장", "action": "Seoyeon sets her folder down on the glass table, jaw tight, and stares forward.",
            "panel_scale": "MCU", "start_source": "ref_frame", "end_state": "Seoyeon holds a steady gaze across the table",
        })

    artifacts = {
        aid: [{"version": 1, "status": "current", "path": p.relative_to(root).as_posix(), "sha256": _sha(p), "consumes": []}]
        for aid, p in (
            ("BRF", brf), ("BOR", bor), ("BMK-01", b1), ("BMK-02", b2), ("BMK-03", b3),
            ("SYN", syn), ("PLT", plt), ("SCR", scr), ("QAR-1", qar1),
            ("WLD", wld), ("CHR-01", chr1), ("LOC-01", loc1), ("SND", snd1),
        )
    }
    _write(root / "ledger.json", json.dumps({"schema_version": 1, "artifacts": artifacts}, indent=2))
    return root


def test_non_ost_sound_default_and_auto_voice_ref_discovery_and_binding(tmp_path: Path) -> None:
    root = _build_full_english_project(tmp_path, with_voice_wav=True)
    disc = vdc.discover_character_voice_assets(root)
    assert "CHR-01" in disc and disc["CHR-01"]["kind"] == "voice_sample"

    assembled = pa.assemble_project_prompts(root, prompt_language="ko")
    assert assembled["ok"] is True
    side = json.loads(Path(assembled["packets"][0]["map_path"]).read_text(encoding="utf-8"))
    compiled_txt = Path(assembled["packets"][0]["compiled_txt"]).read_text(encoding="utf-8")

    # 1. Character voice reference asset auto-discovered and bound
    assert "CHR-01" in side["voice_references"]
    assert side["voice_references"]["CHR-01"]["ref"] == "REF-CHR-01-voice@v1"
    assert "@audio1" in compiled_txt.lower() or "audio 1" in compiled_txt.lower()

    # 2. Non-OST sound default included + explicit OST/BGM exclusion
    assert "no ost" in compiled_txt.lower() and "no bgm" in compiled_txt.lower()
    assert "room tone" in compiled_txt.lower() or "breathing" in compiled_txt.lower() or "<" in compiled_txt
    assert "Seoyeon" in compiled_txt and "{오늘 회의 시작하죠.}" in compiled_txt


def test_mandatory_95_percent_qa_gate_blocks_production_until_passed_and_qa_loop_fixes(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("CP2_STAGE_LOCK", "on")
    root = _build_full_english_project(tmp_path, with_voice_wav=True)
    pa.assemble_project_prompts(root, prompt_language="ko")

    # 1. Before QA runs -> project_pre_to_pro HARD BLOCKS with PQA01
    rc_before, res_before = project_pre_to_pro.project_pre_to_pro(root, force=True)
    assert rc_before == 2
    assert any(b["code"] == "PQA01" for b in res_before["blockers"])

    # CP-PRE checkpoint card is also BLOCKED before prompt QA
    cp_before = checkpoint_report.generate_report(root, "pre")
    assert cp_before["ready_for_user_review"] is False
    assert any("PQA01" in b for b in cp_before["blockers"])

    # 2. Deliberately degrade the prompt (strip voice ref + strip OST/BGM exclusion + strip sound) -> fails <95% with PQA04 & PQA05
    p_path = sorted((root / "06_prompt").glob("VPR-*.compiled.txt"))[0]
    m_path = root / "06_prompt/VPR-01.map.json"
    side = json.loads(m_path.read_text(encoding="utf-8"))
    side["voice_references"] = {}
    m_path.write_text(json.dumps(side, ensure_ascii=False, indent=2), encoding="utf-8")
    p_path.write_text(
        '16:9 medium close-up, slow push-in. Seoyeon sets her folder down.\nSeoyeon speaks in Korean: {오늘 회의 시작하죠.}\n',
        encoding="utf-8",
    )

    ev_bad = pqa.evaluate_project(root, min_score=95.0, write=True)
    assert ev_bad["all_passed"] is False
    assert ev_bad["min_fidelity_score"] < 95.0
    blk_codes = {b["code"] for b in ev_bad["packets"][0]["hard_blockers"]}
    assert {"PQA04", "PQA05"} <= blk_codes

    # Production STILL hard-blocked while fidelity < 95%
    rc_low, res_low = project_pre_to_pro.project_pre_to_pro(root, force=True)
    assert rc_low == 2
    assert any(b["code"] in ("PQA03", "PQA04", "PQA05") for b in res_low["blockers"])

    # 3. Run mandatory qa-loop -> deterministically repairs & re-scores until >= 95.0% PASS
    loop_res = pqa.refine_project_until_pass(root, min_score=95.0, max_rounds=3)
    assert loop_res["all_passed"] is True, loop_res
    assert loop_res["min_fidelity_score"] >= 95.0
    assert loop_res["qa_round"] >= 2

    # 4. After >=95% QA pass -> project_pre_to_pro and CP-PRE both PASS!
    rc_ok, res_ok = project_pre_to_pro.project_pre_to_pro(root, force=True)
    assert rc_ok == 0, res_ok
    cp_ok = checkpoint_report.generate_report(root, "pre")
    assert cp_ok["ready_for_user_review"] is True, cp_ok["blockers"]
    assert cp_ok["prompt_fidelity_qa"]["min_fidelity_score"] >= 95.0

    # 5. Modifying prompt AFTER QA invalidates SHA and blocks production again (PQA02)
    p_path.write_text(p_path.read_text(encoding="utf-8") + "\nExtra unreviewed edit.\n", encoding="utf-8")
    gate_stale = pqa.verify_gate(root, min_score=95.0)
    assert gate_stale["ok"] is False
    assert any(b["code"] == "PQA02" for b in gate_stale["blockers"])
    rc_stale, _ = project_pre_to_pro.project_pre_to_pro(root, force=True)
    assert rc_stale == 2
