"""Deterministic prompt compilation for provider submission (DES-43-MULTISHOT).

Separates audit-grade 8-block VPR documents (`VPR-nn.md`) from concise
model-ready prompts (`<VPR-nn>.compiled.txt`) when `prompt_profile == 'multishot_compact'`.
`full_8block` (the default) passes `VPR-nn.md` through verbatim for 100% backward compatibility.
"""
from __future__ import annotations

import re
from typing import Any

from cp2.prompt_dialects import render_slot_mappings
from cp2.prompt_parse import split_blocks

PROMPT_PROFILES = ('full_8block', 'multishot_compact', 'action_timeline')

_REF_STMT_RE = re.compile(
    r'^(?:Use\s+.+?\s+only\s+for\s+.+?\.|'
    r'.+?(?:은|는)\s+.+?에만\s+쓰고\s+.+?(?:은|는)\s+복사하지\s+않는다\.)\s*$',
    re.M,
)
_META_LINE_RE = re.compile(r'^(?:Axis|Light|Props|Hands|소품|손|Beat\s+\d+)\s*:?.*$', re.I)


def _clean_text(text: str) -> str:
    lines = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if _REF_STMT_RE.match(line):
            continue
        lines.append(line)
    return ' '.join(lines).strip()


def _format_shots(b5: str, side: dict[str, Any]) -> list[str]:
    shots = side.get('shots') or []
    markers = {str(i): f'Shot {i}' for i in range(1, len(shots) + 1)}
    shot_blocks = split_blocks(b5, markers) if shots else {}
    out: list[str] = []
    for i, shot in enumerate(shots, 1):
        t0, t1 = shot.get('t', [0, 0])
        body = shot_blocks.get(str(i), '')
        cleaned_lines = []
        for raw in body.splitlines():
            line = raw.strip()
            if not line:
                continue
            if re.match(r'^(?:Axis|Light)\s*:', line, re.I):
                continue
            if re.match(r'^Beat\s+\d+\b', line, re.I):
                continue
            line = re.sub(r'^Action:\s*', '', line, flags=re.I)
            cleaned_lines.append(line)
        summary = ' '.join(cleaned_lines).strip()
        out.append(f'Shot {i} ({t0:g}-{t1:g}s): {summary}' if summary else f'Shot {i} ({t0:g}-{t1:g}s)')
    if not out and b5.strip():
        out.append(_clean_text(b5))
    return out


def _fmt_mmss(sec: float) -> str:
    total = max(0, int(round(float(sec))))
    return f'{total // 60:02d}:{total % 60:02d}'


def _format_action_shots(b5: str, side: dict[str, Any]) -> list[str]:
    shots = side.get('shots') or []
    markers = {str(i): f'Shot {i}' for i in range(1, len(shots) + 1)}
    shot_blocks = split_blocks(b5, markers) if shots else {}
    out: list[str] = []
    for i, shot in enumerate(shots, 1):
        t0, t1 = shot.get('t', [0, 0])
        title = str(shot.get('beat_title') or shot.get('label') or f'SHOT {i}').strip().upper()
        tempo = str(shot.get('tempo') or '').strip()
        tempo_tag = f' [{tempo}]' if tempo and tempo != 'normal' else ''
        body = shot_blocks.get(str(i), '')
        cleaned_lines = []
        for raw in body.splitlines():
            line = raw.strip()
            if not line or re.match(r'^(?:Axis|Light)\s*:', line, re.I) or re.match(r'^Beat\s+\d+\b', line, re.I):
                continue
            cleaned_lines.append(re.sub(r'^Action:\s*', '', line, flags=re.I))
        summary = ' '.join(cleaned_lines).strip()
        header = f'{_fmt_mmss(t0)}–{_fmt_mmss(t1)} | {title}{tempo_tag}'
        out.append(f'{header}\n{summary}' if summary else header)
    if not out and b5.strip():
        out.append(_clean_text(b5))
    return out


def _compile_action_timeline(blocks: dict[str, str], side: dict[str, Any], refplan: dict[str, Any] | None) -> str:
    sections: list[str] = []
    intro = ' '.join(b for b in (_clean_text(blocks.get('B1', '')), _clean_text(blocks.get('B2', ''))) if b)
    if intro:
        sections.append(intro)

    slot_lines = render_slot_mappings(side, refplan)
    if slot_lines:
        sections.append('VISUAL REFERENCES\n' + '\n'.join(slot_lines))

    cast_lock = ' '.join(b for b in (_clean_text(blocks.get('B3', '')), _clean_text(blocks.get('B4', ''))) if b)
    if cast_lock:
        sections.append('CAST AND SETTING LOCK\n' + cast_lock)

    timeline = _format_action_shots(blocks.get('B5', ''), side)
    if timeline:
        sections.append('TIMELINE\n' + '\n\n'.join(timeline))

    audio = _clean_text(blocks.get('B6', ''))
    if audio:
        sections.append('AUDIO\n' + audio)

    neg = ' '.join(b for b in (_clean_text(blocks.get('B8', '')), _clean_text(blocks.get('B7', ''))) if b)
    if neg:
        sections.append('CONTINUITY AND NEGATIVE PROMPT\n' + neg)

    return '\n\n'.join(sections).strip() + '\n'


def compile_prompt(
    vpr_text: str,
    side: dict[str, Any],
    *,
    profile: str | None = None,
    refplan: dict[str, Any] | None = None,
) -> str:
    """Compile a VPR prompt into a provider-ready string according to `prompt_profile`."""
    resolved = profile or side.get('prompt_profile') or 'full_8block'
    if resolved not in PROMPT_PROFILES:
        raise ValueError(f'unknown prompt_profile: {resolved!r} (expected one of {PROMPT_PROFILES})')
    if resolved == 'full_8block':
        return vpr_text

    markers = side.get('block_markers') or {f'B{i}': f'[B{i}]' for i in range(1, 9)}
    blocks = split_blocks(vpr_text, markers)
    if resolved == 'action_timeline':
        return _compile_action_timeline(blocks, side, refplan)

    parts: list[str] = []
    header_bits = [
        _clean_text(blocks.get('B1', '')),
        _clean_text(blocks.get('B2', '')),
        _clean_text(blocks.get('B3', '')),
        _clean_text(blocks.get('B4', '')),
    ]
    header = ' '.join(b for b in header_bits if b)
    if header:
        parts.append(header)

    if side.get('provider_dialect'):
        slot_lines = render_slot_mappings(side, refplan)
        if slot_lines:
            parts.append('\n'.join(slot_lines))

    shot_lines = _format_shots(blocks.get('B5', ''), side)
    if shot_lines:
        parts.append('\n'.join(shot_lines))

    tail_bits = [_clean_text(blocks.get('B6', '')), _clean_text(blocks.get('B8', '')), _clean_text(blocks.get('B7', ''))]
    tail = ' '.join(b for b in tail_bits if b)
    if tail:
        parts.append(tail)

    return '\n\n'.join(parts).strip() + '\n'
