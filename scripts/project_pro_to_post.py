#!/usr/bin/env python3
"""Project production state/handoff into a postproduction IntakeRequest (DES-36/W12-13/W14-08)."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = ROOT / "video-production-skills/production/models.py"


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _pin(project: Path, rel_or_abs: Path, pin_id: str, version: str = "1") -> dict[str, str]:
    p = rel_or_abs if rel_or_abs.is_absolute() else (project / rel_or_abs)
    try:
        rel = p.resolve().relative_to(project.resolve()).as_posix()
    except ValueError:
        rel = p.as_posix()
    return {"id": pin_id, "version": str(version or "1"), "path": rel, "sha256": _sha256_file(p)}


def _read_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def _first_existing(project: Path, candidates: tuple[str, ...]) -> Path | None:
    for rel in candidates:
        p = project / rel
        if p.is_file():
            return p
    return None


def _materialize_internal_pin(project: Path, src: Path, rel_dest: str, pin_id: str, version: str = "1") -> dict[str, str]:
    dest = project / rel_dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_symlink():
        dest.unlink()
    shutil.copyfile(src, dest)
    return _pin(project, dest, pin_id, version=version)


def _resolve_upstream_and_stems(
    project: Path,
    brief_data: dict[str, Any] | None,
    prod: dict[str, Any],
) -> tuple[list[dict[str, str]], list[dict[str, Any]]]:
    upstream: list[dict[str, str]] = []
    stems: list[dict[str, Any]] = []
    if not brief_data:
        return upstream, stems

    req_assets = {str(x) for x in (brief_data.get("required_assets") or []) if x}
    if req_assets:
        seen_up: set[str] = set()
        for sel in prod.get("selections") or []:
            if not isinstance(sel, dict):
                continue
            take = sel.get("take") if isinstance(sel.get("take"), dict) else {}
            asset = take.get("asset") if isinstance(take.get("asset"), dict) else {}
            aid = str(asset.get("id") or "")
            apath = str(asset.get("path") or "")
            if aid in req_assets and aid not in seen_up and apath and (project / apath).is_file():
                seen_up.add(aid)
                upstream.append(_pin(project, project / apath, aid, version=str(asset.get("version") or "1")))
        for clip in (prod.get("batch") or {}).get("clips") or []:
            if not isinstance(clip, dict):
                continue
            for asset in clip.get("assets") or []:
                if not isinstance(asset, dict):
                    continue
                aid = str(asset.get("id") or "")
                apath = str(asset.get("path") or "")
                if aid in req_assets and aid not in seen_up and apath and (project / apath).is_file():
                    seen_up.add(aid)
                    upstream.append(_pin(project, project / apath, aid, version=str(asset.get("version") or "1")))

    req_stems = {str(x) for x in (brief_data.get("required_stems") or []) if x}
    if req_stems:
        seen_stems: set[str] = set()
        for sel in prod.get("selections") or []:
            if not isinstance(sel, dict):
                continue
            take = sel.get("take") if isinstance(sel.get("take"), dict) else {}
            for ext_stem in take.get("external_audio_stems") or []:
                if not isinstance(ext_stem, dict):
                    continue
                sid = str(ext_stem.get("id") or "")
                asset = ext_stem.get("asset") if isinstance(ext_stem.get("asset"), dict) else {}
                apath = str(asset.get("path") or ext_stem.get("path") or "")
                if sid in req_stems and sid not in seen_stems and apath and (project / apath).is_file():
                    seen_stems.add(sid)
                    stems.append({
                        "id": sid,
                        "role": str(ext_stem.get("role") or "dialogue"),
                        "asset": _pin(project, project / apath, sid, version=str(asset.get("version") or "1")),
                    })
    return upstream, stems


def project_pro_to_post(
    project: Path,
    *,
    out_path: Path | None = None,
    allow_draft: bool = False,
) -> tuple[int, dict[str, Any]]:
    project = project.resolve()
    ledger_path = project / "production-ledger.json"
    if not ledger_path.is_file():
        return 2, {"ready": False, "error": "missing_production_ledger", "project": str(project)}

    ledger_data = _read_json(ledger_path) or {}
    prod = ledger_data.get("production") if isinstance(ledger_data.get("production"), dict) else ledger_data
    batch = prod.get("batch") if isinstance(prod.get("batch"), dict) else {}
    clips = batch.get("clips") if isinstance(batch.get("clips"), list) else []

    source_map = _read_json(project / "production-source-map-v1.json") or {}
    board_header = _read_json(project / "04_board/index-header.json") or {}

    handoff_path = _first_existing(project, ("handoff.json", "09_delivery/handoff.json", "08_post/handoff.json"))
    handoff_data = _read_json(handoff_path) if handoff_path else None

    brief_path = _first_existing(project, ("09_delivery/edit-brief.json", "08_post/edit-brief.json", "edit-brief.json"))
    brief_data = _read_json(brief_path) if brief_path else None
    authority_path = _first_existing(project, ("09_delivery/edit-authority.json", "08_post/edit-authority.json", "edit-authority.json"))
    profile_path = _first_existing(project, ("09_delivery/delivery-profile.json", "08_post/delivery-profile.json", "delivery-profile.json"))

    clip_audio_paths: list[dict[str, Any]] = []
    if handoff_data and isinstance(handoff_data.get("clip_audio_paths"), list) and handoff_data["clip_audio_paths"]:
        clip_audio_paths = list(handoff_data["clip_audio_paths"])
    else:
        for clip in clips:
            if not isinstance(clip, dict) or not clip.get("id"):
                continue
            cut_ap = clip.get("cut_audio_path")
            if cut_ap not in ("native", "separate", "silent"):
                cut_ap = "native" if clip.get("audio_path") == "native" else "separate"
            clip_audio_paths.append({
                "clip_id": str(clip["id"]),
                "audio_path": cut_ap,
                "has_speech": bool(clip.get("has_speech", False)),
            })

    seen_cues: set[str] = set()
    deferred_cues: list[dict[str, Any]] = []
    if handoff_data and isinstance(handoff_data.get("post_deferred_cues"), list):
        for cue in handoff_data["post_deferred_cues"]:
            if isinstance(cue, dict) and cue.get("id") and cue["id"] not in seen_cues:
                seen_cues.add(str(cue["id"]))
                deferred_cues.append(cue)
    else:
        for clip in clips:
            if not isinstance(clip, dict):
                continue
            for cue in clip.get("post_deferred_cues") or []:
                if isinstance(cue, dict) and cue.get("id") and cue["id"] not in seen_cues:
                    seen_cues.add(str(cue["id"]))
                    deferred_cues.append(cue)

    audio_path = (
        (handoff_data.get("audio_path") if handoff_data else None)
        or source_map.get("audio_path")
        or "separate"
    )
    if audio_path not in ("native", "separate", "hybrid"):
        audio_path = "separate"

    delivery_aspect = (
        (handoff_data.get("delivery_aspect") if handoff_data else None)
        or source_map.get("delivery_aspect")
        or board_header.get("delivery_aspect")
        or board_header.get("aspect_ratio")
    )
    if isinstance(delivery_aspect, list):
        delivery_aspect = [str(x) for x in delivery_aspect]
    vertical_mode = (
        (handoff_data.get("vertical_mode") if handoff_data else None)
        or source_map.get("vertical_mode")
        or board_header.get("vertical_mode")
    )

    missing: list[str] = []
    if handoff_path is None:
        missing.append("handoff.json")
    if brief_path is None:
        missing.append("edit-brief.json")
    if authority_path is None:
        missing.append("edit-authority.json")
    if profile_path is None:
        missing.append("delivery-profile.json")

    upstream, stems = _resolve_upstream_and_stems(project, brief_data, prod)
    snapshot_pin = _materialize_internal_pin(
        project,
        ledger_path,
        ".post-intake/production-snapshot.json",
        "production-snapshot",
        version=str(batch.get("revision") or "1"),
    )
    schema_pin = _materialize_internal_pin(
        project,
        SCHEMA_PATH,
        ".post-intake/production-models.py",
        "production-models",
        version="1",
    )

    projected: dict[str, Any] = {
        "project_id": str(batch.get("id") or project.name),
        "snapshot": snapshot_pin,
        "handoff": _pin(project, handoff_path, "production-handoff") if handoff_path else None,
        "schema": schema_pin,
        "brief": _pin(project, brief_path, "edit-brief") if brief_path else None,
        "authority": _pin(project, authority_path, "edit-authority") if authority_path else None,
        "profile": _pin(project, profile_path, "delivery-profile") if profile_path else None,
        "upstream": upstream,
        "stems": stems,
        "audio_path": audio_path,
        "clip_audio_paths": clip_audio_paths,
        "post_deferred_cues": deferred_cues,
        "delivery_aspect": delivery_aspect,
        "vertical_mode": vertical_mode,
    }

    target = out_path or (project / "post-intake-request-v1.json")
    if not missing or allow_draft:
        target.write_text(json.dumps(projected, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    result = {
        "ready": len(missing) == 0,
        "missing": missing,
        "out_path": str(target) if (not missing or allow_draft) else None,
        "audio_path": audio_path,
        "clip_audio_paths_count": len(clip_audio_paths),
        "post_deferred_cues_count": len(deferred_cues),
        "delivery_aspect": delivery_aspect,
        "vertical_mode": vertical_mode,
        "request": projected,
    }
    return (0 if not missing else 1), result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True, help="Project directory")
    parser.add_argument("--out", type=Path, default=None, help="Output IntakeRequest JSON path")
    parser.add_argument("--draft", action="store_true", help="Write draft JSON even if post handoff pins are missing")
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args(argv)

    code, payload = project_pro_to_post(args.project, out_path=args.out, allow_draft=args.draft)
    if args.as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"project_pro_to_post: ready={payload.get('ready')} missing={payload.get('missing')}")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
