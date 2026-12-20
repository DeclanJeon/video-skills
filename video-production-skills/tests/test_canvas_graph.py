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
