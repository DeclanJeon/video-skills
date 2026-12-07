#!/usr/bin/env python3
"""Narration-locked 3-tier (Scene -> Cut -> Take) storyboard compiler & segment verifier (DES-30)."""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path
from typing import Any


def compile_storyboard(
    timeline: list[dict[str, Any]],
    scenes_def: list[dict[str, Any]],
    *,
    fps: int = 30,
    max_cut_s: float = 8.0,
    max_static_s: float = 4.5,
    width: int = 1920,
    height: int = 1080,
) -> dict[str, Any]:
    """Compile unit-locked scene/cut definitions into exact 30fps integer-frame spans (0-frame drift).

    scenes_def item schema:
      {"scene_id": "S01", "title": "...", "cuts": [
          {"units": [u0, u1], "beat_type": "hit|proof|expand|breath", "mode": "...", "params": {...}},
          ...
      ]}
    """
    if not timeline:
        raise ValueError("timeline is empty")
    if not scenes_def:
        raise ValueError("scenes_def is empty")

    total_frames = int(math.ceil(float(timeline[-1]["end"]) * fps))
    flat_cuts: list[tuple[str, str, int, dict[str, Any]]] = []
    for sc in scenes_def:
        sid = str(sc["scene_id"])
        stitle = str(sc.get("title", sid))
        for cidx, cut in enumerate(sc.get("cuts") or []):
            flat_cuts.append((sid, stitle, cidx, cut))

    if not flat_cuts:
        raise ValueError("No cuts defined across scenes")

    # 1. Validate contiguous 0..N-1 unit coverage
    expected_u = 0
    for sid, _st, cidx, cut in flat_cuts:
        u0, u1 = int(cut["units"][0]), int(cut["units"][1])
        if u0 != expected_u:
            raise ValueError(f"Unit gap/overlap at {sid} cut {cidx}: expected u0={expected_u}, got {u0}")
        if u1 < u0 or u1 >= len(timeline):
            raise ValueError(f"Invalid unit range [{u0}, {u1}] at {sid} cut {cidx} (timeline len={len(timeline)})")
        expected_u = u1 + 1
    if expected_u != len(timeline):
        raise ValueError(f"Incomplete coverage: covered {expected_u}/{len(timeline)} units")

    # 2. Assign exact integer frames on master clock
    cuts_compiled: list[dict[str, Any]] = []
    warnings: list[str] = []
    for idx, (sid, stitle, cidx, cut) in enumerate(flat_cuts):
        u0, u1 = int(cut["units"][0]), int(cut["units"][1])
        t_start = float(timeline[u0]["start"])
        if idx + 1 < len(flat_cuts):
            next_u0 = int(flat_cuts[idx + 1][3]["units"][0])
            t_end = float(timeline[next_u0]["start"])
            f0 = int(round(t_start * fps))
            f1 = int(round(t_end * fps))
        else:
            f0 = int(round(t_start * fps))
            f1 = total_frames
        if f1 <= f0:
            raise ValueError(f"Zero/negative frame span at {sid} cut {cidx}: f0={f0}, f1={f1}")

        dur = round((f1 - f0) / fps, 4)
        btype = str(cut.get("beat_type", "proof"))
        params = dict(cut.get("params") or {})
        has_dynamic_takes = bool(params.get("take_events") or params.get("bullets") or params.get("milestones") or params.get("items"))
        if btype != "expand" and dur > max_cut_s:
            warnings.append(f"{sid}_C{cidx+1:02d} ({btype}) duration {dur:.2f}s > max_cut_s={max_cut_s}s — split into keyword-synced shots")
        elif dur > max_static_s and not has_dynamic_takes and str(cut.get("mode", "")) in ("breath_card", "archive_doc", "reference_card"):
            warnings.append(f"{sid}_C{cidx+1:02d} static-risk {dur:.2f}s > {max_static_s}s without take_events/stamp/highlight progression")

        unit_spans = [
            {"i": u, "t0": float(timeline[u]["start"]), "t1": float(timeline[u]["end"]), "text": timeline[u]["text"]}
            for u in range(u0, u1 + 1)
        ]
        cuts_compiled.append({
            "cut_id": f"{sid}_C{cidx+1:02d}",
            "scene_id": sid,
            "scene_title": stitle,
            "units": [u0, u1],
            "unit_spans": unit_spans,
            "start": round(f0 / fps, 4),
            "end": round(f1 / fps, 4),
            "dur": dur,
            "f0": f0,
            "f1": f1,
            "nframes": f1 - f0,
            "beat_type": btype,
            "mode": str(cut.get("mode", "broll_full")),
            "params": dict(cut.get("params") or {}),
        })

    # 3. Group into scenes
    by_scene: dict[str, list[dict[str, Any]]] = {}
    for c in cuts_compiled:
        by_scene.setdefault(c["scene_id"], []).append(c)

    scenes_out: list[dict[str, Any]] = []
    for sc in scenes_def:
        sid = str(sc["scene_id"])
        sc_cuts = by_scene.get(sid, [])
        if not sc_cuts:
            continue
        scenes_out.append({
            "scene_id": sid,
            "title": str(sc.get("title", sid)),
            "f0": sc_cuts[0]["f0"],
            "f1": sc_cuts[-1]["f1"],
            "nframes": sum(c["nframes"] for c in sc_cuts),
            "start": sc_cuts[0]["start"],
            "end": sc_cuts[-1]["end"],
            "cuts": sc_cuts,
        })

    if sum(s["nframes"] for s in scenes_out) != total_frames:
        raise AssertionError("Compiled scene frames do not match total_frames")

    return {
        "version": "2.0",
        "fps": fps,
        "width": width,
        "height": height,
        "total_frames": total_frames,
        "total_duration_s": round(total_frames / fps, 3),
        "scene_count": len(scenes_out),
        "cut_count": len(cuts_compiled),
        "warnings": warnings,
        "scenes": scenes_out,
    }


def export_rhythm_sheet(
    storyboard: dict[str, Any],
    *,
    project: str,
    fmt: str = "longform",
    pack: str = "investigative_docu",
) -> dict[str, Any]:
    """Generate a RHYTHM_SHEET.json dict from a compiled storyboard (<=2 SFX/5s, 0 in silence)."""
    beats: list[dict[str, Any]] = []
    last_ts = -10.0
    prev_ts = -10.0

    for sc in storyboard.get("scenes") or []:
        for c in sc.get("cuts") or []:
            params = c.get("params") or {}
            sil_ms = float(params.get("silence_ms", 0.0))
            btype = c.get("beat_type", "proof")
            mode = c.get("mode", "")
            ts = round(float(c["start"]) + 0.04, 3)

            sfx_events: list[dict[str, Any]] = []
            if sil_ms == 0.0 and btype in ("hit", "proof", "expand"):
                if ts - prev_ts > 5.2 and ts - last_ts > 2.6:
                    if mode == "archive_doc":
                        sfx_events.append({"ts": ts, "kind": "paper_sweep"})
                    elif mode == "reference_card":
                        sfx_events.append({"ts": ts, "kind": "pop"})
                    elif mode == "motion_data":
                        vis = str(params.get("visual", ""))
                        if vis in ("counter_84", "oversight_toggle", "interrogation_lie", "staircase"):
                            sfx_events.append({"ts": ts, "kind": "thud" if vis != "counter_84" else "tick"})
                        else:
                            sfx_events.append({"ts": ts, "kind": "key_tap"})
                    elif btype == "hit" and params.get("grade") == "red_alert":
                        sfx_events.append({"ts": ts, "kind": "thud"})
                    elif mode == "monitor_inset":
                        sfx_events.append({"ts": ts, "kind": "pop"})
                    if sfx_events:
                        prev_ts = last_ts
                        last_ts = ts

            b_obj: dict[str, Any] = {
                "id": c["cut_id"],
                "start": c["start"],
                "end": c["end"],
                "beat_type": btype,
                "sfx_events": sfx_events,
            }
            if sil_ms >= 250.0:
                b_obj["silence_ms"] = sil_ms
            beats.append(b_obj)

    return {
        "project": project,
        "format": fmt,
        "pack": pack,
        "beats": beats,
    }


def verify_segments(
    storyboard: dict[str, Any],
    segs_dir: str | Path,
    *,
    remove_invalid: bool = False,
) -> dict[str, Any]:
    """Check cached scene MP4s with ffprobe nb_frames against storyboard expected nframes."""
    sdir = Path(segs_dir)
    valid: list[str] = []
    missing: list[str] = []
    invalid: list[dict[str, Any]] = []

    for sc in storyboard.get("scenes") or []:
        sid = str(sc["scene_id"])
        expected = int(sc["nframes"])
        mp4 = sdir / f"{sid}.mp4"
        if not mp4.exists():
            missing.append(sid)
            continue
        try:
            out = subprocess.check_output(
                [
                    "ffprobe", "-v", "error", "-select_streams", "v:0",
                    "-show_entries", "stream=nb_frames", "-of", "default=nw=1:nk=1", str(mp4),
                ],
                stderr=subprocess.STDOUT,
            ).decode().strip()
            actual = int(out)
        except Exception as exc:
            actual = -1
            err_msg = str(exc)
        else:
            err_msg = ""

        if actual == expected:
            valid.append(sid)
        else:
            invalid.append({"scene_id": sid, "expected": expected, "actual": actual, "error": err_msg})
            if remove_invalid and mp4.exists():
                mp4.unlink()

    return {
        "ok": len(missing) == 0 and len(invalid) == 0,
        "valid": valid,
        "missing": missing,
        "invalid": invalid,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Compile narration-locked storyboard & rhythm sheet")
    ap.add_argument("--timeline", required=True, help="Path to timeline.json")
    ap.add_argument("--spec", required=True, help="Path to scenes_def JSON list")
    ap.add_argument("--out-storyboard", required=True)
    ap.add_argument("--out-rhythm", required=True)
    ap.add_argument("--project", default="motion-project")
    ap.add_argument("--fps", type=int, default=30)
    args = ap.parse_args(argv)

    tl = json.loads(Path(args.timeline).read_text(encoding="utf-8"))
    scenes_def = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    sb = compile_storyboard(tl, scenes_def, fps=args.fps)
    rs = export_rhythm_sheet(sb, project=args.project)

    Path(args.out_storyboard).write_text(json.dumps(sb, ensure_ascii=False, indent=2), encoding="utf-8")
    Path(args.out_rhythm).write_text(json.dumps(rs, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"scenes": sb["scene_count"], "cuts": sb["cut_count"], "total_frames": sb["total_frames"], "warnings": sb["warnings"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
