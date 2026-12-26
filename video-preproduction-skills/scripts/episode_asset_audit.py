#!/usr/bin/env python3
"""DES-104 W3: Per-Episode Complete Asset Extraction, Season Inheritance & Audit Gate (`EA01`-`EA05`).

Ensures zero missing assets in every episode (standalone or serialized `s<N>/epNN`):
  1. `scan`      — Extracts all speakers, scene locations, explicit/key props, and episode-triggered
                   `CHR` `state_variants` (e.g. disguise vs true face) from `01_story/SCR*.md` + `CHR-*.md`.
  2. `reconcile` — Separates assets inherited from `00_season_bible/` vs episode-new assets in `02_bible/`
                   and computes the exact `missing_to_create` queue.
  3. `audit`     — Verifies 100% coverage (`EA01`–`EA05`): bible doc, inventory entry, reference PNG
                   (>=256px), season SHA consistency, variant ref image, and visual QA evidence.

Lint codes:
  EA01  error    entity mentioned/speaking in SCR.md missing from bible-inventory.json or 02_bible/
  EA02  error    registered CHR/LOC/PRP asset has no reference image in 02_bible/refs/ (or season refs)
  EA03  warning  CHR state_variant triggered in this episode has no dedicated ref_image
  EA04  warning  inherited 00_season_bible asset SHA differs from epNN copy (season drift)
  EA05  warning  asset reference image exists but lacks recorded visual QA pass (face_gate / consistency)

Usage:
  python3 video-preproduction-skills/scripts/episode_asset_audit.py audit --project <ROOT> [--episode EP01] [--json]
  python3 video-preproduction-skills/scripts/episode_asset_audit.py reconcile --project <ROOT> [--episode EP01] [--write] [--json]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
from pathlib import Path
from typing import Any

_SCENE_HEAD_RE = re.compile(r"^##+\s*(S\d{2,})\b(.*)$", re.M)
_SPEAKER_META_RE = re.compile(r"^\s*meta\s*:\s*([^|\n]+)", re.M)
_PROP_TAG_RE = re.compile(r"\b(PRP-\d{2,})\b")
_LOC_TAG_RE = re.compile(r"\b((?:LOC|SET|ENV)-\d{2,})\b")
_CHR_TAG_RE = re.compile(r"\b(CHR-\d{2,})\b")
_PROP_LINE_RE = re.compile(r"(?:소품|props?)\s*:\s*([^\n]+)", re.I)
_JSON_FENCE_RE = re.compile(r"```json\s*\n(.*?)```", re.S | re.I)
_PERSONA_SEC_RE = re.compile(
    r"^##[ \t]+persona-architecture[ \t]*\r?\n(.*?)(?=^#{1,2}[ \t]|\Z)",
    re.M | re.S | re.I,
)
MIN_REF_SIDE = 256


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _probe_size(path: Path) -> tuple[int, int] | None:
    try:
        from PIL import Image  # noqa: PLC0415

        with Image.open(path) as img:
            return int(img.width), int(img.height)
    except ImportError:
        pass
    except OSError:
        return None
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if len(data) >= 24 and data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR":
        w, h = struct.unpack(">II", data[16:24])
        return int(w), int(h)
    return None


def _season_bible_dir(project: Path) -> Path | None:
    for cand in (project.parent / "00_season_bible", project / "00_season_bible"):
        if cand.is_dir():
            return cand
    return None


def _find_scr(project: Path) -> Path | None:
    for sub in ("01_story", "01_script"):
        d = project / sub
        if d.is_dir():
            cands = sorted(d.glob("SCR*.md"))
            if cands:
                return cands[0]
    return None


def _detect_episode_code(project: Path, explicit: str | None = None) -> str:
    if explicit:
        m = re.search(r"(\d+)", explicit)
        return f"EP{int(m.group(1)):02d}" if m else explicit.upper()
    m = re.search(r"(?:ep|episode)[_-]?(\d+)", project.name, re.I)
    return f"EP{int(m.group(1)):02d}" if m else "EP01"


def _load_inventory(project: Path) -> list[dict[str, Any]]:
    for cand in (project / "02_bible/bible-inventory.json", project / "bible-inventory.json"):
        if cand.is_file():
            try:
                data = json.loads(cand.read_text(encoding="utf-8"))
                if isinstance(data, dict) and isinstance(data.get("entries"), list):
                    return [e for e in data["entries"] if isinstance(e, dict)]
            except (OSError, json.JSONDecodeError):
                return []
    return []


def _find_ref_image(project: Path, season_dir: Path | None, asset_id: str) -> Path | None:
    search_dirs = [project / "02_bible" / "refs", project / "02_assets" / "refs", project / "05_sheet" / "REF"]
    if season_dir:
        search_dirs.extend([season_dir / "refs", season_dir / "05_sheet" / "REF"])
    exts = {".png", ".jpg", ".jpeg", ".webp"}
    for d in search_dirs:
        if not d.is_dir():
            continue
        for ext in exts:
            cand = d / f"{asset_id}{ext}"
            if cand.is_file():
                return cand
        for pat in (f"REF-{asset_id}[-.]*", f"{asset_id}-*"):
            for hit in sorted(d.glob(pat)):
                if hit.is_file() and hit.suffix.lower() in exts:
                    return hit
    return None


def _load_chr_state_variants(project: Path, season_dir: Path | None) -> list[dict[str, Any]]:
    variants: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for base in [p for p in (project / "02_bible", season_dir) if p and p.is_dir()]:
        for chr_file in sorted(base.glob("CHR-*.md")):
            cid = chr_file.stem
            m = _PERSONA_SEC_RE.search(chr_file.read_text(encoding="utf-8", errors="ignore"))
            if not m:
                continue
            fm = _JSON_FENCE_RE.search(m.group(1))
            raw = fm.group(1).strip() if fm else m.group(1).strip()
            try:
                arch = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if not isinstance(arch, dict):
                continue
            for v in arch.get("state_variants") or []:
                if not isinstance(v, dict):
                    continue
                vid = str(v.get("variant_id") or "").strip()
                if not vid or (cid, vid) in seen:
                    continue
                seen.add((cid, vid))
                variants.append({"chr_id": cid, **v})
    return variants


def scan_episode(project: Path, *, episode: str | None = None) -> dict[str, Any]:
    root = project.resolve()
    ep_code = _detect_episode_code(root, episode)
    scr_path = _find_scr(root)
    scr_text = scr_path.read_text(encoding="utf-8", errors="ignore") if scr_path else ""
    scr_no_fence = re.sub(r"```.*?```", "", scr_text, flags=re.S)

    speakers = sorted({m.group(1).strip() for m in _SPEAKER_META_RE.finditer(scr_no_fence) if m.group(1).strip()})
    scene_headings = [m.group(2).strip() for m in _SCENE_HEAD_RE.finditer(scr_no_fence) if m.group(2).strip()]
    explicit_chrs = sorted(set(_CHR_TAG_RE.findall(scr_no_fence)))
    explicit_locs = sorted(set(_LOC_TAG_RE.findall(scr_no_fence)))
    explicit_props = sorted(set(_PROP_TAG_RE.findall(scr_no_fence)))
    named_props: list[str] = []
    for pm in _PROP_LINE_RE.finditer(scr_no_fence):
        for item in re.split(r"[,;/·]+", pm.group(1)):
            tok = item.strip()
            if tok and tok.lower() != "none" and tok not in named_props:
                named_props.append(tok)

    season_dir = _season_bible_dir(root)
    all_variants = _load_chr_state_variants(root, season_dir)
    triggered_variants = [
        v for v in all_variants
        if str(v.get("trigger_ep") or "").strip().upper() == ep_code or bool(v.get("default"))
    ]

    return {
        "episode": ep_code,
        "screenplay": scr_path.relative_to(root).as_posix() if scr_path else None,
        "speakers": speakers,
        "scene_headings": scene_headings,
        "explicit_ids": {"CHR": explicit_chrs, "LOC": explicit_locs, "PRP": explicit_props},
        "named_props": named_props,
        "triggered_variants": triggered_variants,
    }


def _visual_qa_passed_assets(root: Path) -> set[str]:
    """Read passed visual QA asset IDs from consistency decisions or face-gate/asset-qa records."""
    passed: set[str] = set()
    # 1. consistency/decisions.jsonl (ref_matches:CHR-01/... verdict=pass)
    dec_path = root / "consistency" / "decisions.jsonl"
    if dec_path.is_file():
        for ln in dec_path.read_text(encoding="utf-8", errors="ignore").splitlines():
            try:
                rec = json.loads(ln)
            except json.JSONDecodeError:
                continue
            oid = str(rec.get("oid") or "")
            if oid.startswith("ref_matches:") and rec.get("verdict") == "pass":
                target = oid.split(":", 1)[1].split("/", 1)[0]
                if target:
                    passed.add(target)
    # 2. Optional 02_bible/asset-qa-locks.json
    qa_path = root / "02_bible" / "asset-qa-locks.json"
    if qa_path.is_file():
        try:
            doc = json.loads(qa_path.read_text(encoding="utf-8"))
            if isinstance(doc, dict):
                for aid, entry in (doc.get("assets") or doc).items():
                    if isinstance(entry, dict) and str(entry.get("status") or "").lower() == "pass":
                        passed.add(str(aid))
        except (OSError, json.JSONDecodeError):
            pass
    return passed


def reconcile_and_audit(project: Path, *, episode: str | None = None, write: bool = False) -> dict[str, Any]:
    root = project.resolve()
    scan = scan_episode(root, episode=episode)
    season_dir = _season_bible_dir(root)
    inventory = _load_inventory(root)
    findings: list[dict[str, str]] = []

    def add(code: str, target: str, message: str, severity: str = "warning") -> None:
        findings.append({"code": code, "severity": severity, "target": target, "message": message})

    inv_by_entity: dict[str, str] = {}
    inv_ids: dict[str, dict[str, Any]] = {}
    for ent in inventory:
        name = str(ent.get("entity") or "").strip()
        ref = str(ent.get("ref") or "").split("@", 1)[0].strip()
        if name and ref:
            inv_by_entity[name] = ref
        if ref:
            inv_ids[ref] = ent

    # Collect existing bible docs (episode + season)
    ep_bible = root / "02_bible"
    ep_docs = {p.stem: p for p in ep_bible.glob("*.md")} if ep_bible.is_dir() else {}
    season_docs = {p.stem: p for p in season_dir.glob("*.md")} if season_dir else {}
    all_docs = {**season_docs, **ep_docs}

    inherited: list[str] = []
    episode_new: list[str] = []
    missing_to_create: list[dict[str, str]] = []

    # 1. Check every speaker in SCR.md -> must map to CHR in inventory & bible
    for spk in scan["speakers"]:
        if spk in inv_by_entity:
            cid = inv_by_entity[spk]
            if cid not in all_docs:
                add("EA01", cid, f"speaker '{spk}' mapped to {cid} but {cid}.md is missing", severity="error")
                missing_to_create.append({"kind": "CHR", "entity": spk, "id": cid})
        elif spk in all_docs:
            pass
        else:
            add("EA01", spk, f"speaker '{spk}' in SCR.md is missing from bible-inventory.json / 02_bible/", severity="error")
            missing_to_create.append({"kind": "CHR", "entity": spk, "id": ""})

    # 2. Check explicit IDs & named props in SCR.md
    for kind, ids in scan["explicit_ids"].items():
        for aid in ids:
            if aid not in all_docs or aid not in inv_ids:
                add("EA01", aid, f"explicit {kind} '{aid}' in SCR.md is missing from bible or bible-inventory.json", severity="error")
                missing_to_create.append({"kind": kind, "entity": aid, "id": aid})
    for prop_name in scan["named_props"]:
        if prop_name not in inv_by_entity:
            add("EA01", prop_name, f"prop '{prop_name}' declared in SCR.md is missing from bible-inventory.json", severity="error")
            missing_to_create.append({"kind": "PRP", "entity": prop_name, "id": ""})

    # 3. Reconcile season inheritance vs episode-new + check ref PNGs, SHA drift, and visual QA
    qa_passed = _visual_qa_passed_assets(root)
    for aid, ent in sorted(inv_ids.items()):
        kind = str(ent.get("kind") or aid.split("-", 1)[0]).upper()
        if kind not in ("CHR", "LOC", "SET", "ENV", "PRP"):
            continue
        if aid in season_docs:
            inherited.append(aid)
            # EA04: season SHA drift check if copied locally
            if aid in ep_docs and _sha256(season_docs[aid]) != _sha256(ep_docs[aid]):
                add("EA04", aid, f"{aid}.md in ep 02_bible differs from 00_season_bible/{aid}.md (season drift)")
            # Also check ref image drift if both exist
            s_ref = _find_ref_image(season_dir.parent, season_dir, aid) if season_dir else None
            e_ref = _find_ref_image(root, None, aid)
            if s_ref and e_ref and s_ref != e_ref and _sha256(s_ref) != _sha256(e_ref):
                add("EA04", f"{aid}.ref", f"{aid} ref image differs from 00_season_bible/refs/")
        else:
            episode_new.append(aid)

        # EA02: reference image existence & minimum resolution
        ref_img = _find_ref_image(root, season_dir, aid)
        if ref_img is None:
            add("EA02", aid, f"asset {aid} has no reference image in 02_bible/refs/ or 00_season_bible/refs/", severity="error")
        else:
            sz = _probe_size(ref_img)
            if sz is None or min(sz) < MIN_REF_SIDE:
                add("EA02", aid, f"asset {aid} ref image invalid or undersized ({sz} < {MIN_REF_SIDE}px)", severity="error")
            elif aid not in qa_passed:
                add("EA05", aid, f"asset {aid} ref image exists ({ref_img.name}) but lacks visual QA pass record")

    # 4. EA03: triggered CHR state_variants must have dedicated ref_image
    for var in scan["triggered_variants"]:
        cid = var["chr_id"]
        vid = str(var.get("variant_id") or "")
        rel = str(var.get("ref_image") or "").strip()
        if not rel or not ((root / rel).is_file() or (root.parent / rel).is_file()):
            add(
                "EA03",
                f"{cid}.{vid}",
                f"episode {scan['episode']} triggers state_variant '{vid}' on {cid} without ref_image: {rel or '(empty)'}",
            )

    report = {
        "ok": not any(f["severity"] == "error" for f in findings),
        "doc": "DES-104",
        "episode": scan["episode"],
        "scan": scan,
        "inherited_from_season": sorted(inherited),
        "episode_new_assets": sorted(episode_new),
        "missing_to_create": missing_to_create,
        "finding_count": len(findings),
        "error_count": sum(1 for f in findings if f["severity"] == "error"),
        "findings": findings,
    }
    if write:
        out_path = root / "02_bible" / "episode-asset-audit.json"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        report["written_path"] = str(out_path)
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("scan", "reconcile", "audit"):
        p = sub.add_parser(name)
        p.add_argument("--project", type=Path, required=True)
        p.add_argument("--episode", default=None)
        p.add_argument("--write", action="store_true")
        p.add_argument("--json", action="store_true", dest="as_json")
    args = ap.parse_args(argv)

    if args.cmd == "scan":
        res = scan_episode(args.project, episode=args.episode)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    res = reconcile_and_audit(args.project, episode=args.episode, write=args.write)
    if args.as_json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(
            f"episode-asset-audit ({res['episode']}): inherited={len(res['inherited_from_season'])} "
            f"new={len(res['episode_new_assets'])} missing={len(res['missing_to_create'])} "
            f"errors={res['error_count']} ok={res['ok']}"
        )
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
