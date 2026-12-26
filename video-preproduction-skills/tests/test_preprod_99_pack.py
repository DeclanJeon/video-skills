"""Tests for the 4 Studio Preproduction 99% Pack modules:
1. Per-Scene Unified Script Breakdown Sheet (`scene_breakdown_sheet.py`)
2. AI Video Production Schedule (`production_schedule.py`)
3. One-Click Treatment & Moodboard/Lookbook Packager (`preprod_lookbook_packager.py`)
4. Table Read Audio Preview WAV & 1-2 Cut Camera/Look Pilot Lock (`table_read_preview.py`, PT01-PT03)
+ Integration with `checkpoint_report.py` (CP-PRE) and `stage_bridge.py`.
"""
from __future__ import annotations

import base64
import csv
import json
import sys
import wave
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PRE_SCRIPTS = REPO_ROOT / "video-preproduction-skills" / "scripts"
ROOT_SCRIPTS = REPO_ROOT / "scripts"
for _p in (str(PRE_SCRIPTS), str(ROOT_SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import checkpoint_report  # noqa: E402
import preprod_lookbook_packager as lookbook  # noqa: E402
import production_schedule  # noqa: E402
import scene_breakdown_sheet as sbs  # noqa: E402
import stage_bridge  # noqa: E402
import table_read_preview as trp  # noqa: E402

# Minimal valid 1x1 PNG bytes
_TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+ip1sAAAAASUVORK5CYII="
)


def _seed_studio_project(tmp_path: Path) -> Path:
    root = tmp_path / "palace_apothecary_ep01"
    for rel in (
        "00_brief",
        "01_story",
        "02_bible/refs",
        "02_bible/voices",
        "04_board",
        "05_sheet/panels",
        "06_prompt",
        "07_takes",
    ):
        (root / rel).mkdir(parents=True, exist_ok=True)

    (root / "00_brief/direction-brief.json").write_text(
        json.dumps(
            {
                "project_id": "palace_apothecary_ep01",
                "preprod_mode": "standard",
                "autonomy_mode": "checkpoint_3",
                "axes": {
                    "purpose_platform": {"value": "YouTube 16:9 historical mystery drama", "source": "explicit"},
                    "story_message": {"value": "An apothecary girl uncovers a palace poison conspiracy", "source": "explicit"},
                },
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    (root / "01_story/SYN.md").write_text(
        "# Synopsis\n\n## Logline\nA kidnapped apothecary girl uses forensic toxicology to uncover why royal infants are dying in the rear palace.\n\n"
        "She leaves an anonymous warning note, is caught by a mysterious eunuch official, and becomes his investigator.\n",
        encoding="utf-8",
    )
    (root / "01_story/PLT.md").write_text(
        "# Plot\n\n- Beat 1: Kidnapped into the inner court.\n- Beat 2: Discovers toxic face powder.\n- Beat 3: Caught writing a warning letter.\n",
        encoding="utf-8",
    )
    (root / "01_story/SCR.md").write_text(
        "# Screenplay — EP01\n\n"
        "## S01 EXT. PALACE COURTYARD - NIGHT\n"
        "LOC-01. 궁녀들과 병사들이 횃불을 들고 가마를 호위한다. 주근깨 분장을 한 CHR-01이 몰래 PRP-01 약병을 소매에 숨긴다. 고양이 한 마리가 담장을 넘는다.\n"
        "소품: 은비녀, 약초 주머니\n"
        "VFX-01 옅은 흰 연기(smoke)가 향로에서 피어오른다. SFX-01 빗소리.\n\n"
        "### D001\n"
        "meta: CHR-01 | low whisper | cautious\n"
        "\"이 향은 독이 섞여 있어.\"\n\n"
        "### D002\n"
        "meta: CHR-02 | calm baritone | amused\n"
        "\"그걸 어떻게 알았지?\"\n\n"
        "## S02 INT. HERB PAVILION - DAWN\n"
        "LOC-02. CHR-01이 눈물을 닦으며 WRD-01 시녀복 차림으로 서신을 접는다. AMB-01 새소리.\n\n"
        "### D003\n"
        "meta: CHR-01 | steady | determined\n"
        "\"아이를 살리려면 지금 알려야 해.\"\n",
        encoding="utf-8",
    )

    (root / "02_bible/LOOK.md").write_text(
        "# LOOK\n\n## anchor_en\nCinematic 35mm palace drama, warm candlelight amber and muted jade shadows, soft film grain.\n",
        encoding="utf-8",
    )
    (root / "02_bible/SND.md").write_text(
        "# SND\n\n## ambience\nNight courtyard insects, distant wooden clappers, rustling silk, zero background music.\n",
        encoding="utf-8",
    )
    (root / "02_bible/CHR-01.md").write_text(
        "# CHR-01 — 묘화 (Myohwa)\n\n"
        "## anchor_en\n"
        "18-year-old East Asian young woman with painted freckles across nose bridge, sharp observant eyes, dark braided hair, plain celadon maid hanbok.\n\n"
        "## persona-architecture\n"
        "```yaml\n"
        "state_variants:\n"
        "  - name: freckle_disguise_maid\n"
        "    trigger: daily rear-palace service\n"
        "  - name: banquet_bare_face\n"
        "    trigger: royal inspection\n"
        "```\n",
        encoding="utf-8",
    )
    (root / "02_bible/CHR-02.md").write_text(
        "# CHR-02 — 진수 (Jinsu)\n\n"
        "## anchor_en\n"
        "24-year-old regal East Asian man in dark navy silk court robe, composed posture, subtle knowing gaze.\n",
        encoding="utf-8",
    )
    (root / "02_bible/LOC-01.md").write_text("# LOC-01 — 후궁 회랑 (Inner Palace Courtyard)\n", encoding="utf-8")
    (root / "02_bible/LOC-02.md").write_text("# LOC-02 — 약초각 (Herb Pavilion)\n", encoding="utf-8")
    (root / "02_bible/PRP-01.md").write_text("# PRP-01 — 청자 약병 (Celadon Poison Vial)\n", encoding="utf-8")
    (root / "02_bible/WRD-01.md").write_text("# WRD-01 — 청옥 시녀복 (Celadon Maid Robe)\n", encoding="utf-8")

    # Voice designs for CHR-01 (female mezzo ~215 Hz) and CHR-02 (male baritone ~120 Hz)
    (root / "02_bible/voices/VOC-01.voice-design.json").write_text(
        json.dumps(
            {
                "format": "voice-design/1",
                "voice_id": "VOC-01",
                "chr_id": "CHR-01",
                "language": "ko",
                "gender_presentation": "female",
                "age_range": "18-22",
                "vocal_register": "alto",
                "f0_hz_range": [195, 235],
                "timbre_tags": ["crisp", "dry", "observant"],
                "speaking_rate_wpm": 145,
                "accent_dialect": "standard Korean",
                "imitation_prohibition": "Do not imitate any real actor, celebrity, or public figure.",
                "audition_lines": {
                    "neutral": "이 약초는 서늘한 그늘에서 말려야 독성이 빠집니다. 함부로 다루면 큰일이 납니다.",
                    "stressed": "지금 당장 그 백분을 치우세요! 아이들이 매일 조금씩 중독되고 있다고요!",
                    "intimate": "아무도 몰라야 해요. 내가 여기 남을 이유는 오직 이 수수께끼 하나뿐이니까.",
                },
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    (root / "02_bible/voices/VOC-02.voice-design.json").write_text(
        json.dumps(
            {
                "format": "voice-design/1",
                "voice_id": "VOC-02",
                "chr_id": "CHR-02",
                "language": "ko",
                "gender_presentation": "male",
                "age_range": "24-28",
                "vocal_register": "baritone",
                "f0_hz_range": [105, 135],
                "timbre_tags": ["velvety", "resonant", "composed"],
                "speaking_rate_wpm": 130,
                "accent_dialect": "standard Korean",
                "imitation_prohibition": "Do not imitate any real actor, celebrity, or public figure.",
                "audition_lines": {
                    "neutral": "후궁에서 일어나는 일은 무엇이든 내 귀에 들어오게 되어 있다.",
                    "stressed": "지금 네가 건드린 것은 단순한 독이 아니라 황실의 뿌리다.",
                    "intimate": "재미있군. 내 얼굴을 보고도 눈 하나 깜짝하지 않는 시녀는 처음이야.",
                },
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    # Sample reference images for lookbook embedding
    (root / "02_bible/refs/CHR-01-sheet.png").write_bytes(_TINY_PNG)
    (root / "05_sheet/panels/S01-C01.png").write_bytes(_TINY_PNG)

    (root / "04_board/index-header.json").write_text(
        json.dumps(
            {
                "runtime_s": 24,
                "aspect": "16:9",
                "audio_path": "native",
                "preprod_mode": "standard",
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    # Board: S01 has 3 chained cuts (C01 -> C02 -> C03), S02 has 1 independent opener (C01, flf2v)
    board_rows = [
        {
            "cut": "S01-C01",
            "scene": "S01",
            "t_start": "0.0",
            "t_end": "5.0",
            "shot_size": "CU",
            "camera_move": "slow push-in",
            "start_source": "ref_frame",
            "location": "LOC-01",
            "characters_visible": "CHR-01;CHR-02",
            "props": "PRP-01",
            "dialogue": "이 향은 독이 섞여 있어.",
            "sfx": "SFX-01",
            "ambience": "night courtyard wind",
            "vfx": "VFX-01",
            "render_mode": "i2v",
            "note": "Lead dialogue close-up",
        },
        {
            "cut": "S01-C02",
            "scene": "S01",
            "t_start": "5.0",
            "t_end": "11.0",
            "shot_size": "MCU",
            "camera_move": "static",
            "start_source": "prev_tail",
            "location": "LOC-01",
            "characters_visible": "CHR-02",
            "props": "",
            "dialogue": "그걸 어떻게 알았지?",
            "sfx": "",
            "ambience": "night courtyard wind",
            "vfx": "",
            "render_mode": "i2v",
            "note": "Reaction chained from S01-C01",
        },
        {
            "cut": "S01-C03",
            "scene": "S01",
            "t_start": "11.0",
            "t_end": "17.0",
            "shot_size": "MS",
            "camera_move": "pan right",
            "start_source": "prev_tail",
            "location": "LOC-01",
            "characters_visible": "CHR-01;CHR-02",
            "props": "PRP-01",
            "dialogue": "",
            "sfx": "",
            "ambience": "night courtyard wind",
            "vfx": "",
            "render_mode": "i2v",
            "note": "Silent walk-away chained from S01-C02",
        },
        {
            "cut": "S02-C01",
            "scene": "S02",
            "t_start": "17.0",
            "t_end": "24.0",
            "shot_size": "CU",
            "camera_move": "gentle drift",
            "start_source": "flf2v",
            "location": "LOC-02",
            "characters_visible": "CHR-01",
            "props": "",
            "dialogue": "아이를 살리려면 지금 알려야 해.",
            "sfx": "",
            "ambience": "AMB-01",
            "vfx": "",
            "render_mode": "i2v",
            "note": "Independent scene 2 opener with start-end frame lock",
        },
    ]
    with (root / "04_board/index.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(board_rows[0].keys()))
        w.writeheader()
        w.writerows(board_rows)

    (root / "06_prompt/prompt-qa-report-v1.json").write_text(
        json.dumps(
            {
                "format": "prompt-qa-report/1",
                "ok": True,
                "min_score_required": 95.0,
                "min_fidelity_score": 97.5,
                "avg_fidelity_score": 98.2,
                "packet_count": 4,
                "qa_round": 1,
                "packets": [],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return root


def test_scene_breakdown_sheet_extracts_all_10_categories(tmp_path: Path) -> None:
    root = _seed_studio_project(tmp_path)
    doc = sbs.build_breakdown(root, write=True)

    assert doc["format"] == "scene-breakdown/1"
    assert doc["scene_count"] == 2
    assert doc["total_cuts"] == 4
    assert (root / "02_bible/scene-breakdown-v1.json").is_file()
    md_path = root / "02_bible/BREAKDOWN-SHEET.md"
    assert md_path.is_file()

    s01 = doc["scenes"][0]
    assert s01["scene_id"] == "S01"
    assert s01["int_ext"] == "EXT"
    assert s01["time_of_day"] == "NIGHT"
    assert any("CHR-01" in c for c in s01["cast"])
    assert any("CHR-02" in c for c in s01["cast"])
    assert any("CHR-01" in c for c in s01["speaking_cast"])
    assert any("CHR-02" in c for c in s01["speaking_cast"])
    assert s01["extras"], "expected crowd/palace guards extras"
    assert any("LOC-01" in loc for loc in s01["locations"])
    assert any("freckle_disguise_maid" in w for w in s01["wardrobe"])
    assert s01["makeup_hair"], "expected freckles makeup cue"
    assert any("PRP-01" in p for p in s01["props"])
    assert any("은비녀" in p for p in s01["props"])
    assert any("가마" in v or "고양이" in v for v in s01["vehicles_animals"])
    assert any("SFX-01" in s for s in s01["sfx_audio"])
    assert any("VFX-01" in v for v in s01["vfx_stunts"])
    assert s01["camera_production"]["cut_count"] == 3
    assert s01["camera_production"]["prev_tail_chained_cuts"] == 2

    s02 = doc["scenes"][1]
    assert s02["int_ext"] == "INT"
    assert s02["time_of_day"] == "DAWN"
    assert s02["camera_production"]["flf2v_cuts"] == 1
    assert "Script Breakdown Sheet" in md_path.read_text(encoding="utf-8")


def test_production_schedule_waves_critical_path_and_milestones(tmp_path: Path) -> None:
    root = _seed_studio_project(tmp_path)
    doc = production_schedule.build_schedule(root, concurrency=3, start_date="2026-12-27", write=True)

    assert doc["format"] == "production-schedule/1"
    assert doc["total_cuts"] == 4
    assert doc["flf2v_cuts"] == 1
    assert doc["max_chain_depth"] == 3
    assert doc["critical_path"]["scene"] == "S01"
    assert doc["critical_path"]["cuts"] == ["S01-C01", "S01-C02", "S01-C03"]
    assert doc["total_estimated_minutes"] > 0

    waves_by_id = {w["wave_id"]: w for w in doc["waves"]}
    assert "WAVE-0" in waves_by_id
    # Both independent scene openers (S01-C01 and S02-C01) run in parallel in WAVE-1-1
    assert set(waves_by_id["WAVE-1-1"]["cuts"]) == {"S01-C01", "S02-C01"}
    assert waves_by_id["WAVE-1-1"]["execution_mode"].startswith("parallel")
    # Sequential prev_tail continuations land in WAVE-1-2 and WAVE-1-3
    assert waves_by_id["WAVE-1-2"]["cuts"] == ["S01-C02"]
    assert waves_by_id["WAVE-1-3"]["cuts"] == ["S01-C03"]
    assert waves_by_id["WAVE-0"]["target_date"] == "2026-12-27"
    assert (root / "04_board/production-schedule-v1.json").is_file()
    md_text = (root / "04_board/PRODUCTION-SCHEDULE.md").read_text(encoding="utf-8")
    assert "S01-C01 → S01-C02 → S01-C03" in md_text


def test_lookbook_packager_builds_treatment_and_self_contained_html(tmp_path: Path) -> None:
    root = _seed_studio_project(tmp_path)
    sbs.build_breakdown(root, write=True)
    production_schedule.build_schedule(root, concurrency=2, start_date="2026-12-27", write=True)

    res = lookbook.build_lookbook_package(root, write=True, export_pdf=False)
    assert res["format"] == "preprod-lookbook-package/1"
    assert res["image_count"] == 2
    assert res["character_count"] == 2
    assert res["scene_count"] == 2
    assert res["cut_count"] == 4

    treat = (root / "01_story/TREATMENT.md").read_text(encoding="utf-8")
    assert "Treatment —" in treat
    assert "kidnapped apothecary girl" in treat.lower()

    deck = (root / "06_prompt/PREPROD-DECK.html").read_text(encoding="utf-8")
    assert "<!doctype html>" in deck.lower()
    assert "data:image/png;base64," in deck
    assert "CHR-01" in deck and "CHR-02" in deck
    assert "97.5%" in deck
    assert "S01-C01" in deck and "S02-C01" in deck


def test_table_read_audio_preview_pilot_lock_and_cp_pre_integration(tmp_path: Path) -> None:
    root = _seed_studio_project(tmp_path)

    # 1. Table Read plan + playable offline 48kHz WAV preview
    tr = trp.build_table_read(root, write=True)
    assert tr["ok"] is True
    assert tr["cue_count"] == 3
    wav_path = root / "06_prompt/table-read-preview.wav"
    assert wav_path.is_file()
    with wave.open(str(wav_path), "rb") as wf:
        assert wf.getframerate() == 48000
        assert wf.getnchannels() == 1
        assert wf.getsampwidth() == 2
        assert wf.getnframes() >= 48000

    # Zero-regression: before pilot plan exists, verify_pilot is optional & ok
    assert trp.verify_pilot(root)["ok"] is True
    assert trp.verify_pilot(root)["required"] is False

    # 2. Plan 1-2 hero pilot cuts
    pplan = trp.plan_pilot_test(root, max_cuts=2, write=True)
    assert pplan["pilot_cut_count"] == 2
    picked_ids = [c["cut"] for c in pplan["pilot_cuts"]]
    assert "S01-C01" in picked_ids  # lead dialogue CU + multi-character + opening
    assert "S02-C01" in picked_ids  # dialogue CU + FLF2V

    # Missing result -> PT01 error
    v1 = trp.verify_pilot(root)
    assert v1["ok"] is False
    assert v1["findings"][0]["code"] == "PT01"

    # Record REVISE -> PT02 error
    take1 = root / "07_takes/S01-C01_pilot.mp4"
    take2 = root / "07_takes/S02-C01_pilot.mp4"
    take1.write_bytes(b"fake-mp4-take-1-v1")
    take2.write_bytes(b"fake-mp4-take-2-v1")

    trp.record_pilot_result(root, cut="S01-C01", take_path=take1, verdict="REVISE", notes="eyeline drift")
    v2 = trp.verify_pilot(root)
    assert v2["ok"] is False
    assert any(f["code"] == "PT02" for f in v2["findings"])

    # Record PASS for both -> passes!
    trp.record_pilot_result(root, cut="S01-C01", take_path=take1, verdict="PASS")
    trp.record_pilot_result(root, cut="S02-C01", take_path=take2, verdict="PASS")
    v3 = trp.verify_pilot(root)
    assert v3["ok"] is True
    assert v3["passed_count"] == 2

    # Mutate take1 after approval -> PT03 SHA mismatch & CP-PRE catches it!
    take1.write_bytes(b"tampered-mp4-take-1-v2")
    v4 = trp.verify_pilot(root)
    assert v4["ok"] is False
    assert any(f["code"] == "PT03" for f in v4["findings"])

    sbs.build_breakdown(root, write=True)
    production_schedule.build_schedule(root, write=True)
    lookbook.build_lookbook_package(root, write=True)

    cp = checkpoint_report.build_pre_report(root)
    assert any(b.startswith("PT03:") for b in cp["blockers"])
    assert cp["preprod_studio_pack"]["scene_breakdown"]["scene_count"] == 2
    assert cp["preprod_studio_pack"]["production_schedule"]["wave_count"] >= 4
    assert cp["preprod_studio_pack"]["treatment_and_lookbook"]["deck_html_present"] is True
    assert cp["preprod_studio_pack"]["table_read"]["wav_present"] is True

    md = checkpoint_report.render_markdown(cp)
    assert "스튜디오 프리 패키지" in md
    assert "리딩오디오(WAV)" in md
    assert "룩북덱(HTML)" in md

    # Re-record take1 PASS -> PT03 blocker clears
    trp.record_pilot_result(root, cut="S01-C01", take_path=take1, verdict="PASS")
    cp2 = checkpoint_report.build_pre_report(root)
    assert not any(b.startswith("PT") for b in cp2["blockers"])
    assert cp2["preprod_studio_pack"]["pilot_test"]["ok"] is True


def test_stage_bridge_surfaces_new_preprod_commands(tmp_path: Path) -> None:
    root = _seed_studio_project(tmp_path)
    p2 = stage_bridge.build_bridge_payload(project=root, stage="P2", goal="full", genre="drama")
    p4 = stage_bridge.build_bridge_payload(project=root, stage="P4", goal="full", genre="drama")
    qa4 = stage_bridge.build_bridge_payload(project=root, stage="QA4", goal="full", genre="drama")

    assert any("scene_breakdown_sheet.py" in cmd for cmd in p2["mandatory_commands"])
    assert any("production_schedule.py" in cmd for cmd in p4["mandatory_commands"])
    assert any("table_read_preview.py build-table-read" in cmd for cmd in qa4["mandatory_commands"])
    assert any("table_read_preview.py verify-pilot" in cmd for cmd in qa4["mandatory_commands"])
    assert any("preprod_lookbook_packager.py" in cmd for cmd in qa4["mandatory_commands"])
