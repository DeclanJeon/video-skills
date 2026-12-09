#!/usr/bin/env python3
"""Provider Doc Sync CLI (DES-47): inspect TTL freshness, list doc URLs, and record verified model-facts."""
from __future__ import annotations

import argparse
import datetime
import json
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
REGISTRY_PATH = ROOT / "references" / "provider-doc-registry.yaml"

sys.path.insert(0, str(ROOT / "video-preproduction-skills" / "scripts"))
from cp2 import model_facts as mf_mod  # noqa: E402


def load_registry() -> dict[str, Any]:
    return yaml.safe_load(REGISTRY_PATH.read_text(encoding="utf-8")) or {}


def resolve_provider(model_or_provider: str, registry: dict[str, Any] | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    reg = registry or load_registry()
    needle = model_or_provider.strip().lower()
    for prov in reg.get("providers") or []:
        pid = str(prov.get("id") or "").lower()
        models = [str(m).lower() for m in (prov.get("models") or [])]
        if needle == pid or needle in models:
            prof_path = ROOT / str(prov["prompt_profile"])
            profile = yaml.safe_load(prof_path.read_text(encoding="utf-8")) or {}
            return prov, profile
    raise KeyError(f"unknown model or provider: {model_or_provider!r}")


def _facts_path(project: Path | None, model_id: str, prov_id: str) -> Path | None:
    if project is None:
        return None
    for cand in (f"{model_id}.json", f"{prov_id}.json"):
        p = project / "model-facts" / cand
        if p.is_file():
            return p
    return project / "model-facts" / f"{model_id}.json"


def _freshness_for(
    prov: dict[str, Any],
    profile: dict[str, Any],
    facts_file: Path | None,
    today: datetime.date,
) -> dict[str, Any]:
    ttl = int(profile.get("ttl_days") or prov.get("ttl_days") or 14)
    verified_at = profile.get("verified_at")
    prof_status = "unverified"
    if isinstance(verified_at, str) and profile.get("source_url"):
        try:
            age = (today - datetime.date.fromisoformat(verified_at)).days
            prof_status = "expired" if (age < 0 or age > ttl) else "fresh"
        except ValueError:
            prof_status = "unverified"

    facts_status = "missing"
    facts_reasons: list[str] = []
    if facts_file is not None and facts_file.is_file():
        facts_data = mf_mod.load(facts_file)
        ok_gate, reasons = mf_mod.submission_gate(facts_data, today=today)
        facts_status = "fresh" if ok_gate else "unverified_or_expired"
        facts_reasons = reasons

    fetch_required = (prof_status != "fresh") or (facts_file is not None and facts_status != "fresh")
    return {
        "profile_status": prof_status,
        "facts_status": facts_status,
        "facts_reasons": facts_reasons,
        "fetch_required": fetch_required,
        "verified_at": verified_at,
        "ttl_days": ttl,
    }


def build_check_report(
    model_id: str,
    *,
    project: Path | None = None,
    today: datetime.date | None = None,
) -> dict[str, Any]:
    now = today or datetime.date.today()
    reg = load_registry()
    prov, profile = resolve_provider(model_id, reg)
    fpath = _facts_path(project, model_id, str(prov["id"]))
    fresh = _freshness_for(prov, profile, fpath, now)
    aggs = reg.get("aggregators") or {}
    urls = {
        "official_docs_url": prov.get("official_docs_url"),
        "prompt_guide_url": prov.get("prompt_guide_url"),
        "fal_ai": f"{aggs.get('fal_ai', {}).get('url', 'https://fal.ai/models')} ({prov.get('aggregator_slug')})",
        "replicate": aggs.get("replicate", {}).get("url"),
        "artificial_analysis_t2v": aggs.get("artificial_analysis", {}).get("url"),
        "artificial_analysis_i2v": aggs.get("artificial_analysis", {}).get("i2v_url"),
    }
    return {
        "model": model_id,
        "provider_id": prov["id"],
        "vendor": prov.get("vendor"),
        "dialect": prov.get("dialect"),
        "prompt_profile": prov.get("prompt_profile"),
        "facts_path": str(fpath) if fpath is not None else None,
        **fresh,
        "urls_to_fetch": urls,
        "extraction_checklist": prov.get("extraction_fields") or [],
    }


def init_facts_file(model_id: str, project: Path, *, force: bool = False) -> Path:
    reg = load_registry()
    prov, _ = resolve_provider(model_id, reg)
    out = project / "model-facts" / f"{model_id}.json"
    if out.exists() and not force:
        raise FileExistsError(f"{out} already exists (pass --force to overwrite)")
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "model": model_id,
        "provider": prov["id"],
        "endpoint": prov.get("aggregator_slug") or "",
        "ttl_days": int(prov.get("ttl_days") or reg.get("default_ttl_days") or 14),
        "source_urls": [prov.get("official_docs_url"), prov.get("prompt_guide_url")],
        "facts": {
            "max_duration_s": {"value": None, "status": "unverified"},
            "aspects": {"value": [], "status": "unverified"},
            "native_audio": {"value": "UNVERIFIED", "status": "unverified"},
            "native_sfx": {"value": False, "status": "unverified"},
            "dialogue_languages": {"value": [], "status": "unverified"},
            "voice_reference": {"value": {"supported": False, "formats": [], "max_per_request": 0, "min_s": None, "max_s": None}, "status": "unverified"},
            "speech_video_reference": {"value": {"supported": False, "formats": [], "max_per_request": 0, "min_s": None, "max_s": None}, "status": "unverified"},
            "max_dialogue_s": {"value": None, "status": "unverified"},
            "reference_images_max": {"value": None, "status": "unverified"},
            "mode_reference_caps": {
                "value": {
                    "i2v": {"images": 0, "videos": 0, "audio": 0, "entities": False},
                    "r2v": {"images": 0, "videos": 0, "audio": 0, "entities": False},
                    "video_edit": {"images": 0, "videos": 0, "audio": 0},
                    "video_extend": {"images": 0, "videos": 0, "audio": 0},
                },
                "status": "unverified",
            },
            "prompt_chars_max": {"value": None, "status": "unverified"},
            "external_face_ref_allowed": {"value": None, "status": "unverified"},
            "combat_weapon_policy": {"value": None, "status": "unverified"},
            "duration_quanta": {"value": None, "status": "unverified"},
            "pricing": {"value": None, "status": "unverified"},
        },
    }
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out


def record_sync(
    model_id: str,
    project: Path,
    *,
    facts_data: dict[str, Any],
    source_url: str,
    verified_at: str | None = None,
) -> Path:
    reg = load_registry()
    prov, _ = resolve_provider(model_id, reg)
    out = project / "model-facts" / f"{model_id}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    vdate = verified_at or datetime.date.today().isoformat()
    base = json.loads(out.read_text(encoding="utf-8")) if out.is_file() else {
        "model": model_id,
        "provider": prov["id"],
        "endpoint": prov.get("aggregator_slug") or "",
        "ttl_days": int(prov.get("ttl_days") or reg.get("default_ttl_days") or 14),
        "facts": {},
    }
    raw_facts = facts_data.get("facts") if isinstance(facts_data.get("facts"), dict) else facts_data
    for k, v in raw_facts.items():
        if isinstance(v, dict) and "value" in v:
            entry = dict(v)
            entry.setdefault("source", f"doc:{source_url}")
            entry.setdefault("verified_at", vdate)
            entry.setdefault("status", "verified")
            base["facts"][k] = entry
        else:
            base["facts"][k] = {
                "value": v,
                "source": f"doc:{source_url}",
                "verified_at": vdate,
                "status": "verified",
            }
    out.write_text(json.dumps(base, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_list = sub.add_parser("list", help="List registered providers, aggregators, and freshness")
    p_list.add_argument("--project", type=Path, default=None)
    p_list.add_argument("--json", action="store_true", dest="as_json")

    p_check = sub.add_parser("check", help="Check doc/model-facts freshness for a model")
    p_check.add_argument("--model", required=True)
    p_check.add_argument("--project", type=Path, default=None)
    p_check.add_argument("--strict", action="store_true")
    p_check.add_argument("--json", action="store_true", dest="as_json")

    p_init = sub.add_parser("init-facts", help="Write unverified RR-6 model-facts template")
    p_init.add_argument("--model", required=True)
    p_init.add_argument("--project", type=Path, required=True)
    p_init.add_argument("--force", action="store_true")
    p_init.add_argument("--json", action="store_true", dest="as_json")

    p_rec = sub.add_parser("record-sync", help="Stamp verified facts synced from official docs")
    p_rec.add_argument("--model", required=True)
    p_rec.add_argument("--project", type=Path, required=True)
    p_rec.add_argument("--facts-json", type=Path, required=True)
    p_rec.add_argument("--source-url", required=True)
    p_rec.add_argument("--verified-at", default=None)
    p_rec.add_argument("--json", action="store_true", dest="as_json")

    args = ap.parse_args(argv)
    now = datetime.date.today()

    if args.cmd == "list":
        reg = load_registry()
        items = []
        for prov in reg.get("providers") or []:
            prof = yaml.safe_load((ROOT / str(prov["prompt_profile"])).read_text(encoding="utf-8")) or {}
            rep_model = (prov.get("models") or [prov["id"]])[0]
            fpath = _facts_path(args.project, rep_model, str(prov["id"]))
            fresh = _freshness_for(prov, prof, fpath, now)
            items.append({
                "id": prov["id"],
                "vendor": prov.get("vendor"),
                "models": prov.get("models") or [],
                "dialect": prov.get("dialect"),
                "official_docs_url": prov.get("official_docs_url"),
                **fresh,
            })
        payload = {"aggregators": reg.get("aggregators") or {}, "providers": items}
        print(json.dumps(payload, ensure_ascii=False, indent=2) if args.as_json else f"{len(items)} providers registered")
        return 0

    if args.cmd == "check":
        try:
            rep = build_check_report(args.model, project=args.project, today=now)
        except KeyError as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            return 2
        print(json.dumps(rep, ensure_ascii=False, indent=2) if args.as_json else f"{rep['model']}: profile={rep['profile_status']} facts={rep['facts_status']} fetch_required={rep['fetch_required']}")
        if args.strict and rep["fetch_required"]:
            return 3
        return 0

    if args.cmd == "init-facts":
        try:
            out = init_facts_file(args.model, args.project, force=args.force)
        except (KeyError, FileExistsError) as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            return 2
        payload = {"ok": True, "path": str(out), "status": "unverified"}
        print(json.dumps(payload, ensure_ascii=False, indent=2) if args.as_json else str(out))
        return 0

    if args.cmd == "record-sync":
        try:
            fdata = json.loads(args.facts_json.read_text(encoding="utf-8"))
            out = record_sync(args.model, args.project, facts_data=fdata, source_url=args.source_url, verified_at=args.verified_at)
        except (OSError, ValueError, KeyError) as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            return 2
        payload = {"ok": True, "path": str(out), "status": "verified"}
        print(json.dumps(payload, ensure_ascii=False, indent=2) if args.as_json else str(out))
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
