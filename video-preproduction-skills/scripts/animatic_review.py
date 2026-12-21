#!/usr/bin/env python3
"""ANIM / QA-A — animatic (rough cut) review gate CLI (DES-64).

Subcommands (all take --project <ROOT> and --json):
  build   render a versioned silent animatic from 04_board/index.csv + panels (idempotent)
  pack    extract per-cut mid frames, build the review sheet + template, pin hashes
  record  validate a filled review.json and write reviews/review-rN.json + qa/QAR-A-rN.md
  verify  pure evaluation shared with cp2/stage_gate (exit 0 pass / 1 fail|stale / 3 unverified)
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
from fractions import Fraction
import json
import os
from pathlib import Path
import re
import shutil
import shutil as _shutil
import subprocess
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from cp2 import animatic_gate as gate  # noqa: E402
from cp2.animatic_gate import (  # noqa: E402
    AXES, ISSUE_TARGETS, SCHEMA_BUILD, SCHEMA_REVIEW, SCHEMA_SHEET,
    build_id as make_build_id, canonical, compute_build_key, cut_input_sha,
    latest_build, load_sheet_cells, resolve_cam_doc, resolve_panel, resolve_story_docs,
    sha256_bytes, sha256_file,
)
import timeline_check  # noqa: E402

try:
    from PIL import Image, ImageDraw, ImageFont
except Exception:  # pragma: no cover - Pillow is a preflight dependency
    Image = ImageDraw = ImageFont = None  # type: ignore[assignment]

FONT_CANDIDATES_BOLD = (
    "/usr/share/fonts/truetype/nanum/NanumSquareNeo-cBd.ttf",
    "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
    "~/.local/share/fonts/Nanum/NanumSquareNeo-cBd.ttf",
)
FONT_CANDIDATES_REGULAR = (
    "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "~/.local/share/fonts/Nanum/NanumSquareR.ttf",
)
MOTION_KEYWORDS = (
    ("crash zoom", ("crash zoom", "shake")),
    ("snap", ("snap", "blackout")),
    ("tilt-up", ("tilt-up", "low angle")),
    ("pan right", ("pan right",)),
    ("pan left", ("pan left",)),
    ("pull-back", ("pull-back", "pull back")),
    ("zoom", ("zoom", "push", "tight close-up")),
)
UNFILLED = re.compile(r"^\s*[/|]\s*$|\b(?:TBD|TODO|PENDING)\b|<|>|^\s*$", re.I)


# ---------------------------------------------------------------- small helpers
def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _rel(project: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(project.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _to_frac(value: Any) -> Fraction:
    return Fraction(str(value).strip())


def _parse_fps(header: dict[str, Any], override: Any = None) -> Fraction:
    raw = override if override is not None else (header.get("fps") or 24)
    fps = _to_frac(raw)
    if fps <= 0:
        raise ValueError(f"invalid fps: {raw}")
    return fps


def _aspect(header: dict[str, Any]) -> tuple[str, int, int]:
    raw = str(header.get("aspect") or "16:9").strip()
    delivery = str(header.get("delivery_aspect") or "").strip()
    vertical = raw in ("9:16", "r9_16", "9x16") or delivery in ("9:16", "r9_16", "9x16")
    if vertical:
        return "9:16", 1080, 1920
    return "16:9", 1920, 1080


def _expand_panels(raw: str, cut: str) -> list[str]:
    out: list[str] = []
    for token in (raw or "").split(";"):
        token = token.strip()
        if not token:
            continue
        out.append(f"{cut}-{token}" if re.fullmatch(r"P\d+", token) else token)
    return out


def _motion_keyword(text: str) -> str | None:
    low = (text or "").lower()
    for canonical_kw, needles in MOTION_KEYWORDS:
        if any(n in low for n in needles):
            return canonical_kw
    return None


def _resolve_motion(project: Path, camera_cell: str) -> tuple[str, str, dict[str, str]]:
    """Return (motion_text, motion_source, cam_artifacts{ref: sha}).

    motion_text carries the keyword the filter vocabulary understands."""
    modifier = ""
    m = re.search(r"\(([^)]*)\)", camera_cell or "")
    if m:
        modifier = m.group(1)
    kw = _motion_keyword(modifier)
    if kw:
        return modifier, "modifier", {}
    pin_match = re.search(r"CAM-\d+(?:@v\d+)?", camera_cell or "")
    if pin_match:
        ref = pin_match.group(0)
        path = resolve_cam_doc(project, ref)
        if path is not None:
            text = path.read_text(encoding="utf-8", errors="replace")
            kw2 = _motion_keyword(text)
            if kw2:
                return kw2, "artifact", {ref: sha256_file(path)}
    return "", "static", {}


def _run(cmd: list[str]) -> None:
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"Command failed ({proc.returncode}): {' '.join(cmd)}\n{proc.stderr[-1000:]}")


def _probe_frames(path: Path) -> int:
    proc = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames",
         "-show_entries", "stream=nb_read_frames", "-of", "default=nw=1:nk=1", str(path)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {proc.stderr[-300:]}")
    return int((proc.stdout or "0").strip() or 0)


def _pick_font(size: int, bold: bool = False):
    for cand in (FONT_CANDIDATES_BOLD if bold else FONT_CANDIDATES_REGULAR) + FONT_CANDIDATES_REGULAR + FONT_CANDIDATES_BOLD:
        path = Path(os.path.expanduser(cand))
        if path.is_file():
            try:
                return ImageFont.truetype(str(path), size)
            except OSError:
                continue
    return ImageFont.load_default()


def _wrap(draw, text: str, font, width: int) -> list[str]:
    lines: list[str] = []
    for para in str(text or "").splitlines() or [""]:
        words = para.split(" ")
        current = ""
        for word in words:
            candidate = f"{current} {word}".strip()
            if draw.textlength(candidate, font=font) <= width:
                current = candidate
                continue
            if current:
                lines.append(current)
            current = word
        lines.append(current)
    return lines or [""]


def _blocking(findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [f for f in findings if f.get("severity", "blocking") == "blocking"]


def _add(findings: list[dict[str, Any]], code: str, target: str, message: str, *, severity: str = "blocking") -> None:
    findings.append({"code": code, "target": target, "message": message, "severity": severity})


# ---------------------------------------------------------------- build
def build_project(project: Path, *, fps: Any = None, no_audio: bool = True, ink_contrast: bool = True) -> dict[str, Any]:
    project = Path(project).resolve()
    index_path = project / "04_board/index.csv"
    header_path = project / "04_board/index-header.json"
    findings: list[dict[str, Any]] = []
    if not index_path.is_file() or not header_path.is_file():
        missing = "04_board/index.csv" if not index_path.is_file() else "04_board/index-header.json"
        return {"ok": False, "exit_code": 2, "problems": [f"missing {missing}"], "findings": []}
    header = _read_json(header_path) or {}
    with index_path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        return {"ok": False, "exit_code": 2, "problems": ["04_board/index.csv has no rows"], "findings": []}
    runtime = header.get("runtime_s")
    if runtime is None:
        _add(findings, "AM01", "index-header.json", "runtime_s missing")
        runtime = rows[-1].get("t_end") or "0"
    try:
        fps_f = _parse_fps(header, fps)
    except ValueError as exc:
        return {"ok": False, "exit_code": 2, "problems": [str(exc)], "findings": []}
    aspect, width, height = _aspect(header)
    # timeline structural checks (reuse timeline_check)
    try:
        tl = timeline_check.check_timeline(rows, str(runtime))
        for item in tl:
            sev = "advisory" if item.get("severity") == "warning" else "blocking"
            _add(findings, str(item.get("code") or "TL"), str(item.get("target") or "-"), str(item.get("message") or ""), severity=sev)
    except Exception as exc:  # invalid timing values
        _add(findings, "AM01", "index.csv", f"timeline check failed: {exc}")
    cells, sidecars = load_sheet_cells(project)
    story_docs, story_findings = resolve_story_docs(project, header)
    findings.extend(story_findings)
    inputs_sheets = {_rel(project, s): sha256_file(s) for s in sidecars}
    inputs_panels: dict[str, str] = {}
    inputs_cam: dict[str, str] = {}
    cuts_out: list[dict[str, Any]] = []
    sheet_refs: list[dict[str, Any]] = []
    render_plan: list[dict[str, Any]] = []
    cursor = 0
    for row in rows:
        cut = (row.get("cut") or "").strip()
        try:
            t_start = _to_frac(row.get("t_start") or "0")
            t_end = _to_frac(row.get("t_end") or "0")
        except (ValueError, ZeroDivisionError):
            _add(findings, "AM01", cut or "-", "invalid t_start/t_end")
            continue
        if t_end <= t_start:
            _add(findings, "AM01", cut, "t_end must be greater than t_start")
            continue
        frame_in = round(t_start * fps_f)
        frame_out = round(t_end * fps_f)
        frames = frame_out - frame_in
        if frames <= 0:
            _add(findings, "AM03", cut, f"quantized frame span is {frames} (need >= 1)")
            continue
        panel_ids = _expand_panels(row.get("panels") or "", cut)
        if not panel_ids:
            _add(findings, "AM02", cut, "no panels listed")
            continue
        panel_paths: dict[str, Path] = {}
        for pid in panel_ids:
            path = resolve_panel(project, cut, pid, cells)
            if path is None:
                _add(findings, "AM02", cut, f"panel image missing: {pid}")
                continue
            panel_paths[pid] = path
            inputs_panels[pid] = sha256_file(path)
        if len(panel_paths) != len(panel_ids):
            continue
        camera_cell = row.get("camera") or ""
        motion_text, motion_source, cam_docs = _resolve_motion(project, camera_cell)
        inputs_cam.update(cam_docs)
        if motion_source == "static" and re.search(r"CAM-\d+", camera_cell):
            _add(findings, "AM04", cut, "camera motion unresolved from CAM pin (static fallback)", severity="advisory")
        transition_out = row.get("transition_out") or ""
        sheet_cell = (row.get("sheet") or "").strip()
        sheet_ref = None
        if sheet_cell:
            m = re.fullmatch(r"([^#]+)(?:#([^#]+))?", sheet_cell)
            if m:
                sidecar_path = project / "05_sheet" / f"{Path(m.group(1)).stem}.cells.json"
                sidecar = _read_json(sidecar_path)
                cell_id = m.group(2)
                found_cell = None
                if isinstance(sidecar, dict) and cell_id:
                    for cell in sidecar.get("cells") or []:
                        if isinstance(cell, dict) and cell.get("cell") == cell_id:
                            found_cell = cell
                            break
                if found_cell is None:
                    _add(findings, "AM07", cut, f"sheet ref unresolved: {sheet_cell}", severity="advisory")
                else:
                    sheet_ref = {"cut": cut, "sheet": sheet_cell, "cell": cell_id,
                                 "panel": found_cell.get("panel"), "image": found_cell.get("image")}
                    sheet_refs.append(sheet_ref)
        input_fields = {
            "row": {k: row.get(k, "") for k in sorted(row.keys())},
            "panels": {pid: inputs_panels[pid] for pid in panel_paths},
            "frame_in": frame_in,
            "frame_out": frame_out,
            "motion": {"source": motion_source, "text": motion_text},
        }
        rendered_start = cursor / fps_f
        cursor += frames
        cut_rec = {
            "cut": cut,
            "t_start_s": float(t_start),
            "t_end_s": float(t_end),
            "frames": frames,
            "frame_in": frame_in,
            "frame_out": frame_out,
            "panel_ids": panel_ids,
            "multi_panel": len(panel_ids) > 1,
            "scene": row.get("scene") or "",
            "episode": row.get("episode") or "",
            "camera": camera_cell,
            "motion_source": motion_source,
            "transition_out": transition_out,
            "emotion_id": row.get("emotion_id") or "",
            "arc_shape": row.get("arc_shape") or "",
            "beat_ref": row.get("beats") or "",
            "rendered_start_s": float(rendered_start),
            "rendered_end_s": float(rendered_start + Fraction(frames, 1) / fps_f),
            "boundary_delta_ms": float(abs(Fraction(frame_in, 1) / fps_f - t_start) * 1000),
            "input_sha256": cut_input_sha(input_fields),
            "input_fields": input_fields,
            "first_panel": str(panel_paths[panel_ids[0]]),
            "panel_files": [str(panel_paths[pid]) for pid in panel_ids],
        }
        cuts_out.append(cut_rec)
        render_plan.append(cut_rec)
    if _blocking(findings):
        return {"ok": False, "exit_code": 2,
                "problems": [f"{f['code']} {f['target']}: {f['message']}" for f in _blocking(findings)],
                "findings": findings}
    if not cuts_out:
        return {"ok": False, "exit_code": 2, "problems": ["no renderable cuts"], "findings": findings}
    inputs = {
        "index_csv_sha256": sha256_file(index_path),
        "index_header_sha256": sha256_file(header_path),
        "panels": inputs_panels,
        "cam_artifacts": inputs_cam,
        "story_docs": story_docs,
        "sheets": inputs_sheets,
    }
    params = {"fps": str(fps_f), "width": width, "height": height, "aspect": aspect, "audio_mode": "silent"}
    build_key = compute_build_key(inputs, params)
    existing = latest_build(project)
    if existing is not None:
        version, bpath, prev = existing
        if prev.get("build_key") == build_key and (bpath.parent / "animatic.mp4").is_file() \
                and prev.get("build_sha256") == gate.build_sha(prev):
            return {"ok": True, "exit_code": 0, "reused": True, "version": version,
                    "build_path": _rel(project, bpath), "build_sha256": prev.get("build_sha256"),
                    "findings": findings}
    base = project / "06_animatic"
    versions = [int(m.group(1)) for c in base.glob("v*") if c.is_dir() and (m := re.fullmatch(r"v(\d+)", c.name))] if base.is_dir() else []
    version = (max(versions) + 1) if versions else 1
    vname = f"v{version:02d}"
    tmp_dir = base / f".tmp-{vname}"
    out_dir = base / vname
    if tmp_dir.exists():
        shutil.rmtree(tmp_dir)
    tmp_dir.mkdir(parents=True)
    fps_val = float(fps_f)
    from build_animatic import make_motion_filter  # noqa: E402  (local import keeps --help fast)
    clip_paths: list[Path] = []
    for cut in render_plan:
        clip = tmp_dir / f"{cut['cut'].replace('/', '_')}.mp4"
        dur = float(Fraction(cut["frames"], 1) / fps_f)
        panel_files = cut.get("panel_files") or [cut["first_panel"]]
        motion_cam = cut["camera"] + (" " + cut["input_fields"]["motion"]["text"] if cut["input_fields"]["motion"]["text"] else "")
        try:
            if len(panel_files) == 1:
                vf = make_motion_filter(motion_cam, cut["transition_out"], cut["frames"], ink_contrast, aspect, fps=fps_val)
                _run([
                    "ffmpeg", "-y",
                    "-loop", "1", "-framerate", f"{fps_val:g}", "-i", panel_files[0],
                    "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                    "-vf", vf, "-t", f"{dur:.6f}", "-frames:v", str(cut["frames"]), "-r", f"{fps_val:g}",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "20",
                    "-c:a", "aac", "-ar", "48000", "-ac", "2", "-b:a", "128k", "-shortest",
                    str(clip),
                ])
            else:
                k = len(panel_files)
                total_f = cut["frames"]
                base_f, rem = divmod(total_f, k)
                sub_frames: list[int] = []
                for idx in range(k):
                    sf = base_f + (1 if idx < rem else 0)
                    if sf > 0:
                        sub_frames.append(sf)
                # Use at most total_f panels if a cut is shorter than K frames
                active_files = panel_files[:len(sub_frames)]
                sub_paths: list[Path] = []
                for idx, (pf, sf) in enumerate(zip(active_files, sub_frames)):
                    sub_mp4 = tmp_dir / f"{cut['cut'].replace('/', '_')}_p{idx:02d}.mp4"
                    sub_dur = float(Fraction(sf, 1) / fps_f)
                    trans = cut["transition_out"] if idx == len(active_files) - 1 else "cut"
                    vf = make_motion_filter(motion_cam, trans, sf, ink_contrast, aspect, fps=fps_val)
                    _run([
                        "ffmpeg", "-y",
                        "-loop", "1", "-framerate", f"{fps_val:g}", "-i", pf,
                        "-vf", vf, "-t", f"{sub_dur:.6f}", "-frames:v", str(sf), "-r", f"{fps_val:g}",
                        "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "20",
                        str(sub_mp4),
                    ])
                    sub_paths.append(sub_mp4)
                sub_list = tmp_dir / f"{cut['cut'].replace('/', '_')}_subs.txt"
                sub_list.write_text("".join(f"file '{p.name}'\n" for p in sub_paths), encoding="utf-8")
                _run([
                    "ffmpeg", "-y",
                    "-f", "concat", "-safe", "0", "-i", str(sub_list),
                    "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                    "-t", f"{dur:.6f}", "-frames:v", str(cut["frames"]), "-r", f"{fps_val:g}",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "20",
                    "-c:a", "aac", "-ar", "48000", "-ac", "2", "-b:a", "128k", "-shortest",
                    str(clip),
                ])
                for sp in sub_paths:
                    sp.unlink(missing_ok=True)
                sub_list.unlink(missing_ok=True)
            got = _probe_frames(clip)
        except Exception as exc:
            shutil.rmtree(tmp_dir, ignore_errors=True)
            _add(findings, "AM05", cut["cut"], f"render failed: {exc}")
            return {"ok": False, "exit_code": 2, "problems": [f"AM05 {cut['cut']}: {exc}"], "findings": findings}
        if got != cut["frames"]:
            shutil.rmtree(tmp_dir, ignore_errors=True)
            _add(findings, "AM05", cut["cut"], f"rendered {got} frames, expected {cut['frames']}")
            return {"ok": False, "exit_code": 2, "problems": [f"AM05 {cut['cut']}: rendered {got} != {cut['frames']}"], "findings": findings}
        clip_paths.append(clip)
    concat_txt = tmp_dir / "concat.txt"
    concat_txt.write_text("".join(f"file '{p.name}'\n" for p in clip_paths), encoding="utf-8")
    mp4 = tmp_dir / "animatic.mp4"
    try:
        _run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(mp4)])
    except Exception as exc:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        return {"ok": False, "exit_code": 2, "problems": [f"concat failed: {exc}"], "findings": findings}
    for clip in clip_paths:
        clip.unlink(missing_ok=True)
    concat_txt.unlink(missing_ok=True)
    for cut in render_plan:
        cut.pop("first_panel", None)
        cut.pop("panel_files", None)
    build: dict[str, Any] = {
        "schema": SCHEMA_BUILD,
        "version": version,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "fps": str(fps_f),
        "width": width,
        "height": height,
        "aspect": aspect,
        "duration_s": float(Fraction(cursor, 1) / fps_f),
        "audio_mode": "silent",
        "build_key": build_key,
        "video_sha256": sha256_file(mp4),
        "inputs": inputs,
        "cuts": cuts_out,
        "sheet_refs": sheet_refs,
        "findings": findings,
    }
    build["build_sha256"] = gate.build_sha(build)
    (tmp_dir / "build.json").write_text(json.dumps(build, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if out_dir.exists():
        shutil.rmtree(tmp_dir, ignore_errors=True)
        return {"ok": False, "exit_code": 2, "problems": [f"{_rel(project, out_dir)} already exists"], "findings": findings}
    tmp_dir.rename(out_dir)
    return {"ok": True, "exit_code": 0, "reused": False, "version": version,
            "build_path": _rel(project, out_dir / "build.json"), "build_sha256": build["build_sha256"],
            "findings": findings}


# ---------------------------------------------------------------- pack
def _load_version(project: Path, version: int | None) -> tuple[int, Path, dict[str, Any]] | None:
    if version is None:
        return latest_build(project)
    bdir = project / "06_animatic" / f"v{version:02d}"
    build = _read_json(bdir / "build.json")
    if isinstance(build, dict):
        return version, bdir / "build.json", build
    return None


def _synopsis_excerpt(project: Path, header: dict[str, Any]) -> tuple[str, str]:
    def read_pin(key: str) -> str:
        pin = header.get(key)
        if not isinstance(pin, str) or not pin.strip():
            return ""
        path = gate.resolve_pin(project, pin.strip(), dirs=gate.STORY_DIRS.get(key, ()))
        if path is None:
            return ""
        text = path.read_text(encoding="utf-8", errors="replace")
        text = re.sub(r"^#.*$", "", text, flags=re.M)
        return " ".join(text.split())[:400]
    return read_pin("SYN"), read_pin("PLT")


def _annotate_frame(src: Path, dst: Path, label: str) -> None:
    img = Image.open(src).convert("RGB")
    draw = ImageDraw.Draw(img)
    font = _pick_font(22, bold=True)
    bar_h = 46
    draw.rectangle([0, img.height - bar_h, img.width, img.height], fill=(12, 12, 12))
    draw.text((12, img.height - bar_h + 10), label, fill=(255, 255, 255), font=font)
    dst.parent.mkdir(parents=True, exist_ok=True)
    img.save(dst)


def _render_cell(project: Path, cut: dict[str, Any], mid_png: Path, cells: dict[str, str], width: int) -> Any:
    pad = 12
    inner = width - pad * 2
    font_title = _pick_font(24, bold=True)
    font_meta = _pick_font(17)
    font_small = _pick_font(14)
    scratch = Image.new("RGB", (width, 10), (255, 255, 255))
    sdraw = ImageDraw.Draw(scratch)
    meta_lines: list[str] = []
    meta_lines.append(f"cut {cut['cut']}   {cut['t_start_s']:.2f}–{cut['t_end_s']:.2f}s   hold {cut['t_end_s'] - cut['t_start_s']:.2f}s   frames {cut['frame_in']}–{cut['frame_out']}")
    meta_lines.append(f"panels: {', '.join(cut.get('panel_ids') or [])}   camera: {cut.get('camera') or '-'} ({cut.get('motion_source')})   transition_out: {cut.get('transition_out') or '-'}")
    meta_lines.append(f"emotion_id: {cut.get('emotion_id') or '-'}   arc_shape: {cut.get('arc_shape') or '-'}   beats: {cut.get('beat_ref') or '-'}")
    meta_lines.append(f"scene: {cut.get('scene') or '-'}   episode: {cut.get('episode') or '-'}   verdict: story_flow [ ]  rhythm [ ]  emotion_fit [ ]  legibility [ ]")
    blocks: list[list[str]] = []
    for line in meta_lines:
        blocks.append(_wrap(sdraw, line, font_small, inner))
    frame_img = Image.open(mid_png).convert("RGB")
    frame_w = 360 if inner >= 700 else inner // 2
    frame_img = frame_img.resize((frame_w, max(1, int(frame_img.height * frame_w / frame_img.width))))
    thumbs = []
    for pid in cut.get("panel_ids") or []:
        path = resolve_panel(project, cut["cut"], pid, cells)
        if path is None:
            continue
        th = Image.open(path).convert("RGB")
        tw = 150 if inner >= 700 else 100
        th = th.resize((tw, max(1, int(th.height * tw / th.width))))
        thumbs.append((pid, th))
    image_row_h = max([frame_img.height] + [t.height for _, t in thumbs])
    text_h = sum(len(b) for b in blocks) * 20
    title_h = 34
    height = pad + title_h + image_row_h + pad + text_h + pad
    cell = Image.new("RGB", (width, height), (255, 255, 255))
    draw = ImageDraw.Draw(cell)
    draw.rectangle([0, 0, width - 1, height - 1], outline=(180, 180, 180))
    draw.text((pad, pad), f"{cut['cut']}  ·  {cut['episode'] or '-'} / {cut['scene'] or '-'}", fill=(20, 20, 20), font=font_title)
    x = pad
    y = pad + title_h
    cell.paste(frame_img, (x, y))
    x += frame_w + 8
    for pid, th in thumbs:
        if x + th.width > width - pad:
            break
        cell.paste(th, (x, y))
        draw.text((x, y + th.height - 16), pid, fill=(240, 240, 240), font=font_small)
        x += th.width + 6
    y += image_row_h + pad
    for block in blocks:
        for line in block:
            draw.text((pad, y), line, fill=(40, 40, 40), font=font_small)
            y += 20
    return cell


def pack_project(project: Path, *, version: int | None = None, write_template: Path | None = None) -> dict[str, Any]:
    project = Path(project).resolve()
    loaded = _load_version(project, version)
    if loaded is None:
        return {"ok": False, "exit_code": 2, "problems": ["no animatic build found; run build first"]}
    version, bpath, build = loaded
    bdir = bpath.parent
    mp4 = bdir / "animatic.mp4"
    if not mp4.is_file():
        return {"ok": False, "exit_code": 2, "problems": [f"missing {_rel(project, mp4)}"]}
    bid = make_build_id(version, str(build.get("build_sha256")))
    sheet_json_path = bdir / "review-sheet.json"
    existing_sheet = _read_json(sheet_json_path)
    if isinstance(existing_sheet, dict) and existing_sheet.get("build_id") == bid and existing_sheet.get("schema") == SCHEMA_SHEET:
        sheet_png = bdir / "review-sheet.png"
        images = existing_sheet.get("images") or {}
        frames_map = images.get("frames") or {}
        if sheet_png.is_file() and (images.get("sheet") or {}).get("sha256") == sha256_file(sheet_png) and all(
                (project / rec.get("path", "")).is_file() and sha256_file(project / rec.get("path", "")) == rec.get("sha256")
                for rec in frames_map.values() if isinstance(rec, dict)):
            result = {"ok": True, "exit_code": 0, "reused": True, "version": version,
                      "sheet_json": _rel(project, sheet_json_path), "sheet_png": _rel(project, sheet_png),
                      "template": _make_template(project, version, build, existing_sheet)}
            return _apply_template(result, write_template)
    fps_f = _to_frac(build.get("fps") or 24)
    fps_val = float(fps_f)
    cells, _ = load_sheet_cells(project)
    frames_dir = bdir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    frames_meta: dict[str, dict[str, str]] = {}
    mid_paths: dict[str, Path] = {}
    for cut in build.get("cuts") or []:
        cut_id = str(cut["cut"])
        start = float(cut.get("rendered_start_s") or cut["t_start_s"])
        dur = float(cut["t_end_s"]) - float(cut["t_start_s"])
        # rendered duration is frame-exact: derive from frames/fps
        dur = float(Fraction(int(cut.get("frames") or 1), 1) / fps_f)
        t_mid = start + dur / 2.0
        raw = frames_dir / f".{cut_id}.raw.png"
        out = frames_dir / f"{cut_id}.png"
        _run(["ffmpeg", "-y", "-ss", f"{t_mid:.3f}", "-i", str(mp4), "-frames:v", "1", "-update", "1", str(raw)])
        label = f"t={t_mid:.2f}s  {cut_id}  hold={dur:.2f}s  (silent animatic)"
        _annotate_frame(raw, out, label)
        raw.unlink(missing_ok=True)
        mid_paths[cut_id] = out
        frames_meta[cut_id] = {"path": _rel(project, out), "sha256": sha256_file(out)}
    # review sheet layout
    header = _read_json(project / "04_board/index-header.json") or {}
    syn, plt = _synopsis_excerpt(project, header)
    col_w = 820
    cols = 2
    probe = Image.new("RGB", (col_w, 10), (255, 255, 255))
    pdraw = ImageDraw.Draw(probe)
    font_h = _pick_font(26, bold=True)
    font_hm = _pick_font(16)
    header_lines: list[str] = [
        f"ANIMATIC REVIEW SHEET — {project.name} — v{version:02d}",
        f"audio_mode: silent (무음 가편집본)   fps {build.get('fps')}   {build.get('width')}x{build.get('height')}   cuts {len(build.get('cuts') or [])}   duration {build.get('duration_s')}s",
        f"build_sha256: {build.get('build_sha256')}",
        f"SYN: {syn or '-'}",
        f"PLT: {plt or '-'}",
    ]
    wrapped_header: list[list[str]] = [_wrap(pdraw, line, font_hm, col_w * cols) for line in header_lines]
    header_h = 50 + sum(len(b) for b in wrapped_header) * 20 + 20
    cell_imgs = []
    for cut in build.get("cuts") or []:
        cell_imgs.append(_render_cell(project, cut, mid_paths[str(cut["cut"])], cells, col_w - 16))
    rows_count = (len(cell_imgs) + cols - 1) // cols
    row_heights = []
    for r in range(rows_count):
        row = cell_imgs[r * cols:(r + 1) * cols]
        row_heights.append(max(img.height for img in row))
    total_w = col_w * cols
    total_h = header_h + sum(row_heights) + 20 * rows_count + 16
    sheet_img = Image.new("RGB", (total_w, total_h), (245, 245, 245))
    draw = ImageDraw.Draw(sheet_img)
    draw.text((16, 12), header_lines[0], fill=(10, 10, 10), font=font_h)
    y = 50
    for block in wrapped_header[1:]:
        for line in block:
            draw.text((16, y), line, fill=(50, 50, 50), font=font_hm)
            y += 20
    y = header_h
    cell_boxes = []
    for r in range(rows_count):
        row = cell_imgs[r * cols:(r + 1) * cols]
        for c, img in enumerate(row):
            x = c * col_w + 8
            sheet_img.paste(img, (x, y))
            cell_boxes.append({"cut": (build.get("cuts") or [])[r * cols + c]["cut"], "x": x, "y": y,
                               "w": img.width, "h": img.height})
        y += row_heights[r] + 20
    sheet_png = bdir / "review-sheet.png"
    sheet_img.save(sheet_png)
    timeline_advisory = []
    try:
        timeline_advisory = timeline_check.check_timeline(
            list(csv.DictReader((project / "04_board/index.csv").open(newline="", encoding="utf-8"))),
            str(header.get("runtime_s") or build.get("duration_s")))
    except Exception:
        timeline_advisory = []
    sheet_data = {
        "schema": SCHEMA_SHEET,
        "build_id": bid,
        "version": version,
        "images": {
            "video": {"path": _rel(project, mp4), "sha256": sha256_file(mp4)},
            "sheet": {"path": _rel(project, sheet_png), "sha256": sha256_file(sheet_png)},
            "frames": frames_meta,
        },
        "cells": cell_boxes,
        "cuts": {str(c["cut"]): {"input_sha256": c.get("input_sha256"), "panel_ids": c.get("panel_ids") or []}
                 for c in build.get("cuts") or []},
        "machine_checks": {"timeline": timeline_advisory},
    }
    advisory = _quality_gap_advisory(project, version, bpath, build)
    if advisory is not None:
        sheet_data["machine_checks"]["quality_gap"] = advisory
    sheet_json_path.write_text(json.dumps(sheet_data, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    result = {"ok": True, "exit_code": 0, "reused": False, "version": version,
              "sheet_json": _rel(project, sheet_json_path), "sheet_png": _rel(project, sheet_png),
              "template": _make_template(project, version, build, sheet_data)}
    return _apply_template(result, write_template)


def _apply_template(result: dict[str, Any], write_template: Path | None) -> dict[str, Any]:
    if write_template is not None:
        path = Path(write_template)
        if path.exists():
            return {"ok": False, "exit_code": 2, "problems": [f"template path already exists: {path}"]}
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(result["template"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        result["template_path"] = str(path)
    return result


def _make_template(project: Path, version: int, build: dict[str, Any], sheet: dict[str, Any]) -> dict[str, Any]:
    prev = _read_json(project / "06_animatic/review.json")
    prev_round = int(prev["round"]) if isinstance(prev, dict) and isinstance(prev.get("round"), int) else 0
    prev_pass = False
    if isinstance(prev, dict) and prev.get("build_id") == make_build_id(version, str(build.get("build_sha256"))):
        prev_pass = True
    prev_cuts = {str(c.get("cut")): c for c in (prev or {}).get("cuts") or []} if isinstance(prev, dict) else {}
    cuts_tpl = []
    for cut in build.get("cuts") or []:
        cut_id = str(cut["cut"])
        entry: dict[str, Any] = {
            "cut": cut_id,
            "input_sha256": cut.get("input_sha256"),
            "verdict": "pending",
            "issue_target": "",
            "checks": {a: {"verdict": "pending", "note": ""} for a in AXES},
        }
        prev_cut = prev_cuts.get(cut_id)
        if isinstance(prev_cut, dict) and prev_cut.get("input_sha256") == cut.get("input_sha256") \
                and prev_cut.get("verdict") in ("pass", "revise") and isinstance(prev_cut.get("checks"), dict):
            entry.update({
                "verdict": prev_cut["verdict"],
                "issue_target": prev_cut.get("issue_target", ""),
                "checks": prev_cut["checks"],
                "carried_from_round": prev_round,
            })
        cuts_tpl.append(entry)
    return {
        "schema": SCHEMA_REVIEW,
        "build_id": make_build_id(version, str(build.get("build_sha256"))),
        "round": prev_round + 1 if prev_round else 1,
        "reviewer_mode": "",
        "verdict": "",
        "carry_unchanged": True,
        "silent_narrative_watched": None if prev is None or not prev_pass else prev.get("silent_narrative_watched"),
        "evidence": {
            "watched_video": False,
            "video_sha256": build.get("video_sha256", ""),
            "sheet_sha256": (sheet.get("images", {}).get("sheet", {}) or {}).get("sha256", ""),
            "opened_frames": [],
        },
        "cuts": cuts_tpl,
    }


# ---------------------------------------------------------------- record
def _note_ok(note: Any) -> bool:
    if not isinstance(note, str):
        return False
    text = note.strip()
    return bool(text) and not UNFILLED.search(text)


def _silent_required(project: Path, header: dict[str, Any]) -> bool:
    route = None
    for name in ("00_brief/GPR.json", "00_brief/index.json"):
        data = _read_json(project / name)
        if isinstance(data, dict) and isinstance(data.get("route"), str):
            route = data["route"]
            break
    return route == "R-ANIMATIC" or header.get("production_tier") == "silent_animatic"


def validate_review(review: Any, *, project: Path, version: int, build: dict[str, Any], sheet: dict[str, Any]) -> list[str]:
    problems: list[str] = []
    if not isinstance(review, dict):
        return ["review must be a JSON object"]
    if review.get("schema") != SCHEMA_REVIEW:
        problems.append(f"schema must be {SCHEMA_REVIEW}")
    bid = make_build_id(version, str(build.get("build_sha256")))
    if review.get("build_id") != bid:
        problems.append(f"build_id must be {bid}")
    prev = _read_json(project / "06_animatic/review.json")
    prev_round = int(prev["round"]) if isinstance(prev, dict) and isinstance(prev.get("round"), int) else 0
    if review.get("round") != (prev_round + 1 if prev_round else 1):
        problems.append(f"round must be {prev_round + 1 if prev_round else 1}")
    if review.get("reviewer_mode") not in ("inline", "subagent"):
        problems.append("reviewer_mode must be inline or subagent")
    build_cuts = {str(c["cut"]): c for c in build.get("cuts") or []}
    review_cuts = review.get("cuts")
    if not isinstance(review_cuts, list):
        problems.append("cuts must be a list")
        review_cuts = []
    seen: set[str] = set()
    for entry in review_cuts:
        if not isinstance(entry, dict):
            problems.append("cut entry must be an object")
            continue
        cut_id = str(entry.get("cut") or "")
        if cut_id not in build_cuts:
            problems.append(f"unknown cut: {cut_id}")
            continue
        seen.add(cut_id)
        cut = build_cuts[cut_id]
        if entry.get("input_sha256") != cut.get("input_sha256"):
            problems.append(f"{cut_id}: input_sha256 does not match the current build")
        checks = entry.get("checks")
        if not isinstance(checks, dict):
            problems.append(f"{cut_id}: checks missing")
            continue
        axis_pass = True
        for axis in AXES:
            axis_entry = checks.get(axis)
            if not isinstance(axis_entry, dict):
                problems.append(f"{cut_id}: {axis} missing")
                axis_pass = False
                continue
            verdict = axis_entry.get("verdict")
            if verdict not in ("pass", "revise"):
                problems.append(f"{cut_id}: {axis} verdict is pending/invalid ({verdict!r})")
                axis_pass = False
            if not _note_ok(axis_entry.get("note")):
                problems.append(f"{cut_id}: {axis} note is empty or placeholder")
            if verdict == "revise":
                axis_pass = False
        derived = "pass" if axis_pass else "revise"
        if entry.get("verdict") != derived:
            problems.append(f"{cut_id}: verdict must be {derived}")
        if derived == "revise":
            if entry.get("issue_target") not in ISSUE_TARGETS:
                problems.append(f"{cut_id}: revise needs issue_target in {ISSUE_TARGETS}")
        elif entry.get("issue_target"):
            problems.append(f"{cut_id}: pass must not carry issue_target")
        if review.get("carry_unchanged") and entry.get("carried_from_round") is not None:
            prev_cuts = {str(c.get("cut")): c for c in (prev or {}).get("cuts") or []} if isinstance(prev, dict) else {}
            prev_cut = prev_cuts.get(cut_id)
            if not isinstance(prev_cut, dict) or entry.get("carried_from_round") != prev_round \
                    or prev_cut.get("input_sha256") != cut.get("input_sha256") \
                    or prev_cut.get("verdict") != entry.get("verdict") \
                    or prev_cut.get("checks") != entry.get("checks"):
                problems.append(f"{cut_id}: invalid carry_unchanged reference")
    missing = sorted(set(build_cuts) - seen)
    if missing:
        problems.append(f"missing cuts: {', '.join(missing)}")
    expected_verdict = "PASS" if not problems and all(
        isinstance(e, dict) and e.get("verdict") == "pass" for e in review_cuts) else "REVISE"
    if review.get("verdict") != expected_verdict:
        problems.append(f"verdict must be {expected_verdict}")
    ev = review.get("evidence") if isinstance(review.get("evidence"), dict) else {}
    if ev.get("watched_video") is not True:
        problems.append("evidence.watched_video must be true")
    if ev.get("video_sha256") != build.get("video_sha256"):
        problems.append("evidence.video_sha256 does not match build")
    sheet_sha = (sheet.get("images", {}).get("sheet", {}) or {}).get("sha256")
    if ev.get("sheet_sha256") != sheet_sha:
        problems.append("evidence.sheet_sha256 does not match review-sheet.png")
    if sorted(map(str, ev.get("opened_frames") or [])) != sorted(build_cuts):
        problems.append("evidence.opened_frames must list every cut exactly once")
    header = _read_json(project / "04_board/index-header.json") or {}
    if _silent_required(project, header) and review.get("silent_narrative_watched") is not True:
        problems.append("silent_narrative_watched must be true for silent/R-ANIMATIC projects")
    return problems


def _qar_markdown(review: dict[str, Any], *, build_sha256: str, review_sha256: str) -> str:
    lines = [
        "# QAR-A — 애니매틱 검수 (ANIM / QA-A)",
        "",
        f"verdict: {review.get('verdict')}",
        f"round: {review.get('round')}",
        f"reviewer_mode: {review.get('reviewer_mode')}",
        f"build_sha256: {build_sha256}",
        f"review_sha256: {review_sha256}",
        f"residual_risk: {review.get('residual_risk') or 'none'}",
        "",
        "## 컷별 판정",
        "",
        "| cut | story_flow | rhythm | emotion_fit | legibility | verdict | issue_target | note |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for cut in review.get("cuts") or []:
        checks = cut.get("checks") or {}
        cells = [str(cut.get("cut"))]
        notes = []
        for axis in AXES:
            ax = checks.get(axis) or {}
            cells.append(str(ax.get("verdict")))
            if ax.get("verdict") != "pass":
                notes.append(f"{axis}: {ax.get('note')}")
        cells += [str(cut.get("verdict")), str(cut.get("issue_target") or "-"), "; ".join(notes) or "-"]
        lines.append("| " + " | ".join(c.replace("|", "/").replace("\n", " ") for c in cells) + " |")
    lines += ["", "## 메모", "", str(review.get("summary") or "-"), ""]
    return "\n".join(lines)


def record_review(project: Path, review_path: Path) -> dict[str, Any]:
    project = Path(project).resolve()
    lb = latest_build(project)
    if lb is None:
        return {"ok": False, "exit_code": 2, "problems": ["no animatic build found"]}
    version, bpath, build = lb
    bdir = bpath.parent
    sheet = _read_json(bdir / "review-sheet.json")
    if not isinstance(sheet, dict):
        return {"ok": False, "exit_code": 2, "problems": ["pack has not been run (review-sheet.json missing)"]}
    review = _read_json(Path(review_path))
    problems = validate_review(review, project=project, version=version, build=build, sheet=sheet)
    if problems:
        return {"ok": False, "exit_code": 2, "problems": problems}
    # recompute the derived verdict cleanly after validation
    review["verdict"] = "PASS" if all(c.get("verdict") == "pass" for c in review["cuts"]) else "REVISE"
    body = (json.dumps(review, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
    review_sha = sha256_bytes(body)
    reviews_dir = project / "06_animatic" / "reviews"
    reviews_dir.mkdir(parents=True, exist_ok=True)
    archive = reviews_dir / f"review-r{review['round']}.json"
    qar = project / "qa" / f"QAR-A-r{review['round']}.md"
    qar.parent.mkdir(parents=True, exist_ok=True)
    archive.write_bytes(body)
    (project / "06_animatic" / "review.json").write_bytes(body)
    qar.write_text(_qar_markdown(review, build_sha256=str(build.get("build_sha256")), review_sha256=review_sha), encoding="utf-8")
    return {"ok": True, "exit_code": 0, "verdict": review["verdict"], "round": review["round"],
            "review_path": "06_animatic/review.json", "archive": _rel(project, archive),
            "qar": _rel(project, qar), "review_sha256": review_sha}


# ---------------------------------------------------------------- export-analysis / quality_gap advisory
def _percentile(sorted_vals: list[float], p: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    k = (len(sorted_vals) - 1) * p
    f = int(k)
    c = min(f + 1, len(sorted_vals) - 1)
    return sorted_vals[f] + (sorted_vals[c] - sorted_vals[f]) * (k - f)


def rhythm_from_cuts(cuts: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute the 13 fixed rhythm fields from cut t_start_s/t_end_s (DES-67 §2.3.2)."""
    durs: list[float] = []
    hook_durs: list[float] = []
    for cut in cuts:
        start = float(cut.get("t_start_s") or 0.0)
        end = float(cut.get("t_end_s") or 0.0)
        dur = end - start
        durs.append(dur)
        if start < 15.0:
            hook_durs.append(dur)
    shot_count = len(durs)
    ordered = sorted(durs)
    total = sum(durs) or 1.0
    asl = sum(durs) / shot_count if shot_count else 0.0
    return {
        "shot_count": shot_count,
        "asl_s": round(asl, 2),
        "median_s": round(_percentile(ordered, 0.5), 2) if shot_count else 0.0,
        "p10_s": round(_percentile(ordered, 0.10), 2) if shot_count else 0.0,
        "p90_s": round(_percentile(ordered, 0.90), 2) if shot_count else 0.0,
        "max_s": round(max(durs), 2) if shot_count else 0.0,
        "frac_lt_1s": round(sum(1 for d in durs if d < 1.0) / shot_count, 3) if shot_count else 0.0,
        "frac_lt_2_5s": round(sum(1 for d in durs if d < 2.5) / shot_count, 3) if shot_count else 0.0,
        "frac_lt_4s": round(sum(1 for d in durs if d < 4.0) / shot_count, 3) if shot_count else 0.0,
        "frac_gt_8s": round(sum(1 for d in durs if d > 8.0) / shot_count, 3) if shot_count else 0.0,
        "cuts_per_min": round(shot_count / max(0.01, total / 60.0), 2),
        "hook_first_15s_shots": len(hook_durs),
        "hook_first_15s_asl": round(sum(hook_durs) / len(hook_durs), 2) if hook_durs else 0.0,
    }


ANIMATIC_AVAILABLE_METRICS = [
    "asl_s", "frac_lt_2_5s", "cuts_per_min", "hook_first_15s_shots", "hook_first_15s_asl",
]
ANIMATIC_UNMEASURED_METRICS = [
    "cu_share", "mean_luma", "mean_sat", "mean_warmth", "mean_motion_diff",
    "static_ratio", "silence_ratio", "dynamic_range_db", "onset_rate_per_min",
]
SCHEMA_ANALYSIS = "animatic-analysis-v1"


def _animatic_analysis_data(project: Path, version: int, bpath: Path, build: dict[str, Any]) -> dict[str, Any]:
    cuts = build.get("cuts") or []
    cut_rows = []
    for cut in cuts:
        cut_rows.append({
            "cut": str(cut.get("cut")),
            "t_start_s": float(cut.get("t_start_s") or 0.0),
            "t_end_s": float(cut.get("t_end_s") or 0.0),
        })
    return {
        "schema": SCHEMA_ANALYSIS,
        "analysis_mode": "animatic",
        "source_build": _rel(project, bpath),
        "rhythm": rhythm_from_cuts(cut_rows),
        "cuts": cut_rows,
        "available_metrics": list(ANIMATIC_AVAILABLE_METRICS),
        "unmeasured_reason": {m: "not_applicable_animatic" for m in ANIMATIC_UNMEASURED_METRICS},
    }


def export_analysis(project: Path, *, version: int | None, out_path: Path) -> dict[str, Any]:
    project = Path(project).resolve()
    loaded = _load_version(project, version)
    if loaded is None:
        return {"ok": False, "exit_code": 2,
                "problems": ["no animatic build found for requested version"]}
    version, bpath, build = loaded
    data = _animatic_analysis_data(project, version, bpath, build)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"ok": True, "exit_code": 0, "version": version,
            "out": _rel(project, out), "schema": SCHEMA_ANALYSIS}


def _find_project_profile(project: Path, header: dict[str, Any]) -> Path | None:
    for key in ("profile_path", "profile", "genre_profile"):
        val = header.get(key)
        if isinstance(val, str) and val.strip():
            cand = Path(val)
            if not cand.is_absolute():
                cand = project / cand
            if cand.is_file():
                return cand
    for rel in (
        "00_brief/profile.yaml",
        "00_brief/genre_profile.yaml",
        "02_bible/profile.yaml",
        "02_bible/genre_profile.yaml",
        "quality_gap/profile.yaml",
    ):
        cand = project / rel
        if cand.is_file():
            return cand
    gpr = _read_json(project / "00_brief/GPR.json")
    if isinstance(gpr, dict):
        for key in ("profile_path", "profile", "genre_profile"):
            val = gpr.get(key)
            if isinstance(val, str) and val.strip():
                cand = Path(val)
                if not cand.is_absolute():
                    cand = project / cand
                if cand.is_file():
                    return cand
        pid = gpr.get("profile_id") or gpr.get("genre_profile_id")
        if isinstance(pid, str) and pid.strip():
            cand = ROOT.parent / "genre-kb" / "profiles" / f"{pid.strip()}.yaml"
            if cand.is_file():
                return cand
    return None


def _quality_gap_advisory(project: Path, version: int, bpath: Path, build: dict[str, Any]) -> dict[str, Any] | None:
    """Optional advisory rhythm prediction via scripts/quality_gap.py (DES-67 B8).

    Skips silently when quality_gap.py or a project profile is absent; never
    fills cut verdicts and never marks the review as pass."""
    script = ROOT.parent / "scripts" / "quality_gap.py"
    if not script.is_file():
        return None
    header = _read_json(project / "04_board/index-header.json") or {}
    profile_path = _find_project_profile(project, header if isinstance(header, dict) else {})
    if profile_path is None:
        return None
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("quality_gap_advisory_mod", str(script))
        if spec is None or spec.loader is None:
            return None
        qg = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(qg)
        profile, sha, err = qg.load_profile(profile_path)
        if err or not isinstance(profile, dict):
            return None
        data = _animatic_analysis_data(project, version, bpath, build)
        payload = qg.evaluate(
            [data], profile,
            profile_id=str(profile.get("profile_id") or profile_path.stem),
            profile_sha256=sha,
            profile_error=None,
            mode="animatic",
            gate_strict=False,
        )
    except Exception:
        return None
    return {
        "advisory": True,
        "auto_pass": False,
        "note": "quality-gap rhythm prediction is advisory reference only; cut verdicts are not auto-passed",
        "profile_id": payload.get("profile_id"),
        "analysis_mode": "animatic",
        "assessment": payload.get("assessment"),
        "metrics": payload.get("metrics"),
        "summary": payload.get("summary"),
        "findings": payload.get("findings"),
    }


# ---------------------------------------------------------------- verify / CLI
def verify_project(project: Path) -> dict[str, Any]:
    return gate.evaluate(Path(project))


def _emit(payload: dict[str, Any], as_json: bool) -> None:
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return
    ok = payload.get("ok", payload.get("status") == "pass")
    print(f"{'OK' if ok else 'FAIL'}: {payload.get('status', '')} {payload.get('problems') or ''}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ANIM / QA-A animatic review gate (DES-64).")
    sub = parser.add_subparsers(dest="command", required=True)

    p_build = sub.add_parser("build", help="render a versioned silent animatic from 04_board/index.csv + panels")
    p_build.add_argument("--project", required=True, type=Path)
    p_build.add_argument("--fps", default=None)
    p_build.add_argument("--no-audio", action="store_true", help="kept for compatibility; audio is always silent")
    p_build.add_argument("--json", action="store_true")

    p_pack = sub.add_parser("pack", help="extract frames and build the review sheet + review template")
    p_pack.add_argument("--project", required=True, type=Path)
    p_pack.add_argument("--version", type=int, default=None)
    p_pack.add_argument("--write-template", type=Path, default=None)
    p_pack.add_argument("--json", action="store_true")

    p_rec = sub.add_parser("record", help="validate a filled review and write review.json + QAR-A")
    p_rec.add_argument("--project", required=True, type=Path)
    p_rec.add_argument("--review", required=True, type=Path)
    p_rec.add_argument("--json", action="store_true")

    p_exp = sub.add_parser("export-analysis", help="export animatic-analysis-v1 from build.json cuts (DES-67)")
    p_exp.add_argument("--project", required=True, type=Path)
    p_exp.add_argument("--version", type=int, default=None)
    p_exp.add_argument("--out", required=True, type=Path)
    p_exp.add_argument("--json", action="store_true")

    p_ver = sub.add_parser("verify", help="evaluate the animatic review gate (0 pass / 1 fail / 3 unverified)")
    p_ver.add_argument("--project", required=True, type=Path)
    p_ver.add_argument("--json", action="store_true")

    args = parser.parse_args(argv)
    if args.command == "build":
        result = build_project(args.project, fps=args.fps, no_audio=True)
        _emit(result, args.json)
        return int(result.get("exit_code", 2))
    if args.command == "pack":
        result = pack_project(args.project, version=args.version, write_template=args.write_template)
        _emit(result, args.json)
        return int(result.get("exit_code", 2))
    if args.command == "record":
        result = record_review(args.project, args.review)
        _emit(result, args.json)
        return int(result.get("exit_code", 2))
    if args.command == "export-analysis":
        result = export_analysis(args.project, version=args.version, out_path=args.out)
        _emit(result, args.json)
        return int(result.get("exit_code", 2))
    result = verify_project(args.project)
    _emit(result, args.json)
    return int(result.get("exit_code", 1))


if __name__ == "__main__":
    raise SystemExit(main())
