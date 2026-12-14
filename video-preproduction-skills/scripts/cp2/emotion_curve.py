"""In-cut emotion curve (DES-62 §4.6): `segments[].emotion_curve` of 2-4 points, e.g. smile -> face stiffens -> tears held, smile again.

A point is `{t_frac, state | emotion_id, intensity?}`; `t_frac` runs 0..1 over the segment and must increase. A *transition* is a change
between consecutive points. Because one clip can safely carry only about one big change (DES-12), more than MAX_TRANSITIONS
transitions in a sidecar is DA03 (split the cut), and a jump that is large in PAD space is DA04. Warnings only.
"""
from __future__ import annotations

import math
from typing import Any

MAX_POINTS, MIN_POINTS = 4, 2
MAX_TRANSITIONS = 2
PAD_JUMP_MAX = 1.2          # starting value (hypothesis): PAD distance between adjacent points above which DA04 is raised


def segments_with_curve(side: dict[str, Any]) -> list[dict[str, Any]]:
    return [seg for shot in side.get("shots", []) for seg in shot.get("segments", []) if seg.get("emotion_curve")]


def validate_curve(points: Any) -> list[str]:
    errs: list[str] = []
    if not isinstance(points, list) or not MIN_POINTS <= len(points) <= MAX_POINTS:
        return [f"emotion_curve needs {MIN_POINTS}-{MAX_POINTS} points"]
    last = -1.0
    for i, p in enumerate(points):
        t = p.get("t_frac") if isinstance(p, dict) else None
        if not isinstance(t, (int, float)) or isinstance(t, bool) or not 0 <= t <= 1:
            errs.append(f"point {i}: t_frac must be a number in [0, 1]")
            continue
        if t <= last:
            errs.append(f"point {i}: t_frac must increase (got {t} after {last})")
        last = t
        if not (p.get("state") or p.get("emotion_id")):
            errs.append(f"point {i}: needs state or emotion_id")
        if "intensity" in p and (not isinstance(p["intensity"], int) or isinstance(p["intensity"], bool) or not 1 <= p["intensity"] <= 5):
            errs.append(f"point {i}: intensity must be an integer 1..5")
    return errs


def _label(p: dict) -> str:
    return str(p.get("emotion_id") or p.get("state"))


def transitions(points: list[dict]) -> int:
    return sum(1 for a, b in zip(points, points[1:]) if _label(a) != _label(b))


def validate(side: dict[str, Any]) -> list[str]:
    errs = []
    for i, seg in enumerate(segments_with_curve(side)):
        errs += [f"segment {i}: {e}" for e in validate_curve(seg["emotion_curve"])]
    return errs


def findings(side: dict[str, Any], pad: dict[str, tuple[float, float, float]] | None = None) -> list[dict]:
    out: list[dict] = []
    total = 0
    for seg in segments_with_curve(side):
        pts = seg["emotion_curve"]
        if validate_curve(pts):
            continue
        total += transitions(pts)
        if pad:
            for a, b in zip(pts, pts[1:]):
                ea, eb = a.get("emotion_id"), b.get("emotion_id")
                if ea in pad and eb in pad and math.dist(pad[ea], pad[eb]) > PAD_JUMP_MAX:
                    out.append({"code": "DA04", "severity": "warning", "message": f"{ea} -> {eb} jumps {math.dist(pad[ea], pad[eb]):.2f} in PAD space (> {PAD_JUMP_MAX}) inside one segment"})
    if total > MAX_TRANSITIONS:
        out.insert(0, {"code": "DA03", "severity": "warning", "message": f"{total} emotion transitions in one clip (> {MAX_TRANSITIONS}); one clip holds about one big change: split the cut", "suggest": "split_cut"})
    return out


def _point_text(p: dict, emotions: dict[str, dict] | None, profile: dict | None) -> str:
    eid = p.get("emotion_id")
    if eid and emotions and eid in emotions:
        if profile:
            import expression_profile  # noqa: PLC0415
            return expression_profile.apply(emotions[eid], profile)["facial_action"]
        return emotions[eid]["facial_action"]
    return str(p.get("state") or eid)


def clause(side: dict[str, Any], emotions: dict[str, dict] | None = None, profile: dict | None = None) -> str:
    """'<t>초 <표정> → ...' per segment with a curve, times scaled by the segment length; '' when no curve is declared."""
    parts = []
    for shot in side.get("shots", []):
        for seg in shot.get("segments", []):
            pts = seg.get("emotion_curve")
            if not pts or validate_curve(pts):
                continue
            t0, t1 = (seg.get("t") or [0, 0])[:2]
            dur = max(0.0, float(t1) - float(t0))
            steps = [f"{(float(p['t_frac']) * dur):.1f}초 {_point_text(p, emotions, profile)}" for p in pts]
            parts.append(" → ".join(steps))
    return ("감정 변화: " + ". ".join(parts) + ".") if parts else ""
