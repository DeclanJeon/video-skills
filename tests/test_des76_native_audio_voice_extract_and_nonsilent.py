"""Comprehensive end-to-end tests for DES-76:
- Native audio default across pre/bridge/pro/post
- NAR narration deferral to narration-plan-v1.json (with live native Sound: kept under NAR)
- Per-cut SFX / VFX sound / ambience / breathing / rhythm assembly & Seedance <...> compilation
- Reference voice (@Audio) & reference music (music_rhythm_ref) binding + RP1/RP6/RP9 compliance
- Unreferenced native character voice extraction (real ffmpeg MP4 -> WAV + F0 + Fish Audio binding)
- Zero-silent-video contract (VPC07, NSV01, NSV02, NSV03, NSV04)
"""
from __future__ import annotations

import csv
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (
    ROOT / "scripts",
    ROOT / "video-preproduction-skills" / "scripts",
    ROOT / "video-production-skills",
):
    sp = str(p)
    if sp not in sys.path:
        sys.path.insert(0, sp)

from cp2.ledger import Ledger  # noqa: E402
from cp2.prompt_assemble import assemble_project_prompts  # noqa: E402
import extract_character_voices as ecv  # noqa: E402
import non_silent_video_gate as nsv  # noqa: E402
import project_pre_to_pro as p2pro  # noqa: E402
import project_pro_to_post as p2post  # noqa: E402
import prompt_lint  # noqa: E402
import refplan_check  # noqa: E402
import stage_bridge  # noqa: E402


def _make_base_project(tmp_path: Path, *, with_voice_ref: bool = False, with_music_ref: bool = False, header_audio_path: str | None = None) -> Path:
    (tmp_path / "00_brief").mkdir(parents=True)
    (tmp_path / "01_story").mkdir()
    (tmp_path / "02_bible").mkdir()
    (tmp_path / "03_conti").mkdir()
    (tmp_path / "04_board").mkdir()
    (tmp_path / "05_sheets").mkdir()
    (tmp_path / "07_takes").mkdir()

    book = Ledger.load(tmp_path)
    header: dict[str, object] = {
        "BMK": [],
        "bmk_unknown_reason": "des76_fixture",
        "runtime_s": 8.0,
        "aspect": "9:16",
        "fps": 24,
        "target_model": "seedance-2.6",
        "dialogue_language": "ko",
    }
    if header_audio_path is not None:
        header["audio_path"] = header_audio_path

    docs = {
        "BRF": (tmp_path / "00_brief/BRF.md", "# BRF\n"),
        "BOR": (tmp_path / "00_brief/BOR.md", "# BOR\n"),
        "SYN": (tmp_path / "01_story/SYN.md", "# SYN\n"),
        "PLT": (tmp_path / "01_story/PLT.md", "## B01\n"),
        "SCR": (
            tmp_path / "01_story/SCR.md",
            "## S01\n"
            "[컷 1 | 0-4s]\n민수가 비 오는 골목을 걷다가 멈춰 선다.\n"
            "- D001: 민수: 비가 또 오네.\n"
            "[컷 2 | 4-8s]\n민수의 손이 젖은 열쇠를 쥔다.\n"
            "- D002: NAR(CHR-01): 그날 밤 모든 것이 바뀌었다.\n",
        ),
        "DNT": (tmp_path / "02_bible/DNT.md", "## intent\n젖은 밤 공기와 숨결로 긴장을 쌓는다.\n"),
        "WLD": (tmp_path / "02_bible/WLD.md", "# WLD\n"),
        "SND": (
            tmp_path / "02_bible/SND.md",
            "# SND\n## ambience\n밤 골목 빗소리와 먼 차 소리\n"
            "- AMB-01: 골목 아스팔트에 떨어지는 지속 빗소리\n"
            "- SFX-01: 젖은 가죽 구두 발소리와 쇳덩이 열쇠 마찰음\n",
        ),
        "LOOK-01": (tmp_path / "02_bible/LOOK-01.md", "## anchor\n청록 네온과 젖은 그림자\n"),
        "CAM-01": (tmp_path / "03_conti/CAM-01.md", "카메라 셋업: slow push in\n"),
        "CHR-01": (tmp_path / "02_bible/CHR-01.md", "# 민수\n## anchor\n30대 초반 한국인 남성, 젖은 짧은 검은 머리, 날카로운 턱선.\n"),
        "LOC-01": (tmp_path / "02_bible/LOC-01.md", "## anchor\n비에 젖은 좁은 서울 밤 골목.\n"),
        "VFX-01": (tmp_path / "02_bible/VFX-01.md", "# VFX\n효과음: 네온 간판 스파크 치직거리는 전기음\n"),
    }
    for key, (path, content) in docs.items():
        path.write_text(content, encoding="utf-8")
        book.register(key, path, 1, [], enforce_stage=False)
        if key in ("BRF", "BOR", "SYN", "PLT", "SCR", "DNT", "WLD", "SND"):
            header[key] = f"{key}@v1"
        elif key == "LOOK-01":
            header["LOOK"] = ["LOOK-01@v1"]

    # Register minimal image refs
    chr_img = tmp_path / "05_sheets/chr01.png"
    loc_img = tmp_path / "05_sheets/loc01.png"
    chr_img.write_bytes(b"\x89PNG\r\n\x1a\nchr01")
    loc_img.write_bytes(b"\x89PNG\r\n\x1a\nloc01")
    book.register("REF-CHR-01-front", chr_img, 1, [], enforce_stage=False)
    book.register("REF-LOC-01", loc_img, 1, [], enforce_stage=False)

    if with_voice_ref:
        vwav = tmp_path / "05_sheets/chr01_voice.wav"
        vwav.write_bytes(b"RIFF\x24\x00\x00\x00WAVEfmt ")
        book.register("REF-CHR-01-voice", vwav, 1, [], enforce_stage=False)
    if with_music_ref:
        mwav = tmp_path / "05_sheets/ref_rhythm.wav"
        mwav.write_bytes(b"RIFF\x24\x00\x00\x00WAVEfmt ")
        book.register("REF-MUS-01", mwav, 1, [], enforce_stage=False)
        header["music_reference"] = "REF-MUS-01@v1"

    # MSC with BPM rhythm hint
    (tmp_path / "02_bible/MSC-01.map.json").write_text(
        json.dumps({
            "cues": [{
                "cuts": ["S01-C01", "S01-C02"],
                "tempo_bpm": 96,
                "density": "sparse",
                "energy": "rising",
            }]
        }),
        encoding="utf-8",
    )

    cols = [
        "cut", "t_start", "t_end", "beats", "scene", "dialogue", "dialogue_text",
        "characters_visible", "speakers_onscreen", "speakers_offscreen",
        "wardrobe", "location", "props", "lighting", "performance",
        "voice", "voice_ref", "ambience", "sfx", "vfx", "music",
        "camera", "look", "transition_in", "transition_out", "panels",
        "scene_note", "continuity", "breathing", "rhythm",
    ]
    rows = [
        {
            "cut": "S01-C01", "t_start": "0", "t_end": "4",
            "beats": "PLT@v1.B01", "scene": "SCR@v1.S01",
            "dialogue": "D001", "dialogue_text": '{"D001":"비가 또 오네."}',
            "characters_visible": "CHR-01@v1", "speakers_onscreen": "CHR-01@v1", "speakers_offscreen": "none(온스크린)",
            "wardrobe": "none(기본)", "location": "LOC-01@v1", "props": "none(빈손)",
            "lighting": "none(자연광)", "performance": "숨을 고르며 하늘을 올려다봄",
            "voice": "none(기본)", "voice_ref": "REF-CHR-01-voice@v1" if with_voice_ref else "none(미참조)",
            "ambience": "AMB-01", "sfx": "SFX-01", "vfx": "VFX-01", "music": "none(무음악)",
            "camera": "CAM-01@v1", "look": "LOOK-01@v1",
            "transition_in": "hardcut", "transition_out": "hardcut",
            "panels": "S01-C01-P1", "scene_note": "DNT@v1#intent", "continuity": "none(첫컷)",
            "breathing": "낮게 들이마시는 한숨", "rhythm": "절제된 느린 템포",
        },
        {
            "cut": "S01-C02", "t_start": "4", "t_end": "8",
            "beats": "PLT@v1.B01", "scene": "SCR@v1.S01",
            "dialogue": "D002", "dialogue_text": '{"D002":"그날 밤 모든 것이 바뀌었다."}',
            "characters_visible": "CHR-01@v1", "speakers_onscreen": "none(오프스크린)", "speakers_offscreen": "NAR(CHR-01)",
            "wardrobe": "none(기본)", "location": "LOC-01@v1", "props": "none(빈손)",
            "lighting": "none(자연광)", "performance": "젖은 열쇠를 꽉 쥠",
            "voice": "none(기본)", "voice_ref": "none(나레이션)",
            "ambience": "AMB-01", "sfx": "SFX-01", "vfx": "none(없음)", "music": "none(무음악)",
            "camera": "CAM-01@v1", "look": "LOOK-01@v1",
            "transition_in": "hardcut", "transition_out": "hardcut",
            "panels": "S01-C02-P1", "scene_note": "DNT@v1#intent", "continuity": "none(연결)",
            "breathing": "긴장으로 짧게 끊기는 숨소리", "rhythm": "",
        },
    ]
    (tmp_path / "04_board/index-header.json").write_text(json.dumps(header, ensure_ascii=False, indent=2), encoding="utf-8")
    with (tmp_path / "04_board/index.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    return tmp_path


def test_assembler_native_default_nar_split_sfx_rhythm_and_seedance_compile(tmp_path: Path) -> None:
    proj = _make_base_project(tmp_path, with_voice_ref=True, with_music_ref=True)
    res = assemble_project_prompts(proj, target_model="seedance-2.6", prompt_language="ko")
    assert res["ok"] is True
    assert res["audio_path"] == "native"
    assert res["non_silent_enforced"] is True
    assert res["narration_segment_count"] == 1

    # Narration deferred to 06_prompt/narration-plan-v1.json and NOT spoken in VPR B5
    np_doc = json.loads((proj / "06_prompt/narration-plan-v1.json").read_text(encoding="utf-8"))
    assert np_doc["segments"][0]["dialogue_id"] == "D002"
    assert np_doc["segments"][0]["character_voice_id"] == "CHR-01"
    assert np_doc["segments"][0]["backend"] == "fish-audio"

    vpr_txt = (proj / "06_prompt/VPR-01.md").read_text(encoding="utf-8")
    side = json.loads((proj / "06_prompt/VPR-01.map.json").read_text(encoding="utf-8"))
    rp = json.loads((proj / "06_prompt/VPR-01.refplan.json").read_text(encoding="utf-8"))
    compiled = (proj / "06_prompt/VPR-01.seedance-2.6.compiled.txt").read_text(encoding="utf-8")

    # D001 dialogue present, D002 NAR dialogue excluded from video prompt
    assert "비가 또 오네." in vpr_txt
    assert "그날 밤 모든 것이 바뀌었다." not in vpr_txt
    # Per-cut Sound (ambience + sfx + vfx + breathing) & Rhythm injected into B5
    assert "지속 빗소리" in vpr_txt
    assert "쇳덩이 열쇠 마찰음" in vpr_txt
    assert "네온 간판 스파크" in vpr_txt
    assert "낮게 들이마시는 한숨" in vpr_txt
    assert "96 BPM" in vpr_txt
    # Seedance 2.6 compiled angle-bracket SFX/breathing tags
    assert "<" in compiled and "한숨>" in compiled

    # Voice ref & music rhythm ref bound properly
    assert "CHR-01" in side["voice_references"]
    assert side["voice_references"]["CHR-01"]["kind"] == "voice_sample"
    assert rp["slot_budget"]["audio"] == 2
    assert any(el.get("role") == "music_rhythm_ref" and "bgm" in (el.get("excludes") or []) for el in rp["elements"])

    # RP check has zero errors (RP1, RP6, RP9 multimodal audio slots!)
    with (proj / "04_board/index.csv").open(newline="", encoding="utf-8-sig") as f:
        board_rows = list(csv.DictReader(f))
    rp_findings = refplan_check.check_refplan(rp, side, board_rows, project=proj, prompt=vpr_txt)
    rp_errors = [f for f in rp_findings if f["severity"] == "error"]
    assert not rp_errors, rp_errors


def test_assembler_coerces_silent_request_and_prompt_lint_vpc07_blocks_mute(tmp_path: Path) -> None:
    proj = _make_base_project(tmp_path, header_audio_path="silent")
    res = assemble_project_prompts(proj, target_model="seedance-2.6", prompt_language="ko")
    assert res["audio_path"] == "native"
    assert any("coerced" in w for w in res["warnings"])

    # Force a mute prompt/sidecar violating non_silent_enforced -> VPC07 error
    side = json.loads((proj / "06_prompt/VPR-01.map.json").read_text(encoding="utf-8"))
    vpr = (proj / "06_prompt/VPR-01.md").read_text(encoding="utf-8")
    side["audio_path"] = "silent"
    side["non_silent_enforced"] = True
    findings = prompt_lint.lint("video", vpr, side, proj)
    assert any(f["code"] == "VPC07" and f["severity"] == "error" for f in findings)


def test_project_pre_to_pro_defaults_native_allows_unregistered_cues_and_defers_nar(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CP2_STAGE_LOCK", "off")
    proj = _make_base_project(tmp_path, header_audio_path="native")
    book = Ledger.load(proj)
    voc_p = proj / "02_bible/VOC-01.md"
    voc_p.write_text("# VOC\n", encoding="utf-8")
    amb_p = proj / "02_bible/AMB-01.md"
    amb_p.write_text("# AMB\n", encoding="utf-8")
    sfx_p = proj / "02_bible/SFX-01.md"
    sfx_p.write_text("# SFX\n", encoding="utf-8")
    book.register("VOC-01", voc_p, 1, [], enforce_stage=False)
    book.register("AMB-01", amb_p, 1, [], enforce_stage=False)
    book.register("SFX-01", sfx_p, 1, [], enforce_stage=False)
    bpath = proj / "04_board/index.csv"
    with bpath.open(newline="", encoding="utf-8-sig") as f:
        r = csv.DictReader(f)
        fnames = list(r.fieldnames or [])
        rows = list(r)
    for row in rows:
        row["voice"] = "VOC-01@v1"
        row["ambience"] = "AMB-01@v1"
        row["sfx"] = "SFX-01@v1"
        row["vfx"] = "none(없음)"
        row["performance"] = "none(연기)"
    rows[0]["dialogue_text"] = '{"D001":"민수: 비가 또 오네."}'
    rows[1]["dialogue_text"] = '{"D002":"NAR(CHR-01): 그날 밤 모든 것이 바뀌었다."}'
    rows[1]["speakers_offscreen"] = "NAR"
    with bpath.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fnames)
        w.writeheader()
        w.writerows(rows)
    code, res = p2pro.project_pre_to_pro(proj, force=True)
    assert code == 0, res
    smap = json.loads((proj / "production-source-map-v1.json").read_text(encoding="utf-8"))
    assert smap["audio_path"] == "native"
    assert len(smap["deferred_narration_cuts"]) == 1
    assert smap["deferred_narration_cuts"][0]["cut"] == "S01-C02"
    cov = json.loads((proj / "production-coverage-v1.json").read_text(encoding="utf-8"))
    req_ids = [req["id"] for req in cov["requirements"]]
    assert "speech:D001" in req_ids
    assert not any("D002" in rid for rid in req_ids)


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="ffmpeg/ffprobe required")
def test_extract_character_voices_and_non_silent_video_gate_real_ffmpeg(tmp_path: Path) -> None:
    proj = _make_base_project(tmp_path, with_voice_ref=False)
    assemble_project_prompts(proj, target_model="seedance-2.6", prompt_language="ko")

    # 1. Create a real voiced MP4 take (190 Hz fundamental + 380 Hz harmonic)
    voiced_mp4 = proj / "07_takes/GEN-01.mp4"
    subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-v", "error", "-y",
            "-f", "lavfi", "-i", "color=c=black:s=320x180:r=24:d=8",
            "-f", "lavfi", "-i", "aevalsrc=0.4*sin(2*PI*190*t)+0.2*sin(2*PI*380*t):s=48000:d=8",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-ar", "48000", "-ac", "1", "-shortest", str(voiced_mp4),
        ],
        check=True,
    )
    # Gate passes voiced video
    gv_ok = nsv.check_video_file(voiced_mp4)
    assert gv_ok["ok"] is True
    assert gv_ok["has_audio"] is True
    assert gv_ok["peak_db"] > -55.0

    # Extract unreferenced native character voice
    ev = ecv.extract_for_project(proj)
    assert ev["ok"] is True
    assert "CHR-01" in ev["characters"]
    c_info = ev["characters"]["CHR-01"]
    assert c_info["ready_for_fish_audio_clone"] is True
    assert c_info["median_f0_hz"] is not None and 160.0 <= c_info["median_f0_hz"] <= 220.0
    assert (proj / c_info["canonical_wav"]).is_file()
    assert ecv.verify_manifest(proj)["ok"] is True

    # Wire into project_pro_to_post -> auto-binds extracted WAV to CHR-01 narration!
    (proj / "production-ledger.json").write_text(
        json.dumps({"production": {"batch": {"id": "DES76", "revision": 1, "scope_revision": "s1", "clips": []}}}),
        encoding="utf-8",
    )
    _, post_res = p2post.project_pro_to_post(proj, allow_draft=True)
    assert post_res["audio_path"] == "native"
    assert post_res["extracted_character_voices"]["characters"]["CHR-01"]["canonical_wav"] == c_info["canonical_wav"]
    nar_seg = post_res["narration_plan"]["segments"][0]
    assert nar_seg["voice_ref"] == c_info["canonical_wav"]
    assert nar_seg["backend"] == "fish-audio"
    assert nar_seg["mode"] == "voice_clone"
    assert (proj / "09_delivery/narration-plan-v1.json").is_file()

    # 2. Mute MP4 (no audio stream) -> NSV01 error
    no_audio_mp4 = tmp_path / "mute_no_stream.mp4"
    subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-v", "error", "-y",
            "-f", "lavfi", "-i", "color=c=black:s=320x180:r=24:d=2",
            "-an", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(no_audio_mp4),
        ],
        check=True,
    )
    gv_no = nsv.check_video_file(no_audio_mp4)
    assert gv_no["ok"] is False
    assert any(f["code"] == "NSV01" for f in gv_no["findings"])

    # 3. Dead-silent MP4 (anullsrc stream) -> NSV02 error
    dead_mp4 = tmp_path / "dead_silent.mp4"
    subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-v", "error", "-y",
            "-f", "lavfi", "-i", "color=c=black:s=320x180:r=24:d=2",
            "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo:d=2",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-shortest", str(dead_mp4),
        ],
        check=True,
    )
    gv_dead = nsv.check_video_file(dead_mp4)
    assert gv_dead["ok"] is False
    assert any(f["code"] == "NSV02" for f in gv_dead["findings"])

    # 4. Finishing silent_master config -> NSV03 error
    (proj / "09_delivery").mkdir(exist_ok=True)
    (proj / "09_delivery/finishing.json").write_text(json.dumps({"mix_mode": "silent_master"}), encoding="utf-8")
    pcheck = nsv.check_project(proj, stage="post")
    assert pcheck["ok"] is False
    assert any(f["code"] == "NSV03" for f in pcheck["findings"])


def test_stage_bridge_voice_policy_des76_flags() -> None:
    audit = stage_bridge._audit_audio_path(Path("."), None, [])
    vp = audit["voice_policy"]
    assert vp["extract_unreferenced_native_character_voice"] is True
    assert vp["zero_silent_video_enforced"] is True
