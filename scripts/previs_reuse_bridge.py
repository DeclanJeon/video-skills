#!/usr/bin/env python3
"""DES-94 W21 / AT11 reuse approval bridge for existing previs_v2v clips.

Surfaces `04_board/previs/<cut>` candidates as `ready` / `pending` / `missing` at
production entry without ever auto-approving reuse. Only an explicit user approval
quote + verified local evidence file produces a `Take(origin="approved_reuse")` and
`Authority(reuse=True, generation=False)` bundle bound to the exact clip sha256.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [
    str(ROOT / "scripts"),
    str(ROOT / "video-preproduction-skills" / "scripts"),
    str(ROOT / "video-production-skills"),
]

from previs_v2v import previs_import  # noqa: E402
from production.approval import clip_configuration_hash, requested_audio  # noqa: E402
from production.contracts import fingerprint  # noqa: E402
from production.files import verified_file  # noqa: E402
from production.media import probe_media  # noqa: E402
from production.models import (  # noqa: E402
    ApprovedConfig,
    Authority,
    Clip,
    ContractError,
    Pin,
    SourceRange,
    State,
    Take,
)

ACTION_BY_STATUS = {
    "ready": "ask_user_reuse_or_regenerate",
    "pending": "blocked_report_reasons",
    "missing": "generate_new",
}


def _fail(detail: str) -> None:
    raise ContractError("previs_reuse", detail)


def _inside(root: Path, path: Path, label: str) -> Path:
    resolved_root = root.resolve()
    candidate = path if path.is_absolute() else resolved_root / path
    try:
        resolved = candidate.resolve()
        _ = resolved.relative_to(resolved_root)
    except (OSError, ValueError) as exc:
        raise ContractError("previs_reuse", f"{label} must stay inside project root") from exc
    return resolved


def _pin_existing(root: Path, path: Path, label: str) -> Pin:
    resolved = _inside(root, path, label)
    if not resolved.is_file():
        raise ContractError("previs_reuse", f"{label} does not exist: {path}")
    rel = resolved.relative_to(root.resolve()).as_posix()
    digest = hashlib.sha256(resolved.read_bytes()).hexdigest()
    return Pin(id=resolved.name, version="1", sha256=digest, path=rel)


def _write_json_atomic(path: Path, payload: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, prefix=f".{path.name}.", delete=False)
    try:
        with handle:
            handle.write(payload)
        os.replace(handle.name, path)
    except Exception:
        try:
            os.unlink(handle.name)
        except OSError:
            pass
        raise


def evaluate_reuse_candidate(project: Path, cut: str) -> dict[str, Any]:
    """Classify one previs cut as `ready`, `pending`, or `missing` without mutating files.

    Preserves `previs_import.evaluate` untouched for DES-60 backwards compatibility while
    distinguishing `missing` (no manifest) from `pending` (manifest exists, evidence incomplete).
    """
    project_root = Path(project).resolve()
    manifest_path = project_root / "04_board" / "previs" / cut / "previs-v2v-manifest.json"
    if not manifest_path.is_file():
        return {
            "cut": cut,
            "status": "missing",
            "action": ACTION_BY_STATUS["missing"],
            "auto_approve": False,
            "reasons": ["no previs-v2v-manifest.json"],
            "clip": None,
            "clip_sha256": None,
            "manifest": None,
            "visual_qa": None,
        }
    raw = previs_import.evaluate(project_root, cut)
    status = "ready" if raw.get("status") == "ready" else "pending"
    return {
        "cut": cut,
        "status": status,
        "action": ACTION_BY_STATUS[status],
        "auto_approve": False,
        "reasons": list(raw.get("reasons") or []),
        "clip": raw.get("clip"),
        "clip_sha256": raw.get("clip_sha256"),
        "manifest": raw.get("manifest"),
        "visual_qa": raw.get("visual_qa"),
    }


def scan_previs_reuse_candidates(project: Path, cuts: Sequence[str] | None = None) -> list[dict[str, Any]]:
    """Scan cuts under `04_board/previs/` (or explicit `cuts`) for reuse eligibility."""
    project_root = Path(project).resolve()
    if cuts is None:
        previs_dir = project_root / "04_board" / "previs"
        if not previs_dir.is_dir():
            return []
        cut_names = sorted(p.name for p in previs_dir.iterdir() if p.is_dir() and not p.name.startswith("."))
    else:
        cut_names = [c.strip() for c in cuts if c.strip()]
    return [evaluate_reuse_candidate(project_root, cut) for cut in cut_names]


def format_reuse_table(candidates: Sequence[dict[str, Any]]) -> str:
    """Render DES-94 §15.3 markdown summary table."""
    lines = [
        "| cut | status | action | sha256 | reasons |",
        "|---|---|---|---|---|",
    ]
    for item in candidates:
        sha = (item.get("clip_sha256") or "-")[:12] if item.get("clip_sha256") else "-"
        reasons = "; ".join(item.get("reasons") or []) or "-"
        lines.append(f"| {item['cut']} | {item['status']} | {item['action']} | {sha} | {reasons} |")
    return "\n".join(lines)


def build_reuse_approval_bundle(
    project: Path,
    cut: str,
    *,
    state: State,
    clip: Clip,
    authority_id: str,
    evidence_path: Path,
    quote: str,
    account: str = "local-reuse",
    model: str = "approved_reuse",
    transport: str = "local",
    mode: str = "reuse",
    take_id: str | None = None,
) -> dict[str, Any]:
    """Build a verified `(Take, Authority)` bundle for an explicitly approved previs reuse cut.

    Fail-closed: refuses non-ready cuts, missing/empty user quotes, missing/external evidence,
    and hash mismatches. Never mutates production state.
    """
    project_root = Path(project).resolve()
    if not isinstance(quote, str) or not quote.strip():
        _fail("explicit non-empty user approval quote is required (auto-approval is forbidden)")
    if not authority_id or not authority_id.strip():
        _fail("authority_id is required")

    candidate = evaluate_reuse_candidate(project_root, cut)
    if candidate["status"] != "ready":
        reason_text = "; ".join(candidate.get("reasons") or []) or candidate["status"]
        _fail(f"previs_reuse blocked: cut {cut} is {candidate['status']} ({reason_text})")

    evidence_pin = _pin_existing(project_root, evidence_path, "evidence")
    clip_rel = candidate["clip"]
    clip_sha = candidate["clip_sha256"]
    if not clip_rel or not clip_sha:
        _fail(f"cut {cut} missing clip path or sha256")
    clip_pin = Pin(id=Path(clip_rel).name, version="1", sha256=clip_sha, path=clip_rel)
    _ = verified_file(project_root, clip_pin)

    info = probe_media(project_root, clip_pin)
    source_range = SourceRange(start=0, end=info.frame_count)
    resolved_take_id = take_id or f"REUSE-{cut}-{clip_sha[:8]}"
    fp = fingerprint(state, clip.id)
    take = Take(
        id=resolved_take_id,
        clip_id=clip.id,
        attempt_id=None,
        origin="approved_reuse",
        asset=clip_pin,
        frame_count=info.frame_count,
        fps=info.fps,
        cfr=info.cfr,
        width=info.width,
        height=info.height,
        has_audio=info.has_audio,
        decode_evidence=f"probe_media:{clip_sha[:12]}",
        source_range=source_range,
        range_revision=1,
        fingerprint=fp,
        audio_path=clip.audio_path,
    )
    grant = ApprovedConfig(
        clip_id=clip.id,
        scope_revision=state.batch.scope_revision,
        coverage_hash=state.coverage_source.sha256,
        clip_hash=clip_configuration_hash(clip),
        duration_s=clip.duration_s,
        width=info.width,
        height=info.height,
        audio_requested=requested_audio(state, clip.id),
        audio_path=clip.audio_path,
        reuse_source=clip_pin,
        reuse_range=source_range,
    )
    authority = Authority(
        id=authority_id.strip(),
        clips=(clip.id,),
        allowed_hashes=(clip_sha,),
        configurations=(grant,),
        account=account,
        model=model,
        transport=transport,
        mode=mode,
        upload=False,
        generation=False,
        reuse=True,
        evidence=evidence_pin,
    )
    return {
        "format": "previs-reuse-approval/1",
        "cut": cut,
        "clip_id": clip.id,
        "auto_approved": False,
        "quote": quote.strip(),
        "candidate": candidate,
        "take": take,
        "authority": authority,
    }


def write_reuse_bundle(
    project: Path,
    cut: str,
    *,
    state: State,
    clip: Clip,
    authority_id: str,
    evidence_path: Path,
    quote: str,
    out_dir: Path,
    take_name: str = "reuse-take.json",
    authority_name: str = "reuse-authority.json",
    take_id: str | None = None,
) -> dict[str, Any]:
    """Build and atomically persist take/authority JSON files with input-overwrite protection."""
    project_root = Path(project).resolve()
    bundle = build_reuse_approval_bundle(
        project_root,
        cut,
        state=state,
        clip=clip,
        authority_id=authority_id,
        evidence_path=evidence_path,
        quote=quote,
        take_id=take_id,
    )
    resolved_dir = _inside(project_root, out_dir, "out_dir")
    take_path = _inside(project_root, resolved_dir / take_name, "take output")
    auth_path = _inside(project_root, resolved_dir / authority_name, "authority output")
    if take_path == auth_path:
        _fail("take and authority output paths must be distinct")

    cand = bundle["candidate"]
    protected = {
        _inside(project_root, Path(p), "input artifact")
        for p in (cand.get("clip"), cand.get("manifest"), cand.get("visual_qa"), bundle["authority"].evidence.path)
        if p
    }
    collisions = sorted(p.relative_to(project_root).as_posix() for p in ({take_path, auth_path} & protected))
    if collisions:
        _fail("reuse bundle outputs must not overwrite input artifacts: " + ", ".join(collisions))

    _write_json_atomic(take_path, bundle["take"].model_dump_json(indent=2) + "\n")
    _write_json_atomic(auth_path, bundle["authority"].model_dump_json(indent=2) + "\n")
    return {
        "format": bundle["format"],
        "cut": cut,
        "clip_id": clip.id,
        "auto_approved": False,
        "quote": bundle["quote"],
        "take_path": take_path.relative_to(project_root).as_posix(),
        "authority_path": auth_path.relative_to(project_root).as_posix(),
        "clip_sha256": cand["clip_sha256"],
    }


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_scan = sub.add_parser("scan", help="List previs reuse candidates (read-only)")
    p_scan.add_argument("--project", type=Path, required=True)
    p_scan.add_argument("--cuts", help="Comma-separated cut ids to inspect")
    p_scan.add_argument("--json", action="store_true")

    p_prep = sub.add_parser("prepare", help="Write explicit reuse Take + Authority bundle")
    p_prep.add_argument("--project", type=Path, required=True)
    p_prep.add_argument("--cut", required=True)
    p_prep.add_argument("--state", type=Path, required=True, help="Production State JSON path")
    p_prep.add_argument("--clip-id", required=True)
    p_prep.add_argument("--authority-id", required=True)
    p_prep.add_argument("--evidence", type=Path, required=True)
    p_prep.add_argument("--quote", required=True)
    p_prep.add_argument("--out-dir", type=Path, required=True)
    p_prep.add_argument("--take-id")
    p_prep.add_argument("--json", action="store_true")

    args = ap.parse_args(argv)
    if args.cmd == "scan":
        cuts = [c.strip() for c in args.cuts.split(",") if c.strip()] if args.cuts else None
        candidates = scan_previs_reuse_candidates(args.project, cuts)
        table = format_reuse_table(candidates)
        if args.json:
            print(json.dumps({"candidates": candidates, "table": table}, ensure_ascii=False, indent=2))
        else:
            print(table if candidates else "(no previs cuts found)")
        return 0

    state = State.model_validate_json(args.state.read_text(encoding="utf-8"))
    clip = next((c for c in state.batch.clips if c.id == args.clip_id), None)
    if clip is None:
        raise ContractError("previs_reuse", f"clip {args.clip_id!r} not found in state batch")
    result = write_reuse_bundle(
        args.project,
        args.cut,
        state=state,
        clip=clip,
        authority_id=args.authority_id,
        evidence_path=args.evidence,
        quote=args.quote,
        out_dir=args.out_dir,
        take_id=args.take_id,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
