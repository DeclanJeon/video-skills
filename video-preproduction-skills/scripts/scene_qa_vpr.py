"""Render a compact B1-B8 QA VPR for DES-94 production emission.

This is not the host-facing scene-card prompt. It is the auditable production
VPR whose structure ``prompt_lint`` can verify. The model-facing submission
remains the exact ``.<model>.compiled.txt`` scene card frozen separately.
"""
from __future__ import annotations

from typing import Any

from cp2.prompt_parse import INTERNAL_ID, normalized_hash
from cp2.references import render_reference_statements

FIXED_BLOCKS = ("B1", "B3", "B4", "B6", "B7")


def _clean(text: Any) -> str:
    value = " ".join(str(text or "").split())
    return INTERNAL_ID.sub("the designated element", value).strip()


def _seconds(value: Any) -> str:
    number = float(value)
    return str(int(number)) if number.is_integer() else f"{number:.1f}"


def _quoted_lines(shots: list[dict[str, Any]], dialogue: dict[str, Any]) -> list[str]:
    out: list[str] = []
    for shot in shots:
        for did, line in (shot.get("lines") or {}).items():
            info = dialogue.get(did) or {}
            speaker = _clean(info.get("speaker") or "the speaker") or "the speaker"
            out.append(f"{speaker}: \"{line}\"")
    return out


def render_qa_vpr(
    clip: dict[str, Any],
    reference_ir: list[dict[str, Any]],
    shots: list[dict[str, Any]],
    dialogue: dict[str, Any],
) -> tuple[str, dict[str, Any]]:
    """Return ``(prompt_text, metadata)`` for a compact production QA VPR.

    ``shots`` and ``dialogue`` are explicit inputs so the sidecar builder and
    renderer share one timing/source-of-truth instead of reparsing the scene
    card. ``clip`` supplies canonical cast, wardrobe, space and format text.
    """
    markers = {f"B{i}": f"[B{i}]" for i in range(1, 9)}

    statement_refs = [
        r for r in reference_ir
        if r.get("kind") in ("image", "video", "audio") and r.get("role") not in ("voice_sample", "speech_video")
    ]
    statements = render_reference_statements(statement_refs, "en")

    canonical: list[str] = []
    for _cid, _label, desc in clip.get("cast") or []:
        if str(desc or "").strip():
            canonical.append(" ".join(str(desc).split()))
    for lock in clip.get("locks") or []:
        text = str(lock or "").strip()
        if text.startswith(("- Wardrobe:", "- 의상:")):
            canonical.append(" ".join(text.split(":", 1)[1].split()))
        elif text.startswith("- "):
            canonical.append(" ".join(text[2:].split()))

    shot_blocks: list[str] = []
    sfx: list[str] = []
    for index, shot in enumerate(shots, 1):
        start = float(shot.get("a", 0.0))
        end = float(shot.get("b", start))
        lines = [f"Shot {index} ({start:.1f}-{end:.1f}s):"]
        for part in shot.get("parts") or []:
            direction = part.get("direction") or {}
            action_bits = [
                _clean(direction.get("camera")).rstrip(". "),
                _clean(direction.get("action")).rstrip(". "),
                _clean(direction.get("performance")).rstrip(". "),
            ]
            sentence = ". ".join(bit for bit in action_bits if bit)
            if sentence:
                lines.append(sentence + ".")
            effect = _clean(direction.get("sfx"))
            if effect and effect not in sfx:
                sfx.append(effect)
        shot_blocks.append("\n".join(lines))

    spoken = _quoted_lines(shots, dialogue)
    if spoken:
        shot_blocks.append("\n".join(spoken))
        shot_blocks.append("On-screen characters keep their mouths closed during off-screen voice lines.")

    has_dialogue = bool(spoken)
    duration = _seconds(clip.get("duration_s", 0))
    blocks = {
        "B1": _clean(
            f"{duration}s, {clip.get('aspect', '')}, 24fps, {clip.get('look', '')}. "
            "Continuous sequence connected by hard cuts."
        ),
        "B2": "\n".join([
            "Maintain strict continuity of cast, wardrobe, location, and props.",
            *statements,
            "Do not render character sheet grids, multiple poses, or text labels.",
        ]).strip(),
        "B3": "\n".join(canonical),
        "B4": _clean(clip.get("space") or "Preserve spatial axis and lighting from the incoming state."),
        "B5": "\n\n".join(part for part in shot_blocks if part.strip()),
        "B6": _clean(
            ("Speak only the quoted dialogue lines clearly. " if has_dialogue else "No dialogue. ")
            + (f"SFX: {', '.join(sfx)}. " if sfx else "")
            + "Sync SFX to on-screen motion on the exact frame. No background music, no score, no soundtrack."
        ),
        "B7": "No captions, no subtitles, no readable text, no watermarks, no logos.",
        "B8": _clean(f"{clip.get('end', '')}. Prohibitions: {clip.get('ban', '')}"),
    }

    prompt = "\n\n".join(f"{markers[name]}\n{blocks[name]}" for name in markers) + "\n"
    meta = {
        "block_markers": markers,
        "fixed_block_hash": {name: normalized_hash(blocks[name]) for name in FIXED_BLOCKS},
    }
    return prompt, meta
