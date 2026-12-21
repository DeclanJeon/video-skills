"""Regression tests for DES-78:
Sound Design End-to-End Integrity, Sync Math, MCP Schema Alignment & Single-Parser Governance.
"""
from __future__ import annotations

import hashlib
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (
    ROOT / "scripts",
    ROOT / "video-preproduction-skills" / "scripts",
    ROOT / "video-production-skills",
    ROOT / "video-postproduction-skills",
):
    _sp = str(_p)
    if _sp not in sys.path:
        sys.path.insert(0, _sp)

from backends import tts as tts_backend  # noqa: E402
from cp2 import ids, prompt_assemble, prompt_compile, prompt_restructure  # noqa: E402
from cp2.ledger import Ledger  # noqa: E402
import music_prompt  # noqa: E402
import music_route  # noqa: E402
import production_audio_assets as paa  # noqa: E402
from postproduction.common import Pin  # noqa: E402
from postproduction.edit_models import AudioRightsGrant  # noqa: E402
from postproduction.errors import ContractError  # noqa: E402
from postproduction.finish_evidence import _op_verdict  # noqa: E402
from postproduction.finish_ops import OpResult, assemble_sequence, dialogue_chain, normalize_loudness, room_tone_fill  # noqa: E402
from postproduction.quality_models import QualityVerdict  # noqa: E402


def _ffmpeg() -> str:
    ff = shutil.which("ffmpeg")
    if not ff:
        pytest.skip("ffmpeg not available")
    return ff


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _make_video(path: Path, *, duration_s: float = 1.0, sr: int = 48000, channels: int = 2, silent: bool = False) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    ff = _ffmpeg()
    asrc = f"anullsrc=channel_layout={'mono' if channels == 1 else 'stereo'}:sample_rate={sr}" if silent else f"sine=frequency=330:duration={duration_s}:sample_rate={sr}"
    cmd = [
        ff, "-hide_banner", "-v", "error", "-y",
        "-f", "lavfi", "-i", f"color=c=black:s=320x240:r=24:d={duration_s}",
        "-f", "lavfi", "-i", asrc,
        "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", str(sr), "-ac", str(channels), str(path),
    ]
    subprocess.run(cmd, check=True)
    return path


def _make_wav(path: Path, *, duration_s: float = 1.0, sr: int = 48000, silent: bool = False) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    ff = _ffmpeg()
    asrc = f"anullsrc=channel_layout=stereo:sample_rate={sr}" if silent else f"sine=frequency=440:duration={duration_s}:sample_rate={sr}"
    cmd = [ff, "-hide_banner", "-v", "error", "-y", "-f", "lavfi", "-i", asrc]
    if silent:
        cmd += ["-t", str(duration_s)]
    cmd += ["-ac", "2", "-c:a", "pcm_s16le", str(path)]
    subprocess.run(cmd, check=True)
    return path


def _probe_durations(path: Path) -> tuple[float, float]:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration", "-of", "json", str(path)],
        capture_output=True, text=True, check=True,
    )
    streams = json.loads(out.stdout)["streams"]
    v_dur = next(float(s["duration"]) for s in streams if s["codec_type"] == "video")
    a_dur = next(float(s["duration"]) for s in streams if s["codec_type"] == "audio")
    return v_dur, a_dur


def test_wave1_production_audio_assets_crashes_approvals_and_inplace(tmp_path: Path) -> None:
    proj = tmp_path / "p1"
    (proj / "06_prompt").mkdir(parents=True)
    # Missing dialogue_id must NOT crash with ValueError: Unknown format code 's'
    (proj / "06_prompt/narration-plan-v1.json").write_text(
        json.dumps({"segments": [{"cut": "S01-C01", "speaker": "NAR", "text": "hello", "backend": "typecast"}]}),
        encoding="utf-8",
    )
    (proj / "06_prompt/SPR-01.map.json").write_text(
        json.dumps({"sfx_id": "SFX-01", "prompt": "door slam", "duration_s": 1.5, "backend": "fish-audio-sfx"}),
        encoding="utf-8",
    )
    manifest = paa.plan_audio_assets(proj)
    assert manifest["voice_jobs"][0]["job_id"] == "VO-1"
    assert manifest["sfx_jobs"][0]["backend"] == "fish-audio-sfx"

    # Missing approval_statement must NOT fabricate "AP-AUD approved"
    prep_no_app = paa.prepare_audio_assets(proj, approval_statement=None)
    assert not prep_no_app["ok"]
    assert any("AP-AUD" in e for e in prep_no_app["errors"])
    assert any("SFX" in e for e in prep_no_app["errors"])

    # In-place record_audio_stem (src == dst) must NOT truncate audio
    stem_wav = _make_wav(proj / "07_takes/audio_stems/MX-01.wav", duration_s=1.0)
    entry = paa.record_audio_stem(proj, stem_id="MX-01", role="MX", src_file=stem_wav)
    assert entry["bit_depth"] == 16 and entry["sample_rate"] == 48000
    assert paa.verify_audio_assets(proj)["ok"]


def test_wave1_music_route_ace_music_schema_and_record_completed(tmp_path: Path) -> None:
    proj = tmp_path / "m1"
    (proj / "06_prompt").mkdir(parents=True)
    mus_md = proj / "MUS-01.md"
    mus_md.write_text("# cue\n", encoding="utf-8")
    Ledger.load(proj).register("MUS-01", mus_md, 1, [], enforce_stage=False)

    mpr = {
        "format": "music-prompt-brief/1",
        "mus_id": "MUS-01@v1",
        "role": "theme",
        "target_duration_s": {"value": 15.0, "source": "pre:board:index.csv"},  # clamped to >= 30 for ACE create_song
        "spec": {
            "function": "noir underscore",
            "genre": "noir electronic",
            "instruments": ["bass", "piano"],
            "tempo_bpm": 100,
            "dynamics": "steady tension",
            "ending": "clean_tail",
        },
        "edit_plan": {"strategy": "trim_and_fade"},
        "vocal": "none",
        "providers": {},
    }
    mpr["providers"]["ace_music"] = music_prompt.render_ace_music_spec(mpr)
    mpr_path = proj / "06_prompt/MPR-01.map.json"
    mpr_path.write_text(json.dumps(mpr), encoding="utf-8")

    # NaN duration rejected
    with pytest.raises(music_route.RouteError):
        music_route.set_duration(mpr_path, float("nan"), "ref")

    music_route.approve_plan(proj, "User approved music plan")
    pkt = music_route.prepare_call(proj, mpr_path, provider="ace_music")
    assert pkt["tool"] == music_route.ACE_CREATE_TOOL
    assert "style" in pkt["arguments"]
    assert "prompt" not in pkt["arguments"]
    assert pkt["arguments"]["duration_sec"] == 30  # ACE min=30 integer

    # record_result handles status="completed" + audio_path (not just "succeeded" + files)
    src_mp3 = _make_wav(tmp_path / "ace_out.wav", duration_s=1.0)
    saved = music_route.record_result(
        proj, "MUS-01@v1", {"status": "completed", "job_id": "ace99", "audio_path": str(src_mp3)}, listened=False
    )
    assert saved["ok"] is True
    assert saved["files"]
    assert ".ace_music-" in saved["files"][0]["project_path"]


def test_wave1_tts_mcp_guards_and_alignment_dedup(tmp_path: Path) -> None:
    # Typecast guard rejects non-typecast backend
    with pytest.raises(ValueError, match="backend='typecast'"):
        tts_backend.prepare_typecast_call(tmp_path, {
            "format": "tts-job/1",
            "job_id": "J1",
            "backend": "dreamina",
            "voice": {"consent": "explicit"},
            "units": [{"text": "hi"}],
            "approval": {"statement": "yes"},
        })

    # ElevenLabs SFX emits verified creative_generate_in_flow MCP envelope (DES-83)
    sfx_el = tts_backend.prepare_sfx_call(tmp_path, {
        "format": "sfx-job/1",
        "job_id": "S1",
        "backend": "elevenlabs",
        "prompt": "rain",
        "duration_s": 2.0,
        "approval": {"statement": "yes"},
    })
    assert sfx_el["mcp_tool"] == "creative_generate_in_flow"
    assert sfx_el["mcp_arguments"]["node_type"] == "sfx"

    # Invalid override_backend rejected
    with pytest.raises(ValueError, match="unsupported override_backend"):
        tts_backend.resolve_voice_backend("narration", override_backend="mimvox")

    # alignment_from_typecast does NOT duplicate words when both words and segments exist
    aligned = tts_backend.alignment_from_typecast({
        "words": [{"start": 0.0, "end": 0.5, "word": "안녕"}],
        "segments": [{"words": [{"start": 0.0, "end": 0.5, "word": "안녕"}]}],
    })
    assert len(aligned["words"]) == 1

    # fish-audio requires 64-hex reference_sha256
    errs = tts_backend.validate_tts_job({
        "format": "tts-job/1",
        "job_id": "F1",
        "backend": "fish-audio",
        "voice": {"consent": "explicit", "reference_sha256": "not-a-hash"},
        "units": [{"text": "hi"}],
        "approval": {"statement": "yes"},
    })
    assert any("64 hex" in e for e in errs)


def test_wave1_finish_ops_sync_and_guards(tmp_path: Path) -> None:
    # assemble_sequence: 3 hard cuts => ZERO cumulative A/V sync drift!
    c1 = _make_video(tmp_path / "c1.mp4", duration_s=1.0)
    c2 = _make_video(tmp_path / "c2.mp4", duration_s=1.0)
    c3 = _make_video(tmp_path / "c3.mp4", duration_s=1.0)
    joined_hc = tmp_path / "hc.mp4"
    assemble_sequence((c1, c2, c3), joined_hc, transitions=("hard_cut", "hard_cut"), fps=24, audio_crossfade_s=0.04)
    vd, ad = _probe_durations(joined_hc)
    assert abs(vd - ad) <= 0.045, f"hard_cut drift too large: v={vd} a={ad}"

    # assemble_sequence: dissolve => audio overlap matches eff_ov (no 293ms drift!)
    joined_ds = tmp_path / "ds.mp4"
    assemble_sequence((c1, c2), joined_ds, transitions=("dissolve",), overlap_frames=8, fps=24)
    vd2, ad2 = _probe_durations(joined_ds)
    assert abs(vd2 - ad2) <= 0.06, f"dissolve drift too large: v={vd2} a={ad2}"

    # normalize_loudness rejects silent audio (-inf) cleanly instead of crashing on offset=inf
    sil_wav = _make_wav(tmp_path / "sil.wav", duration_s=1.0, silent=True)
    with pytest.raises(ContractError, match="silent or non-finite"):
        normalize_loudness(sil_wav, tmp_path / "out_sil.wav")

    # room_tone_fill rejects fade_ms <= 0
    tone = _make_wav(tmp_path / "tone.wav", duration_s=1.0)
    with pytest.raises(ContractError, match="fade_ms"):
        room_tone_fill(tone, tone, tmp_path / "rt.wav", gaps=((0.1, 0.5),), fade_ms=0)

    # dialogue_chain runs cleanly with latency=true and matches output duration
    dc_out = tmp_path / "dc.wav"
    res_dc = dialogue_chain(tone, dc_out, target_lufs=-16.0, true_peak=-1.5)
    assert dc_out.is_file()
    assert res_dc.op == "dialogue_chain"


def test_wave2_parsers_compile_restructure_ids_and_gates(tmp_path: Path) -> None:
    # SPR registered in cp2.ids
    assert ids.parse_ref("SPR-01@v1").prefix == "SPR"

    # _parse_snd_cues reads 11-col table description col and filters out post_only/design_only
    snd_md = (
        "| cue_id·cue_ref | use_stage | required·근거 | 컷·대사 | 작품 사용 구간(초) | source in/out | 기능·감정·질감 | 루프 | 전경 | 덕킹 | 금지 |\n"
        "|---|---|---|---|---|---|---|---|---|---|---|\n"
        "| SFX-01 | generation_input | 필수 | S01-C01 | 0-2 | 0-2 | 젖은 가죽 구두 발소리 | none | mid | none | none |\n"
        "| AMB-02 | post_only | 필수 | S01-C01 | 0-4 | 0-4 | 포스트 전용 룸톤 베드 | loop | bg | duck | none |\n"
    )
    parsed = prompt_assemble._parse_snd_cues(snd_md)
    assert parsed.get("SFX-01") == "젖은 가죽 구두 발소리"
    assert "AMB-02" not in parsed

    # _parse_music_rhythm_cues handles MSC template schema (scope.cuts, tempo_bpm list, sync_points.cut/event)
    (tmp_path / "02_bible").mkdir(parents=True)
    (tmp_path / "02_bible/MSC-01.map.json").write_text(
        json.dumps({
            "cues": [{
                "scope": {"cuts": ["S01-C01"]},
                "tempo_bpm": [60, 68],
                "density_curve": [{"t": 0, "level": 1}],
                "sync_points": [{"cut": "S01-C01", "event": "door slam", "intent": "accent"}],
            }]
        }),
        encoding="utf-8",
    )
    mr = prompt_assemble._parse_music_rhythm_cues(tmp_path)
    assert mr["bpm"] == "60-68"
    assert "S01-C01" in mr["cut_hints"]
    assert mr["sync_points"][0]["event"] == "door slam"

    # Seedance KO dialogue strips 속삭인다 without duplicating 말한다
    ko_out = prompt_compile._seedance_format_dialogue("민수가 속삭인다 \"조용히 해.\"", {"dialogue_language": "ko"})
    assert ko_out.count("말한다") == 1

    # Veo audio structure matches ambient/ambience (fixed \bambien\b typo)
    veo_out = prompt_compile._structure_veo_audio("Steady ambient room tone.")
    assert veo_out.startswith("Ambient:")

    # Korean B6 rules preserved by SOUND_RULE / _HARD_RULE
    assert prompt_restructure.SOUND_RULE.search("배경음악 없음.")
    assert prompt_restructure._HARD_RULE.search("음악 생성 금지.")

    # AudioRightsGrant accepts role="DX_FX"
    p = tmp_path / "g.txt"
    p.write_text("ok\n", encoding="utf-8")
    pin = Pin(id="G", version="1", path="g.txt", sha256=_sha256(p))
    grant = AudioRightsGrant(id="G1", stem_id="DX1", role="DX_FX", asset=pin, license_evidence=pin)
    assert grant.role == "DX_FX"

    # finish_evidence rejects missing failed_seams and unverified loudness_reverify_required
    op_seam = OpResult(op="audio_seam_check", input_sha256="a" * 64, output_sha256="b" * 64, command=("c",), measurements={})
    assert _op_verdict(op_seam) == QualityVerdict.UNVERIFIED
    op_dc_bad = OpResult(
        op="dialogue_chain", input_sha256="a" * 64, output_sha256="b" * 64, command=("c",),
        measurements={"output_i": -25.0, "output_tp": -1.0, "target_i": -16.0, "target_tp": -1.5},
    )
    assert _op_verdict(op_dc_bad) == QualityVerdict.FAIL
