"""Tests for universal conditioning paradigm routing, prompt styles, and VPC04-VPC06 lints."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [
    str(REPO / "scripts"),
    str(REPO / "video-preproduction-skills" / "scripts"),
]

from cp2.paradigm_router import (  # noqa: E402
    discover_cut_panels,
    normalize_paradigm,
    resolve_surface,
    route_board_paradigms,
)
from cp2.prompt_assemble import assemble_project_prompts  # noqa: E402
from cp2.prompt_compile import compile_for_model  # noqa: E402
from cp2.prompt_dialects import bind_inline_references, render_slot_mappings  # noqa: E402
from prompt_lint import lint  # noqa: E402


def _load_profile(name: str) -> dict:
    return yaml.safe_load((REPO / "references" / "prompt-profiles" / f"{name}.yaml").read_text(encoding="utf-8"))


def _make_png(path: Path, w: int, h: int) -> None:
    from PIL import Image
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (w, h), (30, 40, 60)).save(path)


def test_normalize_paradigm_aliases():
    assert normalize_paradigm("first_last_frame") == "flf2v"
    assert normalize_paradigm("flow_animate_start_end") == "flf2v"
    assert normalize_paradigm("frames2video", frame_count=2) == "flf2v"
    assert normalize_paradigm("frames2video", frame_count=1) == "i2v"
    assert normalize_paradigm("m2v") == "r2v"
    assert normalize_paradigm("mixed2video") == "r2v"
    assert normalize_paradigm("multi_keyframe") == "keyframe_multi"
    assert normalize_paradigm("previs_v2v") == "video_edit"
    assert normalize_paradigm("extend") == "video_extend"


def test_resolve_surface_all_hosts_and_probes():
    sd = _load_profile("bytedance_seedance")
    for host, exp_topo in (
        ("dreamina_canvas", "node_canvas"),
        ("newtake_canvas", "node_canvas"),
        ("gemflow_flow", "flat_call"),
        ("elevenlabs_flow", "node_canvas"),
        ("comfyui_graph", "node_canvas"),
        ("standard_api", "flat_call"),
    ):
        surf = resolve_surface("seedance-2.6-flash", host=host, model_profile=sd, repo_root=REPO)
        assert surf["host"] == host
        assert surf["topology"] == exp_topo
        assert "flf2v" in surf["effective_paradigms"]

    # Live probe auto-detection
    assert resolve_surface("seedance-2.6", live_probe={"modes": ["first_last_frame", "m2v"]})["host"] == "dreamina_canvas"
    assert resolve_surface("wan-2.6", live_probe={"tools": ["create_director_studio"]})["host"] == "newtake_canvas"
    assert resolve_surface("omni-1.2-flash", live_probe={"flow_project_uuid": "abc"})["host"] == "gemflow_flow"
    assert resolve_surface("veo-3.1", live_probe={"tools": ["creative_add_flow_node"]})["host"] == "elevenlabs_flow"
    assert resolve_surface("wan-2.6", live_probe={"1": {"class_type": "LoadImage"}})["host"] == "comfyui_graph"


def test_route_board_diegetic_insert_and_shared_boundary_flf2v(tmp_path: Path):
    pdir = tmp_path / "05_panels"
    _make_png(pdir / "S01-C01-P01.png", 720, 1280)
    _make_png(pdir / "S01-C02-P01.png", 720, 1280)
    _make_png(pdir / "S01-C03-P01.png", 720, 1280)
    _make_png(pdir / "S01-C04-P01.png", 720, 1280)
    _make_png(pdir / "S01-C04-P02.png", 720, 1280)
    _make_png(pdir / "S01-C05-P01.png", 720, 1280)
    _make_png(pdir / "S01-C05-P02.png", 720, 1280)
    _make_png(pdir / "S01-C05-P03.png", 720, 1280)

    rows = [
        {"cut": "S01-C01", "scene": "S01", "location": "LOC-01", "shot_size": "WS", "camera_motion": "slow push in", "join_relation": "opening"},
        {"cut": "S01-C02", "scene": "S01", "location": "LOC-01", "shot_size": "MS", "camera_motion": "static", "join_relation": "continuous_action"},
        {"cut": "S01-C03", "scene": "S01", "location": "LOC-01", "shot_size": "INSERT", "props": "smartphone screen VIP PASS", "join_relation": "reaction"},
        {"cut": "S01-C04", "scene": "S01", "location": "LOC-01", "shot_size": "MCU", "camera_motion": "static", "join_relation": "angle_change"},
        {"cut": "S01-C05", "scene": "S01", "location": "LOC-01", "shot_size": "MS", "camera_motion": "orbit", "join_relation": "continuous_action"},
        {"cut": "S01-C06", "scene": "S01", "location": "LOC-01", "t_start": "10.0", "t_end": "10.8", "shot_size": "ECU", "props": "blue lanyard", "join_relation": "continuous_action"},
    ]
    kling = _load_profile("kling")
    surf = resolve_surface("kling-3.0", host="standard_api", model_profile=kling, repo_root=REPO)
    panels = discover_cut_panels(tmp_path, rows)
    plan = route_board_paradigms(rows, surf, panels_by_cut=panels, has_identity_or_loc_refs=True)
    by_cut = {d["cut"]: d for d in plan["cut_decisions"]}

    # C01 -> C02 shares C02's opening panel as C01's end frame
    assert by_cut["S01-C01"]["paradigm"] == "flf2v"
    assert by_cut["S01-C01"]["end_source"] == "shared_next_panel"
    assert by_cut["S01-C01"]["end_frame"] == "05_panels/S01-C02-P01.png"
    assert by_cut["S01-C01"]["prompt_style"] == "transition_bridge"
    # C02 stays r2v
    assert by_cut["S01-C02"]["paradigm"] == "r2v"
    # C03 diegetic insert isolated into i2v
    assert by_cut["S01-C03"]["paradigm"] == "i2v"
    assert by_cut["S01-C03"]["isolate_packet"] is True
    assert by_cut["S01-C03"]["prompt_style"] == "delta_motion"
    # C04 has 2 panels -> flf2v end_panel
    assert by_cut["S01-C04"]["paradigm"] == "flf2v"
    assert by_cut["S01-C04"]["end_source"] == "end_panel"
    # C05 has 3 panels -> keyframe_multi
    assert by_cut["S01-C05"]["paradigm"] == "keyframe_multi"
    assert by_cut["S01-C05"]["prompt_style"] == "keyframe_sequence"
    # C06 sub-1.2s non-diegetic ECU stays in r2v
    assert by_cut["S01-C06"]["paradigm"] == "r2v"
    assert by_cut["S01-C06"]["isolate_packet"] is False


def test_flf2v_fallback_when_no_end_frame_on_disk():
    rows = [
        {"cut": "S01-C01", "scene": "S01", "location": "LOC-01", "shot_size": "WS", "camera_motion": "dolly in", "transition_rule": "match_cut"},
    ]
    surf = resolve_surface("seedance-2.6-flash", host="dreamina_canvas", model_profile=_load_profile("bytedance_seedance"), repo_root=REPO)
    plan = route_board_paradigms(rows, surf, panels_by_cut={}, has_identity_or_loc_refs=True, preprod_plan=False)
    d = plan["cut_decisions"][0]
    assert d["paradigm"] == "r2v"
    assert d["fallback_from"] == "flf2v"

    # With preprod_plan=True, it plans an additional arrival panel instead of falling back
    plan_pre = route_board_paradigms(rows, surf, panels_by_cut={}, has_identity_or_loc_refs=True, preprod_plan=True)
    assert plan_pre["cut_decisions"][0]["paradigm"] == "flf2v"
    assert plan_pre["p5_additional_panels_needed"][0]["panel_id"] == "S01-C01-END"


def test_compile_flf2v_transition_bridge_across_providers():
    vpr = """[B1]
9:16 live-action cinematic look, 24fps.

[B2]
Smooth continuous movement.

[B3]
Seoyun: pale skin, brown eyes, dark blazer, white shirt, silver watch, long black hair.
All characters keep the same face, age, outfit, hair, and relative scale throughout.

[B4]
Open-plan glass office with fluorescent lights, oak desks, blue chairs, whiteboard, plant pots. Maintain 180-degree axis.

[B5]
Shot 1
Action: WS to MCU push in. Seoyun walks forward to the desk and stops.

[B6]
<soft footsteps on carpet>

[B7]
no subtitles, no BGM

[B8]
Hold final frame cleanly.
"""
    base_side = {
        "id": "VPR-01",
        "gen": "GEN-01",
        "generation_mode": "flf2v",
        "prompt_language": "en",
        "aspect": "9:16",
        "duration_s": 5.0,
        "start_frame": "05_panels/S01-C01-P01.png",
        "end_frame": "05_panels/S01-C02-P01.png",
        "start_frame_aspect": "9:16",
        "end_frame_aspect": "9:16",
        "labels": {"CHR-01": "Seoyun"},
        "shots": [{"cut": "S01-C01", "t": [0, 5]}],
        "references": [],
    }
    res_sd = compile_for_model(vpr, base_side, model_profile=_load_profile("bytedance_seedance"), target_model="seedance-2.6-flash")
    assert res_sd["paradigm_style"] == "transition_bridge"
    assert "Transition smoothly from the first frame to the last frame" in res_sd["compiled_prompt"]
    assert res_sd["provider_params"]["dreamina_mode"] == "first_last_frame"
    assert "oak desks" not in res_sd["compiled_prompt"]  # static B4 clutter compressed

    res_veo = compile_for_model(vpr, base_side, model_profile=_load_profile("google_veo"), target_model="veo-3.1")
    assert res_veo["provider_params"]["flow_command"] == "/animate"
    assert res_veo["provider_params"]["first_frame"] == "05_panels/S01-C01-P01.png"
    assert res_veo["provider_params"]["last_frame"] == "05_panels/S01-C02-P01.png"

    res_kling = compile_for_model(vpr, base_side, model_profile=_load_profile("kling"), target_model="kling-3.0")
    assert res_kling["provider_params"]["image"] == "05_panels/S01-C01-P01.png"
    assert res_kling["provider_params"]["image_tail"] == "05_panels/S01-C02-P01.png"

    res_wan = compile_for_model(vpr, base_side, model_profile=_load_profile("alibaba_wan"), target_model="wan-2.6")
    assert res_wan["provider_params"]["first_frame_url"] == "05_panels/S01-C01-P01.png"
    assert res_wan["provider_params"]["last_frame_url"] == "05_panels/S01-C02-P01.png"

    res_luma = compile_for_model(vpr, base_side, model_profile=_load_profile("luma"), target_model="luma-ray-3")
    assert res_luma["provider_params"]["keyframes"]["frame0"]["url"] == "05_panels/S01-C01-P01.png"
    assert res_luma["provider_params"]["keyframes"]["frame1"]["url"] == "05_panels/S01-C02-P01.png"
    assert "pale skin" not in res_luma["compiled_prompt"]

    res_runway = compile_for_model(vpr, base_side, model_profile=_load_profile("runway"), target_model="runway-gen4.5")
    assert res_runway["provider_params"]["promptImage"] == [
        {"uri": "05_panels/S01-C01-P01.png", "position": "first"},
        {"uri": "05_panels/S01-C02-P01.png", "position": "last"},
    ]

    # Aspect mismatch blocks compatibility
    bad_side = {**base_side, "end_frame_aspect": "16:9"}
    res_bad = compile_for_model(vpr, bad_side, model_profile=_load_profile("kling"), target_model="kling-3.0")
    assert res_bad["compatibility"]["ok"] is False
    assert any("aspect ratio mismatch" in b for b in res_bad["compatibility"]["blockers"])


def test_dreamina_node_inline_binding_skips_text_context():
    side = {
        "provider_dialect": "seedance",
        "binding_syntax": "dreamina_node",
        "prompt_language": "en",
        "canvas_node_map": {"REF-CHR-01": "node_chr01", "REF-TXT-01": "node_txt01"},
        "text_context_nodes": ["node_txt01"],
        "references": [
            {"ref": "REF-CHR-01", "label": "Seoyun", "role": "identity_ref", "imports": ["face"], "excludes": ["background"]},
            {"ref": "REF-TXT-01", "label": "Notes", "role": "text_context", "imports": ["composition"], "excludes": ["face"]},
        ],
    }
    bound = bind_inline_references("Seoyun reads Notes quietly.", side, dialect="seedance")
    assert "{{node:node_chr01}}" in bound
    assert "{{node:node_txt01}}" not in bound
    slots = render_slot_mappings(side, dialect="seedance")
    assert any("{{node:node_chr01}}" in s for s in slots)
    assert not any("{{node:node_txt01}}" in s for s in slots)


def test_vpc04_vpc05_vpc06_lint_codes(tmp_path: Path):
    prompt = "[B1]\n9:16\n[B2]\nAct\n[B3]\nCast\n[B4]\nOffice\n[B5]\nShot 1\nAction: Walk {{node:node_txt01}}\n[B6]\nSFX\n[B7]\nno subtitles\n[B8]\nEnd\n"
    side = {
        "gen": "GEN-01",
        "generation_mode": "flf2v",
        "target_host": "dreamina_canvas",
        "binding_syntax": "dreamina_node",
        "block_markers": {f"B{i}": f"[B{i}]" for i in range(1, 9)},
        "duration_s": 6.0,
        "start_frame": "a.png",
        "end_frame": "b.png",
        "start_frame_aspect": "9:16",
        "end_frame_aspect": "16:9",
        "text_context_nodes": ["node_txt01"],
        "shots": [
            {"cut": "S01-C01", "t": [0, 3], "location": "LOC-01", "segments": []},
            {"cut": "S01-C02", "t": [3, 6], "location": "LOC-02", "segments": []},
        ],
        "references": [{"ref": "ELEM-1", "role": "element", "attach": "character_sheet", "imports": ["face"], "excludes": ["pose"]}],
    }
    findings = lint("video", prompt, side, tmp_path)
    codes = {f["code"] for f in findings}
    assert "VPC04" in codes
    assert "VPC05" in codes
    assert "VPC06" in codes

    # Also strict t2v with refs triggers VPC06
    side_t2v = {**side, "generation_mode": "t2v", "text_context_nodes": []}
    codes_t2v = {f["code"] for f in lint("video", prompt, side_t2v, tmp_path)}
    assert "VPC06" in codes_t2v


def test_prompt_assemble_emits_keyframe_plan_and_canvas_graph(tmp_path: Path):
    proj = tmp_path / "proj"
    (proj / "04_board").mkdir(parents=True)
    (proj / "02_bible").mkdir(parents=True)
    _make_png(proj / "05_panels" / "S01-C01-P01.png", 720, 1280)
    _make_png(proj / "05_panels" / "S01-C02-P01.png", 720, 1280)
    (proj / "02_bible" / "CHR-01.md").write_text("# Seoyun\n## anchor\nYoung Korean woman in blazer.\n", encoding="utf-8")
    (proj / "04_board" / "index-header.json").write_text(json.dumps({"aspect": "9:16", "audio_path": "native"}), encoding="utf-8")
    (proj / "04_board" / "index.csv").write_text(
        "cut,scene,t_start,t_end,location,characters_visible,shot_size,camera_motion,join_relation,action\n"
        "S01-C01,S01,0,4,LOC-01,CHR-01,WS,slow push in,opening,Walks toward desk.\n"
        "S01-C02,S01,4,8,LOC-01,CHR-01,MS,static,continuous_action,Stops and looks up.\n",
        encoding="utf-8",
    )
    res = assemble_project_prompts(
        proj,
        target_model="seedance-2.6-flash",
        host="dreamina_canvas",
        out_dir=proj / "06_prompt_out",
    )
    assert res["ok"] is True
    assert res["host"] == "dreamina_canvas"
    assert res["topology"] == "node_canvas"
    assert Path(res["keyframe_plan_path"]).is_file()
    assert Path(res["canvas_graph_path"]).is_file()
    assert Path(res["transpiled_path"]).is_file()
    cg = json.loads(Path(res["canvas_graph_path"]).read_text(encoding="utf-8"))
    assert cg["format"] == "canvas-graph/1"
    tp = json.loads(Path(res["transpiled_path"]).read_text(encoding="utf-8"))
    assert tp["format"] == "dreamina-canvas-plan/1"


def test_e2e_assembled_project_passes_batch_refplan_lint_and_prebinds_dreamina_nodes(tmp_path: Path):
    import hashlib
    import model_prompt_adapter as mpa
    import prompt_batch_check
    from refplan_check import check_refplan

    proj = tmp_path / "e2e"
    for d in ("01_story", "02_bible", "04_board", "05_sheet/REF", "05_sheet/panels", "06_prompt"):
        (proj / d).mkdir(parents=True, exist_ok=True)

    scr_txt = (
        "## S01\n"
        "[컷 1 | 0.0~4.0s]\n"
        "서윤이 SY-05님 알림이 뜬 책상을 향해 천천히 걸어간다 (S01~S02).\n"
        "- D001: 오늘 발표 시작하죠.\n"
        "전달 메타: CHR-01 / 차분 / '오늘' / 0.2s / 온\n"
        "[컷 2 | 4.0~8.0s]\n"
        "서윤이 책상 앞에서 멈춘다.\n"
    )
    chr_txt = "# CHR-01 — 김서연\n\n## anchor\nYoung Korean woman with sharp eyes.\n"
    wrd_txt = "# WRD-01a\n\n## prompt\nDark navy blazer over white shirt.\n"
    loc_txt = "# LOC-01\n\n## anchor\nGlass-walled modern office.\n"
    (proj / "01_story/SCR.md").write_text(scr_txt, encoding="utf-8")
    (proj / "02_bible/CHR-01.md").write_text(chr_txt, encoding="utf-8")
    (proj / "02_bible/WRD-01a.md").write_text(wrd_txt, encoding="utf-8")
    (proj / "02_bible/LOC-01.md").write_text(loc_txt, encoding="utf-8")
    _make_png(proj / "05_sheet/REF/REF-CHR-01-front.png", 720, 1280)
    _make_png(proj / "05_sheet/REF/REF-LOC-01.png", 720, 1280)
    _make_png(proj / "05_sheet/panels/S01-C01-P1.png", 720, 1280)
    _make_png(proj / "05_sheet/panels/S01-C02-P1.png", 720, 1280)

    def _entry(rel: str, ver: int = 1, consumes: list[str] | None = None) -> list[dict]:
        p = proj / rel
        return [{
            "version": ver,
            "path": rel,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
            "consumes": consumes or [],
            "status": "current",
        }]

    ledger = {
        "schema_version": 1,
        "artifacts": {
            "SCR": _entry("01_story/SCR.md"),
            "CHR-01": _entry("02_bible/CHR-01.md"),
            "WRD-01a": _entry("02_bible/WRD-01a.md"),
            "LOC-01": _entry("02_bible/LOC-01.md"),
            "REF-CHR-01-front": _entry("05_sheet/REF/REF-CHR-01-front.png"),
            "REF-LOC-01": _entry("05_sheet/REF/REF-LOC-01.png"),
            "REF-panel-S01-C01-P1": _entry("05_sheet/panels/S01-C01-P1.png"),
            "REF-panel-S01-C02-P1": _entry("05_sheet/panels/S01-C02-P1.png"),
        },
    }
    (proj / "ledger.json").write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")
    (proj / "04_board/index-header.json").write_text(
        json.dumps({"aspect": "9:16", "audio_path": "separate", "runtime_s": "8.0", "target_model": "seedance-2.6-flash"}),
        encoding="utf-8",
    )
    (proj / "04_board/index.csv").write_text(
        "cut,scene,t_start,t_end,location,characters_visible,wardrobe,props,lighting,voice,ambience,sfx,music,shot_size,camera_motion,join_relation,dialogue,speakers_onscreen,panels,sheet\n"
        "S01-C01,S01,0.0,4.0,LOC-01@v1,CHR-01@v1,WRD-01a@v1,none,LGT-01@v1,VOC-01@v1,AMB-01@v1,SFX-01@v1,MUS-01@v1,WS,slow push in,opening,D001,CHR-01@v1,S01-C01-P1,SHT-01@v1\n"
        "S01-C02,S01,4.0,8.0,LOC-01@v1,CHR-01@v1,WRD-01a@v1,none,LGT-01@v1,none,AMB-01@v1,none,none,MS,static,continuous_action,none,none,S01-C02-P1,SHT-01@v1\n",
        encoding="utf-8",
    )

    res = assemble_project_prompts(
        proj,
        target_model="seedance-2.6-flash",
        host="dreamina_canvas",
        out_dir=proj / "06_prompt",
    )
    assert res["ok"] is True
    # Register generated GEN-01.json baseline in ledger (standard preprod step) and re-run assemble
    ledger["artifacts"]["GEN-01"] = _entry("06_prompt/GEN-01.json")
    (proj / "ledger.json").write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")
    res = assemble_project_prompts(
        proj,
        target_model="seedance-2.6-flash",
        host="dreamina_canvas",
        out_dir=proj / "06_prompt",
    )
    batch_path = proj / "06_prompt/batch.json"
    batch_doc = json.loads(batch_path.read_text(encoding="utf-8"))
    assert batch_doc["packets"][0]["compiled_txt"].startswith("06_prompt/")
    assert batch_doc["packets"][0]["target_model"] == "seedance-2.6-flash"
    assert batch_doc["packets"][0]["host"] == "dreamina_canvas"
    assert batch_doc["packets"][0]["payload_json"].startswith("06_prompt/")
    bc = prompt_batch_check.check(proj, batch_path)
    assert bc["batch"] == [], f"batch errors: {bc['batch']}"
    for gen_id, rows in bc["packets"].items():
        errs = [f for f in rows if f["severity"] == "error"]
        assert errs == [], f"{gen_id} lint errors: {errs}"

    # Verify refplan_check has 0 error findings on both flf2v and r2v packets
    import csv as _csv
    board_rows = list(_csv.DictReader((proj / "04_board/index.csv").open(encoding="utf-8-sig")))
    for pkt in res["packets"]:
        rp = json.loads(Path(pkt["refplan_path"]).read_text(encoding="utf-8"))
        mp = json.loads(Path(pkt["map_path"]).read_text(encoding="utf-8"))
        vpr = Path(pkt["vpr_path"]).read_text(encoding="utf-8")
        rp_findings = check_refplan(rp, mp, board_rows, project=proj, prompt=vpr)
        rp_errs = [f for f in rp_findings if f["severity"] == "error"]
        assert rp_errs == [], f"{pkt['gen']} refplan errors: {rp_errs}"
        # Hangul-adjacent IDs stripped cleanly
        assert "SY-05" not in vpr and "S01~S02" not in vpr

    # Dreamina {{node:...}} placeholder is pre-bound inside compiled.txt for r2v packet
    r2v_pkt = next(p for p in res["packets"] if p["paradigm"] == "r2v")
    compiled_r2v = Path(r2v_pkt["compiled_txt"]).read_text(encoding="utf-8")
    assert "{{node:elem_" in compiled_r2v or "{{node:asset_" in compiled_r2v

    # Transpiled Dreamina plan includes full import_image_node and create_element commands
    tp = json.loads(Path(res["transpiled_path"]).read_text(encoding="utf-8"))
    ops = {s["op"] for s in tp["steps"]}
    assert "upload_resource" in ops and "import_image_node" in ops and "create_element" in ops

    # model_prompt_adapter compile --host dreamina_canvas records host + paradigm_style
    rc, adapter = mpa.compile_project_for_model(proj, "seedance-2.6-flash", manifest=batch_path, host="dreamina_canvas")
    assert rc == 0 and adapter["host"] == "dreamina_canvas"
    assert all(p.get("paradigm_style") for p in adapter["packets"])

    # flf2v scoring bonus in model_prompt_adapter
    flf_pkt = next(p for p in res["packets"] if p["paradigm"] == "flf2v")
    flf_entry = {"vpr": Path(flf_pkt["vpr_path"]), "map": Path(flf_pkt["map_path"]), "refplan": Path(flf_pkt["refplan_path"])}
    score_kling, _, _ = mpa._score_model_for_packets("kling-3.0", _load_profile("kling"), [flf_entry], None)
    score_hailuo, _, _ = mpa._score_model_for_packets("hailuo-3", _load_profile("minimax_hailuo"), [flf_entry], None)
    assert score_kling > score_hailuo
