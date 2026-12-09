"""Deterministic prompt compilation for provider submission (DES-43-MULTISHOT).

Separates audit-grade 8-block VPR documents (`VPR-nn.md`) from concise
model-ready prompts (`<VPR-nn>.compiled.txt`) when `prompt_profile == 'multishot_compact'`.
`full_8block` (the default) passes `VPR-nn.md` through verbatim for 100% backward compatibility.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import re
from typing import Any

from cp2 import model_facts as mf_mod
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


_CONTAINER_ASPECT_RE = re.compile(r'\b(?:16:9|9:16|1:1|4:5|21:9|4k|1080p|720p|480p)\b', re.I)
_CONTAINER_DUR_RE = re.compile(r'\b\d+\s*(?:s|sec|secs|seconds|초)\b', re.I)
_CAMERA_MOVE_PATTERNS: tuple[tuple[str, str], ...] = (
    (r'\bpush(?:ing)?\s+in\b|\bdolly\s+in\b', 'push in'),
    (r'\bpull(?:ing)?\s+(?:out|back)\b|\bdolly\s+out\b', 'pull out'),
    (r'\bpan(?:ning)?(?:\s+left|\s+right)?\b', 'pan'),
    (r'\btilt(?:ing)?(?:\s+up|\s+down)?\b', 'tilt'),
    (r'\bzoom(?:ing)?(?:\s+in|\s+out)?\b', 'zoom'),
    (r'\btracking\b|\bfollow\s+shot\b', 'tracking'),
    (r'\bstatic\b|\blocked[\s-]off\b', 'static'),
)


def _rewrite_negative_to_positive(b7_text: str) -> list[str]:
    cleaned = _clean_text(b7_text)
    if not cleaned:
        return []
    lower = cleaned.lower()
    notes: list[str] = []
    if 'slow motion' in lower or '슬로우' in lower:
        notes.append('natural real-time motion speed')
    if 'flicker' in lower or 'jitter' in lower or '깜빡' in lower:
        notes.append('stable exposure and flicker-free frames')
    if 'duplicated prop' in lower or 'duplicate' in lower or '복제' in lower:
        notes.append('single distinct prop held cleanly with the other hand clearly empty')
    if 'bgm' in lower or 'background score' in lower or 'background music' in lower:
        notes.append('clean diegetic sound only without background music')
    if not notes:
        notes.append('clean natural rendering without visual artifacts')
    return notes


def _strip_container_params(text: str) -> tuple[str, dict[str, str]]:
    found_params: dict[str, str] = {}
    m_asp = _CONTAINER_ASPECT_RE.search(text)
    if m_asp:
        found_params['detected_aspect_or_res'] = m_asp.group(0)
    m_dur = _CONTAINER_DUR_RE.search(text)
    if m_dur:
        found_params['detected_duration'] = m_dur.group(0)
    stripped = _CONTAINER_ASPECT_RE.sub('', text)
    stripped = _CONTAINER_DUR_RE.sub('', stripped)
    stripped = re.sub(r'\s{2,}', ' ', stripped).strip(' ,;.')
    return stripped, found_params


def _inject_inline_camera_tags(text: str) -> tuple[str, list[str]]:
    found_tags: list[str] = []
    for pat, tag in _CAMERA_MOVE_PATTERNS:
        if re.search(pat, text, re.I):
            if tag not in found_tags:
                found_tags.append(tag)
    warnings: list[str] = []
    if len(found_tags) > 1:
        warnings.append(f'multiple_camera_moves_in_single_shot: {found_tags} (prefer 1 primary move)')
    if found_tags:
        tag_str = ' '.join(f'[{t}]' for t in found_tags[:1])
        if tag_str not in text:
            text = f'{text} {tag_str}'.strip()
    return text, warnings


def _doc_freshness(model_profile: dict[str, Any], facts: dict[str, Any] | None, today: datetime.date) -> dict[str, Any]:
    ttl = int(model_profile.get('ttl_days') or 14)
    verified_at = model_profile.get('verified_at')
    prof_status = 'unverified'
    if isinstance(verified_at, str) and model_profile.get('source_url'):
        try:
            age = (today - datetime.date.fromisoformat(verified_at)).days
            prof_status = 'expired' if (age < 0 or age > ttl) else 'fresh'
        except ValueError:
            prof_status = 'unverified'

    facts_status = 'missing'
    if isinstance(facts, dict):
        ok_gate, _ = mf_mod.submission_gate(facts, today=today)
        facts_status = 'fresh' if ok_gate else 'unverified_or_expired'
    return {
        'profile_status': prof_status,
        'facts_status': facts_status,
        'fetch_required': (prof_status != 'fresh') or (facts is not None and facts_status != 'fresh'),
        'verified_at': verified_at,
        'ttl_days': ttl,
        'source_url': model_profile.get('source_url'),
    }


def _compatibility_check(
    side: dict[str, Any],
    model_profile: dict[str, Any],
    facts: dict[str, Any] | None,
    compiled_len: int,
    today: datetime.date,
) -> dict[str, Any]:
    blockers: list[str] = []
    warnings: list[str] = []
    max_chars = model_profile.get('max_prompt_chars')
    if isinstance(max_chars, int) and compiled_len > max_chars:
        warnings.append(f'compiled_prompt length {compiled_len} > max_prompt_chars {max_chars}')

    dur = side.get('duration_s')
    adv_max = model_profile.get('advisory_max_duration_s')
    if isinstance(dur, (int, float)) and isinstance(adv_max, (int, float)) and dur > adv_max and facts is None:
        warnings.append(f'duration_s {dur}s > advisory_max_duration_s {adv_max}s')

    if isinstance(facts, dict):
        ok_gate, reasons = mf_mod.submission_gate(facts, today=today)
        if not ok_gate:
            blockers.extend(f'model_facts: {r}' for r in reasons)
        if isinstance(dur, (int, float)):
            q_errs = mf_mod.quanta_violations(facts, [float(dur)])
            blockers.extend(q_errs)
        ap = side.get('audio_path')
        if ap in ('native', 'separate', 'hybrid'):
            a_ok, a_reasons = mf_mod.audio_gate(facts, ap, today=today)
            if not a_ok:
                warnings.extend(f'audio_gate: {r}' for r in a_reasons)

    return {'ok': not blockers, 'blockers': blockers, 'warnings': warnings}


def compile_for_model(
    vpr_text: str,
    side: dict[str, Any],
    *,
    model_profile: dict[str, Any],
    refplan: dict[str, Any] | None = None,
    model_facts: dict[str, Any] | None = None,
    target_model: str | None = None,
    today: datetime.date | None = None,
) -> dict[str, Any]:
    """Compile model-neutral VPR IR into a provider/model-specific prompt and payload (DES-47)."""
    now = today or datetime.date.today()
    markers = side.get('block_markers') or {f'B{i}': f'[B{i}]' for i in range(1, 9)}
    blocks = split_blocks(vpr_text, markers)
    dialect = str(model_profile.get('dialect') or side.get('provider_dialect') or 'generic')

    shot_list = _format_shots(blocks.get('B5', ''), side)
    b5_text = '\n'.join(shot_list) if shot_list else _clean_text(blocks.get('B5', ''))
    slot_lines = render_slot_mappings(side, refplan, dialect=dialect)

    section_map: dict[str, str] = {
        'b1_shot': _clean_text(blocks.get('B1', '')),
        'b2_intent': _clean_text(blocks.get('B2', '')),
        'b3_subject': _clean_text(blocks.get('B3', '')),
        'b4_setting': _clean_text(blocks.get('B4', '')),
        'references': '\n'.join(slot_lines),
        'b5_action': b5_text,
        'b6_audio': _clean_text(blocks.get('B6', '')),
        'b8_continuity': _clean_text(blocks.get('B8', '')),
        'b7_negative': _clean_text(blocks.get('B7', '')),
    }

    neg_mode = str(model_profile.get('negative_prompt_mode') or 'inline_block')
    negative_prompt = ''
    negative_rewrite_notes: list[str] = []
    if neg_mode == 'separate_field':
        negative_prompt = section_map['b7_negative']
        section_map['b7_negative'] = ''
    elif neg_mode == 'positive_rewrite':
        negative_rewrite_notes = _rewrite_negative_to_positive(section_map['b7_negative'])
        section_map['b7_negative'] = ''

    ordered_keys = list(model_profile.get('block_order') or [
        'b1_shot', 'b2_intent', 'b3_subject', 'b4_setting', 'references', 'b5_action', 'b6_audio', 'b8_continuity', 'b7_negative'
    ])
    sections = [section_map[k] for k in ordered_keys if section_map.get(k)]
    if negative_rewrite_notes:
        sections.append('Quality & style: ' + '; '.join(negative_rewrite_notes) + '.')
    compiled_prompt = '\n\n'.join(sections).strip() + '\n'

    provider_params: dict[str, Any] = {}
    if isinstance(side.get('duration_s'), (int, float)):
        provider_params['duration_s'] = side['duration_s']
    if isinstance(side.get('aspect'), str):
        provider_params['aspect'] = side['aspect']

    if model_profile.get('strip_container_params_from_prose'):
        compiled_prompt, stripped_params = _strip_container_params(compiled_prompt)
        provider_params.update(stripped_params)
        compiled_prompt = compiled_prompt.strip() + '\n'

    extra_warnings: list[str] = []
    if model_profile.get('inline_camera_tags'):
        compiled_prompt, cam_warns = _inject_inline_camera_tags(compiled_prompt.strip())
        compiled_prompt = compiled_prompt.strip() + '\n'
        extra_warnings.extend(cam_warns)

    compat = _compatibility_check(side, model_profile, model_facts, len(compiled_prompt), now)
    compat['warnings'].extend(extra_warnings)
    freshness = _doc_freshness(model_profile, model_facts, now)

    profile_sha = hashlib.sha256(
        json.dumps(model_profile, sort_keys=True, ensure_ascii=False).encode('utf-8')
    ).hexdigest()

    return {
        'target_model': target_model or (model_profile.get('models') or [model_profile.get('id')])[0],
        'provider': model_profile.get('provider'),
        'profile_id': model_profile.get('id'),
        'dialect': dialect,
        'compiled_prompt': compiled_prompt,
        'negative_prompt': negative_prompt,
        'negative_rewrite_notes': negative_rewrite_notes,
        'provider_params': provider_params,
        'compatibility': compat,
        'doc_freshness': freshness,
        'profile_sha256': profile_sha,
    }
