"""DES-82 regression tests: R-ANIM-2D maturity (ATD01-ATD06), motion_ref, BVH/FBX mocap, MDL/MOC IDs, Blender plate engine."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
PRE_SCRIPTS = ROOT / "video-preproduction-skills" / "scripts"
for p in (str(ROOT / "scripts"), str(PRE_SCRIPTS), str(PRE_SCRIPTS / "cp2")):
    if p not in sys.path:
        sys.path.insert(0, p)

import anim2d_bible  # noqa: E402
import genre_crosswalk  # noqa: E402
import index_lint  # noqa: E402
from cp2 import ids as cp2_ids, prompt_assemble, refplanner, stage_gate  # noqa: E402
from previs_v2v import bundle as bundle_mod, external_3d, extras_schema as xs, pipeline, planner, plate as plate_mod  # noqa: E402


SAMPLE_BVH = """HIERARCHY
ROOT Hips
{
    OFFSET 0.0 95.0 0.0
    CHANNELS 6 Xposition Yposition Zposition Zrotation Xrotation Yrotation
    JOINT Spine
    {
        OFFSET 0.0 15.0 0.0
        CHANNELS 3 Zrotation Xrotation Yrotation
        JOINT Head
        {
            OFFSET 0.0 30.0 0.0
            CHANNELS 3 Zrotation Xrotation Yrotation
            End Site
            {
                OFFSET 0.0 20.0 0.0
            }
        }
        JOINT LeftUpperArm
        {
            OFFSET -18.0 22.0 0.0
            CHANNELS 3 Zrotation Xrotation Yrotation
            JOINT LeftForeArm
            {
                OFFSET -28.0 0.0 0.0
                CHANNELS 3 Zrotation Xrotation Yrotation
                End Site
                {
                    OFFSET -24.0 0.0 0.0
                }
            }
        }
        JOINT RightUpperArm
        {
            OFFSET 18.0 22.0 0.0
            CHANNELS 3 Zrotation Xrotation Yrotation
            JOINT RightForeArm
            {
                OFFSET 28.0 0.0 0.0
                CHANNELS 3 Zrotation Xrotation Yrotation
                End Site
                {
                    OFFSET 24.0 0.0 0.0
                }
            }
        }
    }
    JOINT LeftUpLeg
    {
        OFFSET -10.0 0.0 0.0
        CHANNELS 3 Zrotation Xrotation Yrotation
        JOINT LeftLeg
        {
            OFFSET 0.0 -45.0 0.0
            CHANNELS 3 Zrotation Xrotation Yrotation
            End Site
            {
                OFFSET 0.0 -45.0 0.0
            }
        }
    }
    JOINT RightUpLeg
    {
        OFFSET 10.0 0.0 0.0
        CHANNELS 3 Zrotation Xrotation Yrotation
        JOINT RightLeg
        {
            OFFSET 0.0 -45.0 0.0
            CHANNELS 3 Zrotation Xrotation Yrotation
            End Site
            {
                OFFSET 0.0 -45.0 0.0
            }
        }
    }
}
MOTION
Frames: 24
Frame Time: 0.0416667
""" + "\n".join(
    f"{i * 4.0:.2f} 95.00 0.00  0.0 {i * 1.2:.2f} 0.0  0.0 0.0 0.0  0.0 0.0 0.0  "
    f"0.0 0.0 {-20.0 + i * 2.5:.2f}  0.0 0.0 0.0  0.0 0.0 {20.0 - i * 2.5:.2f}  0.0 0.0 0.0  "
    f"0.0 {i * 2.0 - 20.0:.2f} 0.0  0.0 15.0 0.0  0.0 {20.0 - i * 2.0:.2f} 0.0  0.0 15.0 0.0"
    for i in range(24)
) + "\n"


def test_anim2d_bible_presets_init_and_atd_codes(tmp_path: Path) -> None:
    expected_13 = {
        "shonen_action", "shojo_romance", "iyashikei_soft", "hand_painted_pastoral",
        "chibi_sd", "noir_graphic", "korean_webtoon_digital", "manga_screentone",
        "claymation_look", "paper_cut_look", "pixel_art", "painted_25d", "classic_2d_feature",
    }
    assert set(anim2d_bible.ANIM2D_PRESETS) == expected_13
    for pid, preset in anim2d_bible.ANIM2D_PRESETS.items():
        txt = json.dumps(preset, ensure_ascii=False)
        assert not anim2d_bible.BRAND_LEAK_RE.search(txt), f"brand leak in {pid}"

    assert "Ghibli" not in anim2d_bible.sanitize_brand_aliases("Ghibli style background")
    assert "지브리" not in anim2d_bible.sanitize_brand_aliases("지브리풍")

    # Non-2D is not_applicable
    (tmp_path / "00_brief").mkdir()
    (tmp_path / "00_brief" / "GPR.json").write_text(json.dumps({"route": "R-LIVE"}), encoding="utf-8")
    assert anim2d_bible.check_project(tmp_path)["status"] == "not_applicable"

    proj = tmp_path / "proj2d"
    (proj / "00_brief").mkdir(parents=True)
    (proj / "00_brief" / "GPR.json").write_text(
        json.dumps({"route": "R-ANIM-2D", "axes": {"medium_family": {"values": ["anim_2d"]}, "anim_style": {"values": ["shonen_action"]}}}),
        encoding="utf-8",
    )
    assert any(f["code"] == "ATD01" for f in anim2d_bible.check_project(proj, stage="p2")["findings"])
    assert anim2d_bible.init_bible(proj, anim_style="shonen_action")["status"] == "created"
    assert anim2d_bible.check_project(proj, stage="p2")["status"] == "pass"

    # Inject brand leak, missing chart/timing, live-action/3D contamination, and panel saturation drift
    bd_path = proj / "02_bible" / "ANIM2D_BIBLE.json"
    bd = json.loads(bd_path.read_text(encoding="utf-8"))
    bd["render_style_lock_en"] = "MAPPA style 2D"
    bd["color_chart"]["shadow_tint"] = ""
    bd["lip_flap_rule"] = ""
    bd_path.write_text(json.dumps(bd), encoding="utf-8")
    (proj / "06_prompt").mkdir(parents=True)
    (proj / "06_prompt" / "VPR-01.md").write_text("16:9 3D CGI subsurface scattering live-action", encoding="utf-8")
    panels = proj / "04_board" / "panels"
    panels.mkdir(parents=True)
    im1 = Image.new("RGB", (128, 128), (120, 120, 120))
    im2 = Image.new("RGB", (128, 128), (255, 0, 0))
    d2 = ImageDraw.Draw(im2)
    for k in range(0, 128, 4):
        d2.line([(k, 0), (k, 128)], fill=(0, 0, 0), width=1)
    im1.save(panels / "S01-C01-P1.png")
    im2.save(panels / "S01-C02-P1.png")
    codes = {f["code"] for f in anim2d_bible.check_project(proj, stage="p6")["findings"]}
    assert {"ATD02", "ATD03", "ATD04", "ATD05", "ATD06"} <= codes


def test_anim2d_crosswalk_and_prompt_assemble_lip_flap() -> None:
    gpr_2d = {
        "route": "R-ANIM-2D",
        "axes": {"medium_family": {"values": ["anim_2d"]}, "anim_style": {"values": ["korean_webtoon_digital"]}},
    }
    ctx = genre_crosswalk.resolve_genre_context(gpr_2d)
    assert ctx["lookdev_preset"] == "korean_webtoon_digital"
    assert "webtoon" in ctx["prompt_style_lock"].lower()

    sources = {
        "gpr": gpr_2d,
        "look": "",
        "lookdev": None,
        "anim2d_bible": None,
        "dnt": "",
        "characters": {},
        "wardrobes": {},
        "locations": {},
        "cty": {},
        "conti": {"cty_axis_notes": ""},
        "wld_forbidden": "",
        "snd_summary": "",
        "snd_cues": [],
        "vfx_sound_cues": [],
        "music_rhythm": "",
        "diegetic_clauses": [],
        "board_rows": [{"cut": "S01-C01", "has_speech": "true", "dialogue": "D001"}],
    }
    en = prompt_assemble._render_fixed_blocks(sources, "9:16", "native", "en")
    assert "webtoon" in en["B1"].lower()
    assert "3-shape mouth flaps" in en["B1"]
    assert "live-action" not in en["B1"].lower()
    assert "3d cgi" not in en["B1"].lower()

    ko = prompt_assemble._render_fixed_blocks(sources, "9:16", "native", "ko")
    assert "3단계 입 모양 플랩" in ko["B1"]
    assert "실사" not in ko["B1"]


def test_mdl_moc_ids_stage_gate_and_index_lint_optional_cols() -> None:
    assert cp2_ids.parse_ref("MDL-01@v1").prefix == "MDL"
    assert cp2_ids.parse_ref("MOC-02@v1").prefix == "MOC"
    assert stage_gate.PREFIX_STAGE["MDL"] == "P2"
    assert stage_gate.PREFIX_STAGE["MOC"] == "P3"
    assert index_lint.REF_FIELDS["motion_ref"] == "REF"
    assert index_lint.REF_FIELDS["mocap"] == "MOC"
    assert index_lint.REF_FIELDS["model_3d"] == "MDL"
    for col in ("motion_ref", "mocap", "model_3d"):
        assert col not in index_lint.REQUIRED


def test_refplanner_motion_ref_video_slot_and_upload_order() -> None:
    rows = [{
        "cut": "S01-C01",
        "t_start": "0.0",
        "t_end": "4.0",
        "shot_size": "MS",
        "characters_visible": "CHR-01",
        "location": "LOC-01",
        "motion_ref": "REF-MOT-01@v1",
        "has_speech": "false",
        "panels": "S01-C01-P1",
    }]
    catalog = {
        "assets": [
            {"asset": "REF-CHR-01@v1", "element": "chr", "kind": "image", "role": "identity_ref", "subject": "CHR-01", "path": "05_sheet/chr.png"},
            {"asset": "REF-MOT-01@v1", "element": "mot", "kind": "video", "role": "motion_ref", "subject": "MOT-01", "path": "04_board/previs/mot.mp4"},
        ]
    }
    plan = refplanner.plan_references("GEN-01", rows, catalog, caps={"images": 4, "videos": 1, "audio": 1})
    assert plan["slot_budget"]["videos"] == 1
    assert any(u["kind"] == "video" and u["asset"] == "REF-MOT-01@v1" for u in plan["uploads"])
    order = refplanner.upload_order(plan)
    assert [o["kind"] for o in order] == ["image", "video"]


def test_extras_schema_mocap_and_planner_escalation() -> None:
    good = {
        "glb_assets": {"CH01": "assets/hero.glb"},
        "mannequins": {"CH01": {"mocap": {"path": "mocap/walk.bvh", "up": "y", "foot_lock": True, "denoise": 2}}},
    }
    assert xs.validate_extras(good) == []
    assert xs.is_complex_motion(good["mannequins"]["CH01"]) is True
    assert xs.has_skeletal_3d(good) is True

    bad = {"mannequins": {"CH01": {"mocap": {"path": "../evil.bvh"}}}}
    assert xs.validate_extras(bad)

    bad_fmt = {"mannequins": {"CH01": {"mocap": {"path": "walk.exe"}}}}
    assert xs.validate_extras(bad_fmt)

    intent = {"camera": {"move": "static"}, "subjects": [], "mocap": {"path": "walk.bvh"}}
    assert planner.classify_intent(intent)["class"] == "M4"

    fbx_extras = {"mannequins": {"CH01": {"mocap": {"path": "walk.fbx"}}}}
    assert xs.has_fbx_mocap(fbx_extras) is True


def test_live_bvh_mocap_render_bonedry_and_blender_and_stills(tmp_path: Path) -> None:
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("ffmpeg/ffprobe missing")
    specs_dir = tmp_path / "04_board" / "previs" / "specs"
    specs_dir.mkdir(parents=True)
    bvh_path = specs_dir / "walk.bvh"
    bvh_path.write_text(SAMPLE_BVH, encoding="utf-8")

    spec = {
        "schema_version": "camera-spatial-1.0",
        "version": "1.0",
        "artifact_id": "CAM-01",
        "project_id": "des82_mocap",
        "fps": 24,
        "resolution": [1280, 720],
        "subjects": [{"id": "CH01", "size_m": [0.5, 0.35, 1.75], "position": [0.0, 0.0, 0.0], "color_rgba": [0.82, 0.35, 0.25, 1.0]}],
        "obstacles": [],
        "shots": [{
            "id": "S01-C01",
            "scene_id": "S01",
            "purpose": "DES-82 BVH mocap test",
            "duration_frames": 24,
            "subject_ids": ["CH01"],
            "motion_reason": "skeletal BVH walk",
            "subject_tracks": [],
            "camera": {
                "move": "dolly",
                "lens_mm": 35.0,
                "sensor_width_mm": 36.0,
                "clip_start_m": 0.1,
                "clip_end_m": 100.0,
                "roll_deg": 0.0,
                "interpolation": "linear",
                "keyframes": [
                    {"frame": 0, "position": [0.0, -4.5, 1.6], "target": [0.0, 0.0, 1.0]},
                    {"frame": 23, "position": [1.5, -3.5, 1.5], "target": [0.5, 0.0, 1.0]},
                ],
            },
        }],
    }
    spec_path = specs_dir / "CAM-01@v1.json"
    spec_path.write_text(json.dumps(spec), encoding="utf-8")
    extras_path = specs_dir / "CAM-01@v1.extras.json"
    extras_path.write_text(json.dumps({"mannequins": {"CH01": {"facing_deg": 0, "mocap": {"path": "walk.bvh", "up": "y", "foot_lock": True, "denoise": 2}}}}), encoding="utf-8")

    def run_cmd(cmd):
        p = subprocess.run(cmd, capture_output=True, text=True)
        return p.returncode, p.stdout, p.stderr

    target = plate_mod.PlateSpec(fps=24, frames=24, width=1280, height=720)

    # 1. BoneDry plateforge live BVH mocap render
    bd_out = plate_mod.render_plate(spec_path, tmp_path / "bd", shot_id="S01-C01", engine="bonedry", extras=extras_path, runner=run_cmd)
    assert bd_out.is_file() and bd_out.stat().st_size > 0
    assert plate_mod.check_plate(bd_out, target, max_clip_s=15.0, runner=run_cmd) == []
    bd_bn11 = bundle_mod.check_plate_motion_bn11(bd_out, camera_move="dolly")
    assert bd_bn11["passed"] is True, bd_bn11

    # 2. Pipeline --plate-engine blender live BVH mocap render
    if shutil.which("blender"):
        (tmp_path / "04_board" / "index-header.json").write_text(json.dumps({"fps": 24, "aspect": "16:9", "audio_path": "native"}), encoding="utf-8")
        (tmp_path / "04_board" / "index.csv").write_text("cut,render_mode,previs_ref\nS01-C01,previs_v2v,CAM-01@v1\n", encoding="utf-8")
        p_res = pipeline.run_cut(tmp_path, "S01-C01", stage="plate", runners=pipeline.Runners(run=run_cmd), plate_engine="blender")
        assert p_res["status"] == "ok", p_res
        meta = json.loads((tmp_path / "04_board" / "previs" / "S01-C01" / "plate_meta.json").read_text(encoding="utf-8"))
        assert meta["engine"] == "BLENDER"
        bl_plate = tmp_path / "04_board" / "previs" / "S01-C01" / "plate_S01-C01.mp4"
        assert bundle_mod.check_plate_motion_bn11(bl_plate, camera_move="dolly")["passed"] is True

        # 3. Storyboard stills extraction
        stills_res = external_3d.render_storyboard_stills(
            spec_path, "S01-C01", tmp_path / "stills", frames=("start", "end"),
            extras=json.loads(extras_path.read_text(encoding="utf-8")), base_dir=specs_dir, runner=run_cmd,
        )
        assert Path(stills_res["stills"]["start"]).is_file()
        assert Path(stills_res["stills"]["end"]).is_file()
        with Image.open(stills_res["stills"]["start"]) as im:
            assert im.size == (1280, 720)
