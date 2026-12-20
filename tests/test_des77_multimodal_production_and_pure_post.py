"""Comprehensive end-to-end tests for DES-77:
Multimodal AI Production Consolidation & Pure Postproduction Boundary.

Covers:
  - Pre: MPR ace_music + pre:board duration + vocal OST, VPC07 case sensitivity,
    credit_estimate AP-MUS & bundle, CanvasGraph music_rhythm_ref & t2v voice-ref blocking
  - Pro Wave 1: quality.py dead-silence rejection, resolution_policy model_recommended_720p,
    extract_character_voices.py clone readiness & rejected-only skip
  - Pro Wave 2: production_audio_assets.py plan -> prepare -> record -> verify (48kHz stereo WAV, NSV02)
  - Post: project_pro_to_post.py narration_plan precedence, none(...) strip, auto-packed Wave 2 stems,
    cue-sheet.draft.json, clip_audio_paths native fallback; finish_ops.assemble_sequence mixed rates;
    non_silent_video_gate.py corrupt MP4, nested silent_master, 1-sample click, 08_final/09_makingof/.m4v;
    fail-closed AudioRightsGrant / EditAuthority / PostState / Pin / WorkOrder models
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import wave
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

from cp2 import credit_gate  # noqa: E402
from cp2.ledger import Ledger  # noqa: E402
import extract_character_voices as ecv  # noqa: E402
import music_prompt  # noqa: E402
import music_route  # noqa: E402
import non_silent_video_gate as nsv  # noqa: E402
import production_audio_assets as paa  # noqa: E402
import project_pro_to_post as p2post  # noqa: E402
import prompt_lint  # noqa: E402
from postproduction.common import Pin  # noqa: E402
from postproduction.edit_models import AudioRightsGrant, EditAuthority  # noqa: E402
from postproduction.environment.models import Tool  # noqa: E402
from postproduction.errors import ContractError  # noqa: E402
from postproduction.finish_ops import assemble_sequence  # noqa: E402
from postproduction.state_models import PostState  # noqa: E402
from postproduction.work_models import Domain, WorkOrder  # noqa: E402
from production import canvas_graph, quality, resolution_policy  # noqa: E402
from production.models import Pin as ProdPin  # noqa: E402


def _ffmpeg() -> str:
    ff = shutil.which("ffmpeg")
    if not ff:
        pytest.skip("ffmpeg not available")
    return ff


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _make_wav(path: Path, *, freq: float = 440.0, duration_s: float = 2.0, sr: int = 44100, channels: int = 1, silent: bool = False) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    ff = _ffmpeg()
    src = (
        f"anullsrc=channel_layout={'mono' if channels == 1 else 'stereo'}:sample_rate={sr}"
        if silent
        else f"sine=frequency={freq}:duration={duration_s}:sample_rate={sr}"
    )
    cmd = [ff, "-hide_banner", "-v", "error", "-y", "-f", "lavfi", "-i", src]
    if silent:
        cmd += ["-t", str(duration_s)]
    cmd += ["-ac", str(channels), "-c:a", "pcm_s16le", str(path)]
    subprocess.run(cmd, check=True)
    return path


def _make_video(
    path: Path,
    *,
    duration_s: float = 2.0,
    sr: int = 48000,
    channels: int = 2,
    audio_mode: str = "tone",
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    ff = _ffmpeg()
    vsrc = f"color=c=black:s=320x240:r=24:d={duration_s}"
    if audio_mode == "none":
        cmd = [ff, "-hide_banner", "-v", "error", "-y", "-f", "lavfi", "-i", vsrc, "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)]
    elif audio_mode == "silent":
        cl = "mono" if channels == 1 else "stereo"
        cmd = [
            ff, "-hide_banner", "-v", "error", "-y",
            "-f", "lavfi", "-i", vsrc,
            "-f", "lavfi", "-i", f"anullsrc=channel_layout={cl}:sample_rate={sr}",
            "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", str(sr), "-ac", str(channels), str(path),
        ]
    elif audio_mode == "click_silence":
        # 1ms low-level click followed by >99% dead silence (bypasses naive max_volume-only check)
        cmd = [
            ff, "-hide_banner", "-v", "error", "-y",
            "-f", "lavfi", "-i", vsrc,
            "-f", "lavfi", "-i", f"aevalsrc=if(lt(t\\,0.001)\\,0.05\\,0):s={sr}:d={duration_s}",
            "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", str(sr), "-ac", str(channels), str(path),
        ]
    else:
        cmd = [
            ff, "-hide_banner", "-v", "error", "-y",
            "-f", "lavfi", "-i", vsrc,
            "-f", "lavfi", "-i", f"sine=frequency=330:duration={duration_s}:sample_rate={sr}",
            "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", str(sr), "-ac", str(channels), str(path),
        ]
    subprocess.run(cmd, check=True)
    return path


def _make_dummy_pin(root: Path, rel: str, pin_id: str, content: bytes = b"ok\n") -> Pin:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(content)
    return Pin(id=pin_id, version="1", path=rel, sha256=_sha256(p))


def test_pre_music_prompt_ace_music_and_vpc07(tmp_path: Path) -> None:
    brief = {
        "format": "music-prompt-brief/1",
        "mus_id": "MUS-01@v1",
        "role": "theme",
        "target_duration_s": {"value": 30.0, "source": "pre:board:index.csv"},
        "spec": {
            "function": "build nocturnal mystery tension",
            "genre": "cinematic electronic",
            "instruments": ["synth bass", "piano"],
            "tempo_bpm": 110,
            "dynamics": "gradual swell to steady pulse",
            "ending": "clean_tail",
        },
        "edit_plan": {"strategy": "trim_and_fade"},
        "vocal": {"language": "en", "lyrics": "Shadow falls over Seoul"},
        "providers": {},
    }
    brief["providers"]["ace_music"] = music_prompt.render_ace_music_spec(brief)
    findings = music_prompt.lint_mpr(brief, production=True)
    assert not [f for f in findings if f["severity"] == "error"], findings

    # VPC07: lowercase poetic "silent" allowed; explicit uppercase "SILENT" blocked
    side_vpc = {
        "gen": "GEN-01",
        "duration_s": 4.0,
        "aspect": "9:16",
        "non_silent_enforced": True,
        "audio_path": "native",
        "labels": {},
        "shots": [],
        "references": [],
        "voice_references": {},
        "block_markers": {f"B{i}": f"[B{i}]" for i in range(1, 9)},
    }
    ok_prompt = "[B6]\nA figure walks with silent footsteps on wet moss through mist.\n[B7]\n<soft footsteps on damp moss>\n"
    bad_prompt = "[B6]\nWide shot of alley. SILENT. Nobody speaks.\n[B7]\nno audio\n"
    ok_codes = {f["code"] for f in prompt_lint.lint("VPR", ok_prompt, side_vpc, tmp_path)}
    bad_codes = {f["code"] for f in prompt_lint.lint("VPR", bad_prompt, side_vpc, tmp_path)}
    assert "VPC07" not in ok_codes
    assert "VPC07" in bad_codes

    # AP-MUS gate & bundle summary
    assert "AP-MUS" in credit_gate.GATES
    rep = credit_gate.build_report(tmp_path, gate="AP-MUS", model="ace-music", credits_per_clip=2.0, price_source="manual", unit="credits")
    credit_gate.write_report(tmp_path, rep)
    bundle = credit_gate.build_bundle_summary(tmp_path)
    assert "AP-MUS" in bundle["gates"]


def test_canvas_graph_music_rhythm_and_t2v_blocking(tmp_path: Path) -> None:
    pdir = tmp_path / "06_prompt"
    pdir.mkdir(parents=True)
    batch = {
        "batch_id": "CG-TEST",
        "target_model": "seedance-2.6",
        "packets": [
            {"gen": "GEN-01", "map": "06_prompt/VPR-01.map.json", "refplan": "06_prompt/VPR-01.refplan.json"},
            {"gen": "GEN-02", "map": "06_prompt/VPR-02.map.json", "refplan": "06_prompt/VPR-02.refplan.json"},
        ],
    }
    (pdir / "batch.json").write_text(json.dumps(batch), encoding="utf-8")
    (pdir / "VPR-01.map.json").write_text(json.dumps({"generation_mode": "r2v"}), encoding="utf-8")
    (pdir / "VPR-01.refplan.json").write_text(
        json.dumps({
            "mode": "r2v",
            "elements": [
                {"delivery": "reference", "role": "music_rhythm_ref", "asset": "REF-MUS-01@v1", "element": "Rhythm"},
                {"delivery": "reference", "role": "voice_sample", "asset": "REF-CHR-01-voice@v1", "element": "Voice"},
            ],
        }),
        encoding="utf-8",
    )
    (pdir / "VPR-02.map.json").write_text(
        json.dumps({
            "generation_mode": "t2v",
            "voice_references": {"CHR-01": {"ref": "REF-CHR-01-voice@v1", "kind": "voice_sample"}},
        }),
        encoding="utf-8",
    )
    (pdir / "VPR-02.refplan.json").write_text(
        json.dumps({
            "mode": "t2v",
            "elements": [
                {"delivery": "reference", "role": "music_rhythm_ref", "asset": "REF-MUS-01@v1", "element": "Rhythm"},
            ],
        }),
        encoding="utf-8",
    )

    g = canvas_graph.build_canvas_graph(tmp_path, host="dreamina_canvas", target_model="seedance-2.6")
    by_title = {n.title: n for n in g.nodes}
    assert by_title["Rhythm"].modality == "audio"
    assert by_title["Voice"].modality == "audio"
    assert any(e.target == "vid_gen_01" for e in g.edges)
    assert not any(e.target == "vid_gen_02" for e in g.edges)


def test_pro_wave1_resolution_quality_and_voice_extract(tmp_path: Path) -> None:
    # resolution_policy accepts model_recommended_720p
    assert "model_native_min_720p" in resolution_policy.RESOLUTION_EXCEPTIONS
    assert "multishot_consistency" in resolution_policy.RESOLUTION_EXCEPTIONS
    spec = resolution_policy.select_production_generation_spec(
        supports_draft=False,
        supported_resolutions=("720p", "1080p"),
        recommended_resolution="720p",
    )
    assert spec["resolution"] == "720p"
    assert spec["policy"] == "model_recommended_720p"

    # quality.py measures dead-silent (-inf -> -120.0) vs audible audio peak
    silent_mp4 = _make_video(tmp_path / "silent.mp4", duration_s=1.0, audio_mode="silent")
    tone_mp4 = _make_video(tmp_path / "tone.mp4", duration_s=1.0, audio_mode="tone")
    sil_pin = ProdPin(id="t-sil", version="1", path="silent.mp4", sha256=_sha256(silent_mp4))
    tone_pin = ProdPin(id="t-tone", version="1", path="tone.mp4", sha256=_sha256(tone_mp4))
    sil_peak = quality.measure_audio_peak_db(tmp_path, sil_pin)
    tone_peak = quality.measure_audio_peak_db(tmp_path, tone_pin)
    assert sil_peak is not None and sil_peak <= -55.0
    assert tone_peak is not None and tone_peak > -30.0

    # extract_character_voices skips rejected-only clips and validates ready_for_fish_audio_clone
    proj = tmp_path / "ev_proj"
    (proj / "04_board").mkdir(parents=True)
    (proj / "06_prompt").mkdir(parents=True)
    (proj / "07_takes").mkdir(parents=True)
    clip_good = _make_video(proj / "07_takes/c1.mp4", duration_s=2.0, audio_mode="tone")
    clip_rej = _make_video(proj / "07_takes/GEN-02.mp4", duration_s=2.0, audio_mode="tone")
    clip_short = _make_video(proj / "07_takes/c_short.mp4", duration_s=0.4, audio_mode="tone")
    for idx, (gen_id, cut_id, spk, dur) in enumerate(
        (("GEN-01", "S01-C01", "CHR-01", 2.0), ("GEN-02", "S01-C02", "CHR-02", 2.0), ("GEN-03", "S01-C03", "CHR-03", 0.4)),
        1,
    ):
        (proj / f"06_prompt/VPR-{idx:02d}.map.json").write_text(
            json.dumps({
                "gen": gen_id,
                "audio_path": "native",
                "shots": [{
                    "cut": cut_id,
                    "cut_audio_path": "native",
                    "t": [0.0, dur],
                    "segments": [{"dialogue": [f"D{idx:03d}"], "speaker": spk, "t": [0.0, dur]}],
                }],
            }),
            encoding="utf-8",
        )
    ledger = {
        "production": {
            "batch": {
                "id": "EV-TEST",
                "clips": [
                    {
                        "id": "GEN-01",
                        "cuts": ["S01-C01"],
                        "shots": ["S01-C01"],
                        "speakers": ["CHR-01"],
                        "unreferenced_native_voices": ["CHR-01"],
                        "audio_path": "native",
                    },
                    {
                        "id": "GEN-02",
                        "cuts": ["S01-C02"],
                        "shots": ["S01-C02"],
                        "speakers": ["CHR-02"],
                        "unreferenced_native_voices": ["CHR-02"],
                        "audio_path": "native",
                    },
                    {
                        "id": "GEN-03",
                        "cuts": ["S01-C03"],
                        "shots": ["S01-C03"],
                        "speakers": ["CHR-03"],
                        "unreferenced_native_voices": ["CHR-03"],
                        "audio_path": "native",
                    },
                ],
            },
            "selections": [
                {"valid": True, "review": {"verdict": "accepted"}, "take": {"clip_id": "GEN-01", "asset": {"path": "07_takes/c1.mp4"}}},
                {"valid": True, "review": {"verdict": "rejected"}, "take": {"clip_id": "GEN-02", "asset": {"path": "07_takes/GEN-02.mp4"}}},
                {"valid": True, "review": {"verdict": "accepted"}, "take": {"clip_id": "GEN-03", "asset": {"path": "07_takes/c_short.mp4"}}},
            ],
        }
    }
    (proj / "production-ledger.json").write_text(json.dumps(ledger), encoding="utf-8")
    ev = ecv.extract_for_project(proj)
    assert "CHR-01" in ev["characters"]
    assert ev["characters"]["CHR-01"]["ready_for_fish_audio_clone"] is True
    assert "CHR-02" not in ev["characters"]  # rejected-only clip skipped
    if "CHR-03" in ev["characters"]:
        assert ev["characters"]["CHR-03"]["ready_for_fish_audio_clone"] is False
    assert ecv.verify_manifest(proj)["ok"]
    assert clip_good.is_file() and clip_rej.is_file() and clip_short.is_file()


def test_pro_wave2_production_audio_assets_lifecycle(tmp_path: Path) -> None:
    proj = tmp_path / "audio_proj"
    (proj / "04_board").mkdir(parents=True)
    (proj / "06_prompt").mkdir(parents=True)
    (proj / "04_board/index-header.json").write_text(json.dumps({"runtime_s": 12.0}), encoding="utf-8")
    (proj / "06_prompt/narration-plan-v1.json").write_text(
        json.dumps({
            "segments": [
                {"dialogue_id": "D001", "cut": "S01-C01", "speaker": "NAR", "text": "어두운 밤이었다.", "backend": "typecast"}
            ]
        }),
        encoding="utf-8",
    )
    mpr_doc = {
        "format": "music-prompt-brief/1",
        "mus_id": "MUS-01@v1",
        "role": "theme",
        "target_duration_s": {"value": None, "source": "unset"},
        "spec": {
            "function": "underscore noir tension",
            "genre": "noir electronic",
            "instruments": ["upright bass", "muted piano"],
            "tempo_bpm": 92,
            "dynamics": "low restrained pulse",
            "ending": "clean_tail",
        },
        "edit_plan": {"strategy": "trim_and_fade"},
        "vocal": "none",
        "providers": {},
    }
    mpr_doc["providers"]["ace_music"] = music_prompt.render_ace_music_spec(mpr_doc)
    (proj / "06_prompt/MPR-01.map.json").write_text(json.dumps(mpr_doc), encoding="utf-8")
    mus_md = proj / "MUS-01.md"
    mus_md.write_text("# music design\n", encoding="utf-8")
    Ledger.load(proj).register("MUS-01", mus_md, 1, [], enforce_stage=False)
    (proj / "06_prompt/SPR-01.map.json").write_text(
        json.dumps({"sfx_id": "SFX-01", "cut": "S01-C01", "backend": "fish-audio", "prompt": "rain on window", "duration_s": 2.0}),
        encoding="utf-8",
    )

    manifest = paa.plan_audio_assets(proj)
    assert len(manifest["voice_jobs"]) == 1
    assert len(manifest["music_jobs"]) == 1
    assert manifest["music_jobs"][0]["target_duration_s"] == 12.0
    assert len(manifest["sfx_jobs"]) == 1

    music_route.approve_plan(proj, "AP-MUS approved for test")
    prep = paa.prepare_audio_assets(proj, approval_statement="AP-AUD approved for test")
    assert prep["ok"], prep
    assert prep["prepared"]["voice"]
    assert prep["prepared"]["music"]
    assert prep["prepared"]["sfx"]

    # Record 44.1kHz mono VO and 32kHz mono MX -> normalized to 48kHz stereo WAV
    vo_src = _make_wav(tmp_path / "vo_44k.wav", freq=260.0, duration_s=1.5, sr=44100, channels=1)
    mx_src = _make_wav(tmp_path / "mx_32k.wav", freq=180.0, duration_s=2.0, sr=32000, channels=1)
    fx_src = _make_wav(tmp_path / "fx_48k.wav", freq=600.0, duration_s=1.0, sr=48000, channels=2)
    vo_entry = paa.record_audio_stem(proj, stem_id="VO-D001", role="VO", src_file=vo_src, cut="S01-C01", provider="typecast")
    mx_entry = paa.record_audio_stem(proj, stem_id="MX-01", role="MX", src_file=mx_src, cue_id="MUS-01", provider="ace-music")
    paa.record_audio_stem(proj, stem_id="FX-01", role="FX", src_file=fx_src, cut="S01-C01", provider="fish-audio")
    assert vo_entry["sample_rate"] == 48000 and vo_entry["channels"] == 2
    assert mx_entry["sample_rate"] == 48000 and mx_entry["channels"] == 2

    # Silent WAV rejected with NSV02
    sil_src = _make_wav(tmp_path / "sil.wav", duration_s=1.0, sr=48000, channels=2, silent=True)
    with pytest.raises(ValueError, match="NSV02"):
        paa.record_audio_stem(proj, stem_id="FX-SIL", role="FX", src_file=sil_src)

    assert paa.verify_audio_assets(proj)["ok"]


def test_post_handoff_precedence_wave2_stems_and_cue_sheet(tmp_path: Path) -> None:
    proj = tmp_path / "post_handoff"
    (proj / "06_prompt").mkdir(parents=True)
    (proj / "07_takes/extracted_voices").mkdir(parents=True)
    (proj / "09_delivery").mkdir(parents=True)

    ledger = {
        "production": {
            "batch": {
                "id": "P2P-77",
                "clips": [{"id": "GEN-01", "has_speech": True}],  # no cut_audio_path -> fallback native
            },
            "selections": [],
        }
    }
    (proj / "production-ledger.json").write_text(json.dumps(ledger), encoding="utf-8")
    (proj / "production-source-map-v1.json").write_text(
        json.dumps({
            "audio_path": "native",
            "narration_plan": {"segments": [{"dialogue_id": "STALE", "text": "stale"}]},
        }),
        encoding="utf-8",
    )
    (proj / "06_prompt/narration-plan-v1.json").write_text(
        json.dumps({
            "segments": [
                {"dialogue_id": "FRESH-1", "speaker": "NAR(CHR-01)", "text": "fresh", "voice_ref": "none(unreferenced)"},
                {"dialogue_id": "FRESH-2", "speaker": "NAR(CHR-02)", "text": "not ready", "voice_ref": None},
            ]
        }),
        encoding="utf-8",
    )
    (proj / "07_takes/extracted_voices/extracted-character-voices-v1.json").write_text(
        json.dumps({
            "characters": {
                "CHR-01": {"canonical_wav": "07_takes/extracted_voices/CHR-01.wav", "sha256": "a" * 64, "ready_for_fish_audio_clone": True},
                "CHR-02": {"canonical_wav": "07_takes/extracted_voices/CHR-02.wav", "sha256": "b" * 64, "ready_for_fish_audio_clone": False},
            }
        }),
        encoding="utf-8",
    )
    # Record VO, MX, FX Wave 2 stems
    paa.record_audio_stem(proj, stem_id="VO-FRESH-1", role="VO", src_file=_make_wav(tmp_path / "vo.wav", sr=48000, channels=2))
    paa.record_audio_stem(proj, stem_id="MX-THEME", role="MX", src_file=_make_wav(tmp_path / "mx.wav", sr=48000, channels=2), cue_id="CUE-01", provider="ace-music")
    paa.record_audio_stem(proj, stem_id="FX-RAIN", role="FX", src_file=_make_wav(tmp_path / "fx.wav", sr=48000, channels=2))

    code, res = p2post.project_pro_to_post(proj, allow_draft=True)
    assert code in (0, 1)
    assert res["request"]["clip_audio_paths"][0]["audio_path"] == "native"

    # Assembled narration-plan-v1.json wins over stale source_map
    segs = res["narration_plan"]["segments"]
    assert segs[0]["dialogue_id"] == "FRESH-1"
    assert segs[0]["voice_ref"] == "07_takes/extracted_voices/CHR-01.wav"  # none(...) stripped & bound
    assert segs[1]["voice_ref"] is None  # ready_for_fish_audio_clone=False skipped

    # post-intake-request-v1.json includes Wave 2 stems
    req_on_disk = json.loads((proj / "post-intake-request-v1.json").read_text(encoding="utf-8"))
    stem_ids = {s["id"] for s in req_on_disk["stems"]}
    assert {"VO-FRESH-1", "MX-THEME", "FX-RAIN"}.issubset(stem_ids)

    # cue-sheet.draft.json created for MX stem
    cs_path = proj / "09_delivery/cue-sheet.draft.json"
    assert cs_path.is_file()
    cs = json.loads(cs_path.read_text(encoding="utf-8"))
    assert cs["status"] == "draft_unapproved"
    assert cs["cues"][0]["stem_id"] == "MX-THEME"
    assert cs["cues"][0]["content_id_status"] == "unknown"


def test_post_assemble_sequence_and_non_silent_gate(tmp_path: Path) -> None:
    c32 = _make_video(tmp_path / "c32.mp4", duration_s=1.0, sr=32000, channels=1, audio_mode="tone")
    c48 = _make_video(tmp_path / "c48.mp4", duration_s=1.0, sr=48000, channels=2, audio_mode="tone")
    joined = tmp_path / "joined.mp4"
    assemble_sequence((c32, c48), joined, transitions=("hard_cut",), fps=24, audio_crossfade_s=0.04, sample_rate=48000)
    assert joined.is_file()
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=sample_rate,channels", "-of", "json", str(joined)],
        capture_output=True, text=True, check=True,
    )
    st = json.loads(probe.stdout)["streams"][0]
    assert int(st["sample_rate"]) == 48000
    assert int(st["channels"]) == 2

    # non_silent_video_gate catches corrupt MP4, click+silence, nested silent_master, 08_final, 09_makingof, .m4v, payload
    proj = tmp_path / "nsv_proj"
    for d in ("06_prompt", "08_post", "08_final", "09_delivery", "09_makingof"):
        (proj / d).mkdir(parents=True)
    (proj / "08_post/corrupt.mp4").write_bytes(b"")
    _make_video(proj / "08_final/final_mute.mp4", duration_s=1.0, audio_mode="none")
    _make_video(proj / "09_makingof/bts.m4v", duration_s=1.0, audio_mode="none")
    _make_video(proj / "09_delivery/click.mp4", duration_s=3.0, audio_mode="click_silence")
    (proj / "08_post/cfg.json").write_text(
        json.dumps({"nested": {"mix_mode": "silent_master"}, "encode": {"audio_policy": "insert_silence"}}),
        encoding="utf-8",
    )
    (proj / "06_prompt/VPR-01.payload.json").write_text(
        json.dumps({"prompt": "Wide shot of street.", "provider_params": {"generate_audio": False}}),
        encoding="utf-8",
    )
    res = nsv.check_project(proj, stage="all")
    assert not res["ok"]
    targets_by_code = {(f["code"], Path(f["target"]).name) for f in res["findings"]}
    assert ("NSV01", "corrupt.mp4") in targets_by_code
    assert ("NSV01", "final_mute.mp4") in targets_by_code
    assert ("NSV01", "bts.m4v") in targets_by_code
    assert ("NSV02", "click.mp4") in targets_by_code
    assert ("NSV03", "VPR-01.payload.json") in targets_by_code
    nsv03_msgs = " ".join(f["message"] for f in res["findings"] if f["code"] == "NSV03")
    assert "silent_master" in nsv03_msgs
    assert "insert_silence" in nsv03_msgs


def test_post_fail_closed_models(tmp_path: Path) -> None:
    asset = _make_dummy_pin(tmp_path, "stems/mx.wav", "MX-1", b"RIFF")
    ev = _make_dummy_pin(tmp_path, "ev/lic.txt", "LIC-1", b"license")
    g1 = AudioRightsGrant(id="G1", stem_id="MX-1", asset=asset, license_evidence=ev)
    assert g1.content_id_status == "unknown"

    g2_dup_stem = AudioRightsGrant(id="G2", stem_id="MX-1", asset=asset, license_evidence=ev)
    dig = "a" * 64
    with pytest.raises((ContractError, ValueError), match="duplicate audio_grant stem_id"):
        EditAuthority(
            id="AUTH-1",
            project_id="P1",
            receiver="post",
            handoff_digest=dig,
            scope_revision="1",
            brief_digest=dig,
            profile_digest=dig,
            evidence=ev,
            audio_grants=(g1, g2_dup_stem),
        )

    # Pin rejects ".", "./", "sub/", "a/./b", "a//b"
    for bad_rel in ("./", "sub/", "a/./b", "a//b", "."):
        with pytest.raises((ContractError, ValueError)):
            Pin.relative_path(bad_rel)
        with pytest.raises((ContractError, ValueError)):
            WorkOrder(
                id="WO-1",
                domain=Domain.ENVIRONMENT,
                branch="main",
                backend=Tool.FILMCRAFT,
                source_refs=(),
                output=bad_rel,
            )

    # PostState schema carries unique_audio_grants validator and rejects duplicate stem_id
    assert hasattr(PostState, "unique_audio_grants")
    ex_state_path = ROOT / "video-postproduction-skills" / "examples" / "state.json"
    if ex_state_path.is_file():
        st_data = json.loads(ex_state_path.read_text(encoding="utf-8"))
        st_data["audio_grants"] = [g1.model_dump(mode="json"), g2_dup_stem.model_dump(mode="json")]
        with pytest.raises((ContractError, ValueError), match="duplicate audio_grant stem_id"):
            PostState.model_validate(st_data)
