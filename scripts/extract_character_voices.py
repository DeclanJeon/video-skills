#!/usr/bin/env python3
"""Extract unreferenced native character voices from accepted takes for reuse & Fish Audio narration (DES-76).

When a character's voice is NOT supplied via an external reference (`REF-CHR-NN-voice`)
and is instead generated natively by the video model during Phase 2 Production, this tool
extracts clean per-line WAV segments and assembles one canonical reference WAV per character:

  07_takes/extracted_voices/<CHR-ID>/<CHR-ID>_<CLIP>_<Dnnn>.wav
  07_takes/extracted_voices/<CHR-ID>/REF-<CHR-ID>-extracted-voice.wav
  07_takes/extracted_voices/extracted-character-voices-v1.json

Dead-silent extractions (peak <= min_peak_db, default -55.0 dBFS) are rejected.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
import re
import shutil
import statistics
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PROD_SCRIPTS = ROOT / "video-production-skills" / "scripts"
_CVC_MOD: Any | None = None

_MAX_VOL_RE = re.compile(r"max_volume:\s*(-?[0-9]+(?:\.[0-9]+)?|inf|-inf)\s*dB", re.I)
_CHR_ID_RE = re.compile(r"(CHR-\d+)")
DEFAULT_MIN_PEAK_DB = -55.0


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _base_id(val: Any) -> str:
    return str(val or "").split("@", 1)[0].split("#", 1)[0].split("(", 1)[0].strip()


def _read_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _probe_video(path: Path) -> dict[str, Any] | None:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe or not path.is_file():
        return None
    proc = subprocess.run(
        [
            ffprobe, "-v", "error",
            "-show_entries", "format=duration:stream=codec_type,sample_rate,channels",
            "-of", "json", str(path),
        ],
        capture_output=True, text=True, timeout=15, check=False,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        return None
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return None
    streams = data.get("streams") or []
    audio_streams = [s for s in streams if s.get("codec_type") == "audio"]
    dur_raw = (data.get("format") or {}).get("duration")
    try:
        dur = float(dur_raw) if dur_raw is not None else 0.0
    except (TypeError, ValueError):
        dur = 0.0
    return {"has_audio": bool(audio_streams), "duration_s": dur}


def _measure_peak_db(path: Path) -> float | None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg or not path.is_file():
        return None
    proc = subprocess.run(
        [ffmpeg, "-hide_banner", "-v", "info", "-i", str(path), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True, timeout=30, check=False,
    )
    m = _MAX_VOL_RE.search(proc.stderr or "")
    if not m:
        return None
    raw = m.group(1).lower()
    if raw == "-inf":
        return -120.0
    if raw == "inf":
        return None  # corrupt/overflowed +inf dBFS peak must never be treated as clean silence or valid peak
    return float(raw)


def _estimate_f0(wav_path: Path) -> float | None:
    global _CVC_MOD
    try:
        if _CVC_MOD is None:
            cvc_path = PROD_SCRIPTS / "check_voice_consistency.py"
            spec = importlib.util.spec_from_file_location("check_voice_consistency", cvc_path)
            if spec is None or spec.loader is None:
                return None
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            _CVC_MOD = mod
        samples, sr = _CVC_MOD.load_pcm_mono_16k(wav_path)
        f0s = _CVC_MOD.estimate_voiced_f0_hz(samples, sr)
        if f0s:
            return round(float(statistics.median(f0s)), 2)
    except Exception:
        return None
    return None


def _external_voice_referenced_chars(project: Path) -> set[str]:
    referenced: set[str] = set()
    ledger = _read_json(project / "ledger.json")
    for aid, vers in (ledger.get("artifacts") or {}).items():
        if not isinstance(vers, list):
            continue
        if not any(isinstance(v, dict) and v.get("status") == "current" for v in vers):
            continue
        m = re.fullmatch(r"REF-(CHR-\d+)-(?:voice|speech-video)", str(aid))
        if m:
            referenced.add(m.group(1))
    prompt_dir = project / "06_prompt"
    if prompt_dir.is_dir():
        for mf in prompt_dir.glob("VPR-*.map.json"):
            side = _read_json(mf)
            for spk, info in (side.get("voice_references") or {}).items():
                if not isinstance(info, dict):
                    continue
                ref_id = _base_id(info.get("ref"))
                if ref_id and "extracted-voice" not in ref_id:
                    m = _CHR_ID_RE.search(spk) or _CHR_ID_RE.search(ref_id)
                    if m:
                        referenced.add(m.group(1))
    return referenced


def _collect_take_metadata(project: Path, takes_dir: Path | None) -> tuple[dict[str, Path], dict[str, str], dict[str, float]]:
    """Map clip_id / cut_id -> take MP4 path, cut_id -> clip_id, and clip_id -> trim offset (s)."""
    by_id: dict[str, Path] = {}
    cut_to_clip: dict[str, str] = {}
    trim_offsets: dict[str, float] = {}
    prod_ledger = _read_json(project / "production-ledger.json")
    prod = prod_ledger.get("production") if isinstance(prod_ledger.get("production"), dict) else prod_ledger
    batch = prod.get("batch") if isinstance(prod.get("batch"), dict) else {}
    for clip in batch.get("clips") or []:
        if not isinstance(clip, dict) or not clip.get("id"):
            continue
        cid = str(clip["id"])
        for sh in clip.get("shots") or []:
            cut_to_clip[str(sh)] = cid
    accepted_clips: set[str] = set()
    rejected_clips: set[str] = set()
    for sel in prod.get("selections") or []:
        if not isinstance(sel, dict) or not sel.get("valid", True):
            continue
        rev = sel.get("review") if isinstance(sel.get("review"), dict) else {}
        verdict = rev.get("verdict")
        take = sel.get("take") if isinstance(sel.get("take"), dict) else {}
        cid = str(take.get("clip_id") or "")
        if verdict == "rejected":
            if cid:
                rejected_clips.add(cid)
            continue
        if verdict not in ("accepted", "conditional"):
            continue
        if cid:
            accepted_clips.add(cid)
        rel = str(((take.get("asset") or {}).get("path")) or "")
        if cid and rel:
            fp = project / rel
            if fp.is_file():
                by_id[cid] = fp
            try:
                fps = float(take.get("fps") or 0.0)
            except (TypeError, ValueError):
                fps = 0.0
            sr = take.get("source_range") if isinstance(take.get("source_range"), dict) else {}
            if fps > 0.0 and sr.get("start") is not None:
                try:
                    trim_offsets[cid] = max(0.0, float(sr.get("start") or 0.0) / fps)
                except (TypeError, ValueError):
                    pass
    rejected_only_clips = rejected_clips - accepted_clips
    tdir = takes_dir or (project / "07_takes")
    if tdir.is_dir():
        for mp4 in sorted(tdir.glob("*.mp4")):
            stem = mp4.stem
            m_gen = re.search(r"(GEN-\d+)", stem, re.I)
            gen_key = m_gen.group(1).upper() if m_gen else None
            if stem in rejected_only_clips or (gen_key and gen_key in rejected_only_clips):
                continue
            by_id.setdefault(stem, mp4)
            if gen_key:
                by_id.setdefault(gen_key, mp4)
            m_cut = re.search(r"(S\d+-C\d+)", stem, re.I)
            if m_cut:
                by_id.setdefault(m_cut.group(1).upper(), mp4)
    return by_id, cut_to_clip, trim_offsets


def _collect_take_paths(project: Path, takes_dir: Path | None) -> tuple[dict[str, Path], dict[str, str]]:
    """Back-compat wrapper returning (take_paths, cut_to_clip)."""
    by_id, cut_to_clip, _ = _collect_take_metadata(project, takes_dir)
    return by_id, cut_to_clip


def _collect_speech_targets(project: Path, cut_to_clip: dict[str, str]) -> list[dict[str, Any]]:
    """Gather (chr_id, clip_or_cut_id, dialogue_id, t0, t1, overlap, single_cut_clip) from VPR sidecars or board index.csv."""
    targets: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()
    prompt_dir = project / "06_prompt"
    if prompt_dir.is_dir():
        for mf in sorted(prompt_dir.glob("VPR-*.map.json")):
            side = _read_json(mf)
            gen_id = str(side.get("gen") or "")
            shots_list = [sh for sh in (side.get("shots") or []) if isinstance(sh, dict)]
            dialogue_seg_count = sum(
                1 for sh in shots_list for sg in (sh.get("segments") or [])
                if isinstance(sg, dict) and sg.get("dialogue")
            )
            single_cut_clip = len(shots_list) <= 1 and dialogue_seg_count <= 1
            for shot in shots_list:
                cut_id = str(shot.get("cut") or "")
                cap = str(shot.get("cut_audio_path") or side.get("audio_path") or "native").lower()
                if cap != "native":
                    continue
                for seg in shot.get("segments") or []:
                    if not isinstance(seg, dict):
                        continue
                    dids = [str(d) for d in (seg.get("dialogue") or []) if d]
                    if not dids:
                        continue
                    speakers_list = [str(s) for s in (seg.get("speakers") or []) if s]
                    is_overlap = bool(seg.get("overlap") is True or len(speakers_list) > 1)
                    spk_raw = str(seg.get("speaker") or (speakers_list[0] if speakers_list else ""))
                    if re.match(r"^(?:nar|narrator|vo|내레이션|해설)", spk_raw, re.I):
                        continue
                    m_chr = _CHR_ID_RE.search(spk_raw)
                    if not m_chr:
                        continue
                    chr_id = m_chr.group(1)
                    t_pair = seg.get("t") or shot.get("t") or [0.0, 0.0]
                    t0 = float(t_pair[0]) if len(t_pair) == 2 else 0.0
                    t1 = float(t_pair[1]) if len(t_pair) == 2 else 0.0
                    src_key = gen_id or cut_to_clip.get(cut_id) or cut_id
                    for did in dids:
                        k = (chr_id, src_key, did)
                        if k not in seen:
                            seen.add(k)
                            targets.append({
                                "chr_id": chr_id,
                                "source_key": src_key,
                                "cut": cut_id,
                                "dialogue_id": did,
                                "t0": t0,
                                "t1": t1,
                                "overlap": is_overlap,
                                "single_cut_clip": single_cut_clip,
                            })
    if not targets:
        board_path = project / "04_board" / "index.csv"
        if board_path.is_file():
            with board_path.open(newline="", encoding="utf-8-sig") as f:
                board_rows = list(csv.DictReader(f))
            clip_min_start: dict[str, float] = {}
            clip_row_counts: dict[str, int] = {}
            for row in board_rows:
                cut_id = (row.get("cut") or "").strip()
                if not cut_id:
                    continue
                src_key = cut_to_clip.get(cut_id) or cut_id
                clip_row_counts[src_key] = clip_row_counts.get(src_key, 0) + 1
                try:
                    rt0 = float(row.get("t_start") or 0.0)
                except ValueError:
                    rt0 = 0.0
                if src_key not in clip_min_start or rt0 < clip_min_start[src_key]:
                    clip_min_start[src_key] = rt0
            for row in board_rows:
                cut_id = (row.get("cut") or "").strip()
                if not cut_id:
                    continue
                cap = (row.get("cut_audio_path") or "native").strip().lower()
                rmode = (row.get("render_mode") or "").strip().lower()
                if cap in ("separate", "silent") or rmode in ("previs_v2v", "still_motion"):
                    continue
                d_raw = (row.get("dialogue") or "").strip()
                dids = re.findall(r"D\d+", d_raw)
                if not dids:
                    continue
                sp_on = [x.strip() for x in (row.get("speakers_onscreen") or "").split(";") if x.strip() and not x.strip().lower().startswith(("none", "n/a", "-"))]
                sp_off_non_nar = [
                    x.strip() for x in (row.get("speakers_offscreen") or "").split(";")
                    if x.strip()
                    and not x.strip().lower().startswith(("none", "n/a", "-"))
                    and not re.match(r"^(?:nar|narrator|vo|내레이션|해설)", x.strip(), re.I)
                ]
                all_chr_spks = []
                for sp in sp_on + sp_off_non_nar:
                    m_sp = _CHR_ID_RE.search(sp)
                    if m_sp and m_sp.group(1) not in all_chr_spks:
                        all_chr_spks.append(m_sp.group(1))
                if not all_chr_spks:
                    continue
                is_overlap = len(all_chr_spks) > 1
                chr_id = all_chr_spks[0]
                try:
                    row_t0 = float(row.get("t_start") or 0.0)
                    row_t1 = float(row.get("t_end") or row_t0)
                except ValueError:
                    row_t0, row_t1 = 0.0, 0.0
                src_key = cut_to_clip.get(cut_id) or cut_id
                base_off = clip_min_start.get(src_key, 0.0)
                t0 = max(0.0, row_t0 - base_off)
                t1 = max(0.0, row_t1 - base_off)
                for did in dids:
                    k = (chr_id, src_key, did)
                    if k not in seen:
                        seen.add(k)
                        targets.append({
                            "chr_id": chr_id,
                            "source_key": src_key,
                            "cut": cut_id,
                            "dialogue_id": did,
                            "t0": t0,
                            "t1": t1,
                            "board_time": True,
                            "overlap": is_overlap,
                            "single_cut_clip": clip_row_counts.get(src_key, 1) <= 1,
                        })
    return targets


def _concat_wavs(wavs: list[Path], out_wav: Path) -> bool:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg or not wavs:
        return False
    if len(wavs) == 1:
        shutil.copyfile(wavs[0], out_wav)
        return True
    cmd = [ffmpeg, "-hide_banner", "-v", "error", "-y"]
    for w in wavs:
        cmd.extend(["-i", str(w)])
    parts: list[str] = []
    prev = "[0:a]"
    for i in range(1, len(wavs)):
        nxt = f"[{i}:a]"
        out_lbl = "[outa]" if i == len(wavs) - 1 else f"[ax{i}]"
        parts.append(f"{prev}{nxt}acrossfade=d=0.02:c1=qsin:c2=qsin{out_lbl}")
        prev = out_lbl
    cmd.extend([
        "-filter_complex", ";".join(parts),
        "-map", "[outa]", "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(out_wav),
    ])
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
    return proc.returncode == 0 and out_wav.is_file()


def extract_for_project(
    project: Path,
    *,
    takes_dir: Path | None = None,
    out_dir: Path | None = None,
    include_referenced: bool = False,
    min_peak_db: float = DEFAULT_MIN_PEAK_DB,
    write_manifest: bool = True,
) -> dict[str, Any]:
    """Extract clean WAV samples for unreferenced native character voices."""
    project = project.resolve()
    ffmpeg = shutil.which("ffmpeg")
    dest_root = (out_dir or (project / "07_takes" / "extracted_voices")).resolve()
    referenced = _external_voice_referenced_chars(project)
    take_paths, cut_to_clip, take_trim_offsets = _collect_take_metadata(project, takes_dir)
    targets = _collect_speech_targets(project, cut_to_clip)

    if not ffmpeg:
        return {
            "format": "extracted-character-voices/1",
            "ok": False,
            "error": "ffmpeg_not_found",
            "characters": {},
            "skipped": [],
            "rejected_silent": [],
        }

    per_chr_segs: dict[str, list[dict[str, Any]]] = {}
    skipped: list[dict[str, str]] = []
    rejected_silent: list[dict[str, Any]] = []

    for tgt in targets:
        chr_id = tgt["chr_id"]
        if tgt.get("overlap"):
            skipped.append({"chr_id": chr_id, "dialogue_id": tgt["dialogue_id"], "reason": "multi_speaker_overlap"})
            continue
        if not include_referenced and chr_id in referenced:
            skipped.append({"chr_id": chr_id, "dialogue_id": tgt["dialogue_id"], "reason": "external_voice_reference_exists"})
            continue
        src_path = take_paths.get(tgt["source_key"]) or take_paths.get(tgt["cut"])
        if src_path is None:
            skipped.append({"chr_id": chr_id, "dialogue_id": tgt["dialogue_id"], "reason": f"take_not_found:{tgt['source_key']}"})
            continue
        probe = _probe_video(src_path)
        if probe is None:
            skipped.append({"chr_id": chr_id, "dialogue_id": tgt["dialogue_id"], "reason": f"undecodable_take:{src_path.name}"})
            continue
        if not probe["has_audio"]:
            rejected_silent.append({"chr_id": chr_id, "dialogue_id": tgt["dialogue_id"], "path": str(src_path), "code": "NSV01"})
            continue

        dur_file = float(probe["duration_s"])
        trim_off = float(take_trim_offsets.get(tgt["source_key"], 0.0))
        t0 = max(0.0, float(tgt["t0"]) + trim_off)
        t1 = float(tgt["t1"]) + trim_off
        if t1 <= t0 or t0 >= dur_file:
            if tgt.get("single_cut_clip") is True:
                t0, t1 = 0.0, dur_file
            else:
                skipped.append({
                    "chr_id": chr_id,
                    "dialogue_id": tgt["dialogue_id"],
                    "reason": f"timestamp_out_of_range:{t0:.2f}-{t1:.2f}/{dur_file:.2f}",
                })
                continue
        else:
            t1 = min(t1, dur_file)
        seg_dur = max(0.05, t1 - t0)

        safe_src = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(tgt["source_key"])).strip("._") or "clip"
        safe_did = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(tgt["dialogue_id"])).strip("._") or "line"
        chr_dir = (dest_root / chr_id).resolve()
        if not chr_dir.is_relative_to(dest_root):
            skipped.append({"chr_id": chr_id, "dialogue_id": tgt["dialogue_id"], "reason": "unsafe_character_path"})
            continue
        chr_dir.mkdir(parents=True, exist_ok=True)
        seg_wav = (chr_dir / f"{chr_id}_{safe_src}_{safe_did}.wav").resolve()
        if not seg_wav.is_relative_to(dest_root):
            skipped.append({"chr_id": chr_id, "dialogue_id": tgt["dialogue_id"], "reason": "unsafe_segment_path"})
            continue
        cmd = [
            ffmpeg, "-hide_banner", "-v", "error", "-y",
            "-ss", f"{t0:.3f}", "-i", str(src_path), "-t", f"{seg_dur:.3f}",
            "-vn", "-af", "highpass=f=80,lowpass=f=12000",
            "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le",
            str(seg_wav),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30, check=False)
        if proc.returncode != 0 or not seg_wav.is_file():
            skipped.append({"chr_id": chr_id, "dialogue_id": tgt["dialogue_id"], "reason": f"extract_failed:{tgt['dialogue_id']}"})
            continue
        peak_db = _measure_peak_db(seg_wav)
        if peak_db is None or peak_db <= min_peak_db:
            seg_wav.unlink(missing_ok=True)
            rejected_silent.append({
                "chr_id": chr_id,
                "dialogue_id": tgt["dialogue_id"],
                "source": str(src_path),
                "peak_db": peak_db,
                "code": "NSV02",
            })
            continue
        per_chr_segs.setdefault(chr_id, []).append({
            "wav": seg_wav,
            "source_key": tgt["source_key"],
            "cut": tgt["cut"],
            "dialogue_id": tgt["dialogue_id"],
            "duration_s": round(seg_dur, 3),
            "peak_db": round(peak_db, 2),
        })

    characters_out: dict[str, dict[str, Any]] = {}
    for chr_id, segs in sorted(per_chr_segs.items()):
        chr_dir = dest_root / chr_id
        # Cap total concatenated reference audio at 60s (preferring highest-peak clean solo segments)
        selected_segs: list[dict[str, Any]] = []
        acc_dur = 0.0
        for s in sorted(segs, key=lambda x: (-float(x["peak_db"]), -float(x["duration_s"]))):
            if selected_segs and acc_dur + float(s["duration_s"]) > 60.0:
                continue
            selected_segs.append(s)
            acc_dur += float(s["duration_s"])
        if not selected_segs:
            continue
        canon_wav = chr_dir / f"REF-{chr_id}-extracted-voice.wav"
        if not _concat_wavs([s["wav"] for s in selected_segs], canon_wav):
            rejected_silent.append({"chr_id": chr_id, "dialogue_id": "concat", "path": str(canon_wav), "code": "concat_failed"})
            continue
        c_peak = _measure_peak_db(canon_wav)
        if c_peak is None or c_peak <= min_peak_db:
            canon_wav.unlink(missing_ok=True)
            continue
        c_probe = _probe_video(canon_wav) or {}
        dur_val = round(float(c_probe.get("duration_s") or sum(s["duration_s"] for s in selected_segs)), 3)
        f0_val = _estimate_f0(canon_wav)
        clone_ready = bool(f0_val is not None and 1.5 <= dur_val <= 270.0)
        clone_reason: str | None = None
        if f0_val is None:
            clone_reason = "no_voiced_f0_detected"
        elif dur_val < 1.5:
            clone_reason = f"duration_too_short:{dur_val}s"
        elif dur_val > 270.0:
            clone_reason = f"duration_exceeds_fish_audio_cap:{dur_val}s"
        rel_canon = canon_wav.relative_to(project).as_posix() if canon_wav.is_relative_to(project) else str(canon_wav)
        entry_chr: dict[str, Any] = {
            "character_id": chr_id,
            "canonical_wav": rel_canon,
            "sha256": _sha256_file(canon_wav),
            "duration_s": dur_val,
            "peak_db": round(c_peak, 2),
            "median_f0_hz": f0_val,
            "source_clips": sorted({s["source_key"] for s in selected_segs}),
            "dialogue_ids": [s["dialogue_id"] for s in selected_segs],
            "segment_count": len(selected_segs),
            "ready_for_fish_audio_clone": clone_ready,
        }
        if clone_reason:
            entry_chr["clone_readiness_reason"] = clone_reason
        characters_out[chr_id] = entry_chr

    manifest: dict[str, Any] = {
        "format": "extracted-character-voices/1",
        "ok": len(rejected_silent) == 0,
        "min_peak_db": min_peak_db,
        "referenced_chars_skipped": sorted(referenced) if not include_referenced else [],
        "characters": characters_out,
        "skipped": skipped,
        "rejected_silent": rejected_silent,
    }
    if write_manifest and (characters_out or rejected_silent):
        dest_root.mkdir(parents=True, exist_ok=True)
        m_path = dest_root / "extracted-character-voices-v1.json"
        m_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        manifest["manifest_path"] = m_path.relative_to(project).as_posix() if m_path.is_relative_to(project) else str(m_path)
    return manifest


def verify_manifest(project: Path, *, min_peak_db: float = DEFAULT_MIN_PEAK_DB) -> dict[str, Any]:
    project = project.resolve()
    m_path = project / "07_takes" / "extracted_voices" / "extracted-character-voices-v1.json"
    if not m_path.is_file():
        return {"ok": False, "error": "manifest_missing", "path": str(m_path), "problems": ["extracted-character-voices-v1.json missing"]}
    data = _read_json(m_path)
    problems: list[str] = []
    if not data:
        return {"ok": False, "error": "invalid_manifest", "path": str(m_path), "problems": ["manifest unreadable or empty JSON"]}
    if data.get("ok") is not True:
        problems.append("manifest ok flag is not true")
    if data.get("rejected_silent"):
        problems.append(f"manifest contains {len(data['rejected_silent'])} rejected silent item(s)")
    for chr_id, info in (data.get("characters") or {}).items():
        if not isinstance(info, dict):
            continue
        rel = str(info.get("canonical_wav") or "")
        wp = (project / rel) if rel and not Path(rel).is_absolute() else Path(rel)
        if not rel or not wp.resolve().is_relative_to(project.resolve()) or not wp.is_file():
            problems.append(f"{chr_id}: missing or out-of-root {rel}")
            continue
        if not info.get("sha256"):
            problems.append(f"{chr_id}: missing sha256")
        elif _sha256_file(wp) != info["sha256"]:
            problems.append(f"{chr_id}: sha256 mismatch")
        pk = _measure_peak_db(wp)
        if pk is None or pk <= min_peak_db:
            problems.append(f"{chr_id}: silent extracted WAV (peak={pk} dBFS)")
    return {"ok": not problems, "path": str(m_path), "characters": sorted((data.get("characters") or {}).keys()), "problems": problems}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_ext = sub.add_parser("extract")
    p_ext.add_argument("--project", type=Path, required=True)
    p_ext.add_argument("--takes-dir", type=Path, default=None)
    p_ext.add_argument("--out-dir", type=Path, default=None)
    p_ext.add_argument("--include-referenced", action="store_true")
    p_ext.add_argument("--min-peak-db", type=float, default=DEFAULT_MIN_PEAK_DB)
    p_ext.add_argument("--json", action="store_true", dest="as_json")

    p_ver = sub.add_parser("verify")
    p_ver.add_argument("--project", type=Path, required=True)
    p_ver.add_argument("--min-peak-db", type=float, default=DEFAULT_MIN_PEAK_DB)
    p_ver.add_argument("--json", action="store_true", dest="as_json")

    args = parser.parse_args(argv)
    if args.cmd == "extract":
        res = extract_for_project(
            args.project,
            takes_dir=args.takes_dir,
            out_dir=args.out_dir,
            include_referenced=args.include_referenced,
            min_peak_db=args.min_peak_db,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2) if args.as_json else f"extracted={len(res['characters'])} rejected_silent={len(res['rejected_silent'])}")
        return 0 if res.get("ok") else 1
    res = verify_manifest(args.project, min_peak_db=args.min_peak_db)
    print(json.dumps(res, ensure_ascii=False, indent=2) if args.as_json else f"verify ok={res['ok']} problems={res['problems']}")
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
