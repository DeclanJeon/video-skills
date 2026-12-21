#!/usr/bin/env python3
"""DES-89 Fair-Use & Content ID safety gate for R-REVIEW (RFU01-RFU10).

Enforces transformative critique structure, strict source-OST muting, clip duration caps,
rolling coverage limits, intercut diversity, non-linear ordering, attribution notices,
and anti-slop bans (no forced mirror-flipping or >20% destructive crop evasion).

Note: Passing RFU01-RFU10 does NOT constitute legal immunity or guaranteed Content ID clearance.
It structurally reduces fingerprint risk and documents fair-use critique intent.

Usage:
  python3 scripts/review_fairuse_lint.py <review-edl-v1.json> [--intake F] [--packaging F] [--out F] [--json]
Exit codes:
  0  ok (0 BLOCK findings)
  2  blocked (>=1 BLOCK finding)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

INTERCUT_KINDS = frozenset({
    "chapter_card",
    "still_ken_burns",
    "blur_poster",
    "freeze_callout",
    "grid_montage",
    "citation_card",
})
RAW_CLIP_KINDS = frozenset({"source_clip", "dx_quote"})

# Thresholds derived from DES-89 34-reference Flucto corpus + conservative safety margins.
THRESHOLDS: dict[str, dict[str, float]] = {
    "review_summary": {
        "clip_warn_s": 3.5,
        "clip_block_s": 5.0,
        "clip_hold_block_s": 5.0,
        "rolling_30s_warn": 0.70,
        "rolling_30s_block": 0.85,
        "dx_quote_block_s": 2.8,
        "dx_total_warn": 0.20,
        "dx_total_block": 0.30,
        "transformative_min": 0.60,
        "intercut_window_s": 300.0,
        "intercut_min_kinds": 2.0,
    },
    "review_critique": {
        "clip_warn_s": 5.0,
        "clip_block_s": 5.0,
        "clip_hold_block_s": 8.0,
        "rolling_30s_warn": 0.60,
        "rolling_30s_block": 0.85,
        "dx_quote_block_s": 3.5,
        "dx_total_warn": 0.15,
        "dx_total_block": 0.30,
        "transformative_min": 0.70,
        "intercut_window_s": 300.0,
        "intercut_min_kinds": 3.0,
    },
    "review_shorts": {
        "clip_warn_s": 2.5,
        "clip_block_s": 3.5,
        "clip_hold_block_s": 3.5,
        "rolling_30s_warn": 0.75,
        "rolling_30s_block": 0.85,
        "dx_quote_block_s": 2.0,
        "dx_total_warn": 0.18,
        "dx_total_block": 0.30,
        "transformative_min": 0.65,
        "intercut_window_s": 60.0,
        "intercut_min_kinds": 2.0,
    },
}


def _union_duration(intervals: list[tuple[float, float]]) -> float:
    cleaned = sorted((max(0.0, s), max(0.0, e)) for s, e in intervals if e > s)
    if not cleaned:
        return 0.0
    cur_s, cur_e = cleaned[0]
    total = 0.0
    for s, e in cleaned[1:]:
        if s <= cur_e:
            cur_e = max(cur_e, e)
        else:
            total += cur_e - cur_s
            cur_s, cur_e = s, e
    return total + (cur_e - cur_s)


def _overlap(intervals: list[tuple[float, float]], win_s: float, win_e: float) -> float:
    clipped = [(max(s, win_s), min(e, win_e)) for s, e in intervals if e > win_s and s < win_e]
    return _union_duration(clipped)


def _finding(code: str, severity: str, message: str, event_id: str | None = None, metric: Any = None) -> dict[str, Any]:
    out: dict[str, Any] = {"code": code, "severity": severity, "message": message}
    if event_id:
        out["event_id"] = event_id
    if metric is not None:
        out["metric"] = metric
    return out


def lint_review_edl(
    edl: dict[str, Any],
    *,
    intake: dict[str, Any] | None = None,
    packaging: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Evaluate RFU01-RFU10 against a review-edl-v1 dict. Returns structured report."""
    findings: list[dict[str, Any]] = []
    submode = str(edl.get("submode") or "review_critique")
    if submode not in THRESHOLDS:
        findings.append(_finding("RFU00", "BLOCK", f"Unknown submode: {submode!r}"))
        submode = "review_critique"
    th = THRESHOLDS[submode]

    rights_status = str(edl.get("rights_status") or (intake or {}).get("rights_status") or "unverified")
    license_hash = edl.get("license_evidence_sha256") or (intake or {}).get("license_evidence_sha256")
    licensed_relaxed = rights_status in ("licensed", "press_kit") and isinstance(license_hash, str) and len(license_hash) >= 16

    events = sorted(list(edl.get("events") or []), key=lambda e: float(e.get("tl_start_s", 0.0)))
    duration_s = float(edl.get("duration_s") or 0.0)
    if duration_s <= 0.0 and events:
        duration_s = max(float(e.get("tl_end_s", 0.0)) for e in events)
    if not events or duration_s <= 0.0:
        findings.append(_finding("RFU00", "BLOCK", "EDL has no timeline events or zero duration"))
        return {"ok": False, "submode": submode, "rights_status": rights_status, "findings": findings, "metrics": {}}

    source_intervals: list[tuple[float, float]] = []
    raw_only_intervals: list[tuple[float, float]] = []
    dx_intervals: list[tuple[float, float]] = []
    intercut_intervals: list[tuple[float, float]] = []
    vo_intervals: list[tuple[float, float]] = []
    intercut_kinds_used: set[str] = set()
    max_clip_s = 0.0
    max_dx_s = 0.0

    for seg in edl.get("vo_segments") or []:
        if seg.get("kind", "vo") == "vo":
            s0, s1 = float(seg.get("start_s", 0.0)), float(seg.get("end_s", 0.0))
            if s1 > s0:
                vo_intervals.append((s0, s1))

    # Track RFU01 continuous source runs across adjacent source_clip events of the same source_id
    chrono_run = 1
    prev_ev: dict[str, Any] | None = None

    for ev in events:
        eid = str(ev.get("event_id") or "?")
        kind = str(ev.get("kind") or "")
        s0 = float(ev.get("tl_start_s", 0.0))
        s1 = float(ev.get("tl_end_s", 0.0))
        dur = max(0.0, s1 - s0)

        # RFU10: Anti-slop bans (always enforced, even when licensed)
        if ev.get("mirror_flip") is True:
            findings.append(_finding("RFU10", "BLOCK", "Forced mirror_flip is forbidden (anti-slop Content ID policy)", eid))
        crop_loss = float(ev.get("crop_loss_pct") or 0.0)
        if crop_loss > 20.0:
            findings.append(_finding("RFU10", "BLOCK", f"crop_loss_pct={crop_loss:.1f}% exceeds 20% limit", eid, crop_loss))
        speed = float(ev.get("speed") or 1.0)
        if speed < 0.85 or speed > 1.35:
            findings.append(_finding("RFU10", "BLOCK", f"speed={speed:.2f}x outside natural range [0.85, 1.35]", eid, speed))

        if kind in INTERCUT_KINDS:
            intercut_intervals.append((s0, s1))
            intercut_kinds_used.add(kind)
            prev_ev = ev
            chrono_run = 1
            continue

        if kind == "source_clip":
            source_intervals.append((s0, s1))
            raw_only_intervals.append((s0, s1))
            max_clip_s = max(max_clip_s, dur)
            hold_reason = str(ev.get("analysis_hold_reason") or "").strip()
            block_cap = th["clip_hold_block_s"] if hold_reason else th["clip_block_s"]
            sev_clip = "INFO" if licensed_relaxed else None

            # RFU01
            if dur > block_cap + 1e-6:
                findings.append(_finding(
                    "RFU01", sev_clip or "BLOCK",
                    f"source_clip duration {dur:.2f}s exceeds {submode} cap {block_cap:.1f}s",
                    eid, round(dur, 3),
                ))
            elif dur > th["clip_warn_s"] + 1e-6 and not hold_reason:
                findings.append(_finding(
                    "RFU01", sev_clip or "WARN",
                    f"source_clip duration {dur:.2f}s above soft target {th['clip_warn_s']:.1f}s (add intercut or analysis_hold_reason)",
                    eid, round(dur, 3),
                ))

            # RFU03: Source OST/BGM MUST be muted on all non-dx_quote clips (always BLOCK)
            if ev.get("mute_source_audio") is not True:
                findings.append(_finding(
                    "RFU03", "BLOCK",
                    "source_clip must set mute_source_audio=true to strip source OST/BGM",
                    eid,
                ))

            # RFU08: Consecutive chronological clone check on same source_id
            if (
                prev_ev is not None
                and prev_ev.get("kind") == "source_clip"
                and prev_ev.get("source_id")
                and prev_ev.get("source_id") == ev.get("source_id")
                and ev.get("src_in_s") is not None
                and prev_ev.get("src_out_s") is not None
            ):
                gap = float(ev["src_in_s"]) - float(prev_ev["src_out_s"])
                if 0.0 <= gap < 5.0:
                    chrono_run += 1
                    if not licensed_relaxed and chrono_run >= 5:
                        findings.append(_finding(
                            "RFU08", "BLOCK",
                            f"{chrono_run} consecutive chronological clips from {ev['source_id']} (gap={gap:.2f}s < 5s)",
                            eid, chrono_run,
                        ))
                    elif not licensed_relaxed and chrono_run >= 3:
                        findings.append(_finding(
                            "RFU08", "WARN",
                            f"{chrono_run} consecutive chronological clips from {ev['source_id']} (gap={gap:.2f}s < 5s); inject intercut or reorder",
                            eid, chrono_run,
                        ))
                else:
                    chrono_run = 1
            else:
                chrono_run = 1
            prev_ev = ev
            continue

        if kind == "dx_quote":
            source_intervals.append((s0, s1))
            dx_intervals.append((s0, s1))
            max_dx_s = max(max_dx_s, dur)
            # RFU04
            if dur > th["dx_quote_block_s"] + 1e-6:
                findings.append(_finding(
                    "RFU04", "INFO" if licensed_relaxed else "BLOCK",
                    f"dx_quote duration {dur:.2f}s exceeds cap {th['dx_quote_block_s']:.1f}s",
                    eid, round(dur, 3),
                ))
            if ev.get("vocal_band_filter") is not True:
                findings.append(_finding("RFU04", "BLOCK", "dx_quote must enable vocal_band_filter=true (suppress source OST bands)", eid))
            if ev.get("vo_paused") is not True:
                findings.append(_finding("RFU04", "BLOCK", "dx_quote must set vo_paused=true (no VO collision)", eid))
            prev_ev = ev
            chrono_run = 1
            continue

        prev_ev = ev

    # RFU02: Rolling 30s raw source duty cycle
    win_len = min(30.0, duration_s)
    max_rolling = 0.0
    step = 1.0 if duration_s <= 600 else 5.0
    t = 0.0
    while t <= max(0.0, duration_s - win_len) + 1e-6:
        occ = _overlap(raw_only_intervals, t, t + win_len) / max(0.001, win_len)
        max_rolling = max(max_rolling, occ)
        t += step
    if not licensed_relaxed:
        if max_rolling > th["rolling_30s_block"] + 1e-6:
            findings.append(_finding("RFU02", "BLOCK", f"Peak {win_len:.0f}s raw clip ratio {max_rolling*100:.1f}% > {th['rolling_30s_block']*100:.0f}%", metric=round(max_rolling, 3)))
        elif max_rolling > th["rolling_30s_warn"] + 1e-6:
            findings.append(_finding("RFU02", "WARN", f"Peak {win_len:.0f}s raw clip ratio {max_rolling*100:.1f}% > {th['rolling_30s_warn']*100:.0f}%", metric=round(max_rolling, 3)))

    # RFU05: Total dx_quote ratio
    dx_total_ratio = _union_duration(dx_intervals) / duration_s
    if not licensed_relaxed:
        if dx_total_ratio > th["dx_total_block"] + 1e-6:
            findings.append(_finding("RFU05", "BLOCK", f"dx_quote total ratio {dx_total_ratio*100:.1f}% > {th['dx_total_block']*100:.0f}%", metric=round(dx_total_ratio, 3)))
        elif dx_total_ratio > th["dx_total_warn"] + 1e-6:
            findings.append(_finding("RFU05", "WARN", f"dx_quote total ratio {dx_total_ratio*100:.1f}% > {th['dx_total_warn']*100:.0f}%", metric=round(dx_total_ratio, 3)))

    # RFU06: Transformative commentary coverage (VO + intercuts)
    trans_ratio = _union_duration(vo_intervals + intercut_intervals) / duration_s
    if not licensed_relaxed and trans_ratio + 1e-6 < th["transformative_min"]:
        findings.append(_finding(
            "RFU06", "BLOCK",
            f"Transformative coverage (VO + intercuts) {trans_ratio*100:.1f}% < required {th['transformative_min']*100:.0f}%",
            metric=round(trans_ratio, 3),
        ))

    # RFU07: Intercut diversity scaled to timeline length
    required_kinds = int(th["intercut_min_kinds"])
    if duration_s < 45.0:
        required_kinds = min(required_kinds, 1)
    elif duration_s < th["intercut_window_s"]:
        required_kinds = min(required_kinds, 2)
    if len(intercut_kinds_used) < required_kinds:
        findings.append(_finding(
            "RFU07", "WARN",
            f"Only {len(intercut_kinds_used)} intercut kind(s) used ({sorted(intercut_kinds_used)}); target >= {required_kinds}",
            metric=sorted(intercut_kinds_used),
        ))

    # RFU09: Attribution / fair-use notice / verified rights_status
    attr = edl.get("attribution") or {}
    pkg_desc = (packaging or {}).get("description") or {}
    has_notice = bool(str(attr.get("description_notice") or pkg_desc.get("fair_use_and_contact") or "").strip())
    has_holder = bool(str(attr.get("copyright_holder") or "").strip())
    if rights_status == "unverified":
        findings.append(_finding("RFU09", "BLOCK", "rights_status is 'unverified'; specify fair_use_critique, press_kit, or licensed"))
    elif rights_status == "fair_use_critique" and not (has_notice and has_holder):
        findings.append(_finding("RFU09", "BLOCK", "fair_use_critique requires attribution.copyright_holder and attribution.description_notice"))
    elif rights_status in ("licensed", "press_kit") and not licensed_relaxed:
        findings.append(_finding("RFU09", "WARN", f"{rights_status} declared without license_evidence_sha256; strict RFU caps remain active"))
    elif not has_notice:
        findings.append(_finding("RFU09", "WARN", "attribution.description_notice recommended even for licensed/press_kit reviews"))

    block_count = sum(1 for f in findings if f["severity"] == "BLOCK")
    warn_count = sum(1 for f in findings if f["severity"] == "WARN")
    return {
        "ok": block_count == 0,
        "submode": submode,
        "rights_status": rights_status,
        "licensed_relaxed": licensed_relaxed,
        "block_count": block_count,
        "warn_count": warn_count,
        "note": "Structural Content ID risk reduction only — not a legal immunity guarantee.",
        "metrics": {
            "duration_s": round(duration_s, 3),
            "event_count": len(events),
            "max_source_clip_s": round(max_clip_s, 3),
            "max_dx_quote_s": round(max_dx_s, 3),
            "peak_rolling_raw_ratio": round(max_rolling, 3),
            "dx_quote_total_ratio": round(dx_total_ratio, 3),
            "transformative_ratio": round(trans_ratio, 3),
            "intercut_kinds": sorted(intercut_kinds_used),
        },
        "findings": findings,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="DES-89 Fair-Use & Content ID safety gate (RFU01-RFU10)")
    ap.add_argument("edl", type=Path, help="Path to review-edl-v1.json")
    ap.add_argument("--intake", type=Path, default=None, help="Optional review-intake-v1.json")
    ap.add_argument("--packaging", type=Path, default=None, help="Optional packaging-pack-v1.json")
    ap.add_argument("--out", type=Path, default=None, help="Write JSON report to this path")
    ap.add_argument("--json", action="store_true", help="Print JSON report to stdout")
    args = ap.parse_args(argv)

    edl = json.loads(args.edl.read_text(encoding="utf-8"))
    intake = json.loads(args.intake.read_text(encoding="utf-8")) if args.intake and args.intake.is_file() else None
    pkg = json.loads(args.packaging.read_text(encoding="utf-8")) if args.packaging and args.packaging.is_file() else None
    report = lint_review_edl(edl, intake=intake, packaging=pkg)

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        status = "PASS" if report["ok"] else "BLOCK"
        print(f"review_fairuse_lint: {status} (block={report['block_count']}, warn={report['warn_count']}, submode={report['submode']}, rights={report['rights_status']})")
        for f in report["findings"]:
            ev = f" [{f['event_id']}]" if f.get("event_id") else ""
            print(f"  {f['severity']:5s} {f['code']}{ev}: {f['message']}")
    return 0 if report["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
