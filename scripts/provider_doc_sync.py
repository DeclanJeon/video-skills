#!/usr/bin/env python3
"""Provider Doc Sync CLI (DES-47): inspect TTL freshness, list doc URLs, and record verified model-facts."""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Any, Callable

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
    header_path = project / "04_board" / "index-header.json"
    if header_path.is_file():
        try:
            header = json.loads(header_path.read_text(encoding="utf-8"))
            ref = header.get("model_facts_ref") if isinstance(header, dict) else None
            if isinstance(ref, str) and ref.strip():
                ref_file = project / ref
                if ref_file.is_file():
                    return ref_file
        except (OSError, json.JSONDecodeError):
            pass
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
    ver_status = profile.get("verification_status")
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
        "verification_status": ver_status or ("verified" if prof_status == "fresh" else "unverified"),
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
    # Prompt length limit: researched spec (model facts) first, then the profile. An unverified limit
    # means the docs must be read before the compiler can trust its compression target.
    from cp2.prompt_compile import resolve_prompt_limit  # local import: prompt_compile imports model_facts
    facts_data = mf_mod.load(fpath) if (fpath is not None and fpath.is_file()) else None
    prompt_limit = resolve_prompt_limit(profile, facts_data, now, target_model=model_id)
    checklist = list(prov.get("extraction_fields") or [])
    if prompt_limit["status"] == "estimate":
        fresh["fetch_required"] = True
        if "prompt_chars_max" not in checklist:
            checklist.append("prompt_chars_max")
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
        "extraction_checklist": checklist,
        "prompt_limit": prompt_limit,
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
            "voice_reference": {"value": {"supported": False, "custom_audio_clone": False, "formats": [], "max_per_request": 0, "min_s": None, "max_s": None}, "status": "unverified"},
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
            "prompt_tokens_max": {"value": None, "status": "unverified"},
            "external_face_ref_allowed": {"value": None, "status": "unverified"},
            "combat_weapon_policy": {"value": None, "status": "unverified"},
            "duration_quanta": {"value": None, "status": "unverified"},
            "pricing": {"value": None, "status": "unverified"},
        },
    }
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out


def _validate_fact_entry(key: str, val: Any) -> None:
    if key == "max_duration_s" and val is not None and not isinstance(val, (int, float)):
        raise ValueError(f"max_duration_s must be numeric, got {type(val).__name__}")
    if key == "aspects" and val is not None and not isinstance(val, list):
        raise ValueError(f"aspects must be list[str], got {type(val).__name__}")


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
            _validate_fact_entry(k, v.get("value"))
            entry = dict(v)
            entry.setdefault("source", f"doc:{source_url}")
            entry.setdefault("verified_at", vdate)
            entry.setdefault("status", "verified")
            base["facts"][k] = entry
        else:
            _validate_fact_entry(k, v)
            base["facts"][k] = {
                "value": v,
                "source": f"doc:{source_url}",
                "verified_at": vdate,
                "status": "verified",
            }
    out.write_text(json.dumps(base, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out


def probe_local_models(
    *,
    project: Path | None = None,
    runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
) -> dict[str, Any]:
    """Probe locally installed gflow / dreamina CLIs for live model inventory."""
    tools: dict[str, Any] = {}
    for tool_name, cmd in (("gflow", ["gflow", "models", "--json"]), ("dreamina", ["dreamina-canvas", "--version"])):
        try:
            proc = runner(cmd, capture_output=True, text=True, timeout=10, check=False)
            if proc.returncode == 0:
                parsed: Any = None
                try:
                    parsed = json.loads(proc.stdout)
                except json.JSONDecodeError:
                    parsed = proc.stdout.strip()
                tools[tool_name] = {"available": True, "output": parsed}
            else:
                tools[tool_name] = {"available": False, "returncode": proc.returncode}
        except (OSError, subprocess.SubprocessError) as exc:
            tools[tool_name] = {"available": False, "error": str(exc)}
    return {"probed_at": datetime.date.today().isoformat(), "tools": tools}


def fetch_registry_doc(
    model_id: str,
    *,
    fetcher: Callable[[str], bytes] | None = None,
    timeout: float = 10.0,
) -> dict[str, Any]:
    """Fetch official provider docs / aggregator page and return content sha256 + byte size."""
    _, profile = resolve_provider(model_id)
    url = str(profile.get("source_url") or "")
    if not url:
        raise ValueError(f"no source_url configured for {model_id}")
    if fetcher is None:
        def _default_fetch(target_url: str) -> bytes:
            req = urllib.request.Request(target_url, headers={"User-Agent": "video-skills-doc-sync/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
                return resp.read()
        fetcher = _default_fetch
    raw = fetcher(url)
    return {
        "model": model_id,
        "source_url": url,
        "fetched_at": datetime.date.today().isoformat(),
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
    }


def refresh_profile(
    model_id: str,
    *,
    source_url: str | None = None,
    verified_at: str | None = None,
) -> Path:
    """Update a prompt-profile YAML's verified_at, source_url, and verification_status='verified'."""
    reg = load_registry()
    prov, profile = resolve_provider(model_id, reg)
    prof_path = ROOT / str(prov["prompt_profile"])
    if source_url:
        profile["source_url"] = source_url
    profile["verified_at"] = verified_at or datetime.date.today().isoformat()
    profile["verification_status"] = "verified"
    prof_path.write_text(yaml.safe_dump(profile, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return prof_path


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
    p_check.add_argument("--today", default=None, help="Override the freshness clock (YYYY-MM-DD) for deterministic audits/tests")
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

    p_probe = sub.add_parser("probe-local", help="Probe local gflow/dreamina CLIs for live model capabilities")
    p_probe.add_argument("--project", type=Path, default=None)
    p_probe.add_argument("--json", action="store_true", dest="as_json")

    p_fetch = sub.add_parser("fetch-registry", help="Fetch official provider docs URL and compute sha256")
    p_fetch.add_argument("--model", required=True)
    p_fetch.add_argument("--json", action="store_true", dest="as_json")

    p_ref = sub.add_parser("refresh-profile", help="Refresh verified_at and verification_status on prompt profile YAML")
    p_ref.add_argument("--model", required=True)
    p_ref.add_argument("--source-url", default=None)
    p_ref.add_argument("--verified-at", default=None)
    p_ref.add_argument("--json", action="store_true", dest="as_json")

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
        if args.today:
            try:
                now = datetime.date.fromisoformat(args.today)
            except ValueError:
                print(json.dumps({"error": f"invalid --today {args.today!r}; use YYYY-MM-DD"}), file=sys.stderr)
                return 2
        try:
            rep = build_check_report(args.model, project=args.project, today=now)
        except KeyError as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            return 2
        print(json.dumps(rep, ensure_ascii=False, indent=2) if args.as_json else f"{rep['model']}: profile={rep['profile_status']} facts={rep['facts_status']} prompt_limit={rep['prompt_limit']['chars']}({rep['prompt_limit']['status']}) fetch_required={rep['fetch_required']}")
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

    if args.cmd == "probe-local":
        payload = probe_local_models(project=args.project)
        print(json.dumps(payload, ensure_ascii=False, indent=2) if args.as_json else f"probed {len(payload['tools'])} tools")
        return 0

    if args.cmd == "fetch-registry":
        try:
            payload = fetch_registry_doc(args.model)
        except Exception as exc:  # noqa: BLE001
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            return 2
        print(json.dumps(payload, ensure_ascii=False, indent=2) if args.as_json else f"fetched {payload['bytes']} bytes")
        return 0

    if args.cmd == "refresh-profile":
        try:
            out = refresh_profile(args.model, source_url=args.source_url, verified_at=args.verified_at)
        except KeyError as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            return 2
        payload = {"ok": True, "path": str(out), "verification_status": "verified"}
        print(json.dumps(payload, ensure_ascii=False, indent=2) if args.as_json else str(out))
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
