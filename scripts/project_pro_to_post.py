#!/usr/bin/env python3
"""Project production state/handoff into a postproduction IntakeRequest (DES-36/W12-13/W14-08)."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path
from typing import Any

_STEM_ROLE_MAP = {
    "DX": "DX",
    "VO": "VO",
    "MX": "MX",
    "FX": "FX",
    "AMBIENCE": "AMBIENCE",
    "MIX": "MIX",
    "DX_FX": "DX_FX",
    "dialogue": "DX",
    "dialog": "DX",
    "speech": "DX",
    "dx": "DX",
    "narration": "VO",
    "voiceover": "VO",
    "vo": "VO",
    "music": "MX",
    "bgm": "MX",
    "mx": "MX",
    "sfx": "FX",
    "foley": "FX",
    "fx": "FX",
    "ambience": "AMBIENCE",
    "ambient": "AMBIENCE",
    "room_tone": "AMBIENCE",
    "mix": "MIX",
    "dx_fx": "DX_FX",
}


def _to_clock_rate(fps: object) -> dict[str, int] | None:
    """Convert scalar/float/dict fps into strict DeliveryProfile ClockRate dict (DES-88)."""
    if isinstance(fps, dict):
        num, den = fps.get("num"), fps.get("den")
        if isinstance(num, int) and not isinstance(num, bool) and isinstance(den, int) and not isinstance(den, bool) and num > 0 and den > 0:
            return {"num": num, "den": den}
        return None
    if isinstance(fps, bool) or not isinstance(fps, (int, float)):
        return None
    val = float(fps)
    if val <= 0:
        return None
    for known_f, pair in ((23.976, (24000, 1001)), (29.97, (30000, 1001)), (59.94, (60000, 1001))):
        if abs(val - known_f) < 0.005:
            return {"num": pair[0], "den": pair[1]}
    if val.is_integer():
        return {"num": int(val), "den": 1}
    from fractions import Fraction  # noqa: PLC0415
    fr = Fraction(str(val)).limit_denominator(10001)
    return {"num": fr.numerator, "den": fr.denominator}


def _is_valid_fps(fps: object) -> bool:
    return _to_clock_rate(fps) is not None


def _reject_symlink_escape(project: Path, cand: Path) -> bool:
    """Return True if cand escapes project root or traverses a symlink inside project."""
    root_res = project.resolve()
    try:
        cand.resolve().relative_to(root_res)
    except ValueError:
        return True
    cur = cand
    while cur != cur.parent:
        if cur == project or cur == root_res:
            break
        if cur.is_symlink():
            return True
        cur = cur.parent
    return False


def _probe_audio_meta(audio_path: Path) -> tuple[int, int, int]:
    """Return (sample_rate, channels, sample_count) using wave/ffprobe with safe positive defaults."""
    if audio_path.is_file() and audio_path.suffix.lower() == ".wav":
        try:
            with wave.open(str(audio_path), "rb") as wf:
                sr = max(1, int(wf.getframerate() or 48000))
                ch = max(1, int(wf.getnchannels() or 2))
                nf = max(1, int(wf.getnframes() or sr))
                return sr, ch, nf
        except Exception:  # noqa: BLE001
            pass
    if audio_path.is_file():
        try:
            proc = subprocess.run(
                [
                    "ffprobe", "-v", "error", "-select_streams", "a:0",
                    "-show_entries", "stream=sample_rate,channels,duration:format=duration",
                    "-of", "json", str(audio_path),
                ],
                capture_output=True, text=True, timeout=5, check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                probe_doc = json.loads(proc.stdout) or {}
                streams = probe_doc.get("streams") or []
                fmt_dur = (probe_doc.get("format") or {}).get("duration")
                if streams:
                    st = streams[0]
                    sr = max(1, int(float(st.get("sample_rate") or 48000)))
                    ch = max(1, int(st.get("channels") or 2))
                    raw_dur = st.get("duration")
                    if raw_dur in (None, "", "N/A"):
                        raw_dur = fmt_dur
                    dur = float(raw_dur or 1.0)
                    sc = max(1, int(round(sr * max(0.01, dur))))
                    return sr, ch, sc
        except Exception:  # noqa: BLE001
            pass
    return 48000, 2, 48000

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
            if aid in req_assets and aid not in seen_up and apath:
                up_cand = project / apath
                if up_cand.is_file() and not _reject_symlink_escape(project, up_cand):
                    seen_up.add(aid)
                    upstream.append(_pin(project, up_cand, aid, version=str(asset.get("version") or "1")))
        for clip in (prod.get("batch") or {}).get("clips") or []:
            if not isinstance(clip, dict):
                continue
            for asset in clip.get("assets") or []:
                if not isinstance(asset, dict):
                    continue
                aid = str(asset.get("id") or "")
                apath = str(asset.get("path") or "")
                if aid in req_assets and aid not in seen_up and apath:
                    up_cand = project / apath
                    if up_cand.is_file() and not _reject_symlink_escape(project, up_cand):
                        seen_up.add(aid)
                        upstream.append(_pin(project, up_cand, aid, version=str(asset.get("version") or "1")))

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
                raw_role = str(ext_stem.get("role") or "dialogue").strip()
                norm_role = _STEM_ROLE_MAP.get(raw_role) or _STEM_ROLE_MAP.get(raw_role.lower()) or "DX"
                if sid in req_stems and sid not in seen_stems and apath:
                    audio_file = project / apath
                    if audio_file.is_symlink() or not audio_file.resolve().is_relative_to(project.resolve()) or not audio_file.is_file():
                        continue
                    seen_stems.add(sid)
                    sr, ch, sc = _probe_audio_meta(audio_file)
                    ev_rel = f".post-intake/stem-independence-{sid}.json"
                    ev_file = project / ev_rel
                    ev_file.parent.mkdir(parents=True, exist_ok=True)
                    ev_file.write_text(
                        json.dumps({"stem_id": sid, "role": norm_role, "source_path": apath}, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8",
                    )
                    stems.append({
                        "id": sid,
                        "role": norm_role,
                        "asset": _pin(project, audio_file, sid, version=str(asset.get("version") or ext_stem.get("version") or "1")),
                        "sample_rate": sr,
                        "channels": ch,
                        "sample_count": sc,
                        "origin": "provided_separate",
                        "independence_evidence": _pin(project, ev_file, f"stem-ev-{sid}"),
                    })
    return upstream, stems


# --- DES-63 round 6: post handoff / upscale boundary (warning mode) ---
RESOLUTION_EXCEPTIONS = ("face_closeup", "onscreen_text", "hero", "product_detail", "none")
QUALITY_REVIEW_EXCEPTIONS = ("face_closeup", "onscreen_text")
UPSCALE_METHOD_DISCLOSURE = {
    "lanczos": "lanczos plain resize; no detail recovery (not AI upscale)",
    "ai_remote": "ai_remote requires explicit approval; per-frame AI upscale, temporal flicker possible",
}
_ASPECT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*[:x×/]\s*(\d+(?:\.\d+)?)")
_FPS_RE = re.compile(r"(\d+(?:\.\d+)?)\s*fps", re.IGNORECASE)


def _even(value: float) -> int:
    return max(2, int(round(value / 2.0)) * 2)


def _parse_aspect(value: Any) -> tuple[float, float] | None:
    if isinstance(value, (list, tuple)):
        for item in value:
            parsed = _parse_aspect(item)
            if parsed:
                return parsed
        return None
    if isinstance(value, (int, float)) and value > 0:
        return (float(value), 1.0)
    if isinstance(value, str):
        m = _ASPECT_RE.search(value)
        if m and float(m.group(2)) > 0:
            return (float(m.group(1)), float(m.group(2)))
    return None


def canvas_for_aspect(value: Any) -> tuple[int, int] | None:
    """Delivery canvas for an aspect: short edge 1080, long edge capped at 1920.

    Wider than 16:9 (cinemascope) letterboxes inside a 1920x1080 canvas instead
    of growing to e.g. 2584x1080; taller than 9:16 caps at 1080x1920.
    """
    parsed = _parse_aspect(value)
    if not parsed:
        return None
    aw, ah = parsed
    if aw / ah > 16 / 9:  # cinemascope letterboxes inside the 16:9 delivery canvas
        return (1920, 1080)
    if ah / aw > 16 / 9:  # taller than 9:16 letterboxes inside the vertical canvas
        return (1080, 1920)
    scale = 1080 / min(aw, ah)
    return (_even(aw * scale), _even(ah * scale))


def fit_inside_canvas(src_w: int, src_h: int, canvas_w: int, canvas_h: int) -> tuple[int, int]:
    """Largest even size with the source aspect that fits inside the delivery canvas."""
    scale = min(canvas_w / src_w, canvas_h / src_h)
    return (_even(src_w * scale), _even(src_h * scale))


def _derive_delivery(project: Path, *sources: dict[str, Any] | None) -> dict[str, Any]:
    """Derive delivery aspect/fps from direction-brief, handoff, source-map, board header.

    Returns aspect/fps/canvas possibly None (= unknown); never invents 1920x1080/24fps.
    """
    aspect: Any = None
    fps: float | None = None
    brief = _read_json(project / "00_brief/direction-brief.json") or {}
    candidates: list[dict[str, Any]] = [brief, *[x for x in sources if isinstance(x, dict)]]
    delivery = brief.get("delivery") if isinstance(brief.get("delivery"), dict) else {}
    if delivery:
        candidates.insert(0, delivery)
    for cand in candidates:
        if aspect is None:
            aspect = cand.get("delivery_aspect") or cand.get("aspect_ratio") or cand.get("aspect")
        if fps is None:
            raw = cand.get("fps") or cand.get("frame_rate")
            if isinstance(raw, (int, float)) and raw > 0:
                fps = float(raw)
    axes = brief.get("axes") if isinstance(brief.get("axes"), dict) else {}
    for axis in axes.values():
        if not isinstance(axis, dict):
            continue
        structured = axis.get("structured") if isinstance(axis.get("structured"), dict) else {}
        if aspect is None:
            aspect = structured.get("delivery_aspect") or structured.get("aspect_ratio") or structured.get("aspect")
        if fps is None:
            raw = structured.get("fps") or structured.get("frame_rate")
            if isinstance(raw, (int, float)) and raw > 0:
                fps = float(raw)
        value = str(axis.get("value") or "")
        if aspect is None and _ASPECT_RE.search(value):
            aspect = value
        if fps is None and (m := _FPS_RE.search(value)):
            fps = float(m.group(1))
    canvas = canvas_for_aspect(aspect)
    return {"aspect": aspect, "fps": fps, "canvas": canvas}


def _resolution_exception(*dicts: dict[str, Any]) -> str:
    for d in dicts:
        raw = d.get("resolution_exception")
        if isinstance(raw, str) and raw.strip().lower() in RESOLUTION_EXCEPTIONS:
            return raw.strip().lower()
    return "none"


def build_upscale_plan(
    selections: list[Any],
    *,
    canvas: tuple[int, int] | None,
    batch_clips: list[Any] | None = None,
) -> tuple[dict[str, Any], list[str]]:
    """Pin per-clip upscale instructions for IntakeRequest (not console-only).

    Unknown take resolution goes to unknown_resolution_clips with a warning;
    it is never silently read as "no upscale needed".
    """
    clip_meta = {
        str(c["id"]): c for c in (batch_clips or []) if isinstance(c, dict) and c.get("id")
    }
    clips: list[dict[str, Any]] = []
    unknown: list[str] = []
    warnings: list[str] = []
    seen: set[str] = set()
    for sel in selections:
        if not isinstance(sel, dict):
            continue
        take = sel.get("take") if isinstance(sel.get("take"), dict) else {}
        cid = str(take.get("clip_id") or sel.get("clip_id") or take.get("id") or "")
        if not cid or cid in seen:
            continue
        seen.add(cid)
        w, h = take.get("width"), take.get("height")
        if not (isinstance(w, (int, float)) and isinstance(h, (int, float)) and w > 0 and h > 0):
            unknown.append(cid)
            warnings.append(
                f"{cid}: take resolution unknown (width/height missing); "
                "probe with ffprobe before deciding upscale is unnecessary"
            )
            continue
        sw, sh = int(w), int(h)
        meta = clip_meta.get(cid, {})
        exception = _resolution_exception(take, sel, meta)
        method_raw = str(take.get("upscale_method") or sel.get("upscale_method") or meta.get("upscale_method") or "lanczos").lower()
        method = method_raw if method_raw in UPSCALE_METHOD_DISCLOSURE else "lanczos"
        if method == "ai_remote":
            warnings.append(f"{cid}: upscale method ai_remote requires explicit approval; temporal flicker possible")
        if canvas:
            tw, th = fit_inside_canvas(sw, sh, canvas[0], canvas[1])
            required = tw > sw or th > sh
        else:
            tw = th = None
            required = min(sw, sh) < 1080
            if required:
                warnings.append(f"{cid}: delivery canvas unknown; upscale target not pinned (no 1920x1080 default invented)")
        if not required:
            continue
        clips.append({
            "clip_id": cid,
            "src_w": sw,
            "src_h": sh,
            "target_w": tw,
            "target_h": th,
            "method": method,
            "resolution_exception": exception,
            "quality_review_required": exception in QUALITY_REVIEW_EXCEPTIONS,
        })
    plan = {
        "required": bool(clips),
        "clips": clips,
        "unknown_resolution_clips": unknown,
        "canvas_width": canvas[0] if canvas else None,
        "canvas_height": canvas[1] if canvas else None,
        "warnings": warnings,
    }
    return plan, [c["clip_id"] for c in clips]



def scaffold_post_inputs(
    project: Path,
    *,
    receiver: str = "postproduction-supervisor",
) -> dict[str, str]:
    """Scaffold draft edit-brief/delivery-profile only (DES-63 round 6).

    Drafts are stamped status=draft_unapproved. edit-authority is NEVER
    scaffolded: self-approval (approved_by=<receiver>, zero handoff_digest)
    is fake receipt evidence, so a real approver must supply it. Profile
    canvas/fps are derived from direction-brief/source-map; when derivation
    is impossible they stay null (unknown) instead of inventing 1920x1080/24fps.
    """
    del receiver  # authority is not scaffolded, so no receiver is stamped anywhere
    project = project.resolve()
    deliv_dir = project / "09_delivery"
    deliv_dir.mkdir(parents=True, exist_ok=True)
    created: dict[str, str] = {}

    ledger_data = _read_json(project / "production-ledger.json") or {}
    prod = ledger_data.get("production") if isinstance(ledger_data.get("production"), dict) else ledger_data
    batch = prod.get("batch") if isinstance(prod.get("batch"), dict) else {}
    project_id = str(batch.get("id") or project.name)

    brief_path = _first_existing(project, ("09_delivery/edit-brief.json", "08_post/edit-brief.json", "edit-brief.json"))
    if brief_path is None:
        brief_path = deliv_dir / "edit-brief.json"
        brief_obj = {
            "project_id": project_id,
            "intent": "Assemble accepted production clips into delivery master.",
            "required_assets": [],
            "required_stems": [],
            "bgm_policy": "none",
            "status": "draft_unapproved",
        }
        brief_path.write_text(json.dumps(brief_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        created["edit_brief"] = str(brief_path)

    profile_path = _first_existing(project, ("09_delivery/delivery-profile.json", "08_post/delivery-profile.json", "delivery-profile.json"))
    if profile_path is None:
        profile_path = deliv_dir / "delivery-profile.json"
        source_map = _read_json(project / "production-source-map-v1.json") or {}
        board_header = _read_json(project / "04_board/index-header.json") or {}
        derived = _derive_delivery(project, source_map, board_header)
        canvas = derived["canvas"]
        fps = derived["fps"]
        profile_obj = {
            "id": f"profile-{project_id}",
            "width": canvas[0] if canvas else None,
            "height": canvas[1] if canvas else None,
            "fps": _to_clock_rate(fps),
            "sample_rate": 48000,
            "channels": 2,
            "container": "mp4",
            "video_codec": "h264",
            "audio_codec": "aac",
            "status": "draft_unapproved",
        }
        profile_path.write_text(json.dumps(profile_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        created["delivery_profile"] = str(profile_path)

    return created


def project_pro_to_post(
    project: Path,
    *,
    out_path: Path | None = None,
    allow_draft: bool = False,
    scaffold_missing: bool = False,
) -> tuple[int, dict[str, Any]]:
    project = project.resolve()
    if scaffold_missing:
        scaffold_post_inputs(project)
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
    authority_data = _read_json(authority_path) if authority_path else None
    profile_path = _first_existing(project, ("09_delivery/delivery-profile.json", "08_post/delivery-profile.json", "delivery-profile.json"))
    profile_data = _read_json(profile_path) if profile_path else None
    warnings: list[str] = []
    if brief_data and brief_data.get("status") == "draft_unapproved":
        warnings.append("edit-brief.json is a scaffold draft (status=draft_unapproved); a human must approve/replace it")
    if profile_data and profile_data.get("status") == "draft_unapproved":
        warnings.append("delivery-profile.json is a scaffold draft (status=draft_unapproved); a human must approve/replace it")
    if profile_data and not (isinstance(profile_data.get("width"), (int, float)) and isinstance(profile_data.get("height"), (int, float))):
        warnings.append("delivery-profile canvas unknown (width/height null); choose a delivery canvas instead of assuming 1920x1080")
    if profile_data and not _is_valid_fps(profile_data.get("fps")):
        warnings.append("delivery-profile fps unknown (null); choose fps instead of assuming 24")
    authority_rejected = bool(authority_data) and (
        authority_data.get("status") == "draft_unapproved"
        or set(str(authority_data.get("handoff_digest") or "")) == {"0"}
    )
    if authority_rejected:
        warnings.append("edit-authority.json rejected: draft_unapproved/zero handoff_digest is not approval evidence")

    audio_path = (
        (handoff_data.get("audio_path") if handoff_data else None)
        or source_map.get("audio_path")
        or board_header.get("audio_path")
        or "native"
    )
    if audio_path not in ("native", "separate", "hybrid"):
        audio_path = "native"

    clip_audio_paths: list[dict[str, Any]] = []
    if handoff_data and isinstance(handoff_data.get("clip_audio_paths"), list) and handoff_data["clip_audio_paths"]:
        clip_audio_paths = list(handoff_data["clip_audio_paths"])
    else:
        for clip in clips:
            if not isinstance(clip, dict) or not clip.get("id"):
                continue
            cut_ap = clip.get("cut_audio_path")
            if cut_ap not in ("native", "separate", "silent"):
                raw_clip_ap = clip.get("audio_path")
                cut_ap = raw_clip_ap if raw_clip_ap in ("native", "separate") else ("native" if audio_path == "native" else "separate")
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
    if authority_path is None or authority_rejected:
        missing.append("edit-authority.json")
    if profile_path is None:
        missing.append("delivery-profile.json")

    upstream, stems = _resolve_upstream_and_stems(project, brief_data, prod)
    seen_stem_ids = {str(s["id"]) for s in stems if isinstance(s, dict) and s.get("id")}
    generated_audio_stems: list[dict[str, Any]] = []
    gen_stems_doc = _read_json(project / "07_takes/audio_stems/generated-audio-stems-v1.json") or {}
    gen_stems_map = gen_stems_doc.get("stems") if isinstance(gen_stems_doc.get("stems"), dict) else {}
    for sid, info in sorted(gen_stems_map.items()):
        if not isinstance(info, dict):
            continue
        rel = str(info.get("path") or "").strip()
        if not rel:
            continue
        audio_file = project / rel
        if audio_file.is_symlink() or not audio_file.resolve().is_relative_to(project.resolve()) or not audio_file.is_file():
            warnings.append(f"Wave 2 stem path missing, symlinked, or outside project root: {rel}")
            continue
        raw_sid = str(info.get("stem_id") or sid)
        stem_id = re.sub(r"[^A-Za-z0-9_.-]+", "_", raw_sid).strip("._") or "stem"
        expected_sha = str(info.get("sha256") or "").strip().lower()
        actual_sha = _sha256_file(audio_file)
        if expected_sha and actual_sha != expected_sha:
            missing.append(f"wave2_stem_sha_mismatch:{stem_id}")
            warnings.append(f"Wave 2 stem {stem_id} SHA-256 mismatch ({actual_sha[:12]} != {expected_sha[:12]})")
            continue
        raw_role = str(info.get("role") or "MIX").strip()
        norm_role = _STEM_ROLE_MAP.get(raw_role) or _STEM_ROLE_MAP.get(raw_role.lower()) or "MIX"
        generated_audio_stems.append({**info, "stem_id": stem_id, "role": norm_role, "path": rel})
        if stem_id in seen_stem_ids:
            continue
        seen_stem_ids.add(stem_id)
        sr, ch, sc = _probe_audio_meta(audio_file)
        ev_rel = f".post-intake/stem-independence-{stem_id}.json"
        ev_file = (project / ev_rel).resolve()
        if not ev_file.is_relative_to(project):
            continue
        ev_file.parent.mkdir(parents=True, exist_ok=True)
        ev_file.write_text(
            json.dumps(
                {
                    "stem_id": stem_id,
                    "role": norm_role,
                    "source_path": rel,
                    "origin": str(info.get("origin") or "generated_wave2"),
                    "provider": info.get("provider"),
                },
                ensure_ascii=False,
                indent=2,
            ) + "\n",
            encoding="utf-8",
        )
        stems.append({
            "id": stem_id,
            "role": norm_role,
            "asset": _pin(project, audio_file, stem_id, version="1"),
            "sample_rate": sr,
            "channels": ch,
            "sample_count": sc,
            "origin": "provided_separate",
            "independence_evidence": _pin(project, ev_file, f"stem-ev-{stem_id}"),
        })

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

    genre_context = (
        (handoff_data or {}).get("genre_context")
        or batch.get("genre_context")
        or source_map.get("genre_context")
    )
    if genre_context is None and (project / "00_brief/GPR.json").is_file():
        from genre_crosswalk import resolve_genre_context
        genre_context = resolve_genre_context(_read_json(project / "00_brief/GPR.json"))

    selections = (handoff_data.get("selections") if isinstance(handoff_data, dict) else None) or prod.get("selections") or []
    canvas: tuple[int, int] | None = None
    if profile_data and isinstance(profile_data.get("width"), (int, float)) and isinstance(profile_data.get("height"), (int, float)):
        canvas = (int(profile_data["width"]), int(profile_data["height"]))
    if canvas is None:
        canvas = _derive_delivery(project, handoff_data, source_map, board_header)["canvas"]
    upscale_plan, low_res_clips = build_upscale_plan(selections, canvas=canvas, batch_clips=clips)
    warnings.extend(upscale_plan["warnings"])

    # DES-76: Auto-extract unreferenced native character voices for reuse / Fish Audio narration
    extracted_voices: dict[str, Any] | None = None
    existing_ev = _read_json(project / "07_takes/extracted_voices/extracted-character-voices-v1.json")
    if existing_ev and isinstance(existing_ev.get("characters"), dict):
        extracted_voices = existing_ev
    elif (project / "07_takes").is_dir() or prod.get("selections"):
        try:
            scripts_dir = str(Path(__file__).resolve().parent)
            if scripts_dir not in sys.path:
                sys.path.insert(0, scripts_dir)
            import extract_character_voices as ecv  # noqa: PLC0415
            ev_res = ecv.extract_for_project(project)
            if ev_res.get("characters") or ev_res.get("rejected_silent"):
                extracted_voices = ev_res
        except Exception as exc:
            warnings.append(f"extract_for_project failed: {exc}")
            extracted_voices = None

    assembled_np = _read_json(project / "06_prompt/narration-plan-v1.json")
    ho_np = (handoff_data or {}).get("narration_plan") if isinstance((handoff_data or {}).get("narration_plan"), dict) else None
    sm_np = source_map.get("narration_plan") if isinstance(source_map.get("narration_plan"), dict) else None
    if isinstance(ho_np, dict) and ho_np.get("segments"):
        raw_nar_plan: Any = ho_np
    elif isinstance(assembled_np, dict) and assembled_np.get("segments"):
        raw_nar_plan = assembled_np
    else:
        raw_nar_plan = sm_np or assembled_np or ho_np or board_header.get("narration")

    narration_plan: dict[str, Any] | None = dict(raw_nar_plan) if isinstance(raw_nar_plan, dict) else None
    if narration_plan is not None and isinstance(narration_plan.get("segments"), list):
        ev_chars = (extracted_voices or {}).get("characters") or {}
        patched_segs: list[dict[str, Any]] = []
        for seg in narration_plan["segments"]:
            if not isinstance(seg, dict):
                continue
            s_copy = dict(seg)
            vr = s_copy.get("voice_ref")
            if isinstance(vr, str) and re.match(r"^\s*none\s*(\(.*\))?\s*$", vr, re.I):
                s_copy["voice_ref"] = None
            cid = s_copy.get("character_voice_id")
            if not cid and isinstance(s_copy.get("speaker"), str):
                m_c = re.search(r"(CHR-\d+)", s_copy["speaker"])
                if m_c:
                    cid = m_c.group(1)
            if cid and cid in ev_chars and not s_copy.get("voice_ref"):
                c_ev = ev_chars[cid]
                if isinstance(c_ev, dict) and c_ev.get("ready_for_fish_audio_clone") is True:
                    s_copy["character_voice_id"] = cid
                    s_copy["voice_ref"] = c_ev["canonical_wav"]
                    s_copy["voice_ref_sha256"] = c_ev["sha256"]
                    s_copy["backend"] = "fish-audio"
                    s_copy["mode"] = "voice_clone"
            patched_segs.append(s_copy)
        narration_plan["segments"] = patched_segs

    # DES-104: attach serial Previously-On / Next-Episode teaser packaging handoff when narrative graph exists
    serial_handoff: dict[str, Any] | None = None
    try:
        pre_scripts = str(Path(__file__).resolve().parents[1] / "video-preproduction-skills" / "scripts")
        if pre_scripts not in sys.path:
            sys.path.insert(0, pre_scripts)
        import narrative_arc_engine as _nae  # noqa: PLC0415

        _sh = _nae.export_post_handoff(project, write=False)
        if _sh.get("present") and _sh.get("ok"):
            serial_handoff = _sh
    except Exception:
        serial_handoff = None

    projected: dict[str, Any] = {
        "project_id": str(batch.get("id") or project.name),
        "snapshot": snapshot_pin,
        "handoff": _pin(project, handoff_path, "production-handoff") if handoff_path else None,
        "schema": schema_pin,
        "brief": _pin(project, brief_path, "edit-brief") if brief_path else None,
        "authority": _pin(project, authority_path, "edit-authority") if (authority_path and not authority_rejected) else None,
        "profile": _pin(project, profile_path, "delivery-profile") if profile_path else None,
        "upstream": upstream,
        "stems": stems,
        "audio_path": audio_path,
        "clip_audio_paths": clip_audio_paths,
        "post_deferred_cues": deferred_cues,
        "delivery_aspect": delivery_aspect,
        "vertical_mode": vertical_mode,
        "upscale_plan": upscale_plan,
        **({"serial_packaging_handoff": serial_handoff} if serial_handoff else {}),
    }

    target = out_path or (project / "post-intake-request-v1.json")
    stem_authority_patch: dict[str, Any] | None = None
    if generated_audio_stems:
        auth_asset_keys = {
            (a.get("path"), a.get("sha256"))
            for a in (authority_data.get("assets") or [])
            if isinstance(a, dict)
        } if isinstance(authority_data, dict) else set()
        grant_asset_keys = {
            (g.get("asset", {}).get("path"), g.get("asset", {}).get("sha256"))
            for g in (authority_data.get("audio_grants") or [])
            if isinstance(g, dict) and isinstance(g.get("asset"), dict)
        } if isinstance(authority_data, dict) else set()
        ungranted = [
            s for s in stems
            if s.get("id") in {g["stem_id"] for g in generated_audio_stems}
            and (s["asset"]["path"], s["asset"]["sha256"]) not in (auth_asset_keys | grant_asset_keys)
        ]
        if ungranted:
            stem_authority_patch = {
                "format": "edit-authority-stems-patch/1",
                "status": "draft_unapproved",
                "note": "Merge into edit-authority.json ONLY after a real approver verifies stem independence and rights; never self-approve.",
                "assets_to_add": [
                    pin for s in ungranted for pin in (s["asset"], s["independence_evidence"])
                ],
                "suggested_audio_grants": [
                    {
                        "id": f"GRANT-{s['id']}",
                        "stem_id": s["id"],
                        "role": s["role"],
                        "asset": s["asset"],
                        "license_evidence": s["independence_evidence"],
                        "content_id_status": "unknown" if s["role"] == "MX" else "clear",
                        "rights_status": "unverified",
                    }
                    for s in ungranted
                ],
            }
            if "ungranted_wave2_stems" not in missing:
                missing.append("ungranted_wave2_stems")
            warnings.append(
                f"{len(ungranted)} auto-packed Wave 2 stem(s) are not yet pinned in edit-authority.json; "
                "review 09_delivery/edit-authority.stems-patch.json before running intake"
            )
            deliv_dir = project / "09_delivery"
            deliv_dir.mkdir(parents=True, exist_ok=True)
            (deliv_dir / "edit-authority.stems-patch.json").write_text(
                json.dumps(stem_authority_patch, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )

    if not missing or allow_draft:
        target.write_text(json.dumps(projected, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if genre_context is not None:
            (project / "genre-context-v1.json").write_text(
                json.dumps(genre_context, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
        if narration_plan is not None and narration_plan.get("segments"):
            deliv_dir = project / "09_delivery"
            deliv_dir.mkdir(parents=True, exist_ok=True)
            (deliv_dir / "narration-plan-v1.json").write_text(
                json.dumps(narration_plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
        mx_stems = [s for s in generated_audio_stems if s.get("role") == "MX"]
        has_cue_sheet = _first_existing(project, ("09_delivery/cue-sheet.json", "08_post/cue-sheet.json")) is not None
        if mx_stems and not has_cue_sheet:
            deliv_dir = project / "09_delivery"
            deliv_dir.mkdir(parents=True, exist_ok=True)
            draft_cs = {
                "format": "cue-sheet-draft/1",
                "status": "draft_unapproved",
                "promote_to": "post-cuesheet/1",
                "promotion_note": "Add project_id, timeline_id, timeline_digest, Pin source/license_evidence, and verify rights/Content ID before intake.",
                "cues": [
                    {
                        "stem_id": s["stem_id"],
                        "cue_id": s.get("cue_id") or s["stem_id"],
                        "role": s["role"],
                        "path": s["path"],
                        "sha256": s.get("sha256"),
                        "duration_s": s.get("duration_s"),
                        "provider": s["provider"],
                        "rights_status": "unverified",
                        "content_id_status": "unknown",
                    }
                    for s in mx_stems
                ],
            }
            (deliv_dir / "cue-sheet.draft.json").write_text(
                json.dumps(draft_cs, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )

    upscale_required = bool(upscale_plan["required"])

    result = {
        "ready": len(missing) == 0,
        "missing": missing,
        "out_path": str(target) if (not missing or allow_draft) else None,
        "audio_path": audio_path,
        "clip_audio_paths_count": len(clip_audio_paths),
        "post_deferred_cues_count": len(deferred_cues),
        "delivery_aspect": delivery_aspect,
        "vertical_mode": vertical_mode,
        "upscale_required": upscale_required,
        "upscale_target": "1080p",
        "low_res_clips": low_res_clips,
        "upscale_plan": upscale_plan,
        "warnings": warnings,
        "narration_plan": narration_plan,
        "extracted_character_voices": extracted_voices,
        "generated_audio_stems": generated_audio_stems,
        "stem_authority_patch": stem_authority_patch,
        "genre_context": genre_context,
        "request": projected,
    }
    return (0 if not missing else 1), result


def apply_stems_patch(project: Path, *, approved_by: str) -> dict[str, Any]:
    """Merge 09_delivery/edit-authority.stems-patch.json into edit-authority.json upon explicit approval (DES-88)."""
    root = project.resolve()
    if not approved_by.strip():
        raise ValueError("apply_stems_patch requires non-empty --approved-by")
    patch_path = root / "09_delivery" / "edit-authority.stems-patch.json"
    auth_path = root / "09_delivery" / "edit-authority.json"
    if not patch_path.is_file():
        return {"ok": False, "error": "missing edit-authority.stems-patch.json"}
    if not auth_path.is_file():
        return {"ok": False, "error": "missing edit-authority.json"}
    patch = _read_json(patch_path) or {}
    auth = _read_json(auth_path) or {}
    existing = list(auth.get("allowed_pins") or [])
    seen = {json.dumps(x, sort_keys=True) for x in existing}
    added = 0
    for pin in patch.get("add_allowed_pins") or patch.get("allowed_pins") or []:
        key = json.dumps(pin, sort_keys=True)
        if key not in seen:
            existing.append(pin)
            seen.add(key)
            added += 1
    auth["allowed_pins"] = existing
    auth["stems_patch_approved_by"] = approved_by.strip()
    auth_path.write_text(json.dumps(auth, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"ok": True, "added_pins": added, "authority_path": str(auth_path)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True, help="Project directory")
    parser.add_argument("--out", type=Path, default=None, help="Output IntakeRequest JSON path")
    parser.add_argument("--draft", action="store_true", help="Write draft JSON even if post handoff pins are missing")
    parser.add_argument("--scaffold-missing", action="store_true", help="Scaffold draft edit-brief/delivery-profile JSONs (never edit-authority)")
    parser.add_argument("--apply-stems-patch", action="store_true", help="Merge edit-authority.stems-patch.json into edit-authority.json")
    parser.add_argument("--approved-by", default="", help="Approver name required with --apply-stems-patch")
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args(argv)

    if args.apply_stems_patch:
        res = apply_stems_patch(args.project, approved_by=args.approved_by)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1

    code, payload = project_pro_to_post(
        args.project,
        out_path=args.out,
        allow_draft=args.draft,
        scaffold_missing=args.scaffold_missing,
    )
    if args.as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"project_pro_to_post: ready={payload.get('ready')} missing={payload.get('missing')}")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
