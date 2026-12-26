"""DES-100 r3: Frame-driven production Step-1 Start/End frame lock & QA hard gate.

In `preprod_mode == "frame_driven"`, `prepare_request()` automatically enforces that:
  - FD01: Image-conditioned cuts lock a start frame binding before video submission.
  - FD02: `flf2v` cuts lock an end frame binding as well.
  - FD03: Every locked frame image exists, is decodable, meets minimum side (>=256px),
          and start/end frames share matching aspect ratio (<=5% drift).
  - FD04: Every locked frame carries a SHA-256-matched QA pass record (editing or
          regenerating a frame automatically invalidates the stale lock).

Projects running `preprod_mode == "standard"` (or without the flag) are 100% unaffected.
"""
from __future__ import annotations

import hashlib
import json
import struct
from pathlib import Path
from typing import Any

from production.models import Binding, Capability, Clip, ContractError

FRAME_QA_LOCK_FILE = "frame-qa-locks.json"
SOURCE_MAP_FILE = "production-source-map-v1.json"
MIN_FRAME_SIDE = 256
MIN_TAIL_SHARPNESS = 1.0
ASPECT_TOLERANCE = 0.05

START_FRAME_ROLES = frozenset({"first_frame", "start_frame", "panel", "keyframe_start", "prev_tail", "ref_frame"})
END_FRAME_ROLES = frozenset({"last_frame", "end_frame", "keyframe_end"})
IMAGE_CONDITIONED_MODES = frozenset({"i2v", "flf2v", "keyframe_multi"})


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _probe_image_size(path: Path) -> tuple[int, int] | None:
    """Read (width, height) via Pillow if available, else pure-Python PNG/JPEG header fallback."""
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
    # PNG signature + IHDR
    if len(data) >= 24 and data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR":
        w, h = struct.unpack(">II", data[16:24])
        return int(w), int(h)
    # JPEG SOF scan
    if len(data) >= 4 and data[:2] == b"\xff\xd8":
        idx = 2
        while idx + 9 < len(data):
            if data[idx] != 0xFF:
                idx += 1
                continue
            marker = data[idx + 1]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3):
                h, w = struct.unpack(">HH", data[idx + 5 : idx + 9])
                return int(w), int(h)
            if idx + 4 > len(data):
                break
            seg_len = struct.unpack(">H", data[idx + 2 : idx + 4])[0]
            if seg_len < 2:
                break
            idx += 2 + seg_len
    return None


def _should_enforce_frame_lock(clip: Clip, root: Path) -> bool:
    """Enforce FD01-FD04 in frame_driven mode AND in standard mode when selective Start/End frame locks are active."""
    raw = clip.provider_params.get("preprod_mode")
    if isinstance(raw, str) and raw.strip().lower() == "frame_driven":
        return True
    if clip.provider_params.get("selective_frame_lock") is True or "frame_qa" in clip.provider_params:
        return True
    lock_path = root / FRAME_QA_LOCK_FILE
    if lock_path.is_file():
        try:
            doc = json.loads(lock_path.read_text(encoding="utf-8"))
            if isinstance(doc, dict):
                if doc.get("enforce_in_standard") is True:
                    return True
                clips_sec = doc.get("clips")
                if isinstance(clips_sec, dict) and clip.id in clips_sec:
                    return True
        except (OSError, json.JSONDecodeError):
            pass
    smap_path = root / SOURCE_MAP_FILE
    if smap_path.is_file():
        try:
            data = json.loads(smap_path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and str(data.get("preprod_mode") or "").strip().lower() == "frame_driven":
                return True
        except (OSError, json.JSONDecodeError):
            return False
    return False


def _is_frame_driven(clip: Clip, root: Path) -> bool:
    return _should_enforce_frame_lock(clip, root)


def _load_qa_lock_map(clip: Clip, root: Path) -> dict[str, dict[str, Any]]:
    """Collect QA lock entries keyed by sha256 from clip.provider_params['frame_qa'] and frame-qa-locks.json."""
    by_sha: dict[str, dict[str, Any]] = {}

    def _ingest(entries: Any) -> None:
        if isinstance(entries, dict):
            # Support either single entry {"sha256": ..., "status": "pass"} or {sha: entry}
            if "status" in entries and "sha256" in entries:
                by_sha[str(entries["sha256"]).lower()] = dict(entries)
            else:
                for key, val in entries.items():
                    if isinstance(val, dict):
                        sha = str(val.get("sha256") or key).lower()
                        by_sha[sha] = dict(val)
        elif isinstance(entries, list):
            for item in entries:
                if isinstance(item, dict) and item.get("sha256"):
                    by_sha[str(item["sha256"]).lower()] = dict(item)

    lock_path = root / FRAME_QA_LOCK_FILE
    if lock_path.is_file():
        try:
            doc = json.loads(lock_path.read_text(encoding="utf-8"))
            if isinstance(doc, dict):
                clips_section = doc.get("clips")
                if isinstance(clips_section, dict) and clip.id in clips_section:
                    _ingest(clips_section[clip.id])
                _ingest(doc.get("frames"))
        except (OSError, json.JSONDecodeError):
            pass

    if "frame_qa" in clip.provider_params:
        _ingest(clip.provider_params.get("frame_qa"))
    return by_sha


def _aspects_close(s1: tuple[int, int], s2: tuple[int, int]) -> bool:
    r1 = s1[0] / max(s1[1], 1)
    r2 = s2[0] / max(s2[1], 1)
    return abs(r1 - r2) / max(r1, r2, 1e-6) <= ASPECT_TOLERANCE


def enforce_frame_lock(
    clip: Clip,
    capability: Capability,
    bindings: tuple[Binding, ...],
    root: Path,
) -> dict[str, Any]:
    """Enforce Step-1 Start/End frame lock and SHA-matched QA before video submission in frame_driven mode."""
    if not _is_frame_driven(clip, root):
        return {"enforced": False, "reason": "not_frame_driven"}

    mode = str(capability.mode or "").strip().lower()
    start_src = str(clip.provider_params.get("start_source") or "").strip().lower()
    need_start = mode in IMAGE_CONDITIONED_MODES or start_src in ("panel", "prev_tail", "flf2v", "ref_frame")
    need_end = mode == "flf2v" or start_src == "flf2v"

    start_bindings = [b for b in bindings if b.modality == "image" and b.role in START_FRAME_ROLES]
    end_bindings = [b for b in bindings if b.modality == "image" and b.role in END_FRAME_ROLES]

    if need_start and not start_bindings:
        raise ContractError(
            "frame_lock",
            f"FD01: frame_driven clip {clip.id} requires a locked start frame image binding "
            f"(roles: {sorted(START_FRAME_ROLES)}) before video generation",
        )
    if need_end and not end_bindings:
        raise ContractError(
            "frame_lock",
            f"FD02: frame_driven flf2v clip {clip.id} requires a locked end frame image binding "
            f"(roles: {sorted(END_FRAME_ROLES)}) before video generation",
        )

    qa_by_sha = _load_qa_lock_map(clip, root)
    checked: list[tuple[Binding, tuple[int, int]]] = []
    start_size: tuple[int, int] | None = None
    end_size: tuple[int, int] | None = None

    for binding in (*start_bindings, *end_bindings):
        path = (root / binding.pin.path).resolve()
        if not path.is_file():
            raise ContractError("frame_lock", f"FD03: locked frame file missing: {binding.pin.path}")
        size = _probe_image_size(path)
        if size is None:
            raise ContractError("frame_lock", f"FD03: locked frame image unreadable: {binding.pin.path}")
        if min(size) < MIN_FRAME_SIDE:
            raise ContractError(
                "frame_lock",
                f"FD03: locked frame {binding.pin.path} too small ({size[0]}x{size[1]} < {MIN_FRAME_SIDE}px)",
            )
        actual_sha = _sha256_file(path).lower()
        qa_rec = qa_by_sha.get(actual_sha)
        if qa_rec is None or str(qa_rec.get("status") or "").strip().lower() != "pass":
            raise ContractError(
                "frame_lock",
                f"FD04: frame {binding.pin.path} (sha256={actual_sha[:12]}...) lacks a passing QA lock "
                f"in {FRAME_QA_LOCK_FILE} or provider_params.frame_qa",
            )
        if binding in start_bindings and start_size is None:
            start_size = size
        if binding in end_bindings and end_size is None:
            end_size = size
        checked.append((binding, size))

    if start_size and end_size and not _aspects_close(start_size, end_size):
        raise ContractError(
            "frame_lock",
            f"FD03: start/end frame aspect mismatch on {clip.id}: "
            f"{start_size[0]}x{start_size[1]} vs {end_size[0]}x{end_size[1]}",
        )

    warnings: list[str] = []
    if not clip.provider_params.get("frame_refinement_applied") and not clip.provider_params.get("frame_refinement_note") and not clip.provider_params.get("frame_refinement_skipped_reason"):
        warnings.append(
            f"frame_driven clip {clip.id} has locked frames but no frame_refinement_note/frame_refinement_applied recorded"
        )

    return {
        "enforced": True,
        "checked_frames": len(checked),
        "start_size": list(start_size) if start_size else None,
        "end_size": list(end_size) if end_size else None,
        "warnings": warnings,
    }


def record_derived_tail_lock(
    root: Path,
    next_clip_id: str,
    frame_relpath: str,
    lineage: dict[str, Any],
    *,
    min_sharpness: float = MIN_TAIL_SHARPNESS,
) -> dict[str, Any]:
    """Verify sharpness of an extracted tail frame and record a SHA-locked QA pass for the next clip (DES-103 §3.9)."""
    sharp = float(lineage.get("sharpness_score", 0.0))
    if sharp < min_sharpness:
        raise ContractError(
            "frame_lock",
            f"FD04: extracted tail frame {frame_relpath} is too blurry (sharpness={sharp:.2f} < {min_sharpness:.2f}); "
            f"re-review or re-generate predecessor clip before chaining {next_clip_id}",
        )
    return record_frame_qa(
        root,
        next_clip_id,
        [frame_relpath],
        status="pass",
        reviewer="derived_from_accepted_clip",
        notes=f"extract_tail_frame frame={lineage.get('selected_frame_index')} sharpness={sharp:.2f}",
    )


def verify_clip_locks(root: Path, clip_id: str, frame_relpaths: list[str]) -> dict[str, Any]:
    """Offline verification helper for CLI: checks files, dimensions, aspect match, and SHA locks."""
    lock_path = root / FRAME_QA_LOCK_FILE
    by_sha: dict[str, dict[str, Any]] = {}
    if lock_path.is_file():
        doc = json.loads(lock_path.read_text(encoding="utf-8"))
        for item in (doc.get("clips") or {}).get(clip_id) or []:
            if isinstance(item, dict) and item.get("sha256"):
                by_sha[str(item["sha256"]).lower()] = item
    problems: list[str] = []
    sizes: list[tuple[int, int]] = []
    for rel in frame_relpaths:
        p = (root / rel).resolve()
        if not p.is_file():
            problems.append(f"FD03: missing {rel}")
            continue
        sz = _probe_image_size(p)
        if sz is None or min(sz) < MIN_FRAME_SIDE:
            problems.append(f"FD03: invalid/small image {rel} ({sz})")
            continue
        sizes.append(sz)
        sha = _sha256_file(p).lower()
        rec = by_sha.get(sha)
        if not rec or str(rec.get("status") or "").lower() != "pass":
            problems.append(f"FD04: missing/stale QA pass lock for {rel} (sha256={sha[:12]}...)")
    if len(sizes) >= 2 and not _aspects_close(sizes[0], sizes[-1]):
        problems.append(f"FD03: aspect mismatch {sizes[0]} vs {sizes[-1]}")
    return {"ok": not problems, "clip_id": clip_id, "checked": len(frame_relpaths), "problems": problems}


def _cli(argv: list[str] | None = None) -> int:
    import argparse  # noqa: PLC0415

    ap = argparse.ArgumentParser(description="DES-100/103 Start/End frame lock & SHA QA CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_lock = sub.add_parser("lock", help="Validate frames and write SHA-locked QA pass into frame-qa-locks.json")
    p_lock.add_argument("--project", type=Path, required=True)
    p_lock.add_argument("--clip", required=True)
    p_lock.add_argument("--frames", nargs="+", required=True)
    p_lock.add_argument("--status", default="pass", choices=("pass", "fail"))
    p_lock.add_argument("--reviewer", default="agent")
    p_lock.add_argument("--notes", default="")

    p_ver = sub.add_parser("verify", help="Verify frame integrity, aspect match, and SHA-matched QA locks")
    p_ver.add_argument("--project", type=Path, required=True)
    p_ver.add_argument("--clip", required=True)
    p_ver.add_argument("--frames", nargs="+", required=True)
    args = ap.parse_args(argv)

    root = args.project.resolve()
    if args.cmd == "lock":
        res = record_frame_qa(root, args.clip, args.frames, status=args.status, reviewer=args.reviewer, notes=args.notes)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    res = verify_clip_locks(root, args.clip, args.frames)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(_cli())


def record_frame_qa(
    root: Path,
    clip_id: str,
    frame_relpaths: list[str],
    *,
    status: str = "pass",
    reviewer: str = "agent",
    notes: str = "",
) -> dict[str, Any]:
    """Validate frame image integrity and write SHA-256-locked QA entries into frame-qa-locks.json."""
    lock_path = root / FRAME_QA_LOCK_FILE
    if lock_path.is_file():
        try:
            doc = json.loads(lock_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            doc = {"format": "frame-qa-locks/1", "clips": {}}
    else:
        doc = {"format": "frame-qa-locks/1", "clips": {}}

    doc.setdefault("clips", {})
    entries: list[dict[str, Any]] = []
    for rel in frame_relpaths:
        path = (root / rel).resolve()
        if not path.is_file():
            raise FileNotFoundError(f"Frame not found: {rel}")
        size = _probe_image_size(path)
        if size is None or min(size) < MIN_FRAME_SIDE:
            raise ValueError(f"Invalid or undersized frame ({size}): {rel}")
        entries.append({
            "path": rel,
            "sha256": _sha256_file(path),
            "width": size[0],
            "height": size[1],
            "status": status.strip().lower(),
            "reviewer": reviewer,
            "notes": notes,
        })
    doc["clips"][clip_id] = entries
    lock_path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"lock_path": str(lock_path), "clip_id": clip_id, "frames": entries}
