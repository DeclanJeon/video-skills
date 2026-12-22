"""Tests for DES-90 8/16/32-frame action keyframe packs, refplanner action priority, and multi-panel animatic."""
from __future__ import annotations

import csv
import json
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

REPO = Path(__file__).resolve().parents[1]
PRE_SCRIPTS = REPO / "video-preproduction-skills" / "scripts"
if str(PRE_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(PRE_SCRIPTS))

import action_frame_pack as afp  # noqa: E402
import animatic_review  # noqa: E402
from cp2 import refplanner  # noqa: E402


def _make_pack(tier: int, pack_id: str = "AFP-TEST") -> dict:
    phases = [
        "anticipation", "launch", "impact_ecu", "recoil",
        "approach", "spatial_move", "lock_on", "finisher",
    ]
    sizes = ["macro", "ms", "ecu", "low_fs" if False else "fs"]
    angles = ["low", "high", "dutch", "pov", "top"]
    moves = ["handheld", "whip", "track", "push", "tilt"]
    holds = [8, 16, 8, 32]
    frames = []
    for i in range(tier):
        cut_num = (i // 2) + 1
        panel_num = (i % 2) + 1
        gen_num = (i // 4) + 1
        frames.append({
            "cut": f"S01-C{cut_num:02d}",
            "panel": f"S01-C{cut_num:02d}-P{panel_num}",
            "gen": f"GEN-{gen_num:02d}",
            "phase": phases[i % len(phases)],
            "hold_frames": holds[i % len(holds)],
            "zone": "alley_center",
            "screen_dir": "L2R" if i % 2 == 0 else "R2L",
            "shot_size": sizes[i % len(sizes)],
            "angle": angles[i % len(angles)],
            "camera_move": moves[i % len(moves)],
            "threat_in_frame": "full" if i % 3 else "part",
            "cause_chain": "anticipation>launch>impact>recoil>trace",
            "kinetic_cue": "directional motion blur and rain spray",
        })
    return {"id": pack_id, "tier": tier, "speed_policy": "no_slow_motion", "frames": frames}


@pytest.mark.parametrize("tier", [8, 16, 32])
def test_valid_8_16_32_packs_pass_and_export_cleanly(tier: int, tmp_path: Path) -> None:
    pack = _make_pack(tier)
    findings = afp.lint_packs(24, [pack])
    assert findings == [], f"unexpected findings: {findings}"

    shots_csv = tmp_path / "action_shots.csv"
    assert afp.export_shots(24, [pack], shots_csv) == tier // 2
    proc = subprocess.run(
        [sys.executable, str(PRE_SCRIPTS / "action_lint.py"), "--shots", str(shots_csv)],
        capture_output=True, text=True,
    )
    assert proc.returncode == 0, f"action_lint failed: {proc.stdout}\n{proc.stderr}"

    edl_json = tmp_path / "action_edl.json"
    assert afp.export_edl(24, [pack], edl_json) == tier
    edl = json.loads(edl_json.read_text(encoding="utf-8"))
    assert edl["schema"] == "action-impact-edl-v1"
    assert edl["fps"] == 24
    assert edl["entries"][0]["recommended_source_head_trim_frames"] == 8
    assert all(e["hold_frames"] in (8, 16, 32, 48) for e in edl["entries"])


def test_lint_catches_sluggish_holds_and_missing_impacts() -> None:
    pack = _make_pack(8)
    for fr in pack["frames"]:
        fr["hold_frames"] = 48
        fr["shot_size"] = "ws"
    findings = afp.lint_packs(24, [pack])
    codes = {f["code"] for f in findings}
    assert "AFP02" in codes
    assert "AFP03" in codes


def test_refplanner_action_priority_fits_two_pose_panels() -> None:
    rows = [{
        "cut": "S01-C01", "t_start": "0", "t_end": "2.0",
        "characters_visible": "CHR-01;CHR-02", "location": "LOC-01",
        "props": "none", "panels": "S01-C01-P1;P2",
        "shot_size": "MS", "camera_motion": "handheld", "segment": "action",
        "has_speech": "false", "cut_audio_path": "native", "voice_ref": "",
    }]
    catalog = {
        "assets": [
            {"asset": "REF-CHR-01", "element": "A", "kind": "image", "role": "identity_ref", "subject": "CHR-01", "path": "a.png", "consent_status": "granted", "rights_ref": "R1"},
            {"asset": "REF-WRD-01", "element": "AW", "kind": "image", "role": "costume_ref", "subject": "CHR-01", "path": "aw.png", "rights_ref": "R1"},
            {"asset": "REF-CHR-02", "element": "B", "kind": "image", "role": "identity_ref", "subject": "CHR-02", "path": "b.png", "consent_status": "granted", "rights_ref": "R1"},
            {"asset": "REF-LOC-01", "element": "L", "kind": "image", "role": "location_ref", "subject": "LOC-01", "path": "l.png", "rights_ref": "R1"},
        ]
    }
    panel_assets = {
        "S01-C01-P1": {"asset": "IMG-01", "path": "p1.png", "sheet": "SHT-01"},
        "S01-C01-P2": {"asset": "IMG-02", "path": "p2.png", "sheet": "SHT-01"},
    }
    plan = refplanner.plan_references(
        "GEN-01", rows, catalog, {"images": 5, "audio": 1},
        reserve=1, panel_assets=panel_assets,
    )
    panel_refs = [e for e in plan["elements"] if e.get("role") == "storyboard_ref"]
    assert len(panel_refs) == 2
    assert any("action_keyframe_priority" in n for n in plan["planner"]["notes"])

    # Default non-action row preserves reserve=1 and required location_ref (0 panel slots)
    rows_calm = [dict(rows[0], segment="")]
    plan_calm = refplanner.plan_references(
        "GEN-01", rows_calm, catalog, {"images": 5, "audio": 1},
        reserve=1, panel_assets=panel_assets,
    )
    assert len([e for e in plan_calm["elements"] if e.get("role") == "storyboard_ref"]) == 0


def test_multipanel_animatic_build_exact_frames(tmp_path: Path) -> None:
    board = tmp_path / "04_board"
    img_dir = tmp_path / "05_sheet" / "IMG"
    board.mkdir(parents=True)
    img_dir.mkdir(parents=True)
    (tmp_path / "05_panels").symlink_to(img_dir)

    colors = [(220, 40, 40), (40, 220, 40), (40, 40, 220), (220, 220, 40), (200, 200, 200)]
    names = ["S01-C01-P1", "S01-C01-P2", "S01-C01-P3", "S01-C01-P4", "S01-C02-P1"]
    for name, color in zip(names, colors):
        Image.new("RGB", (640, 360), color).save(img_dir / f"{name}.png")

    (board / "index-header.json").write_text(json.dumps({"runtime_s": 2.333333, "fps": 24, "aspect": "16:9"}), encoding="utf-8")
    with (board / "index.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["cut", "t_start", "t_end", "panels", "camera", "transition_out", "sheet", "dialogue"])
        w.writeheader()
        w.writerow({"cut": "S01-C01", "t_start": "0", "t_end": "1.333333", "panels": "S01-C01-P1;P2;P3;P4", "camera": "handheld", "transition_out": "cut", "sheet": "", "dialogue": ""})
        w.writerow({"cut": "S01-C02", "t_start": "1.333333", "t_end": "2.333333", "panels": "S01-C02-P1", "camera": "static", "transition_out": "cut", "sheet": "", "dialogue": ""})

    res = animatic_review.build_project(tmp_path)
    assert res["ok"], f"animatic build failed: {res}"
    mp4 = tmp_path / "06_animatic" / f"v{res['version']:02d}" / "animatic.mp4"
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames", "-show_entries", "stream=nb_read_frames", "-of", "default=nw=1:nk=1", str(mp4)],
        capture_output=True, text=True, check=True,
    )
    assert int(probe.stdout.strip()) == 56


def test_render_previs_bonedry_biped_and_quadruped(tmp_path: Path) -> None:
    plateforge = REPO / "video-preproduction-skills" / "vendor" / "bonedry" / "target" / "release" / "plateforge"
    if not plateforge.is_file():
        pytest.skip("vendored plateforge not built")

    specs_dir = tmp_path / "specs"
    out_dir = tmp_path / "plates"
    specs_dir.mkdir()

    spec = {
        "schema_version": "camera-spatial-1.0",
        "project_id": "test-des90",
        "fps": 24,
        "resolution": [1280, 720],
        "subjects": [
            {"id": "HYEONJA", "position": [0.0, 1.5, 0.0], "size_m": [0.95, 0.62, 2.80]},
            {"id": "HOUND", "position": [0.0, 4.5, 0.0], "size_m": [0.75, 1.50, 1.10]},
        ],
        "obstacles": [{"id": "WALL_R", "position": [2.2, 3.0, 1.5], "size_m": [0.3, 8.0, 3.0]}],
        "shots": [{
            "id": "CAM-01",
            "scene_id": "S04",
            "purpose": "2.8m mecha vs quadruped clash",
            "motion_reason": "low angle tilt-up tracking clash",
            "duration_frames": 72,
            "subject_ids": ["HYEONJA", "HOUND"],
            "camera": {
                "sensor_width_mm": 36.0, "lens_mm": 24.0,
                "clip_start_m": 0.1, "clip_end_m": 100.0,
                "clearance_radius_m": 0.2, "interpolation": "smoothstep",
                "keyframes": [
                    {"frame": 0, "position": [-2.0, -1.8, 0.9], "target": [0.0, 2.8, 1.2], "lens_mm": 24.0},
                    {"frame": 71, "position": [-1.2, 0.2, 1.3], "target": [0.0, 3.0, 1.4], "lens_mm": 28.0},
                ],
            },
            "subject_tracks": [
                {"subject_id": "HOUND", "interpolation": "linear", "keyframes": [
                    {"frame": 0, "position": [0.0, 5.0, 0.0]},
                    {"frame": 71, "position": [0.0, 2.4, 0.0]},
                ]},
            ],
        }],
    }
    extras = {
        "mannequins": {
            "HYEONJA": {
                "rig": "biped", "facing_deg": 180,
                "motion_clip": {"sequence": [
                    {"clip": "jump_arc"},
                    {"clip": "swing_attack", "arm": "right"},
                ]},
                "equip": [{"kind": "sword", "socket": "weapon_R"}],
            },
            "HOUND": {
                "rig": "quadruped", "facing_deg": "auto",
                "motion_clip": {"clip": "quadruped_gait", "gait": "gallop", "speed": 1.6},
            },
        }
    }
    (specs_dir / "CAM-01.json").write_text(json.dumps(spec), encoding="utf-8")
    (specs_dir / "CAM-01.extras.json").write_text(json.dumps(extras), encoding="utf-8")

    items = afp.render_previs(specs_dir, out_dir, engine="bonedry")
    assert len(items) == 1
    meta = items[0]
    assert meta["engine"] == "bonedry"
    assert len(meta["plate_sha256"]) == 64
    assert Path(meta["plate"]).is_file() and Path(meta["plate"]).stat().st_size > 1000
    assert (out_dir / "plate_CAM-01.meta.json").is_file()
    assert (out_dir / "CAM-01_strip.png").is_file()
    # Raw frames cleaned up
    assert not (out_dir / "previs").exists()


def test_anchor_keyframes_and_phase_priority_preserve_inflections() -> None:
    from cp2 import paradigm_router, prompt_compile

    panels = [
        {"panel_id": "P1", "path": "p1.png", "phase": "anticipation"},
        {"panel_id": "P2", "path": "p2.png", "phase": "approach"},
        {"panel_id": "P3", "path": "p3.png", "phase": "impact_ecu"},
        {"panel_id": "P4", "path": "p4.png", "phase": "spatial_move"},
        {"panel_id": "P5", "path": "p5.png", "phase": "recoil"},
        {"panel_id": "P6", "path": "p6.png", "phase": "finisher"},
    ]
    anchored = paradigm_router._anchor_keyframes(panels, max_slots=4)
    assert [p["panel_id"] for p in anchored] == ["P1", "P3", "P5", "P6"]

    rows = [
        {"cut": "S01-C01", "t_start": "0", "t_end": "1", "shot_size": "MS", "characters_visible": "CHR-01", "camera_motion": "static", "has_speech": "false", "panels": "S01-C01-P1"},
        {"cut": "S01-C02", "t_start": "1", "t_end": "2", "shot_size": "MS", "characters_visible": "CHR-01", "camera_motion": "static", "has_speech": "false", "panels": "S01-C02-P1"},
    ]
    scores = refplanner.panel_scores(rows, frame_phases={"S01-C02-P1": "impact_ecu", "S01-C01-P1": "approach"})
    assert scores["S01-C02-P1"]["score"] > scores["S01-C01-P1"]["score"]

    # Transition bridge & keyframe sequence text builders emit structured segments + mid_beats
    flf_txt = prompt_compile._build_keyframe_bridge_block(
        {
            "duration_s": 1.5,
            "start_state": "low sprinter crouch",
            "end_state": "clean slide past beam",
            "frame_transitions": [{"t_start": 0.0, "t_end": 1.5, "action": "launch -> recoil", "camera_move": "track_r", "kinetic_cue": "marble dust"}],
            "mid_beats": [{"panel_id": "P2", "phase": "impact_ecu", "kinetic_cue": "boot spark"}],
        },
        "transition_bridge",
        is_ko=True,
    )
    assert "시작 상태" in flf_txt and "중간 경유" in flf_txt and "도착 상태" in flf_txt and "boot spark" in flf_txt

    seq_txt = prompt_compile._build_keyframe_bridge_block(
        {
            "keyframe_frames": ["a.png", "b.png", "c.png"],
            "frame_transitions": [{"from": 1, "to": 2, "t_start": 0.0, "t_end": 0.67, "action": "anticipation -> impact_ecu", "camera_move": "crash_zoom", "kinetic_cue": "ink burst"}],
            "mid_beats": [{"panel_id": "M1", "phase": "approach", "kinetic_cue": "scarf whip"}],
        },
        "keyframe_sequence",
        is_ko=False,
    )
    assert "[K1->K2]" in seq_txt and "Mid-beat (M1)" in seq_txt and "ink burst" in seq_txt


def test_compile_packets_flf2v_chain_and_keyframe_multi(tmp_path: Path) -> None:
    pack = {
        "id": "PACK-T",
        "tier": 8,
        "speed_policy": "no_slow_motion",
        "frames": [
            {"cut": "S01-C01", "panel": "S01-C01-P1", "zone": "hall", "shot_size": "ms", "angle": "low", "camera_move": "track", "phase": "anticipation", "hold_frames": 16, "kinetic_cue": "coil"},
            {"cut": "S01-C01", "panel": "S01-C01-P2", "zone": "hall", "shot_size": "ms", "angle": "side", "camera_move": "whip", "phase": "launch", "hold_frames": 8, "kinetic_cue": "dash"},
            {"cut": "S01-C01", "panel": "S01-C01-P3", "zone": "hall", "shot_size": "ecu", "angle": "dutch", "camera_move": "zoom", "phase": "impact_ecu", "hold_frames": 8, "kinetic_cue": "spark"},
            {"cut": "S01-C01", "panel": "S01-C01-P4", "zone": "hall", "shot_size": "cu", "angle": "high", "camera_move": "pull", "phase": "recoil", "hold_frames": 16, "kinetic_cue": "dust"},
            {"cut": "S01-C01", "panel": "S01-C01-P5", "zone": "hall", "shot_size": "ms", "angle": "eye", "camera_move": "back", "phase": "spatial_move", "hold_frames": 16, "kinetic_cue": "cape"},
            {"cut": "S01-C01", "panel": "S01-C01-P6", "zone": "hall", "shot_size": "cu", "angle": "low", "camera_move": "push", "phase": "finisher", "hold_frames": 16, "kinetic_cue": "flare"},
            # Different zone -> must isolate as hard cut (no morphing flf2v!)
            {"cut": "S01-C02", "panel": "S01-C02-P1", "zone": "roof", "shot_size": "macro", "angle": "eye", "camera_move": "static", "phase": "lock_on", "hold_frames": 8, "kinetic_cue": "click"},
            {"cut": "S01-C02", "panel": "S01-C02-P2", "zone": "roof", "shot_size": "ws", "angle": "high", "camera_move": "dolly", "phase": "finisher", "hold_frames": 32, "kinetic_cue": "wind"},
        ],
    }
    out_chain = tmp_path / "chain.json"
    n_chain = afp.compile_packets(24, [pack], out_chain, mode_policy="flf2v_chain", lang="ko")
    doc_c = json.loads(out_chain.read_text(encoding="utf-8"))
    # 6-frame continuous hall -> 5 overlapping flf2v pairs; roof macro->ws jumps >=3 ranks -> 2 isolated i2v micro-shots!
    assert n_chain == 7
    assert sum(1 for p in doc_c["packets"] if p["mode"] == "flf2v") == 5
    assert sum(1 for p in doc_c["packets"] if p["mode"] == "i2v" and p["hard_cut_isolated"]) == 2
    assert doc_c["packets"][1]["recommended_head_trim_frames"] == 8

    out_multi = tmp_path / "multi.json"
    n_multi = afp.compile_packets(24, [pack], out_multi, mode_policy="keyframe_multi", max_keyframes=4, lang="en")
    doc_m = json.loads(out_multi.read_text(encoding="utf-8"))
    first = doc_m["packets"][0]
    assert first["mode"] == "keyframe_multi"
    assert len(first["keyframe_frames"]) == 4
    # First, last, and highest-inflection peaks retained; omitted intermediates folded into mid_beats!
    assert first["keyframe_frames"][0] == "S01-C01-P1"
    assert first["keyframe_frames"][-1] == "S01-C01-P6"
    assert "S01-C01-P3" in first["keyframe_frames"]
    assert len(first["mid_beats"]) == 2
    assert "[K1->K2]" in first["prompt_bridge"] and "Mid-beat" in first["prompt_bridge"]
    assert n_multi == 3
