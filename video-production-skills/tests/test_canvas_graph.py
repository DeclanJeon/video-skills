"""Tests for CanvasGraph IR, DAG waves, constraints, transpilation, and flf2v ModeReferenceCaps."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

PROD = Path(__file__).resolve().parents[1]
if str(PROD) not in sys.path:
    sys.path.insert(0, str(PROD))

from production.bindings import prepare_request  # noqa: E402
from production.canvas_graph import (  # noqa: E402
    CanvasEdge,
    CanvasGraph,
    CanvasNode,
    NodeLayout,
    build_canvas_graph,
    transpile_canvas_graph,
    validate_canvas_graph,
)
from production.models import (  # noqa: E402
    ContractError,
    ModeReferenceCap,
    ModeReferenceCaps,
)


def _seed_canvas_project(root: Path) -> Path:
    pdir = root / "06_prompt"
    pdir.mkdir(parents=True)
    # Shared boundary keyframe between GEN-01 (flf2v) and GEN-02 (i2v)
    map1 = {
        "gen": "GEN-01",
        "generation_mode": "flf2v",
        "paradigm_prompt_style": "transition_bridge",
        "duration_s": 5.0,
        "aspect": "9:16",
        "start_frame": "05_panels/S01-C01-P01.png",
        "end_frame": "05_panels/S01-C02-P01.png",
        "references": [],
    }
    map2 = {
        "gen": "GEN-02",
        "generation_mode": "i2v",
        "paradigm_prompt_style": "delta_motion",
        "duration_s": 3.0,
        "aspect": "9:16",
        "start_frame": "05_panels/S01-C02-P01.png",
        "references": [],
    }
    map3 = {
        "gen": "GEN-03",
        "generation_mode": "r2v",
        "paradigm_prompt_style": "multishot_director",
        "duration_s": 6.0,
        "aspect": "9:16",
        "references": [
            {"ref": "GEN-01", "attach": "prev_tail", "role": "start_continuity", "imports": ["pose"], "excludes": ["text"]},
        ],
    }
    rp3 = {
        "schema": "refplan-v1",
        "gen": "GEN-03",
        "elements": [
            {"element": "Seoyun", "delivery": "reference", "asset": "REF-CHR-01@v1", "role": "identity_ref", "slot_index": 1, "imports": ["face"], "excludes": ["background"]},
        ],
        "uploads": [{"slot_index": 1, "kind": "image", "asset": "REF-CHR-01@v1", "role": "identity_ref", "path": "02_assets/chr01.png"}],
    }
    (pdir / "VPR-01.map.json").write_text(json.dumps(map1), encoding="utf-8")
    (pdir / "VPR-02.map.json").write_text(json.dumps(map2), encoding="utf-8")
    (pdir / "VPR-03.map.json").write_text(json.dumps(map3), encoding="utf-8")
    (pdir / "VPR-03.refplan.json").write_text(json.dumps(rp3), encoding="utf-8")
    (pdir / "batch.json").write_text(
        json.dumps({
            "batch_id": "demo",
            "target_model": "seedance-2.6-flash",
            "packets": [
                {"gen": "GEN-01", "map": "06_prompt/VPR-01.map.json"},
                {"gen": "GEN-02", "map": "06_prompt/VPR-02.map.json"},
                {"gen": "GEN-03", "map": "06_prompt/VPR-03.map.json", "refplan": "06_prompt/VPR-03.refplan.json"},
            ],
        }),
        encoding="utf-8",
    )
    return root


def test_build_canvas_graph_dedups_shared_keyframe_and_orders_waves(tmp_path: Path):
    proj = _seed_canvas_project(tmp_path)
    g = build_canvas_graph(proj, host="dreamina_canvas", target_model="seedance-2.6-flash")
    validate_canvas_graph(g)

    kf_nodes = [n for n in g.nodes if n.kind == "keyframe"]
    assert len(kf_nodes) == 2  # P01 and shared C02-P01
    shared_kf = next(n for n in kf_nodes if n.params.get("path") == "05_panels/S01-C02-P01.png")
    outgoing_ports = {(e.target, e.port) for e in g.edges if e.source == shared_kf.id}
    assert ("vid_gen_01", "last_frame") in outgoing_ports
    assert ("vid_gen_02", "first_frame") in outgoing_ports

    # Wave ordering: GEN-01 and GEN-02 share an earlier wave; GEN-03 follows GEN-01
    wave_idx = {nid: i for i, w in enumerate(g.execution_waves) for nid in w}
    assert wave_idx["vid_gen_01"] == wave_idx["vid_gen_02"]
    assert wave_idx["vid_gen_03"] > wave_idx["vid_gen_01"]


def test_transpile_all_five_hosts(tmp_path: Path):
    proj = _seed_canvas_project(tmp_path)
    for host, exp_fmt in (
        ("dreamina_canvas", "dreamina-canvas-plan/1"),
        ("newtake_canvas", "newtake-director-studio-plan/1"),
        ("elevenlabs_flow", "elevenlabs-flow-plan/1"),
        ("comfyui_graph", "comfyui-workflow/1"),
        ("gemflow_flow", "flat-wave-plan/1"),
    ):
        g = build_canvas_graph(proj, host=host, target_model="seedance-2.6-flash")
        tp = transpile_canvas_graph(g, canvas_project_id="proj-123")
        assert tp["format"] == exp_fmt
        assert tp["host"] == host


def test_validate_canvas_graph_rejects_dreamina_element_in_flf_and_text_inline():
    n_elem = CanvasNode(id="elem_1", kind="element", modality="composite", title="E1", layout=NodeLayout(x=0, y=0))
    n_vid = CanvasNode(id="vid_1", kind="video_gen", modality="video", title="V1", paradigm="flf2v", layout=NodeLayout(x=500, y=0))
    g_elem = CanvasGraph(
        project_id="p",
        host="dreamina_canvas",
        target_model="seedance-2.6-flash",
        nodes=(n_elem, n_vid),
        edges=(CanvasEdge(id="e1", source="elem_1", target="vid_1", port="reference"),),
        execution_waves=(("elem_1",), ("vid_1",)),
    )
    with pytest.raises(ContractError, match="forbids element node"):
        validate_canvas_graph(g_elem)

    n_txt = CanvasNode(id="txt_1", kind="text_context", modality="text", title="T1", layout=NodeLayout(x=0, y=0))
    n_r2v = CanvasNode(id="vid_2", kind="video_gen", modality="video", title="V2", paradigm="r2v", layout=NodeLayout(x=500, y=0))
    g_txt = CanvasGraph(
        project_id="p",
        host="dreamina_canvas",
        target_model="seedance-2.6-flash",
        nodes=(n_txt, n_r2v),
        edges=(CanvasEdge(id="e1", source="txt_1", target="vid_2", port="text_context", inline_placeholder="{{node:txt_1}}"),),
        execution_waves=(("txt_1",), ("vid_2",)),
    )
    with pytest.raises(ContractError, match="inline_placeholder"):
        validate_canvas_graph(g_txt)


def test_validate_canvas_graph_rejects_cycle_and_overlap():
    a = CanvasNode(id="a", kind="video_gen", modality="video", title="A", paradigm="r2v", layout=NodeLayout(x=0, y=0))
    b = CanvasNode(id="b", kind="video_gen", modality="video", title="B", paradigm="r2v", layout=NodeLayout(x=500, y=0))
    g_cyc = CanvasGraph(
        project_id="p",
        host="newtake_canvas",
        target_model="wan-2.6",
        nodes=(a, b),
        edges=(
            CanvasEdge(id="e1", source="a", target="b", port="prev_tail"),
            CanvasEdge(id="e2", source="b", target="a", port="prev_tail"),
        ),
        execution_waves=(("a",), ("b",)),
    )
    with pytest.raises(ContractError, match="cycle"):
        validate_canvas_graph(g_cyc)

    b_ov = CanvasNode(id="b", kind="video_gen", modality="video", title="B", paradigm="r2v", layout=NodeLayout(x=100, y=100))
    g_ov = CanvasGraph(
        project_id="p",
        host="newtake_canvas",
        target_model="wan-2.6",
        nodes=(a, b_ov),
        edges=(),
        execution_waves=(("a", "b"),),
    )
    with pytest.raises(ContractError, match="overlapping"):
        validate_canvas_graph(g_ov)


def test_mode_reference_caps_supports_flf2v_and_keyframe_multi(seed, capability, authority, tmp_path: Path):
    from production.models import Binding
    caps = ModeReferenceCaps(
        flf2v=ModeReferenceCap(images=2, videos=0, audio=0),
        keyframe_multi=ModeReferenceCap(images=4, videos=0, audio=0),
    )
    assert caps.flf2v.images == 2
    assert caps.keyframe_multi.images == 4

    cap_flf = capability.model_copy(update={"mode": "flf2v", "observed_mode": "flf2v", "mode_reference_caps": caps})
    auth_flf = authority.model_copy(update={"mode": "flf2v"})
    asset = seed.batch.clips[0].assets[0]
    b1 = Binding(pin=asset, role="asset", modality="image", imports=("identity",), native_asset_id="a1", native_reference_id="r1", ready=True)
    # 1 image frame binding is allowed in flf2v
    pkt = prepare_request(seed, "C1", cap_flf, auth_flf, (b1,), tmp_path)
    assert len(pkt.bindings) == 1
    # 0 image bindings rejected by flf2v slot_cap
    with pytest.raises(ContractError, match="slot_cap"):
        prepare_request(seed, "C1", cap_flf, auth_flf, (), tmp_path)


def test_canvas_graph_transpiles_audio_and_video_reference_nodes(tmp_path: Path):
    pdir = tmp_path / "06_prompt"
    pdir.mkdir(parents=True)
    map1 = {
        "gen": "GEN-01",
        "generation_mode": "r2v",
        "duration_s": 5.0,
        "aspect": "9:16",
        "references": [],
        "voice_references": {
            "CHR-01": {"ref": "REF-CHR-01-voice@v1", "kind": "voice_sample", "label": "Minsu voice", "slot_index": 1},
        },
    }
    rp1 = {
        "schema": "refplan-v1",
        "gen": "GEN-01",
        "elements": [
            {"element": "Minsu", "delivery": "reference", "asset": "REF-CHR-01@v1", "role": "identity_ref", "slot_index": 1, "imports": ["face"], "excludes": ["background"]},
            {"element": "Minsu voice", "delivery": "reference", "asset": "REF-CHR-01-voice@v1", "role": "voice_sample", "slot_index": 1, "imports": ["audio_voice"], "excludes": ["bgm"]},
            {"element": "Ref speech video", "delivery": "reference", "asset": "REF-CHR-02-speech-video@v1", "role": "speech_video", "slot_index": 1, "imports": ["audio_voice"], "excludes": ["costume"]},
        ],
        "uploads": [
            {"slot_index": 1, "kind": "image", "asset": "REF-CHR-01@v1", "role": "identity_ref", "path": "02_assets/chr01.png"},
            {"slot_index": 1, "kind": "audio", "asset": "REF-CHR-01-voice@v1", "role": "voice_sample", "path": "02_assets/chr01.wav"},
            {"slot_index": 1, "kind": "video", "asset": "REF-CHR-02-speech-video@v1", "role": "speech_video", "path": "02_assets/chr02.mp4"},
        ],
    }
    (pdir / "VPR-01.map.json").write_text(json.dumps(map1), encoding="utf-8")
    (pdir / "VPR-01.refplan.json").write_text(json.dumps(rp1), encoding="utf-8")
    (pdir / "batch.json").write_text(
        json.dumps({"batch_id": "mm", "target_model": "seedance-2.6", "packets": [{"gen": "GEN-01", "map": "06_prompt/VPR-01.map.json", "refplan": "06_prompt/VPR-01.refplan.json"}]}),
        encoding="utf-8",
    )

    g_dm = build_canvas_graph(tmp_path, host="dreamina_canvas", target_model="seedance-2.6")
    tp_dm = transpile_canvas_graph(g_dm, canvas_project_id="p-mm")
    ops = [s["op"] for s in tp_dm["steps"]]
    assert "import_image_node" in ops
    assert "import_audio_node" in ops
    assert "import_video_node" in ops

    g_cf = build_canvas_graph(tmp_path, host="comfyui_graph", target_model="seedance-2.6")
    tp_cf = transpile_canvas_graph(g_cf)
    classes = {v["class_type"] for v in tp_cf["workflow"].values()}
    assert "LoadImage" in classes
    assert "LoadAudio" in classes
    assert "LoadVideo" in classes


def test_canvas_nodes_carry_unit_model_host_card_and_transpiler_uses_unit_model(tmp_path: Path):
    proj = _seed_canvas_project(tmp_path)
    batch_path = proj / "06_prompt/batch.json"
    batch = json.loads(batch_path.read_text(encoding="utf-8"))
    batch["packets"][0].update({"target_model": "seedance_2_6_flash", "host": "newtake", "prompt_card": "seedance_2_6_flash"})
    batch["packets"][1].update({"target_model": "happy_wan", "host": "newtake", "prompt_card": "happy_wan"})
    batch_path.write_text(json.dumps(batch), encoding="utf-8")

    graph = build_canvas_graph(proj, host="newtake_canvas")
    nodes = {n.clip_id: n for n in graph.nodes if n.kind == "video_gen"}
    assert nodes["GEN-01"].params["target_model"] == "seedance_2_6_flash"
    assert nodes["GEN-01"].params["host"] == "newtake"
    assert nodes["GEN-01"].params["prompt_card"] == "seedance_2_6_flash"
    assert nodes["GEN-02"].params["target_model"] == "happy_wan"

    plan = transpile_canvas_graph(graph, canvas_project_id="proj-123")
    video_calls = [c for c in plan["calls"] if c.get("tool") == "create_node" and c.get("arguments", {}).get("nodeType") == "video" and c.get("arguments", {}).get("prompt") is not None]
    models = {c["arguments"]["name"].split()[0]: c["arguments"]["model"] for c in video_calls}
    assert models["GEN-01"] == "seedance_2_6_flash"
    assert models["GEN-02"] == "happy_wan"


def test_newtake_intent_uses_previs_usage_not_only_generation_mode(tmp_path: Path):
    proj = _seed_canvas_project(tmp_path)
    map_path = proj / "06_prompt/VPR-01.map.json"
    side = json.loads(map_path.read_text(encoding="utf-8"))
    side["generation_mode"] = "video_edit"
    side["previs_usage"] = "motion_reference"
    map_path.write_text(json.dumps(side), encoding="utf-8")
    batch_path = proj / "06_prompt/batch.json"
    batch = json.loads(batch_path.read_text(encoding="utf-8"))
    batch["packets"][0].update({"host": "newtake", "target_model": "seedance_2_6_flash", "prompt_card": "seedance_2_6_flash"})
    batch_path.write_text(json.dumps(batch), encoding="utf-8")

    graph = build_canvas_graph(proj, host="newtake_canvas")
    node = next(n for n in graph.nodes if n.clip_id == "GEN-01")
    assert node.params["previs_usage"] == "motion_reference"
    plan = transpile_canvas_graph(graph, canvas_project_id="proj-123")
    call = next(c for c in plan["calls"] if c.get("tool") == "create_node" and c.get("arguments", {}).get("nodeType") == "video" and c.get("arguments", {}).get("prompt") is not None)
    assert call["arguments"]["intent"] == "reference"


def test_canvas_host_mismatch_fails_closed_instead_of_remapping_packet(tmp_path: Path):
    proj = _seed_canvas_project(tmp_path)
    batch_path = proj / "06_prompt/batch.json"
    batch = json.loads(batch_path.read_text(encoding="utf-8"))
    batch["packets"][0].update({"host": "higgsfield", "target_model": "hf_mult_motion_control", "prompt_card": "hf_mult_motion_control"})
    batch_path.write_text(json.dumps(batch), encoding="utf-8")

    with pytest.raises(ContractError, match="host"):
        build_canvas_graph(proj, host="newtake_canvas")


def test_newtake_reference_left_puts_motion_video_before_same_slot_images(tmp_path: Path):
    proj = _seed_canvas_project(tmp_path)
    rp_path = proj / "06_prompt/VPR-03.refplan.json"
    rp = json.loads(rp_path.read_text(encoding="utf-8"))
    rp["elements"] = [
        {"element": "Seoyun", "delivery": "reference", "asset": "REF-CHR-01@v1", "role": "identity_ref", "slot_index": 1, "imports": ["face"], "excludes": ["background"]},
        {"element": "previs plate", "delivery": "reference", "asset": "REF-S01-C03-plate@v1", "role": "camera_motion", "slot_index": 1, "imports": ["camera_motion"], "excludes": ["proxy"]},
    ]
    rp["uploads"] = [
        {"slot_index": 1, "kind": "image", "asset": "REF-CHR-01@v1", "role": "identity_ref", "path": "02_assets/chr01.png"},
        {"slot_index": 1, "kind": "video", "asset": "REF-S01-C03-plate@v1", "role": "camera_motion", "path": "04_board/previs/S01-C03/plate.mp4"},
    ]
    rp_path.write_text(json.dumps(rp), encoding="utf-8")
    batch_path = proj / "06_prompt/batch.json"
    batch = json.loads(batch_path.read_text(encoding="utf-8"))
    batch["packets"][2].update({"host": "newtake", "target_model": "seedance_2_6_flash", "prompt_card": "seedance_2_6_flash"})
    batch_path.write_text(json.dumps(batch), encoding="utf-8")

    graph = build_canvas_graph(proj, host="newtake_canvas")
    plan = transpile_canvas_graph(graph, canvas_project_id="proj-123")
    call = next(c for c in plan["calls"] if c.get("tool") == "create_node" and c.get("arguments", {}).get("name", "").startswith("GEN-03"))
    left = call["arguments"]["left"]
    video_asset = next(n.id for n in graph.nodes if n.kind == "asset" and n.modality == "video")
    image_asset = next(n.id for n in graph.nodes if n.kind == "asset" and n.modality == "image")
    assert left.index(video_asset) < left.index(image_asset)


def test_canvas_packet_target_host_alias_is_recognized_as_explicit_binding(tmp_path: Path):
    proj = _seed_canvas_project(tmp_path)
    batch_path = proj / "06_prompt/batch.json"
    batch = json.loads(batch_path.read_text(encoding="utf-8"))
    batch["packets"][0].update({"target_host": "higgsfield", "target_model": "hf_mult_motion_control", "prompt_card": "hf_mult_motion_control"})
    batch_path.write_text(json.dumps(batch), encoding="utf-8")

    with pytest.raises(ContractError, match="host"):
        build_canvas_graph(proj, host="newtake_canvas")


def test_canvas_model_binding_host_is_enforced_even_without_packet_host(tmp_path: Path):
    proj = _seed_canvas_project(tmp_path)
    map_path = proj / "06_prompt/VPR-01.map.json"
    side = json.loads(map_path.read_text(encoding="utf-8"))
    side["model_binding"] = {"prompt_card": "hf_mult_motion_control", "host": "higgsfield", "target_model": "hf_mult_motion_control"}
    map_path.write_text(json.dumps(side), encoding="utf-8")

    with pytest.raises(ContractError, match="host"):
        build_canvas_graph(proj, host="newtake_canvas")
