#!/usr/bin/env python3
"""Zero-Silent-Video Gate (DES-76): forbid mute or dead-silent video exports at every stage.

Lint codes:
  NSV01 (error)   video file has no audio stream
  NSV02 (error)   video audio stream is dead silence (max_volume <= min_peak_db)
  NSV03 (error)   prompt, sidecar, payload, or finishing config requests mute output
  NSV04 (warning) extended unscripted dead-silence dropout inside audio track

Exit codes:
  0 pass (warnings allowed)
  1 error (NSV01 / NSV02 / NSV03)
  2 invalid input
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

DEFAULT_MIN_PEAK_DB = -55.0
DEFAULT_MAX_SILENT_GAP_S = 2.5
VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}

_MAX_VOL_RE = re.compile(r"max_volume:\s*(-?[0-9]+(?:\.[0-9]+)?|inf|-inf)\s*dB", re.I)
_MEAN_VOL_RE = re.compile(r"mean_volume:\s*(-?[0-9]+(?:\.[0-9]+)?|inf|-inf)\s*dB", re.I)
_SILENCE_DUR_RE = re.compile(r"silence_duration:\s*([0-9]+(?:\.[0-9]+)?)")
_MUTE_PROMPT_RE = re.compile(r"(?i:\bno\s+audio\b|무음\s*컷)|\bSILENT\.\s*(?:무음|Nobody\s+speaks)")


def _read_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def _finding(code: str, severity: str, target: str, message: str, **extra: Any) -> dict[str, Any]:
    out = {"code": code, "severity": severity, "target": target, "message": message}
    out.update(extra)
    return out


def check_video_file(
    video_path: Path,
    *,
    min_peak_db: float = DEFAULT_MIN_PEAK_DB,
    max_silent_gap_s: float = DEFAULT_MAX_SILENT_GAP_S,
) -> dict[str, Any]:
    """Verify a video file contains a real, non-silent audio stream."""
    path = video_path.resolve()
    if not path.is_file():
        return {"ok": False, "path": str(path), "error": "file_not_found", "findings": []}
    ffprobe = shutil.which("ffprobe")
    ffmpeg = shutil.which("ffmpeg")
    if not ffprobe or not ffmpeg:
        return {"ok": False, "path": str(path), "error": "ffmpeg_or_ffprobe_missing", "findings": []}

    try:
        p_probe = subprocess.run(
            [
                ffprobe, "-v", "error", "-select_streams", "a",
                "-show_entries", "stream=index,codec_name,sample_rate,channels:format=duration",
                "-of", "json", str(path),
            ],
            capture_output=True, text=True, timeout=20, check=False,
        )
    except subprocess.TimeoutExpired:
        return {"ok": False, "path": str(path), "error": "ffprobe_timeout", "findings": []}
    if p_probe.returncode != 0:
        return {"ok": False, "path": str(path), "error": "ffprobe_failed", "findings": []}
    try:
        parsed_probe = json.loads(p_probe.stdout or "{}")
        streams = parsed_probe.get("streams") or []
        raw_dur = (parsed_probe.get("format") or {}).get("duration")
        dur_s = float(raw_dur) if raw_dur not in (None, "", "N/A") else 0.0
    except (json.JSONDecodeError, TypeError, ValueError):
        streams = []
        dur_s = 0.0

    findings: list[dict[str, Any]] = []
    if not streams:
        findings.append(_finding(
            "NSV01", "error", str(path),
            "Video has no audio stream (zero-silent-video contract DES-76 violated).",
        ))
        return {"ok": False, "path": str(path), "has_audio": False, "peak_db": None, "findings": findings}

    try:
        p_vol = subprocess.run(
            [
                ffmpeg, "-hide_banner", "-v", "info", "-xerror", "-i", str(path),
                "-map", "0:a:0", "-vn",
                "-af", f"volumedetect,silencedetect=noise={min_peak_db:.1f}dB:d={max_silent_gap_s:.2f}",
                "-f", "null", "-",
            ],
            capture_output=True, text=True, timeout=60, check=False,
        )
    except subprocess.TimeoutExpired:
        return {"ok": False, "path": str(path), "error": "ffmpeg_timeout", "findings": []}
    if p_vol.returncode != 0:
        return {"ok": False, "path": str(path), "error": "ffmpeg_decode_failed", "findings": []}
    stderr_txt = p_vol.stderr or ""
    m_vol = _MAX_VOL_RE.search(stderr_txt)
    m_mean = _MEAN_VOL_RE.search(stderr_txt)
    peak_db: float | None = None
    mean_db: float | None = None
    corrupt_inf = False
    if m_vol:
        raw = m_vol.group(1).lower()
        if raw == "inf":
            corrupt_inf = True
            peak_db = 0.0
        else:
            peak_db = -120.0 if raw == "-inf" else float(raw)
    if m_mean:
        raw_m = m_mean.group(1).lower()
        mean_db = -120.0 if raw_m == "-inf" else (0.0 if raw_m == "inf" else float(raw_m))
    gaps = [float(x) for x in _SILENCE_DUR_RE.findall(stderr_txt)]

    if corrupt_inf:
        findings.append(_finding(
            "NSV02", "error", str(path),
            "Video audio stream has corrupt/overflowed +inf dBFS peak.",
            peak_db=peak_db,
        ))
    elif peak_db is None or peak_db <= min_peak_db:
        findings.append(_finding(
            "NSV02", "error", str(path),
            f"Video audio stream is dead silence (max_volume={peak_db} dBFS <= {min_peak_db} dBFS).",
            peak_db=peak_db,
        ))
    elif dur_s > 0.5 and sum(gaps) / dur_s >= 0.98 and mean_db is not None and mean_db <= min_peak_db:
        findings.append(_finding(
            "NSV02", "error", str(path),
            f"Video audio stream is effectively silent ({sum(gaps):.2f}s/{dur_s:.2f}s silent, mean_volume={mean_db} dBFS <= {min_peak_db} dBFS).",
            peak_db=peak_db,
            mean_db=mean_db,
        ))
    elif gaps:
        findings.append(_finding(
            "NSV04", "warning", str(path),
            f"Detected {len(gaps)} silence dropout gap(s) >= {max_silent_gap_s:.2f}s (max={max(gaps):.2f}s).",
            max_gap_s=round(max(gaps), 3),
            gap_count=len(gaps),
        ))

    has_error = any(f["severity"] == "error" for f in findings)
    return {
        "ok": not has_error,
        "path": str(path),
        "has_audio": True,
        "audio_streams": len(streams),
        "peak_db": peak_db,
        "mean_db": mean_db,
        "duration_s": round(dur_s, 3),
        "findings": findings,
    }


def _exempt_hybrid_plates(root: Path) -> set[Path]:
    """Return resolved paths of intermediate 07_takes/hybrid_stills plates flagged requires_post_audio_bed."""
    m_path = root / "07_takes" / "hybrid_stills" / "hybrid-still-manifest.json"
    data = _read_json(m_path)
    if not data:
        return set()
    exempt: set[Path] = set()
    for clip in data.get("clips") or []:
        if not isinstance(clip, dict) or not clip.get("requires_post_audio_bed"):
            continue
        rel = str(clip.get("path") or clip.get("output") or "").strip()
        if not rel:
            continue
        p = Path(rel)
        resolved = p.resolve() if p.is_absolute() else (root / p).resolve()
        # Safety boundary: only exempt pre-mix plates inside 07_takes/hybrid_stills
        hs_root = (root / "07_takes" / "hybrid_stills").resolve()
        if resolved.is_relative_to(hs_root):
            exempt.add(resolved)
    return exempt


def _walk_json_mute_flags(obj: Any, target: str, findings: list[dict[str, Any]], path: str = "") -> None:
    if isinstance(obj, dict):
        if obj.get("mix_mode") == "silent_master":
            where = f"{target}:{path}" if path else target
            findings.append(_finding("NSV03", "error", where, "Finishing config requests mix_mode='silent_master'"))
        if obj.get("audio_policy") in ("none", "insert_silence"):
            where = f"{target}:{path}" if path else target
            findings.append(_finding("NSV03", "error", where, f"Encode config requests audio_policy={obj.get('audio_policy')!r} (mute output)"))
        for k, v in obj.items():
            sub_path = f"{path}.{k}" if path else str(k)
            _walk_json_mute_flags(v, target, findings, sub_path)
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            _walk_json_mute_flags(item, target, findings, f"{path}[{i}]")


def _is_user_silent_animatic(root: Path) -> bool:
    gpr = _read_json(root / "00_brief" / "GPR.json") or {}
    if gpr.get("route") != "R-ANIMATIC":
        return False
    hdr = _read_json(root / "04_board" / "index-header.json") or {}
    brf = _read_json(root / "00_brief" / "direction-brief.json") or {}
    return hdr.get("silent_basis") == "user_request" or brf.get("silent_basis") == "user_request"


def _exempt_premix_takes(root: Path) -> set[Path]:
    """Exempt pre-mix 07_takes videos that legitimately await Wave 2 / Post audio bedding."""
    exempt = _exempt_hybrid_plates(root)
    takes_dir = root / "07_takes"
    if not takes_dir.is_dir():
        return exempt
    separate_ids: set[str] = set()
    pstate = _read_json(root / "production-state-v1.json") or {}
    for clip in ((pstate.get("batch") or {}).get("clips") or []):
        if isinstance(clip, dict):
            cid = str(clip.get("id") or "")
            if cid.startswith("PV-") or str(clip.get("audio_path") or "").lower() == "separate":
                separate_ids.add(cid)
            for s in clip.get("shots") or []:
                if isinstance(s, str):
                    if cid.startswith("PV-") or str(clip.get("audio_path") or "").lower() == "separate":
                        separate_ids.add(s)
    board_path = root / "04_board" / "index.csv"
    if board_path.is_file():
        import csv  # noqa: PLC0415
        try:
            with board_path.open(newline="", encoding="utf-8-sig") as bf:
                for row in csv.DictReader(bf):
                    cut = (row.get("cut") or "").strip()
                    if not cut:
                        continue
                    if (row.get("render_mode") or "").strip().lower() == "previs_v2v" or (row.get("cut_audio_path") or "").strip().lower() == "separate":
                        separate_ids.add(cut)
                        separate_ids.add(f"PV-{cut}")
        except OSError:
            pass
    previs_dir = root / "04_board" / "previs"
    if previs_dir.is_dir():
        for mf in previs_dir.glob("*/previs-v2v-manifest.json"):
            mdata = _read_json(mf) or {}
            if mdata.get("audio_stripped"):
                cut = mf.parent.name
                separate_ids.add(cut)
                separate_ids.add(f"PV-{cut}")
    for vp in takes_dir.rglob("*"):
        if not vp.is_file() or vp.suffix.lower() not in VIDEO_EXTS:
            continue
        stem_up = vp.stem.upper()
        name_low = vp.name.lower()
        if "review" in name_low and ("production-review" in name_low or vp.parent.name == "review"):
            exempt.add(vp.resolve())
            continue
        if stem_up.startswith("PV-") or any(vp.stem.startswith(sid) for sid in separate_ids if sid):
            exempt.add(vp.resolve())
    return exempt


def check_project(
    project: Path,
    *,
    stage: str = "all",
    min_peak_db: float = DEFAULT_MIN_PEAK_DB,
    max_silent_gap_s: float = DEFAULT_MAX_SILENT_GAP_S,
    require_videos: bool = False,
) -> dict[str, Any]:
    """Audit prompts, finishing specs, and exported video files in a project against DES-76."""
    root = project.resolve()
    findings: list[dict[str, Any]] = []
    videos_checked = 0
    intermediate_plates_skipped: list[str] = []

    if _is_user_silent_animatic(root):
        return {
            "ok": True,
            "project": str(root),
            "stage": stage,
            "videos_checked": 0,
            "intermediate_plates_skipped": [],
            "exempted_user_silent_animatic": True,
            "error_count": 0,
            "warning_count": 0,
            "findings": [],
        }

    if stage in ("all", "pre"):
        prompt_dir = root / "06_prompt"
        if prompt_dir.is_dir():
            for mf in sorted(prompt_dir.glob("VPR-*.map.json")):
                side = _read_json(mf) or {}
                if str(side.get("audio_path") or "").lower() == "silent":
                    findings.append(_finding("NSV03", "error", mf.name, "Sidecar requests audio_path='silent'"))
                for sh in side.get("shots") or []:
                    if isinstance(sh, dict) and str(sh.get("cut_audio_path") or "").lower() == "silent":
                        findings.append(_finding("NSV03", "error", f"{mf.name}:{sh.get('cut')}", "Shot requests cut_audio_path='silent'"))
            for pf in sorted(prompt_dir.glob("VPR-*.md")):
                txt = pf.read_text(encoding="utf-8", errors="ignore")
                if _MUTE_PROMPT_RE.search(txt):
                    findings.append(_finding("NSV03", "error", pf.name, "Prompt contains mute/no-audio directive"))
            for pay in sorted(prompt_dir.glob("VPR-*.payload.json")):
                pdata = _read_json(pay) or {}
                if _MUTE_PROMPT_RE.search(str(pdata.get("prompt") or "")):
                    findings.append(_finding("NSV03", "error", pay.name, "Compiled payload prompt requests mute output"))
                pparams = pdata.get("provider_params") if isinstance(pdata.get("provider_params"), dict) else {}
                if pparams.get("generate_audio") is False or pparams.get("enable_audio") is False:
                    findings.append(_finding("NSV03", "error", pay.name, "Compiled payload provider_params disables audio generation"))

    if stage in ("all", "pro", "post"):
        scan_dirs: list[Path] = []
        if stage in ("all", "pro"):
            scan_dirs.append(root / "07_takes")
        if stage in ("all", "post"):
            # Delivered/final outputs and top-level 08_post renders are strictly checked;
            # SoundCraft / conform / tmp work subdirs inside 08_post are skipped below.
            scan_dirs.extend([root / "08_post", root / "08_final", root / "09_delivery", root / "09_makingof"])
        exempt_plates = _exempt_premix_takes(root) if stage in ("all", "pro") else set()
        post_root = (root / "08_post").resolve()
        for d in scan_dirs:
            if not d.is_dir():
                continue
            for vp in sorted(
                p for p in d.rglob("*")
                if p.is_file() and p.suffix.lower() in VIDEO_EXTS and ".part." not in p.name
            ):
                resolved_vp = vp.resolve()
                if resolved_vp in exempt_plates and d == (root / "07_takes"):
                    intermediate_plates_skipped.append(resolved_vp.relative_to(root).as_posix())
                    continue
                if d.resolve() == post_root:
                    # Skip SoundCraft / work intermediate subdirectories inside 08_post
                    rel_parts = {part.lower() for part in resolved_vp.relative_to(post_root).parts[:-1]}
                    if rel_parts & {"work", "tmp", "soundcraft", "picture", "conform", "intermediates"}:
                        intermediate_plates_skipped.append(resolved_vp.relative_to(root).as_posix())
                        continue
                videos_checked += 1
                res = check_video_file(vp, min_peak_db=min_peak_db, max_silent_gap_s=max_silent_gap_s)
                if res.get("error"):
                    findings.append(_finding(
                        "NSV01", "error", vp.relative_to(root).as_posix(),
                        f"Video probe/decode failed ({res['error']}).",
                    ))
                findings.extend(res.get("findings") or [])

    if require_videos and videos_checked == 0:
        findings.append(_finding(
            "NSV01", "error", str(root),
            f"No video files found in target stage directories ({stage}) with --require-videos.",
        ))

    if stage in ("all", "post"):
        for d in (root / "08_post", root / "08_final", root / "09_delivery"):
            if not d.is_dir():
                continue
            for jf in sorted(d.rglob("*.json")):
                data = _read_json(jf) or {}
                _walk_json_mute_flags(data, jf.relative_to(root).as_posix(), findings)

    has_error = any(f["severity"] == "error" for f in findings)
    return {
        "ok": not has_error,
        "project": str(root),
        "stage": stage,
        "videos_checked": videos_checked,
        "intermediate_plates_skipped": intermediate_plates_skipped,
        "error_count": sum(1 for f in findings if f["severity"] == "error"),
        "warning_count": sum(1 for f in findings if f["severity"] == "warning"),
        "findings": findings,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_vid = sub.add_parser("check-video")
    p_vid.add_argument("video", type=Path)
    p_vid.add_argument("--min-peak-db", type=float, default=DEFAULT_MIN_PEAK_DB)
    p_vid.add_argument("--max-silent-gap-s", type=float, default=DEFAULT_MAX_SILENT_GAP_S)
    p_vid.add_argument("--json", action="store_true", dest="as_json")

    p_proj = sub.add_parser("check-project")
    p_proj.add_argument("--project", type=Path, required=True)
    p_proj.add_argument("--stage", choices=("all", "pre", "pro", "post"), default="all")
    p_proj.add_argument("--min-peak-db", type=float, default=DEFAULT_MIN_PEAK_DB)
    p_proj.add_argument("--max-silent-gap-s", type=float, default=DEFAULT_MAX_SILENT_GAP_S)
    p_proj.add_argument("--require-videos", action="store_true")
    p_proj.add_argument("--json", action="store_true", dest="as_json")

    args = parser.parse_args(argv)
    if args.cmd == "check-video":
        if not args.video.is_file():
            print(json.dumps({"ok": False, "error": "file_not_found"}) if args.as_json else f"missing: {args.video}")
            return 2
        res = check_video_file(args.video, min_peak_db=args.min_peak_db, max_silent_gap_s=args.max_silent_gap_s)
        if res.get("error"):
            print(json.dumps(res, ensure_ascii=False, indent=2) if args.as_json else f"error: {res['error']}")
            return 2
        print(json.dumps(res, ensure_ascii=False, indent=2) if args.as_json else f"ok={res['ok']} peak_db={res.get('peak_db')} findings={len(res['findings'])}")
        return 0 if res["ok"] else 1

    if not args.project.is_dir():
        print(json.dumps({"ok": False, "error": "project_not_found"}) if args.as_json else f"missing: {args.project}")
        return 2
    res = check_project(
        args.project,
        stage=args.stage,
        min_peak_db=args.min_peak_db,
        max_silent_gap_s=args.max_silent_gap_s,
        require_videos=args.require_videos,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2) if args.as_json else f"ok={res['ok']} errors={res['error_count']} warnings={res['warning_count']}")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
