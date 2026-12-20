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


def test_offscreen_voice_ref_and_tight_budget_sound_preservation(tmp_path: Path) -> None:
    from cp2.prompt_compile import compile_for_model  # noqa: PLC0415

    # 1. Offscreen character speaker (not in characters_visible) still gets REF-CHR-01-voice bound
    proj = _make_base_project(tmp_path, with_voice_ref=True, with_music_ref=False)
    book = Ledger.load(proj)
    chr2_doc = proj / "02_bible/CHR-02.md"
    chr2_doc.write_text("# 지수\n## anchor\n20대 후반 한국인 여성, 단발머리.\n", encoding="utf-8")
    book.register("CHR-02", chr2_doc, 1, [], enforce_stage=False)
    chr2_img = proj / "05_sheets/chr02.png"
    chr2_img.write_bytes(b"\x89PNG\r\n\x1a\nchr02")
    book.register("REF-CHR-02-front", chr2_img, 1, [], enforce_stage=False)

    bpath = proj / "04_board/index.csv"
    with bpath.open(newline="", encoding="utf-8-sig") as f:
        r = csv.DictReader(f)
        fnames = list(r.fieldnames or [])
        rows = list(r)
    rows[0]["characters_visible"] = "CHR-02@v1"
    rows[0]["speakers_onscreen"] = "none(오프스크린)"
    rows[0]["speakers_offscreen"] = "CHR-01@v1"
    with bpath.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fnames)
        w.writeheader()
        w.writerows(rows)

    res = assemble_project_prompts(proj, target_model="seedance-2.6", prompt_language="ko")
    assert res["ok"] is True
    side = json.loads((proj / "06_prompt/VPR-01.map.json").read_text(encoding="utf-8"))
    assert "CHR-01" in side["voice_references"], side["voice_references"]
    assert side["voice_references"]["CHR-01"]["kind"] == "voice_sample"

    # 2. Tight budget hitting fit_sections preserves concise native Sound: clause when room allows
    shots_txt = [
        'Shot 1\nAxis: A screen left.\nLight: warm key.\nBeat 1\n'
        'Action: A pauses by the wet doorway and glances left across the empty alley toward the flashing neon sign.\n'
        'Sound: steady alley rain; distant rumble.\n'
        'Props: both hands empty.\n'
        'A: "Wait."',
    ]
    shots = [
        {'cut': 'S01-C01', 't': [0, 3], 'segments': [{'t': [0, 3], 'dialogue': ['D001'], 'speaker': 'CHR-01', 'onscreen': True}]},
    ]
    t = 3
    for k in range(6):
        n = k + 2
        shots_txt.append(
            f'Shot {n}\nAxis: A screen left.\nLight: warm key.\nBeat 1\n'
            f'Action: The camera drifts along the slick concrete wall past crates and flickering cables, beat {k}.\n'
            f'Sound: rain drip; soft footstep.\n'
            f'Props: both hands empty.'
        )
        shots.append({'cut': f'S01-C{n:02}', 't': [t, t + 2], 'segments': [{'t': [t, t + 2]}]})
        t += 2
    blocks = {
        'B1': 'Vertical 9:16 photoreal drama.',
        'B2': 'Tense rainy alley moment.',
        'B3': 'A: 30s man, dark coat.',
        'B4': 'Narrow wet Seoul alley at night.',
        'B5': '\n'.join(shots_txt),
        'B6': 'Native ambience and dialogue. No background music/score.',
        'B7': 'No captions, no subtitles, no text, no watermark.',
        'B8': 'End on A.',
    }
    prompt_in = '\n\n'.join(f'[{k}]\n{v}' for k, v in blocks.items())
    side_in = {
        'gen': 'GEN-01', 'duration_s': t, 'aspect': '9:16', 'audio_path': 'native',
        'labels': {'CHR-01': 'A'}, 'shots': shots, 'references': [], 'voice_references': {},
        'block_markers': {f'B{i}': f'[B{i}]' for i in range(1, 9)},
    }
    profile = {
        'id': 'tight_test', 'provider': 'test', 'models': ['tight-test'], 'dialect': 'generic',
        'block_order': ['b1_shot', 'b2_intent', 'references', 'b3_subject', 'b6_audio', 'b7_negative', 'b4_setting', 'b5_action', 'b8_continuity'],
        'negative_prompt_mode': 'inline_block', 'supported_modes': ['t2v', 'i2v', 'r2v'],
        'supports_multishot_timeline': True, 'prompt_budget_chars': 700, 'max_beats': 4,
    }
    compiled = compile_for_model(prompt_in, side_in, model_profile=profile, refplan={'mode': 'r2v', 'elements': []})
    out_txt = compiled['compiled_prompt']
    assert len(out_txt) <= compiled['restructure']['limit']['chars'], len(out_txt)
    assert 'fit_sections' in compiled['restructure']['steps'], compiled['restructure']
    assert 'Sound: steady alley rain.' in out_txt or 'Sound: rain drip.' in out_txt, out_txt


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="ffmpeg/ffprobe required")
def test_full_chain_e2e_mixed_cast_narration_music_ref_batch_lint_extract_post_delivery(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Unbroken E2E QA chain exercising all DES-76 fixes in sequence on a single project."""
    from cp2 import prompt_batch  # noqa: PLC0415
    import generation_manifest as gm  # noqa: PLC0415

    monkeypatch.setenv("CP2_STAGE_LOCK", "off")
    (tmp_path / "00_brief").mkdir(parents=True)
    (tmp_path / "01_story").mkdir()
    (tmp_path / "02_bible").mkdir()
    (tmp_path / "03_conti").mkdir()
    (tmp_path / "04_board").mkdir()
    (tmp_path / "05_sheets").mkdir()
    (tmp_path / "07_takes").mkdir()
    (tmp_path / "model-facts").mkdir()

    book = Ledger.load(tmp_path)
    header: dict[str, object] = {
        "BMK": [],
        "bmk_unknown_reason": "des76_e2e_qa",
        "runtime_s": 9.0,
        "aspect": "9:16",
        "fps": 24,
        "target_model": "seedance-2.6",
        "dialogue_language": "ko",
        "audio_path": "native",
        "music_reference": "REF-MUS-01@v1",
    }

    docs = {
        "BRF": (tmp_path / "00_brief/BRF.md", "# BRF\n"),
        "BOR": (tmp_path / "00_brief/BOR.md", "# BOR\n"),
        "SYN": (tmp_path / "01_story/SYN.md", "# SYN\n"),
        "PLT": (tmp_path / "01_story/PLT.md", "## B01\n"),
        "SCR": (
            tmp_path / "01_story/SCR.md",
            "## S01\n"
            "[컷 1 | 0-3s]\n민수가 빗속에 서서 말한다.\n"
            "- D001: 준비됐어?\n"
            "[컷 2 | 3-6s]\n지수가 고개를 끄덕이며 답한다.\n"
            "- D002: 응, 가자.\n"
            "[컷 3 | 6-9s]\n젖은 열쇠를 쥔 손 위로 해설이 흐른다.\n"
            "- D003: 그렇게 우리는 떠났다.\n",
        ),
        "DNT": (tmp_path / "02_bible/DNT.md", "## intent\n젖은 밤 공기와 숨결로 긴장을 쌓는다.\n"),
        "WLD": (tmp_path / "02_bible/WLD.md", "# WLD\n"),
        "SND": (
            tmp_path / "02_bible/SND.md",
            "# SND\n## ambience\n밤 골목 빗소리\n"
            "- AMB-01: 골목 아스팔트에 떨어지는 빗소리\n"
            "- SFX-01: 젖은 구두 발소리\n",
        ),
        "AMB-01": (tmp_path / "02_bible/AMB-01.md", "# AMB\n"),
        "SFX-01": (tmp_path / "02_bible/SFX-01.md", "# SFX\n"),
        "VOC-01": (tmp_path / "02_bible/VOC-01.md", "# VOC\n"),
        "LOOK-01": (tmp_path / "02_bible/LOOK-01.md", "## anchor\n청록 네온\n"),
        "CAM-01": (tmp_path / "03_conti/CAM-01.md", "카메라 셋업: slow push in\n"),
        "CHR-01": (tmp_path / "02_bible/CHR-01.md", "# 민수\n## anchor\n30대 초반 한국인 남성, 젖은 짧은 검은 머리.\n"),
        "CHR-02": (tmp_path / "02_bible/CHR-02.md", "# 지수\n## anchor\n20대 후반 한국인 여성, 짧은 단발머리.\n"),
        "LOC-01": (tmp_path / "02_bible/LOC-01.md", "## anchor\n비에 젖은 좁은 서울 밤 골목.\n"),
        "VFX-01": (tmp_path / "02_bible/VFX-01.md", "# VFX\n효과음: 네온 간판 전기음\n"),
    }
    for key, (path, content) in docs.items():
        path.write_text(content, encoding="utf-8")
        book.register(key, path, 1, [], enforce_stage=False)
        if key in ("BRF", "BOR", "SYN", "PLT", "SCR", "DNT", "WLD", "SND"):
            header[key] = f"{key}@v1"
        elif key == "LOOK-01":
            header["LOOK"] = ["LOOK-01@v1"]

    # Register images, CHR-01 external voice (CHR-02 intentionally unreferenced!), and REF-MUS-01 rhythm ref
    for aid, fname, payload in (
        ("REF-CHR-01-front", "chr01.png", b"\x89PNG\r\n\x1a\nchr01"),
        ("REF-CHR-02-front", "chr02.png", b"\x89PNG\r\n\x1a\nchr02"),
        ("REF-LOC-01", "loc01.png", b"\x89PNG\r\n\x1a\nloc01"),
        ("REF-CHR-01-voice", "chr01_voice.wav", b"RIFF\x24\x00\x00\x00WAVEfmt "),
        ("REF-MUS-01", "ref_rhythm.wav", b"RIFF\x24\x00\x00\x00WAVEfmt "),
    ):
        fp = tmp_path / "05_sheets" / fname
        fp.write_bytes(payload)
        book.register(aid, fp, 1, [], enforce_stage=False)

    # Verified model facts (native_audio + voice_reference supported!)
    import datetime as _dt  # noqa: PLC0415
    today_iso = _dt.date.today().isoformat()
    mf_path = tmp_path / "model-facts" / "seedance-2.6.json"
    mf_path.write_text(
        json.dumps({
            "target_model": "seedance-2.6",
            "ttl_days": 30,
            "facts": {
                "max_duration_s": {"value": 15, "status": "verified", "source": "https://seedance.example/spec", "verified_at": today_iso},
                "aspects": {"value": ["9:16", "16:9"], "status": "verified", "source": "https://seedance.example/spec", "verified_at": today_iso},
                "native_audio": {"value": True, "status": "verified", "source": "https://seedance.example/spec", "verified_at": today_iso},
                "dialogue_languages": {"value": ["ko", "en"], "status": "verified", "source": "https://seedance.example/spec", "verified_at": today_iso},
                "voice_reference": {"value": {"supported": True}, "status": "verified", "source": "https://seedance.example/spec", "verified_at": today_iso},
                "mode_reference_caps": {
                    "value": {"r2v": {"images": 6, "videos": 2, "audio": 2}},
                    "status": "verified",
                    "source": "https://seedance.example/spec",
                    "verified_at": today_iso,
                },
            },
        }),
        encoding="utf-8",
    )
    (tmp_path / "02_bible/MSC-01.map.json").write_text(
        json.dumps({"cues": [{"cuts": ["S01-C01", "S01-C02", "S01-C03"], "tempo_bpm": 108, "density": "sparse", "energy": "rising"}]}),
        encoding="utf-8",
    )

    # Continuity & lighting sources
    cty_path = tmp_path / "03_conti/CTY.map.json"
    cty_path.write_text(
        json.dumps({"axis_by_cut": {"S01-C01": "Axis: 180도 축 유지", "S01-C02": "Axis: 180도 축 유지", "S01-C03": "Axis: 180도 축 유지"}}),
        encoding="utf-8",
    )
    lgt_path = tmp_path / "03_conti/LGT-01.map.json"
    lgt_path.write_text(
        json.dumps({"light_by_cut": {"S01-C01": "Light: 화면 왼쪽 주광 유지", "S01-C02": "Light: 화면 왼쪽 주광 유지", "S01-C03": "Light: 화면 왼쪽 주광 유지"}}),
        encoding="utf-8",
    )
    book.register("CTY", cty_path, 1, [], enforce_stage=False)
    book.register("LGT-01", lgt_path, 1, [], enforce_stage=False)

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
            "cut": "S01-C01", "t_start": "0", "t_end": "3",
            "beats": "PLT@v1.B01", "scene": "SCR@v1.S01",
            "dialogue": "D001", "dialogue_text": '{"D001":"준비됐어?"}',
            "characters_visible": "CHR-01@v1", "speakers_onscreen": "CHR-01@v1", "speakers_offscreen": "none(온스크린)",
            "wardrobe": "none(기본)", "location": "LOC-01@v1", "props": "none(빈손)",
            "lighting": "none(자연광)", "performance": "none(연기)",
            "voice": "VOC-01@v1", "voice_ref": "REF-CHR-01-voice@v1",
            "ambience": "AMB-01@v1", "sfx": "SFX-01@v1", "vfx": "VFX-01@v1", "music": "none(무음악)",
            "camera": "CAM-01@v1", "look": "LOOK-01@v1",
            "transition_in": "hardcut", "transition_out": "hardcut",
            "panels": "S01-C01-P1", "scene_note": "DNT@v1#intent", "continuity": "none(첫컷)",
            "breathing": "낮은 숨소리", "rhythm": "",
        },
        {
            "cut": "S01-C02", "t_start": "3", "t_end": "6",
            "beats": "PLT@v1.B01", "scene": "SCR@v1.S01",
            "dialogue": "D002", "dialogue_text": '{"D002":"응, 가자."}',
            "characters_visible": "CHR-02@v1", "speakers_onscreen": "CHR-02@v1", "speakers_offscreen": "none(온스크린)",
            "wardrobe": "none(기본)", "location": "LOC-01@v1", "props": "none(빈손)",
            "lighting": "none(자연광)", "performance": "none(연기)",
            "voice": "VOC-01@v1", "voice_ref": "none(미참조)",
            "ambience": "AMB-01@v1", "sfx": "SFX-01@v1", "vfx": "none(없음)", "music": "none(무음악)",
            "camera": "CAM-01@v1", "look": "LOOK-01@v1",
            "transition_in": "hardcut", "transition_out": "hardcut",
            "panels": "S01-C02-P1", "scene_note": "DNT@v1#intent", "continuity": "none(연결)",
            "breathing": "짧은 호흡", "rhythm": "",
        },
        {
            "cut": "S01-C03", "t_start": "6", "t_end": "9",
            "beats": "PLT@v1.B01", "scene": "SCR@v1.S01",
            "dialogue": "D003", "dialogue_text": '{"D003":"그렇게 우리는 떠났다."}',
            "characters_visible": "CHR-02@v1", "speakers_onscreen": "none(오프스크린)", "speakers_offscreen": "NAR(CHR-02)",
            "wardrobe": "none(기본)", "location": "LOC-01@v1", "props": "none(빈손)",
            "lighting": "none(자연광)", "performance": "none(연기)",
            "voice": "VOC-01@v1", "voice_ref": "none(나레이션)",
            "ambience": "AMB-01@v1", "sfx": "SFX-01@v1", "vfx": "none(없음)", "music": "none(무음악)",
            "camera": "CAM-01@v1", "look": "LOOK-01@v1",
            "transition_in": "hardcut", "transition_out": "hardcut",
            "panels": "S01-C03-P1", "scene_note": "DNT@v1#intent", "continuity": "none(연결)",
            "breathing": "차분한 숨소리", "rhythm": "",
        },
    ]
    (tmp_path / "04_board/index-header.json").write_text(json.dumps(header, ensure_ascii=False, indent=2), encoding="utf-8")
    with (tmp_path / "04_board/index.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)

    # 1. Assemble
    ares = assemble_project_prompts(tmp_path, target_model="seedance-2.6", prompt_language="ko")
    assert ares["ok"] is True, ares
    vpr_txt = (tmp_path / "06_prompt/VPR-01.md").read_text(encoding="utf-8")
    side_path = tmp_path / "06_prompt/VPR-01.map.json"
    side = json.loads(side_path.read_text(encoding="utf-8"))
    rp = json.loads((tmp_path / "06_prompt/VPR-01.refplan.json").read_text(encoding="utf-8"))

    assert side["shots"][2]["deferred_narration"] == ["D003"]
    assert side["unreferenced_native_voices"] == ["CHR-02"]
    assert "CHR-01" in side["voice_references"] and "CHR-02" not in side["voice_references"]
    assert any(el.get("role") == "music_rhythm_ref" for el in rp["elements"])

    # Register separate GEN-01 baseline copy so L5 & PBG04 pass cleanly without mutating registered bytes
    side["axis_source"] = "CTY@v1"
    for sh in side["shots"]:
        sh["lighting"] = "LGT-01@v1"
    side["model_facts"] = json.loads(mf_path.read_text(encoding="utf-8"))["facts"]
    baseline_path = tmp_path / "06_prompt/GEN-01.baseline.json"
    baseline_path.write_text(json.dumps({"fixed_block_hash": side["fixed_block_hash"]}, ensure_ascii=False, indent=2), encoding="utf-8")
    book.register("GEN-01", baseline_path, 1, [], enforce_stage=False)
    side["fixed_block_baseline"] = "GEN-01@v1"
    side_path.write_text(json.dumps(side, ensure_ascii=False, indent=2), encoding="utf-8")

    # 2. prompt_lint.py -> 0 errors (L2, L5, L21 with music_rhythm_ref + voice_sample, L22 mixed cast, L25-L28, VPC07!)
    lint_findings = prompt_lint.lint("video", vpr_txt, side, tmp_path)
    lint_errors = [f for f in lint_findings if f["severity"] == "error"]
    assert not lint_errors, lint_errors

    # 3. prompt_batch.check_batch -> 0 errors (PBG01-PBG06 with NAR deferred_narration & mixed voice_references!)
    batch_findings = prompt_batch.check_batch(rows, [side], "9.0", project=tmp_path)
    batch_errors = [f for f in batch_findings if f["severity"] == "error"]
    assert not batch_errors, batch_errors

    # 4. refplan_check -> 0 errors (RP0-RP9)
    rp_findings = refplan_check.check_refplan(rp, side, rows, project=tmp_path, prompt=vpr_txt)
    rp_errors = [f for f in rp_findings if f["severity"] == "error"]
    assert not rp_errors, rp_errors

    # 5. Bridge pre -> pro + generation_manifest freeze & compile-state
    rc_pre, pre_res = p2pro.project_pre_to_pro(tmp_path, force=True)
    assert rc_pre == 0, pre_res
    bman_path = tmp_path / "06_prompt/batch-manifest.json"
    bman_path.write_text(
        json.dumps({
            "runtime_s": 9.0,
            "index": "04_board/index.csv",
            "packets": [{
                "gen": "GEN-01",
                "prompt": "06_prompt/VPR-01.md",
                "map": "06_prompt/VPR-01.map.json",
                "refplan": "06_prompt/VPR-01.refplan.json",
            }],
        }, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    gmf_doc = gm.freeze_gmf(tmp_path, bman_path, force=True)
    assert gmf_doc["ok"] is True, gmf_doc
    gmf_state = gm.compile_state(tmp_path)
    assert len(gmf_state.batch.clips) == 1, gmf_state
    assert gmf_state.batch.clips[0].audio_path == "native"
    assert gmf_state.batch.clips[0].audio_required is True

    # 6. Synthesize 9s 2-voice take: 0-3s = 140Hz (CHR-01), 3-6s = 245Hz (CHR-02), 6-9s = 80Hz ambience under NAR
    take_mp4 = tmp_path / "07_takes/GEN-01.mp4"
    subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-v", "error", "-y",
            "-f", "lavfi", "-i", "color=c=black:s=320x180:r=24:d=9",
            "-f", "lavfi", "-i",
            "aevalsrc=if(lt(t\\,3)\\,0.4*sin(2*PI*140*t)+0.2*sin(2*PI*280*t)\\,"
            "if(lt(t\\,6)\\,0.4*sin(2*PI*245*t)+0.2*sin(2*PI*490*t)\\,"
            "0.15*sin(2*PI*85*t))):s=48000:d=9",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-ar", "48000", "-ac", "1", "-shortest", str(take_mp4),
        ],
        check=True,
    )
    ev = ecv.extract_for_project(tmp_path)
    assert ev["ok"] is True, ev
    assert "CHR-01" not in ev["characters"]
    assert "CHR-02" in ev["characters"]
    c2 = ev["characters"]["CHR-02"]
    assert 2.7 <= c2["duration_s"] <= 3.3, c2
    assert c2["median_f0_hz"] is not None and 220.0 <= c2["median_f0_hz"] <= 270.0, c2

    # 7. Bridge pro -> post binds CHR-02 extracted WAV to NAR(CHR-02) Fish Audio clone
    (tmp_path / "production-ledger.json").write_text(
        json.dumps({"production": {"batch": {"id": "E2EQA", "revision": 1, "scope_revision": "s1", "clips": []}}}),
        encoding="utf-8",
    )
    _, post_res = p2post.project_pro_to_post(tmp_path, allow_draft=True)
    nar_seg = post_res["narration_plan"]["segments"][0]
    assert nar_seg["dialogue_id"] == "D003"
    assert nar_seg["character_voice_id"] == "CHR-02"
    assert nar_seg["voice_ref"] == c2["canonical_wav"]
    assert nar_seg["backend"] == "fish-audio"
    assert nar_seg["mode"] == "voice_clone"

    # 8. Nested delivery bundle check (.mov master + .mp4 variant + mute bug detection)
    bundle_master = tmp_path / "09_delivery/bundle_v1/master"
    bundle_vars = tmp_path / "09_delivery/bundle_v1/variants"
    bundle_master.mkdir(parents=True)
    bundle_vars.mkdir(parents=True)
    master_mov = bundle_master / "master.mov"
    reels_mp4 = bundle_vars / "reels.mp4"
    for out_p, codec_a in ((master_mov, "pcm_s16le"), (reels_mp4, "aac")):
        subprocess.run(
            [
                "ffmpeg", "-hide_banner", "-v", "error", "-y",
                "-f", "lavfi", "-i", "color=c=black:s=320x180:r=24:d=2",
                "-f", "lavfi", "-i", "aevalsrc=0.3*sin(2*PI*220*t):s=48000:d=2",
                "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                "-c:a", codec_a, "-shortest", str(out_p),
            ],
            check=True,
        )
    chk_ok = nsv.check_project(tmp_path, stage="post", require_videos=True)
    assert chk_ok["ok"] is True, chk_ok
    assert chk_ok["videos_checked"] == 2

    # Inject a mute nested variant -> NSV01 caught!
    mute_var = bundle_vars / "mute_bug.mp4"
    subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-v", "error", "-y",
            "-f", "lavfi", "-i", "color=c=black:s=320x180:r=24:d=2",
            "-an", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(mute_var),
        ],
        check=True,
    )
    chk_bad = nsv.check_project(tmp_path, stage="post", require_videos=True)
    assert chk_bad["ok"] is False
    assert any(f["code"] == "NSV01" and "mute_bug.mp4" in f["target"] for f in chk_bad["findings"])

    # Empty stage with require_videos=True -> NSV01 error
    empty_proj = tmp_path / "empty_proj"
    (empty_proj / "09_delivery").mkdir(parents=True)
    chk_empty = nsv.check_project(empty_proj, stage="post", require_videos=True)
    assert chk_empty["ok"] is False
    assert any(f["code"] == "NSV01" for f in chk_empty["findings"])
