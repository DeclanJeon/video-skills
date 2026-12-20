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
VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm"}

_MAX_VOL_RE = re.compile(r"max_volume:\s*(-?[0-9]+(?:\.[0-9]+)?|inf|-inf)\s*dB", re.I)
_SILENCE_DUR_RE = re.compile(r"silence_duration:\s*([0-9]+(?:\.[0-9]+)?)")
_MUTE_PROMPT_RE = re.compile(r"\bno\s+audio\b|\bSILENT\.\s*무음|무음\s*컷", re.I)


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

    p_probe = subprocess.run(
        [
            ffprobe, "-v", "error", "-select_streams", "a",
            "-show_entries", "stream=index,codec_name,sample_rate,channels",
            "-of", "json", str(path),
        ],
        capture_output=True, text=True, timeout=20, check=False,
    )
    if p_probe.returncode != 0:
        return {"ok": False, "path": str(path), "error": "ffprobe_failed", "findings": []}
    try:
        streams = (json.loads(p_probe.stdout or "{}")).get("streams") or []
    except json.JSONDecodeError:
        streams = []

    findings: list[dict[str, Any]] = []
    if not streams:
        findings.append(_finding(
            "NSV01", "error", str(path),
            "Video has no audio stream (zero-silent-video contract DES-76 violated).",
        ))
        return {"ok": False, "path": str(path), "has_audio": False, "peak_db": None, "findings": findings}

    p_vol = subprocess.run(
        [ffmpeg, "-hide_banner", "-v", "info", "-i", str(path), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True, timeout=60, check=False,
    )
    m_vol = _MAX_VOL_RE.search(p_vol.stderr or "")
    peak_db: float | None = None
    if m_vol:
        raw = m_vol.group(1).lower()
        peak_db = -120.0 if raw in ("-inf", "inf") else float(raw)
    if peak_db is None or peak_db <= min_peak_db:
        findings.append(_finding(
            "NSV02", "error", str(path),
            f"Video audio stream is dead silence (max_volume={peak_db} dBFS <= {min_peak_db} dBFS).",
            peak_db=peak_db,
        ))
    else:
        p_sil = subprocess.run(
            [
                ffmpeg, "-hide_banner", "-v", "info", "-i", str(path),
                "-af", f"silencedetect=noise={min_peak_db:.1f}dB:d={max_silent_gap_s:.2f}",
                "-f", "null", "-",
            ],
            capture_output=True, text=True, timeout=60, check=False,
        )
        gaps = [float(x) for x in _SILENCE_DUR_RE.findall(p_sil.stderr or "")]
        if gaps:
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

    if stage in ("all", "pro", "post"):
        scan_dirs: list[Path] = []
        if stage in ("all", "pro"):
            scan_dirs.append(root / "07_takes")
        if stage in ("all", "post"):
            scan_dirs.extend([root / "08_post", root / "09_delivery"])
        exempt_plates = _exempt_hybrid_plates(root) if stage in ("all", "pro") else set()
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
                videos_checked += 1
                res = check_video_file(vp, min_peak_db=min_peak_db, max_silent_gap_s=max_silent_gap_s)
                findings.extend(res.get("findings") or [])

    if require_videos and videos_checked == 0:
        findings.append(_finding(
            "NSV01", "error", str(root),
            f"No video files found in target stage directories ({stage}) with --require-videos.",
        ))

    if stage in ("all", "post"):
        for d in (root / "08_post", root / "09_delivery"):
            if not d.is_dir():
                continue
            for jf in sorted(d.rglob("*.json")):
                data = _read_json(jf) or {}
                if data.get("mix_mode") == "silent_master":
                    findings.append(_finding("NSV03", "error", jf.relative_to(root).as_posix(), "Finishing config requests mix_mode='silent_master'"))
                if data.get("audio_policy") == "none":
                    findings.append(_finding("NSV03", "error", jf.relative_to(root).as_posix(), "Encode config requests audio_policy='none' (mute output)"))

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
