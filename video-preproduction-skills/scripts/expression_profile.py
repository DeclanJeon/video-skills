#!/usr/bin/env python3
"""Per-character expression profile (DES-61 §4.4): how this person regulates and leaks emotion.

`apply` filters a unified emotion row (facial/body action) through the profile: `suppress` keeps only a leak channel,
`mask` shows a surface expression plus one leak, `amplify`/`reappraise` leave the row as is. `forbidden_expressions`
become `never` clauses. A character without a profile gets the row unchanged (existing behaviour).
"""
from __future__ import annotations

STYLES = ("suppress", "reappraise", "amplify", "mask")
CHANNELS = ("brow", "mouth", "jaw", "eyes", "hands", "breath", "gaze", "posture")
CONTEXTS = ("public", "private", "superior")
CHANNEL_KO = {"brow": "눈썹", "mouth": "입가", "jaw": "턱", "eyes": "눈매", "hands": "손", "breath": "호흡", "gaze": "시선", "posture": "자세"}


def validate(p: dict) -> list[str]:
    errs: list[str] = []
    if p.get("regulation_style") not in STYLES:
        errs.append(f"regulation_style must be one of {STYLES}")
    pad = p.get("baseline_pad")
    if pad is not None:
        if not (isinstance(pad, dict) and set(pad) == {"v", "a", "d"} and all(isinstance(x, (int, float)) and not isinstance(x, bool) and -1 <= x <= 1 for x in pad.values())):
            errs.append("baseline_pad must be {v, a, d} with numbers in [-1, 1]")
    dc = p.get("display_context", {})
    if not isinstance(dc, dict) or any(k not in CONTEXTS or v not in STYLES for k, v in dc.items()):
        errs.append(f"display_context keys must be in {CONTEXTS} and values in {STYLES}")
    for i, t in enumerate(p.get("tells", [])):
        if t.get("channel") not in CHANNELS:
            errs.append(f"tells[{i}].channel must be one of {CHANNELS}")
        a = t.get("amplitude", 0.3)
        if not isinstance(a, (int, float)) or isinstance(a, bool) or not 0 <= a <= 1:
            errs.append(f"tells[{i}].amplitude must be in [0, 1]")
    for k in ("onset_s", "decay_s"):
        if k in p and (not isinstance(p[k], (int, float)) or isinstance(p[k], bool) or p[k] < 0):
            errs.append(f"{k} must be a non-negative number")
    if not all(isinstance(x, str) and x for x in p.get("forbidden_expressions", [])):
        errs.append("forbidden_expressions must be a list of non-empty strings")
    return errs


def _tell_text(tells: list[dict], emotion_family: str | None) -> tuple[str, list[str]]:
    use = [t for t in tells if t.get("trigger") in (None, "any", emotion_family)] or tells
    ch = [t["channel"] for t in use][:1]
    return "·".join(CHANNEL_KO[c] for c in ch), ch


def apply(emotion_row: dict, profile: dict | None, context: str = "public", family: str | None = None) -> dict:
    """-> {facial_action, body_action, never, applied, leak_channels, style}. `applied` is False when nothing changed."""
    base = {"facial_action": emotion_row.get("facial_action", ""), "body_action": emotion_row.get("body_action", ""), "never": [],
            "applied": False, "leak_channels": [], "style": None}
    if not profile:
        return base
    style = profile.get("regulation_style")
    if context in (profile.get("display_context") or {}):
        style = profile["display_context"][context]
    base["style"] = style
    base["never"] = [f"{x} 금지" for x in profile.get("forbidden_expressions", [])]
    tells = profile.get("tells", [])
    leak_text, leak = _tell_text(tells, family) if tells else ("", [])
    named = f"감정({emotion_row['emotion_ko']})" if emotion_row.get("emotion_ko") else "감정"       # D7 pilot: keep the emotion identifiable under a suppress/mask profile
    if style == "suppress":
        where = f"{leak_text} 한 곳에서만 약하게" if leak_text else "거의 드러나지 않게"
        base.update(facial_action=f"겉표정은 거의 변하지 않고 {named}은 {where} 새어 나온다", body_action="움직임을 줄이고 자세를 유지한다",
                    applied=True, leak_channels=leak)
    elif style == "mask":
        where = f"{leak_text} 한 곳에서 짧게 새는" if leak_text else "짧게 새는"
        base.update(facial_action=f"겉으로는 상황에 맞는 표정을 유지하지만 {where} {named}이 비친다", applied=True, leak_channels=leak)
    elif style == "reappraise":
        base.update(applied=bool(base["never"]))
    else:
        base.update(applied=bool(base["never"]))
    return base
