"""Universal Canvas Graph IR, validator, and multi-host transpiler (DES-47).

Models node-based generation workflows (`dreamina_canvas`, `newtake_canvas`,
`elevenlabs_flow`, `comfyui_graph`) as well as wave-ordered flat hosts
(`gemflow_flow`, `standard_api`) using one provider-neutral DAG.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Literal, cast

from pydantic import Field, JsonValue

from production.models import ClipId, ContractError, Frozen, Nonempty, Pin

NodeKind = Literal["asset", "element", "text_context", "keyframe", "video_gen", "switch", "timeline"]
NodeModality = Literal["image", "video", "audio", "text", "composite"]
PortName = Literal[
    "first_frame",
    "last_frame",
    "keyframe",
    "reference",
    "element_main",
    "element_voice",
    "element_aux",
    "text_context",
    "motion_video",
    "prev_tail",
    "candidate",
    "timeline_video",
    "timeline_audio",
]

_COL_X: dict[int, int] = {0: 0, 1: 480, 2: 960, 3: 1440, 4: 1920}
_GAP_Y = 80
_DEFAULT_W = 320
_DEFAULT_H = 240
_AUDIO_ROLES = frozenset({"voice_sample", "audio_ref", "bgm_ref", "music_rhythm_ref", "audio_ambience_ref"})
_VIDEO_ROLES = frozenset({"prev_tail_video", "prev_ref", "speech_video", "video_ref", "motion_ref", "camera_motion"})


class NodeLayout(Frozen):
    x: int
    y: int
    width: int = _DEFAULT_W
    height: int = _DEFAULT_H
    group_id: str | None = None


class CanvasNode(Frozen):
    id: Nonempty
    kind: NodeKind
    modality: NodeModality
    title: Nonempty
    clip_id: ClipId | None = None
    paradigm: str | None = None
    pin: Pin | None = None
    native_node_id: str | None = None
    native_resource_id: str | None = None
    layout: NodeLayout
    params: dict[str, JsonValue] = Field(default_factory=dict)


class CanvasEdge(Frozen):
    id: Nonempty
    source: Nonempty
    target: Nonempty
    port: PortName
    slot_index: int | None = None
    inline_placeholder: str | None = None


class CanvasGraph(Frozen):
    format: Literal["canvas-graph/1"] = "canvas-graph/1"
    project_id: Nonempty
    host: Nonempty
    target_model: Nonempty
    nodes: tuple[CanvasNode, ...]
    edges: tuple[CanvasEdge, ...]
    execution_waves: tuple[tuple[Nonempty, ...], ...]


def _read_json_dict(path: Path) -> dict[str, JsonValue]:
    if not path.is_file():
        return {}
    raw: JsonValue = json.loads(path.read_text(encoding="utf-8"))  # pyright: ignore[reportAny]
    if isinstance(raw, dict):
        return raw
    return {}


def _str_val(mapping: dict[str, JsonValue], key: str, default: str = "") -> str:
    val = mapping.get(key)
    return val if isinstance(val, str) else default


def _as_dict_list(val: JsonValue) -> list[dict[str, JsonValue]]:
    if not isinstance(val, list):
        return []
    return [cast(dict[str, JsonValue], item) for item in val if isinstance(item, dict)]


def _normalize_mode(raw: str) -> str:
    s = raw.strip().lower().replace("-", "_")
    if s in ("first_last_frame", "flf", "flf2v", "start_end", "flow_animate_start_end"):
        return "flf2v"
    if s in ("i2v_first", "first_frame", "i2v", "flow_animate_start"):
        return "i2v"
    if s in ("keyframe_multi", "keyframes", "multi_keyframe"):
        return "keyframe_multi"
    if s in ("r2v", "m2v", "mixed2video", "r2v_ingredients", "ingredients"):
        return "r2v"
    if s in ("video_edit", "v2v", "v2v_motion", "previs_v2v", "motion_transfer", "camera_lock", "v2v_camera_lock", "r2v_motion"):
        return "video_edit"
    if s in ("video_extend", "extend"):
        return "video_extend"
    return "t2v"


def _canonical_host(value: str) -> str:
    aliases = {"gflow": "gemflow_flow", "dreamina": "dreamina_canvas", "newtake": "newtake_canvas", "elevenlabs": "elevenlabs_flow"}
    return aliases.get(value.strip().lower(), value.strip().lower())


def _compute_waves(nodes: list[CanvasNode], edges: list[CanvasEdge]) -> tuple[tuple[Nonempty, ...], ...]:
    node_ids = [n.id for n in nodes]
    deps: dict[str, set[str]] = {nid: set() for nid in node_ids}
    for e in edges:
        if e.source in deps and e.target in deps:
            deps[e.target].add(e.source)
    resolved: set[str] = set()
    waves: list[tuple[Nonempty, ...]] = []
    while len(resolved) < len(node_ids):
        layer = [nid for nid in node_ids if nid not in resolved and deps[nid] <= resolved]
        if not layer:
            raise ContractError("canvas_cycle", "canvas graph contains a cycle")
        waves.append(tuple(layer))
        resolved.update(layer)
    return tuple(waves)


def _rect_overlap(a: NodeLayout, b: NodeLayout) -> bool:
    if a.group_id != b.group_id:
        return False
    return not (
        a.x + a.width <= b.x
        or b.x + b.width <= a.x
        or a.y + a.height <= b.y
        or b.y + b.height <= a.y
    )


def validate_canvas_graph(
    graph: CanvasGraph,
    host_recipe: dict[str, object] | None = None,
) -> None:
    """Validate DAG acyclicity, endpoints, layout collisions, and host-specific port constraints."""
    by_id: dict[str, CanvasNode] = {}
    for node in graph.nodes:
        if node.id in by_id:
            raise ContractError("canvas_port", f"duplicate node id: {node.id}")
        by_id[node.id] = node

    # Check non-overlapping layout within the same group
    for i, na in enumerate(graph.nodes):
        for nb in graph.nodes[i + 1 :]:
            if _rect_overlap(na.layout, nb.layout):
                raise ContractError("canvas_layout", f"overlapping nodes: {na.id} and {nb.id}")

    constraints: dict[str, object] = {}
    if isinstance(host_recipe, dict) and isinstance(host_recipe.get("constraints"), dict):
        constraints = cast(dict[str, object], host_recipe["constraints"])
    forbid_flf_elem = bool(constraints.get("flf2v_forbids_element_nodes", graph.host == "dreamina_canvas"))
    forbid_text_inline = bool(constraints.get("text_node_inline_placeholder_forbidden", graph.host == "dreamina_canvas"))
    forbid_t2v_ref = bool(constraints.get("t2v_forbids_any_ref", graph.host == "dreamina_canvas"))

    for edge in graph.edges:
        if edge.source not in by_id or edge.target not in by_id:
            raise ContractError("canvas_port", f"edge {edge.id} references unknown node ({edge.source} -> {edge.target})")
        src = by_id[edge.source]
        dst = by_id[edge.target]
        if edge.source == edge.target:
            raise ContractError("canvas_cycle", f"self-loop on node {edge.source}")
        if dst.kind == "video_gen":
            mode = _normalize_mode(dst.paradigm or "t2v")
            if forbid_t2v_ref and mode == "t2v":
                raise ContractError("canvas_mode", f"{graph.host} t2v node {dst.id} forbids edge {edge.id} from {src.id}")
            if forbid_flf_elem and mode == "flf2v" and src.kind == "element":
                raise ContractError("canvas_mode", f"{graph.host} flf2v node {dst.id} forbids element node {src.id}")
            if edge.port in ("first_frame", "last_frame", "keyframe") and src.modality != "image":
                raise ContractError("canvas_port", f"frame port {edge.port} on {dst.id} requires image node, got {src.modality}")
        if forbid_text_inline and src.kind == "text_context" and edge.inline_placeholder:
            raise ContractError("canvas_mode", f"text_context node {src.id} must not use inline_placeholder on {edge.id}")

    _ = _compute_waves(list(graph.nodes), list(graph.edges))


def build_canvas_graph(
    project_root: Path,
    *,
    host: str,
    target_model: str | None = None,
    manifest_path: Path | None = None,
    batch_dir: Path | None = None,
) -> CanvasGraph:
    """Build a provider-neutral CanvasGraph IR from an assembled batch + VPR sidecars."""
    root = project_root.resolve()
    b_path = manifest_path or ((batch_dir / "batch.json") if batch_dir else (root / "06_prompt" / "batch.json"))
    batch = _read_json_dict(b_path)
    if not batch:
        raise ContractError("canvas_port", f"batch manifest not found or empty: {b_path}")
    host = _canonical_host(host)
    resolved_model = target_model or _str_val(batch, "target_model", "generic")
    project_id = _str_val(batch, "batch_id", root.name)
    packets = _as_dict_list(batch.get("packets"))
    if not packets and batch.get("gens"):
        # Support generation-manifest-v1.json (`gens` with `map_path`/`refplan_path`/`compiled_path`)
        for g in _as_dict_list(batch.get("gens")):
            packets.append({
                "gen": _str_val(g, "gen"),
                "map": _str_val(g, "map_path") or _str_val(g, "map"),
                "refplan": _str_val(g, "refplan_path") or _str_val(g, "refplan"),
                "compiled_txt": _str_val(g, "compiled_path") or _str_val(g, "compiled_txt"),
                "target_model": _str_val(g, "target_model"),
                "host": _str_val(g, "host") or _str_val(g, "target_host"),
                "prompt_card": _str_val(g, "prompt_card"),
            })
    else:
        # Also include standalone PV-<cut> previs_v2v sidecars not listed in 06_prompt/batch.json
        seen_gens = {_str_val(p, "gen") for p in packets}
        previs_root = root / "04_board" / "previs"
        if previs_root.is_dir():
            for gm in sorted(previs_root.glob("*/gen-map.json")):
                gm_doc = _read_json_dict(gm)
                gid = _str_val(gm_doc, "gen")
                if gid and gid not in seen_gens:
                    rp_cand = gm.with_name("gen-refplan.json")
                    pr_cand = gm.with_name("v2v_prompt.txt")
                    packets.append({
                        "gen": gid,
                        "map": gm.relative_to(root).as_posix(),
                        "refplan": rp_cand.relative_to(root).as_posix() if rp_cand.is_file() else "",
                        "compiled_txt": pr_cand.relative_to(root).as_posix() if pr_cand.is_file() else "",
                    })
                    seen_gens.add(gid)

    ledger_doc = _read_json_dict(root / "ledger.json")
    artifacts_raw = ledger_doc.get("artifacts")
    artifacts: dict[str, JsonValue] = cast(dict[str, JsonValue], artifacts_raw) if isinstance(artifacts_raw, dict) else {}

    def _pin_for(asset_ref: str) -> Pin | None:
        base_id = asset_ref.split("@", 1)[0].split("#", 1)[0].strip()
        vers_raw = artifacts.get(base_id)
        if not isinstance(vers_raw, list):
            return None
        cur = [cast(dict[str, JsonValue], v) for v in vers_raw if isinstance(v, dict) and v.get("status") == "current"]
        if not cur:
            return None
        latest = cur[-1]
        p_str = _str_val(latest, "path")
        sha_str = _str_val(latest, "sha256")
        if p_str and len(sha_str) == 64:
            return Pin(id=base_id, version=str(latest.get("version", 1)), sha256=sha_str, path=p_str)
        return None

    nodes: list[CanvasNode] = []
    edges: list[CanvasEdge] = []
    col_y: dict[int, int] = {0: 0, 1: 0, 2: 0, 3: 0, 4: 0}

    def _alloc_layout(col: int, height: int = _DEFAULT_H) -> NodeLayout:
        y = col_y[col]
        col_y[col] = y + height + _GAP_Y
        return NodeLayout(x=_COL_X[col], y=y, width=_DEFAULT_W, height=height)

    asset_nodes: dict[str, str] = {}
    element_nodes: dict[str, str] = {}
    keyframe_nodes: dict[str, str] = {}
    gen_node_by_clip: dict[str, str] = {}
    switch_ids: list[str] = []
    edge_seq = 0

    def _add_edge(src: str, dst: str, port: PortName, slot_index: int | None = None, inline_ph: str | None = None) -> None:
        nonlocal edge_seq
        edge_seq += 1
        edges.append(CanvasEdge(
            id=f"e_{edge_seq:03d}",
            source=src,
            target=dst,
            port=port,
            slot_index=slot_index,
            inline_placeholder=inline_ph,
        ))

    def _ensure_asset(key: str, title: str, modality: NodeModality, path_str: str | None = None) -> str:
        norm = key.strip()
        if norm in asset_nodes:
            return asset_nodes[norm]
        nid = f"asset_{len(asset_nodes) + 1:02d}"
        params: dict[str, JsonValue] = {}
        if path_str:
            params["path"] = path_str
        nodes.append(CanvasNode(
            id=nid,
            kind="asset",
            modality=modality,
            title=title or norm,
            pin=_pin_for(norm),
            layout=_alloc_layout(0),
            params=params,
        ))
        asset_nodes[norm] = nid
        return nid

    def _ensure_keyframe(frame_path: str, title: str) -> str:
        norm = frame_path.strip()
        if norm in keyframe_nodes:
            return keyframe_nodes[norm]
        nid = f"kf_{len(keyframe_nodes) + 1:02d}"
        nodes.append(CanvasNode(
            id=nid,
            kind="keyframe",
            modality="image",
            title=title or Path(norm).stem,
            pin=_pin_for(Path(norm).stem),
            layout=_alloc_layout(1),
            params={"path": norm},
        ))
        keyframe_nodes[norm] = nid
        return nid

    for idx, pkt in enumerate(packets, 1):
        gen_id = _str_val(pkt, "gen", f"GEN-{idx:02d}")
        map_rel = _str_val(pkt, "map")
        rp_rel = _str_val(pkt, "refplan")
        map_path = (root / map_rel) if map_rel and not Path(map_rel).is_absolute() else (Path(map_rel) if map_rel else b_path.parent / f"VPR-{idx:02d}.map.json")
        side = _read_json_dict(map_path)
        rp_path = (root / rp_rel) if rp_rel and not Path(rp_rel).is_absolute() else (Path(rp_rel) if rp_rel else map_path.with_name(map_path.name.replace(".map.json", ".refplan.json")))
        refplan = _read_json_dict(rp_path)

        unit_model = _str_val(pkt, "target_model") or _str_val(side, "target_model") or resolved_model
        unit_prompt_card = _str_val(pkt, "prompt_card") or _str_val(side, "prompt_card") or unit_model
        binding = side.get("model_binding") if isinstance(side.get("model_binding"), dict) else {}
        declared_host = (
            _str_val(pkt, "host")
            or _str_val(pkt, "target_host")
            or _str_val(cast(dict[str, JsonValue], binding), "host")
        )
        if declared_host and _canonical_host(declared_host) != host:
            raise ContractError("canvas_host", f"{gen_id} is bound to host {declared_host}, not requested canvas host {host}")
        unit_host = declared_host or host
        previs_usage = _str_val(side, "previs_usage")

        raw_mode = _str_val(side, "generation_mode") or _str_val(refplan, "mode") or "t2v"
        mode = _normalize_mode(raw_mode)
        duration_raw = side.get("duration_s")
        duration_s: float = float(duration_raw) if isinstance(duration_raw, (int, float)) else 5.0
        prompt_text = ""
        compiled_rel = _str_val(pkt, "compiled_txt")
        if compiled_rel:
            cp = (root / compiled_rel) if not Path(compiled_rel).is_absolute() else Path(compiled_rel)
            if cp.is_file():
                prompt_text = cp.read_text(encoding="utf-8")
        if not prompt_text:
            safe_model = unit_model.replace("/", "_")
            cand_c = map_path.parent / f"{map_path.name.replace('.map.json', '')}.{safe_model}.compiled.txt"
            if cand_c.is_file():
                prompt_text = cand_c.read_text(encoding="utf-8")

        v_nid = f"vid_{gen_id.lower().replace('-', '_')}"
        v_params: dict[str, JsonValue] = {
            "gen": gen_id,
            "duration_s": duration_s,
            "aspect": _str_val(side, "aspect", "9:16"),
            "paradigm_style": _str_val(side, "paradigm_prompt_style"),
            "prompt": prompt_text,
            "target_model": unit_model,
            "prompt_card": unit_prompt_card,
        }
        if unit_host:
            v_params["host"] = unit_host
        if previs_usage:
            v_params["previs_usage"] = previs_usage
        if isinstance(side.get("model_binding"), dict):
            v_params["model_binding"] = side["model_binding"]
        # DES-91: Propagate FLF2V transition archetype & boundary trim metadata into canvas graph
        if _str_val(side, "transition_archetype"):
            v_params["transition_archetype"] = _str_val(side, "transition_archetype")
        if isinstance(side.get("recommended_head_trim_frames"), int):
            v_params["recommended_head_trim_frames"] = side["recommended_head_trim_frames"]
        if isinstance(side.get("next_head_trim_frames"), int):
            v_params["next_head_trim_frames"] = side["next_head_trim_frames"]
        nodes.append(CanvasNode(
            id=v_nid,
            kind="video_gen",
            modality="video",
            title=f"{gen_id} ({mode})",
            clip_id=ClipId(gen_id),
            paradigm=mode,
            layout=_alloc_layout(2),
            params=v_params,
        ))
        gen_node_by_clip[gen_id] = v_nid

        # Wire keyframes (shared boundary deduplicated via keyframe_nodes dict; fallback to refplan uploads)
        uploads_list = _as_dict_list(refplan.get("uploads"))
        uploads_by_asset = {_str_val(u, "asset"): _str_val(u, "path") for u in uploads_list}
        s_frame = _str_val(side, "start_frame") or next((_str_val(u, "path") for u in uploads_list if _str_val(u, "role") == "first_frame"), "")
        e_frame = _str_val(side, "end_frame") or next((_str_val(u, "path") for u in uploads_list if _str_val(u, "role") == "last_frame"), "")
        if mode in ("i2v", "flf2v") and s_frame:
            kf_start = _ensure_keyframe(s_frame, f"KF {Path(s_frame).stem}")
            _add_edge(kf_start, v_nid, "first_frame", slot_index=1)
        if mode == "flf2v" and e_frame:
            kf_end = _ensure_keyframe(e_frame, f"KF {Path(e_frame).stem}")
            _add_edge(kf_end, v_nid, "last_frame", slot_index=2)
        if mode == "keyframe_multi":
            kf_raw = side.get("keyframe_frames")
            kf_paths: list[str] = []
            if isinstance(kf_raw, list):
                kf_paths = [p for p in kf_raw if isinstance(p, str) and p.strip()]
            if not kf_paths:
                kf_paths = [_str_val(u, "path") for u in uploads_list if _str_val(u, "role") == "keyframe_ref" and _str_val(u, "path")]
            for slot_i, kf_p in enumerate(kf_paths, 1):
                kf_id = _ensure_keyframe(kf_p, f"KF {Path(kf_p).stem}")
                _add_edge(kf_id, v_nid, "keyframe", slot_index=slot_i)

        # Wire reference assets / elements (always wire audio refs even on i2v/flf2v)
        elements = _as_dict_list(refplan.get("elements"))
        if elements:
            for slot_i, el in enumerate(elements, 1):
                if _str_val(el, "delivery") != "reference":
                    continue
                role = _str_val(el, "role")
                asset_ref = _str_val(el, "asset")
                label = _str_val(el, "element", asset_ref)
                if not asset_ref:
                    continue
                mod: NodeModality = "audio" if role in _AUDIO_ROLES else ("video" if role in _VIDEO_ROLES else "image")
                if mode == "t2v" or (mode in ("flf2v", "i2v") and mod == "image"):
                    continue
                if role in ("first_frame", "last_frame", "keyframe_ref"):
                    continue
                a_nid = _ensure_asset(asset_ref, label, mod, uploads_by_asset.get(asset_ref) or None)
                use_element = host == "dreamina_canvas" and mode == "r2v" and role == "identity_ref"
                if use_element:
                    elem_key = f"elem:{asset_ref.split('@', 1)[0]}"
                    if elem_key not in element_nodes:
                        enid = f"elem_{len(element_nodes) + 1:02d}"
                        nodes.append(CanvasNode(
                            id=enid,
                            kind="element",
                            modality="composite",
                            title=f"Element: {label}",
                            layout=_alloc_layout(1, height=180),
                            params={"label": label, "source_asset": asset_ref},
                        ))
                        element_nodes[elem_key] = enid
                        _add_edge(a_nid, enid, "element_main", slot_index=1)
                    enid = element_nodes[elem_key]
                    sidx = el.get("slot_index")
                    _add_edge(enid, v_nid, "reference", slot_index=sidx if isinstance(sidx, int) else slot_i, inline_ph=f"{{{{node:{enid}}}}}")
                else:
                    sidx = el.get("slot_index")
                    port_name: PortName = "motion_video" if mod == "video" else "reference"
                    ph = f"{{{{node:{a_nid}}}}}" if host == "dreamina_canvas" else None
                    _add_edge(a_nid, v_nid, port_name, slot_index=sidx if isinstance(sidx, int) else slot_i, inline_ph=ph)

        # Wire sidecar voice_references if absent from refplan elements (DES-76/77; never attach media edges to t2v)
        vrefs_raw = side.get("voice_references")
        if mode != "t2v" and isinstance(vrefs_raw, dict):
            existing_el_assets = {_str_val(e, "asset").split("@", 1)[0] for e in elements if _str_val(e, "delivery") == "reference"}
            for spk_id, vinfo_raw in sorted(vrefs_raw.items()):
                if not isinstance(vinfo_raw, dict):
                    continue
                vinfo = cast(dict[str, JsonValue], vinfo_raw)
                v_ref = _str_val(vinfo, "ref")
                if not v_ref or v_ref.split("@", 1)[0] in existing_el_assets:
                    continue
                v_kind = _str_val(vinfo, "kind", "voice_sample")
                v_mod: NodeModality = "video" if v_kind == "speech_video" else "audio"
                v_label = _str_val(vinfo, "label", f"{spk_id} voice")
                a_nid = _ensure_asset(v_ref, v_label, v_mod, uploads_by_asset.get(v_ref) or None)
                sidx = vinfo.get("slot_index")
                ph = f"{{{{node:{a_nid}}}}}" if host == "dreamina_canvas" else None
                _add_edge(a_nid, v_nid, "motion_video" if v_mod == "video" else "reference", slot_index=sidx if isinstance(sidx, int) else None, inline_ph=ph)
                existing_el_assets.add(v_ref.split("@", 1)[0])

        # Wire chained predecessor dependencies (prev_tail / prev_ref)
        for ref in _as_dict_list(side.get("references")):
            attach = _str_val(ref, "attach")
            src_clip = _str_val(ref, "ref")
            if attach in ("prev_tail", "prev_tail_video", "prev_ref") and src_clip in gen_node_by_clip:
                _add_edge(gen_node_by_clip[src_clip], v_nid, "prev_tail")

        # Switch node per GEN (for multi-take selection)
        sw_nid = f"sw_{gen_id.lower().replace('-', '_')}"
        nodes.append(CanvasNode(
            id=sw_nid,
            kind="switch",
            modality="video",
            title=f"Switch {gen_id}",
            clip_id=ClipId(gen_id),
            layout=_alloc_layout(3, height=140),
            params={"selected_index": 0},
        ))
        _add_edge(v_nid, sw_nid, "candidate", slot_index=1)
        switch_ids.append(sw_nid)

    # Timeline assembly node
    if switch_ids:
        tl_nid = "timeline_main"
        nodes.append(CanvasNode(
            id=tl_nid,
            kind="timeline",
            modality="composite",
            title=f"Timeline ({project_id})",
            layout=_alloc_layout(4, height=180),
            params={"clip_order": list(gen_node_by_clip.keys())},
        ))
        for idx, sw_id in enumerate(switch_ids, 1):
            _add_edge(sw_id, tl_nid, "timeline_video", slot_index=idx)

    waves = _compute_waves(nodes, edges)
    return CanvasGraph(
        project_id=project_id,
        host=host,
        target_model=resolved_model,
        nodes=tuple(nodes),
        edges=tuple(edges),
        execution_waves=waves,
    )


def transpile_canvas_graph(
    graph: CanvasGraph,
    *,
    canvas_project_id: str = "<CANVAS_PROJECT_ID>",
) -> dict[str, JsonValue]:
    """Transpile a validated CanvasGraph into host-specific CLI/MCP/API commands."""
    validate_canvas_graph(graph)
    by_id = {n.id: n for n in graph.nodes}
    incoming: dict[str, list[CanvasEdge]] = {n.id: [] for n in graph.nodes}
    for e in graph.edges:
        incoming[e.target].append(e)

    if graph.host == "dreamina_canvas":
        steps: list[JsonValue] = []
        for wave_idx, wave in enumerate(graph.execution_waves, 1):
            for nid in wave:
                node = by_id[nid]
                if node.kind in ("asset", "keyframe"):
                    p = _str_val(node.params, "path", "<LOCAL_PATH>")
                    steps.append({
                        "wave": wave_idx,
                        "node_id": nid,
                        "op": "upload_resource",
                        "command": cast(JsonValue, ["dreamina-canvas", "resource", "upload", "--project-id", canvas_project_id, "--file", p, "--format", "json"]),
                    })
                    if node.modality == "image":
                        steps.append({
                            "wave": wave_idx,
                            "node_id": nid,
                            "op": "import_image_node",
                            "command": cast(JsonValue, [
                                "dreamina-canvas", "node", "create", "image",
                                "--project-id", canvas_project_id,
                                "--resource-id", f"<res_of_{nid}>",
                                "--import-kind", "local_upload",
                                "--title", node.title,
                                "--x", str(node.layout.x),
                                "--y", str(node.layout.y),
                                "--non-interactive", "--format", "json",
                            ]),
                        })
                    elif node.modality == "audio":
                        steps.append({
                            "wave": wave_idx,
                            "node_id": nid,
                            "op": "import_audio_node",
                            "command": cast(JsonValue, [
                                "dreamina-canvas", "node", "create", "audio",
                                "--project-id", canvas_project_id,
                                "--resource-id", f"<res_of_{nid}>",
                                "--import-kind", "local_upload",
                                "--title", node.title,
                                "--x", str(node.layout.x),
                                "--y", str(node.layout.y),
                                "--non-interactive", "--format", "json",
                            ]),
                        })
                    elif node.modality == "video":
                        steps.append({
                            "wave": wave_idx,
                            "node_id": nid,
                            "op": "import_video_node",
                            "command": cast(JsonValue, [
                                "dreamina-canvas", "node", "create", "video",
                                "--project-id", canvas_project_id,
                                "--resource-id", f"<res_of_{nid}>",
                                "--import-kind", "local_upload",
                                "--title", node.title,
                                "--x", str(node.layout.x),
                                "--y", str(node.layout.y),
                                "--non-interactive", "--format", "json",
                            ]),
                        })
                elif node.kind == "element":
                    mains = [e.source for e in incoming[nid] if e.port == "element_main"]
                    ecmd: list[str] = [
                        "dreamina-canvas", "node", "create", "element",
                        "--project-id", canvas_project_id,
                        "--title", node.title,
                    ]
                    for m in mains:
                        ecmd.extend(["--main", m])
                    ecmd.extend(["--x", str(node.layout.x), "--y", str(node.layout.y), "--non-interactive", "--format", "json"])
                    steps.append({
                        "wave": wave_idx,
                        "node_id": nid,
                        "op": "create_element",
                        "refs": cast(JsonValue, [f"node:{m}" for m in mains]),
                        "command": cast(JsonValue, ecmd),
                    })
                elif node.kind == "video_gen":
                    d_mode = "first_last_frame" if node.paradigm in ("i2v", "flf2v") else ("t2v" if node.paradigm == "t2v" else "m2v")
                    ordered = sorted(incoming[nid], key=lambda e: (e.slot_index or 999, e.id))
                    raw_dur = node.params.get("duration_s")
                    dur_int = int(round(float(raw_dur))) if isinstance(raw_dur, (int, float)) else 5
                    req_dur = max(4, dur_int)
                    cmd: list[str] = [
                        "dreamina-canvas", "node", "create", "video",
                        "--project-id", canvas_project_id,
                        "--mode", d_mode,
                        "--model", _str_val(node.params, "target_model", graph.target_model),
                        "--ratio", _str_val(node.params, "aspect", "9:16"),
                        "--duration", str(req_dur),
                    ]
                    if d_mode != "t2v":
                        for e in ordered:
                            if e.port in ("first_frame", "last_frame", "keyframe", "reference", "motion_video", "prev_tail"):
                                cmd.extend(["--ref", f"node:{e.source}"])
                    cmd.extend([
                        "--title", node.title,
                        "--prompt", _str_val(node.params, "prompt"),
                        "--x", str(node.layout.x),
                        "--y", str(node.layout.y),
                        "--run", "--non-interactive", "--format", "json",
                    ])
                    step_entry: dict[str, JsonValue] = {"wave": wave_idx, "node_id": nid, "op": "create_video_node", "command": cast(JsonValue, cmd)}
                    if req_dur != dur_int:
                        step_entry["edit_duration_s"] = raw_dur if isinstance(raw_dur, (int, float)) else dur_int
                    steps.append(step_entry)
                elif node.kind == "switch":
                    cands = [e.source for e in incoming[nid] if e.port == "candidate"]
                    selected = cands[0] if cands else ""
                    steps.append({
                        "wave": wave_idx,
                        "node_id": nid,
                        "op": "select_switch_candidate",
                        "candidates": cast(JsonValue, cands),
                        "selected_candidate": selected,
                    })
                elif node.kind == "timeline":
                    clips: list[str] = []
                    for e in sorted(incoming[nid], key=lambda e: e.slot_index or 999):
                        src_node = by_id.get(e.source)
                        if src_node is not None and src_node.kind == "switch":
                            sw_cands = [se.source for se in incoming[e.source] if se.port == "candidate"]
                            if not sw_cands:
                                continue
                            resolved_src = sw_cands[0]
                        else:
                            resolved_src = e.source
                        clips.append(f"{resolved_src},kind=canvas_node")
                    tcmd: list[str] = ["dreamina-canvas", "node", "create", "timeline", "--project-id", canvas_project_id, "--title", node.title]
                    for c in clips:
                        tcmd.extend(["--clip", c])
                    tcmd.extend(["--x", str(node.layout.x), "--y", str(node.layout.y), "--non-interactive", "--format", "json"])
                    steps.append({"wave": wave_idx, "node_id": nid, "op": "create_timeline", "clips": cast(JsonValue, clips), "command": cast(JsonValue, tcmd)})
        return {"format": "dreamina-canvas-plan/1", "host": graph.host, "target_model": graph.target_model, "steps": steps}

    if graph.host == "newtake_canvas":
        calls: list[JsonValue] = [{
            "tool": "create_director_studio",
            "arguments": {
                "generationType": "video",
                "request": {"title": graph.project_id},
                "idempotencyKey": f"studio-{graph.project_id}",
            },
        }]
        for wave_idx, wave in enumerate(graph.execution_waves, 1):
            for nid in wave:
                node = by_id[nid]
                if node.kind in ("asset", "keyframe"):
                    nt_type = "audio" if node.modality == "audio" else ("video" if node.modality == "video" else "image")
                    calls.append({
                        "wave": wave_idx,
                        "tool": "create_node",
                        "arguments": {
                            "name": node.title or nid,
                            "nodeType": nt_type,
                            "idempotencyKey": f"node-{nid}",
                            "data": {"url": [_str_val(node.params, "path")]} if _str_val(node.params, "path") else {},
                            "x": node.layout.x,
                            "y": node.layout.y,
                        },
                    })
                elif node.kind == "video_gen":
                    usage = _str_val(node.params, "previs_usage")
                    if usage == "source_edit":
                        nt_intent = "edit"
                    elif usage == "motion_reference":
                        nt_intent = "reference"
                    else:
                        nt_intent = "edit" if node.paradigm == "video_edit" else ("generate" if node.paradigm in ("i2v", "flf2v", "t2v") else "reference")
                    in_edges = incoming[nid]
                    raw_nt_dur = node.params.get("duration_s", 5)
                    nt_dur_num = float(raw_nt_dur) if isinstance(raw_nt_dur, (int, float)) else 5.0
                    nt_req_dur = max(3, int(round(nt_dur_num)))
                    args: dict[str, JsonValue] = {
                        "name": node.title or nid,
                        "nodeType": "video",
                        "idempotencyKey": f"node-{nid}",
                        "intent": nt_intent,
                        "model": _str_val(node.params, "target_model", graph.target_model),
                        "prompt": _str_val(node.params, "prompt"),
                        "params": {
                            "duration": nt_req_dur,
                            "aspectRatio": _str_val(node.params, "aspect", "9:16"),
                        },
                        "x": node.layout.x,
                        "y": node.layout.y,
                        "run": False,
                    }
                    first_e = next((e for e in in_edges if e.port == "first_frame"), None)
                    last_e = next((e for e in in_edges if e.port == "last_frame"), None)
                    motion_refs = [e.source for e in sorted((e for e in in_edges if e.port == "motion_video"), key=lambda e: (e.slot_index or 999, e.id))]
                    other_refs = [e.source for e in sorted((e for e in in_edges if e.port in ("reference", "keyframe", "prev_tail")), key=lambda e: (e.slot_index or 999, e.id))]
                    refs = [*motion_refs, *other_refs]
                    if first_e and not last_e and not refs and nt_intent == "generate":
                        args["startFrameNode"] = first_e.source
                    elif first_e or last_e or refs:
                        if nt_intent == "generate":
                            args["intent"] = "reference"
                        ordered_left = [
                            *(([first_e.source] if first_e else [])),
                            *(([last_e.source] if last_e else [])),
                            *refs,
                        ]
                        args["left"] = cast(JsonValue, ordered_left)
                    calls.append({"wave": wave_idx, "tool": "create_node", "arguments": args})
                elif node.kind == "switch":
                    cands = [e.source for e in incoming[nid] if e.port == "candidate"]
                    if cands:
                        calls.append({
                            "wave": wave_idx,
                            "tool": "create_switch",
                            "arguments": {
                                "request": {"switchId": nid},
                                "videoNodeId": cands[0],
                                "imageNodeIds": cast(JsonValue, cands[1:]),
                                "idempotencyKey": f"sw-{nid}",
                            },
                        })
        calls.append({"tool": "validate_director_studio_request", "arguments": {"project": graph.project_id}})
        calls.append({"tool": "run_director_studio", "arguments": {"project": graph.project_id}})
        return {"format": "newtake-director-studio-plan/1", "host": graph.host, "target_model": graph.target_model, "calls": calls}

    if graph.host == "elevenlabs_flow":
        el_calls: list[JsonValue] = [{"tool": "creative_create_flow", "arguments": {"name": graph.project_id}}]
        el_model = graph.target_model if graph.target_model in ("bytedance-seedance-v2.6", "bytedance-seedance-v2.5", "kling-3-pro", "veo-3.1-generate-001", "wan-2.6") else "bytedance-seedance-v2.6"
        for wave_idx, wave in enumerate(graph.execution_waves, 1):
            for nid in wave:
                node = by_id[nid]
                if node.kind in ("asset", "keyframe"):
                    el_calls.append({"wave": wave_idx, "tool": "creative_add_flow_asset_node", "arguments": {"id": nid, "path": _str_val(node.params, "path")}})
                elif node.kind == "video_gen":
                    el_args: dict[str, JsonValue] = {
                        "node_type": "video-generation",
                        "model_id": el_model,
                        "label": node.title or nid,
                        "prompt": _str_val(node.params, "prompt"),
                    }
                    src_ids = [e.source for e in incoming[nid]]
                    if src_ids:
                        el_args["connect_from"] = cast(JsonValue, src_ids)
                    el_calls.append({"wave": wave_idx, "tool": "creative_add_flow_node", "arguments": el_args})
                    for e in incoming[nid]:
                        el_calls.append({"wave": wave_idx, "tool": "creative_connect_flow_nodes", "arguments": {"source": e.source, "target": nid, "port": e.port}})
        el_calls.append({"tool": "creative_run_flow_nodes", "arguments": {"nodes": cast(JsonValue, [n.id for n in graph.nodes if n.kind == "video_gen"])}})
        return {"format": "elevenlabs-flow-plan/1", "host": graph.host, "target_model": graph.target_model, "calls": el_calls}

    if graph.host == "comfyui_graph":
        workflow: dict[str, JsonValue] = {}
        class_map = {
            "t2v": "EmptyLatentVideo",
            "i2v": "ImageToVideo",
            "flf2v": "FirstLastFrameToVideo",
            "keyframe_multi": "MultiKeyframeToVideo",
            "r2v": "ReferenceToVideo",
            "video_edit": "VideoToVideo",
            "video_extend": "VideoExtend",
        }
        for node in graph.nodes:
            if node.kind in ("asset", "keyframe"):
                if node.modality == "audio":
                    workflow[node.id] = {
                        "class_type": "LoadAudio",
                        "inputs": {"audio": _str_val(node.params, "path")},
                    }
                elif node.modality == "video":
                    workflow[node.id] = {
                        "class_type": "LoadVideo",
                        "inputs": {"video": _str_val(node.params, "path")},
                    }
                else:
                    workflow[node.id] = {
                        "class_type": "LoadImage",
                        "inputs": {"image": _str_val(node.params, "path")},
                    }
            elif node.kind == "video_gen":
                inputs: dict[str, JsonValue] = {"prompt": _str_val(node.params, "prompt"), "model": _str_val(node.params, "target_model", graph.target_model)}
                node_by_id = {n.id: n for n in graph.nodes}
                for e in incoming[node.id]:
                    src_n = node_by_id.get(e.source)
                    if e.port == "first_frame":
                        inputs["start_image"] = [e.source, 0]
                    elif e.port == "last_frame":
                        inputs["end_image"] = [e.source, 0]
                    elif e.port == "keyframe":
                        inputs[f"keyframe_{e.slot_index or 1}"] = [e.source, 0]
                    elif e.port == "prev_tail":
                        inputs["prev_tail"] = [e.source, 0]
                    elif e.port == "reference":
                        if src_n and src_n.modality == "audio":
                            inputs[f"audio_ref_{e.slot_index or 1}"] = [e.source, 0]
                        elif src_n and src_n.modality == "video":
                            inputs[f"video_ref_{e.slot_index or 1}"] = [e.source, 0]
                        else:
                            inputs[f"ref_{e.slot_index or 1}"] = [e.source, 0]
                    elif e.port == "motion_video":
                        inputs["driving_video"] = [e.source, 0]
                workflow[node.id] = {
                    "class_type": class_map.get(node.paradigm or "t2v", "ImageToVideo"),
                    "inputs": inputs,
                }
                workflow[f"save_{node.id}"] = {
                    "class_type": "SaveVideo",
                    "inputs": {"video": [node.id, 0], "filename_prefix": node.title},
                }
        return {"format": "comfyui-workflow/1", "host": graph.host, "target_model": graph.target_model, "workflow": workflow}

    # Flat-call fallback (gemflow_flow / standard_api)
    flat_waves: list[JsonValue] = []
    for wave_idx, wave in enumerate(graph.execution_waves, 1):
        items: list[JsonValue] = []
        for nid in wave:
            node = by_id[nid]
            if node.kind == "video_gen":
                items.append({
                    "clip_id": node.clip_id,
                    "paradigm": node.paradigm,
                    "prompt": _str_val(node.params, "prompt"),
                    "duration_s": node.params.get("duration_s", 5),
                    "aspect": _str_val(node.params, "aspect", "9:16"),
                    "target_model": _str_val(node.params, "target_model", graph.target_model),
                    "host": _str_val(node.params, "host", graph.host),
                    "inputs": [{"source": e.source, "port": e.port} for e in incoming[nid]],
                })
        if items:
            flat_waves.append({"wave": wave_idx, "calls": items})
    return {"format": "flat-wave-plan/1", "host": graph.host, "target_model": graph.target_model, "waves": flat_waves}
