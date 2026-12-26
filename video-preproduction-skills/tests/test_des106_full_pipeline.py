"""Comprehensive end-to-end test suite verifying 100% of DES-106:
- Axis A & B: 8-Point Pre-Flight Linter (PF01-PF08), sanitize, 4-Family Model Dialects, prompt_fidelity_qa PF07 auto-strip
- Axis C: Cinematic Physics Vocab Bank, Pair Prompting (Reverse-Shot 4-Axis Mirror, Cut-on-Action, Match Cut, Occlusion Wipe), Prompt Ledger JSON
- Axis D: 6-Genre AI Action Choreography & AC01-AC05
- Axis E: 5-Archetype Cut Routing, Micro-Batch (AR03), 6-Axis Take Scorecard (PASS/CONDITIONAL/PICK-UP/REJECT),
          3-Strike Circuit Breaker (AR04), Seed Pins, Anchor Re-Injection (AR01), Extend Cap (AR02), BPM-Locked MV Math, 5 Surgical Debug Fixes
- Axis F: Real FFmpeg execution of all 9 new cinematic_fx_ops + proxy relink + offline 4-stage layered impact WAV
- Axis G: 4-Tier Delivery Matrix & DV01-DV04, Real FFmpeg Sensory-Split 3-Pass QC (SQ01-SQ04), Post-Mortem Feedback Loop (PM01-PM02),
          Checkpoint Report & Stage Bridge wiring
"""
from __future__ import annotations

import base64
import csv
import json
import subprocess
import sys
import wave
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PRE_SCRIPTS = REPO_ROOT / "video-preproduction-skills" / "scripts"
ROOT_SCRIPTS = REPO_ROOT / "scripts"
PRO_ROOT = REPO_ROOT / "video-production-skills"
POST_ROOT = REPO_ROOT / "video-postproduction-skills"
POST_SCRIPTS = POST_ROOT / "scripts"
for _p in (str(POST_SCRIPTS), str(PRE_SCRIPTS), str(ROOT_SCRIPTS), str(PRO_ROOT), str(POST_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import action_choreography as ac  # noqa: E402
import bpm_timeline_planner as bpm_plan  # noqa: E402
import checkpoint_report  # noqa: E402
import pair_prompt_compiler as ppc  # noqa: E402
import postmortem_feedback as pmf  # noqa: E402
import prompt_preflight_linter as pfl  # noqa: E402
import sensory_split_qc as ssq  # noqa: E402
import stage_bridge  # noqa: E402
from cp2 import prompt_dialects  # noqa: E402
from postproduction import cinematic_fx_ops as cfx  # noqa: E402
from postproduction import delivery_matrix as dm  # noqa: E402
from production import ops_engineering as ops  # noqa: E402
from production import retry_patch, tail_extract  # noqa: E402

_TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAYAAAAf8/9hAAAAH0lEQVR42mP8z8BQz0BAwMDAwMDIwAA1aNQA48EAAA5qAQHwZ1m2AAAAAElFTkSuQmCC"
)


def _make_sample_mp4(dst: Path, *, duration_s: float = 1.5, color: str = "navy") -> Path:
    dst.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "lavfi", "-i", f"color=c={color}:s=320x180:r=24:d={duration_s}",
        "-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=48000:duration={duration_s}",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ac", "2", "-ar", "48000",
        "-shortest", str(dst),
    ]
    subprocess.run(cmd, check=True, timeout=30)
    return dst


def test_axes_a_and_b_preflight_pf01_to_pf08_and_four_dialects() -> None:
    bad_prompt = (
        "No modern buildings, without cars. A sad warrior is wearing a dark coat and dressed in heavy leather "
        "in ancient stone walls. He opens the door, walks inside, grabs the note, reads it, turns around, and leaps "
        "in a backflip while a 360-degree orbit and dolly zoom spins rapidly, 8k, masterpiece, hyperrealistic, "
        "trending on artstation. \"This dialogue line is deliberately way too long for a tiny five second video clip "
        "so the preflight linter must catch the speech density limit immediately.\" "
        "Finally at the very end, a locked-off static tripod shot."
    )
    res = pfl.lint_prompt(bad_prompt, mode="i2v", char_count=2, duration_s=5.0, positive_rewrite_model=True)
    codes = {f["code"] for f in res["findings"]}
    assert res["ok"] is False
    assert {"PF01", "PF02", "PF03", "PF04", "PF05", "PF06", "PF07", "PF08"} <= codes

    cleaned = pfl.sanitize_prompt("A swordsman in rain, 8k, masterpiece, hyperrealistic, no modern buildings.", positive_rewrite_model=True)
    assert "8k" not in cleaned.lower()
    assert "masterpiece" not in cleaned.lower()
    assert "35mm" in cleaned.lower()
    assert "pure untouched historic period architecture" in cleaned.lower()

    # 4-family model dialect compilation + resolver
    assert prompt_dialects.resolve_model_family_dialect("veo", mode="i2v") == "dit_prose"
    assert prompt_dialects.resolve_model_family_dialect("kling", mode="i2v") == "i2v_motion_compact"
    assert prompt_dialects.resolve_model_family_dialect("seedance", mode="flf2v") == "flf2v_trajectory"
    assert prompt_dialects.resolve_model_family_dialect("runway", mode="previs_v2v") == "v2v_surface_80"

    for dialect in ("dit_prose", "i2v_motion_compact", "flf2v_trajectory", "v2v_surface_80"):
        out = pfl.compile_for_dialect(
            dialect=dialect,
            camera="Slow tense dolly push-in on 85mm lens",
            action="Initially the swordsman stares down, then slowly lifts his eyes with clenched jaw",
            physics="Heavy rain streaming off his wet dark robe and drifting night mist",
            surface_look="Shot on 35mm film, cold cyan moonlight rim and warm lantern key",
        )
        assert out["dialect"] == dialect
        assert out["prompt"]


def test_axis_c_pair_prompting_and_prompt_ledger(tmp_path: Path) -> None:
    vb = pfl.load_vocab()
    assert len(vb["camera_physics"]) == 8
    assert len(vb["micro_acting"]) == 6
    assert "human_skin" in vb["material_shaders"]

    rev = ppc.compile_reverse_shot_pair(
        speaker_a="The scarred swordsman",
        speaker_b="The court official",
        key_light_a="front-left",
        scene_lock="Heavy rain, cool cyan moonlight from top-left, warm lantern glow from bottom-right",
    )
    assert rev["shot_a"]["position"] == "left_third"
    assert rev["shot_b"]["position"] == "right_third"
    assert "back-right rim" in rev["shot_b"]["prompt_en"]
    assert "top-right" in rev["shot_b"]["prompt_en"]
    assert "bottom-left" in rev["shot_b"]["prompt_en"]

    coa = ppc.compile_cut_on_action_pair(
        subject="The silver-armored knight",
        action_onset="a horizontal blade sweep",
        action_impact="sparks erupting off the wooden shield",
    )
    assert "Mid-motion" in coa["shot_b"]["prompt_en"]

    mc = ppc.compile_match_cut_pair(object_a="the glowing round full moon", object_b="a glowing round paper lantern", reveal_b="a bustling night market")
    assert "exact geometric center" in mc["shot_a"]["prompt_en"]

    ow = ppc.compile_occlusion_wipe_pair(occluder="a dark wooden pillar", direction="right", reveal_scene_b="the warrior standing inside a candlelit hall")
    assert "sliding smoothly out to the left" in ow["shot_b"]["prompt_en"]

    # Unified Shot Prompt Ledger
    (tmp_path / "04_board").mkdir(parents=True)
    (tmp_path / "04_board/index.csv").write_text(
        "cut,scene,t_start,t_end,start_source,location,characters_visible,end_state,note\n"
        "S01-C01,S01,0,3,flf2v,LOC-01,CHR-01,robe soaked,Slow dolly push-in\n",
        encoding="utf-8",
    )
    led = ppc.export_prompt_ledger(tmp_path, write=True)
    assert led["shot_count"] == 1
    assert led["shots"][0]["generation_path"] == "I2V_FirstLastFrame"
    assert (tmp_path / "06_prompt/prompt-ledger-v1.json").is_file()


def test_axis_d_six_genre_action_and_ac01_to_ac05(tmp_path: Path) -> None:
    gram = ac.load_grammar()
    assert len(gram["genres"]) == 6
    for g in ("marvel_superhero", "wuxia_martial", "john_wick_gunfu", "bourne_realism", "anime_sakuga", "car_chase"):
        plan = ac.plan_action_sequence(g, grammar=gram)
        assert len(plan["one_beat_four_cuts"]) == 4
        assert len(plan["wear_and_tear_stages"]) == 3
        assert "hit_stop_frames" in plan["post_impact_preset"]

    (tmp_path / "04_board").mkdir(parents=True)
    rows = [
        {"cut": "S01-C01", "t_start": "0", "t_end": "5", "shot_size": "FS", "characters_visible": "CHR-01;CHR-02;CHR-03", "action": "fight starts from standing still and five enemies swarm grappling", "vfx": "energy beam", "note": ""},
        {"cut": "S01-C02", "t_start": "5", "t_end": "10", "shot_size": "FS", "characters_visible": "CHR-01", "action": "fight giant dragon full body", "vfx": "", "note": ""},
        {"cut": "S01-C03", "t_start": "10", "t_end": "15", "shot_size": "FS", "characters_visible": "CHR-01", "action": "combat giant dragon full body again", "vfx": "", "note": ""},
        {"cut": "S01-C04", "t_start": "15", "t_end": "22", "shot_size": "CU", "characters_visible": "CHR-01", "action": "sword strike clash", "vfx": "", "note": ""},
    ]
    with (tmp_path / "04_board/index.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    audit = ac.lint_project(tmp_path)
    codes = {f["code"] for f in audit["findings"]}
    assert {"AC01", "AC02", "AC03", "AC04", "AC05"} <= codes


def test_axis_e_ops_routing_anchor_reinjection_extend_cap_and_bpm_mv(tmp_path: Path) -> None:
    # 5-Archetype Cut Routing
    assert ops.route_cut({"cut": "C1", "shot_size": "CU", "note": "tears confession"})["archetype"] == "emotional_cu"
    assert ops.route_cut({"cut": "C2", "shot_size": "EWS", "note": "mountain vista"})["archetype"] == "landscape_establishing"
    assert ops.route_cut({"cut": "C3", "shot_size": "FS", "action": "sword combat chase"})["archetype"] == "complex_action"
    assert ops.route_cut({"cut": "C4", "shot_size": "CU", "props": "coffee perfume logo label"})["archetype"] == "product_food_macro"
    assert ops.route_cut({"cut": "C5", "shot_size": "MS", "style": "2D hanji ink watercolor"})["archetype"] == "stylized_2d_ink"

    # Micro-batch AR03 + 6-Axis Scorecard (PASS / CONDITIONAL / PICK-UP / REJECT) + 3-Strike AR04 + Seed Pins
    mb = ops.plan_micro_batches([f"C{i}" for i in range(1, 25)], batch_size=15)
    assert mb["batch_size"] == 10
    assert any(f["code"] == "AR03" for f in mb["findings"])

    assert ops.evaluate_take_six_axis("C1", {"identity": 95, "action_acting": 92, "camera_framing": 94, "physics_anatomy": 93, "temporal_stability": 91, "usable_range": 95})["verdict"] == "PASS"
    assert ops.evaluate_take_six_axis("C2", {"identity": 88, "action_acting": 86, "camera_framing": 85, "physics_anatomy": 84, "temporal_stability": 80, "usable_range": 85}, post_fix_minutes=15)["verdict"] == "CONDITIONAL"
    assert ops.evaluate_take_six_axis("C3", {"identity": 90, "action_acting": 65, "camera_framing": 90, "physics_anatomy": 90, "temporal_stability": 88, "usable_range": 85}, start_frame_good=True)["verdict"] == "PICK-UP"
    assert ops.evaluate_take_six_axis("C4", {"identity": 45, "action_acting": 70, "camera_framing": 70, "physics_anatomy": 70, "temporal_stability": 70, "usable_range": 70}, defect_tags=["drift"])["verdict"] == "REJECT"

    cb = ops.check_three_strike_circuit_breaker("C4", ["REJECT", "REJECT", "REJECT"])
    assert cb["tripped"] is True
    assert cb["findings"][0]["code"] == "AR04"

    pins = ops.pin_seed_parameters(tmp_path, clip_id="C1", model_version="kling-2.1", seed=4242, motion_scale=0.45, cfg=7.5)
    assert pins["pins"]["C1"]["seed"] == 4242

    # Anchor Re-injection (AR01) & Extend Cap (AR02)
    g = tail_extract.evaluate_chain_continuity_guards("GEN-04", chain_depth=3, extend_count=3, extended_duration_s=15.0, anchor_reinjected=False)
    g_codes = {f["code"] for f in g["findings"]}
    assert {"AR01", "AR02"} <= g_codes
    assert tail_extract.recommend_join_mode("continuous_action", has_tail_frame=True, extend_supported=True, camera_motion_continuous=True, extend_count=2) == "prev_tail_flf2v"

    # BPM-Locked MV Math (120 BPM -> 0.5s beat, 2.0s bar, Verse 4.0s, Pre-Chorus 2.0s->1.0s)
    grid = bpm_plan.build_bpm_grid(120.0, fps=24)
    assert grid["beat_duration_s"] == 0.5
    assert grid["bar_duration_s"] == 2.0
    verse_cuts = [c for c in grid["cuts"] if c["section"] == "Verse"]
    assert all(c["duration_s"] == 4.0 for c in verse_cuts)
    pre_cuts = [c for c in grid["cuts"] if c["section"] == "Pre-Chorus"]
    assert pre_cuts[0]["duration_s"] == 2.0 and pre_cuts[-1]["duration_s"] == 1.0

    # 5 New Surgical Failure Debug Fixes in retry_patch
    for code in ("frozen_slideshow", "camera_ignored", "plastic_oversaturated", "background_liquid_morph", "negative_word_backfire"):
        p = retry_patch.plan_retry_patch("GEN-01", [code], attempt=0, current_prompt="Base prompt.")
        assert p["new_submission"] is True and p["added_clauses"]


def test_axes_f_and_g_real_ffmpeg_post_ops_delivery_qc_and_postmortem(tmp_path: Path) -> None:
    src = _make_sample_mp4(tmp_path / "07_takes/GEN-01.mp4", duration_s=1.2)
    tex = tmp_path / "02_bible/hanji.png"
    tex.parent.mkdir(parents=True, exist_ok=True)
    from PIL import Image
    Image.new("RGB", (64, 64), (242, 234, 218)).save(tex)

    # Real FFmpeg verification of all 9 new cinematic_fx_ops + proxy relink
    assert cfx.apply_hit_stop(src, tmp_path / "out_hitstop.mp4", impact_s=0.5, hold_frames=2).output_sha256
    assert cfx.apply_impact_frame(src, tmp_path / "out_impact.mp4", impact_s=0.5, mode="bw_invert").output_sha256
    assert cfx.apply_directional_shake(src, tmp_path / "out_shake.mp4", impact_s=0.5, direction="right", magnitude_px=18).output_sha256
    assert cfx.apply_posterize_time(src, tmp_path / "out_12fps.mp4", target_step_fps=12).details["cadence"] == "on_twos"
    assert cfx.apply_paper_texture_overlay(src, tmp_path / "out_paper.mp4", texture_image=tex, opacity=0.20).details["blend_mode"] == "multiply"
    assert cfx.apply_atmosphere_and_optics(src, tmp_path / "out_optics.mp4", grain_strength=10).output_sha256
    assert cfx.retime_floaty_ai(src, tmp_path / "out_retime.mp4", speed_pct=120.0).measurements["speed_pct"] == 120.0

    sfx_wav = tmp_path / "08_post/impact_sfx.wav"
    sfx_res = cfx.build_layered_impact_sfx(sfx_wav)
    assert sfx_res.output_sha256
    with wave.open(str(sfx_wav), "rb") as wf:
        assert wf.getframerate() == 48000 and wf.getnchannels() == 2

    mf_res = cfx.apply_micro_fades_and_seamless_loop(src, tmp_path / "out_loop.mp4", fade_ms=4.0, seamless_loop_tail_s=0.3)
    assert mf_res.measurements["mono_phase_ok"] == 1.0

    prx = cfx.build_proxy_and_relink_manifest(tmp_path, [src], render_proxies=True)
    assert prx["entries"][0]["proxy_rendered"] is True
    assert (tmp_path / "08_post/proxy-relink-v1.json").is_file()

    # Axis G: 4-Tier Delivery Matrix & DV01-DV04
    dmat = dm.build_delivery_matrix(tmp_path, write=True)
    assert dmat["tier_count"] == 4
    audit_bad = dm.audit_post_pipeline(
        tmp_path,
        operations=["grade_lut", "upscale_4k", "lipsync_patch"],
        commands=["ffmpeg -f concat -i list.txt -c copy out.mp4"],
        deliverables={"archive_or_localization_required": True, "textless_master": False, "stems": ["DX", "BGM"], "me_track": False},
        compliance={"ai_disclosure_checked": True, "commercial_model_plan": False, "audio_clearance": True, "video_broadcast_font_license": False},
    )
    dv_codes = {f["code"] for f in audit_bad["findings"]}
    assert audit_bad["ok"] is False
    assert {"DV01", "DV02", "DV03", "DV04"} <= dv_codes

    # Sensory-Split 3-Pass QC (real FFmpeg probes on clean master)
    master = tmp_path / "09_delivery/master.mp4"
    master.parent.mkdir(parents=True, exist_ok=True)
    master.write_bytes((tmp_path / "out_loop.mp4").read_bytes())

    qc_unsigned = ssq.run_sensory_split_qc(tmp_path, master, mute_signed=False, audio_signed=False, mobile_mono_signed=False, write=False)
    assert {"SQ01", "SQ02", "SQ03", "SQ04"} <= {f["code"] for f in qc_unsigned["findings"]}

    qc_ok = ssq.run_sensory_split_qc(tmp_path, master, mute_signed=True, audio_signed=True, mobile_mono_signed=True, write=True)
    assert qc_ok["ok"] is True

    # Post-Mortem Feedback Loop (PM01 -> record -> PM02 promotion candidate)
    pm1 = pmf.check_postmortem(tmp_path)
    assert pm1["findings"][0]["code"] == "PM01"
    pm_rec = pmf.record_postmortem(tmp_path, bottlenecks=[{"category": "hand_inpainting", "hours_spent": 4.0, "note": "close-up hand clasp"}])
    assert pm_rec["promotion_candidates"][0]["category"] == "hand_inpainting"
    pm2 = pmf.check_postmortem(tmp_path)
    assert pm2["findings"][0]["code"] == "PM02"

    # CP-POST + stage_bridge integration
    cp_post = checkpoint_report.build_post_report(tmp_path)
    assert cp_post["qa_evidence"]["sensory_split_qc"]["ok"] is True
    assert cp_post["qa_evidence"]["delivery_matrix_present"] is True
    assert cp_post["qa_evidence"]["postmortem_feedback"]["promotion_count"] == 1

    p4 = stage_bridge.build_bridge_payload(project=tmp_path, stage="P4", goal="full", genre="drama")
    p6 = stage_bridge.build_bridge_payload(project=tmp_path, stage="P6", goal="full", genre="drama")
    p7 = stage_bridge.build_bridge_payload(project=tmp_path, stage="P7", goal="full", genre="drama")
    assert any("action_choreography.py" in c for c in p4["mandatory_commands"])
    assert any("prompt_preflight_linter.py" in c for c in p6["mandatory_commands"])
    assert any("pair_prompt_compiler.py" in c for c in p6["mandatory_commands"])
    assert any("sensory_split_qc.py" in c for c in p7["mandatory_commands"])
    assert any("postmortem_feedback.py" in c for c in p7["mandatory_commands"])
