#!/usr/bin/env python3
"""Model-Aware Prompt Adapter CLI (DES-47): compile VPR IR for a target video model or compare all 8 models."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [
    str(ROOT / "scripts"),
    str(ROOT / "video-preproduction-skills" / "scripts"),
]

import provider_doc_sync as doc_sync  # noqa: E402
from cp2 import model_facts as mf_mod  # noqa: E402
from cp2.paradigm_router import normalize_paradigm, resolve_surface  # noqa: E402
from cp2.prompt_compile import compile_for_model  # noqa: E402


def _read_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def _discover_packets(project: Path, manifest: Path | None = None) -> list[dict[str, Path]]:
    packets: list[dict[str, Path]] = []
    if manifest and manifest.is_file():
        plan = _read_json(manifest) or {}
        for entry in plan.get("packets") or []:
            vpr = project / str(entry["prompt"])
            mp = project / str(entry["map"])
            rp = project / str(entry.get("refplan") or str(entry["map"]).removesuffix(".map.json") + ".refplan.json")
            if vpr.is_file() and mp.is_file():
                packets.append({"vpr": vpr, "map": mp, "refplan": rp})
        return packets

    prompt_dir = project / "06_prompt"
    if not prompt_dir.is_dir():
        return packets
    for vpr in sorted(prompt_dir.rglob("VPR*.md")):
        mp = vpr.with_suffix(".map.json")
        if not mp.is_file():
            continue
        rp = vpr.with_suffix(".refplan.json")
        packets.append({"vpr": vpr, "map": mp, "refplan": rp})
    return packets


def _project_genre_context(project: Path) -> dict[str, Any] | None:
    gpr = _read_json(project / "00_brief" / "GPR.json")
    if not gpr:
        return None
    from genre_crosswalk import resolve_genre_context
    return resolve_genre_context(gpr)


GENERIC_MODEL = "generic"


def resolve_target_model(project: Path, model_id: str | None) -> str:
    """The user's chosen video model: --model, else index-header target_model, else the generic profile."""
    if model_id:
        return model_id
    header = _read_json(Path(project) / "04_board/index-header.json") or {}
    chosen = header.get("target_model") if isinstance(header, dict) else None
    return str(chosen) if isinstance(chosen, str) and chosen.strip() else GENERIC_MODEL


def compile_project_for_model(
    project: Path,
    model_id: str,
    *,
    manifest: Path | None = None,
    out_dir: Path | None = None,
    host: str | None = None,
    strict: bool = False,
) -> tuple[int, dict[str, Any]]:
    project = project.resolve()
    genre_ctx = _project_genre_context(project)
    header = _read_json(project / "04_board/index-header.json") or {}
    check = doc_sync.build_check_report(model_id, project=project)
    if strict and check["fetch_required"]:
        return 3, {"ok": False, "error": "doc_sync_required", **check}

    _, profile = doc_sync.resolve_provider(model_id)
    fpath = Path(check["facts_path"]) if check.get("facts_path") else None
    facts = mf_mod.load(fpath) if (fpath is not None and fpath.is_file()) else None
    surface = resolve_surface(model_id, host=host, model_profile=profile, model_facts=facts, header=header, repo_root=ROOT)

    packets = _discover_packets(project, manifest)
    if not packets:
        return 2, {"ok": False, "error": "no_vpr_packets_found", "project": str(project)}

    compiled_entries: list[dict[str, Any]] = []
    all_ok = True
    for pkt in packets:
        vpr_path = pkt["vpr"]
        side = _read_json(pkt["map"]) or {}
        if host and host != "auto":
            side = {**side, "target_host": surface["host"], "binding_syntax": surface["binding_syntax"]}
        else:
            side.setdefault("target_host", surface["host"])
            side.setdefault("binding_syntax", surface["binding_syntax"])
        refplan = _read_json(pkt["refplan"]) if pkt["refplan"].is_file() else None
        res = compile_for_model(
            vpr_path.read_text(encoding="utf-8"),
            side,
            model_profile=profile,
            refplan=refplan,
            model_facts=facts,
            target_model=model_id,
            genre_context=genre_ctx,
        )
        # DES-102: automatic acting density & model-fit QA (AD01-AD08)
        from cp2 import acting_density_lint as _adl  # noqa: PLC0415
        from cp2 import cinematic_acting as _ca  # noqa: PLC0415
        ad_findings = _adl.lint_compiled_prompt(
            res,
            side,
            target_model=model_id,
            model_profile=profile,
            host=surface["host"],
        )
        if _ca.has_acting_controls(side):
            for _af in ad_findings:
                msg = f"{_af['code']}: {_af['message']}"
                if _af["severity"] == "error":
                    res["compatibility"]["ok"] = False
                    res["compatibility"].setdefault("errors", []).append(msg)
                else:
                    res["compatibility"].setdefault("warnings", []).append(msg)
        if not res["compatibility"]["ok"]:
            all_ok = False

        dest_dir = out_dir or vpr_path.parent
        dest_dir.mkdir(parents=True, exist_ok=True)
        safe_model = model_id.replace("/", "_")
        txt_path = dest_dir / f"{vpr_path.stem}.{safe_model}.compiled.txt"
        pay_path = dest_dir / f"{vpr_path.stem}.{safe_model}.payload.json"
        txt_path.write_text(res["compiled_prompt"], encoding="utf-8")
        pay_path.write_text(json.dumps({
            "target_model": res["target_model"],
            "provider": res["provider"],
            "host": surface["host"],
            "dialect": res["dialect"],
            "generation_mode": res.get("generation_mode"),
            "paradigm_style": res.get("paradigm_style"),
            "prompt": res["compiled_prompt"],
            "negative_prompt": res["negative_prompt"],
            "negative_rewrite_notes": res["negative_rewrite_notes"],
            "provider_params": res["provider_params"],
            "compatibility": res["compatibility"],
            "acting_density_findings": ad_findings,
        }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        compiled_entries.append({
            "gen": side.get("gen") or vpr_path.stem,
            "target_model": res["target_model"],
            "host": surface["host"],
            "generation_mode": res.get("generation_mode"),
            "paradigm_style": res.get("paradigm_style"),
            "vpr": vpr_path.relative_to(project).as_posix(),
            "compiled_txt": txt_path.relative_to(project).as_posix() if txt_path.is_relative_to(project) else str(txt_path),
            "compiled_sha256": hashlib.sha256(txt_path.read_bytes()).hexdigest(),
            "payload_json": pay_path.relative_to(project).as_posix() if pay_path.is_relative_to(project) else str(pay_path),
            "payload_sha256": hashlib.sha256(pay_path.read_bytes()).hexdigest(),
            "compatibility": res["compatibility"],
            "acting_density_findings": ad_findings,
            "prompt_limit": res["restructure"]["limit"],
            "compiled_chars": len(res["compiled_prompt"]),
        })

    adapter_manifest = {
        "format": "model-adapter-manifest/1",
        "target_model": model_id,
        "provider": check["provider_id"],
        "host": surface["host"],
        "topology": surface["topology"],
        "dialect": check["dialect"],
        "doc_freshness": {
            "profile_status": check["profile_status"],
            "facts_status": check["facts_status"],
            "fetch_required": check["fetch_required"],
        },
        "ok": all_ok,
        "packets": compiled_entries,
    }
    manifest_out = project / "model-adapter-manifest-v1.json"
    manifest_out.write_text(json.dumps(adapter_manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0, adapter_manifest


def _score_model_for_packets(
    mid: str,
    profile: dict[str, Any],
    packets: list[dict[str, Path]],
    facts: dict[str, Any] | None,
    genre_affinity: list[str] | None = None,
) -> tuple[int, list[str], list[str]]:
    blockers: list[str] = []
    warnings: list[str] = []
    fit_bonus = 0
    for pkt in packets:
        side = _read_json(pkt["map"]) or {}
        refplan = _read_json(pkt["refplan"]) if pkt["refplan"].is_file() else None
        res = compile_for_model(
            pkt["vpr"].read_text(encoding="utf-8"),
            side,
            model_profile=profile,
            refplan=refplan,
            model_facts=facts,
            target_model=mid,
        )
        blockers.extend(res["compatibility"]["blockers"])
        warnings.extend(res["compatibility"]["warnings"])
        if len(side.get("shots") or []) > 1 and profile.get("supports_multishot_timeline") is True:
            fit_bonus += 4
        if side.get("audio_path") == "native" and res["provider"] in ("google_veo", "bytedance_seedance", "kling", "openai_sora"):
            fit_bonus += 4
        pkt_mode = normalize_paradigm(str(side.get("generation_mode") or (refplan or {}).get("mode") or "t2v"))
        prof_modes = {normalize_paradigm(m) for m in (profile.get("supported_modes") or [])}
        if pkt_mode in ("flf2v", "keyframe_multi") and pkt_mode in prof_modes:
            fit_bonus += 5
    if genre_affinity and profile.get("provider") in genre_affinity:
        rank_idx = genre_affinity.index(profile.get("provider"))
        fit_bonus += max(2, 10 - rank_idx * 3)
    deprecated_penalty = 0
    if profile.get("deprecated") is True:
        deprecated_penalty = 50
        warnings.append(f"model {mid} is deprecated ({profile.get('deprecated_reason', 'shut down')})")
    base_score = 90 - deprecated_penalty - 30 * len(set(blockers)) - 7 * len(set(warnings)) + min(10, fit_bonus)
    return max(0, min(100, base_score)), sorted(set(blockers)), sorted(set(warnings))


def compare_models(project: Path, models: list[str] | None = None, genre_affinity: list[str] | None = None) -> dict[str, Any]:
    project = project.resolve()
    if genre_affinity is None:
        gctx = _project_genre_context(project)
        if gctx and isinstance(gctx.get("model_affinity"), list):
            genre_affinity = [str(m) for m in gctx["model_affinity"]]
    reg = doc_sync.load_registry()
    packets = _discover_packets(project)
    candidates = models or [(p.get("models") or [p["id"]])[0] for p in (reg.get("providers") or []) if p.get("id") != GENERIC_MODEL]

    ranked: list[dict[str, Any]] = []
    for mid in candidates:
        check = doc_sync.build_check_report(mid, project=project)
        _, profile = doc_sync.resolve_provider(mid, reg)
        fpath = Path(check["facts_path"]) if check.get("facts_path") else None
        facts = mf_mod.load(fpath) if (fpath is not None and fpath.is_file()) else None
        score, uniq_blockers, uniq_warnings = _score_model_for_packets(mid, profile, packets, facts, genre_affinity=genre_affinity)
        ranked.append({
            "model": mid,
            "provider_id": check["provider_id"],
            "dialect": check["dialect"],
            "score": score,
            "blockers": uniq_blockers,
            "warnings": uniq_warnings,
            "profile_status": check["profile_status"],
            "facts_status": check["facts_status"],
            "official_docs_url": check["urls_to_fetch"]["official_docs_url"],
        })
    ranked.sort(key=lambda r: (-r["score"], r["model"]))
    return {"project": str(project), "packet_count": len(packets), "models": ranked}


def route_project_models(project: Path, models: list[str] | None = None, genre_affinity: list[str] | None = None) -> dict[str, Any]:
    """Recommend best-fit (target_model, generation_mode) per GEN packet."""
    project = project.resolve()
    if genre_affinity is None:
        gctx = _project_genre_context(project)
        if gctx and isinstance(gctx.get("model_affinity"), list):
            genre_affinity = [str(m) for m in gctx["model_affinity"]]
    reg = doc_sync.load_registry()
    packets = _discover_packets(project)
    candidates = models or [(p.get("models") or [p["id"]])[0] for p in (reg.get("providers") or []) if p.get("id") != GENERIC_MODEL]
    routes: list[dict[str, Any]] = []
    for pkt in packets:
        side = _read_json(pkt["map"]) or {}
        refplan = _read_json(pkt["refplan"]) if pkt["refplan"].is_file() else None
        mode = str(side.get("generation_mode") or (refplan or {}).get("mode") or "t2v").lower()
        best: dict[str, Any] | None = None
        for mid in candidates:
            _, profile = doc_sync.resolve_provider(mid, reg)
            score, blockers, warnings = _score_model_for_packets(mid, profile, [pkt], None, genre_affinity=genre_affinity)
            cand = {"model": mid, "provider": profile.get("provider"), "score": score, "blockers": blockers, "warnings": warnings}
            if best is None or (cand["score"], -len(cand["blockers"])) > (best["score"], -len(best["blockers"])):
                best = cand
        routes.append({
            "gen": side.get("gen") or pkt["vpr"].stem,
            "generation_mode": mode,
            "recommended_model": best["model"] if best else None,
            "provider": best["provider"] if best else None,
            "score": best["score"] if best else 0,
        })
    return {"project": str(project), "routes": routes}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_comp = sub.add_parser("compile", help="Compile VPR IR packets for a target video model")
    p_comp.add_argument("--project", type=Path, required=True)
    p_comp.add_argument("--model", default=None,
                        help="Target video model; defaults to index-header target_model, else the generic profile")
    p_comp.add_argument("--manifest", type=Path, default=None)
    p_comp.add_argument("--out-dir", type=Path, default=None)
    p_comp.add_argument("--host", default="auto", help="Execution host recipe (auto|dreamina_canvas|newtake_canvas|...)")
    p_comp.add_argument("--strict", action="store_true")
    p_comp.add_argument("--json", action="store_true", dest="as_json")

    p_cmp = sub.add_parser("compare", help="Compare registered models against project VPR packets")
    p_cmp.add_argument("--project", type=Path, required=True)
    p_cmp.add_argument("--models", default=None, help="Comma-separated model IDs")
    p_cmp.add_argument("--host", default="auto")
    p_cmp.add_argument("--json", action="store_true", dest="as_json")

    p_route = sub.add_parser("route", help="Recommend optimal model + generation_mode per GEN packet")
    p_route.add_argument("--project", type=Path, required=True)
    p_route.add_argument("--models", default=None, help="Comma-separated model IDs")
    p_route.add_argument("--host", default="auto")
    p_route.add_argument("--json", action="store_true", dest="as_json")

    args = ap.parse_args(argv)
    if args.cmd == "compile":
        args.model = resolve_target_model(args.project, args.model)
        try:
            code, payload = compile_project_for_model(
                args.project, args.model, manifest=args.manifest, out_dir=args.out_dir, host=args.host, strict=args.strict
            )
        except KeyError as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            return 2
        print(json.dumps(payload, ensure_ascii=False, indent=2) if args.as_json else f"compiled {len(payload.get('packets', []))} packets for {args.model}")
        return code

    if args.cmd == "compare":
        try:
            m_list = [m.strip() for m in args.models.split(",") if m.strip()] if args.models else None
            payload = compare_models(args.project, models=m_list)
        except KeyError as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            return 2
        print(json.dumps(payload, ensure_ascii=False, indent=2) if args.as_json else f"compared {len(payload['models'])} models")
        return 0

    if args.cmd == "route":
        try:
            m_list = [m.strip() for m in args.models.split(",") if m.strip()] if args.models else None
            payload = route_project_models(args.project, models=m_list)
        except KeyError as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            return 2
        print(json.dumps(payload, ensure_ascii=False, indent=2) if args.as_json else f"routed {len(payload['routes'])} GENs")
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
