#!/usr/bin/env python3
"""DES-106 Axes A & B: 8-Point Pre-Flight Prompt Linter (`PF01`-`PF08`) & 4-Family Model Dialect Compiler.

Enforces PDF pp. 43-51 deterministic prompt rules:
  PF01  warning  negative visual wording (no/without/don't/never/not) on positive-rewrite models
  PF02  warning  standalone abstract emotion word without observable physical facial/posture/optical cues
  PF03  warning  action overload: >=3 independent physical actions packed into a <=5s clip
  PF04  error    attribute bleeding: ambiguous pronoun (he/she/they/his/her) or missing left/right spatial anchor in >=2 char cut
  PF05  warning  I2V/FLF2V prompt bloat (>90 words) or redundant static appearance/background re-description
  PF06  warning  simultaneous high-complexity subject acrobatics and multi-axis camera motion
  PF07  error    obsolete quality spam tag (8k/4k/masterpiece/best quality/ultra detailed/hyperrealistic/trending on artstation)
  PF08  warning  camera directive buried past first 25 words, static cut missing ambient motion, or 5s dialogue >15 words/25 syllables

Also provides `compile_for_dialect()` for 4 model families:
  - `dit_prose` (Veo / Sora)
  - `i2v_motion_compact` (Kling / Runway / Seedance I2V, 40-75 word budget: Camera 20% / Action 45% / Physics 20% / Audio 15%)
  - `flf2v_trajectory` (First-Last Frame interpolation trajectory & velocity curve only)
  - `v2v_surface_80` (ControlNet / 3D Pre-vis V2V: 80% surface/lighting/material tokens, zero conflicting camera overrides)

Usage:
  python3 video-preproduction-skills/scripts/prompt_preflight_linter.py check --prompt "..." [--mode i2v] [--chars 2] [--duration 5] [--json]
  python3 video-preproduction-skills/scripts/prompt_preflight_linter.py compile --dialect i2v_motion_compact --camera "..." --action "..." --physics "..." [--audio "..."] [--json]
  python3 video-preproduction-skills/scripts/prompt_preflight_linter.py check-project --project <ROOT> [--json]
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

import yaml

PRE_ROOT = Path(__file__).resolve().parents[1]
VOCAB_PATH = PRE_ROOT / "cinematographer" / "references" / "cinematic-physics-vocab.yaml"

_QUOTED_RE = re.compile(r'["“]([^"”]+)["”]')
_AUDIO_BLOCK_RE = re.compile(r"(?:\[B6\]|\[Audio\]|Audio\s*:).*", re.I | re.S)
_NEG_BLOCK_RE = re.compile(r"\[B7\].*", re.I | re.S)
_NEG_WORD_RE = re.compile(r"\b(no|without|don't|do\s+not|never|not)\b", re.I)
_PRONOUN_RE = re.compile(r"\b(he|she|they|him|her|them|his|their)\b", re.I)
_SPATIAL_ANCHOR_RE = re.compile(r"\b(on\s+the\s+left|on\s+the\s+right|screen[-\s]?left|screen[-\s]?right|foreground|background|left\s+third|right\s+third)\b", re.I)
_PHYSICAL_CUE_RE = re.compile(
    r"\b(brow|eyebrow|eyelid|pupil|gaze|eye\s+dart|jaw|masseter|lip|nostril|tear|sweat|shoulder|breath|inhale|exhale|swallow|catchlight|trembl|clench|au\d+)\b",
    re.I,
)
_ACTION_VERB_RE = re.compile(
    r"\b(opens?|walks?|enters?|picks?\s+up|grabs?|reads?|turns?|spins?|jumps?|leaps?|strikes?|slashes?|kicks?|punches?|sprints?|runs?|falls?|draws?|throws?|pushes?|pulls?|drops?|slams?)\b",
    re.I,
)
_COMPLEX_SUBJECT_RE = re.compile(r"\b(backflip|somersault|aerial\s+spin|mid[-\s]?air\s+kick|acrobatic|spinning\s+leap|brawl|flurry\s+of\s+strikes)\b", re.I)
_COMPLEX_CAMERA_RE = re.compile(r"\b(360[-\s]?degree\s+orbit|orbit\s+and\s+dolly\s+zoom|dolly\s+zoom|whip\s+pan\s+into\s+crane|fast\s+orbit|spiral\s+crane)\b", re.I)
_CAMERA_CUE_RE = re.compile(
    r"\b(camera|dolly|push[-\s]?in|pull[-\s]?out|pan|tilt|track(?:ing)?|orbit|handheld|static|tripod|crane|rack\s+focus|whip\s+pan|close-?up|wide\s+shot|medium\s+shot|low[-\s]?angle|high[-\s]?angle|ots|pov)\b",
    re.I,
)
_AMBIENT_MOTION_RE = re.compile(
    r"\b(breath(?:ing|e)|chest\s+heav|hair|cloth|cloak|robe|wind|breeze|mist|fog|dust|rain|smoke|steam|flicker|blink|shimmer|ripple|leaves|drift(?:ing|s)?)\b",
    re.I,
)
_STATIC_DESC_RE = re.compile(
    r"\b(wearing\s+a|dressed\s+in|tall\s+man\s+with|young\s+woman\s+with|ancient\s+stone\s+walls|brick\s+building\s+with|detailed\s+outfit)\b",
    re.I,
)
_HANGUL_RE = re.compile(r"[\uac00-\ud7a3]")


def load_vocab(path: Path | None = None) -> dict[str, Any]:
    target = path or VOCAB_PATH
    if not target.is_file():
        return {}
    data = yaml.safe_load(target.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def _strip_quotes(text: str) -> str:
    return _QUOTED_RE.sub(" ", text)


def _visual_only(text: str) -> str:
    s = _NEG_BLOCK_RE.sub("", text)
    s = _AUDIO_BLOCK_RE.sub("", s)
    return _strip_quotes(s)


def lint_prompt(
    prompt: str,
    *,
    mode: str = "i2v",
    char_count: int = 1,
    duration_s: float = 5.0,
    positive_rewrite_model: bool = False,
    vocab: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run all 8 Pre-Flight checks (PF01-PF08) on a single prompt string."""
    vb = vocab if vocab is not None else load_vocab()
    text = (prompt or "").strip()
    vis = _visual_only(text)
    words = re.findall(r"[A-Za-z0-9'-]+", vis)
    word_count = len(words)
    findings: list[dict[str, Any]] = []

    def add(code: str, severity: str, message: str, fix: str = "") -> None:
        item: dict[str, Any] = {"code": code, "severity": severity, "message": message}
        if fix:
            item["suggested_fix"] = fix
        findings.append(item)

    # PF01: Negative visual phrasing on positive-rewrite models
    if positive_rewrite_model:
        neg_hits = _NEG_WORD_RE.findall(vis)
        if neg_hits:
            rewrites = vb.get("negative_to_positive_rewrites") or {}
            hint = next((v for k, v in rewrites.items() if k in vis.lower()), "Replace negative visual terms with positive surface/state descriptions.")
            add("PF01", "warning", f"Negative visual wording ({', '.join(sorted(set(w.lower() for w in neg_hits)))}) detected on positive-rewrite model.", hint)

    # PF02: Standalone abstract emotion without physical cues
    abs_map: dict[str, str] = vb.get("abstract_emotion_replacements") or {
        "sad": "inner eyebrows pulled upward, glistening eyes, slumped shoulders",
        "angry": "brows drawn sharply together, clenched jaw, flared nostrils",
        "scared": "widened eyes, rapid eye darts, shallow ragged breathing",
        "epic": "low-angle 24mm wide lens, volumetric god rays, scale contrast",
        "beautiful": "soft directional window light, 85mm shallow depth of field",
    }
    if not _PHYSICAL_CUE_RE.search(vis):
        abs_hits = [k for k in abs_map if re.search(rf"\b{re.escape(k)}\b", vis, re.I)]
        if abs_hits:
            add(
                "PF02",
                "warning",
                f"Abstract emotion/adjective ({', '.join(abs_hits)}) used without observable physical cues.",
                abs_map[abs_hits[0]],
            )

    # PF03: Action overload (>=3 distinct verbs in <=5s clip)
    if duration_s <= 5.5:
        verb_hits = list(dict.fromkeys(m.group(1).lower() for m in _ACTION_VERB_RE.finditer(vis)))
        if len(verb_hits) >= 3:
            add(
                "PF03",
                "warning",
                f"Action overload: {len(verb_hits)} independent action verbs ({', '.join(verb_hits[:5])}) in a {duration_s}s clip.",
                "Split into One Beat, One Shot (1-2 actions per 5s clip).",
            )

    # PF04: Multi-character attribute bleeding (ambiguous pronouns or missing spatial anchoring)
    if char_count >= 2:
        prons = sorted(set(m.group(1).lower() for m in _PRONOUN_RE.finditer(vis)))
        has_spatial = bool(_SPATIAL_ANCHOR_RE.search(vis))
        if prons or not has_spatial:
            reasons: list[str] = []
            if prons:
                reasons.append(f"ambiguous pronouns ({', '.join(prons)})")
            if not has_spatial:
                reasons.append("missing left/right or foreground/background spatial anchoring")
            add(
                "PF04",
                "error",
                f"Multi-character attribute bleeding risk ({char_count} chars): {'; '.join(reasons)}.",
                "Pin coordinates ('On the left side...', 'On the right side...') and repeat unique character identifiers instead of he/she/they.",
            )

    # PF05: I2V/FLF2V static redundancy & prompt bloat (>90 words)
    if mode.lower() in ("i2v", "flf2v"):
        static_hits = _STATIC_DESC_RE.findall(vis)
        if word_count > 90 or len(static_hits) >= 2:
            add(
                "PF05",
                "warning",
                f"I2V/FLF2V bloat/redundancy: {word_count} visual words (target 40-75) and {len(static_hits)} static appearance/background repeats.",
                "Keep static identity/world in Start Frame image prompt; trim video prompt to Camera (20%) + Action (45%) + Ambient Physics (20%) + Audio (15%).",
            )

    # PF06: Simultaneous high-complexity subject motion + multi-axis camera motion
    if _COMPLEX_SUBJECT_RE.search(vis) and _COMPLEX_CAMERA_RE.search(vis):
        add(
            "PF06",
            "warning",
            "Simultaneous complex subject acrobatics and multi-axis camera motion risk spatial melting.",
            "Simplify camera to static/clean tracking when subject moves intensely, or keep subject still during complex orbit/dolly-zoom.",
        )

    # PF07: Obsolete quality tag spam
    banned = vb.get("quality_spam_banned") or [
        "8k", "4k", "masterpiece", "best quality", "ultra detailed",
        "hyperrealistic", "photorealistic", "trending on artstation",
    ]
    spam_hits = [tag for tag in banned if re.search(rf"\b{re.escape(tag)}\b", vis, re.I)]
    if spam_hits:
        rep = str(vb.get("quality_spam_replacement_en") or "shot on 35mm film, natural uneven skin pores, subtle film grain")
        add(
            "PF07",
            "error",
            f"Quality spam tag(s) detected ({', '.join(spam_hits)}); causes oversaturated plastic AI look.",
            f"Remove spam tags and use physical optics: {rep}",
        )

    # PF08: Camera buried late OR static shot missing ambient motion OR 5s dialogue length cap (>15 words / >25 Korean syllables)
    first_25 = " ".join(words[:25])
    if _CAMERA_CUE_RE.search(vis) and not _CAMERA_CUE_RE.search(first_25):
        add(
            "PF08",
            "warning",
            "Camera movement/framing directive is buried past the first 25 words.",
            "Front-load camera trajectory and shot scale into the opening 10-15 tokens.",
        )
    if re.search(r"\b(static|locked-off|tripod)\b", vis, re.I) and not _AMBIENT_MOTION_RE.search(vis):
        add(
            "PF08",
            "warning",
            "Locked/static shot specifies zero subtle ambient motion (risk of frozen slideshow or face hallucination).",
            "Add safe ambient life: subtle chest breathing, drifting hair/cloth, or floating dust/mist.",
        )
    if duration_s <= 5.5:
        for dlg in _QUOTED_RE.findall(text):
            ko_syl = len(_HANGUL_RE.findall(dlg))
            en_words = len(re.findall(r"[A-Za-z0-9'-]+", dlg))
            if ko_syl > 25 or en_words > 15:
                add(
                    "PF08",
                    "warning",
                    f"5s clip spoken dialogue too dense ({ko_syl} Korean syllables / {en_words} English words; cap 25 syl / 15 words).",
                    "Trim line or split across two cuts so speech pacing stays natural without rushing.",
                )

    has_error = any(f["severity"] == "error" for f in findings)
    return {
        "format": "prompt-preflight/1",
        "doc": "DES-106",
        "ok": not has_error,
        "mode": mode,
        "word_count": word_count,
        "finding_count": len(findings),
        "findings": findings,
    }


def sanitize_prompt(prompt: str, *, positive_rewrite_model: bool = False, vocab: dict[str, Any] | None = None) -> str:
    """Deterministically strip quality spam tags and optionally apply positive surface rewrites."""
    vb = vocab if vocab is not None else load_vocab()
    out = prompt
    banned = vb.get("quality_spam_banned") or ["8k", "4k", "masterpiece", "best quality", "ultra detailed", "hyperrealistic", "trending on artstation"]
    removed_any = False
    for tag in banned:
        new_out = re.sub(rf",?\s*\b{re.escape(tag)}\b\s*,?", ", ", out, flags=re.I)
        if new_out != out:
            removed_any = True
            out = new_out
    if removed_any:
        rep = str(vb.get("quality_spam_replacement_en") or "shot on 35mm film, natural uneven skin pores, subtle film grain")
        if "35mm" not in out.lower():
            out = f"{out.rstrip(' ,.')}, {rep}."
    if positive_rewrite_model:
        for neg, pos in (vb.get("negative_to_positive_rewrites") or {}).items():
            out = re.sub(re.escape(neg), pos, out, flags=re.I)
    out = re.sub(r"\s*,\s*,\s*", ", ", out)
    out = re.sub(r"\s{2,}", " ", out).strip(" ,")
    return out


def compile_for_dialect(
    *,
    dialect: str,
    camera: str,
    action: str,
    physics: str = "",
    surface_look: str = "",
    audio: str = "Raw diegetic on-set sound only; no OST, no BGM, no background score.",
    scene_lock: str = "",
) -> dict[str, Any]:
    """Compile structured cut fields into one of the 4 DES-106 model family dialects."""
    d = dialect.strip().lower()
    if d == "dit_prose":
        parts = [p.strip().rstrip(".") + "." for p in (scene_lock, camera, action, physics, surface_look) if p.strip()]
        prompt = " ".join(parts) + (f"\nAudio: {audio.strip()}" if audio.strip() else "")
    elif d == "i2v_motion_compact":
        # Strictly Camera (20%) + Single-Beat Action (45%) + Ambient Physics (20%) + Audio (15%); drop static surface_look bloat
        parts = [p.strip().rstrip(".") + "." for p in (camera, action, physics) if p.strip()]
        prompt = " ".join(parts) + (f" Audio: {audio.strip()}" if audio.strip() else "")
    elif d == "flf2v_trajectory":
        parts = [
            f"Smooth continuous trajectory from the locked start frame to the exact locked end frame: {camera.strip().rstrip('.')}.",
            action.strip().rstrip(".") + "." if action.strip() else "",
            physics.strip().rstrip(".") + "." if physics.strip() else "",
        ]
        prompt = " ".join(p for p in parts if p) + (f" Audio: {audio.strip()}" if audio.strip() else "")
    elif d == "v2v_surface_80":
        # 80% Surface, lighting, material & film look; obey guide motion without conflicting camera override
        parts = [
            "Strictly follow the 3D/V2V guide video camera trajectory and body choreography.",
            surface_look.strip().rstrip(".") + "." if surface_look.strip() else "Shot on 35mm film, natural skin pores, motivated cinematic lighting.",
            physics.strip().rstrip(".") + "." if physics.strip() else "",
        ]
        prompt = " ".join(p for p in parts if p) + (f" Audio: {audio.strip()}" if audio.strip() else "")
    else:
        raise ValueError(f"Unsupported dialect {dialect!r}; expected dit_prose|i2v_motion_compact|flf2v_trajectory|v2v_surface_80")

    prompt = sanitize_prompt(prompt)
    vis_words = len(re.findall(r"[A-Za-z0-9'-]+", _visual_only(prompt)))
    return {
        "format": "dialect-compiled-prompt/1",
        "dialect": d,
        "visual_word_count": vis_words,
        "within_i2v_budget": (30 <= vis_words <= 85) if d == "i2v_motion_compact" else True,
        "prompt": prompt,
    }


def check_project(project: Path) -> dict[str, Any]:
    """Run preflight lint across all VPR-*.md prompts under 06_prompt/."""
    root = project.resolve()
    pdir = root / "06_prompt"
    if not pdir.is_dir():
        return {"format": "project-preflight-audit/1", "ok": True, "checked_files": 0, "findings": []}
    vb = load_vocab()
    all_findings: list[dict[str, Any]] = []
    files = sorted(pdir.glob("VPR-*.md"))
    for fp in files:
        txt = fp.read_text(encoding="utf-8", errors="ignore")
        res = lint_prompt(txt, mode="r2v", char_count=1, duration_s=5.0, vocab=vb)
        for f in res["findings"]:
            all_findings.append({"file": fp.name, **f})
    return {
        "format": "project-preflight-audit/1",
        "ok": not any(f["severity"] == "error" for f in all_findings),
        "checked_files": len(files),
        "finding_count": len(all_findings),
        "findings": all_findings,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    pc = sub.add_parser("check", help="Run PF01-PF08 preflight checks on a prompt string")
    pc.add_argument("--prompt", required=True)
    pc.add_argument("--mode", default="i2v")
    pc.add_argument("--chars", type=int, default=1)
    pc.add_argument("--duration", type=float, default=5.0)
    pc.add_argument("--positive-rewrite", action="store_true")
    pc.add_argument("--json", action="store_true", dest="as_json")

    pd = sub.add_parser("compile", help="Compile cut fields into a 4-family model dialect")
    pd.add_argument("--dialect", choices=("dit_prose", "i2v_motion_compact", "flf2v_trajectory", "v2v_surface_80"), required=True)
    pd.add_argument("--camera", default="")
    pd.add_argument("--action", default="")
    pd.add_argument("--physics", default="")
    pd.add_argument("--surface-look", default="")
    pd.add_argument("--audio", default="Raw diegetic on-set sound only; no OST, no BGM, no background score.")
    pd.add_argument("--scene-lock", default="")
    pd.add_argument("--json", action="store_true", dest="as_json")

    pp = sub.add_parser("check-project", help="Run preflight checks across 06_prompt/VPR-*.md")
    pp.add_argument("--project", type=Path, required=True)
    pp.add_argument("--json", action="store_true", dest="as_json")

    args = ap.parse_args(argv)
    if args.cmd == "check":
        res = lint_prompt(args.prompt, mode=args.mode, char_count=args.chars, duration_s=args.duration, positive_rewrite_model=args.positive_rewrite)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["ok"] else 1
    if args.cmd == "compile":
        res = compile_for_dialect(
            dialect=args.dialect, camera=args.camera, action=args.action,
            physics=args.physics, surface_look=args.surface_look, audio=args.audio, scene_lock=args.scene_lock,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    res = check_project(args.project)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
