#!/usr/bin/env python3
"""Lint a narrative drama storyboard board (04_board/index.csv) against DES-31.

Checks:
  DR01  ASL <= 3.2s (short_drama) / 4.0s (standard_drama)
  DR02  <2.5s short-cut ratio >= 35% (short_drama) / 25% (standard_drama)
  DR03  >5.0s long-cut ratio <= 15% warn / 25% fail
  DR04  Duration CV >= 0.35
  DR05  Max-1-Speaker-Per-Shot (>4.0s with >=2 speakers onscreen/offscreen and >=2 dialogues)
  DR06  Shot-scale quota (WS/EWS <= 30%, CU/MCU/ECU >= 35%, human CU/MCU >= 1/15s dialogue)
  DR07  Same-scene chain start_source='panel' bypasses <= 40%
  DR08  No >=3 consecutive non-silent static camera cuts
  DR09  J/L-cut dialogue transition budget >= 25% (warn by default, error with --strict-jl)
  DR10  Every on-screen dialogue block includes >=1 speaker MCU/CU/OTS cut

Exit codes:
  0  PASS (0 errors)
  1  FAIL (>=1 errors)
  2  invalid input
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
import re
import statistics
import sys
from typing import Any

CHAIN_RELATIONS = frozenset({"continuous_action", "angle_change", "reaction", "spatial_move"})
WIDE_SCALES = frozenset({"EWS", "WS", "WIDE", "FULL", "FS"})
CLOSE_SCALES = frozenset({"ECU", "BCU", "CU", "MCU"})

PROFILES: dict[str, dict[str, float]] = {
    "short_drama": {
        "max_asl_s": 3.2,
        "min_short_ratio": 0.35,
        "short_threshold_s": 2.5,
        "warn_long_ratio": 0.15,
        "max_long_ratio": 0.25,
        "long_threshold_s": 5.0,
        "min_cv": 0.35,
        "max_panel_bypass_ratio": 0.40,
        "min_jl_ratio": 0.25,
    },
    "standard_drama": {
        "max_asl_s": 4.0,
        "min_short_ratio": 0.25,
        "short_threshold_s": 2.5,
        "warn_long_ratio": 0.20,
        "max_long_ratio": 0.30,
        "long_threshold_s": 5.0,
        "min_cv": 0.35,
        "max_panel_bypass_ratio": 0.40,
        "min_jl_ratio": 0.25,
    },
    "action_drama": {
        "max_asl_s": 2.6,
        "min_short_ratio": 0.45,
        "short_threshold_s": 2.0,
        "warn_long_ratio": 0.12,
        "max_long_ratio": 0.20,
        "long_threshold_s": 5.0,
        "min_cv": 0.30,
        "max_panel_bypass_ratio": 0.65,
        "min_jl_ratio": 0.20,
    },
    "pov_mastery": {
        "min_asl_s": 3.5,
        "max_asl_s": 6.0,
        "min_short_ratio": 0.0,
        "short_threshold_s": 2.5,
        "warn_long_ratio": 0.10,
        "max_long_ratio": 0.15,
        "long_threshold_s": 7.5,
        "min_cv": 0.25,
        "max_panel_bypass_ratio": 0.40,
        "min_jl_ratio": 0.0,
        "max_ws_ratio": 0.15,
        "min_cu_ratio": 0.60,
        "require_human_face_cu": False,
    },
    "historical_storybook": {
        "min_asl_s": 2.8,
        "max_asl_s": 4.8,
        "min_short_ratio": 0.0,
        "short_threshold_s": 2.5,
        "warn_long_ratio": 0.15,
        "max_long_ratio": 0.25,
        "long_threshold_s": 6.5,
        "min_cv": 0.25,
        "max_panel_bypass_ratio": 0.30,
        "min_jl_ratio": 0.0,
        "max_ws_ratio": 0.55,
        "min_cu_ratio": 0.25,
        "require_human_face_cu": False,
    },
    "microdrama_fast": {
        "min_asl_s": 1.2,
        "max_asl_s": 2.4,
        "min_short_ratio": 0.40,
        "short_threshold_s": 2.0,
        "warn_long_ratio": 0.10,
        "max_long_ratio": 0.20,
        "long_threshold_s": 4.0,
        "min_cv": 0.25,
        "max_panel_bypass_ratio": 0.40,
        "min_jl_ratio": 0.15,
        "max_ws_ratio": 0.25,
        "min_cu_ratio": 0.45,
        "require_human_face_cu": True,
    },
    "doc_essay_slow": {
        "min_asl_s": 3.2,
        "max_asl_s": 6.5,
        "min_short_ratio": 0.0,
        "short_threshold_s": 2.5,
        "warn_long_ratio": 0.25,
        "max_long_ratio": 0.40,
        "long_threshold_s": 8.0,
        "min_cv": 0.25,
        "max_panel_bypass_ratio": 0.50,
        "min_jl_ratio": 0.0,
        "max_ws_ratio": 0.65,
        "min_cu_ratio": 0.15,
        "require_human_face_cu": False,
    },
    "ambient_sleep": {
        "min_asl_s": 6.0,
        "max_asl_s": 3600.0,
        "min_short_ratio": 0.0,
        "short_threshold_s": 2.5,
        "warn_long_ratio": 1.0,
        "max_long_ratio": 1.0,
        "long_threshold_s": 60.0,
        "min_cv": 0.0,
        "max_panel_bypass_ratio": 1.0,
        "min_jl_ratio": 0.0,
        "max_ws_ratio": 1.0,
        "min_cu_ratio": 0.0,
        "require_human_face_cu": False,
        "allow_static_runs": True,
    },
    "analog_horror": {
        "min_asl_s": 2.5,
        "max_asl_s": 8.0,
        "min_short_ratio": 0.0,
        "short_threshold_s": 2.5,
        "warn_long_ratio": 0.35,
        "max_long_ratio": 0.50,
        "long_threshold_s": 10.0,
        "min_cv": 0.20,
        "max_panel_bypass_ratio": 0.60,
        "min_jl_ratio": 0.0,
        "max_ws_ratio": 0.70,
        "min_cu_ratio": 0.10,
        "require_human_face_cu": False,
        "allow_static_runs": True,
    },
    "quiz_loop": {
        "min_asl_s": 1.5,
        "max_asl_s": 4.5,
        "min_short_ratio": 0.0,
        "short_threshold_s": 2.5,
        "warn_long_ratio": 0.20,
        "max_long_ratio": 0.35,
        "long_threshold_s": 6.0,
        "min_cv": 0.20,
        "max_panel_bypass_ratio": 0.60,
        "min_jl_ratio": 0.0,
        "max_ws_ratio": 0.70,
        "min_cu_ratio": 0.0,
        "require_human_face_cu": False,
        "allow_static_runs": True,
    },
}

_STATIC_RE = re.compile(r"(고정|정적|락오프|\bstatic\b|\blocked\b)", re.I)
_MOVING_RE = re.compile(r"(푸시\s*인|핸드헬드|트래킹|패닝|틸트|돌리|크레인|줌|무빙|push-?in|handheld|pan|tilt|dolly|track|zoom)", re.I)


def _parse_tokens(raw: str, prefix_regex: str) -> list[str]:
    if not raw or raw.strip().startswith("none") or raw.strip() == "—":
        return []
    return re.findall(prefix_regex, raw)


def _infer_scale_from_text(text: str) -> str | None:
    if not text:
        return None
    m = re.search(r"\b(EWS|WS|MCU|CU|ECU|OTS|MS)\b", text)
    if m:
        return m.group(1)
    if re.search(r"(매크로|인서트|\bmacro\b|\binsert\b)", text, re.I):
        return "ECU"
    if re.search(r"미디엄\s*클로즈", text):
        return "MCU"
    if re.search(r"클로즈업", text):
        return "CU"
    if re.search(r"(어깨\s*너머|오버\s*더\s*숄더)", text):
        return "OTS"
    if re.search(r"(와이드|풀샷|풀\s*샷)", text):
        return "WS"
    if re.search(r"(투샷|그룹\s*샷|미디엄|바스트)", text):
        return "MS"
    return None


def _infer_motion_from_text(text: str) -> str | None:
    if not text:
        return None
    has_moving = bool(_MOVING_RE.search(text))
    has_static = bool(_STATIC_RE.search(text))
    if has_moving:
        return "moving"
    if has_static:
        return "static"
    return None


def _parse_cam_lgt_look(cam_doc: Path | None) -> dict[str, tuple[str | None, str | None]]:
    """Map CAM-nn -> (shot_size, motion) from 03_conti/CAM-LGT-LOOK*.md."""
    if cam_doc is None or not cam_doc.is_file():
        return {}
    mapping: dict[str, tuple[str | None, str | None]] = {}
    current_cam: str | None = None
    buf: list[str] = []

    def _flush() -> None:
        if current_cam:
            joined = " ".join(buf)
            mapping[current_cam] = (_infer_scale_from_text(joined), _infer_motion_from_text(joined))

    for line in cam_doc.read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"^##\s+(CAM-[0-9]+)\b", line.strip())
        if m:
            _flush()
            current_cam = m.group(1)
            buf = [line]
        elif line.startswith("## "):
            _flush()
            current_cam = None
            buf = []
        elif current_cam:
            buf.append(line)
    _flush()
    return mapping


def _discover_conti_docs(board_csv: Path | None) -> tuple[Path | None, Path | None]:
    if board_csv is None:
        return None, None
    conti_dir = board_csv.resolve().parent.parent / "03_conti"
    if not conti_dir.is_dir():
        return None, None
    cnt_candidates = sorted(conti_dir.glob("CNT*.md"))
    cam_candidates = sorted(conti_dir.glob("CAM-LGT-LOOK*.md"))
    cnt_doc = cnt_candidates[-1] if cnt_candidates else None
    cam_doc = cam_candidates[-1] if cam_candidates else None
    return cnt_doc, cam_doc


def extract_camera_metadata(
    doc_path: Path | None,
    *,
    cam_doc: Path | None = None,
) -> tuple[dict[str, str], dict[str, str]]:
    """Extract per-cut (shot_scales, camera_motions) from multi-line CNT.md + CAM-LGT-LOOK.md."""
    cam_defaults = _parse_cam_lgt_look(cam_doc)
    scales: dict[str, str] = {}
    motions: dict[str, str] = {}
    if doc_path is None or not doc_path.is_file():
        return scales, motions

    current_cut: str | None = None
    cut_hdr_re = re.compile(r"^#{2,4}\s+(S[0-9]{2}-C[0-9]{2})\b")
    cam_ref_re = re.compile(r"\b(CAM-[0-9]+)\b")

    for line in doc_path.read_text(encoding="utf-8", errors="replace").splitlines():
        hdr_m = cut_hdr_re.match(line.strip())
        if hdr_m:
            current_cut = hdr_m.group(1)
            continue
        if current_cut is None:
            continue
        stripped = line.strip()
        if stripped.startswith("- camera") or stripped.startswith("camera"):
            sc = _infer_scale_from_text(stripped)
            mo = _infer_motion_from_text(stripped)
            cam_m = cam_ref_re.search(stripped)
            if cam_m and cam_m.group(1) in cam_defaults:
                def_sc, def_mo = cam_defaults[cam_m.group(1)]
                sc = sc or def_sc
                mo = mo or def_mo
            if sc:
                scales[current_cut] = sc
            if mo:
                motions[current_cut] = mo
    return scales, motions


def lint_board(
    rows: list[dict[str, str]],
    *,
    profile_name: str = "short_drama",
    doc_scales: dict[str, str] | None = None,
    doc_motions: dict[str, str] | None = None,
    strict_jl: bool = False,
) -> dict[str, Any]:
    if not rows:
        raise ValueError("board CSV has 0 rows")
    cfg = PROFILES[profile_name]
    doc_scales = doc_scales or {}
    doc_motions = doc_motions or {}

    durations: list[float] = []
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []

    chain_total = 0
    chain_panel_bypasses = 0
    scales: list[str] = []
    motions: list[tuple[str, str | None, bool]] = []  # (cut, motion, is_silent)
    dialogue_human_close = 0
    dialogue_cut_count = 0
    dialogue_total_s = 0.0
    jl_cuts = 0
    onscreen_dialogue_scales: dict[str, set[str]] = {}
    onscreen_dialogue_cuts: dict[str, list[str]] = {}

    for row in rows:
        cut = (row.get("cut") or "").strip() or "?"
        try:
            t_start = float(row["t_start"])
            t_end = float(row["t_end"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"cut {cut}: invalid t_start/t_end ({exc})") from exc
        dur = round(t_end - t_start, 6)
        if not math.isfinite(dur) or dur <= 0:
            raise ValueError(f"cut {cut}: non-positive duration {dur}")
        durations.append(dur)

        # DR05: Max-1-Speaker-Per-Shot (>4.0s with >=2 speakers onscreen|offscreen and >=2 dialogues)
        dialogues = _parse_tokens(row.get("dialogue") or "", r"D[0-9]{3,4}")
        onscreen = set(_parse_tokens(row.get("speakers_onscreen") or "", r"CHR-[0-9]+|NAR"))
        offscreen = set(_parse_tokens(row.get("speakers_offscreen") or "", r"CHR-[0-9]+|NAR"))
        all_speakers = onscreen | offscreen
        if dialogues:
            dialogue_cut_count += 1
            dialogue_total_s += dur
        if len(all_speakers) >= 2 and len(dialogues) >= 2 and dur > 4.0:
            errors.append({
                "code": "DR05",
                "target": cut,
                "message": (
                    f"{cut} ({dur:.2f}s) packs {len(all_speakers)} speakers ({sorted(all_speakers)}) "
                    f"and {len(dialogues)} dialogues ({dialogues}) into one >4.0s shot; split into SRS/reaction cuts"
                ),
            })

        long_thr = max(7.0, float(cfg.get("long_threshold_s") or 7.0))
        if dur > long_thr:
            warnings.append({
                "code": "DR03",
                "target": cut,
                "message": f"{cut} duration {dur:.2f}s > {long_thr:.1f}s; verify long-take justification",
            })

        # DR07: Chain panel bypass check
        rel = (row.get("join_relation") or "").strip()
        src = (row.get("start_source") or "").strip()
        if rel in CHAIN_RELATIONS:
            chain_total += 1
            if src == "panel":
                chain_panel_bypasses += 1

        # DR09: J/L-cut overlap markers
        jl_blob = " ".join(
            str(row.get(k) or "") for k in ("transition_in", "transition_out", "segments", "continuity", "join_exception")
        )
        if dialogues and re.search(r"([JL]-?cut|[jl]_cut|audio_lead)", jl_blob, re.I):
            jl_cuts += 1

        # Shot scale & motion
        raw_scale = (row.get("shot_size") or "").strip().upper() or doc_scales.get(cut, "")
        onscreen_human = {s for s in onscreen if s != "NAR"}
        if raw_scale:
            scales.append(raw_scale)
            if dialogues and onscreen_human and raw_scale in {"CU", "MCU"}:
                dialogue_human_close += 1
        if dialogues and onscreen_human and raw_scale:
            cam_blob = f"{row.get('camera_motion') or ''} {row.get('note') or ''}".lower()
            is_ots = raw_scale == "OTS" or ("ots" in cam_blob)
            for did in dialogues:
                onscreen_dialogue_scales.setdefault(did, set()).add("OTS" if is_ots and raw_scale == "MS" else raw_scale)
                onscreen_dialogue_cuts.setdefault(did, []).append(cut)

        raw_motion = (row.get("camera_motion") or "").strip().lower() or doc_motions.get(cut)
        is_silent = (row.get("cut_audio_path") or "").strip() == "silent"
        motions.append((cut, raw_motion, is_silent))

    count = len(durations)
    asl = statistics.fmean(durations)
    stdev = statistics.pstdev(durations) if count > 1 else 0.0
    cv = (stdev / asl) if asl > 0 else 0.0
    short_ratio = sum(1 for d in durations if d < cfg["short_threshold_s"]) / count
    long_ratio = sum(1 for d in durations if d > cfg["long_threshold_s"]) / count

    if asl > cfg["max_asl_s"]:
        errors.append({
            "code": "DR01",
            "target": "board",
            "message": f"ASL {asl:.2f}s exceeds {profile_name} limit {cfg['max_asl_s']:.2f}s",
        })
    elif cfg.get("min_asl_s") and asl < cfg["min_asl_s"]:
        errors.append({
            "code": "DR01",
            "target": "board",
            "message": f"ASL {asl:.2f}s below {profile_name} minimum {cfg['min_asl_s']:.2f}s (over-cutting breaks mastery flow)",
        })
    if short_ratio < cfg["min_short_ratio"]:
        errors.append({
            "code": "DR02",
            "target": "board",
            "message": (
                f"Short-cut (<{cfg['short_threshold_s']}s) ratio {short_ratio*100:.1f}% "
                f"< required {cfg['min_short_ratio']*100:.0f}%"
            ),
        })
    if long_ratio > cfg["max_long_ratio"]:
        errors.append({
            "code": "DR03",
            "target": "board",
            "message": (
                f"Long-cut (>{cfg['long_threshold_s']}s) ratio {long_ratio*100:.1f}% "
                f"> max {cfg['max_long_ratio']*100:.0f}%"
            ),
        })
    elif long_ratio > cfg["warn_long_ratio"]:
        warnings.append({
            "code": "DR03",
            "target": "board",
            "message": (
                f"Long-cut (>{cfg['long_threshold_s']}s) ratio {long_ratio*100:.1f}% "
                f"> recommended {cfg['warn_long_ratio']*100:.0f}%"
            ),
        })

    if count >= 4 and cv < cfg["min_cv"]:
        errors.append({
            "code": "DR04",
            "target": "board",
            "message": f"Duration CV {cv:.3f} < minimum {cfg['min_cv']:.2f} (monotonous pacing)",
        })

    panel_bypass_ratio = (chain_panel_bypasses / chain_total) if chain_total else 0.0
    if chain_total >= 3 and panel_bypass_ratio > cfg["max_panel_bypass_ratio"]:
        errors.append({
            "code": "DR07",
            "target": "board",
            "message": (
                f"Chain cuts bypassing prev_tail/prev_ref via start_source='panel': "
                f"{chain_panel_bypasses}/{chain_total} ({panel_bypass_ratio*100:.1f}% > "
                f"{cfg['max_panel_bypass_ratio']*100:.0f}%)"
            ),
        })

    scale_stats: dict[str, Any] = {"available": bool(scales), "count": len(scales)}
    if not scales:
        warnings.append({
            "code": "DR06",
            "target": "board",
            "message": "Shot scales unavailable (supply shot_size column or --camera-doc CNT.md to verify WS/CU quotas)",
        })
    else:
        ws_ratio = sum(1 for s in scales if s in WIDE_SCALES) / len(scales)
        cu_ratio = sum(1 for s in scales if s in CLOSE_SCALES) / len(scales)
        scale_stats["ws_ratio"] = round(ws_ratio, 4)
        scale_stats["cu_ratio"] = round(cu_ratio, 4)
        scale_stats["dialogue_human_cu_mcu"] = dialogue_human_close
        max_ws = cfg.get("max_ws_ratio", 0.30)
        min_cu = cfg.get("min_cu_ratio", 0.35)
        if ws_ratio > max_ws:
            errors.append({
                "code": "DR06",
                "target": "board",
                "message": f"Wide-shot (WS/EWS) ratio {ws_ratio*100:.1f}% > max {max_ws*100:.0f}%",
            })
        if cu_ratio < min_cu:
            errors.append({
                "code": "DR06",
                "target": "board",
                "message": f"Close-up (CU/MCU/ECU) ratio {cu_ratio*100:.1f}% < min {min_cu*100:.0f}%",
            })
        if cfg.get("require_human_face_cu", True):
            if dialogue_cut_count > 0 and dialogue_human_close == 0:
                errors.append({
                    "code": "DR06",
                    "target": "board",
                    "message": "0 human CU/MCU cuts in dialogue scenes (DR06 hard fail)",
                })
            elif dialogue_total_s >= 20.0:
                needed = max(1, int(dialogue_total_s // 15.0))
                if dialogue_human_close < needed:
                    warnings.append({
                        "code": "DR06",
                        "target": "board",
                        "message": f"Dialogue human CU/MCU count {dialogue_human_close} < recommended {needed} (>=1 per 15s)",
                    })

        # DR10: Every on-screen dialogue block must include >=1 speaker MCU/CU/OTS cut
        if cfg.get("require_human_face_cu", True) and onscreen_dialogue_scales:
            missing_close_dialogues: list[str] = []
            for did, d_scales in onscreen_dialogue_scales.items():
                if not (d_scales & {"CU", "MCU", "BCU", "OTS"}):
                    missing_close_dialogues.append(did)
                    cuts_str = ",".join(onscreen_dialogue_cuts.get(did, []))
                    errors.append({
                        "code": "DR10",
                        "target": cuts_str or did,
                        "message": (
                            f"On-screen dialogue {did} ({cuts_str}) uses only {sorted(d_scales)} — "
                            "must include at least 1 MCU/CU/OTS cut showing speaker face and emotion (DES-31 §3.1)"
                        ),
                    })
            scale_stats["onscreen_dialogues_without_closeup"] = missing_close_dialogues

    # DR08: Consecutive >=3 non-silent static camera cuts
    known_motions = sum(1 for _, m, _ in motions if m is not None)
    static_runs: list[list[str]] = []
    if known_motions >= 4 and not cfg.get("allow_static_runs", False):
        cur: list[str] = []
        for cut, m, is_silent in motions:
            if m == "static" and not is_silent:
                cur.append(cut)
            else:
                if len(cur) >= 3:
                    static_runs.append(cur)
                cur = []
        if len(cur) >= 3:
            static_runs.append(cur)
        for run in static_runs:
            errors.append({
                "code": "DR08",
                "target": ",".join(run),
                "message": f"{len(run)} consecutive non-silent static camera cuts ({run[0]}..{run[-1]} >= 3)",
            })

    # DR09: J/L-cut overlap budget on dialogue cuts
    jl_ratio = (jl_cuts / dialogue_cut_count) if dialogue_cut_count else 1.0
    if dialogue_cut_count >= 3 and jl_ratio < cfg["min_jl_ratio"]:
        item = {
            "code": "DR09",
            "target": "board",
            "message": (
                f"Dialogue J/L-cut overlap ratio {jl_cuts}/{dialogue_cut_count} "
                f"({jl_ratio*100:.1f}% < {cfg['min_jl_ratio']*100:.0f}%)"
            ),
        }
        if strict_jl:
            errors.append(item)
        else:
            warnings.append(item)

    return {
        "verdict": "PASS" if not errors else "FAIL",
        "profile": profile_name,
        "metrics": {
            "cut_count": count,
            "total_s": round(sum(durations), 3),
            "asl_s": round(asl, 3),
            "cv": round(cv, 3),
            "short_cut_ratio": round(short_ratio, 4),
            "long_cut_ratio": round(long_ratio, 4),
            "chain_total": chain_total,
            "chain_panel_bypasses": chain_panel_bypasses,
            "chain_panel_bypass_ratio": round(panel_bypass_ratio, 4),
            "jl_cut_ratio": round(jl_ratio, 4),
            "static_runs": static_runs,
            "shot_scales": scale_stats,
        },
        "errors": errors,
        "warnings": warnings,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--board", type=Path, required=True, help="Path to 04_board/index.csv")
    parser.add_argument("--camera-doc", type=Path, help="Optional 03_conti/CNT.md for shot_size extraction")
    parser.add_argument("--profile", default="short_drama", choices=tuple(PROFILES))
    parser.add_argument("--strict-jl", action="store_true", help="Treat J/L-cut <25% as an error")
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args(argv)

    if not args.board.is_file():
        print(json.dumps({"error": f"board CSV not found: {args.board}"}), file=sys.stderr)
        return 2
    try:
        with args.board.open(newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        auto_cnt, auto_cam = _discover_conti_docs(args.board)
        cnt_doc = args.camera_doc or auto_cnt
        doc_scales, doc_motions = extract_camera_metadata(cnt_doc, cam_doc=auto_cam)
        report = lint_board(
            rows,
            profile_name=args.profile,
            doc_scales=doc_scales,
            doc_motions=doc_motions,
            strict_jl=args.strict_jl,
        )
    except (OSError, ValueError, csv.Error) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2

    if args.as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"DES-31 Drama Rhythm Lint ({report['profile']}): {report['verdict']}")
        m = report["metrics"]
        th = report.get("thresholds", {})
        st = th.get("short_threshold_s", 2.5)
        lt = th.get("long_threshold_s", 5.0)
        print(f"  cuts={m['cut_count']}, ASL={m['asl_s']}s, <{st}s={m['short_cut_ratio']*100:.1f}%, >{lt}s={m['long_cut_ratio']*100:.1f}%, CV={m['cv']}")
        for item in report["errors"]:
            print(f"  ERROR [{item['code']}] {item['target']}: {item['message']}")
        for item in report["warnings"]:
            print(f"  WARN  [{item['code']}] {item['target']}: {item['message']}")
    return 0 if report["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
