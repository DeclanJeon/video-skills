"""DES-102: Acting density & model-fit prompt quality linter (AD01-AD08).

Checks compiled video prompts + sidecars for:
  AD01 (warning) — Long emotional/dialogue clip (>=8s) with zero sub-beats/emotion curve transitions
  AD02 (warning) — Abstract emotion adjectives with zero muscle/gaze/breath/FACS specificity
  AD03 (warning) — 2-person dialogue lacking 180-degree axis lock or silent-listener no-lip-sync guard
  AD04 (warning) — High-intensity (>=4) dramatic clip missing anti-overacting/camera restraint guards
  AD05 (error)   — CJK prose >=15% (outside quoted dialogue) sent to an en_required model (Veo/Runway/Omni/Luma)
  AD06 (error)   — acting_sub_beats span exceeds model max_duration_s without acting_split_plan
  AD07 (warning) — positive_rewrite model dropped acting_restraints (zero acting/camera notes in negative_rewrite_notes)
  AD08 (error)   — INTERNAL_ID leaked into compiled prompt prose (L8 alignment)
"""
from __future__ import annotations

import re
from typing import Any

from cp2 import cinematic_acting as ca
from cp2 import model_fit as mfit
from cp2.prompt_parse import INTERNAL_ID

_ABSTRACT_EMOTION_RE = re.compile(
    r"(?:화난\s*표정|슬픈\s*표정|슬프게\s*말|기쁜\s*표정|무서운\s*표정|분노한\s*얼굴|"
    r"\b(?:angry\s+face|sad\s+expression|happy\s+expression|scared\s+face|looks\s+angry|looks\s+sad)\b)",
    re.I,
)
_CONCRETE_ACTING_RE = re.compile(
    r"(?:AU(?:[1-9]|[1-3][0-9]|4[0-6])\b|눈썹|눈꺼풀|콧망울|입술|턱|목\s*근육|시선|호흡|침\s*삼|"
    r"\b(?:brow|eyelid|nostril|lip|jaw|neck|gaze|eyeline|breath|swallow|tear|cheek)\b)",
    re.I,
)
_AXIS_LOCK_RE = re.compile(
    r"(?:180\s*(?:도|-?degree)|화면\s*(?:좌측|우측)|screen[-\s]*(?:left|right)|공간\s*(?:좌측|우측)|eyeline)",
    re.I,
)
_SILENT_LOCK_RE = re.compile(
    r"(?:무발화|입을\s*움직이지|does\s+not\s+move\s+lips|no\s+lip\s+movement|keeps\s+mouth\s+closed|remains\s+completely\s+silent)",
    re.I,
)
_RESTRAINT_RE = re.compile(
    r"(?:overacting|theatrical|screaming|orbit|beauty\s+smoothing|무대식|고함\s*금지|환형|미용\s*보정|naturalistic\s+screen\s+acting|locked-off)",
    re.I,
)
_POSITIVE_ACTING_NOTE_RE = re.compile(
    r"(?:naturalistic|vocal\s+restraint|locked-off|controlled\s+emotional|unretouched|lip\s+articulation|mouth\s+closed|original\s+grounded)",
    re.I,
)
_QUOTED_DIALOGUE_RE = re.compile(r'["“「][^"”」\n]+["”」]|\{[^{}\n]+\}')
_CJK_RE = re.compile(r"[\uac00-\ud7a3\u3040-\u30ff\u4e00-\u9fff]")


def _cjk_ratio_outside_dialogue(prompt: str) -> float:
    stripped = _QUOTED_DIALOGUE_RE.sub(" ", prompt or "")
    compact = re.sub(r"\s+", "", stripped)
    if not compact:
        return 0.0
    return len(_CJK_RE.findall(compact)) / len(compact)


def _sub_beats_total_span(side: dict[str, Any]) -> float:
    beats = []
    if isinstance(side.get("acting_sub_beats"), list):
        beats.extend(b for b in side["acting_sub_beats"] if isinstance(b, dict))
    for sh in side.get("shots") or []:
        if isinstance(sh, dict) and isinstance(sh.get("acting_sub_beats"), list):
            beats.extend(b for b in sh["acting_sub_beats"] if isinstance(b, dict))
    starts, ends = [], []
    for b in beats:
        t = b.get("t")
        if isinstance(t, (list, tuple)) and len(t) == 2:
            try:
                a, e = float(t[0]), float(t[1])
                if e > a:
                    starts.append(a)
                    ends.append(e)
            except (TypeError, ValueError):
                continue
    return (max(ends) - min(starts)) if (starts and ends) else 0.0


def lint_compiled_prompt(
    compiled_result: dict[str, Any],
    side: dict[str, Any],
    *,
    target_model: str | None = None,
    model_profile: dict[str, Any] | None = None,
    host: str | None = None,
) -> list[dict[str, str]]:
    """Run AD01-AD08 acting density and model-fit checks on a compiled prompt result."""
    findings: list[dict[str, str]] = []
    prompt = str(compiled_result.get("compiled_prompt") or "")
    neg_prompt = str(compiled_result.get("negative_prompt") or "")
    neg_notes = list(compiled_result.get("negative_rewrite_notes") or [])
    provider_params = dict(compiled_result.get("provider_params") or {})
    combined = f"{prompt}\n{neg_prompt}\n{' '.join(neg_notes)}"

    fit = mfit.resolve_fit(
        target_model or compiled_result.get("target_model"),
        model_profile=model_profile,
        host=host or side.get("target_host"),
    )

    def add(code: str, severity: str, target: str, message: str) -> None:
        findings.append({"code": code, "severity": severity, "target": target, "message": message})

    # AD01: Long emotional/dialogue clip >= 8s without sub-beat or emotion curve transitions
    dur = float(side.get("duration_s") or 0.0)
    has_sub_beats = bool(side.get("acting_sub_beats")) or any(
        isinstance(sh, dict) and sh.get("acting_sub_beats") for sh in (side.get("shots") or [])
    )
    has_curve = any(
        isinstance(seg, dict) and seg.get("emotion_curve")
        for sh in (side.get("shots") or []) if isinstance(sh, dict)
        for seg in (sh.get("segments") or [])
    )
    has_dialogue_or_acting = bool(side.get("audio_path") in ("native", "hybrid") or ca.has_acting_controls(side))
    if dur >= 8.0 and has_dialogue_or_acting and not has_sub_beats and not has_curve:
        add("AD01", "warning", "acting_sub_beats", f"clip duration {dur:g}s >= 8s has no acting_sub_beats or emotion_curve transitions")

    # AD02: Abstract emotion adjective without concrete muscle/gaze/breath/FACS specificity
    if _ABSTRACT_EMOTION_RE.search(prompt) and not _CONCRETE_ACTING_RE.search(prompt):
        add("AD02", "warning", "prompt", "abstract emotion phrasing used without concrete muscle, gaze, breath, or FACS AU cues")

    # AD03: 2+ speaker dialogue scene lacking 180-degree axis lock or silent-listener guard
    speakers = set()
    for sh in side.get("shots") or []:
        if isinstance(sh, dict):
            for seg in sh.get("segments") or []:
                if isinstance(seg, dict) and seg.get("speaker"):
                    speakers.add(str(seg["speaker"]))
    if len(speakers) >= 2 and not _AXIS_LOCK_RE.search(prompt):
        add("AD03", "warning", "axis_180", "2+ speaker dialogue scene lacks explicit 180-degree left/right axis or eyeline lock")
    if side.get("listener_reaction") and not _SILENT_LOCK_RE.search(combined):
        add("AD03", "warning", "listener_reaction", "listener_reaction declared without explicit silent/no-lip-sync guard")

    # AD04: High-intensity dramatic clip missing restraint guards
    max_intensity = 0
    if isinstance(side.get("facs_acting"), dict) and isinstance(side["facs_acting"].get("intensity"), int):
        max_intensity = max(max_intensity, side["facs_acting"]["intensity"])
    for b in side.get("acting_sub_beats") or []:
        if isinstance(b, dict) and isinstance(b.get("intensity"), int):
            max_intensity = max(max_intensity, b["intensity"])
    if max_intensity >= 4 and not side.get("acting_restraints") and not _RESTRAINT_RE.search(combined):
        add("AD04", "warning", "acting_restraints", f"high-intensity (lv {max_intensity}) acting clip lacks anti-overacting/camera restraint guards")

    # AD05: en_required model receiving CJK prose outside quoted dialogue
    if fit["prompt_language_policy"] == "en_required":
        cjk_ratio = _cjk_ratio_outside_dialogue(prompt)
        if cjk_ratio >= 0.15:
            add(
                "AD05",
                "error",
                fit["target_model"],
                f"en_required model '{fit['target_model']}' received {cjk_ratio:.0%} CJK prose outside dialogue quotes",
            )

    # AD06: acting_sub_beats exceed model max_duration_s without acting_split_plan
    span = _sub_beats_total_span(side)
    max_dur = fit.get("max_duration_s")
    if max_dur and span > float(max_dur) + 0.01 and not provider_params.get("acting_split_plan"):
        add(
            "AD06",
            "error",
            fit["target_model"],
            f"acting_sub_beats span {span:g}s exceeds {fit['target_model']} max_duration_s={max_dur:g}s with no acting_split_plan",
        )

    # AD07: positive_rewrite model dropped acting_restraints
    if fit["negative_prompt_mode"] == "positive_rewrite" and side.get("acting_restraints"):
        if not any(_POSITIVE_ACTING_NOTE_RE.search(n) for n in neg_notes):
            add(
                "AD07",
                "warning",
                fit["target_model"],
                "positive_rewrite model has acting_restraints but emitted zero positive acting/camera restraint notes",
            )

    # AD08: INTERNAL_ID leak
    hit = INTERNAL_ID.search(prompt)
    if hit:
        add("AD08", "error", "prompt", f"internal artifact/emotion ID leaked into compiled prompt: {hit.group(0)}")

    return findings
