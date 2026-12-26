"""Executable verification suite for DES-86 postproduction mastering completeness."""
from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess

import pytest
from typer.testing import CliRunner

from conftest import require
from support import fixture

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg absent")
needs_fc = pytest.mark.skipif(shutil.which("filmcraft-cli") is None, reason="FilmCraft CLI absent")


def _make_clip(path: Path, color: str = "0x225588", size: str = "640x360", dur: float = 2.0, freq: int = 440) -> Path:
    subprocess.run([
        "ffmpeg", "-v", "error", "-y",
        "-f", "lavfi", "-i", f"color=c={color}:s={size}:r=24:d={dur}",
        "-f", "lavfi", "-i", f"sine=f={freq}:d={dur}:r=48000",
        "-af", "volume=0.25", "-ac", "2",
        "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-shortest", str(path),
    ], check=True)
    return path


def _make_testsrc(path: Path, size: str = "640x360", dur: float = 2.0, vf_extra: str = "") -> Path:
    vf = "format=yuv420p" + (f",{vf_extra}" if vf_extra else "")
    subprocess.run([
        "ffmpeg", "-v", "error", "-y",
        "-f", "lavfi", "-i", f"testsrc2=s={size}:r=24:d={dur}",
        "-f", "lavfi", "-i", f"sine=f=440:d={dur}:r=48000",
        "-vf", vf, "-af", "volume=0.2", "-ac", "2",
        "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-shortest", str(path),
    ], check=True)
    return path


def _make_wav(path: Path, freq: int = 220, dur: float = 2.0, volume: float = 0.25) -> Path:
    subprocess.run([
        "ffmpeg", "-v", "error", "-y",
        "-f", "lavfi", "-i", f"sine=f={freq}:d={dur}:r=48000",
        "-af", f"volume={volume}", "-ac", "2", "-c:a", "pcm_s24le", str(path),
    ], check=True)
    return path


def _probe_video(path: Path, entries: str = "codec_name,pix_fmt,width,height") -> str:
    return subprocess.run([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", f"stream={entries}", "-of", "csv=p=0", str(path),
    ], capture_output=True, text=True, check=True).stdout.strip()


def _has_audio(path: Path) -> bool:
    out = subprocess.run([
        "ffprobe", "-v", "error", "-select_streams", "a",
        "-show_entries", "stream=index", "-of", "csv=p=0", str(path),
    ], capture_output=True, text=True, check=True).stdout.strip()
    return bool(out)


@needs_ffmpeg
def test_mov_intermediates_use_10bit_prores422hq(tmp_path):
    conform = require("finish_ops", "conform_clip")
    assemble = require("finish_ops", "assemble_sequence")
    ramp = require("edit_ops", "speed_ramp")
    comp = require("motion_inserts", "composite_motion_insert")

    raw = _make_clip(tmp_path / "raw.mp4", dur=1.5)
    c1 = tmp_path / "c1.mov"
    c2 = tmp_path / "c2.mov"
    _ = conform(raw, c1, width=640, height=360, fps=24)
    _ = conform(raw, c2, width=640, height=360, fps=24)
    assert _probe_video(c1, "codec_name,pix_fmt") == "prores,yuv422p10le"

    seq = tmp_path / "seq.mov"
    _ = assemble((c1, c2), seq, fps=24)
    assert _probe_video(seq, "codec_name,pix_fmt") == "prores,yuv422p10le"

    ramped = tmp_path / "ramped.mov"
    _ = ramp(c1, ramped, segments=((0.0, 0.75, 100.0), (0.75, 1.5, 50.0)), fps=24, curve="bezier")
    assert _probe_video(ramped, "codec_name,pix_fmt") == "prores,yuv422p10le"

    ins = tmp_path / "ins.mov"
    _ = comp(c1, ins, archetype="keyword", title="10BIT", start_s=0.1, duration_s=1.0)
    assert _probe_video(ins, "codec_name,pix_fmt") == "prores,yuv422p10le"


def test_motion_insert_internal_keyframes_and_anchor_box():
    draw = require("motion_inserts", "_draw_insert_card")
    box_fn = require("motion_inserts", "insert_bounding_box")

    # stat_counter rolls up numerically between early frame and settled hold frame
    f_early = draw("stat_counter", title="92%", subtitle="완료", items=(), width=640, height=360, accent=(56, 189, 248), alpha_f=1.0, slide_f=0.0, progress_u=0.05)
    f_final = draw("stat_counter", title="92%", subtitle="완료", items=(), width=640, height=360, accent=(56, 189, 248), alpha_f=1.0, slide_f=0.0, progress_u=0.80)
    assert f_early.tobytes() != f_final.tobytes()

    # checklist staggers items sequentially
    c_early = draw("checklist", title="검수", subtitle="", items=("하나", "둘", "셋"), width=640, height=360, accent=(56, 189, 248), alpha_f=1.0, slide_f=0.0, progress_u=0.05)
    c_final = draw("checklist", title="검수", subtitle="", items=("하나", "둘", "셋"), width=640, height=360, accent=(56, 189, 248), alpha_f=1.0, slide_f=0.0, progress_u=0.95)
    assert c_early.tobytes() != c_final.tobytes()

    # search_bar typewriter progresses
    s_early = draw("search_bar", title="seedance prompt workflow", subtitle="", items=(), width=640, height=360, accent=(56, 189, 248), alpha_f=1.0, slide_f=0.0, progress_u=0.08)
    s_final = draw("search_bar", title="seedance prompt workflow", subtitle="", items=(), width=640, height=360, accent=(56, 189, 248), alpha_f=1.0, slide_f=0.0, progress_u=0.90)
    assert s_early.tobytes() != s_final.tobytes()

    # anchor="top" relocates lower_third above mid-frame
    b_bot = box_fn("lower_third", width=1080, height=1920, anchor="auto")
    b_top = box_fn("lower_third", width=1080, height=1920, anchor="top")
    assert b_bot[1] > 1000 and b_top[1] < 500


@needs_ffmpeg
def test_bezier_speed_ramp_and_smart_reframe_vertical(tmp_path):
    ramp = require("edit_ops", "speed_ramp")
    reframe = require("edit_ops", "smart_reframe_vertical")

    src = _make_testsrc(tmp_path / "land.mp4", size="640x360", dur=2.0)
    out_r = tmp_path / "bezier.mov"
    res_r = ramp(src, out_r, segments=((0.0, 1.0, 100.0), (1.0, 2.0, 50.0)), fps=24, curve="bezier")
    assert res_r.measurements["bezier_curve"] == 1.0
    assert res_r.measurements["sub_segments"] > res_r.measurements["segment_count"]
    assert res_r.measurements["frames"] == 72.0

    out_v = tmp_path / "vert.mp4"
    res_v = reframe(src, out_v, target_w=360, target_h=640, samples=6)
    assert _probe_video(out_v, "width,height") == "360,640"
    assert res_v.measurements["has_audio"] == 1.0
    assert _has_audio(out_v)
    tags = subprocess.run([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=color_primaries,color_transfer,color_space", "-of", "csv=p=0", str(out_v),
    ], capture_output=True, text=True, check=True).stdout.strip()
    assert tags == "bt709,bt709,bt709"


@needs_ffmpeg
def test_quantile_shot_match_and_color_scopes(tmp_path):
    match = require("color_ops", "shot_match")
    scopes = require("color_ops", "render_color_scopes")

    ref = _make_testsrc(tmp_path / "ref.mp4", dur=1.2)
    off = _make_testsrc(tmp_path / "off.mp4", dur=1.2, vf_extra="colorchannelmixer=rr=1:gg=0.85:bb=0.65,eq=brightness=0.06")
    out = tmp_path / "matched.mov"
    res_m = match(ref, off, out, tmp_path / "m.cube", method="quantile_skin_safe")
    assert res_m.measurements["delta_e_after"] < res_m.measurements["delta_e_before"] * 0.6

    sc_png = tmp_path / "scopes.png"
    res_s = scopes(ref, sc_png)
    assert sc_png.is_file()
    assert res_s.measurements["width"] == 1280.0
    assert res_s.measurements["height"] == 720.0
    assert "luma_mean" in res_s.measurements


@needs_ffmpeg
def test_speech_align_active_ass_and_collision_guard(tmp_path):
    extract = require("speech_align", "extract_speech_ranges")
    align = require("speech_align", "align_script_to_speech")
    export_ass = require("speech_align", "export_active_word_ass")
    collide = require("speech_align", "detect_insert_caption_collisions")
    errors = require("errors", "ContractError")

    speech_clip = tmp_path / "speech.mkv"
    subprocess.run([
        "ffmpeg", "-v", "error", "-y",
        "-f", "lavfi", "-i", "color=c=0x112233:s=640x360:r=24:d=5",
        "-f", "lavfi", "-i", "sine=f=440:d=5:r=48000",
        "-filter_complex", "[1:a]volume='if(between(t,0.2,1.8)+between(t,2.5,4.2),0.5,0.0)':eval=frame[a]",
        "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le", "-shortest",
        str(speech_clip),
    ], check=True)
    ranges = extract(speech_clip)
    assert len(ranges) >= 2

    cues = align(speech_clip, ("첫 번째 대사입니다", "두 번째 문장입니다"), fps=24, language="ko")
    assert len(cues) == 2 and cues[0].end_frame <= cues[1].start_frame

    ass_path = tmp_path / "active.ass"
    res_a = export_ass(cues, ass_path, width=1080, height=1920, fps=24)
    assert ass_path.is_file() and res_a.measurements["word_events"] > 2
    assert r"\1c&H00" in ass_path.read_text(encoding="utf-8")

    # Silent audio must be rejected
    silent = tmp_path / "silent.wav"
    subprocess.run([
        "ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", "2", str(silent),
    ], check=True)
    with pytest.raises(errors, match="no active speech"):
        align(silent, ("안녕",), fps=24)

    # lower_third overlapping cue in time & bottom band must trigger collision with suggested_anchor="top"
    cols = collide(
        ({"archetype": "lower_third", "anchor": "auto", "start_s": 0.5, "duration_s": 2.0},),
        cues,
        width=1080,
        height=1920,
        fps=24,
    )
    assert len(cols) == 1 and cols[0]["suggested_anchor"] == "top"


def test_export_fcpxml_v110_roundtrip(tmp_path):
    export_fx = require("otio_multitrack", "export_fcpxml")
    parse_fx = require("otio_multitrack", "parse_fcpxml_summary")

    spec = {
        "name": "des86_fcpxml",
        "fps": 24,
        "tracks": [
            {
                "name": "V1", "kind": "video",
                "clips": [
                    {"name": "A01", "media": "m/a01.mov", "media_frames": 96, "start_frame": 0, "frames": 48},
                    {"name": "A02", "media": "m/a02.mov", "media_frames": 96, "start_frame": 0, "frames": 48},
                ],
                "transitions": [{"after_clip_index": 0, "name": "SMPTE_Dissolve", "in_offset_frames": 4, "out_offset_frames": 4}],
            },
            {
                "name": "V2", "kind": "video",
                "clips": [{"name": "BR01", "media": "m/br01.mov", "media_frames": 48, "start_frame": 0, "frames": 24, "record_in_frame": 12}],
            },
            {
                "name": "MX", "kind": "audio",
                "clips": [{"name": "BGM", "media": "a/bgm.wav", "media_frames": 120, "start_frame": 0, "frames": 96}],
            },
        ],
        "markers": [{"name": "BEAT", "frame": 48, "color": "GREEN", "comment": "drop"}],
    }
    sp = tmp_path / "mt.json"
    sp.write_text(json.dumps(spec), encoding="utf-8")
    out = tmp_path / "timeline.fcpxml"
    res = export_fx(sp, out, width=1920, height=1080)
    assert res.measurements["roundtrip_equal"] == 1.0
    assert res.measurements["clips"] == 4.0
    assert res.measurements["transitions"] == 1.0
    assert res.measurements["markers"] == 1.0
    summary = parse_fx(out)
    assert summary["asset_clips"] == 4 and summary["transitions"] == 1 and summary["markers"] == 1


@needs_ffmpeg
@needs_fc
def test_compile_handoff_and_multistem_pipeline_end_to_end(tmp_path):
    request, production, _ = fixture(tmp_path, with_audio=True)
    # Create an extra B-roll clip, narration VO, SFX, and BGM inside tmp_path
    (tmp_path / "media").mkdir(exist_ok=True)
    broll = _make_clip(tmp_path / "media/broll.mp4", color="0xcc6622", size="640x360", dur=1.5, freq=520)
    vo = _make_wav(tmp_path / "media/vo.wav", freq=330, dur=1.0, volume=0.35)
    sfx = _make_wav(tmp_path / "media/sfx.wav", freq=880, dur=0.4, volume=0.30)
    bgm = _make_wav(tmp_path / "media/bgm.wav", freq=180, dur=3.0, volume=0.25)

    handoff_path = tmp_path / request["handoff"]["path"]
    compiler = require("handoff_compiler", "compile_handoff_to_pipeline")
    bundle = compiler(
        tmp_path, handoff_path, output_dir=tmp_path / "compiled",
        work_dir_rel="work/post_e2e", output_rel="renders/e2e_master.mp4",
        fps=24, export_stems=True,
    )
    assert (tmp_path / "compiled/pipeline_spec.json").is_file()
    assert bundle.clip_count >= 1

    # Extend compiled spec with J-cut/B-roll/4-stem/scopes/EDL/FCPXML/lower_third collision guard
    raw_spec = json.loads((tmp_path / "compiled/pipeline_spec.json").read_text(encoding="utf-8"))
    raw_spec["profile"] = "youtube_1080p"
    raw_spec["broll_overlays"] = [{"media": "media/broll.mp4", "layout": "pip_br", "start_s": 0.2, "end_s": 1.0}]
    raw_spec["narration_cues"] = [{"media": "media/vo.wav", "start_s": 0.1, "gain_db": 0.0}]
    raw_spec["sfx_cues"] = [{"media": "media/sfx.wav", "start_s": 0.4, "gain_db": -3.0}]
    raw_spec["music"] = "media/bgm.wav"
    raw_spec["scopes_png"] = "renders/scopes.png"
    raw_spec["contact_sheet_png"] = "renders/sheet.png"
    raw_spec["upscale_1080p"] = True
    cues_path = tmp_path / "media/cues.json"
    cues_path.write_text(json.dumps([{"start_frame": 2, "end_frame": 36, "text": "테스트 자막"}]), encoding="utf-8")
    raw_spec["cues_json"] = "media/cues.json"
    raw_spec["burn_captions"] = False
    raw_spec["inserts"] = [{"archetype": "lower_third", "title": "김감독", "subtitle": "연출", "start_s": 0.1, "duration_s": 1.2, "allow_short_hold": True}]
    raw_spec["edl_output"] = "renders/e2e.edl"
    raw_spec["fcpxml_output"] = "renders/e2e.fcpxml"

    spec_cls = require("pipeline_runner", "PostPipelineSpec")
    run_fn = require("pipeline_runner", "run_post_pipeline")
    (tmp_path / "renders").mkdir(exist_ok=True)
    report = run_fn(tmp_path, spec_cls.model_validate_json(json.dumps(raw_spec)))

    assert (tmp_path / report.output).is_file()
    assert (tmp_path / "renders/scopes.png").is_file()
    assert (tmp_path / "renders/e2e.edl").is_file()
    assert (tmp_path / "renders/e2e.fcpxml").is_file()
    assert len(report.stems) == 4  # DX, VO, FX, MX
    assert "verify_stem_sum" in report.stage_names
    assert "collision_avoid:0" in report.stage_names
    assert "fcpxml" in report.stage_names
    assert _has_audio(tmp_path / report.output)
    assert any(ev.op == "verify_stem_sum" for ev in report.evidence)
    assert broll.exists() and vo.exists() and sfx.exists() and bgm.exists()

    # Smoke-test CLI compile-handoff subcommand
    cli_app = require("cli", "app")
    proj = tmp_path / "project.json"
    proj.write_text(json.dumps({"production": production.model_dump(mode="json")}), encoding="utf-8")
    res = CliRunner().invoke(cli_app, ["compile-handoff", str(proj), str(handoff_path), "--out-dir", "compiled_cli"])
    assert res.exit_code == 0, res.stdout
    assert (tmp_path / "compiled_cli/pipeline_spec.json").is_file()
