"""Tests for DES-91: FLF2V bridge compilation, FrameAtlas transition archetypes, fanout, and VPC08/VPC09 lints."""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import yaml
from PIL import Image

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [
    str(REPO / "scripts"),
    str(REPO / "video-preproduction-skills" / "scripts"),
    str(REPO / "video-production-skills"),
]

from cp2.paradigm_router import (  # noqa: E402
    check_flf2v_pair_compatibility,
    discover_cut_panels,
    infer_transition_archetype,
    resolve_surface,
    route_board_paradigms,
)
from cp2.prompt_assemble import assemble_project_prompts  # noqa: E402
from cp2.prompt_compile import compile_for_model  # noqa: E402
from production.canvas_graph import build_canvas_graph  # noqa: E402
from prompt_lint import lint  # noqa: E402


def _load_profile(name: str) -> dict:
    return yaml.safe_load((REPO / "references" / "prompt-profiles" / f"{name}.yaml").read_text(encoding="utf-8"))


def _make_png(path: Path, w: int = 720, h: int = 1280) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (w, h), (35, 50, 70)).save(path)


def test_flf2v_transition_archetypes_catalog():
    cat = yaml.safe_load((REPO / "references" / "flf2v-transition-archetypes.yaml").read_text(encoding="utf-8"))
    assert cat["version"] == 1
    assert cat["catalog_version"] == "cb0de52685c7"
    expected = {
        "seamless_bridge",
        "pass_through",
        "whip_pan",
        "rack_focus",
        "orbit_reveal",
        "match_cut_impact",
        "occlusion_transition",
    }
    assert expected.issubset(set(cat["archetypes"].keys()))
    for name, cfg in cat["archetypes"].items():
        assert cfg["phase_templates_en"]["departure"], name
        assert cfg["phase_templates_en"]["midpoint"], name
        assert cfg["phase_templates_en"]["arrival"], name
        assert cfg["peak_sfx_en"], name
        assert cfg["negative_guards"], name


def test_infer_archetype_and_pair_compatibility():
    assert infer_transition_archetype({"transition_rule": "whip_pan"}) == "whip_pan"
    assert infer_transition_archetype({"camera_motion": "forward pass-through doorway"}) == "pass_through"
    assert infer_transition_archetype({"camera_motion": "180 orbit drone arc"}) == "orbit_reveal"
    assert infer_transition_archetype({"transition_rule": "match_cut_action"}) == "match_cut_impact"
    assert infer_transition_archetype({"camera_motion": "rack focus to phone"}) == "rack_focus"
    assert infer_transition_archetype({"camera_motion": "foreground wipe"}) == "occlusion_transition"
    assert infer_transition_archetype({"camera_motion": "slow push in"}) == "seamless_bridge"

    bad = check_flf2v_pair_compatibility(
        {"shot_size": "ECU", "characters_visible": "CHR-01", "lighting": "LGT-01", "t_start": "0", "t_end": "1.2"},
        {"shot_size": "EWS", "characters_visible": "CHR-01;CHR-02;CHR-03", "lighting": "LGT-02"},
        {"aspect": "9:16"},
        {"aspect": "9:16"},
        transition_archetype="seamless_bridge",
    )
    codes = {i["code"] for i in bad["issues"]}
    assert "scale_jump" in codes
    assert "character_count_mismatch" in codes
    assert "lighting_shift_unbridged" in codes
    assert "duration_too_short" in codes


def test_compile_flf2v_anchor_3phase_guards_sfx_b4_and_kling():
    vpr = """[B1]
9:16 live-action cinematic look, 24fps.

[B2]
Smooth continuous movement.

[B3]
Seoyun: pale skin, brown eyes, dark blazer, white shirt.

[B4]
Open-plan glass office with oak desks and chairs. Warm tungsten lighting with crisp glass texture and 35mm lens depth. Maintain 180-degree axis.

[B5]
Shot 1
Action: WS to MCU push in. Seoyun walks forward to the doorway.

[B6]
<soft footsteps on carpet>

[B7]
no subtitles, no BGM

[B8]
Hold final frame cleanly.
"""
    side = {
        "id": "VPR-01",
        "gen": "GEN-01",
        "generation_mode": "flf2v",
        "transition_archetype": "pass_through",
        "prompt_language": "en",
        "aspect": "9:16",
        "duration_s": 5.0,
        "start_frame": "05_panels/S01-C01-P01.png",
        "end_frame": "05_panels/S01-C02-P01.png",
        "start_frame_aspect": "9:16",
        "end_frame_aspect": "9:16",
        "start_state": "WS hallway before doorway",
        "end_state": "MCU inside sunlit studio",
        "labels": {"CHR-01": "Seoyun"},
        "shots": [{"cut": "S01-C01", "t": [0, 5], "camera": "dolly in"}],
        "references": [],
    }
    res_sd = compile_for_model(vpr, side, model_profile=_load_profile("bytedance_seedance"), target_model="seedance-2.6-flash")
    prompt = res_sd["compiled_prompt"]
    assert "@image1" in prompt and "@image2" in prompt
    assert "[0.0-1.5s]" in prompt and "[1.5-3.5s]" in prompt and "[3.5-5.0s]" in prompt
    assert "no black frames" in prompt and "no jump cuts" in prompt and "no morphing pop" in prompt
    assert "2.5s" in prompt and "whoosh" in prompt.lower()
    assert "Warm tungsten lighting" in prompt  # lighting/texture/lens preserved
    assert "oak desks" not in prompt  # static clutter still stripped
    assert res_sd["provider_params"]["transition_archetype"] == "pass_through"

    # Kling flf2v omits auto camera_control to avoid fighting frame trajectory
    res_kl = compile_for_model(vpr, side, model_profile=_load_profile("kling"), target_model="kling-3.0")
    assert "camera_control" not in res_kl["provider_params"]
    assert res_kl["provider_params"]["camera_control_omitted_reason"] == "flf2v_frames_lock_trajectory"
    assert "no black frames" in (res_kl["negative_prompt"] or "").lower()

    # Explicit camera_control on sidecar is still honored
    res_kl_exp = compile_for_model(
        vpr, {**side, "camera_control": {"type": "simple", "config": {"zoom": 1}}},
        model_profile=_load_profile("kling"), target_model="kling-3.0",
    )
    assert res_kl_exp["provider_params"]["camera_control"] == {"type": "simple", "config": {"zoom": 1}}

    # Positive-rewrite model (Veo/Flow) gets positive continuous-take guard note
    res_veo = compile_for_model(vpr, side, model_profile=_load_profile("google_veo"), target_model="veo-3.1")
    assert any("black frames" in n.lower() for n in res_veo["negative_rewrite_notes"])

    # Seedance B7 comma hygiene (no "no BGM no black frames")
    assert "no BGM, no black frames" in prompt

    # Runway hard 1,000-char limit must hold even for detailed FLF2V bridge prompts
    res_rw = compile_for_model(vpr, side, model_profile=_load_profile("runway"), target_model="runway-gen4.5")
    assert len(res_rw["compiled_prompt"]) <= 1000, f"Runway prompt exceeded 1000 chars: {len(res_rw['compiled_prompt'])}"
    assert "first frame" in res_rw["compiled_prompt"].lower() and "last frame" in res_rw["compiled_prompt"].lower()


def test_prompt_assemble_subpacket_fanout_and_canvas_trim_metadata(tmp_path: Path):
    proj = tmp_path / "proj"
    (proj / "04_board").mkdir(parents=True)
    _make_png(proj / "05_panels" / "S01-C01-P01.png")
    _make_png(proj / "05_panels" / "S01-C01-P02.png")
    _make_png(proj / "05_panels" / "S01-C01-P03.png")

    with (proj / "04_board" / "index.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "cut", "t_start", "t_end", "scene", "location", "shot_size",
                "camera_motion", "transition_rule", "action", "join_relation",
            ],
        )
        w.writeheader()
        w.writerow({
            "cut": "S01-C01",
            "t_start": "0",
            "t_end": "6",
            "scene": "S01",
            "location": "LOC-01",
            "shot_size": "MS",
            "camera_motion": "whip pan",
            "transition_rule": "whip_pan",
            "action": "Runs through alley and turns sharply",
            "join_relation": "opening",
        })

    # Force a model without keyframe_multi (runway-gen4.5 supports flf2v but not keyframe_multi)
    result = assemble_project_prompts(
        proj,
        target_model="runway-gen4.5",
        host="standard_api",
        prompt_language="en",
        write_files=True,
    )
    assert result["gen_count"] == 2
    assert result["packets"][0]["recommended_head_trim_frames"] == 0
    assert result["packets"][1]["recommended_head_trim_frames"] == 8
    assert result["packets"][0]["transition_archetype"] == "whip_pan"

    map1 = json.loads(Path(result["packets"][0]["map_path"]).read_text(encoding="utf-8"))
    map2 = json.loads(Path(result["packets"][1]["map_path"]).read_text(encoding="utf-8"))
    assert map1["start_state"]
    assert map1["end_state"]
    assert map1["transition_archetype"] == "whip_pan"
    assert map2["recommended_head_trim_frames"] == 8

    # Freshly assembled FLF2V VPR must already pass VPC08 without needing compile first
    vpr1 = Path(result["packets"][0]["vpr_path"]).read_text(encoding="utf-8")
    f1 = lint("video", vpr1, map1, proj)
    assert "VPC08" not in {x["code"] for x in f1}, f1

    # Canvas graph propagates trim metadata & transition archetype
    cg = build_canvas_graph(proj, host="dreamina_canvas", target_model="seedance-2.6-flash")
    vnodes = [n for n in cg.nodes if n.kind == "video_gen"]
    assert len(vnodes) == 2
    assert vnodes[0].params.get("transition_archetype") == "whip_pan"
    assert vnodes[1].params.get("recommended_head_trim_frames") == 8


def test_vpc05_vpc08_vpc09_lint_codes(tmp_path: Path):
    bare_prompt = "[B1]\n9:16\n[B2]\nAct\n[B3]\nCast\n[B4]\nRoom\n[B5]\nShot 1\nWalk forward.\n[B6]\nSFX\n[B7]\nno subtitles\n[B8]\nEnd\n"
    side = {
        "gen": "GEN-01",
        "generation_mode": "flf2v",
        "block_markers": {f"B{i}": f"[B{i}]" for i in range(1, 9)},
        "duration_s": 10.0,
        "start_frame": "a.png",
        "end_frame": "b.png",
        "start_frame_aspect": "9:16",
        "end_frame_aspect": "9:16",
        "shots": [
            {"cut": "S01-C01", "t": [0, 5], "location": "LOC-01", "segments": []},
            {"cut": "S01-C02", "t": [5, 10], "location": "LOC-02", "segments": []},
        ],
        "flf2v_compatibility": {
            "issues": [{"code": "scale_jump", "severity": "warning", "message": "scale jump 4 ranks"}],
        },
        "references": [],
    }
    findings = lint("video", bare_prompt, side, tmp_path)
    codes = {f["code"] for f in findings}
    assert "VPC05" in codes
    assert "VPC08" in codes
    assert "VPC09" in codes

    # Rich bridge prompt with archetype clears VPC08 and annotates VPC05
    rich_prompt = (
        "[B1]\n9:16\n[B2]\nAct\n[B3]\nCast\n[B4]\nRoom\n"
        "[B5]\n@image1 starts at hall. @image2 settles cleanly onto final landing frame.\n"
        "[B6]\nSFX\n[B7]\nno subtitles, no black frames, no jump cuts\n[B8]\nEnd\n"
    )
    rich_side = {**side, "duration_s": 5.0, "transition_archetype": "pass_through", "flf2v_compatibility": {"issues": []}}
    rich_findings = lint("video", rich_prompt, rich_side, tmp_path)
    rich_codes = {f["code"] for f in rich_findings}
    assert "VPC08" not in rich_codes
    assert "VPC09" not in rich_codes
    assert any(f["code"] == "VPC05" and "explicit pass_through archetype" in f["message"] for f in rich_findings)

    # Positive-rewrite wording ("zero black frames") also satisfies VPC08
    pos_prompt = rich_prompt.replace("no black frames, no jump cuts", "single unbroken continuous shot with zero black frames")
    pos_codes = {f["code"] for f in lint("video", pos_prompt, rich_side, tmp_path)}
    assert "VPC08" not in pos_codes
