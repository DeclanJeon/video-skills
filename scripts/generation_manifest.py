#!/usr/bin/env python3
"""Freeze the QA4-approved generation inputs and compile them into a production batch (DES-37).

  freeze         run the QA4 checks and the reference-plan check, then write generation-manifest-v1.json
  check          report drift between the frozen manifest and the files on disk
  stamp-credit   bind credit-estimate-v1.json to this manifest (this voids any earlier approval)
  compile-state  write production-state-v1.json (the State that `production init` takes)

Nothing here calls a provider or spends credits.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [
    str(ROOT / "scripts"),
    str(ROOT / "video-preproduction-skills" / "scripts"),
    str(ROOT / "video-production-skills"),
]

import prompt_batch_check  # noqa: E402
from previs_v2v import gen_sidecar  # noqa: E402
import provider_doc_sync as doc_sync  # noqa: E402
from cp2 import model_facts as mf_mod  # noqa: E402
from cp2.ledger import Ledger  # noqa: E402
from cp2.prompt_compile import compile_for_model, compile_prompt  # noqa: E402
from production.adapters import resolve_legacy  # noqa: E402
from production.contracts import validate_state  # noqa: E402
from production.gmf import (  # noqa: E402
    CREDIT_NAME, GMF_NAME, SOURCE_MAP_NAME, Gmf, GmfGen, gmf_sha256, load_gmf,
)
from production.models import (  # noqa: E402
    Batch, Clip, ContractError, JoinPlan, Pin, Reference, State, VoiceRefBinding,
)
from production.upstream import CoverageEnvelope, verify_scope  # noqa: E402
from refplan_check import VOICE_ROLES, base, check_refplan  # noqa: E402

COVERAGE_NAME = "production-coverage-v1.json"
STATE_NAME = "production-state-v1.json"
PREDECESSOR_MODALITY = {"prev_tail": "image", "prev_tail_video": "video", "prev_ref": "video"}


class GmfError(ValueError):
    """The freeze or compile cannot proceed; the message names what to fix in preproduction."""


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise GmfError(f"{path.name}: {error}") from error


def _local(root: Path, name: str) -> Path:
    path = (root / name).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise GmfError(f"expected a project-local file: {name}")
    return path


def _refplan_path(entry: dict) -> str:
    if entry.get("refplan"):
        return entry["refplan"]
    name = entry["map"]
    if not name.endswith(".map.json"):
        raise GmfError(f"{name}: give the packet an explicit 'refplan' path")
    return name[: -len(".map.json")] + ".refplan.json"


def _board(root: Path, plan: dict) -> list[dict]:
    with _local(root, plan["index"]).open(newline="", encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def _blocking(findings: list[dict]) -> list[dict]:
    return [f for f in findings if f["severity"] in ("error", "unverified")]


def freeze_gmf(
    project: Path,
    manifest: Path,
    *,
    batch_check=prompt_batch_check.check,
    force: bool = False,
    target_model: str | None = None,
) -> dict:
    root = project.resolve(strict=True)
    target = root / GMF_NAME
    if target.exists() and not force:
        raise GmfError(f"{GMF_NAME} already exists; pass force to re-freeze (this voids the credit approval)")
    plan = _json(_local(root, str(manifest.resolve().relative_to(root))))
    result = batch_check(root, manifest.resolve())
    pending = _blocking(result["batch"]) + [f for rows in result["packets"].values() for f in _blocking(rows)]
    if pending:
        detail = "; ".join(f'{f["severity"]} {f["code"]}: {f["message"]}' for f in pending[:5])
        raise GmfError(f"QA4 checks are not clean ({len(pending)}): {detail}")
    book = Ledger.load(root)
    rows = _board(root, plan)
    adapter_by_gen: dict[str, dict] = {}
    adapter_manifest_path = root / "model-adapter-manifest-v1.json"
    if adapter_manifest_path.is_file():
        try:
            am = _json(adapter_manifest_path)
            for pkt in am.get("packets") or []:
                if isinstance(pkt, dict) and pkt.get("gen"):
                    adapter_by_gen[str(pkt["gen"])] = pkt
            if not target_model and am.get("target_model"):
                target_model = str(am["target_model"])
        except (OSError, ValueError):
            pass
    if not target_model and isinstance(plan.get("target_model"), str) and plan["target_model"].strip():
        target_model = str(plan["target_model"])
    if not target_model and not adapter_by_gen:
        # No chosen model: still restructure into the generic, widely compatible prompt shape (DES-47).
        header0 = _json(root / "04_board/index-header.json") if (root / "04_board/index-header.json").is_file() else {}
        chosen = header0.get("target_model") if isinstance(header0, dict) else None
        target_model = str(chosen) if isinstance(chosen, str) and chosen.strip() else "generic"

    model_profile_sha: str | None = None
    model_profile: dict | None = None
    model_facts_data: dict | None = None
    smap_for_genre = _json(root / SOURCE_MAP_NAME) if (root / SOURCE_MAP_NAME).is_file() else {}
    genre_ctx = smap_for_genre.get("genre_context") if isinstance(smap_for_genre, dict) else None
    gpr_path = root / "00_brief" / "GPR.json"
    if gpr_path.is_file():
        try:
            from genre_crosswalk import resolve_genre_context
            resolved_gctx = resolve_genre_context(_json(gpr_path))
            if resolved_gctx:
                genre_ctx = resolved_gctx
        except (OSError, ValueError, ImportError):
            pass
    unknown_target_model: str | None = None
    prov: dict | None = None
    if target_model:
        try:
            prov, model_profile = doc_sync.resolve_provider(target_model)
        except KeyError as exc:
            # DES-94 packets may carry an exact host-specific model key that is not
            # part of the older DES-47 provider-doc registry. That is valid only
            # when the packet also supplies exact compiled bytes; compilation from
            # a provider prompt profile still requires a registered provider.
            unknown_target_model = str(exc)
        header = _json(root / "04_board/index-header.json") if (root / "04_board/index-header.json").is_file() else {}
        ref_path = header.get("model_facts_ref") if isinstance(header, dict) else None
        fpath = (root / ref_path) if (isinstance(ref_path, str) and (root / ref_path).is_file()) else (root / "model-facts" / f"{target_model}.json")
        if not fpath.is_file() and prov is not None:
            fpath = root / "model-facts" / f"{prov['id']}.json"
        if fpath.is_file():
            model_facts_data = mf_mod.load(fpath)

    gens: list[GmfGen] = []
    automatic_pv = {gen_sidecar.gen_id(row["cut"].strip()) for row in rows
                    if (row.get("render_mode") or "").strip() == "previs_v2v"}
    for entry in plan["packets"]:
        side = _json(_local(root, entry["map"]))
        if side.get("gen") in automatic_pv:
            raise GmfError(f'duplicate GEN {side["gen"]}: previs packets are synthesized from their motion bundle; do not also list them in batch packets')
        prompt = _local(root, entry["prompt"])
        refplan_file = _local(root, _refplan_path(entry))
        refplan = _json(refplan_file)
        findings = check_refplan(refplan, side, rows, project=root, prompt=prompt.read_text(encoding="utf-8"))
        if _blocking(findings):
            detail = "; ".join(f'{f["code"]}: {f["message"]}' for f in _blocking(findings)[:5])
            raise GmfError(f'{side.get("gen")}: reference plan is not clean: {detail}')
        assets_indexed: list[tuple[int, str, str]] = []
        seen_assets: set[tuple[str, str]] = set()
        for idx, element in enumerate(refplan["elements"]):
            if element["delivery"] == "reference":
                record = book.resolve(element["asset"])
                pair = (base(element["asset"]), record["sha256"])
                if pair not in seen_assets:
                    seen_assets.add(pair)
                    slot_order = element.get("slot_index") if isinstance(element.get("slot_index"), int) else 10_000 + idx
                    assets_indexed.append((slot_order, pair[0], pair[1]))
        assets_indexed.sort(key=lambda item: (item[0], item[1], item[2]))
        assets = [(aid, sha) for _, aid, sha in assets_indexed]
        compiled_rel: str | None = None
        compiled_digest: str | None = None
        payload_rel: str | None = None
        payload_digest: str | None = None
        gen_mode: str | None = str(side.get("generation_mode") or refplan.get("mode") or "t2v").lower() if side.get("generation_mode") or refplan.get("mode") else None
        gen_target_model: str | None = str(entry.get("target_model") or target_model) if (entry.get("target_model") or target_model) else None
        gen_host: str | None = str(entry.get("host") or side.get("target_host")) if (entry.get("host") or side.get("target_host")) else None
        gen_prompt_card: str | None = str(entry.get("prompt_card") or side.get("prompt_card")) if (entry.get("prompt_card") or side.get("prompt_card")) else None
        explicit_compiled = entry.get("compiled_txt")
        if isinstance(explicit_compiled, str) and explicit_compiled.strip():
            compiled_file = _local(root, explicit_compiled)
            compiled_rel = compiled_file.relative_to(root).as_posix()
            compiled_digest = _sha(compiled_file)
        explicit_payload = entry.get("payload_json")
        if isinstance(explicit_payload, str) and explicit_payload.strip():
            payload_file = _local(root, explicit_payload)
            payload_rel = payload_file.relative_to(root).as_posix()
            payload_digest = _sha(payload_file)
        adapted = adapter_by_gen.get(str(side.get("gen") or ""))
        if adapted and not target_model:
            c_txt = adapted.get("compiled_txt")
            p_json = adapted.get("payload_json")
            if isinstance(c_txt, str) and (root / c_txt).is_file():
                compiled_rel = c_txt
                compiled_digest = _sha(root / c_txt)
            if isinstance(p_json, str) and (root / p_json).is_file():
                payload_rel = p_json
                payload_digest = _sha(root / p_json)
            if adapted.get("target_model"):
                gen_target_model = str(adapted["target_model"])
            if adapted.get("generation_mode"):
                gen_mode = str(adapted["generation_mode"])
        if not compiled_rel and gen_target_model and gen_target_model != target_model:
            raise GmfError(f'{side.get("gen")}: packet target_model {gen_target_model} differs from batch model {target_model}; provide exact compiled_txt bytes for this unit')
        elif model_profile is not None and not compiled_rel:
            m_res = compile_for_model(
                prompt.read_text(encoding="utf-8"),
                side,
                model_profile=model_profile,
                refplan=refplan,
                model_facts=model_facts_data,
                target_model=target_model,
                genre_context=genre_ctx,
            )
            if not m_res["compatibility"]["ok"]:
                raise GmfError(f'{side.get("gen")}: model compatibility failed for {target_model}: {m_res["compatibility"]["blockers"]}')
            model_profile_sha = m_res["profile_sha256"]
            compiled_file = prompt.with_suffix(".compiled.txt")
            compiled_file.write_text(m_res["compiled_prompt"], encoding="utf-8")
            compiled_rel = compiled_file.relative_to(root).as_posix()
            compiled_digest = _sha(compiled_file)
            payload_file = prompt.with_suffix(".payload.json")
            payload_file.write_text(json.dumps({
                "target_model": m_res["target_model"],
                "provider": m_res["provider"],
                "dialect": m_res["dialect"],
                "generation_mode": m_res.get("generation_mode"),
                "prompt": m_res["compiled_prompt"],
                "negative_prompt": m_res["negative_prompt"],
                "negative_rewrite_notes": m_res["negative_rewrite_notes"],
                "provider_params": m_res["provider_params"],
            }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            payload_rel = payload_file.relative_to(root).as_posix()
            payload_digest = _sha(payload_file)
        elif not compiled_rel and gen_target_model:
            detail = f" ({unknown_target_model})" if unknown_target_model else ""
            raise GmfError(f'{side.get("gen")}: target_model {gen_target_model} has no usable provider prompt profile{detail}; provide exact compiled_txt bytes for this unit')
        elif side.get("prompt_profile") in ("multishot_compact", "action_timeline") and not compiled_rel:
            compiled_text = compile_prompt(prompt.read_text(encoding="utf-8"), side, refplan=refplan)
            compiled_file = prompt.with_suffix(".compiled.txt")
            compiled_file.write_text(compiled_text, encoding="utf-8")
            compiled_rel = compiled_file.relative_to(root).as_posix()
            compiled_digest = _sha(compiled_file)
        gens.append(GmfGen(
            gen=side["gen"], vpr_path=entry["prompt"], vpr_sha256=_sha(prompt),
            map_path=entry["map"], map_sha256=_sha(_local(root, entry["map"])),
            refplan_path=_refplan_path(entry), refplan_sha256=_sha(refplan_file),
            duration_s=float(side["duration_s"]), audio_path=side.get("audio_path") or "native",
            reference_assets=tuple(assets),
            compiled_path=compiled_rel, compiled_sha256=compiled_digest,
            target_model=gen_target_model, host=gen_host, prompt_card=gen_prompt_card, generation_mode=gen_mode,
            payload_path=payload_rel, payload_sha256=payload_digest))
    gens.extend(_previs_gens(root, rows))
    approved = tuple(sorted({sha for g in gens for _, sha in g.reference_assets}))
    body = dict(batch_id=plan.get("batch_id") or root.name, gens=[g.model_dump(mode="json") for g in gens],
                approved_asset_sha256=list(approved))
    scope = "gmf-" + hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:12]
    gmf = Gmf(batch_id=body["batch_id"], scope_revision=scope, gens=tuple(gens), approved_asset_sha256=approved,
              lint={"prompt_batch": 0, "reference_plan": 0},
              target_model=target_model, model_profile_sha256=model_profile_sha,
              genre_context=genre_ctx)
    target.write_text(gmf.model_dump_json(indent=2) + "\n", encoding="utf-8")
    latched = _latch(root)
    return {"ok": True, "path": GMF_NAME, "gmf_sha256": _sha(target), "scope_revision": scope, "latched": latched}


def _previs_gens(root: Path, rows: list[dict]) -> list[GmfGen]:
    """DES-60: every previs_v2v board cut becomes a standalone PV-<cut> GEN built from its QA4-clean bundle.
    A previs cut without a clean bundle refuses the freeze: it must never silently vanish from the batch."""
    out: list[GmfGen] = []
    for row in rows:
        if (row.get("render_mode") or "").strip() != "previs_v2v":
            continue
        cut = row["cut"].strip()
        try:
            built = gen_sidecar.build(root, cut)
        except gen_sidecar.PrevisGenError as error:
            raise GmfError(f"{error} (run the previs plate and bundle stages before freezing)") from error
        compiled_path = built.get("compiled_path")
        out.append(GmfGen(
            gen=built["gen"], vpr_path=built["vpr_path"], vpr_sha256=_sha(root / built["vpr_path"]),
            map_path=built["map_path"], map_sha256=_sha(root / built["map_path"]),
            refplan_path=built["refplan_path"], refplan_sha256=_sha(root / built["refplan_path"]),
            duration_s=built["duration_s"], audio_path=built["audio_path"],
            reference_assets=tuple(built["reference_assets"]), generation_mode="video_edit",
            compiled_path=compiled_path, compiled_sha256=(_sha(root / compiled_path) if compiled_path else None),
            target_model=built.get("target_model"), host=built.get("host"), prompt_card=built.get("prompt_card")))
    return out


def _latch(root: Path) -> bool:
    """Make 'a manifest is required' independent of the manifest file itself."""
    path = root / SOURCE_MAP_NAME
    if not path.is_file():
        return False
    data = json.loads(path.read_text(encoding="utf-8"))
    data["gmf_required"] = True
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return True


def verify_gmf(project: Path) -> list[str]:
    root = project.resolve(strict=True)
    gmf = load_gmf(root)
    problems = []
    for gen in gmf.gens:
        checks = [("vpr", gen.vpr_path, gen.vpr_sha256), ("map", gen.map_path, gen.map_sha256),
                  ("refplan", gen.refplan_path, gen.refplan_sha256)]
        if gen.compiled_path and gen.compiled_sha256:
            checks.append(("compiled", gen.compiled_path, gen.compiled_sha256))
        for label, name, expected in checks:
            path = root / name
            if not path.is_file():
                problems.append(f"{gen.gen}: {label} {name} is missing")
            elif _sha(path) != expected:
                problems.append(f"{gen.gen}: {label} {name} changed after freeze")
        side = _json(root / gen.map_path) if (root / gen.map_path).is_file() else {}
        packet_sha = side.get("direction_packet_sha256")
        if packet_sha:       # DES-61: the sidecar is frozen by map_sha256, so the packet it names must still be the same bytes
            packet = root / "04_board/direction/direction-packet-v1.json"
            if not packet.is_file():
                problems.append(f"{gen.gen}: direction packet named by the sidecar is missing")
            elif _sha(packet) != packet_sha:
                problems.append(f"{gen.gen}: direction packet changed after freeze")
        ledger_doc = _json(root / "ledger.json")
        artifacts = ledger_doc.get("artifacts") or {}
        for asset_id, expected_sha in gen.reference_assets:
            versions = artifacts.get(asset_id) or []
            if versions and versions[-1].get("path"):
                apath = root / versions[-1]["path"]
                if not apath.is_file():
                    problems.append(f"{gen.gen}: reference asset {asset_id} ({versions[-1]['path']}) is missing")
                elif _sha(apath) != expected_sha:
                    problems.append(f"{gen.gen}: reference asset {asset_id} changed after freeze")
    return problems


def stamp_credit_report(project: Path) -> str:
    root = project.resolve(strict=True)
    digest = gmf_sha256(root)
    if digest is None:
        raise GmfError(f"{GMF_NAME} is missing; freeze first")
    report = root / CREDIT_NAME
    if not report.is_file():
        raise GmfError(f"no credit report ({CREDIT_NAME}); run credit_estimate.py report first")
    data = _json(report)
    if data.get("gate", "AP-VID") != "AP-VID":
        raise GmfError(f"{CREDIT_NAME} has gate={data.get('gate')}, expected AP-VID")
    data["gmf_sha256"] = digest
    report.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return digest


def _ordered_gens(root: Path, gmf: Gmf, board: dict[str, dict]) -> list[GmfGen]:
    """Packet GENs keep their frozen order; PV-<cut> GENs are merged by board time. Without any PV GEN the
    order is untouched, so existing batches compile byte-identically."""
    if not any(g.gen.startswith(gen_sidecar.GEN_PREFIX) for g in gmf.gens):
        return list(gmf.gens)

    def start(gen: GmfGen) -> float:
        side = _json(_local(root, gen.map_path))
        first = side["shots"][0]
        return float(board[first.get("split_from") or first["cut"]]["t_start"])

    return sorted(gmf.gens, key=start)


def compile_state(project: Path) -> State:
    root = project.resolve(strict=True)
    gmf = load_gmf(root)
    ledger = root / "ledger.json"
    coverage_file = _local(root, COVERAGE_NAME)
    envelope = CoverageEnvelope.model_validate_json(coverage_file.read_bytes())
    board = {row["cut"]: row for row in _board(root, {"index": "04_board/index.csv"})}
    clips: list[Clip] = []
    firsts: dict[str, str] = {}   # GEN id -> its first base cut
    lasts: dict[str, str] = {}
    side_by_gen: dict[str, dict] = {}
    for gen in _ordered_gens(root, gmf, board):
        side = _json(_local(root, gen.map_path))
        side_by_gen[gen.gen] = side
        refplan = _json(_local(root, gen.refplan_path))
        shots = [s.get("split_from") or s["cut"] for s in side["shots"]]
        cuts = tuple(dict.fromkeys(shots))
        firsts[gen.gen], lasts[gen.gen] = shots[0], shots[-1]
        dialogue = {d for s in side["shots"] for seg in s.get("segments", []) for d in seg.get("dialogue", [])}
        requirements = tuple(
            r.id for r in envelope.requirements
            if r.shot in cuts and (not r.id.startswith("speech:") or r.id.rsplit(":", 1)[-1] in dialogue))
        assets = tuple(resolve_legacy(ledger, e["asset"]) for e in refplan["elements"] if e["delivery"] == "reference")
        in_assets = {(p.id, p.sha256) for p in assets}
        closure = {(u.pin.id, u.pin.sha256): u.pin for u in envelope.asset_uses if u.shot in cuts}
        dependencies = tuple(p for key, p in sorted(closure.items()) if key not in in_assets)
        references = tuple(
            Reference(source_clip=r["ref"], role=r["role"], modality=PREDECESSOR_MODALITY[r["attach"]],
                      imports=tuple(r.get("imports") or ()), excludes=tuple(r.get("excludes") or ()))
            for r in side.get("references", []) if r.get("attach") in PREDECESSOR_MODALITY)
        voices = tuple(
            VoiceRefBinding(character_id=speaker, kind=v["kind"], pin=resolve_legacy(ledger, v["ref"]))
            for speaker, v in (side.get("voice_references") or {}).items())
        for voice in voices:
            declared = side["voice_references"][voice.character_id].get("sha256")
            if declared and declared != voice.pin.sha256:
                raise GmfError(f'{gen.gen}: voice reference {voice.pin.id} bytes differ from the sidecar sha256')
        paths = {s.get("cut_audio_path") for s in side["shots"] if s.get("cut_audio_path")}
        if len(paths) == 1:
            resolved_cut_audio = paths.pop()
        elif "native" in paths:
            resolved_cut_audio = "native"
        else:
            resolved_cut_audio = "separate" if paths else None
        silent = next((s["silent_basis"] for s in side["shots"] if s.get("silent_basis")), None)
        if gen.compiled_path and gen.compiled_sha256:
            prompt = Pin(id=Path(gen.compiled_path).stem, version=str(refplan.get("vpr", "@v1")).rsplit("@v", 1)[-1] or "1",
                         sha256=gen.compiled_sha256, path=gen.compiled_path)
        else:
            prompt = Pin(id=Path(gen.vpr_path).stem, version=str(refplan.get("vpr", "@v1")).rsplit("@v", 1)[-1] or "1",
                         sha256=gen.vpr_sha256, path=gen.vpr_path)
        # Support multi-cut MUS-* cues from source_map.cues_multi if present
        smap_path = root / "production-source-map-v1.json"
        multi_cues = (_json(smap_path).get("deferred_cue_cuts") or {}) if smap_path.is_file() else {}
        matched_cues = tuple(
            c for c in envelope.deferred_post_cues
            if c.shot_id in cuts or bool(set(multi_cues.get(c.id, [])) & set(cuts))
        )
        neg_prompt: str | None = None
        prov_params: dict = {}
        for key, value in (("target_model", gen.target_model), ("host", gen.host), ("prompt_card", gen.prompt_card), ("generation_mode", gen.generation_mode)):
            if value:
                prov_params[key] = value
        if gen.payload_path and (root / gen.payload_path).is_file():
            try:
                p_data = _json(root / gen.payload_path)
                if p_data.get("negative_prompt"):
                    neg_prompt = str(p_data["negative_prompt"])
                if isinstance(p_data.get("provider_params"), dict):
                    prov_params = {**p_data["provider_params"], **prov_params}
            except (OSError, ValueError):
                pass
        if isinstance(side.get("model_binding"), dict):
            prov_params["model_binding"] = side["model_binding"]
        if isinstance(side.get("host_capability"), dict):
            prov_params["host_capability"] = side["host_capability"]
        if side.get("previs_bundle"):
            prov_params = {**prov_params, "generation_mode": "video_edit", "previs_bundle": side["previs_bundle"]}
            if side.get("previs_usage"):
                prov_params["previs_usage"] = side["previs_usage"]
        is_non_silent_native = bool(side.get("non_silent_enforced")) and gen.audio_path == "native"
        clips.append(Clip(
            id=gen.gen, shots=cuts, requirements=requirements, duration_s=gen.duration_s, prompt=prompt,
            assets=assets, dependencies=dependencies, references=references,
            audio_required=True if is_non_silent_native else False,
            audio_path=gen.audio_path,
            hybrid_strategy=side.get("hybrid_strategy"), cut_audio_path=resolved_cut_audio,
            has_speech=bool(dialogue), character_voice_refs=voices, silent_basis=silent,
            post_deferred_cues=matched_cues, negative_prompt=neg_prompt, provider_params=prov_params))
    smap_for_mode = root / "production-source-map-v1.json"
    is_frame_driven_batch = bool(
        smap_for_mode.is_file()
        and str((_json(smap_for_mode) or {}).get("preprod_mode") or "").strip().lower() == "frame_driven"
    )
    joins = []
    for idx_j in range(len(clips) - 1):
        before, after = clips[idx_j], clips[idx_j + 1]
        cut = firsts[after.id]
        if cut == lasts[before.id]:    # a cut split across two GENs continues the same action
            relation, start, exception = "continuous_action", "prev_tail", None
        else:
            row = board.get(cut, {})
            relation, start, exception = row.get("join_relation") or "", row.get("start_source") or "panel", row.get("join_exception") or None
            if not relation:
                if is_frame_driven_batch:
                    relation = "continuous_action" if start == "prev_tail" else "time_elision"
                else:
                    raise GmfError(f"{cut}: join_relation is required on the board row between {before.id} and {after.id}")
        # DES-103 §3.9: auto-bind prev_tail sequential dependency in BOTH standard and frame_driven modes
        # so ready_clips blocks `after` until `before` is QA-accepted and its sharp tail frame is extracted.
        if start == "prev_tail":
            has_pred_ref = any(r.source_clip == before.id for r in after.references)
            if not has_pred_ref:
                pred_ref = Reference(
                    source_clip=before.id,
                    role="prev_tail",
                    modality="image",
                    imports=("identity", "motion", "lighting"),
                    required=True,
                )
                clips[idx_j + 1] = after.model_copy(update={"references": (*after.references, pred_ref)})
                after = clips[idx_j + 1]
        before_side = side_by_gen.get(before.id) or {}
        after_side = side_by_gen.get(after.id) or {}
        raw_end = before_side.get("end_frame_source") or "none"
        end_source = raw_end if raw_end in ("none", "end_panel", "shared_next_panel") else "none"
        joins.append(JoinPlan(id=f"J-{before.id}-{after.id}", before=before.id, after=after.id, relation=relation,
                              reveal_order=(f"shot:{lasts[before.id]}", f"shot:{cut}"),
                              locator=f"04_board/index.csv#cut={cut}", start_source=start, end_source=end_source, exception=exception))
    digest = _sha(coverage_file)
    coverage_pin = Pin(id="production-coverage", version=digest[:12], sha256=digest, path=COVERAGE_NAME)
    batch = Batch(id=gmf.batch_id, scope_revision=gmf.scope_revision, coverage=envelope.requirements,
                  clips=tuple(clips), edit_order=tuple(c.id for c in clips), joins=tuple(joins),
                  genre_context=gmf.genre_context)
    state = State(batch=batch, approved_coverage=envelope.requirements, coverage_source=coverage_pin)
    try:
        validate_state(state)
        verify_scope(state, root)
    except ContractError as error:
        raise GmfError(f"compiled batch is not valid: {error}") from error
    return state


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("freeze", "check", "stamp-credit", "compile-state"):
        sub.add_parser(name).add_argument("--project", type=Path, required=True)
    sub.choices["freeze"].add_argument("--manifest", type=Path, required=True)
    sub.choices["freeze"].add_argument("--force", action="store_true")
    sub.choices["freeze"].add_argument("--model", default=None, help="Target video model ID for DES-47 compilation")
    sub.choices["compile-state"].add_argument("--out", default=STATE_NAME)
    sub.choices["compile-state"].add_argument("--force", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.cmd == "freeze":
            print(json.dumps(freeze_gmf(args.project, args.manifest, force=args.force, target_model=args.model), ensure_ascii=False))
        elif args.cmd == "check":
            problems = verify_gmf(args.project)
            print(json.dumps({"ok": not problems, "problems": problems}, ensure_ascii=False))
            return 1 if problems else 0
        elif args.cmd == "stamp-credit":
            print(json.dumps({"gmf_sha256": stamp_credit_report(args.project),
                              "note": "credit report changed: present it again and re-approve"}, ensure_ascii=False))
        else:
            root = args.project.resolve(strict=True)
            out = (root / args.out).resolve()
            if not out.is_relative_to(root) or (out.exists() and not args.force):
                raise GmfError(f"{args.out}: outside the project or already exists (use --force)")
            state = compile_state(root)
            out.write_text(state.model_dump_json(indent=2) + "\n", encoding="utf-8")
            print(json.dumps({"ok": True, "state": out.name, "clips": [c.id for c in state.batch.clips]}, ensure_ascii=False))
    except (GmfError, ContractError, OSError, ValueError, KeyError) as error:
        print(json.dumps({"ok": False, "error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 1 if isinstance(error, GmfError) and args.cmd == "freeze" else 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
