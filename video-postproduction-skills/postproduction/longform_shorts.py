"""Longform-to-shorts analysis primitives.

These helpers only create proposals. They never mutate media and a clip plan is
renderable only after explicit human approval is present.
"""
from __future__ import annotations

from typing import cast

Record = dict[str, object]


def _as_float(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError("numeric timestamp required")
    return float(value)


def propose_word_gap_silences(
    words: list[Record],
    *,
    min_gap_s: float,
    padding_s: float = 0.0,
) -> list[Record]:
    """Return removable speech-gap candidates inferred from word timestamps."""
    ordered = sorted(words, key=lambda w: (_as_float(w["start"]), _as_float(w["end"])))
    out: list[Record] = []
    for left, right in zip(ordered, ordered[1:]):
        start = _as_float(left["end"]) + padding_s
        end = _as_float(right["start"]) - padding_s
        if end - start >= min_gap_s:
            out.append({
                "start": round(start, 3),
                "end": round(end, 3),
                "kind": "word_gap",
                "reason": "speech_gap",
                "score": 1.0,
            })
    return out


def _overlaps(start: float, end: float, span: Record) -> bool:
    return start < _as_float(span["end"]) and end > _as_float(span["start"])


def propose_highlight_clips(
    transcript: list[Record],
    scenes: list[Record],
    silences: list[Record],
    *,
    target_duration_s: float,
    max_candidates: int,
    min_duration_s: float = 15.0,
    min_words: int = 5,
) -> list[Record]:
    """Rank clip candidates while excluding speech-crossing silence.

    Windows anchor at scene starts but extend up to target_duration across later scene
    boundaries — shorts normally contain cuts, and a heavily edited source has many very
    short scenes. A window shorter than min_duration_s or with fewer than min_words words
    is never a usable short, so it is not proposed (real-data lesson 2026-12-08: a 1s
    scene produced a 1s 'highlight').
    """
    media_end = max((_as_float(w["end"]) for w in transcript), default=0.0)
    candidates: list[Record] = []
    for index, scene in enumerate(scenes):
        start = _as_float(scene["start"])
        end = min(start + target_duration_s, media_end)
        if end - start < min_duration_s:
            continue
        words = [w for w in transcript if _as_float(w["start"]) >= start and _as_float(w["end"]) <= end]
        if len(words) < min_words:
            continue
        active_end = max(_as_float(w["end"]) for w in words)
        first_word_start = min(_as_float(w["start"]) for w in words)
        if any(_overlaps(start, first_word_start, silence) or _overlaps(first_word_start, active_end, silence) for silence in silences):
            continue
        density = len(words) / max(end - start, 0.001)
        score = min(1.0, density / 4.0)
        candidates.append({
            "clip_id": f"highlight-{index + 1:02d}",
            "start": round(start, 3),
            "end": round(end, 3),
            "score": round(score, 3),
            "approval_state": "proposal",
            "reasons": ["scene_anchored", "speech_density", "no_silence_overlap"],
        })
    candidates.sort(key=lambda c: (-_as_float(c["score"]), _as_float(c["start"])))
    return candidates[:max_candidates]


def validate_clip_plan(plan: Record) -> list[str]:
    """Validate that a clip plan is explicit, ordered, and human-approved."""
    errors: list[str] = []
    if plan.get("version") != 1:
        errors.append("clip_plan.version must be 1")
    if not isinstance(plan.get("source"), str) or not plan.get("source"):
        errors.append("clip_plan.source is required")
    clips_obj = plan.get("clips")
    if not isinstance(clips_obj, list) or not clips_obj:
        errors.append("clip_plan.clips must be a non-empty list")
        return errors
    approved_plan = bool(plan.get("approved_by")) and bool(plan.get("approved_at"))
    for index, clip_obj in enumerate(cast(list[object], clips_obj)):
        if not isinstance(clip_obj, dict):
            errors.append(f"clip[{index}]: clip must be an object")
            continue
        clip = cast(Record, clip_obj)
        cid_obj = clip.get("clip_id")
        cid = str(cid_obj) if cid_obj else f"clip[{index}]"
        try:
            start = _as_float(clip["start"])
            end = _as_float(clip["end"])
        except (KeyError, TypeError, ValueError):
            errors.append(f"{cid}: start/end must be numeric")
            continue
        if end <= start:
            errors.append(f"{cid}: end must be after start")
        if clip.get("approval_state") != "approved":
            errors.append(f"{cid}: approval_state must be approved")
    if not approved_plan:
        errors.append("clip_plan: approved_by and approved_at are required")
    return errors
