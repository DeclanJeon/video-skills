"""Proxy (540x960) & Master (1080x1920) compositor, delta patching, and reusable style-pack export/apply."""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from motion_kit import forced_captions  # noqa: E402
import post_engine_bridge as _post_bridge  # noqa: E402,F401  (DES-85 canonical post bridge)
from . import refuse  # noqa: E402
from .forensics import probe_video_meta  # noqa: E402
from .edit_pipeline import validate_pipeline  # noqa: E402
from .schemas import CARD_ID_RE, compute_canonical_sha256, validate_style_lock  # noqa: E402


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _build_vignette_png(out_png: Path, width: int, height: int) -> Path:
    """Create a smooth top+bottom dark gradient overlay PNG for 9:16 editorial contrast."""
    out_png.parent.mkdir(parents=True, exist_ok=True)
    im = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    top_h = int(height * 0.22)
    bot_h = int(height * 0.28)
    for y in range(top_h):
        alpha = int(175 * (1.0 - y / max(1, top_h)) ** 1.4)
        draw.line([(0, y), (width, y)], fill=(8, 10, 14, alpha))
    for dy in range(bot_h):
        y = height - 1 - dy
        alpha = int(205 * (1.0 - dy / max(1, bot_h)) ** 1.3)
        draw.line([(0, y), (width, y)], fill=(8, 10, 14, alpha))
    im.save(out_png, "PNG")
    return out_png


def _load_captions_pages(project_dir: Path, edit_spec: dict[str, Any]) -> list[dict[str, Any]]:
    explicit = edit_spec.get("captions") or []
    if explicit:
        return explicit
    words_path = project_dir / "analysis" / "transcript.words.json"
    if not words_path.is_file():
        return []
    data = _load_json(words_path)
    words = data.get("words") or []
    if not words:
        return []
    pages: list[dict[str, Any]] = []
    chunk: list[dict[str, Any]] = []
    for w in words:
        chunk.append(w)
        if len(chunk) >= 4 or str(w.get("word", "")).endswith((".", "?", "!")):
            text = " ".join(str(x.get("word", "")).strip() for x in chunk if str(x.get("word", "")).strip())
            if text:
                pages.append({
                    "start": float(chunk[0]["start"]),
                    "end": float(chunk[-1]["end"]),
                    "lines": forced_captions.wrap_text(text, max_chars=20, max_lines=2),
                })
            chunk = []
    if chunk:
        text = " ".join(str(x.get("word", "")).strip() for x in chunk if str(x.get("word", "")).strip())
        if text:
            pages.append({
                "start": float(chunk[0]["start"]),
                "end": float(chunk[-1]["end"]),
                "lines": forced_captions.wrap_text(text, max_chars=20, max_lines=2),
            })
    return pages


def _resolve_render_params(style_lock: dict[str, Any], edit_spec: dict[str, Any]) -> dict[str, Any]:
    """Resolve live render parameters by replaying sorted part_overrides without mutating style_lock."""
    resolved: dict[str, Any] = {
        "crop_x_ratio": max(0.1, min(0.9, float(edit_spec.get("crop_x_ratio") or 0.5))),
        "caption_lead_frames": int(style_lock.get("caption_lead_frames", -3)),
        "kinetic_pop": True,
        "font_size_scale": 1.0,
        "margin_v_proxy": 110,
        "margin_v_master": 220,
        "accent_words": list(edit_spec.get("accent_words") or []),
        "bgm_duck_db": -16.0,
        "target_lufs": -15.0,
    }
    deltas: list[tuple[int, str, dict[str, Any]]] = []
    for part_id, entries in (edit_spec.get("part_overrides") or {}).items():
        if not isinstance(entries, list):
            continue
        for item in entries:
            if isinstance(item, dict) and isinstance(item.get("params"), dict):
                deltas.append((int(item.get("revision") or 0), str(part_id), item["params"]))
    deltas.sort(key=lambda x: x[0])

    for _rev, pid, params in deltas:
        prefix = pid[:2]
        if prefix == "FR" and "crop_x_ratio" in params:
            resolved["crop_x_ratio"] = max(0.1, min(0.9, float(params["crop_x_ratio"])))
        if prefix == "TM":
            if "lead_frames" in params:
                resolved["caption_lead_frames"] = int(params["lead_frames"])
            elif "caption_lead_frames" in params:
                resolved["caption_lead_frames"] = int(params["caption_lead_frames"])
            if "kinetic_pop" in params:
                resolved["kinetic_pop"] = bool(params["kinetic_pop"])
        if prefix == "TY":
            if "font_size_scale" in params:
                resolved["font_size_scale"] = max(0.6, min(1.6, float(params["font_size_scale"])))
            if "margin_v_proxy" in params:
                resolved["margin_v_proxy"] = int(params["margin_v_proxy"])
            if "margin_v_master" in params:
                resolved["margin_v_master"] = int(params["margin_v_master"])
            if isinstance(params.get("accent_words"), list):
                resolved["accent_words"] = [str(w) for w in params["accent_words"] if str(w).strip()]
        if prefix == "SD":
            if "bgm_duck_db" in params:
                resolved["bgm_duck_db"] = float(params["bgm_duck_db"])
            if "target_lufs" in params:
                resolved["target_lufs"] = float(params["target_lufs"])
        # Allow explicit accent_words override even from TM* patch convenience
        if prefix == "TM" and isinstance(params.get("accent_words"), list):
            resolved["accent_words"] = [str(w) for w in params["accent_words"] if str(w).strip()]
    return resolved


def _resolve_project_file(project_dir: Path, raw_path: str) -> Path:
    p = Path(raw_path)
    return p if p.is_absolute() else (project_dir / p)


def render_branded(
    project_dir: Path,
    *,
    mode: str = "proxy",
    allow_skip_proxy: bool = False,
    waiver_reason: str = "",
) -> dict[str, Any]:
    if mode not in ("proxy", "master"):
        refuse(f"render refused: mode must be 'proxy' or 'master', got '{mode}'")

    project_dir = Path(project_dir)
    lock_path = project_dir / "style_lock.json"
    spec_path = project_dir / "edit-spec.json"
    if not lock_path.is_file():
        refuse("render refused: style_lock.json missing — run human curation `lock` first")
    if not spec_path.is_file():
        refuse("render refused: edit-spec.json missing — run `lock` first")

    style_lock = _load_json(lock_path)
    lock_errs = validate_style_lock(style_lock)
    if lock_errs:
        refuse(f"render refused: invalid style_lock.json: {lock_errs}")

    edit_spec = _load_json(spec_path)
    if edit_spec.get("style_lock_sha256") != style_lock["sha256"]:
        refuse("render refused: edit-spec.json style_lock_sha256 mismatch (style regression guard)")

    pipeline_gate = validate_pipeline(project_dir, mode=mode)
    if not pipeline_gate["ok"]:
        refuse("render refused: creator pipeline gate failed: " + "; ".join(pipeline_gate["errors"]))

    source_video = Path(str(edit_spec.get("source_video") or ""))
    if not source_video.is_file():
        refuse(f"render refused: source_video not found: {source_video}")

    renders_dir = project_dir / "renders"
    renders_dir.mkdir(parents=True, exist_ok=True)
    rev = int(edit_spec.get("revision") or style_lock["revision"])

    if mode == "master":
        proxy_receipt_path = renders_dir / "proxy-receipt.json"
        if not proxy_receipt_path.is_file():
            if not (allow_skip_proxy and waiver_reason.strip()):
                refuse(
                    "render refused: 540x960 proxy render required before 1080x1920 master "
                    "(or pass --allow-skip-proxy --waiver-reason)"
                )
        else:
            proxy_receipt = _load_json(proxy_receipt_path)
            if int(proxy_receipt.get("revision") or -1) != rev and not (allow_skip_proxy and waiver_reason.strip()):
                refuse(
                    f"render refused: proxy receipt revision {proxy_receipt.get('revision')} != current {rev}; "
                    "re-render proxy after patch before master"
                )

    width, height = (540, 960) if mode == "proxy" else (1080, 1920)
    crf = "26" if mode == "proxy" else "14"
    preset = "ultrafast" if mode == "proxy" else "medium"
    a_br = "128k" if mode == "proxy" else "192k"

    meta = probe_video_meta(source_video)
    src_w = max(1, int(meta["width"]))
    src_h = max(1, int(meta["height"]))
    has_audio = bool(meta["has_audio"])
    resolved = _resolve_render_params(style_lock, edit_spec)
    crop_x_ratio = float(resolved["crop_x_ratio"])

    cmd: list[str] = ["ffmpeg", "-y", "-i", str(source_video)]
    next_idx = 1
    filter_parts: list[str] = []

    # 1) A-roll segments or target_duration_s trimming
    segments = edit_spec.get("segments") or []
    if segments:
        v_segs: list[str] = []
        a_segs: list[str] = []
        effective_dur = 0.0
        for idx, seg in enumerate(segments):
            s = float(seg["start"])
            e = float(seg["end"])
            if s < 0 or e <= s:
                refuse(f"render refused: invalid segment[{idx}] [{s}, {e}]")
            effective_dur += (e - s)
            filter_parts.append(f"[0:v]trim=start={s:.3f}:end={e:.3f},setpts=PTS-STARTPTS[vs{idx}]")
            v_segs.append(f"[vs{idx}]")
            if has_audio:
                filter_parts.append(f"[0:a]atrim=start={s:.3f}:end={e:.3f},asetpts=PTS-STARTPTS[as{idx}]")
                a_segs.append(f"[as{idx}]")
        if has_audio:
            interleaved = "".join(f"{v}{a}" for v, a in zip(v_segs, a_segs))
            filter_parts.append(f"{interleaved}concat=n={len(segments)}:v=1:a=1[v_cut][a_base]")
        else:
            filter_parts.append(f"{''.join(v_segs)}concat=n={len(segments)}:v=1:a=0[v_cut]")
    elif edit_spec.get("target_duration_s") and float(edit_spec["target_duration_s"]) < float(meta["duration_s"]) - 0.05:
        td = float(edit_spec["target_duration_s"])
        if td <= 0:
            refuse(f"render refused: target_duration_s must be > 0, got {td}")
        effective_dur = td
        filter_parts.append(f"[0:v]trim=0:{td:.3f},setpts=PTS-STARTPTS[v_cut]")
        if has_audio:
            filter_parts.append(f"[0:a]atrim=0:{td:.3f},asetpts=PTS-STARTPTS[a_base]")
    else:
        effective_dur = max(0.1, float(meta["duration_s"]))
        filter_parts.append("[0:v]null[v_cut]")
        if has_audio:
            filter_parts.append("[0:a]anull[a_base]")

    # 2) Scale-to-cover 9:16 then crop around speaker crop_x_ratio
    target_ar = width / height
    src_ar = src_w / src_h
    if src_ar >= target_ar:
        scale_filter = f"scale=-2:{height}"
        scaled_w = int(round(src_w * (height / src_h)))
        x_off = max(0, min(max(0, scaled_w - width), int(round(scaled_w * crop_x_ratio - width / 2.0))))
        crop_filter = f"crop={width}:{height}:{x_off}:0"
    else:
        scale_filter = f"scale={width}:-2"
        scaled_h = int(round(src_h * (width / src_w)))
        y_off = max(0, min(max(0, scaled_h - height), int(round((scaled_h - height) * 0.35))))
        crop_filter = f"crop={width}:{height}:0:{y_off}"

    filter_parts.append(f"[v_cut]{scale_filter},{crop_filter},fps=30,format=yuv420p[base]")
    cur_label = "base"

    # 3) B-roll overlays (before vignette & ASS captions so text legibility stays protected)
    image_exts = {".png", ".jpg", ".jpeg", ".webp"}
    for idx, ov in enumerate(edit_spec.get("broll_overlays") or []):
        raw_p = str(ov.get("path") or "").strip()
        if not raw_p:
            refuse(f"render refused: broll_overlays[{idx}] missing path")
        bpath = _resolve_project_file(project_dir, raw_p)
        if not bpath.is_file():
            refuse(f"render refused: broll overlay not found: {bpath}")
        bs = float(ov.get("start", 0.0))
        be = float(ov.get("end", 0.0))
        if bs < 0 or be <= bs:
            refuse(f"render refused: invalid broll_overlays[{idx}] range [{bs}, {be}]")
        b_idx = next_idx
        next_idx += 1
        if bpath.suffix.lower() in image_exts:
            cmd.extend(["-loop", "1", "-t", f"{effective_dur:.3f}", "-i", str(bpath)])
        else:
            cmd.extend(["-stream_loop", "-1", "-t", f"{effective_dur:.3f}", "-i", str(bpath)])
        ov_mode = str(ov.get("mode") or "inset")
        if ov_mode == "fullscreen":
            filter_parts.append(
                f"[{b_idx}:v]scale={width}:{height}:force_original_aspect_ratio=increase,"
                f"crop={width}:{height},format=rgba[br_{idx}]"
            )
            filter_parts.append(
                f"[{cur_label}][br_{idx}]overlay=0:0:enable='between(t,{bs:.3f},{be:.3f})':eof_action=pass[v_br_{idx}]"
            )
        else:
            box_w = max(64, int(round(width * float(ov.get("width_ratio") or 0.88))) // 2 * 2)
            box_h = max(64, int(round(height * 0.45)) // 2 * 2)
            y_pos = int(round(height * 0.24))
            filter_parts.append(
                f"[{b_idx}:v]scale={box_w}:{box_h}:force_original_aspect_ratio=decrease,format=rgba[br_{idx}]"
            )
            filter_parts.append(
                f"[{cur_label}][br_{idx}]overlay=(W-w)/2:{y_pos}:enable='between(t,{bs:.3f},{be:.3f})':eof_action=pass[v_br_{idx}]"
            )
        cur_label = f"v_br_{idx}"

    # 4) Top/bottom editorial vignette
    if style_lock.get("gradient_vignette"):
        vig_png = _build_vignette_png(renders_dir / f"vignette_{width}x{height}.png", width, height)
        v_idx = next_idx
        next_idx += 1
        cmd.extend(["-i", str(vig_png)])
        filter_parts.append(f"[{cur_label}][{v_idx}:v]overlay=0:0:format=auto[v_vig]")
        cur_label = "v_vig"

    # 5) Captions (ASS with lead_frames + kinetic_pop + resolved accent_words)
    pages = _load_captions_pages(project_dir, edit_spec)
    if pages:
        ass_path = renders_dir / f"captions_{mode}.ass"
        base_font = 34 if mode == "proxy" else 68
        font_sz = max(20, int(round(base_font * float(resolved["font_size_scale"]))))
        margin_v = int(resolved["margin_v_proxy"] if mode == "proxy" else resolved["margin_v_master"])
        forced_captions.export_ass(
            pages,
            ass_path,
            play_res=(width, height),
            font_name=str(style_lock.get("font_family") or "NanumSquare Neo Bold"),
            font_size=font_sz,
            margin_v=margin_v,
            scrim=True,
            accent_words=resolved["accent_words"] or None,
            lead_frames=int(resolved["caption_lead_frames"]),
            fps=30.0,
            primary_hex=str(style_lock.get("primary_hex")),
            accent_hex=str(style_lock.get("accent_hex")),
            kinetic_pop=bool(resolved["kinetic_pop"]),
        )
        escaped_ass = str(ass_path).replace("\\", "\\\\").replace(":", "\\:")
        filter_parts.append(f"[{cur_label}]ass='{escaped_ass}'[v_out]")
        cur_label = "v_out"

    # 6) BGM mixing (AP-MUS gate + sidechaincompress ducking + master loudness)
    bgm = edit_spec.get("bgm")
    map_audio_label: str | None = None
    if bgm is not None:
        if not isinstance(bgm, dict) or bgm.get("approved") is not True:
            refuse("render refused: bgm requires approved=true (AP-MUS gate)")
        raw_bgm = str(bgm.get("path") or "").strip()
        bgm_path = _resolve_project_file(project_dir, raw_bgm) if raw_bgm else Path("")
        if not raw_bgm or not bgm_path.is_file():
            refuse(f"render refused: bgm file not found: {bgm_path}")
        bgm_idx = next_idx
        next_idx += 1
        cmd.extend(["-stream_loop", "-1", "-i", str(bgm_path)])
        duck_db = float(bgm.get("volume_db", resolved["bgm_duck_db"]))
        use_duck = bool(bgm.get("ducking", True))
        if has_audio:
            filter_parts.append("[a_base]asplit=2[a_voice][a_sc]")
            filter_parts.append(f"[{bgm_idx}:a]atrim=0:{effective_dur:.3f},asetpts=PTS-STARTPTS,volume={duck_db:.2f}dB[bgm_lvl]")
            if use_duck:
                filter_parts.append("[bgm_lvl][a_sc]sidechaincompress=threshold=0.03:ratio=4:attack=25:release=250[bgm_duck]")
            else:
                filter_parts.append("[bgm_lvl]anull[bgm_duck]")
            filter_parts.append("[a_voice][bgm_duck]amix=inputs=2:duration=first:dropout_transition=2:normalize=0[a_mix]")
        else:
            filter_parts.append(f"[{bgm_idx}:a]atrim=0:{effective_dur:.3f},asetpts=PTS-STARTPTS,volume={duck_db:.2f}dB[a_mix]")
        if mode == "master":
            t_lufs = float(resolved["target_lufs"])
            filter_parts.append(f"[a_mix]loudnorm=I={t_lufs:.1f}:TP=-1.5:LRA=11,alimiter=limit=0.82:level=false[a_out]")
        else:
            filter_parts.append("[a_mix]anull[a_out]")
        map_audio_label = "[a_out]"
    elif has_audio:
        if mode == "master":
            filter_parts.append("[a_base]alimiter=limit=0.82:level=false[a_out]")
        else:
            filter_parts.append("[a_base]anull[a_out]")
        map_audio_label = "[a_out]"

    out_mp4 = renders_dir / f"{mode}-r{rev}.mp4"
    cmd.extend(["-filter_complex", ";".join(filter_parts), "-map", f"[{cur_label}]"])
    if map_audio_label:
        cmd.extend(["-map", map_audio_label, "-c:a", "aac", "-b:a", a_br])
    else:
        cmd.append("-an")

    cmd.extend([
        "-c:v", "libx264", "-preset", preset, "-crf", crf,
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        str(out_mp4),
    ])

    done = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    if done.returncode != 0 or not out_mp4.is_file():
        raise RuntimeError(f"ffmpeg {mode} render failed: {done.stderr[-400:]}")

    non_silent_ok: bool | None = None
    if map_audio_label:
        nsv = _post_bridge.check_non_silent(out_mp4)
        non_silent_ok = bool(nsv.get("ok"))
        if not non_silent_ok:
            out_mp4.unlink(missing_ok=True)
            raise RuntimeError(f"branded_shorts render produced silent audio (DES-76): {nsv}")

    out_meta = probe_video_meta(out_mp4)
    receipt = {
        "version": 1,
        "mode": mode,
        "revision": rev,
        "rendered_at": _now(),
        "output_video": str(out_mp4),
        "width": out_meta["width"],
        "height": out_meta["height"],
        "duration_s": out_meta["duration_s"],
        "style_lock_sha256": style_lock["sha256"],
        "sha256": _sha256(out_mp4),
        "non_silent_ok": non_silent_ok,
        "applied_overrides": resolved,
        "waiver_reason": waiver_reason if (mode == "master" and allow_skip_proxy) else None,
    }
    (renders_dir / f"{mode}-receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"ok": True, **receipt}


def patch_spec(
    project_dir: Path,
    *,
    part_id: str,
    start_s: float,
    end_s: float,
    note: str,
    params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if not CARD_ID_RE.fullmatch(part_id):
        refuse(f"patch refused: invalid part_id '{part_id}'")
    if start_s < 0 or end_s <= start_s:
        refuse(f"patch refused: invalid time range [{start_s}, {end_s}]")
    if not note.strip():
        refuse("patch refused: non-empty --note required")

    project_dir = Path(project_dir)
    lock_path = project_dir / "style_lock.json"
    spec_path = project_dir / "edit-spec.json"
    if not lock_path.is_file() or not spec_path.is_file():
        refuse("patch refused: style_lock.json and edit-spec.json required")

    style_lock = _load_json(lock_path)
    edit_spec = _load_json(spec_path)
    new_rev = int(edit_spec.get("revision") or 1) + 1
    edit_spec["revision"] = new_rev

    overrides = edit_spec.setdefault("part_overrides", {})
    part_list = overrides.setdefault(part_id, [])
    delta = {
        "revision": new_rev,
        "part_id": part_id,
        "start_s": round(float(start_s), 3),
        "end_s": round(float(end_s), 3),
        "note": note.strip(),
        "params": params or {},
        "patched_at": _now(),
    }
    part_list.append(delta)
    # Keep style_lock_sha256 intact so style identity never silently regresses across patches
    edit_spec["style_lock_sha256"] = style_lock["sha256"]
    spec_path.write_text(json.dumps(edit_spec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    rev_dir = project_dir / "revisions"
    rev_dir.mkdir(parents=True, exist_ok=True)
    with (rev_dir / "deltas.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(delta, ensure_ascii=False) + "\n")

    return {"ok": True, "revision": new_rev, "delta": delta, "style_lock_sha256": style_lock["sha256"]}


def export_pack(project_dir: Path, pack_id: str, *, packs_dir: Path | None = None) -> dict[str, Any]:
    project_dir = Path(project_dir)
    lock_path = project_dir / "style_lock.json"
    if not lock_path.is_file():
        refuse("export-pack refused: style_lock.json missing")
    style_lock = _load_json(lock_path)
    errs = validate_style_lock(style_lock)
    if errs:
        refuse(f"export-pack refused: invalid style_lock.json: {errs}")

    base_packs = Path(packs_dir) if packs_dir else (project_dir / "exported-packs")
    pack_dir = base_packs / pack_id
    (pack_dir / "cards").mkdir(parents=True, exist_ok=True)
    (pack_dir / "Guide" / "Style").mkdir(parents=True, exist_ok=True)

    files_sha: dict[str, str] = {}
    shutil.copy2(lock_path, pack_dir / "style_lock.json")
    files_sha["style_lock.json"] = _sha256(pack_dir / "style_lock.json")

    req_path = project_dir / "requirements.md"
    if req_path.is_file():
        shutil.copy2(req_path, pack_dir / "requirements.md")
        files_sha["requirements.md"] = _sha256(pack_dir / "requirements.md")

    for cid in style_lock["selected_ids"]:
        c_src = project_dir / "library" / "cards" / f"{cid}.json"
        if c_src.is_file():
            c_dst = pack_dir / "cards" / f"{cid}.json"
            shutil.copy2(c_src, c_dst)
            files_sha[f"cards/{cid}.json"] = _sha256(c_dst)
        g_src = project_dir / "Guide" / "Style" / f"{cid}.md"
        if g_src.is_file():
            g_dst = pack_dir / "Guide" / "Style" / f"{cid}.md"
            shutil.copy2(g_src, g_dst)
            files_sha[f"Guide/Style/{cid}.md"] = _sha256(g_dst)

    manifest = {
        "format": "branded-style-pack/1",
        "pack_id": pack_id,
        "exported_at": _now(),
        "style_lock_sha256": style_lock["sha256"],
        "selected_ids": style_lock["selected_ids"],
        "files": files_sha,
    }
    (pack_dir / "pack-manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"ok": True, "pack_dir": str(pack_dir), "manifest": str(pack_dir / "pack-manifest.json")}


def apply_pack(
    project_dir: Path,
    pack_dir: Path,
    *,
    approved_by: str,
    source_video: Path | None = None,
    from_longform: Path | None = None,
    clip_id: str | None = None,
) -> dict[str, Any]:
    if not approved_by.strip():
        refuse("apply-pack refused: --approved-by is required")
    pack_dir = Path(pack_dir)
    manifest_path = pack_dir / "pack-manifest.json"
    if not manifest_path.is_file():
        refuse(f"apply-pack refused: pack-manifest.json missing in {pack_dir}")
    manifest = _load_json(manifest_path)
    for rel, expected_sha in (manifest.get("files") or {}).items():
        fp = pack_dir / rel
        if not fp.is_file() or _sha256(fp) != expected_sha:
            refuse(f"apply-pack refused: pack integrity mismatch on {rel}")

    resolved_video: Path | None = Path(source_video) if source_video else None
    if from_longform is not None:
        lf_path = Path(from_longform)
        if not lf_path.is_file():
            refuse(f"apply-pack refused: longform manifest not found: {lf_path}")
        lf = _load_json(lf_path)
        clips = lf.get("clips") or []
        if not clips:
            refuse(f"apply-pack refused: no clips in longform manifest {lf_path}")
        chosen = next((c for c in clips if clip_id and c.get("clip_id") == clip_id), clips[0])
        resolved_video = lf_path.parent / str(chosen["path"])

    if resolved_video is None or not resolved_video.is_file():
        refuse(f"apply-pack refused: resolved source_video not found: {resolved_video}")

    project_dir = Path(project_dir)
    (project_dir / "library" / "cards").mkdir(parents=True, exist_ok=True)
    (project_dir / "Guide" / "Style").mkdir(parents=True, exist_ok=True)

    for rel in (manifest.get("files") or {}):
        src = pack_dir / rel
        if rel.startswith("cards/"):
            shutil.copy2(src, project_dir / "library" / rel)
        elif rel.startswith("Guide/"):
            shutil.copy2(src, project_dir / rel)
        elif rel == "requirements.md":
            shutil.copy2(src, project_dir / "requirements.md")

    lock_doc = _load_json(pack_dir / "style_lock.json")
    lock_doc["revision"] = 1
    lock_doc["approved_by"] = approved_by.strip()
    lock_doc["approved_at"] = _now()
    lock_doc["sha256"] = compute_canonical_sha256(lock_doc)
    (project_dir / "style_lock.json").write_text(json.dumps(lock_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    meta = probe_video_meta(resolved_video)
    edit_spec = {
        "version": 1,
        "revision": 1,
        "style_lock_sha256": lock_doc["sha256"],
        "source_video": str(resolved_video.resolve()),
        "crop_x_ratio": 0.5,
        "target_duration_s": min(60.0, float(meta["duration_s"])),
        "segments": [],
        "active_parts": lock_doc["selected_ids"],
        "broll_overlays": [],
        "captions": [],
        "accent_words": [],
        "bgm": None,
        "part_overrides": {},
        "applied_pack": manifest.get("pack_id"),
    }
    (project_dir / "edit-spec.json").write_text(json.dumps(edit_spec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return {
        "ok": True,
        "project_dir": str(project_dir),
        "source_video": str(resolved_video),
        "style_lock_sha256": lock_doc["sha256"],
        "applied_pack": manifest.get("pack_id"),
    }
