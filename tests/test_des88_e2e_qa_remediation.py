"""DES-88 E2E QA remediation regression tests (Pre, Pre->Pro, Pro, Wave 2, Previs, Direct-Edit)."""
from __future__ import annotations

import csv
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[1]
PRE_SCRIPTS = ROOT / "video-preproduction-skills" / "scripts"
PRO_ROOT = ROOT / "video-production-skills"
POST_ROOT = ROOT / "video-postproduction-skills"
for p in (ROOT / "scripts", PRE_SCRIPTS, PRO_ROOT, POST_ROOT):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import anim2d_bible  # noqa: E402
import anim3d_lookdev  # noqa: E402
import apply_previs_plan  # noqa: E402
from cp2 import credit_gate, prompt_assemble, stage_gate  # noqa: E402
import cue_sheet  # noqa: E402
from previs_v2v import external_3d, plate  # noqa: E402
from previs_v2v.hosts import dreamina as dhost, newtake as nhost  # noqa: E402
from previs_v2v.motion_transfer import MotionTransferRequest  # noqa: E402
import production_audio_assets as paa  # noqa: E402
import project_pro_to_post as p2p  # noqa: E402
import prompt_lint  # noqa: E402
import stage_bridge  # noqa: E402
from production import canvas_graph, quality as prod_quality  # noqa: E402
from postproduction.edit_models import DeliveryProfile  # noqa: E402


def test_anim_negative_b7_does_not_self_fail_and_stage_gate_enforces(tmp_path: Path):
    proj = tmp_path / "anim2d"
    (proj / "00_brief").mkdir(parents=True)
    (proj / "02_bible").mkdir(parents=True)
    (proj / "06_prompt").mkdir(parents=True)
    (proj / "00_brief/GPR.json").write_text(json.dumps({"route": "R-ANIM-2D"}), encoding="utf-8")
    anim2d_bible.init_bible(proj, anim_style="shonen_action")
    (proj / "06_prompt/VPR-01.md").write_text(
        "[B1]\n2D cel anime hero.\n[B7]\nNo live-action footage, no 3D CGI shading, no subsurface scattering, no fine film grain.\n",
        encoding="utf-8",
    )
    res_2d = anim2d_bible.check_project(proj, stage="p6")
    assert res_2d["status"] == "pass", res_2d

    # Color chart brand leak is now detected
    bp = proj / "02_bible/ANIM2D_BIBLE.json"
    bd = json.loads(bp.read_text(encoding="utf-8"))
    bd["color_chart"]["skin"] = "Ghibli watercolor warm peach"
    bp.write_text(json.dumps(bd), encoding="utf-8")
    codes = {f["code"] for f in anim2d_bible.check_project(proj, stage="p2")["findings"]}
    assert "ATD02" in codes

    # stage_gate wires ATD errors
    found, missing, problems = stage_gate._stage_artifacts(proj, "P2", {})
    assert any("ATD02" in p for p in problems)

    # 3D illumination lighting terms do not trigger LKD02 brand leak
    assert not anim3d_lookdev.BRAND_LEAK_RE.search("Stylized 3D CGI with soft ambient illumination.")
    assert anim3d_lookdev.BRAND_LEAK_RE.search("Pixar style 3D render")
    proj3 = tmp_path / "anim3d"
    (proj3 / "00_brief").mkdir(parents=True)
    (proj3 / "06_prompt").mkdir(parents=True)
    (proj3 / "00_brief/GPR.json").write_text(json.dumps({"route": "R-ANIM-3D"}), encoding="utf-8")
    anim3d_lookdev.init_lookdev(proj3, anim_style="stylized_family_3d")
    (proj3 / "06_prompt/VPR-01.md").write_text(
        "[B1]\nStylized 3D hero with soft ambient illumination.\n[B7]\nNo live-action footage, no film grain.\n",
        encoding="utf-8",
    )
    assert anim3d_lookdev.check_project(proj3, stage="p6")["status"] == "pass"


def test_ledger_pins_preserves_sha256_and_p5b_voice_paths_match(tmp_path: Path):
    voice_f = tmp_path / "02_assets/voice/hero.wav"
    voice_f.parent.mkdir(parents=True)
    voice_f.write_bytes(b"RIFFfakewav")
    expected_sha = hashlib.sha256(voice_f.read_bytes()).hexdigest()
    (tmp_path / "ledger.json").write_text(json.dumps({
        "artifacts": {
            "REF-CHR-01-voice": [{"version": 1, "status": "current", "path": "02_assets/voice/hero.wav", "sha256": expected_sha}]
        }
    }), encoding="utf-8")
    _, _, refs = prompt_assemble._load_ledger_pins(tmp_path)
    assert refs["REF-CHR-01-voice"]["sha256"] == expected_sha

    # Voice manifest placed under 02_bible/voice/voice-manifest.json works in BOTH stage_gate and stage_bridge
    vm = tmp_path / "02_bible/voice/voice-manifest.json"
    vm.parent.mkdir(parents=True)
    vm.write_text("{}", encoding="utf-8")
    _, missing, _ = stage_gate._stage_artifacts(tmp_path, "P5B_VOICE", {})
    assert missing == []
    resolved = stage_bridge._resolve_placeholders("check <VOICE_MANIFEST_JSON>", tmp_path)
    assert "<VOICE_MANIFEST_JSON>" not in resolved


def test_credit_gate_counts_gmf_previs_and_apply_cli_require_written(tmp_path: Path):
    (tmp_path / "04_board/previs/specs").mkdir(parents=True)
    (tmp_path / "04_board/previs/intent").mkdir(parents=True)
    (tmp_path / "04_board/previs/S01-C02").mkdir(parents=True)
    (tmp_path / "04_board/previs/S01-C02/v2v_prompt.txt").write_text("dolly", encoding="utf-8")
    (tmp_path / "06_prompt").mkdir(parents=True)
    (tmp_path / "06_prompt/VPR-01.md").write_text("x", encoding="utf-8")
    (tmp_path / "generation-manifest-v1.json").write_text(json.dumps({
        "gens": [{"id": "GEN-01"}, {"id": "PV-S01-C02"}]
    }), encoding="utf-8")
    assert credit_gate._count_video_gens(tmp_path) == 2
    assert credit_gate.build_bundle_summary(tmp_path)["targets"]["video_gens"] == 2

    (tmp_path / "04_board/index-header.json").write_text(json.dumps({"fps": 24, "aspect": "16:9"}), encoding="utf-8")
    with (tmp_path / "04_board/index.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["cut", "t_start", "t_end", "render_mode", "previs_ref"])
        w.writeheader()
        w.writerow({"cut": "C1", "t_start": "0", "t_end": "5", "render_mode": "", "previs_ref": "CAM-01@v1"})
    (tmp_path / "04_board/previs/specs/CAM-01@v1.json").write_text(json.dumps({
        "fps": 24, "shots": [{"id": "C1", "duration_frames": 120, "camera": {"lens_mm": 35, "keyframes": [
            {"frame": 0, "position": [0, -6, 1.6], "target": [0, 0, 1.5]},
            {"frame": 119, "position": [0, -3, 1.6], "target": [0, 0, 1.5]}]}}]
    }), encoding="utf-8")
    (tmp_path / "04_board/previs/intent/C1.json").write_text(json.dumps({
        "format": "previs-intent/1", "cut": "C1", "camera": {"move": "dolly", "magnitude": "large"}
    }), encoding="utf-8")
    rc = apply_previs_plan.main(["--project", str(tmp_path), "--apply", "--require-written", "--json"])
    assert rc == 1


def test_scaffold_clockrate_fps_and_production_audio_assets_integrity(tmp_path: Path):
    assert p2p._to_clock_rate(24) == {"num": 24, "den": 1}
    assert p2p._to_clock_rate(23.976) == {"num": 24000, "den": 1001}
    assert p2p._is_valid_fps({"num": 24, "den": 1}) is True

    (tmp_path / "04_board").mkdir(parents=True)
    (tmp_path / "04_board/index-header.json").write_text(json.dumps({"fps": 24, "aspect": "16:9"}), encoding="utf-8")
    p2p.scaffold_post_inputs(tmp_path)
    prof = json.loads((tmp_path / "09_delivery/delivery-profile.json").read_text(encoding="utf-8"))
    assert prof["fps"] == {"num": 24, "den": 1}
    parsed = DeliveryProfile.model_validate({
        "id": prof["id"], "width": 1920, "height": 1080, "fps": prof["fps"],
        "sample_rate": 48000, "channels": 2, "container": "mp4",
        "video_codec": "h264", "audio_codec": "aac",
    })
    assert parsed.fps.num == 24

    # production_audio_assets: D01/E01-D002 capture, MPR immutability, fish-audio auto-hash, vacuous verify block
    proj = tmp_path / "w2"
    (proj / "01_story").mkdir(parents=True)
    (proj / "04_board").mkdir(parents=True)
    (proj / "06_prompt").mkdir(parents=True)
    (proj / "02_assets/voice").mkdir(parents=True)
    vref = proj / "02_assets/voice/chr01.wav"
    vref.write_bytes(b"fakewav")
    (proj / "01_story/SCR.md").write_text("D01: CHR-01: 안녕\nE01-D002: CHR-01: 시작하자\n", encoding="utf-8")
    (proj / "04_board/index-header.json").write_text(json.dumps({"runtime_s": 12.0}), encoding="utf-8")
    with (proj / "04_board/index.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["cut", "t_start", "t_end", "dialogue", "render_mode", "cut_audio_path"])
        w.writeheader()
        w.writerow({"cut": "S01-C01", "t_start": "0", "t_end": "4", "dialogue": "D01;E01-D002", "render_mode": "previs_v2v", "cut_audio_path": "separate"})
    (proj / "06_prompt/narration-plan-v1.json").write_text(json.dumps({
        "segments": [{"cut": "S01-C02", "dialogue_id": "D003", "text": "내레이션", "backend": "fish-audio", "voice_ref": "02_assets/voice/chr01.wav"}]
    }), encoding="utf-8")
    mpr = proj / "06_prompt/MPR-01.map.json"
    mpr.write_text(json.dumps({"mus_id": "MUS-01", "providers": {"ace_music": {}}}), encoding="utf-8")
    mpr_before = mpr.read_bytes()

    manifest = paa.plan_audio_assets(proj)
    assert mpr.read_bytes() == mpr_before
    dids = {j["dialogue_id"] for j in manifest["voice_jobs"]}
    assert {"D01", "E01-D002", "D003"} <= dids
    nar_j = next(j for j in manifest["voice_jobs"] if j["dialogue_id"] == "D003")
    assert nar_j["backend"] == "fish-audio" and nar_j["voice_ref_sha256"]

    stems_dir = proj / "07_takes/audio_stems"
    stems_dir.mkdir(parents=True)
    (stems_dir / "production-audio-manifest-v1.json").write_text(json.dumps(manifest), encoding="utf-8")
    (stems_dir / "generated-audio-stems-v1.json").write_text(json.dumps({"format": "generated-audio-stems/1", "stems": {}}), encoding="utf-8")
    v_res = paa.verify_audio_assets(proj)
    assert v_res["ok"] is False and any("missing planned Wave 2 stem" in p for p in v_res["problems"])


def test_previs_hosts_newtake_canvas_external_3d_and_lints(tmp_path: Path):
    assert dhost.classify({"schemaVersion": 2, "ok": False, "errorCode": "CREDIT_EXCEEDED"}, "", returncode=0) == "credit_cap"
    adapter = nhost.NewtakeAdapter()
    req = MotionTransferRequest(mode="i2v", prompt="hero turn", duration_s=4.0, aspect="9:16", first_frame=tmp_path / "f.png", resolution=None)
    assert adapter.resolve_model(lambda _: (1, "", ""), req) != "newtake-video-default"
    prep = adapter.prepare(req, model="seedance-2.0", max_credits=None, out_file=tmp_path / "out.mp4")
    assert "resolution" not in prep.arguments["params"]

    # canvas_graph newtake_canvas preserves last_frame + refs via left[]
    from production.canvas_graph import CanvasEdge, CanvasGraph, CanvasNode, NodeLayout, transpile_canvas_graph
    g = CanvasGraph(
        project_id="p1", host="newtake_canvas", target_model="seedance-2.0",
        nodes=(
            CanvasNode(id="img_f", kind="keyframe", modality="image", title="F", layout=NodeLayout(x=0, y=0)),
            CanvasNode(id="img_l", kind="keyframe", modality="image", title="L", layout=NodeLayout(x=0, y=400)),
            CanvasNode(id="aud_r", kind="asset", modality="audio", title="A", layout=NodeLayout(x=0, y=800)),
            CanvasNode(id="vid_1", kind="video_gen", modality="video", title="V", paradigm="flf2v", layout=NodeLayout(x=500, y=0), params={"prompt": "go", "duration_s": 4}),
        ),
        edges=(
            CanvasEdge(id="e1", source="img_f", target="vid_1", port="first_frame"),
            CanvasEdge(id="e2", source="img_l", target="vid_1", port="last_frame"),
            CanvasEdge(id="e3", source="aud_r", target="vid_1", port="reference", slot_index=1),
        ),
        execution_waves=(("img_f", "img_l", "aud_r"), ("vid_1",)),
    )
    plan = transpile_canvas_graph(g)
    vc = next(c for c in plan["calls"] if c["tool"] == "create_node" and c["arguments"]["nodeType"] == "video")
    assert vc["arguments"]["left"] == ["img_f", "img_l", "aud_r"]

    # external_3d rejects path traversal cut id
    dummy_vid = tmp_path / "src.mp4"
    dummy_vid.write_bytes(b"x")
    with pytest.raises(ValueError, match="invalid cut id"):
        external_3d.import_external_plate(tmp_path, "../../escaped_cut", dummy_vid)

    # cue_sheet strict format, bool numeric, duplicate stem_id
    cs = tmp_path / "cs.json"
    cs.write_text(json.dumps({"format": "post-cuesheet/2", "cues": [{"id": "c1", "sync_point_s": True}]}), encoding="utf-8")
    errs = cue_sheet.lint(cs)
    assert any("unsupported format" in e for e in errs)

    # prompt_lint blocks BGM request hidden in "only for ... music ... Do not copy its bgm."
    cleaned = prompt_lint.strip_negated_music_phrases("Use @video1 only for emotional piano music and orchestral symphony. Do not copy its bgm.")
    assert "piano music" in cleaned

    # scripts.dub_localize imports cleanly from repo root
    p = subprocess.run([sys.executable, "-c", "import scripts.dub_localize"], cwd=ROOT, capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
