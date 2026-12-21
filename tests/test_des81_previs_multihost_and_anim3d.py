"""DES-81 regression tests: multi-host previs adapters, external/Blender 3D bridge, R-ANIM-3D lookdev."""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PRE_SCRIPTS = ROOT / "video-preproduction-skills" / "scripts"
for p in (str(ROOT / "scripts"), str(PRE_SCRIPTS), str(PRE_SCRIPTS / "cp2")):
    if p not in sys.path:
        sys.path.insert(0, p)

import anim3d_lookdev  # noqa: E402
import genre_crosswalk  # noqa: E402
import suggest_cards  # noqa: E402
from cp2 import prompt_assemble  # noqa: E402
from previs_v2v import bundle as bundle_mod, external_3d, hosts, plate as plate_mod  # noqa: E402
from previs_v2v.motion_transfer import MotionTransferRequest  # noqa: E402


def test_multihost_registry_and_dreamina_adapter(tmp_path: Path) -> None:
    assert "dreamina" in hosts.AVAILABLE
    assert "newtake" in hosts.AVAILABLE
    adapter = hosts.get_adapter("dreamina")
    assert adapter.host == "dreamina"
    assert hosts.get_adapter("dreamina_canvas").host == "dreamina"

    plate = tmp_path / "plate.mp4"
    ref1 = tmp_path / "chr.png"
    req = MotionTransferRequest(
        mode="video_edit",
        prompt="Stylized 3D character walks forward.",
        duration_s=5.0,
        aspect="16:9",
        motion_source=plate,
        reference_images=(ref1,),
        resolution="480p",
    )
    assert adapter.validate(req) == []
    call = adapter.prepare(req, model="seedance-2.0", max_credits=20, out_file=tmp_path / "out.mp4")
    assert call.command[:4] == ("dreamina-canvas", "node", "create", "video")
    assert "--mode" in call.command and "m2v" in call.command
    assert "--credit-ceiling" in call.command and "20" in call.command
    env = call.envelope()
    assert env["format"] == "sequence-generation-call/1"
    assert env["submitted"] is False
    assert len(env["call_sha256"]) == 64

    # Mocked submit success and credit-cap block
    res_ok = adapter.submit(
        call,
        runner=lambda cmd: (0, json.dumps({"status": "ok", "node_id": "n1"}), ""),
        sleeper=lambda _: None,
    )
    assert res_ok.status == "ok" and res_ok.attempts == 1

    res_cap = adapter.submit(
        call,
        runner=lambda cmd: (1, json.dumps({"error": "credit-ceiling exceeded"}), ""),
        sleeper=lambda _: None,
    )
    assert res_cap.status == "BLOCKED" and res_cap.blocked == "credit_cap"

    # Model resolution via mocked runner
    model_id = adapter.resolve_model(
        lambda cmd: (0, json.dumps({"models": [{"id": "sd-m2v", "modes": ["m2v"]}]}), ""),
        req,
    )
    assert model_id == "sd-m2v"


def test_newtake_adapter_envelope_and_mcp_block(tmp_path: Path) -> None:
    adapter = hosts.get_adapter("newtake")
    assert adapter.host == "newtake"
    assert hosts.get_adapter("newtake_canvas").host == "newtake"

    req = MotionTransferRequest(
        mode="video_edit",
        prompt="3D stylized hero turn.",
        duration_s=4.0,
        aspect="9:16",
        motion_source=tmp_path / "plate.mp4",
        reference_images=(tmp_path / "ref.png",),
        resolution="480p",
    )
    assert adapter.validate(req) == []
    call = adapter.prepare(req, model="nt-video-1", max_credits=None, out_file=tmp_path / "clip01.mp4")
    assert call.tool == "mcp:newtake/create_node"
    assert call.arguments["nodeType"] == "video"
    assert call.arguments["intent"] == "edit"
    assert call.arguments["run"] is False
    assert call.arguments["idempotencyKey"].startswith("previs-clip01-")
    assert len(call.arguments["left"]) == 2

    # Default runner never fakes execution; returns BLOCKED(user_action)
    res_blk = adapter.submit(call, runner=adapter.default_runner, sleeper=lambda _: None)
    assert res_blk.status == "BLOCKED" and res_blk.blocked == "user_action"
    assert adapter.recovery_hint(res_blk)


def test_external_3d_envelopes_and_blender_script(tmp_path: Path) -> None:
    d3d = external_3d.prepare_dreamina_model3d(
        mode="image_to_3d",
        prompt="Stylized 3D fox character",
        refs=["node:img_01"],
        views=["node:img_01=front"],
        credit_ceiling=15,
    )
    assert d3d.command[:4] == ("dreamina-canvas", "node", "create", "model3d")
    assert "--view" in d3d.command and "--dry-run" in d3d.command
    assert d3d.envelope()["submitted"] is False

    with pytest.raises(ValueError, match="image_to_3d"):
        external_3d.prepare_dreamina_model3d(mode="text_to_3d", prompt="chair", views=["node:x=front"])

    n3d = external_3d.prepare_newtake_3d_previs(
        project_id="proj-uuid",
        prompt="Block out a 3D courtyard dolly shot.",
        agent_mode="previs",
        aspect="16:9",
        duration_s=10,
    )
    assert n3d.tool == "mcp:newtake/run_3d_previs"
    assert n3d.arguments["generationSettings"]["durationSeconds"] == 10
    assert n3d.envelope()["submitted"] is False

    with pytest.raises(ValueError, match="duration_s"):
        external_3d.prepare_newtake_3d_previs(project_id="p", prompt="x", agent_mode="previs", duration_s=90)

    spec = {
        "fps": 24,
        "resolution": [320, 180],
        "subjects": [{"id": "CH01", "size_m": [0.5, 0.35, 1.75], "position": [0, 0, 0]}],
        "obstacles": [],
        "shots": [{
            "id": "SH01",
            "duration_frames": 12,
            "camera": {
                "lens_mm": 35,
                "sensor_width_mm": 36,
                "keyframes": [
                    {"frame": 0, "position": [0, -5, 1.6], "target": [0, 0, 0.9]},
                    {"frame": 11, "position": [1, -4, 1.6], "target": [0, 0, 0.9]},
                ],
            },
        }],
    }
    script = external_3d.build_blender_plate_script(spec, "SH01", tmp_path / "frames")
    assert "BLENDER_WORKBENCH" in script
    assert "PrevisCam" in script


def test_import_external_plate_strips_audio_and_checks_motion(tmp_path: Path) -> None:
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("ffmpeg/ffprobe missing")
    import subprocess  # noqa: PLC0415

    # Generate a 1.5s 1280x720 moving testsrc clip WITH an audio track
    src = tmp_path / "ext_with_audio.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", "testsrc=duration=1.5:size=1280x720:rate=24",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=1.5",
            "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(src),
        ],
        check=True,
    )
    res = external_3d.import_external_plate(tmp_path, "S01-C01", src, source_engine="BLENDER", camera_move="dolly")
    assert res["status"] == "ok", res
    assert res["meta"]["has_audio"] is False
    assert res["meta"]["engine"] == "BLENDER"
    assert res["meta"]["bn11"]["passed"] is True
    assert (tmp_path / "04_board" / "previs" / "S01-C01" / "plate_S01-C01.mp4").is_file()
    assert (tmp_path / "04_board" / "previs" / "S01-C01" / "plate_meta.json").is_file()


def test_anim3d_lookdev_presets_init_and_lkd_codes(tmp_path: Path) -> None:
    assert len(anim3d_lookdev.ANIM3D_PRESETS) == 7
    for pid, p in anim3d_lookdev.ANIM3D_PRESETS.items():
        text = json.dumps(p, ensure_ascii=False)
        assert not anim3d_lookdev.BRAND_LEAK_RE.search(text), f"brand leaked in preset {pid}"

    assert "Pixar" not in anim3d_lookdev.sanitize_brand_aliases("Pixar 스타일로 만들어줘")
    assert "픽사" not in anim3d_lookdev.sanitize_brand_aliases("픽사풍 3D")

    # Non-3D project is not_applicable
    (tmp_path / "00_brief").mkdir()
    (tmp_path / "00_brief" / "GPR.json").write_text(json.dumps({"route": "R-LIVE"}), encoding="utf-8")
    assert anim3d_lookdev.check_project(tmp_path)["status"] == "not_applicable"

    # R-ANIM-3D without LOOKDEV.json -> LKD01
    proj = tmp_path / "proj3d"
    (proj / "00_brief").mkdir(parents=True)
    (proj / "00_brief" / "GPR.json").write_text(
        json.dumps({"route": "R-ANIM-3D", "axes": {"medium_family": {"values": ["anim_3d"]}, "anim_style": {"values": ["cel_shaded_3d"]}}}),
        encoding="utf-8",
    )
    res_miss = anim3d_lookdev.check_project(proj, stage="p2")
    assert any(f["code"] == "LKD01" for f in res_miss["findings"])

    # Init creates clean LOOKDEV.json + LOOK.md and passes cleanly
    init_res = anim3d_lookdev.init_lookdev(proj, anim_style="cel_shaded_3d")
    assert init_res["status"] == "created"
    assert anim3d_lookdev.check_project(proj, stage="p2")["status"] == "pass"

    # Inject live-action contamination in VPR + photoreal guard in previs prompt + brand leak in LOOKDEV
    (proj / "06_prompt").mkdir(parents=True)
    (proj / "06_prompt" / "VPR-01.md").write_text("16:9 cinematic live-action, fine film grain.", encoding="utf-8")
    (proj / "04_board" / "previs" / "S01-C01").mkdir(parents=True)
    (proj / "04_board" / "previs" / "S01-C01" / "v2v_prompt.txt").write_text(
        "Rebuild into photorealistic subjects.", encoding="utf-8"
    )
    ld_path = proj / "02_bible" / "LOOKDEV.json"
    ld = json.loads(ld_path.read_text(encoding="utf-8"))
    ld["render_style_lock_en"] = "Pixar style 3D."
    ld["three_point_rig"]["rim"] = ""
    ld["materials"]["cloth"] = ""
    ld_path.write_text(json.dumps(ld), encoding="utf-8")
    codes = {f["code"] for f in anim3d_lookdev.check_project(proj, stage="p6")["findings"]}
    assert {"LKD02", "LKD03", "LKD04", "LKD05", "LKD06"} <= codes


def test_genre_crosswalk_prompt_assemble_and_bundle_anim3d_guards() -> None:
    gpr_3d = {
        "route": "R-ANIM-3D",
        "axes": {"medium_family": {"values": ["anim_3d"]}, "anim_style": {"values": ["cel_shaded_3d"]}},
    }
    ctx = genre_crosswalk.resolve_genre_context(gpr_3d)
    assert ctx["lookdev_preset"] == "cel_shaded_3d"
    assert "Cel-shaded 3D" in ctx["prompt_style_lock"]

    base_sources = {
        "gpr": gpr_3d,
        "look": "",
        "lookdev": None,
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
    }
    blocks_3d_en = prompt_assemble._render_fixed_blocks(base_sources, "16:9", "native", "en")
    assert "live-action" not in blocks_3d_en["B1"].lower()
    assert "film grain" not in blocks_3d_en["B1"].lower()
    assert "cel-shaded 3d" in blocks_3d_en["B1"].lower()

    blocks_3d_ko = prompt_assemble._render_fixed_blocks(base_sources, "9:16", "native", "ko")
    assert "실사" not in blocks_3d_ko["B1"]
    assert "필름 그레인" not in blocks_3d_ko["B1"]

    # Default / live-action remains exact live-action phrasing
    live_sources = {**base_sources, "gpr": {"route": "R-LIVE", "axes": {"medium_family": {"values": ["live_action"]}}}}
    blocks_live = prompt_assemble._render_fixed_blocks(live_sources, "9:16", "native", "en")
    assert "cinematic live-action" in blocks_live["B1"]
    assert "fine film grain" in blocks_live["B1"]

    # Bundle guard switches to 3D animated guard for anim_3d, photoreal unchanged for live
    g_3d = bundle_mod.build_realism_guard_block("pill", medium_family="anim_3d", style_lock="Cel-shaded 3D.")
    assert "3D animated subjects" in g_3d and "photorealistic" not in g_3d
    assert "Render style lock: Cel-shaded 3D." in g_3d
    g_live = bundle_mod.build_realism_guard_block("pill")
    assert "photorealistic subjects" in g_live


def test_route_registry_and_suggest_cards_promoted() -> None:
    reg = json.loads((ROOT / "references" / "route-registry.json").read_text(encoding="utf-8"))
    assert reg["routes"]["R-ANIM-3D"]["status"] == "implemented"
    assert reg["routes"]["R-ANIM-2D"]["status"] == "implemented"
    assert reg["routes"]["R-MOTION-COMIC"]["status"] == "draft"
    assert "R-ANIM-3D" not in suggest_cards.DRAFT_ROUTES
    assert "R-ANIM-2D" not in suggest_cards.DRAFT_ROUTES
