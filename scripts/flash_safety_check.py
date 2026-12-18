#!/usr/bin/env python3
"""Photosensitive-flash safety check (DES-74 §3.1). It reports candidates; it does not certify that a video is safe.

  FS01  general flash above the limit over at least the area threshold      FS02  the same for saturated red (approximated)
  FS03  regular stripe/grid pattern candidate (info, low accuracy)          FS04  design-time: a planned flash effect without `flash_plan`
  FS05  not measurable (decode failure, no frames, unknown frame rate) — never treated as a pass

Measurement: ffmpeg decodes frames downscaled to 64x32 at the video's own frame rate; every cell of a grid (default 8x8) gets a relative
luminance (and a redness) per frame. A *transition* is a rise or fall of at least `luminance_delta` where the darker side is below
`dark_limit`; two opposing transitions are one flash; more than `max_flashes_per_s` flashes in any one second over at least
`area_threshold` of the cells is a finding. A single hard cut is one transition and therefore never a flash.

All limits come from references/flash-safety-thresholds.yaml and are `unverified` until the official text has been read: while unverified,
`--strict` never fails on FS01/FS02. Exit codes: 0 normally; with --strict 1 for FS01/FS02 under verified thresholds, 3 for FS05.

Usage: flash_safety_check.py --video FILE [--json] [--strict] [--grid 8x8] [--thresholds YAML]
       flash_safety_check.py --design --project ROOT [--json]
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
THRESHOLDS = ROOT / "references" / "flash-safety-thresholds.yaml"
LEXICON = ROOT / "references" / "flash-risk-lexicon.yaml"
SCHEMA = "flash-safety-v1"
DISCLAIMER = "이 결과는 알려진 위험 패턴의 후보를 찾을 뿐이며 의학적 안전을 보장하지 않는다."
FRAME_W, FRAME_H = 64, 32
VERIFIED_KEYS = ("max_flashes_per_s", "luminance_delta", "dark_limit", "area_threshold")


def load_thresholds(path: Path | None = None) -> dict[str, dict]:
    return yaml.safe_load((path or THRESHOLDS).read_text(encoding="utf-8"))["thresholds"]


def thresholds_status(thr: dict[str, dict]) -> str:
    return "verified" if all(thr[k]["status"] == "verified" for k in VERIFIED_KEYS) else "unverified"


def _val(thr: dict[str, dict], key: str) -> float:
    return float(thr[key]["value"])


# ------------------------------------------------------------------ video measurement

def probe_fps(path: Path) -> float | None:
    try:
        proc = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=avg_frame_rate,r_frame_rate",
                               "-of", "json", str(path)], capture_output=True, text=True, timeout=60)
        stream = (json.loads(proc.stdout or "{}").get("streams") or [{}])[0]
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None
    for key in ("avg_frame_rate", "r_frame_rate"):
        num, _, den = str(stream.get(key) or "0/1").partition("/")
        try:
            fps = float(num) / float(den or 1)
        except (ValueError, ZeroDivisionError):
            continue
        if fps > 0:
            return fps
    return None


def decode_frames(path: Path, fps: float) -> np.ndarray | None:
    """Frames as float32 sRGB in [0,1], shape (n, FRAME_H, FRAME_W, 3); None when ffmpeg cannot decode anything."""
    cmd = ["ffmpeg", "-v", "error", "-i", str(path), "-an", "-vf", f"scale={FRAME_W}:{FRAME_H}:flags=area,format=rgb24",
           "-fps_mode", "passthrough", "-f", "rawvideo", "-"]
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=3600)
    except (OSError, subprocess.TimeoutExpired):
        return None
    size = FRAME_W * FRAME_H * 3
    n = len(proc.stdout) // size
    if n == 0:
        return None
    return np.frombuffer(proc.stdout[: n * size], dtype=np.uint8).reshape(n, FRAME_H, FRAME_W, 3).astype(np.float32) / 255.0


def _linear(c: np.ndarray) -> np.ndarray:
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def cell_series(frames: np.ndarray, grid: tuple[int, int]) -> tuple[np.ndarray, np.ndarray]:
    """Per-frame, per-cell relative luminance and redness, each shaped (frames, gy*gx)."""
    gx, gy = grid
    lin = _linear(frames)
    lum = 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]
    total = frames.sum(axis=-1) + 1e-6
    ratio = frames[..., 0] / total
    red = np.where(ratio >= 0.8, lin[..., 0], 0.0)

    def pool(a: np.ndarray) -> np.ndarray:
        n = a.shape[0]
        ch, cw = FRAME_H // gy, FRAME_W // gx
        a = a[:, : ch * gy, : cw * gx].reshape(n, gy, ch, gx, cw)
        return a.mean(axis=(2, 4)).reshape(n, gy * gx)

    return pool(lum), pool(red)


def transitions(series: np.ndarray, delta: float, dark_limit: float | None) -> list[int]:
    """Frame indices where a rise or fall of at least `delta` completes (zig-zag with hysteresis); one gradual change is one transition."""
    out: list[int] = []
    lo = hi = float(series[0])
    direction = 0
    for i, y in enumerate(series.tolist()):
        lo, hi = min(lo, y), max(hi, y)
        if direction <= 0 and y - lo >= delta and (dark_limit is None or lo < dark_limit):
            out.append(i)
            direction, lo, hi = 1, y, y
        elif direction >= 0 and hi - y >= delta and (dark_limit is None or y < dark_limit):
            out.append(i)
            direction, lo, hi = -1, y, y
    return out


def flash_intervals(series: np.ndarray, fps: float, delta: float, dark_limit: float | None, max_flashes: float, area: float, kind: str) -> list[dict]:
    frames, cells = series.shape
    window = max(int(round(fps)), 1)
    need = int(2 * max_flashes + 2)                    # more than `max_flashes` flashes = at least 2*max+2 transitions in one second
    counts = np.zeros((cells, frames), dtype=np.int32)
    idx = np.arange(frames)
    for c in range(cells):
        tr = np.array(transitions(series[:, c], delta, dark_limit), dtype=np.int64)
        if tr.size:
            counts[c] = np.searchsorted(tr, idx, side="right") - np.searchsorted(tr, idx - window, side="right")
    over = (counts >= need).mean(axis=0)
    bad = np.flatnonzero(over >= area)
    out: list[dict] = []
    if bad.size == 0:
        return out
    start = prev = int(bad[0])
    groups = []
    for f in bad[1:]:
        if f - prev > 1:
            groups.append((start, prev))
            start = int(f)
        prev = int(f)
    groups.append((start, prev))
    for a, b in groups:
        out.append({"kind": kind, "start_s": round(a / fps, 3), "end_s": round((b + 1) / fps, 3),
                    "max_per_s": int(counts[:, a:b + 1].max() // 2), "max_area": round(float(over[a:b + 1].max()), 3)})
    return out


def stripe_patterns(frames: np.ndarray, fps: float, thr: dict[str, dict]) -> list[dict]:
    gray = frames.mean(axis=-1)
    alt, share, min_s = _val(thr, "stripe_min_alternations"), _val(thr, "stripe_min_row_share"), _val(thr, "stripe_min_duration_s")

    def striped(img: np.ndarray) -> bool:
        edges = (np.abs(np.diff(img, axis=1)) > 0.2).sum(axis=1)
        if (edges >= alt).mean() >= share:
            return True
        edges = (np.abs(np.diff(img, axis=0)) > 0.2).sum(axis=0)
        return bool((edges >= alt / 2).mean() >= share)

    flags = np.array([striped(g) for g in gray])
    out, start = [], None
    for i, f in enumerate(list(flags) + [False]):
        if f and start is None:
            start = i
        elif not f and start is not None:
            if (i - start) / fps >= min_s:
                out.append({"start_s": round(start / fps, 3), "end_s": round(i / fps, 3)})
            start = None
    return out


def measure_video(path: Path, thr: dict[str, dict], grid: tuple[int, int] = (8, 8)) -> dict[str, Any]:
    base: dict[str, Any] = {"measured": False, "fps": None, "frames": 0, "duration_s": 0.0, "flashes": [], "patterns": []}
    path = Path(path)
    if not path.is_file() or path.stat().st_size == 0:
        return {**base, "reason": f"file missing or empty: {path}"}
    fps = probe_fps(path)
    if fps is None:
        return {**base, "reason": "frame rate unknown (ffprobe could not read the video stream)"}
    frames = decode_frames(path, fps)
    if frames is None:
        return {**base, "reason": "ffmpeg decoded no frames"}
    lum, red = cell_series(frames, grid)
    maxf, area = _val(thr, "max_flashes_per_s"), _val(thr, "area_threshold")
    flashes = flash_intervals(lum, fps, _val(thr, "luminance_delta"), _val(thr, "dark_limit"), maxf, area, "general")
    flashes += flash_intervals(red, fps, _val(thr, "red_delta"), None, maxf, area, "red")
    return {"measured": True, "fps": round(fps, 3), "frames": int(frames.shape[0]), "duration_s": round(frames.shape[0] / fps, 3),
            "flashes": flashes, "patterns": stripe_patterns(frames, fps, thr)}


def findings_from(result: dict[str, Any], thr: dict[str, dict], strict: bool = False) -> list[dict[str, str]]:
    verified = thresholds_status(thr) == "verified"
    sev = "error" if (strict and verified) else "warning"
    out: list[dict[str, str]] = []
    if not result["measured"]:
        return [{"code": "FS05", "severity": "warning", "target": "video", "message": f"not measured: {result.get('reason', 'unknown')}"}]
    tag = "" if verified else " (기준 unverified: 후보)"
    for f in result["flashes"]:
        code = "FS01" if f["kind"] == "general" else "FS02"
        label = "일반" if f["kind"] == "general" else "적색"
        out.append({"code": code, "severity": sev, "target": f"{f['start_s']}-{f['end_s']}s",
                    "message": f"{label} 점멸 후보: 초당 최대 {f['max_per_s']}회, 면적 {f['max_area']:.0%}{tag}"})
    for p in result["patterns"]:
        out.append({"code": "FS03", "severity": "info", "target": f"{p['start_s']}-{p['end_s']}s",
                    "message": "규칙 줄무늬·격자 패턴 후보(정확도 낮음, 사람이 확인)"})
    return out


# ------------------------------------------------------------------ design-time signals (FS04)

def _lexicon() -> dict[str, Any]:
    return yaml.safe_load(LEXICON.read_text(encoding="utf-8"))


def _hit(text: str, lex: dict[str, Any]) -> str | None:
    low = text.lower()
    for ex in lex["exclude"]:
        low = low.replace(ex.lower(), " ")
    for term in lex["terms"]["ko"]:
        if term in low:
            return term
    for term in lex["terms"]["en"]:
        if re.search(rf"(?<![a-z]){re.escape(term.lower())}(?![a-z])", low):
            return term
    return None


def _flash_risk_transitions(project: Path) -> set[str]:
    """Transition ids/aliases marked `flash_risk: true` in the optional DES-73 catalog (absent file: empty)."""
    path = Path(project) / "video-preproduction-skills" / "film-editor" / "references" / "transition-catalog.yaml"
    for cand in (path, ROOT / "video-preproduction-skills" / "film-editor" / "references" / "transition-catalog.yaml"):
        if cand.is_file():
            data = yaml.safe_load(cand.read_text(encoding="utf-8")) or {}
            names: set[str] = set()
            for t in data.get("transitions", data.get("catalog", [])) or []:
                if isinstance(t, dict) and t.get("flash_risk"):
                    names.add(str(t.get("id")))
                    for vals in (t.get("aliases") or {}).values():
                        names.update(str(v) for v in (vals or []))
            return names
    return set()


def check_design(project: Path) -> list[dict[str, str]]:
    lex = _lexicon()
    project = Path(project)
    board = project / "04_board" / "index.csv"
    risky_transitions = _flash_risk_transitions(project)
    out: list[dict[str, str]] = []
    texts: dict[str, list[tuple[str, str]]] = {}
    plan_ok = {"none", "reduced", "accepted"}
    if board.is_file():
        with board.open(encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                cut = row.get("cut") or "?"
                hits = []
                for col in lex["columns"]:
                    cell = row.get(col) or ""
                    term = _hit(cell, lex)
                    if term is None and col.startswith("transition") and cell.strip() in risky_transitions:
                        term = cell.strip()
                    if term:
                        hits.append(f"{col}={term}")
                if hits and (row.get("flash_plan") or "").strip().lower() not in plan_ok:
                    out.append({"code": "FS04", "severity": "warning", "target": cut,
                                "message": f"점멸 연출 계획 신호({', '.join(hits)})가 있는데 flash_plan(none|reduced|accepted)이 없다. "
                                           f"완화: {', '.join(lex['mitigations_ko'])}"})
    prompts = [p for pat in ("VPR*.md", "VPR*.json") for p in sorted((project / "06_prompt").glob(pat))] if (project / "06_prompt").is_dir() else []
    for p in prompts:
        term = _hit(p.read_text(encoding="utf-8", errors="replace"), lex)
        if term:
            out.append({"code": "FS04", "severity": "warning", "target": p.name,
                        "message": f"영상 프롬프트에 점멸 신호({term})가 있다. 해당 컷의 flash_plan과 완화 여부를 확인한다"})
    return out


# ------------------------------------------------------------------ CLI

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--video", type=Path)
    ap.add_argument("--design", action="store_true")
    ap.add_argument("--project", type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--grid", default="8x8")
    ap.add_argument("--thresholds", type=Path)
    a = ap.parse_args(argv)
    if a.design:
        if not a.project or not a.project.is_dir():
            print("error: --design needs an existing --project", file=sys.stderr)
            return 2
        findings = check_design(a.project)
        if a.json:
            print(json.dumps({"schema": SCHEMA, "mode": "design", "disclaimer": DISCLAIMER, "findings": findings}, ensure_ascii=False, indent=1))
        else:
            for f in findings:
                print(f"{f['severity']:7} {f['code']} {f['target']}: {f['message']}")
            print(f"flash design check: {len(findings)} finding(s). {DISCLAIMER}")
        return 0
    if not a.video:
        print("error: give --video FILE or --design --project ROOT", file=sys.stderr)
        return 2
    try:
        gx, gy = (int(x) for x in a.grid.lower().split("x"))
    except ValueError:
        print("error: --grid must look like 8x8", file=sys.stderr)
        return 2
    thr = load_thresholds(a.thresholds)
    res = measure_video(a.video, thr, (gx, gy))
    findings = findings_from(res, thr, strict=a.strict)
    out = {"schema": SCHEMA, "mode": "video", "file": str(a.video), "thresholds_status": thresholds_status(thr),
           "disclaimer": DISCLAIMER, **res, "findings": findings}
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
    else:
        for f in findings:
            print(f"{f['severity']:7} {f['code']} {f['target']}: {f['message']}")
        print(f"flash safety: measured={res['measured']} thresholds={out['thresholds_status']}. {DISCLAIMER}")
    if a.strict and not res["measured"]:
        return 3
    if a.strict and any(f["severity"] == "error" for f in findings):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
