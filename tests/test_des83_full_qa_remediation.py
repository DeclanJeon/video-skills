"""DES-83 end-to-end regression tests covering Waves 1-4 full-repository QA fixes."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (
    ROOT / "scripts",
    ROOT / "video-preproduction-skills" / "scripts",
    ROOT / "video-production-skills",
    ROOT / "video-production-skills" / "scripts",
    ROOT / "video-postproduction-skills",
):
    _sp = str(_p)
    if _sp not in sys.path:
        sys.path.insert(0, _sp)

from backends import tts as tts_backend  # noqa: E402
from cp2 import paradigm_router, prompt_compile, prompt_dialects, prompt_restructure, refplanner, stage_gate  # noqa: E402
import anim2d_bible  # noqa: E402
import audio_cue_coverage  # noqa: E402
import preflight  # noqa: E402
import production_audio_assets as paa  # noqa: E402
import refplan_check  # noqa: E402
import shot_grammar  # noqa: E402
from previs_v2v import bundle as bundle_mod, external_3d, plate as plate_mod  # noqa: E402
from previs_v2v.hosts import dreamina  # noqa: E402
from previs_v2v.motion_transfer import MotionTransferRequest  # noqa: E402
from production import canvas_graph  # noqa: E402
from postproduction.backends.sound_models import SoundCue  # noqa: E402
from postproduction.finish_evidence import _op_verdict  # noqa: E402
from postproduction.finish_ops import OpResult  # noqa: E402
from postproduction.quality_models import QualityVerdict  # noqa: E402


def test_prompt_dialects_emits_motion_ref_and_camera_motion_video_slots() -> None:
    side = {"gen": "GEN-01", "provider_dialect": "seedance", "prompt_language": "en", "references": []}
    refplan = {
        "elements": [
            {
                "element": "reference motion video",
                "asset": "REF-MOT-01@v1",
                "role": "motion_ref",
                "delivery": "reference",
                "slot_index": 1,
                "imports": ["camera_motion", "pose"],
                "excludes": ["identity"],
            },
            {
                "element": "previs plate",
                "asset": "REF-S01-C01-plate@v1",
                "role": "camera_motion",
                "delivery": "reference",
                "slot_index": 2,
                "imports": ["camera_motion"],
                "excludes": ["identity"],
            },
        ]
    }
    lines = prompt_dialects.render_slot_mappings(side, refplan, dialect="seedance")
    assert len(lines) == 2
    assert lines[0].startswith("@video1")
    assert lines[1].startswith("@video2")
    veo_lines = prompt_dialects.render_slot_mappings(side, refplan, dialect="flow_r2v")
    assert veo_lines[0].startswith("[Video 1]")
    kling_lines = prompt_dialects.render_slot_mappings(side, refplan, dialect="kling")
    assert kling_lines[0].startswith("<<<video_1>>>")


def test_refplanner_and_rp9_block_non_video_3d_mocap_upload(tmp_path: Path) -> None:
    (tmp_path / "walk.bvh").write_text("HIERARCHY\n", encoding="utf-8")
    rows = [{"cut": "S01-C01", "t_start": "0", "t_end": "4", "mocap": "MOC-01@v1", "motion_ref": "MOC-01@v1"}]
    catalog = {
        "assets": [{
            "asset": "MOC-01@v1",
            "element": "walk mocap",
            "kind": "video",
            "role": "motion_ref",
            "subject": "MOC-01",
            "design": "MOC-01@v1",
            "path": "walk.bvh",
            "imports": ["pose"],
            "excludes": ["identity"],
        }]
    }
    planned = refplanner.plan_references("GEN-01", rows, catalog, {"images": 4, "videos": 1, "audio": 0})
    assert planned["slot_budget"]["videos"] == 0

    bad_rp = {
        "elements": [{
            "element": "walk mocap",
            "design": "MOC-01@v1",
            "asset": "MOC-01@v1",
            "delivery": "reference",
            "role": "motion_ref",
            "slot_index": 1,
            "imports": ["pose"],
            "excludes": ["identity"],
        }],
        "slot_budget": {"images": 0, "videos": 1, "audio": 0},
        "uploads": [{"kind": "video", "slot_index": 1, "asset": "MOC-01@v1", "role": "motion_ref", "path": "walk.bvh"}],
    }
    findings = refplan_check.check_refplan(bad_rp, {"shots": [{"cut": "S01-C01"}], "references": []}, rows, project=tmp_path)
    assert any(f["code"] == "RP9" and "non-video" in f["message"] for f in findings)


def test_finish_evidence_audio_seam_keys_and_sound_cue_bus_mapping() -> None:
    op_ok = OpResult(
        op="audio_seam_check", input_sha256="a" * 64, output_sha256="b" * 64, command=("c",),
        measurements={"jump_count": 0.0, "out_of_range_s": 0.0, "drone_suspects": 0.0},
    )
    assert _op_verdict(op_ok) == QualityVerdict.PASS
    op_bad = OpResult(
        op="audio_seam_check", input_sha256="a" * 64, output_sha256="b" * 64, command=("c",),
        measurements={"jump_count": 2.0, "out_of_range_s": 0.0, "drone_suspects": 0.0},
    )
    assert _op_verdict(op_bad) == QualityVerdict.FAIL

    cue_vo = SoundCue(id="c1", stem_id="s1", at_sample=0, gain_db=0.0, bus="VO")  # type: ignore[arg-type]
    cue_amb = SoundCue(id="c2", stem_id="s2", at_sample=0, gain_db=0.0, bus="AMBIENCE")  # type: ignore[arg-type]
    assert cue_vo.bus == "DX"
    assert cue_amb.bus == "AMB"


def test_stage_gate_prefixes_shot_grammar_insert_and_anim2d_guard(tmp_path: Path) -> None:
    assert stage_gate.PREFIX_STAGE["MSC"] == "P2"
    assert stage_gate.PREFIX_STAGE["SPR"] == "P6"
    assert "INSERT" in shot_grammar.VALID_SHOT_SIZES
    guard_2d = bundle_mod.build_realism_guard_block("pill", medium_family="anim_2d", style_lock="clean 2D cel animation")
    assert "hand-drawn 2D animated characters" in guard_2d
    assert "photorealistic subjects" not in guard_2d.lower()

    # ATD05 scans previs v2v_prompt.txt and ATD06 finds 05_sheet/panels
    (tmp_path / "00_brief").mkdir(parents=True)
    (tmp_path / "00_brief/GPR.json").write_text(json.dumps({"route": "R-ANIM-2D", "axes": {"medium_family": {"values": ["anim_2d"]}}}), encoding="utf-8")
    anim2d_bible.init_bible(tmp_path, anim_style="shonen_action")
    pv_dir = tmp_path / "04_board/previs/S01-C01"
    pv_dir.mkdir(parents=True)
    (pv_dir / "v2v_prompt.txt").write_text("Rebuild into photorealistic subjects.", encoding="utf-8")
    res = anim2d_bible.check_project(tmp_path, stage="p6")
    assert any(f["code"] == "ATD05" for f in res["findings"])


def test_dreamina_v2_envelope_download_and_canvas_aliases(tmp_path: Path) -> None:
    adapter = dreamina.DreaminaAdapter()
    req = MotionTransferRequest(mode="video_edit", prompt="keep camera", duration_s=4.0, aspect="16:9", motion_source=tmp_path / "p.mp4")

    def fake_run(cmd: list[str]) -> tuple[int, str, str]:
        if cmd[:3] == ["dreamina-canvas", "model", "ls"]:
            return 0, json.dumps({"schemaVersion": "2", "ok": True, "data": {"models": [{"id": "seedance-2.6", "modes": ["m2v"]}]}}), ""
        if cmd[:3] == ["dreamina-canvas", "auth", "account"]:
            return 0, json.dumps({"schemaVersion": "2", "ok": True, "data": {"availableCredits": 120}}), ""
        if cmd[:3] == ["dreamina-canvas", "resource", "download"]:
            Path(cmd[-1]).write_bytes(b"mp4")
            return 0, "{}", ""
        return 0, json.dumps({"schemaVersion": "2", "ok": True, "data": {"outputResourceId": "res_99"}}), ""

    assert adapter.resolve_model(fake_run, req) == "seedance-2.6"
    assert adapter.credits(fake_run) == 120
    out_file = tmp_path / "out.mp4"
    call = adapter.prepare(req, model="seedance-2.6", max_credits=10, out_file=out_file)
    sub = adapter.submit(call, runner=fake_run, sleeper=lambda _: None)
    assert sub.status == "ok" and out_file.is_file()

    surf = paradigm_router.resolve_surface("seedance-2.6", host="dreamina")
    assert surf["host"] == "dreamina_canvas"
    gf = paradigm_router.resolve_surface("veo-3.1", host="gflow")
    assert gf["paradigm_map"]["video_edit"] == "video_edit"


def test_canvas_graph_newtake_and_elevenlabs_mcp_schemas(tmp_path: Path) -> None:
    (tmp_path / "06_prompt").mkdir()
    (tmp_path / "06_prompt/VPR-01.map.json").write_text(json.dumps({
        "gen": "GEN-01", "generation_mode": "t2v", "duration_s": 5.0, "aspect": "16:9", "shots": [{"cut": "S01-C01", "t": [0, 5]}],
    }), encoding="utf-8")
    (tmp_path / "06_prompt/batch.json").write_text(json.dumps({
        "batch_id": "demo", "target_model": "seedance-2.6",
        "packets": [{"gen": "GEN-01", "map": "06_prompt/VPR-01.map.json"}],
    }), encoding="utf-8")
    g_nt = canvas_graph.build_canvas_graph(tmp_path, host="newtake")
    assert g_nt.host == "newtake_canvas"
    nt_plan = canvas_graph.transpile_canvas_graph(g_nt)
    calls = nt_plan["calls"]  # type: ignore[index]
    assert calls[0]["arguments"]["generationType"] == "video"  # type: ignore[index]
    assert "idempotencyKey" in calls[0]["arguments"]  # type: ignore[index]
    vid_call = next(c for c in calls if c["tool"] == "create_node")  # type: ignore[union-attr]
    assert {"name", "nodeType", "idempotencyKey"} <= set(vid_call["arguments"].keys())  # type: ignore[index]

    g_el = canvas_graph.build_canvas_graph(tmp_path, host="elevenlabs_flow")
    el_plan = canvas_graph.transpile_canvas_graph(g_el)
    el_vid = next(c for c in el_plan["calls"] if c["tool"] == "creative_add_flow_node")  # type: ignore[index,union-attr]
    assert "id" not in el_vid["arguments"]  # type: ignore[index]
    assert el_vid["arguments"]["node_type"] == "video-generation"  # type: ignore[index]
    assert "model_id" in el_vid["arguments"]  # type: ignore[index]


def test_elevenlabs_sfx_envelope_short_stem_z_and_preflight(tmp_path: Path) -> None:
    pkt = tts_backend.prepare_sfx_call(tmp_path, {
        "format": "sfx-job/1",
        "job_id": "FX-01",
        "backend": "elevenlabs",
        "prompt": "wooden door creak",
        "duration_s": 2.0,
        "approval": {"statement": "approved by user"},
    })
    assert pkt["mcp_tool"] == "creative_generate_in_flow"
    assert pkt["mcp_arguments"]["node_type"] == "sfx"

    rng = np.random.default_rng(7)
    stem = rng.standard_normal(int(2.8 * audio_cue_coverage.SR)).astype(np.float32)
    mix = np.concatenate([stem, rng.standard_normal(int(0.2 * audio_cue_coverage.SR)).astype(np.float32) * 0.1])
    peak, z = audio_cue_coverage.stem_z_any(mix, stem, 0.0)
    assert peak > 0.9 and z > 3.0

    # Wave 3 animation positive rewrite & SCENE_RULE retention
    notes = prompt_compile._rewrite_negative_to_positive("no watermark, no logos", is_animation=True)
    assert "animated frame" in notes[0]
    assert "photographic" not in " ".join(notes).lower()
    assert prompt_restructure.SCENE_RULE.search("Stepped 2D timing (on twos).")
    assert prompt_restructure.SCENE_RULE.search("2D lip-sync: use clean 3-shape mouth flaps without 3D facial morphing.")
    assert prompt_compile._CONTAINER_DUR_RE.search("Stepped 2D timing on 2s.") is None

    pf = preflight.check_environment("previs_v2v")
    assert "previs_host" in pf["checks"]
    assert "blender" in pf["checks"]

    # Plate auto FBX without blender raises PlateRenderUnavailable
    xp = tmp_path / "x.extras.json"
    xp.write_text(json.dumps({"mannequins": {"S1": {"mocap": {"path": "dance.fbx"}}}}), encoding="utf-8")
    orig_which = plate_mod.shutil.which
    plate_mod.shutil.which = lambda name: None if name == "blender" else orig_which(name)  # type: ignore[assignment]
    try:
        with pytest.raises(plate_mod.PlateRenderUnavailable, match="FBX mocap requires Blender"):
            plate_mod.resolve_engine("auto", xp)
    finally:
        plate_mod.shutil.which = orig_which  # type: ignore[assignment]

    # external_3d._resolve_optional_asset resolves MDL pin via ledger.json
    (tmp_path / "assets").mkdir()
    glb = tmp_path / "assets/hero.glb"
    glb.write_bytes(b"glTF")
    from cp2.ledger import Ledger
    book = Ledger.load(tmp_path)
    book.register("MDL-01", glb, 1, [], enforce_stage=False)
    sub = tmp_path / "04_board/previs/specs"
    sub.mkdir(parents=True)
    assert external_3d._resolve_optional_asset("MDL-01@v1", sub) == str(glb.resolve())


def test_production_audio_assets_previs_dialogue_and_fish_fallback(tmp_path: Path) -> None:
    (tmp_path / "01_story").mkdir()
    (tmp_path / "04_board").mkdir()
    (tmp_path / "06_prompt").mkdir()
    (tmp_path / "01_story/SCR.md").write_text("- D001: CHR-01: Watch the door!\n", encoding="utf-8")
    (tmp_path / "04_board/index.csv").write_text(
        "cut,t_start,t_end,render_mode,dialogue,speakers_onscreen,characters_visible\n"
        "S01-C01,0,4,previs_v2v,D001,CHR-01,CHR-01\n",
        encoding="utf-8",
    )
    (tmp_path / "06_prompt/narration-plan-v1.json").write_text(json.dumps({
        "segments": [{"cut": "S01-C02", "dialogue_id": "D002", "speaker": "NAR(CHR-01)", "text": "Later.", "backend": "fish-audio"}],
    }), encoding="utf-8")
    manifest = paa.plan_audio_assets(tmp_path)
    by_did = {j["dialogue_id"]: j for j in manifest["voice_jobs"]}
    assert by_did["D002"]["backend"] == "typecast"
    assert by_did["D002"]["fallback_reason"] == "missing_or_unready_voice_clone_ref"
    assert by_did["D001"]["role"] == "DX"
    assert by_did["D001"]["backend"] == "typecast"
