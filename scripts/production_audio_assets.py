#!/usr/bin/env python3
"""Phase 2 Production Wave 2 Multimodal AI Audio Asset Orchestrator (DES-77).

Coordinates AI voice/narration (Fish Audio clone, Typecast, ElevenLabs, Newtake, Dreamina),
AI music/OST (ACE Music Priority 1, Dreamina, legacy gemflow), and reinforcement AI SFX
(Fish Audio / ElevenLabs) inside Phase 2 Production after Wave 1 video takes & unreferenced
character voice extraction (`extract_character_voices.py`).

Every recorded stem is transcoded/normalized to canonical 48kHz stereo PCM WAV under
`07_takes/audio_stems/<stem_id>.wav` and checked against the zero-silent invariant (NSV02).

Commands:
  plan     build production-audio-manifest-v1.json from narration-plan / MPR / SPR
  prepare  emit idempotent call packets under tts/, music/, sfx/
  record   normalize & register a generated audio file into generated-audio-stems-v1.json
  verify   check existence, SHA-256, 48kHz rate, and non-silent peak for all recorded stems
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "scripts", ROOT / "video-preproduction-skills" / "scripts"):
    sp = str(p)
    if sp not in sys.path:
        sys.path.insert(0, sp)

from backends import tts as tts_backend  # noqa: E402
import music_route  # noqa: E402

MANIFEST_NAME = "production-audio-manifest-v1.json"
STEMS_DIR_REL = "07_takes/audio_stems"
STEMS_MANIFEST_NAME = "generated-audio-stems-v1.json"
VALID_ROLES = ("VO", "MX", "FX", "DX", "AMBIENCE")
DEFAULT_MIN_PEAK_DB = -55.0
_MAX_VOL_RE = re.compile(r"max_volume:\s*(-?[0-9]+(?:\.[0-9]+)?|-?inf)\s*dB", re.I)


def _read_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _safe_stem_id(raw: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(raw or "").strip()).strip("._")
    if not cleaned:
        raise ValueError(f"invalid stem_id: {raw!r}")
    return cleaned


def _measure_peak_db(path: Path) -> float | None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg or not path.is_file():
        return None
    try:
        proc = subprocess.run(
            [ffmpeg, "-hide_banner", "-v", "info", "-i", str(path), "-vn", "-af", "volumedetect", "-f", "null", "-"],
            capture_output=True, text=True, timeout=60, check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"volumedetect timed out for {path.name}") from exc
    if proc.returncode != 0:
        raise RuntimeError(f"volumedetect failed for {path.name}: {proc.stderr.strip()[:200]}")
    m = _MAX_VOL_RE.search(proc.stderr or "")
    if not m:
        return None
    raw = m.group(1).lower()
    if raw == "-inf":
        return -120.0
    if raw == "inf":
        raise ValueError(f"corrupt/overflowed audio peak (+inf dBFS) in {path.name}")
    return float(raw)


def _probe_wav_meta(path: Path) -> tuple[int, int, int, int]:
    with wave.open(str(path), "rb") as wf:
        return int(wf.getframerate()), int(wf.getnchannels()), int(wf.getnframes()), int(wf.getsampwidth())


def _load_compiled_voices_by_chr(root: Path) -> dict[str, dict[str, Any]]:
    """Load DES-104 compiled voice specs keyed by CHR-nn (auto-compiling VOC-*.voice-design.json if needed)."""
    compiled_path = root / "02_bible" / "voices" / "compiled-voice-providers.json"
    doc = _read_json(compiled_path)
    if not doc:
        voices_dir = root / "02_bible" / "voices"
        if voices_dir.is_dir() and any(voices_dir.glob("VOC-*.voice-design.json")):
            try:
                import voice_design_compiler as _vdc  # noqa: PLC0415

                doc = _vdc.compile_project(root, provider="all", write=False)
            except Exception:
                doc = {}
    voices = doc.get("voices") if isinstance(doc.get("voices"), dict) else {}
    by_chr: dict[str, dict[str, Any]] = {}
    for vid, providers in voices.items():
        if not isinstance(providers, dict):
            continue
        nv = providers.get("native_video") if isinstance(providers.get("native_video"), dict) else {}
        cref = str(nv.get("character_ref") or "").split("@", 1)[0].strip()
        if cref:
            by_chr[cref] = {"voc_id": vid, **providers}
    return by_chr


def plan_audio_assets(project: Path) -> dict[str, Any]:
    """Assemble Wave 2 Production audio manifest (VO, MX, FX) from frozen preproduction specs."""
    root = project.resolve()
    prompt_dir = root / "06_prompt"
    header = _read_json(root / "04_board" / "index-header.json")
    ev_doc = _read_json(root / "07_takes" / "extracted_voices" / "extracted-character-voices-v1.json")
    ev_chars = ev_doc.get("characters") if isinstance(ev_doc.get("characters"), dict) else {}
    compiled_voices = _load_compiled_voices_by_chr(root)

    voice_jobs: list[dict[str, Any]] = []
    nar_doc = _read_json(prompt_dir / "narration-plan-v1.json")
    for idx, seg in enumerate(nar_doc.get("segments") or [], 1):
        if not isinstance(seg, dict):
            continue
        cid = seg.get("character_voice_id")
        if not cid and isinstance(seg.get("speaker"), str):
            m_c = re.search(r"(CHR-\d+)", seg["speaker"])
            if m_c:
                cid = m_c.group(1)
        voice_ref = seg.get("voice_ref")
        voice_sha = seg.get("voice_ref_sha256")
        if cid and cid in ev_chars and not voice_ref:
            c_ev = ev_chars[cid]
            if isinstance(c_ev, dict) and c_ev.get("ready_for_fish_audio_clone") is True:
                voice_ref = c_ev.get("canonical_wav")
                voice_sha = c_ev.get("sha256")
        backend = str(seg.get("backend") or ("fish-audio" if (cid and voice_ref) else "typecast"))
        mode = str(seg.get("mode") or ("voice_clone" if backend == "fish-audio" else "tts"))
        if backend == "fish-audio" and voice_ref and not voice_sha:
            ref_path = (root / str(voice_ref)) if not Path(str(voice_ref)).is_absolute() else Path(str(voice_ref))
            if ref_path.is_file() and ref_path.resolve().is_relative_to(root):
                voice_sha = _sha256_file(ref_path)
        fallback_reason: str | None = None
        if backend == "fish-audio" and not voice_sha:
            backend = "typecast"
            mode = "tts"
            fallback_reason = "missing_or_unready_voice_clone_ref"
        raw_did = str(seg.get("dialogue_id") or idx).strip()
        job_id = _safe_stem_id(f"VO-{raw_did}")
        vj: dict[str, Any] = {
            "job_id": job_id,
            "role": "VO",
            "cut": seg.get("cut"),
            "dialogue_id": seg.get("dialogue_id"),
            "speaker": seg.get("speaker") or "NAR",
            "character_voice_id": cid,
            "text": seg.get("text") or "",
            "t_start": seg.get("t_start"),
            "t_end": seg.get("t_end"),
            "backend": backend,
            "mode": mode,
            "voice_ref": voice_ref,
            "voice_ref_sha256": voice_sha,
            "execution_stage": "production",
            "mix_stage": "postproduction",
        }
        if fallback_reason:
            vj["fallback_reason"] = fallback_reason
        if cid and cid in compiled_voices:
            vj["voice_design_providers"] = compiled_voices[cid]
        voice_jobs.append(vj)

    # DES-83: Include character dialogue lines on previs_v2v / separate cuts not yet covered by narration-plan-v1.json
    covered_dids = {str(vj.get("dialogue_id")) for vj in voice_jobs if vj.get("dialogue_id")}
    board_path = root / "04_board" / "index.csv"
    if board_path.is_file():
        import csv  # noqa: PLC0415
        scr_lines: dict[str, tuple[str, str]] = {}
        scr_path = root / "01_story" / "SCR.md"
        if scr_path.is_file():
            for ln in scr_path.read_text(encoding="utf-8", errors="ignore").splitlines():
                m_d = re.match(r"^\s*(?:[-*]\s+)?((?:E\d+-)?D\d{2,4}):\s*(.+?)\s*$", ln)
                if m_d:
                    raw_val = m_d.group(2).strip()
                    if ":" in raw_val:
                        sp_part, txt_part = raw_val.split(":", 1)
                        scr_lines[m_d.group(1)] = (sp_part.strip(), txt_part.strip())
                    else:
                        scr_lines[m_d.group(1)] = ("", raw_val)
        with board_path.open(newline="", encoding="utf-8-sig") as bf:
            for row in csv.DictReader(bf):
                rmode = (row.get("render_mode") or "").strip().lower()
                cap = (row.get("cut_audio_path") or "").strip().lower()
                if rmode != "previs_v2v" and cap != "separate":
                    continue
                dids = re.findall(r"\b(?:E\d+-)?D\d{2,4}\b", row.get("dialogue") or "")
                for did in dids:
                    if did in covered_dids:
                        continue
                    sp_raw, txt_raw = scr_lines.get(did, ("", ""))
                    if not txt_raw:
                        dt_raw = (row.get("dialogue_text") or "").strip()
                        if dt_raw.startswith("{"):
                            try:
                                dt_map = json.loads(dt_raw)
                                if isinstance(dt_map, dict) and dt_map.get(did):
                                    txt_raw = str(dt_map[did])
                            except ValueError:
                                pass
                    if not txt_raw:
                        continue
                    m_c = re.search(r"(CHR-\d+)", sp_raw or (row.get("speakers_onscreen") or "") or (row.get("characters_visible") or ""))
                    cid_p = m_c.group(1) if m_c else None
                    c_ev = ev_chars.get(cid_p) if cid_p and isinstance(ev_chars.get(cid_p), dict) else None
                    v_ref = c_ev.get("canonical_wav") if (c_ev and c_ev.get("ready_for_fish_audio_clone") is True) else None
                    v_sha = c_ev.get("sha256") if v_ref else None
                    bk = "fish-audio" if (v_ref and v_sha) else "typecast"
                    covered_dids.add(did)
                    dx_job: dict[str, Any] = {
                        "job_id": _safe_stem_id(f"DX-{did}"),
                        "role": "DX",
                        "cut": (row.get("cut") or "").strip(),
                        "dialogue_id": did,
                        "speaker": sp_raw or cid_p or "SPEAKER",
                        "character_voice_id": cid_p,
                        "text": txt_raw,
                        "t_start": row.get("t_start"),
                        "t_end": row.get("t_end"),
                        "backend": bk,
                        "mode": "voice_clone" if bk == "fish-audio" else "tts",
                        "voice_ref": v_ref,
                        "voice_ref_sha256": v_sha,
                        "execution_stage": "production",
                        "mix_stage": "postproduction",
                    }
                    if cid_p and cid_p in compiled_voices:
                        dx_job["voice_design_providers"] = compiled_voices[cid_p]
                    voice_jobs.append(dx_job)

    music_jobs: list[dict[str, Any]] = []
    default_runtime = header.get("runtime_s")
    if prompt_dir.is_dir():
        for mpr_path in sorted(prompt_dir.glob("MPR-*.map.json")):
            brief = _read_json(mpr_path)
            if not brief or brief.get("none_reason"):
                continue
            dur_obj = brief.get("target_duration_s") if isinstance(brief.get("target_duration_s"), dict) else {}
            dur_val = dur_obj.get("value")
            if dur_val is None and isinstance(default_runtime, (int, float)) and default_runtime > 0:
                # DES-88: never mutate frozen preproduction MPR-*.map.json during plan(); keep resolved duration in memory
                dur_val = float(default_runtime)
            provs = brief.get("providers") if isinstance(brief.get("providers"), dict) else {}
            pref_prov = (
                "ace_music" if isinstance(provs.get("ace_music"), dict)
                else ("dreamina_music" if isinstance(provs.get("dreamina_music"), dict) else "gemflow")
            )
            raw_mid = str(brief.get("mus_id") or mpr_path.stem).split("@", 1)[0]
            music_jobs.append({
                "job_id": _safe_stem_id(raw_mid),
                "mus_id": brief.get("mus_id") or mpr_path.stem,
                "mpr_path": mpr_path.relative_to(root).as_posix(),
                "provider": pref_prov,
                "target_duration_s": dur_val,
                "role": "MX",
                "execution_stage": "production",
                "mix_stage": "postproduction",
            })

    sfx_jobs: list[dict[str, Any]] = []
    if prompt_dir.is_dir():
        for spr_path in sorted(prompt_dir.glob("SPR-*.map.json")):
            spec = _read_json(spr_path)
            if not spec or spec.get("none_reason"):
                continue
            raw_sid = str(spec.get("sfx_id") or spr_path.stem).split("@", 1)[0]
            try:
                dur_sfx = float(spec.get("duration_s") or 2.0)
            except (TypeError, ValueError):
                dur_sfx = 2.0
            if not math.isfinite(dur_sfx) or dur_sfx <= 0:
                dur_sfx = 2.0
            sfx_jobs.append({
                "job_id": _safe_stem_id(raw_sid),
                "sfx_id": spec.get("sfx_id") or spr_path.stem,
                "cut": spec.get("cut"),
                "backend": str(spec.get("backend") or "fish-audio-sfx"),
                "prompt": str(spec.get("prompt") or ""),
                "duration_s": dur_sfx,
                "role": "FX",
                "execution_stage": "production",
                "mix_stage": "postproduction",
            })

    manifest: dict[str, Any] = {
        "format": "production-audio-manifest/1",
        "wave": 2,
        "execution_stage": "production",
        "mix_stage": "postproduction",
        "voice_jobs": voice_jobs,
        "music_jobs": music_jobs,
        "sfx_jobs": sfx_jobs,
    }
    out = root / MANIFEST_NAME
    out.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def prepare_audio_assets(project: Path, *, approval_statement: str | None = None) -> dict[str, Any]:
    """Emit idempotent call packets under tts/, music/, and sfx/ from production-audio-manifest-v1.json."""
    root = project.resolve()
    m_path = root / MANIFEST_NAME
    manifest = _read_json(m_path) if m_path.is_file() else plan_audio_assets(root)
    prepared: dict[str, list[str]] = {"voice": [], "music": [], "sfx": []}
    errors: list[str] = []

    for vj in manifest.get("voice_jobs") or []:
        if not isinstance(vj, dict) or not vj.get("text"):
            continue
        job_id = _safe_stem_id(str(vj.get("job_id") or "VO"))
        if not approval_statement or not approval_statement.strip():
            errors.append(f"{job_id}: explicit --approval-statement is required for AP-AUD (no fabricated approval)")
            continue
        backend = str(vj.get("backend") or "typecast")
        consent = str(vj.get("consent") or "explicit")
        voice_obj: dict[str, Any] = {"speaker_id": vj.get("character_voice_id") or vj.get("speaker") or "NAR", "consent": consent}
        vdp = vj.get("voice_design_providers") if isinstance(vj.get("voice_design_providers"), dict) else {}
        if vdp:
            prov_key = {"fish-audio": "fish_audio", "elevenlabs": "elevenlabs", "typecast": "typecast"}.get(backend)
            if prov_key and isinstance(vdp.get(prov_key), dict):
                voice_obj["voice_design"] = vdp[prov_key]
                if prov_key == "typecast" and vdp[prov_key].get("seed_actor_id"):
                    voice_obj.setdefault("actor_id", vdp[prov_key]["seed_actor_id"])
                elif prov_key == "elevenlabs" and vdp[prov_key].get("voice_description"):
                    voice_obj.setdefault("voice_description", vdp[prov_key]["voice_description"])
                elif prov_key == "fish_audio" and vdp[prov_key].get("seed_ref_id"):
                    voice_obj.setdefault("seed_ref_id", vdp[prov_key]["seed_ref_id"])
        if backend in ("fish-audio", "voxcpm2-colab"):
            if not vj.get("voice_ref_sha256"):
                errors.append(f"{job_id}: {backend} requires voice_ref_sha256")
                continue
            voice_obj["reference_sha256"] = vj["voice_ref_sha256"]
        job_doc: dict[str, Any] = {
            "format": "tts-job/1",
            "job_id": job_id,
            "backend": backend,
            "voice": voice_obj,
            "units": [{"unit_id": str(vj.get("dialogue_id") or job_id), "text": vj["text"]}],
            "approval": {"statement": approval_statement.strip()},
        }
        try:
            if backend == "fish-audio":
                tts_backend.prepare_fish_audio_call(root, job_doc)
            elif backend == "elevenlabs":
                tts_backend.prepare_elevenlabs_call(root, job_doc)
            elif backend == "newtake":
                tts_backend.prepare_newtake_tts_call(root, job_doc)
            elif backend == "typecast":
                tts_backend.prepare_typecast_call(root, job_doc)
            elif backend == "voxcpm2-colab":
                if vj.get("weights_sha256"):
                    job_doc["weights_sha256"] = vj["weights_sha256"]
                tts_backend.build_voxcpm2_colab_job(root, job_doc)
            elif backend == "dreamina":
                errors.append(f"{job_id}: dreamina TTS requires dreamina-canvas submission (no Typecast fallback)")
                continue
            else:
                errors.append(f"{job_id}: unsupported TTS backend {backend!r}")
                continue
            prepared["voice"].append(f"tts/{job_id}.call.json")
        except ValueError as exc:
            errors.append(f"{job_id}: {exc}")

    for mj in manifest.get("music_jobs") or []:
        if not isinstance(mj, dict) or not mj.get("mpr_path"):
            continue
        if approval_statement and approval_statement.strip() and not music_route.check_plan(root)["ok"]:
            try:
                music_route.approve_plan(root, approval_statement.strip())
            except music_route.RouteError as exc:
                errors.append(f"AP-MUS: {exc}")
        try:
            mpr_call_path = root / mj["mpr_path"]
            mpr_doc = _read_json(mpr_call_path) or {}
            dur_obj = mpr_doc.get("target_duration_s") if isinstance(mpr_doc.get("target_duration_s"), dict) else {}
            if dur_obj.get("value") is None and isinstance(mj.get("target_duration_s"), (int, float)) and mj["target_duration_s"] > 0:
                res_dir = root / STEMS_DIR_REL / "mpr_resolved"
                res_dir.mkdir(parents=True, exist_ok=True)
                res_mpr = res_dir / mpr_call_path.name
                mpr_copy = dict(mpr_doc)
                mpr_copy["target_duration_s"] = {"value": float(mj["target_duration_s"]), "source": "pre:board:index.csv"}
                res_mpr.write_text(json.dumps(mpr_copy, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                mpr_call_path = res_mpr
            pkt = music_route.prepare_call(root, mpr_call_path, provider=str(mj.get("provider") or "auto"))
            prepared["music"].append(f"music/{str(pkt['mus_id']).split('@', 1)[0]}.call.json")
        except music_route.RouteError as exc:
            errors.append(f"{mj.get('job_id')}: {exc}")

    for sj in manifest.get("sfx_jobs") or []:
        if not isinstance(sj, dict):
            continue
        sfx_job_id = _safe_stem_id(str(sj.get("job_id") or "SFX"))
        if not approval_statement or not approval_statement.strip():
            errors.append(f"{sfx_job_id}: explicit --approval-statement is required for AI SFX generation")
            continue
        try:
            tts_backend.prepare_sfx_call(root, {
                "format": "sfx-job/1",
                "job_id": sfx_job_id,
                "backend": sj.get("backend") or "fish-audio-sfx",
                "prompt": sj.get("prompt") or "",
                "duration_s": sj.get("duration_s") or 2.0,
                "cut": sj.get("cut"),
                "approval": {"statement": approval_statement.strip()},
            })
            prepared["sfx"].append(f"sfx/{sfx_job_id}.call.json")
        except ValueError as exc:
            errors.append(f"{sfx_job_id}: {exc}")

    return {"ok": not errors, "prepared": prepared, "errors": errors}


def record_audio_stem(
    project: Path,
    *,
    stem_id: str,
    role: str,
    src_file: Path,
    cue_id: str | None = None,
    cut: str | None = None,
    provider: str | None = None,
    min_peak_db: float = DEFAULT_MIN_PEAK_DB,
) -> dict[str, Any]:
    """Normalize a generated audio file to 48kHz stereo PCM WAV, reject dead silence, and record in manifest."""
    root = project.resolve()
    safe_id = _safe_stem_id(stem_id)
    norm_role = role.strip().upper()
    if norm_role not in VALID_ROLES:
        raise ValueError(f"role must be one of {VALID_ROLES}, got {role!r}")
    src = src_file.resolve()
    if not src.is_file():
        raise FileNotFoundError(f"audio source not found: {src}")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found")

    peak_src = _measure_peak_db(src)
    if peak_src is None or peak_src <= min_peak_db:
        raise ValueError(f"NSV02: generated audio stem {safe_id!r} is dead silence (peak_db={peak_src} <= {min_peak_db})")

    out_dir = root / STEMS_DIR_REL
    out_dir.mkdir(parents=True, exist_ok=True)
    dst = out_dir / f"{safe_id}.wav"
    tmp_dst = out_dir / f".{safe_id}.tmp.wav"
    cmd = [
        ffmpeg, "-hide_banner", "-v", "error", "-y", "-i", str(src), "-vn",
        "-af", "alimiter=limit=0.891:level=false:attack=2:release=50",
        "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(tmp_dst),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
    if proc.returncode != 0 or not tmp_dst.is_file():
        tmp_dst.unlink(missing_ok=True)
        raise RuntimeError(f"ffmpeg transcode failed for {safe_id}: {proc.stderr.strip()}")

    sr, ch, sc, sw = _probe_wav_meta(tmp_dst)
    peak_db = _measure_peak_db(tmp_dst)
    if peak_db is None or peak_db <= min_peak_db:
        tmp_dst.unlink(missing_ok=True)
        raise ValueError(f"NSV02: normalized WAV stem {safe_id!r} is dead silence (peak_db={peak_db})")
    os.replace(tmp_dst, dst)

    m_path = out_dir / STEMS_MANIFEST_NAME
    doc = _read_json(m_path) or {"format": "generated-audio-stems/1", "stems": {}}
    stems_map = doc.setdefault("stems", {})
    if not isinstance(stems_map, dict):
        stems_map = {}
        doc["stems"] = stems_map
    entry: dict[str, Any] = {
        "stem_id": safe_id,
        "role": norm_role,
        "path": dst.relative_to(root).as_posix(),
        "sha256": _sha256_file(dst),
        "sample_rate": sr,
        "channels": ch,
        "sample_count": sc,
        "bit_depth": sw * 8,
        "duration_s": round(sc / max(1, sr), 3),
        "peak_db": round(peak_db, 2),
        "clipping_warning": peak_db >= -0.05,
        "cue_id": cue_id,
        "cut": cut,
        "provider": provider,
        "origin": "generated_wave2",
    }
    stems_map[safe_id] = entry
    tmp_m = out_dir / f".{STEMS_MANIFEST_NAME}.tmp"
    tmp_m.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp_m, m_path)
    return entry


def verify_audio_assets(project: Path, *, min_peak_db: float = DEFAULT_MIN_PEAK_DB) -> dict[str, Any]:
    """Verify every recorded Wave 2 stem exists, matches SHA-256, is 48kHz, and is non-silent."""
    root = project.resolve()
    m_path = root / STEMS_DIR_REL / STEMS_MANIFEST_NAME
    if not m_path.is_file():
        return {"ok": False, "error": "manifest_missing", "path": str(m_path), "problems": ["generated-audio-stems-v1.json missing"]}
    doc = _read_json(m_path)
    stems_map = doc.get("stems") if isinstance(doc.get("stems"), dict) else {}
    problems: list[str] = []
    for sid, info in sorted(stems_map.items()):
        if not isinstance(info, dict):
            problems.append(f"{sid}: invalid entry")
            continue
        rel = str(info.get("path") or "")
        wp = (root / rel) if rel else Path("")
        if not rel or not wp.resolve().is_relative_to(root) or not wp.is_file():
            problems.append(f"{sid}: missing or out-of-root file {rel}")
            continue
        if info.get("sha256") and _sha256_file(wp) != info["sha256"]:
            problems.append(f"{sid}: sha256 mismatch")
        try:
            sr, ch, _, sw = _probe_wav_meta(wp)
            if sr != 48000 or ch != 2 or sw != 2:
                problems.append(f"{sid}: expected 48000Hz stereo 16-bit WAV, got {sr}Hz {ch}ch {sw * 8}-bit")
        except Exception as exc:
            problems.append(f"{sid}: unreadable wav ({exc})")
            continue
        try:
            pk = _measure_peak_db(wp)
        except (ValueError, RuntimeError) as exc:
            problems.append(f"{sid}: {exc}")
            continue
        if pk is None or pk <= min_peak_db:
            problems.append(f"{sid}: NSV02 silent audio stem (peak={pk} dBFS)")
        elif pk >= 0.0:
            problems.append(f"{sid}: clipping audio stem (peak={pk:.2f} dBFS >= 0.0 dBFS)")
    plan_path = root / STEMS_DIR_REL / "production-audio-manifest-v1.json"
    if plan_path.is_file():
        p_doc = _read_json(plan_path) or {}
        expected_ids: list[str] = []
        for bucket in ("voice_jobs", "music_jobs", "sfx_jobs"):
            for item in p_doc.get(bucket) or []:
                if isinstance(item, dict) and item.get("job_id"):
                    expected_ids.append(str(item["job_id"]))
        for jid in expected_ids:
            if jid not in stems_map:
                problems.append(f"{jid}: missing planned Wave 2 stem")
    return {"ok": not problems, "stems_checked": len(stems_map), "problems": problems}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("plan", "prepare", "verify"):
        p = sub.add_parser(name)
        p.add_argument("--project", type=Path, required=True)
        p.add_argument("--json", action="store_true", dest="as_json")
    sub.choices["prepare"].add_argument("--approval-statement", default=None)
    sub.choices["verify"].add_argument("--min-peak-db", type=float, default=DEFAULT_MIN_PEAK_DB)

    p_rec = sub.add_parser("record")
    p_rec.add_argument("--project", type=Path, required=True)
    p_rec.add_argument("--stem-id", required=True)
    p_rec.add_argument("--role", choices=VALID_ROLES, required=True)
    p_rec.add_argument("--file", type=Path, required=True)
    p_rec.add_argument("--cue-id", default=None)
    p_rec.add_argument("--cut", default=None)
    p_rec.add_argument("--provider", default=None)
    p_rec.add_argument("--min-peak-db", type=float, default=DEFAULT_MIN_PEAK_DB)
    p_rec.add_argument("--json", action="store_true", dest="as_json")

    args = parser.parse_args(argv)
    try:
        if args.cmd == "plan":
            res = plan_audio_assets(args.project)
        elif args.cmd == "prepare":
            res = prepare_audio_assets(args.project, approval_statement=args.approval_statement)
        elif args.cmd == "record":
            res = record_audio_stem(
                args.project,
                stem_id=args.stem_id,
                role=args.role,
                src_file=args.file,
                cue_id=args.cue_id,
                cut=args.cut,
                provider=args.provider,
                min_peak_db=args.min_peak_db,
            )
        else:
            res = verify_audio_assets(args.project, min_peak_db=args.min_peak_db)
    except (OSError, ValueError, RuntimeError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    print(json.dumps(res, ensure_ascii=False, indent=2) if getattr(args, "as_json", True) else str(res))
    return 0 if res.get("ok", True) else 1


if __name__ == "__main__":
    raise SystemExit(main())
