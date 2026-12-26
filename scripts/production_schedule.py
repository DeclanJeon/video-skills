#!/usr/bin/env python3
"""Preproduction Step 4: AI Video Production Schedule & Execution Wave Planner (`production-schedule/1`).

Builds a deterministic wave-based production schedule from `04_board/index.csv`,
`04_board/index-header.json`, `02_bible/scene-breakdown-v1.json`, and
`production-source-map-v1.json`, minimizing context switches by grouping independent
scene openers in parallel waves while preserving sequential `prev_tail` chains.

Estimates realistic wall-clock execution time (with QA + retry buffer), identifies
the critical path (longest sequential `prev_tail` chain), and emits optional dated
milestones.

Outputs:
  - `04_board/production-schedule-v1.json`
  - `04_board/PRODUCTION-SCHEDULE.md`

Usage:
  python3 scripts/production_schedule.py build --project <ROOT> [--concurrency 3] [--start-date YYYY-MM-DD] [--write] [--json]
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import math
import re
from pathlib import Path
from typing import Any


def _read_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _parse_start_date(raw: str | None) -> dt.date | None:
    if not raw:
        return None
    return dt.date.fromisoformat(raw.strip())


def build_schedule(
    project: Path,
    *,
    concurrency: int = 3,
    retry_buffer: float = 1.25,
    start_date: str | None = None,
    write: bool = False,
) -> dict[str, Any]:
    """Compile execution waves, parallel/serial cut ordering, critical path, and time estimates."""
    root = project.resolve()
    slots = max(1, int(concurrency))
    header = _read_json(root / "04_board" / "index-header.json")
    smap = _read_json(root / "production-source-map-v1.json")
    audio_manifest = _read_json(root / "production-audio-manifest-v1.json")

    rows: list[dict[str, Any]] = []
    board_path = root / "04_board" / "index.csv"
    if board_path.is_file():
        with board_path.open(newline="", encoding="utf-8-sig") as fh:
            rows = [r for r in csv.DictReader(fh) if (r.get("cut") or "").strip()]

    # Determine scene chains: cuts with start_source == 'prev_tail' chain sequentially after the prior cut in the same scene
    chains_by_scene: dict[str, list[list[dict[str, Any]]]] = {}
    keyframe_cuts: list[str] = []
    flf2v_cuts: list[str] = []
    previs_cuts: list[str] = []

    for r in rows:
        cid = r["cut"].strip()
        m_s = re.search(r"\b(S\d{2,})\b", str(r.get("scene") or cid))
        sid = m_s.group(1) if m_s else "S01"
        ss = str(r.get("start_source") or "ref_frame").strip().lower()
        rm = str(r.get("render_mode") or "").strip().lower()
        if rm == "previs_v2v":
            previs_cuts.append(cid)
        if ss == "flf2v":
            flf2v_cuts.append(cid)
        if ss != "prev_tail":
            keyframe_cuts.append(cid)
            chains_by_scene.setdefault(sid, []).append([r])
        else:
            scene_chains = chains_by_scene.setdefault(sid, [])
            if scene_chains:
                scene_chains[-1].append(r)
            else:
                scene_chains.append([r])

    all_chains: list[tuple[str, list[dict[str, Any]]]] = [
        (sid, ch) for sid, ch_list in chains_by_scene.items() for ch in ch_list
    ]
    max_depth = max((len(ch) for _, ch in all_chains), default=0)

    # Critical path = longest sequential prev_tail chain
    longest_scene, longest_chain = max(all_chains, key=lambda pair: len(pair[1]), default=("", []))
    critical_path_cuts = [r["cut"].strip() for r in longest_chain]

    # Wave 0: Bible reference sheets + Start/End Keyframe Locking + 1-2 Cut Pilot
    bible_refs_needed = len(keyframe_cuts) + len(flf2v_cuts)
    w0_min = round(max(2.0, math.ceil(max(bible_refs_needed, 1) / slots) * 0.75 + 4.0), 1)
    waves: list[dict[str, Any]] = [
        {
            "wave_id": "WAVE-0",
            "phase": "pre_lock_and_pilot",
            "execution_mode": "parallel",
            "concurrency": slots,
            "tasks": [
                f"Lock {len(keyframe_cuts)} start keyframe(s) & {len(flf2v_cuts)} end frame(s) (FD01-FD04 SHA QA)",
                "Run Table Read audio preview + 1-2 cut camera/look pilot lock",
            ],
            "cuts": keyframe_cuts[:2],
            "estimated_minutes": w0_min,
        }
    ]

    # Wave 1A..1N: Depth-layered video clip generation (depth 0 = independent scene openers in parallel; depth k = chained after depth k-1)
    for depth in range(max_depth):
        depth_cuts = [ch[depth]["cut"].strip() for _, ch in all_chains if len(ch) > depth]
        depth_scenes = sorted({sid for sid, ch in all_chains if len(ch) > depth})
        is_chained = depth > 0
        batches = math.ceil(len(depth_cuts) / slots)
        est_m = round(batches * 2.5 * retry_buffer, 1)
        waves.append({
            "wave_id": f"WAVE-1-{depth + 1}",
            "phase": "video_generation",
            "execution_mode": "parallel_after_prev_tail" if is_chained else "parallel_independent",
            "depends_on": [f"WAVE-1-{depth}"] if is_chained else ["WAVE-0"],
            "concurrency": min(slots, len(depth_cuts)),
            "scenes": depth_scenes,
            "cuts": depth_cuts,
            "cut_count": len(depth_cuts),
            "estimated_minutes": est_m,
        })

    # Wave 2: Multimodal Audio (VO narration, MX BGM/OST, FX reinforcement)
    v_jobs = len(audio_manifest.get("voice_jobs") or [])
    m_jobs = len(audio_manifest.get("music_jobs") or [])
    s_jobs = len(audio_manifest.get("sfx_jobs") or [])
    total_audio_jobs = v_jobs + m_jobs + s_jobs
    w2_min = round(max(3.0, math.ceil(max(total_audio_jobs, 1) / slots) * 1.5), 1)
    last_vid_wave = f"WAVE-1-{max_depth}" if max_depth > 0 else "WAVE-0"
    waves.append({
        "wave_id": "WAVE-2",
        "phase": "multimodal_audio",
        "execution_mode": "parallel",
        "depends_on": [last_vid_wave],
        "concurrency": slots,
        "tasks": [f"VO({v_jobs}) · MX/OST({m_jobs}) · FX({s_jobs}) 48kHz stereo WAV generation & NSV02 verify"],
        "estimated_minutes": w2_min,
    })

    # Wave 3: Postproduction (1080p upscale, 4-stem mix, captions, QAF)
    runtime_s = float(header.get("runtime_s") or max(len(rows) * 4, 15))
    w3_min = round(max(4.0, (runtime_s / 60.0) * 3.5 + 3.0), 1)
    waves.append({
        "wave_id": "WAVE-3",
        "phase": "postproduction_and_qaf",
        "execution_mode": "sequential",
        "depends_on": ["WAVE-2"],
        "concurrency": 1,
        "tasks": ["1080p upscale, 4-stem 48kHz mix (-14/-16 LUFS), styled captions, contact-sheet & QAF master"],
        "estimated_minutes": w3_min,
    })

    total_est_min = round(sum(float(w["estimated_minutes"]) for w in waves), 1)
    sdate = _parse_start_date(start_date)
    if sdate is not None:
        # Allocate waves onto calendar days assuming 240 productive minutes/day
        cum_m = 0.0
        for w in waves:
            day_offset = int(cum_m // 240.0)
            w["target_date"] = (sdate + dt.timedelta(days=day_offset)).isoformat()
            cum_m += float(w["estimated_minutes"])

    # DES-105 Axis 7: DOOD (Asset Out of Waves: S/W/H/F/SWF) & Stripboard (Location + TOD clusters)
    vid_waves = [w for w in waves if w.get("phase") == "video_generation"]
    row_by_cut = {r["cut"].strip(): r for r in rows}
    asset_wave_indices: dict[str, set[int]] = {}
    for w_idx, w in enumerate(vid_waves):
        for cid in w.get("cuts") or []:
            rr = row_by_cut.get(cid) or {}
            for col in ("characters_visible", "location", "props"):
                for tok in re.split(r"[;,|\s]+", str(rr.get(col) or "")):
                    base = tok.split("@", 1)[0].strip()
                    if base.startswith(("CHR-", "LOC-", "PRP-")):
                        asset_wave_indices.setdefault(base, set()).add(w_idx)

    dood_matrix: list[dict[str, Any]] = []
    vid_wave_ids = [w["wave_id"] for w in vid_waves]
    for asset_id in sorted(asset_wave_indices):
        idxs = sorted(asset_wave_indices[asset_id])
        first_i, last_i = idxs[0], idxs[-1]
        cells: dict[str, str] = {}
        for wi, wid in enumerate(vid_wave_ids):
            if wi in idxs:
                if wi == first_i == last_i:
                    cells[wid] = "SWF"
                elif wi == first_i:
                    cells[wid] = "S"
                elif wi == last_i:
                    cells[wid] = "F"
                else:
                    cells[wid] = "W"
            elif first_i < wi < last_i:
                cells[wid] = "H"
            else:
                cells[wid] = "-"
        dood_matrix.append({
            "asset_id": asset_id,
            "work_waves": len(idxs),
            "hold_waves": sum(1 for v in cells.values() if v == "H"),
            "waves": cells,
        })

    sb_doc = _read_json(root / "02_bible" / "scene-breakdown-v1.json")
    tod_by_scene: dict[str, str] = {
        str(sc.get("scene_id") or ""): str(sc.get("time_of_day") or "unspecified")
        for sc in (sb_doc.get("scenes") or [])
        if isinstance(sc, dict) and sc.get("scene_id")
    }
    cluster_map: dict[tuple[str, str], list[str]] = {}
    for r in rows:
        cid = r["cut"].strip()
        sc = (r.get("scene") or cid.split("-")[0]).strip()
        loc = (r.get("location") or "UNSPECIFIED").split("@", 1)[0].strip() or "UNSPECIFIED"
        tod = tod_by_scene.get(sc, "unspecified")
        cluster_map.setdefault((loc, tod), []).append(cid)
    stripboard_clusters = [
        {"location": loc, "time_of_day": tod, "cut_count": len(cids), "cuts": cids}
        for (loc, tod), cids in sorted(cluster_map.items())
    ]

    doc: dict[str, Any] = {
        "format": "production-schedule/1",
        "project": root.name,
        "preprod_mode": smap.get("preprod_mode") or header.get("preprod_mode") or "standard",
        "concurrency_slots": slots,
        "retry_buffer_multiplier": retry_buffer,
        "total_cuts": len(rows),
        "keyframe_locked_cuts": len(keyframe_cuts),
        "flf2v_cuts": len(flf2v_cuts),
        "previs_v2v_cuts": len(previs_cuts),
        "max_chain_depth": max_depth,
        "critical_path": {
            "scene": longest_scene,
            "length_cuts": len(critical_path_cuts),
            "cuts": critical_path_cuts,
        },
        "total_estimated_minutes": total_est_min,
        "wave_count": len(waves),
        "waves": waves,
        "dood_matrix": dood_matrix,
        "stripboard_clusters": stripboard_clusters,
    }
    if write:
        jp = root / "04_board" / "production-schedule-v1.json"
        mp = root / "04_board" / "PRODUCTION-SCHEDULE.md"
        jp.parent.mkdir(parents=True, exist_ok=True)
        jp.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        mp.write_text(render_markdown(doc), encoding="utf-8")
        doc["written_json"] = str(jp)
        doc["written_md"] = str(mp)
    return doc


def render_markdown(doc: dict[str, Any]) -> str:
    cp = doc["critical_path"]
    lines = [
        f"# Production Schedule — {doc['project']}",
        "",
        f"- **Mode:** `{doc['preprod_mode']}` · **Parallel Slots:** {doc['concurrency_slots']} · **Retry Buffer:** {doc['retry_buffer_multiplier']}x",
        f"- **Total Cuts:** {doc['total_cuts']} (Start Keyframes: {doc['keyframe_locked_cuts']} · FLF2V: {doc['flf2v_cuts']} · Previs: {doc['previs_v2v_cuts']})",
        f"- **Critical Path (Longest `prev_tail` Chain):** {cp['scene'] or '-'} ({cp['length_cuts']} cuts: {' → '.join(cp['cuts']) or 'None'})",
        f"- **Estimated Total Wall-Clock:** **{doc['total_estimated_minutes']} min**",
        "",
        "| Wave | Phase | Mode | Depends On | Cuts / Tasks | Est. Min | Date |",
        "|---|---|---|---|---|---:|---|",
    ]
    for w in doc["waves"]:
        deps = ", ".join(w.get("depends_on") or ["-"])
        detail = ", ".join(w.get("cuts") or []) if w.get("phase") == "video_generation" else "; ".join(w.get("tasks") or [])
        lines.append(
            f"| `{w['wave_id']}` | {w['phase']} | {w['execution_mode']} | {deps} | {detail} | {w['estimated_minutes']} | {w.get('target_date', '-')} |"
        )
    if doc.get("stripboard_clusters"):
        lines.extend(["", "## Stripboard (Location × Time-of-Day Clusters)", "", "| Location | Time of Day | Cuts |", "|---|---|---|"])
        for cl in doc["stripboard_clusters"]:
            lines.append(f"| `{cl['location']}` | {cl['time_of_day']} | {', '.join(cl['cuts'])} |")
    if doc.get("dood_matrix"):
        vw_ids = list((doc["dood_matrix"][0].get("waves") or {}).keys())
        lines.extend(["", "## DOOD — Asset Out of Waves (`S`=Start · `W`=Work · `H`=Hold · `F`=Finish · `SWF`=Single)", ""])
        lines.append("| Asset | " + " | ".join(vw_ids) + " | Work |")
        lines.append("|---|" + "|".join("---" for _ in vw_ids) + "|---:|")
        for row in doc["dood_matrix"]:
            cells = " | ".join(row["waves"].get(wid, "-") for wid in vw_ids)
            lines.append(f"| `{row['asset_id']}` | {cells} | {row['work_waves']} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    pb = sub.add_parser("build", help="Generate wave-based production schedule JSON and Markdown")
    pb.add_argument("--project", type=Path, required=True)
    pb.add_argument("--concurrency", type=int, default=3)
    pb.add_argument("--retry-buffer", type=float, default=1.25)
    pb.add_argument("--start-date", default=None, help="Optional YYYY-MM-DD start date")
    pb.add_argument("--write", action="store_true")
    pb.add_argument("--json", action="store_true", dest="as_json")
    args = ap.parse_args(argv)
    res = build_schedule(
        args.project,
        concurrency=args.concurrency,
        retry_buffer=args.retry_buffer,
        start_date=args.start_date,
        write=args.write,
    )
    if args.as_json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"production-schedule: waves={res['wave_count']} cuts={res['total_cuts']} total_min={res['total_estimated_minutes']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
