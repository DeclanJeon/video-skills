"""Clean tail-frame extractor and continuity mode recommender (DES-48)."""
from __future__ import annotations

import hashlib
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Literal

from PIL import Image, ImageFilter

from production.contracts import selection_for, usable
from production.files import verified_file
from production.models import ContractError, DerivedAssetLineage, Pin, State


def _frame_sharpness(img_path: Path) -> float:
    """Compute variance of Laplacian-like edge response using Pillow."""
    with Image.open(img_path) as im:
        gray = im.convert("L")
        edges = gray.filter(ImageFilter.FIND_EDGES)
        vals = edges.tobytes()
        if not vals:
            return 0.0
        mean = sum(vals) / len(vals)
        return sum((v - mean) ** 2 for v in vals) / len(vals)


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def extract_clean_tail_frame(
    state: State,
    clip_id: str,
    root: Path,
    out_png: Path,
    *,
    tail_window_frames: int = 8,
) -> tuple[Pin, DerivedAssetLineage]:
    """Extract the sharpest clean frame from the tail of an accepted take's source_range."""
    sel = selection_for(state, clip_id)
    if sel is None or not usable(sel):
        raise ContractError("tail_extract", f"{clip_id} has no usable accepted selection")
    take = sel.take
    src_path = verified_file(root, take.asset)
    start_frame = max(take.source_range.start, take.source_range.end - max(1, tail_window_frames))
    end_frame = take.source_range.end
    count = max(1, end_frame - start_frame)
    start_s = start_frame / take.fps
    dur_s = max(0.05, count / take.fps)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        tmp_dir = Path(td)
        pattern = str(tmp_dir / "frame_%04d.png")
        cmd = [
            "ffmpeg", "-y", "-v", "error",
            "-ss", f"{start_s:.4f}", "-t", f"{dur_s:.4f}",
            "-i", str(src_path), "-vsync", "0", pattern,
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
        frames = sorted(tmp_dir.glob("frame_*.png"))
        if proc.returncode != 0 or not frames:
            raise ContractError("tail_extract", f"ffmpeg failed to extract tail frames for {clip_id}")

        best_idx = len(frames) - 1
        best_score = -1.0
        for idx, fp in enumerate(frames):
            score = _frame_sharpness(fp)
            if score >= best_score:
                best_score = score
                best_idx = idx
        _ = shutil.copyfile(frames[best_idx], out_png)
        selected_abs_idx = start_frame + best_idx

    out_sha = _sha256_file(out_png)
    rel = out_png.resolve().relative_to(root.resolve()).as_posix()
    pin = Pin(id=f"{clip_id}-tail", version="1", path=rel, sha256=out_sha)
    lineage = DerivedAssetLineage(
        source_asset_sha256=take.asset.sha256,
        source_range=take.source_range,
        transform="extract_tail_frame",
        selected_frame_index=selected_abs_idx,
        sharpness_score=round(best_score, 4),
        output_sha256=out_sha,
    )
    return pin, lineage


def recommend_join_mode(
    join_relation: str,
    *,
    has_tail_frame: bool,
    extend_supported: bool = False,
    camera_motion_continuous: bool = False,
    chain_depth: int = 1,
    extend_count: int = 0,
    max_extends: int = 2,
) -> Literal["video_extend", "prev_tail_flf2v", "fresh_cut"]:
    """Choose video_extend vs prev_tail I2V/FLF2V vs fresh cut from continuity contract (DES-48 + DES-106 AR02 extend cap)."""
    if join_relation == "continuous_action" and extend_supported and camera_motion_continuous and extend_count < max_extends:
        return "video_extend"
    if join_relation in ("continuous_action", "angle_change", "reaction") and has_tail_frame:
        return "prev_tail_flf2v"
    return "fresh_cut"


def evaluate_chain_continuity_guards(
    clip_id: str,
    *,
    chain_depth: int,
    extend_count: int = 0,
    extended_duration_s: float = 0.0,
    anchor_reinjected: bool = False,
    max_extends: int = 2,
    max_extended_s: float = 10.0,
) -> dict:
    """DES-106 Axis E: Enforce Anchor Re-injection on >=3 prev_tail chains (AR01) and Extend Cap <=2 / <=10s (AR02)."""
    findings: list[dict[str, str]] = []
    needs_anchor = int(chain_depth) >= 3 and not anchor_reinjected
    if needs_anchor:
        findings.append({
            "code": "AR01",
            "severity": "warning",
            "target": clip_id,
            "message": (
                f"{clip_id}: prev_tail chain_depth={chain_depth} (>=3) without Anchor Re-injection; "
                "multi-reference original Master Character Sheet + Master Location Plate or restore face before next cut"
            ),
        })
    exceeds_extend = int(extend_count) > max_extends or float(extended_duration_s) > max_extended_s + 0.01
    if exceeds_extend:
        findings.append({
            "code": "AR02",
            "severity": "warning",
            "target": clip_id,
            "message": (
                f"{clip_id}: clip extend cap exceeded (extends={extend_count}>{max_extends} or "
                f"duration={extended_duration_s:.1f}s>{max_extended_s:.1f}s); split into fresh cut with Anchor Re-injection"
            ),
        })
    return {
        "clip_id": clip_id,
        "chain_depth": int(chain_depth),
        "extend_count": int(extend_count),
        "extended_duration_s": round(float(extended_duration_s), 2),
        "require_anchor_reinjection": needs_anchor,
        "extend_cap_exceeded": exceeds_extend,
        "ok": not findings,
        "findings": findings,
    }


def auto_extract_for_dependents(
    state: State,
    accepted_clip_id: str,
    root: Path,
    *,
    tail_window_frames: int = 8,
    min_sharpness: float = 1.0,
) -> list[dict]:
    """DES-103 §3.9: After QA acceptance of `accepted_clip_id`, auto-extract clean tail frame and SHA-lock it
    for every downstream clip that chains from it via `prev_tail` / `first_frame` / `start_frame`."""
    from production.frame_lock import record_derived_tail_lock  # noqa: PLC0415

    sel = selection_for(state, accepted_clip_id)
    if sel is None or not usable(sel):
        return []
    dep_clip_ids: list[str] = []
    for clip in state.batch.clips:
        if any(
            r.source_clip == accepted_clip_id and r.modality == "image" and r.role in ("prev_tail", "first_frame", "start_frame", "panel")
            for r in clip.references
        ):
            if clip.id not in dep_clip_ids:
                dep_clip_ids.append(clip.id)
    for jp in state.batch.joins:
        if jp.before == accepted_clip_id and jp.start_source == "prev_tail" and jp.after not in dep_clip_ids:
            dep_clip_ids.append(jp.after)
    if not dep_clip_ids:
        return []

    results: list[dict] = []
    for next_id in dep_clip_ids:
        out_rel = f"05_frames/tails/{accepted_clip_id}-to-{next_id}-tail.png"
        out_png = root / out_rel
        pin, lineage = extract_clean_tail_frame(
            state, accepted_clip_id, root, out_png, tail_window_frames=tail_window_frames
        )
        lineage_dict = lineage.model_dump(mode="json")
        lock_rec = record_derived_tail_lock(root, next_id, out_rel, lineage_dict, min_sharpness=min_sharpness)
        results.append({
            "source_clip": accepted_clip_id,
            "next_clip": next_id,
            "pin": pin.model_dump(mode="json"),
            "derived_from": lineage_dict,
            "frame_lock": lock_rec,
        })
    return results
