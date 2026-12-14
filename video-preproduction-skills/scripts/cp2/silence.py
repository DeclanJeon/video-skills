"""Pre-speech silence beats (DES-62 §4.4): `segments[].pause_before_s` in a VPR sidecar becomes a prompt clause.

Only for dialogue the generation model itself speaks (`audio_path: native`). On `separate`/`hybrid` the silence is inserted
by the sound edit, so the sidecar value is recorded but no clause is written. Clauses name no internal ids (IX17).
"""
from __future__ import annotations

from typing import Any

ORDINAL_KO = ("첫 번째", "두 번째", "세 번째", "네 번째", "다섯 번째", "여섯 번째")
BASES = ("emotion_rule", "director", "measured")
MAX_PAUSE_S = 5.0


def spoken_segments(side: dict[str, Any]) -> list[dict[str, Any]]:
    return [seg for shot in side.get("shots", []) for seg in shot.get("segments", []) if seg.get("dialogue")]


def clause(side: dict[str, Any]) -> str:
    """'' when no native dialogue segment declares a pause."""
    if side.get("audio_path") != "native":
        return ""
    parts = []
    for i, seg in enumerate(spoken_segments(side)):
        p = seg.get("pause_before_s")
        if isinstance(p, (int, float)) and not isinstance(p, bool) and p > 0:
            name = ORDINAL_KO[i] if i < len(ORDINAL_KO) else f"{i + 1}번째"
            parts.append(f"{name} 대사 전에 {p:g}초 동안 말없이 멈춘다")
    return (". ".join(parts) + ".") if parts else ""


def validate(side: dict[str, Any]) -> list[str]:
    errs = []
    for i, seg in enumerate(spoken_segments(side)):
        if "pause_before_s" in seg:
            p = seg["pause_before_s"]
            if not isinstance(p, (int, float)) or isinstance(p, bool) or not 0 <= p <= MAX_PAUSE_S:
                errs.append(f"segment {i}: pause_before_s must be a number in [0, {MAX_PAUSE_S:g}]")
        if "pause_basis" in seg and seg["pause_basis"] not in BASES:
            errs.append(f"segment {i}: pause_basis must be one of {BASES}")
        if "pause_before_s" in seg and "pause_basis" not in seg:
            errs.append(f"segment {i}: pause_before_s needs pause_basis (who decided it)")
    return errs
