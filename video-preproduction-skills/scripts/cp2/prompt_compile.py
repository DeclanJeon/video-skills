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
from cp2.prompt_dialects import bind_inline_references, render_slot_mappings
from cp2 import prompt_restructure as rs
from cp2.prompt_parse import split_blocks

PROMPT_PROFILES = ('full_8block', 'multishot_compact', 'action_timeline')

_REF_STMT_RE = re.compile(
    r'^(?:Use\s+.+?\s+only\s+for\s+.+?\.|'
    r'.+?(?:은|는)\s+.+?에만\s+쓰고\s+.+?(?:은|는)\s+복사하지\s+않는다\.)\s*$',
    re.M,
)
_META_LINE_RE = re.compile(r'^(?:Axis|Light|Props|Hands|소품|손|Beat\s+\d+)\s*:?.*$', re.I)


def _direction_clauses(side: dict[str, Any]) -> str:
    """DES-61: clauses the direction compiler attached to this sidecar. Absent field or CP2_DIRECTION=off -> '' (output unchanged)."""
    import os
    if os.environ.get('CP2_DIRECTION', 'warning').strip().lower() == 'off':
        return ''
    value = side.get('direction_clauses')
    return value.strip() if isinstance(value, str) else ''


def _silence_clause(side: dict[str, Any]) -> str:
    """DES-62: pre-speech silence for native dialogue. Empty when absent, not native, or CP2_DIRECTION=off."""
    import os
    if os.environ.get('CP2_DIRECTION', 'warning').strip().lower() == 'off':
        return ''
    from cp2 import silence
    return silence.clause(side)


def _curve_clause(side: dict[str, Any]) -> str:
    """DES-62: in-cut emotion curve as a timeline sentence. Empty when absent or CP2_DIRECTION=off."""
    import os
    if os.environ.get('CP2_DIRECTION', 'warning').strip().lower() == 'off':
        return ''
    from cp2 import emotion_curve
    return emotion_curve.clause(side)


def _hand_clause(side: dict[str, Any]) -> str:
    """DES-62: hand business. Raises ValueError for a primary hand close-up with no mitigation and no accepted_risk."""
    from cp2 import hand_business
    return hand_business.clause(side)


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


def _parse_inline_shots(b5: str) -> dict[str, str]:
    """Parse both standalone `Shot N` blocks and inline `Shot N (0-5s): Action: ...` headers."""
    parsed: dict[str, list[str]] = {}
    cur_idx: str | None = None
    header_re = re.compile(r'^Shot\s+(\d+)(?:\s*\([^)]*\))?\s*:\s*(.*)$', re.I)
    for raw in b5.splitlines():
        line = raw.strip()
        if not line:
            continue
        m = header_re.match(line)
        if m:
            cur_idx = m.group(1)
            parsed.setdefault(cur_idx, [])
            rest = m.group(2).strip()
            if rest:
                parsed[cur_idx].append(rest)
        elif cur_idx is not None:
            parsed[cur_idx].append(line)
    return {k: '\n'.join(v) for k, v in parsed.items() if v}


def _format_shots(b5: str, side: dict[str, Any]) -> list[str]:
    shots = side.get('shots') or []
    markers = {str(i): f'Shot {i}' for i in range(1, len(shots) + 1)}
    shot_blocks = split_blocks(b5, markers) if shots else {}
    if shots and not any(shot_blocks.values()):
        shot_blocks = _parse_inline_shots(b5)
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
    direction_text = _direction_clauses(side)
    if direction_text:
        header = (header + ' ' + direction_text).strip()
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


_CONTAINER_ASPECT_RE = re.compile(r'(?:,\s*)?\b(?:16:9|9:16|1:1|4:5|21:9|4k|1080p|720p|480p)\b', re.I)
# Match standalone duration specs like ", 10s" or "duration: 10s", never decades (1980s) or shot ranges (0-5s)
_CONTAINER_DUR_RE = re.compile(r'(?<![0-9\(-])(?:,\s*|\bduration\s*:\s*)?\b([1-9]\d?(?:\.\d+)?)\s*(?:s|sec|secs|seconds|초)\b(?!\s*\))', re.I)
_CAMERA_MOVE_PATTERNS: tuple[tuple[str, str], ...] = (
    (r'\bpush(?:ing)?\s+in\b|\bdolly\s+in\b|\bzoom(?:ing)?\s+in\b', 'Push in'),
    (r'\bpull(?:ing)?\s+(?:out|back)\b|\bdolly\s+out\b|\bzoom(?:ing)?\s+out\b', 'Pull out'),
    (r'\bpan(?:ning)?\s+left\b', 'Pan left'),
    (r'\bpan(?:ning)?\s+right\b', 'Pan right'),
    (r'\bpan(?:ning)?\b', 'Pan left'),
    (r'\btilt(?:ing)?\s+up\b', 'Tilt up'),
    (r'\btilt(?:ing)?\s+down\b', 'Tilt down'),
    (r'\bpedestal\s+up\b', 'Pedestal up'),
    (r'\btracking\b|\bfollow\s+shot\b', 'Tracking shot'),
    (r'\bstatic\b|\blocked[\s-]off\b', 'Static shot'),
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
        notes.append('pure diegetic ambient sound only')
    if 'watermark' in lower or 'logo' in lower:
        notes.append('clean unobstructed photographic frame')
    if 'text' in lower or 'subtitle' in lower or 'caption' in lower or '자막' in lower:
        notes.append('pure visual frame free of burned-in typography')
    if 'morph' in lower or 'distort' in lower:
        notes.append('anatomically and geometrically consistent forms')
    if 'shake' in lower or '흔들' in lower:
        notes.append('stabilized cinema rig motion')
    if 'finger' in lower or 'hand' in lower:
        notes.append('natural five-finger hand anatomy')
    if not notes:
        notes.append('clean natural photographic rendering')
    return notes


def _strip_container_params(text: str, total_dur: float | None = None) -> tuple[str, dict[str, Any]]:
    found_params: dict[str, Any] = {}
    m_asp = _CONTAINER_ASPECT_RE.search(text)
    if m_asp:
        found_params['detected_aspect_or_res'] = m_asp.group(0).lstrip(', ').strip()
    m_dur = _CONTAINER_DUR_RE.search(text)
    if m_dur:
        found_params['detected_duration'] = f'{m_dur.group(1)}s'
    elif total_dur is not None:
        found_params['detected_duration'] = f'{total_dur:g}s'

    out_lines: list[str] = []
    for line in text.splitlines():
        s = _CONTAINER_ASPECT_RE.sub('', line)
        s = _CONTAINER_DUR_RE.sub('', s)
        s = re.sub(r'[ \t]{2,}', ' ', s)
        s = re.sub(r'\s+([,.;])', r'\1', s)
        s = re.sub(r'(?:,\s*)+([.;]|$)', r'\1', s).strip()
        out_lines.append(s)
    stripped = '\n'.join(out_lines).strip()
    return stripped, found_params


def _inject_inline_camera_tags(text: str, single_move: bool = True) -> tuple[str, list[str]]:
    found_tags: list[str] = []
    for pat, tag in _CAMERA_MOVE_PATTERNS:
        if re.search(pat, text, re.I) and tag not in found_tags:
            found_tags.append(tag)
    warnings: list[str] = []
    if single_move and len(found_tags) > 1:
        warnings.append(f'multiple_camera_moves_in_single_shot: {found_tags} (prefer 1 primary move)')
    if found_tags:
        primary = f'[{found_tags[0]}]'
        lines = text.splitlines()
        injected = False
        new_lines: list[str] = []
        for line in lines:
            if not injected and re.match(r'^Shot\s+\d+', line.strip(), re.I):
                if primary.lower() not in line.lower():
                    line = f'{primary} {line}'
                injected = True
            new_lines.append(line)
        if not injected and primary.lower() not in text.lower():
            text = f'{primary} {text}'.strip()
        else:
            text = '\n'.join(new_lines)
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
        'fetch_required': (prof_status != 'fresh') or (facts is None) or (facts_status != 'fresh'),
        'verified_at': verified_at,
        'ttl_days': ttl,
        'source_url': model_profile.get('source_url'),
    }


GENERIC_PROMPT_CHARS = 2000  # conservative default when neither the spec nor the profile states a limit
VERIFIED_LIMIT_STATUSES = ('verified', 'official')


def resolve_prompt_limit(model_profile: dict[str, Any], facts: dict[str, Any] | None,
                         today: datetime.date, *, target_model: str | None = None) -> dict[str, Any]:
    """The model's prompt length limit, from its researched spec first.

    1. model facts ``prompt_chars_max`` (verified, within TTL) for the project's model/host
    2. model facts ``prompt_tokens_max`` (verified) x profile ``chars_per_token`` (default 4.0, English)
    3. profile ``max_prompt_chars_by_model[target_model]``, else ``max_prompt_tokens`` x chars_per_token,
       else ``max_prompt_chars``. Its trust comes from ``max_prompt_chars_status`` (``official`` or
       host-measured ``verified`` => verified; estimate/policy => estimate), never from the profile's
       general verification_status.
    4. ``GENERIC_PROMPT_CHARS``
    The working budget is the profile's ``prompt_budget_chars`` when it is below the limit, else the limit.
    """
    chars: int | None = None
    unit, source, status, ref = 'chars', 'default', 'default', None
    fdict = (facts or {}).get('facts') or {}
    ttl = int((facts or {}).get('ttl_days') or 30)
    cpt = float(model_profile.get('chars_per_token') or 4.0)

    def verified(key: str) -> dict[str, Any] | None:
        f = fdict.get(key)
        if isinstance(f, dict) and isinstance(f.get('value'), (int, float)) and f['value'] > 0 \
                and mf_mod.effective_status(f, ttl, today=today) == 'verified':
            return f
        return None

    def positive(v: Any) -> bool:
        return isinstance(v, int) and v > 0

    by_model = model_profile.get('max_prompt_chars_by_model') or {}
    if (f := verified('prompt_chars_max')) is not None:
        chars, source, status, ref = int(f['value']), 'model_facts', 'verified', f.get('source')
    elif (f := verified('prompt_tokens_max')) is not None:
        chars, unit, source, status, ref = int(f['value'] * cpt), 'tokens', 'model_facts', 'verified', f.get('source')
    else:
        if target_model and positive(by_model.get(target_model)):
            chars = by_model[target_model]
        elif positive(model_profile.get('max_prompt_tokens')):
            chars, unit = int(model_profile['max_prompt_tokens'] * cpt), 'tokens'
        elif positive(model_profile.get('max_prompt_chars')):
            chars = model_profile['max_prompt_chars']
        if chars:
            source = 'profile'
            declared = str(model_profile.get('max_prompt_chars_status') or '')
            status = 'verified' if declared in VERIFIED_LIMIT_STATUSES else ('policy' if declared == 'policy' else 'estimate')
            ref = model_profile.get('max_prompt_chars_source') or model_profile.get('source_url')
        else:
            chars = GENERIC_PROMPT_CHARS
    budget = model_profile.get('prompt_budget_chars')
    budget = budget if positive(budget) and budget < chars else chars
    return {'chars': chars, 'budget': budget, 'unit': unit, 'source': source, 'status': status, 'ref': ref}


def _compatibility_check(
    side: dict[str, Any],
    model_profile: dict[str, Any],
    facts: dict[str, Any] | None,
    compiled_len: int,
    today: datetime.date,
    *,
    mode: str = 't2v',
    refplan: dict[str, Any] | None = None,
    b5_text: str = '',
    prompt_limit: dict[str, Any] | None = None,
) -> dict[str, Any]:
    blockers: list[str] = []
    warnings: list[str] = []
    limit = prompt_limit or resolve_prompt_limit(model_profile, facts, today)
    max_chars = limit['chars']
    if limit['status'] == 'policy':
        warnings.append(f"no video model chosen: generic prompt limit {max_chars} chars applies; "
                        "choose the target model to compile against its own limit")
    elif limit['status'] != 'verified':
        warnings.append(f"prompt limit {max_chars} chars is unverified ({limit['source']}: {limit['status']}); "
                        "check the model's spec with provider_doc_sync and record prompt_chars_max in model facts")
    if isinstance(max_chars, int) and compiled_len > max_chars:
        # the compiler already compressed to the limit; what is left is dialogue + binding rules,
        # which the encoder would silently truncate, so the IR itself must be shortened
        msg = (f'compiled_prompt length {compiled_len} > max_prompt_chars {max_chars} after restructuring; '
               'shorten dialogue, cast or sound rules in the IR')
        if limit['status'] == 'policy':
            # no model chosen: the generic limit is a house policy, not an encoder that truncates,
            # so it warns; a chosen model's limit (verified or estimated) blocks
            warnings.append(msg + ' (generic policy limit; choose the target model to enforce its own)')
        else:
            blockers.append(msg)

    supported_modes = [str(m).lower() for m in (model_profile.get('supported_modes') or [])]
    if supported_modes and mode not in supported_modes:
        blockers.append(f'mode {mode!r} not in supported_modes {supported_modes}')

    shots = side.get('shots') or []
    if model_profile.get('supports_multishot_timeline') is False and len(shots) > 1:
        warnings.append(f'multishot timeline ({len(shots)} shots) discouraged on single-shot model')

    dur = side.get('duration_s')
    adv_max = model_profile.get('advisory_max_duration_s')
    if isinstance(dur, (int, float)) and isinstance(adv_max, (int, float)) and dur > adv_max:
        warnings.append(f'duration_s {dur}s > advisory_max_duration_s {adv_max}s')

    aspect = side.get('aspect')
    adv_aspects = model_profile.get('advisory_aspects') or []
    if isinstance(aspect, str) and adv_aspects and aspect not in adv_aspects:
        warnings.append(f'aspect {aspect!r} not in advisory_aspects {adv_aspects}')

    adv_quanta = model_profile.get('advisory_duration_quanta')
    if isinstance(dur, (int, float)) and isinstance(adv_quanta, list) and adv_quanta:
        if not any(abs(float(dur) - float(q)) < 0.05 for q in adv_quanta):
            warnings.append(f'duration_s {dur}s not in advisory_duration_quanta {adv_quanta}')

    if isinstance(facts, dict):
        ok_gate, reasons = mf_mod.submission_gate(facts, today=today)
        if not ok_gate:
            blockers.extend(f'model_facts: {r}' for r in reasons)
        fdict = facts.get('facts') or {}
        ttl = int(facts.get('ttl_days') or 30)
        max_dur_f = fdict.get('max_duration_s')
        if isinstance(dur, (int, float)) and isinstance(max_dur_f, dict) and mf_mod.effective_status(max_dur_f, ttl, today=today) == 'verified':
            if isinstance(max_dur_f.get('value'), (int, float)) and float(dur) > float(max_dur_f['value']):
                blockers.append(f'duration_s {dur}s exceeds verified max_duration_s {max_dur_f["value"]}s')
        aspects_f = fdict.get('aspects')
        if isinstance(aspect, str) and isinstance(aspects_f, dict) and mf_mod.effective_status(aspects_f, ttl, today=today) == 'verified':
            allowed_a = aspects_f.get('value') or []
            if allowed_a and aspect not in allowed_a:
                blockers.append(f'aspect {aspect!r} not in verified aspects {allowed_a}')
        if isinstance(dur, (int, float)):
            q_errs = mf_mod.quanta_violations(facts, [float(dur)], today=today)
            blockers.extend(e.get('message', str(e)) if isinstance(e, dict) else str(e) for e in q_errs)

        # Reference cap & policy checks
        refs = side.get('references') or []
        mrc_f = fdict.get('mode_reference_caps')
        if isinstance(mrc_f, dict) and mf_mod.effective_status(mrc_f, ttl, today=today) == 'verified':
            cap = (mrc_f.get('value') or {}).get(mode) or {}
            img_c = sum(1 for r in refs if isinstance(r, dict) and r.get('attach') not in ('prev_tail_video', 'prev_ref') and r.get('role') not in ('voice_sample', 'audio_ref', 'speech_video'))
            if isinstance(cap.get('images'), int) and img_c > cap['images']:
                blockers.append(f'image references {img_c} > verified {mode}.images cap {cap["images"]}')
        face_f = fdict.get('external_face_ref_allowed')
        if isinstance(face_f, dict) and mf_mod.effective_status(face_f, ttl, today=today) == 'verified' and face_f.get('value') is False:
            if any(isinstance(r, dict) and 'face' in (r.get('imports') or []) and r.get('platform_native') is not True for r in refs):
                warnings.append('external_face_ref_allowed=false: external face reference may be rejected')
        combat_f = fdict.get('combat_weapon_policy')
        if isinstance(combat_f, dict) and mf_mod.effective_status(combat_f, ttl, today=today) == 'verified' and combat_f.get('value') == 'strict':
            if re.search(r'\b(?:arrow|bow|sword|gun|knife|stab|shoot|punch|kick|strike|blood|kill)\b', b5_text, re.I):
                warnings.append('combat_weapon_policy=strict: combat/weapon cues may trigger provider safety refusal')

        ap = side.get('audio_path')
        if ap in ('native', 'separate', 'hybrid'):
            a_ok, a_reasons = mf_mod.audio_gate(
                facts,
                ap,
                dialogue_language=side.get('dialogue_language'),
                require_voice_ref=bool(side.get('require_voice_ref', False)),
                today=today,
            )
            if not a_ok:
                blockers.extend(f'audio_gate: {r}' for r in a_reasons)

    return {'ok': not blockers, 'blockers': blockers, 'warnings': warnings}


def _structure_veo_audio(b6_text: str) -> str:
    if not b6_text.strip():
        return ''
    parts: list[str] = []
    for seg in re.split(r'(?<=[.!?])\s+', b6_text.strip()):
        s = seg.strip()
        if not s:
            continue
        if re.search(r'\bsays?\s*:', s, re.I) or '"' in s:
            parts.append(s if re.search(r'\bsays?\s*:', s, re.I) else f'Dialogue: {s}')
        elif re.search(r'\b(?:rain|wind|room|ambien|street|workshop)\b', s, re.I):
            parts.append(f'Ambient: {s}' if not s.lower().startswith('ambient:') else s)
        else:
            parts.append(f'SFX: {s}' if not s.lower().startswith('sfx:') else s)
    return ' | '.join(parts)


def _parse_resolution_short_edge(label: str) -> int | None:
    m = re.search(r'(\d{3,4})\s*p\b', str(label).strip().lower())
    if m:
        return int(m.group(1))
    m_wh = re.search(r'(\d{3,4})\s*[x×]\s*(\d{3,4})', str(label).strip().lower())
    if m_wh:
        return min(int(m_wh.group(1)), int(m_wh.group(2)))
    return None


def resolve_production_quality(
    side: dict[str, Any],
    model_profile: dict[str, Any],
    model_facts: dict[str, Any] | None,
    today: datetime.date,
) -> tuple[dict[str, Any], list[str]]:
    """Enforce production draft-first / 480p-second policy; postproduction owns 1080p upscale.

    Precedence:
      1. Explicit override when `resolution_override_reason` is non-empty alongside `resolution`/`quality_tier`.
      2. Draft mode whenever supported by verified `model_facts.facts.draft_mode`, `side.draft_mode_supported`,
         or `model_profile.supports_draft_mode`.
      3. `480p` resolution whenever supported (or when the model does not restrict resolutions above 480p).
      4. Lowest supported resolution fallback with explicit reason when neither draft nor 480p is supported.
    """
    warnings: list[str] = []
    fdict = (model_facts or {}).get('facts') or {}
    ttl = int((model_facts or {}).get('ttl_days') or 30)

    def _verified_fact(key: str) -> Any:
        entry = fdict.get(key)
        if isinstance(entry, dict) and mf_mod.effective_status(entry, ttl, today=today) == 'verified':
            return entry.get('value')
        return None

    verified_draft = _verified_fact('draft_mode')
    if isinstance(verified_draft, bool):
        supports_draft = verified_draft
    elif isinstance(side.get('draft_mode_supported'), bool):
        supports_draft = bool(side['draft_mode_supported'])
    else:
        supports_draft = bool(model_profile.get('supports_draft_mode', False))

    verified_res = _verified_fact('resolutions')
    raw_res: list[str] = []
    if isinstance(verified_res, list) and verified_res:
        raw_res = [str(r).strip().lower() for r in verified_res if str(r).strip()]
    elif isinstance(model_profile.get('supported_resolutions'), list) and model_profile['supported_resolutions']:
        raw_res = [str(r).strip().lower() for r in model_profile['supported_resolutions'] if str(r).strip()]

    sorted_res = sorted(
        raw_res,
        key=lambda r: (_parse_resolution_short_edge(r) or 99999, r),
    )
    supports_480p = (not sorted_res) or any((_parse_resolution_short_edge(r) or 99999) <= 480 for r in sorted_res)
    lowest_res = sorted_res[0] if sorted_res else '480p'

    override_reason = str(side.get('resolution_override_reason') or '').strip()
    _exceptions = ("face_closeup", "onscreen_text", "hero", "product_detail", "none")
    _raw_exception = str(side.get('resolution_exception') or '').strip().lower()
    resolution_exception = _raw_exception if _raw_exception in _exceptions else None
    requested_res = str(side.get('resolution') or '').strip().lower()
    requested_edge = _parse_resolution_short_edge(requested_res) if requested_res else None

    params: dict[str, Any] = {}
    if override_reason and requested_res:
        params['resolution'] = requested_res
        params['quality_tier'] = str(side.get('quality_tier') or requested_res)
        params['production_resolution_policy'] = 'explicit_override'
        params['resolution_override_reason'] = override_reason
        params['resolution_exception'] = resolution_exception or 'none'
        if not resolution_exception or resolution_exception == 'none':
            warnings.append(
                "resolution override without a resolution_exception reference "
                "(face_closeup|onscreen_text|hero|product_detail|none); "
                "record which exception-table row justifies native resolution"
            )
        params['post_upscale_target'] = '1080p' if (requested_edge is None or requested_edge < 1080) else 'none_already_1080p'
        return params, warnings

    if supports_draft:
        params['quality_tier'] = 'draft'
        params['draft'] = True
        params['resolution'] = '480p' if supports_480p else lowest_res
        params['production_resolution_policy'] = 'draft_preferred'
        params['post_upscale_target'] = '1080p'
    elif supports_480p:
        params['quality_tier'] = '480p'
        params['resolution'] = '480p'
        params['production_resolution_policy'] = '480p_default'
        params['post_upscale_target'] = '1080p'
    else:
        params['quality_tier'] = 'lowest_supported'
        params['resolution'] = lowest_res
        params['production_resolution_policy'] = 'fallback_lowest_supported'
        params['production_resolution_fallback_reason'] = (
            f"draft mode and 480p unsupported by model; selected lowest supported resolution ({lowest_res})"
        )
        low_edge = _parse_resolution_short_edge(lowest_res)
        params['post_upscale_target'] = '1080p' if (low_edge is None or low_edge < 1080) else 'none_already_1080p'

    if requested_res and requested_edge is not None and requested_edge > 480:
        if params['resolution'] != requested_res or params.get('draft'):
            warnings.append(
                f"production resolution policy clamped requested '{requested_res}' to "
                f"{params['quality_tier']}/{params['resolution']} (postproduction upscales to 1080p); "
                "set resolution_override_reason to override"
            )
    return params, warnings


def compile_for_model(
    vpr_text: str,
    side: dict[str, Any],
    *,
    model_profile: dict[str, Any],
    refplan: dict[str, Any] | None = None,
    model_facts: dict[str, Any] | None = None,
    target_model: str | None = None,
    today: datetime.date | None = None,
    genre_context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compile model-neutral VPR IR into a mode-aware provider/model-specific prompt and payload (DES-47)."""
    now = today or datetime.date.today()
    markers = side.get('block_markers') or {f'B{i}': f'[B{i}]' for i in range(1, 9)}
    blocks = split_blocks(vpr_text, markers)
    dialect = str(model_profile.get('dialect') or side.get('provider_dialect') or 'generic')
    mode = str(side.get('generation_mode') or (refplan or {}).get('mode') or 't2v').lower()
    resolved_model = target_model or (model_profile.get('models') or [model_profile.get('id')])[0]

    prep = rs.prepare(blocks, side, refplan, dialect)
    entries = prep['entries']
    if model_profile.get('supports_multishot_timeline') is False and len(entries) > 1:
        entries = entries[:1]
    b3_raw = _clean_text(prep['b3'])
    b4_raw = _clean_text(blocks.get('B4', ''))

    # Runway I2V rule: never re-describe static subject/setting present in the input frame
    if dialect == 'runway' and mode in ('i2v', 'flf2v'):
        b3_raw = ''
        b4_raw = ''

    # Inline entity reference binding for Seedance / Kling / Flow
    b3_raw = bind_inline_references(b3_raw, side, refplan, dialect=dialect)

    slot_lines = render_slot_mappings(side, refplan, dialect=dialect)
    b6_raw = _clean_text(blocks.get('B6', ''))
    if dialect == 'flow_r2v' and b6_raw:
        b6_raw = _structure_veo_audio(b6_raw)

    neg_mode = str(model_profile.get('negative_prompt_mode') or 'inline_block')
    b7_raw = _clean_text(blocks.get('B7', ''))
    negative_prompt = ''
    negative_rewrite_notes: list[str] = []
    if neg_mode == 'separate_field':
        negative_prompt, b7_raw = b7_raw, ''
    elif neg_mode == 'positive_rewrite':
        negative_rewrite_notes, b7_raw = _rewrite_negative_to_positive(b7_raw), ''

    ordered_keys = list(model_profile.get('block_order') or [
        'b1_shot', 'b2_intent', 'b3_subject', 'b4_setting', 'references', 'b5_action', 'b6_audio', 'b8_continuity', 'b7_negative'
    ])
    # Fit target: the limit from the model's researched spec (model facts), else the profile.
    prompt_limit = resolve_prompt_limit(model_profile, model_facts, now, target_model=resolved_model)
    budget = prompt_limit['budget']
    max_beats = int(model_profile.get('max_beats') or 8)
    b2_full = _clean_text(rs.strip_reference_sentences(blocks.get('B2', '')))
    if genre_context and isinstance(genre_context.get('prompt_style_lock'), str) and genre_context['prompt_style_lock'].strip():
        b2_full = (b2_full + ' ' + genre_context['prompt_style_lock'].strip()).strip()
    direction_text = _direction_clauses(side)
    if direction_text:
        b2_full = (b2_full + ' ' + direction_text).strip()
    silence_text = _silence_clause(side)
    if silence_text:
        b2_full = (b2_full + ' ' + silence_text).strip()
    curve_text = _curve_clause(side)
    if curve_text:
        b2_full = (b2_full + ' ' + curve_text).strip()
    hand_text = _hand_clause(side)
    if hand_text:
        b2_full = (b2_full + ' ' + hand_text).strip()

    labels = side.get('labels') or {}

    def assemble(level: int, fit_chars: int | None = None,
                 caps: dict[str, int] | None = None) -> tuple[str, str, dict[str, str]]:
        timeline = rs.render_timeline(entries, level, max_beats, fit_chars) if entries else []
        b5_text = '\n'.join(timeline) if timeline else _clean_text(blocks.get('B5', ''))
        b5_text = bind_inline_references(b5_text, side, refplan, dialect=dialect)
        b1 = _clean_text(blocks.get('B1', ''))
        b3, b4, b6, b8 = b3_raw, b4_raw, b6_raw, _clean_text(blocks.get('B8', ''))
        if rs.has(level, 'cast_essentials'):
            b3 = rs.cast_essentials(b3, labels)
        if rs.has(level, 'trim_scene'):
            b1 = rs.trim_scene(b1, rs.SCENE_RULE)
            b4 = rs.trim_scene(b4, rs.SCENE_RULE)
            b6 = rs.trim_scene(b6, rs.SOUND_RULE)
        section_map: dict[str, str] = {
            'b1_shot': b1,
            'b2_intent': '' if rs.has(level, 'drop_intent') else b2_full,
            'b3_subject': b3,
            'b4_setting': b4,
            'references': '\n'.join(
                rs.plain_slot_lines(side, refplan, dialect, compact=rs.has(level, 'compact_refs'))
                if dialect in rs.PLAIN_DIALECTS else slot_lines),
            'b5_action': b5_text,
            'b6_audio': b6,
            'b8_continuity': b8,
            'b7_negative': b7_raw,
        }
        for key, cap in (caps or {}).items():
            section_map[key] = rs.fit_text(section_map[key], cap,
                                           rs.cast_note(labels) if key == 'b3_subject' else rs.hard_rule)
        sections = [section_map[k] for k in ordered_keys if section_map.get(k)]
        if negative_rewrite_notes:
            sections.append('Quality & style: ' + '; '.join(negative_rewrite_notes) + '.')
        return '\n\n'.join(sections).strip() + '\n', b5_text, section_map

    level = 0
    compiled_prompt, b5_raw, smap = assemble(0)
    while budget and len(compiled_prompt) > budget and level < len(rs.STEPS):
        level += 1
        compiled_prompt, b5_raw, smap = assemble(level)
        if rs.STEPS[level - 1] == 'fit_sections' and len(compiled_prompt) > budget:
            # Final fit: references and exclusions stay whole, the timeline keeps at least
            # TIMELINE_SHARE of the budget (never less than its dialogue), and the descriptive
            # sections share what is left in proportion to their length.
            whole = ('references', 'b7_negative', 'b1_shot', 'b8_continuity')
            shrink = [k for k in ordered_keys if k not in whole and k != 'b5_action' and smap.get(k)]
            seps = 2 * len([k for k in ordered_keys if smap.get(k)]) + 2
            beats = len(rs.render_timeline(entries, level, max_beats)) if entries else 1
            floor = rs.speech_floor(entries, beats)
            fixed = sum(len(smap[k]) for k in whole if smap.get(k)) + len(' '.join(negative_rewrite_notes))
            timeline_min = max(int(budget * rs.TIMELINE_SHARE), floor)
            pool = max(0, budget - fixed - seps - timeline_min)
            total = sum(len(smap[k]) for k in shrink) or 1
            caps = {k: int(len(smap[k]) * min(1.0, pool / total)) for k in shrink}
            compiled_prompt, b5_raw, smap = assemble(level, caps=caps)
            others = len(compiled_prompt) - len(smap['b5_action'])
            # descriptive sections are held to the working budget; the timeline (staging, story
            # beats, dialogue) may use the room up to the model's hard limit
            compiled_prompt, b5_raw, smap = assemble(level, fit_chars=max(floor, prompt_limit['chars'] - others),
                                                     caps=caps)
    restructure = {
        'level': level, 'steps': list(rs.STEPS[:level]), 'budget_chars': budget,
        'cast_dropped': prep['cast_dropped'], 'unvoiced_lines': prep['unvoiced_lines'],
        'voice_bound': prep['voice_bound'], 'limit': prompt_limit,
    }

    provider_params: dict[str, Any] = {
        'generation_mode': mode,
    }
    if isinstance(side.get('duration_s'), (int, float)):
        provider_params['duration_s'] = side['duration_s']
    if isinstance(side.get('aspect'), str):
        provider_params['aspect'] = side['aspect']
        provider_params['aspect_ratio'] = side['aspect']
    quality_params, quality_warnings = resolve_production_quality(side, model_profile, model_facts, now)
    provider_params.update(quality_params)
    if isinstance(side.get('seed'), int):
        provider_params['seed'] = side['seed']
    if side.get('start_frame'):
        provider_params['start_frame'] = side['start_frame']
    if side.get('end_frame'):
        provider_params['end_frame'] = side['end_frame']

    # Dialect-specific API payload parameters
    if dialect == 'flow_r2v':
        provider_params['generate_audio'] = side.get('audio_path') == 'native'
    elif dialect == 'kling':
        provider_params['cfg_scale'] = float(side.get('cfg_scale', 0.5))
        provider_params['mode'] = str(side.get('kling_mode') or 'std')
        if side.get('camera_control') is not None:
            provider_params['camera_control'] = side['camera_control']
        elif _clean_text(blocks.get('B1', '')):
            provider_params['camera_control'] = {'type': 'custom', 'cue': _clean_text(blocks.get('B1', ''))}
        if mode == 'flf2v' and side.get('end_frame'):
            provider_params['image_tail'] = side['end_frame']
    elif dialect == 'sora':
        provider_params['seconds'] = int(round(float(side.get('duration_s') or 8)))
        asp = str(side.get('aspect') or '16:9')
        res_edge = _parse_resolution_short_edge(str(provider_params.get('resolution') or '720p')) or 720
        if res_edge <= 480:
            provider_params['size'] = '480x854' if asp == '9:16' else '854x480'
        elif res_edge >= 1080:
            provider_params['size'] = '1080x1920' if asp == '9:16' else '1920x1080'
        else:
            provider_params['size'] = '720x1280' if asp == '9:16' else '1280x720'
        if side.get('start_frame'):
            provider_params['input_reference'] = side['start_frame']
    elif dialect == 'luma':
        keyframes: dict[str, Any] = {}
        if side.get('start_frame'):
            keyframes['frame0'] = {'type': 'image', 'url': side['start_frame']}
        if side.get('end_frame') and mode == 'flf2v':
            keyframes['frame1'] = {'type': 'image', 'url': side['end_frame']}
        provider_params['keyframes'] = keyframes
    elif dialect == 'wan':
        provider_params['cfg_scale'] = float(side.get('cfg_scale', 5.0))
        provider_params['num_inference_steps'] = int(side.get('num_inference_steps', 30))
        # off by default: the provider's prompt rewriter can paraphrase quoted lines and drop the
        # Audio N voice bindings the restructuring step wrote
        provider_params['prompt_extend'] = bool(side.get('prompt_extend', False))
        provider_params['flow_shift'] = float(side.get('flow_shift', 5.0))

    if model_profile.get('strip_container_params_from_prose'):
        total_d = float(side['duration_s']) if isinstance(side.get('duration_s'), (int, float)) else None
        compiled_prompt, stripped_params = _strip_container_params(compiled_prompt, total_dur=total_d)
        provider_params.update(stripped_params)
        compiled_prompt = compiled_prompt.strip() + '\n'

    extra_warnings: list[str] = list(quality_warnings)
    if model_profile.get('inline_camera_tags'):
        single_mv = bool(model_profile.get('single_camera_move_per_shot', True))
        compiled_prompt, cam_warns = _inject_inline_camera_tags(compiled_prompt.strip(), single_move=single_mv)
        compiled_prompt = compiled_prompt.strip() + '\n'
        extra_warnings.extend(cam_warns)

    compat = _compatibility_check(
        side, model_profile, model_facts, len(compiled_prompt), now,
        mode=mode, refplan=refplan, b5_text=b5_raw, prompt_limit=prompt_limit,
    )
    compat['warnings'].extend(extra_warnings)
    if budget and len(compiled_prompt) > budget:
        compat['warnings'].append(f'compiled_prompt length {len(compiled_prompt)} > working budget {budget} after restructuring')
    freshness = _doc_freshness(model_profile, model_facts, now)

    profile_sha = hashlib.sha256(
        json.dumps(model_profile, sort_keys=True, ensure_ascii=False).encode('utf-8')
    ).hexdigest()

    return {
        'target_model': resolved_model,
        'provider': model_profile.get('provider'),
        'profile_id': model_profile.get('id'),
        'dialect': dialect,
        'generation_mode': mode,
        'formula': model_profile.get('formula'),
        'compiled_prompt': compiled_prompt,
        'negative_prompt': negative_prompt,
        'negative_rewrite_notes': negative_rewrite_notes,
        'provider_params': provider_params,
        'compatibility': compat,
        'doc_freshness': freshness,
        'profile_sha256': profile_sha,
        'restructure': restructure,
    }
