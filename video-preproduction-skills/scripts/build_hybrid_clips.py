#!/usr/bin/env python3
"""Render local still_motion clips (STILL-<cut>.mp4) for DES-16 Tier M hybrid projects.

Legacy compatibility shim (DES-85): canonical P7 non-generative still-motion rendering now lives in
`video-postproduction-skills/postproduction/hybrid_stills.py` (`postproduction.py finish op="hybrid_still_clip"`).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

from build_animatic import make_motion_filter


def resolve_ffmpeg_bin() -> str:
    env_bin = os.environ.get("VIDEO_SKILLS_FFMPEG")
    if env_bin:
        return env_bin
    candidates: list[str] = []
    if path_bin := shutil.which("ffmpeg"):
        candidates.append(path_bin)
    gpl_bin = Path.home() / ".local" / "opt" / "ffmpeg-gpl" / "ffmpeg"
    if gpl_bin.is_file() and os.access(gpl_bin, os.X_OK):
        candidates.append(str(gpl_bin))
    if Path("/usr/bin/ffmpeg").is_file() and os.access("/usr/bin/ffmpeg", os.X_OK):
        candidates.append("/usr/bin/ffmpeg")
    for cand in candidates:
        p = subprocess.run([cand, "-hide_banner", "-encoders"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if p.returncode == 0 and re.search(r"\blibx264\b", p.stdout):
            return cand
    return candidates[0] if candidates else "ffmpeg"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def detect_video_encoder(ffmpeg_bin: str = "ffmpeg") -> tuple[str, list[str]]:
    proc = subprocess.run(
        [ffmpeg_bin, "-hide_banner", "-encoders"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    out = proc.stdout if proc.returncode == 0 else ""
    if re.search(r"\blibx264\b", out):
        return "libx264", ["-preset", "medium", "-crf", "18"]
    if re.search(r"\blibopenh264\b", out):
        return "libopenh264", ["-b:v", "6M"]
    return "mpeg4", ["-q:v", "3"]


def build_hybrid_clips(
    project_dir: Path,
    *,
    out_dir: Path | None = None,
    aspect: str | None = None,
    fps: int | None = None,
    audio_mode: str = "silent",
    ambient_bed: Path | None = None,
    room_tone_hz: float | None = None,
    ink_contrast: bool = False,
    cuts: list[str] | None = None,
    dry_run: bool = False,
) -> dict:
    root = project_dir.resolve(strict=True)
    header_path = root / "04_board" / "index-header.json"
    index_path = root / "04_board" / "index.csv"
    if not index_path.is_file():
        raise FileNotFoundError(f"Missing index.csv: {index_path}")

    header = json.loads(header_path.read_text(encoding="utf-8")) if header_path.is_file() else {}
    resolved_aspect = aspect or header.get("aspect") or "16:9"
    resolved_fps = int(fps or header.get("fps") or 24)
    target_dir = (out_dir or (root / "07_takes" / "hybrid_stills")).resolve()
    target_dir.mkdir(parents=True, exist_ok=True)
    panels_dir = next(
        (cand for cand in (root / "05_panels", root / "05_sheet" / "images" / "panels", root / "05_sheets") if cand.is_dir()),
        root / "05_panels",
    )
    cut_filter = set(cuts or [])

    with index_path.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    selected = [
        row
        for row in rows
        if (row.get("render_mode") or "").strip() == "still_motion"
        and (not cut_filter or row["cut"].strip() in cut_filter)
    ]

    ffmpeg_bin = resolve_ffmpeg_bin()
    encoder, enc_args = detect_video_encoder(ffmpeg_bin)
    clips: list[dict] = []
    for row in selected:
        cut_id = row["cut"].strip()
        panel_id = row["panels"].split(";")[0].strip()
        dur = round(float(row["t_end"]) - float(row["t_start"]), 3)
        if dur <= 0:
            raise ValueError(f"{cut_id}: positive duration required, got {dur}")
        frames = max(1, int(round(dur * resolved_fps)))
        panel_path = panels_dir / f"{panel_id}.png"
        if not panel_path.is_file():
            raise FileNotFoundError(f"Missing panel image: {panel_path}")
        panel_sha = sha256_file(panel_path)
        out_mp4 = target_dir / f"STILL-{cut_id}.mp4"
        out_sha: str | None = None

        if not dry_run:
            vf = make_motion_filter(
                row.get("camera", ""),
                row.get("transition_out", ""),
                frames,
                ink_contrast,
                resolved_aspect,
            )
            if resolved_fps != 24:
                vf = vf.replace(":fps=24", f":fps={resolved_fps}")
            cmd = [
                ffmpeg_bin,
                "-y",
                "-loop",
                "1",
                "-t",
                f"{dur:.3f}",
                "-i",
                str(panel_path),
            ]
            if ambient_bed is not None and ambient_bed.is_file():
                cmd += ["-stream_loop", "-1", "-t", f"{dur:.3f}", "-i", str(ambient_bed)]
            elif room_tone_hz is not None and room_tone_hz > 0:
                cmd += ["-f", "lavfi", "-i", f"anoisesrc=color=pink:amplitude=0.008:sample_rate=48000:duration={dur:.3f}"]
            elif audio_mode == "silent":
                cmd += ["-f", "lavfi", "-i", f"anullsrc=r=48000:cl=stereo:d={dur:.3f}"]
            cmd += [
                "-vf",
                vf,
                "-t",
                f"{dur:.3f}",
                "-r",
                str(resolved_fps),
                "-c:v",
                encoder,
                *enc_args,
                "-pix_fmt",
                "yuv420p",
            ]
            if (ambient_bed is not None and ambient_bed.is_file()) or (room_tone_hz is not None and room_tone_hz > 0) or audio_mode == "silent":
                cmd += ["-c:a", "aac", "-ar", "48000", "-ac", "2", "-b:a", "192k", "-shortest"]
            else:
                cmd += ["-an"]
            cmd.append(str(out_mp4))
            proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            if proc.returncode != 0:
                raise RuntimeError(f"ffmpeg failed for {cut_id} ({proc.returncode}):\n{proc.stderr[-1000:]}")
            out_sha = sha256_file(out_mp4)

        clips.append(
            {
                "cut": cut_id,
                "panel": panel_id,
                "panel_path": str(panel_path),
                "source_panel_sha256": panel_sha,
                "output_path": str(out_mp4),
                "output_sha256": out_sha,
                "duration_s": dur,
                "render_mode": "still_motion",
                "requires_post_audio_bed": not ((ambient_bed is not None and ambient_bed.is_file()) or (room_tone_hz is not None and room_tone_hz > 0)),
            }
        )

    manifest = {
        "schema_version": 1,
        "project_root": str(root),
        "aspect": resolved_aspect,
        "fps": resolved_fps,
        "audio_mode": audio_mode,
        "ffmpeg_bin": ffmpeg_bin,
        "encoder": encoder,
        "dry_run": dry_run,
        "clips": clips,
    }
    manifest_path = target_dir / "hybrid-still-manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    manifest["manifest_path"] = str(manifest_path)
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_dir", type=Path)
    parser.add_argument("--out-dir", type=Path, default=None)
    parser.add_argument("--aspect", default=None)
    parser.add_argument("--fps", type=int, default=None)
    parser.add_argument("--audio-mode", choices=("silent", "none"), default="silent")
    parser.add_argument("--ambient-bed", type=Path, default=None, help="Looping ambient/room-tone WAV to avoid dead-silent intermediate clips (DES-76)")
    parser.add_argument("--room-tone-hz", type=float, default=None, help="Generate subtle pink-noise room tone bed (DES-76)")
    parser.add_argument("--ink-contrast", action="store_true")
    parser.add_argument("--cut", action="append", default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    manifest = build_hybrid_clips(
        args.project_dir,
        out_dir=args.out_dir,
        aspect=args.aspect,
        fps=args.fps,
        audio_mode=args.audio_mode,
        ambient_bed=args.ambient_bed,
        room_tone_hz=args.room_tone_hz,
        ink_contrast=args.ink_contrast,
        cuts=args.cut,
        dry_run=args.dry_run,
    )
    if args.json:
        print(json.dumps(manifest, ensure_ascii=False, indent=2))
    else:
        print(f"Hybrid still clips: {len(manifest['clips'])} ({manifest['manifest_path']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
