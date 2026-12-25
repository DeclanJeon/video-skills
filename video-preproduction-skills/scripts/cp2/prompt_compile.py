"""Deterministic prompt compilation for provider submission (DES-43-MULTISHOT).

Separates audit-grade 8-block VPR documents (`VPR-nn.md`) from concise
model-ready prompts (`<VPR-nn>.compiled.txt`) when `prompt_profile == 'multishot_compact'`.
`full_8block` (the default) passes `VPR-nn.md` through verbatim for 100% backward compatibility.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import math
import re
from pathlib import Path
from typing import Any

import yaml

from cp2 import cinematic_acting as ca_mod
from cp2 import model_facts as mf_mod
from cp2 import model_fit as mfit_mod
from cp2.paradigm_router import aspects_match, default_style_for_mode, normalize_paradigm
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


def _des98_clause(side: dict[str, Any], is_ko: bool) -> str:
    """DES-98: optional emotion_coord (5x5), palette_id (3-part palette), and gobo_id clauses. Empty when absent."""
    import os
    if os.environ.get('CP2_DIRECTION', 'warning').strip().lower() == 'off':
        return ''
    emo_raw = side.get('emotion_coord')
    pal_raw = str(side.get('palette_id') or '').strip()
    gobo_raw = str(side.get('gobo_id') or '').strip()
    if not emo_raw and not pal_raw and not gobo_raw:
        return ''
    import sys as _sys
    scripts_dir = str(Path(__file__).resolve().parents[1])
    if scripts_dir not in _sys.path:
        _sys.path.insert(0, scripts_dir)
    import des98_controls as dc

    parts: list[str] = []
    if emo_raw:
        try:
            anchor = None
            if isinstance(emo_raw, dict) and emo_raw.get('distance') is not None and emo_raw.get('arousal') is not None:
                anchor = dc.lookup_emotion_coord(distance=int(emo_raw['distance']), arousal=int(emo_raw['arousal']))['anchor']
            elif isinstance(emo_raw, str):
                m = re.fullmatch(r'\s*([1-5])\s*[,xX:/]\s*([1-5])\s*', emo_raw)
                if m:
                    anchor = dc.lookup_emotion_coord(distance=int(m.group(1)), arousal=int(m.group(2)))['anchor']
                else:
                    data = dc.lookup_emotion_coord()
                    by_id = {a['id'].upper(): a for a in data.get('anchors') or []}
                    anchor = by_id.get(emo_raw.strip().upper()) or dc.lookup_emotion_coord(cue=emo_raw).get('anchor')
            if isinstance(anchor, dict):
                d = anchor['coord']['distance']
                a = anchor['coord']['arousal']
                micro = anchor.get('micro_acting', '')
                res = anchor.get('residual_carry', '')
                if is_ko:
                    seg = f'감정 좌표(거리 {d}/흥분 {a}): {micro}'
                    if res:
                        seg += f' (잔존: {res})'
                else:
                    seg = f'Emotion coordinate (distance={d}, arousal={a}): {micro}'
                    if res:
                        seg += f' (residual carry: {res})'
                parts.append(seg)
        except (KeyError, ValueError, OSError):
            pass

    if pal_raw:
        try:
            pal = dc.lookup_palette(pal_raw)
            if is_ko:
                parts.append(
                    f"팔레트({pal['label_ko']}, {pal['color_temp_k']}, 블랙 플로어 {pal['black_floor_behavior']}): "
                    f"{pal['practical_light_state']}; 의상 변화: {pal['wardrobe_shift_note']}"
                )
            else:
                parts.append(
                    f"Color palette ({pal_raw}, {pal['color_temp_k']}, black floor: {pal['black_floor_behavior']}): "
                    f"{pal['practical_light_state']}; wardrobe shift: {pal['wardrobe_shift_note']}"
                )
        except (KeyError, ValueError, OSError):
            pass

    if gobo_raw:
        try:
            gobos = dc.lookup_lighting_spec('gobo_patterns').get('gobo_patterns') or []
            hit = next((g for g in gobos if str(g.get('id', '')).upper() == gobo_raw.upper()), None)
            if hit:
                if is_ko:
                    parts.append(f"고보 패턴({hit['label_ko']}): {hit['prompt_en']}")
                else:
                    parts.append(f"Gobo lighting: {hit['prompt_en']}")
        except (KeyError, ValueError, OSError):
            pass

    return ' '.join(p.strip() for p in parts if p and p.strip())


def _frame_refinement_clause(side: dict[str, Any], is_ko: bool = True) -> str:
    """DES-100: format locked-frame refinement guidance without mutating immutable dialogue/cast."""
    raw = side.get('frame_refinement_note')
    if not raw:
        return ''
    parts: list[str] = []
    if isinstance(raw, str):
        val = _clean_text(raw)
        if val:
            parts.append(val)
    elif isinstance(raw, list):
        for item in raw:
            val = _clean_text(str(item or ''))
            if val:
                parts.append(val)
    elif isinstance(raw, dict):
        for key in ('camera', 'blocking', 'lighting', 'motion_bridge', 'note'):
            val = _clean_text(str(raw.get(key) or ''))
            if val:
                parts.append(f'{key}: {val}')
        for key, raw_v in raw.items():
            if key not in ('camera', 'blocking', 'lighting', 'motion_bridge', 'note'):
                val = _clean_text(str(raw_v or ''))
                if val:
                    parts.append(f'{key}: {val}')
    if not parts:
        return ''
    prefix = '프레임 보완: ' if is_ko else 'Frame refinement: '
    return prefix + '; '.join(parts) + '.'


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
            if re.match(r'^Beat\s+\d+\b', line, re.I):
                continue
            line = re.sub(r'^(?:Action|Axis|Light)\s*:\s*', '', line, flags=re.I)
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
            if not line or re.match(r'^Beat\s+\d+\b', line, re.I):
                continue
            cleaned_lines.append(re.sub(r'^(?:Action|Axis|Light)\s*:\s*', '', line, flags=re.I))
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
    frame_ref_text = _frame_refinement_clause(side, is_ko=not str(side.get('prompt_language') or 'ko').lower().startswith('en'))
    if frame_ref_text:
        header = (header + ' ' + frame_ref_text).strip()
    _cp_is_ko = not str(side.get('prompt_language') or 'ko').lower().startswith('en')
    _cp_acting = ca_mod.compile_acting_blocks(
        side,
        is_ko=_cp_is_ko,
        dialect=str(side.get('provider_dialect') or 'generic'),
    )
    if _cp_acting['b2_clause']:
        header = (header + ' ' + _cp_acting['b2_clause']).strip()
    if header:
        parts.append(header)

    if side.get('provider_dialect'):
        slot_lines = render_slot_mappings(side, refplan)
        if slot_lines:
            parts.append('\n'.join(slot_lines))

    shot_lines = _format_shots(blocks.get('B5', ''), side)
    if _cp_acting['b5_clause']:
        shot_lines.append(_cp_acting['b5_clause'])
    if shot_lines:
        parts.append('\n'.join(shot_lines))

    tail_bits = [_clean_text(blocks.get('B6', '')), _clean_text(blocks.get('B8', '')), _clean_text(blocks.get('B7', ''))]
    if _cp_acting['b6_clause']:
        tail_bits.insert(1, _cp_acting['b6_clause'])
    if _cp_acting['b7_negatives']:
        tail_bits.append(', '.join(_cp_acting['b7_negatives']))
    tail = ' '.join(b for b in tail_bits if b)
    if tail:
        parts.append(tail)

    return '\n\n'.join(parts).strip() + '\n'


_CONTAINER_ASPECT_RE = re.compile(r'(?:,\s*)?\b(?:16:9|9:16|1:1|4:5|21:9|4k|1080p|720p|480p)\b', re.I)
# Match standalone duration specs like ", 10s" or "duration: 10s", never decades (1980s), shot ranges (0-5s), or "on 2s"/"on 3s"
_CONTAINER_DUR_RE = re.compile(r'(?<![0-9\(-])(?<!\bon\s)(?:,\s*|\bduration\s*:\s*)?\b([1-9]\d?(?:\.\d+)?)\s*(?:s|sec|secs|seconds|초)\b(?!\s*\))', re.I)
_CAMERA_MOVE_PATTERNS: tuple[tuple[str, str], ...] = (
    (r'\bzoom(?:ing)?\s+in\b', 'Zoom in'),
    (r'\bzoom(?:ing)?\s+out\b', 'Zoom out'),
    (r'\bpush(?:ing)?\s+in\b|\bdolly\s+in\b', 'Push in'),
    (r'\bpull(?:ing)?\s+(?:out|back)\b|\bdolly\s+out\b', 'Pull out'),
    (r'\bpan(?:ning)?\s+right\b', 'Pan right'),
    (r'\bpan(?:ning)?\s+left\b', 'Pan left'),
    (r'(?<!frying\s)(?<!cast-iron\s)(?<!iron\s)(?<!metal\s)\bpan(?:ning)?\b(?!\s+(?:left|right)\b)', 'Pan'),
    (r'\btilt(?:ing)?\s+up\b', 'Tilt up'),
    (r'\btilt(?:ing)?\s+down\b', 'Tilt down'),
    (r'\bpedestal\s+up\b|\bcrane\s+up\b', 'Pedestal up'),
    (r'\bpedestal\s+down\b|\bcrane\s+down\b', 'Pedestal down'),
    (r'\btruck\s+left\b', 'Truck left'),
    (r'\btruck\s+right\b', 'Truck right'),
    (r'\borbit(?:al|ing)?\b|\barc\s+shot\b|\b360(?:-degree)?\s*(?:orbit|shot|pan)?\b', 'Orbit'),
    (r'\btracking\b|\bfollow\s+shot\b', 'Tracking shot'),
    (r'\bhandheld\b|\bcamera\s+shake\b', 'Shake'),
    (r'\bstatic\s+shot\b|\blocked[\s-]off\b', 'Static shot'),
)
_CJK_TOKEN_RE = re.compile(r'[\uac00-\ud7a3\u3040-\u30ff\u4e00-\u9fff]')
_LANG_NAMES_EN = {
    'ko': 'Korean', 'en': 'English', 'ja': 'Japanese', 'zh': 'Chinese',
    'es': 'Spanish', 'fr': 'French', 'de': 'German',
}
_LANG_NAMES_KO = {
    'ko': '한국어', 'en': '영어', 'ja': '일본어', 'zh': '중국어',
    'es': '스페인어', 'fr': '프랑스어', 'de': '독일어',
}
_BUZZWORD_RE = re.compile(r'(?:,\s*)?\b(?:ultra[-\s]?|hyper[-\s]?)?photorealistic\b|(?:,\s*)?\bhyper[-\s]?realistic\b|(?:,\s*)?\b(?:8k|4k)\b', re.I)
_PROHIBITION_SENT_RE = re.compile(r'\b(?:no|never|not|without|avoid|exclude|forbidden)\b|금지|없음|없다|생성하지\s*않|제외|배제', re.I)
_BGM_CLAUSE_RE = re.compile(r'\b(?:bgm|ost|soundtrack|background\s+music|background\s+score|musical\s+score|orchestral\s+score)\b|배경\s*음악|영화\s*음악', re.I)


def _is_cjk_heavy(text: str) -> bool:
    stripped = re.sub(r'\s+', '', text or '')
    if not stripped:
        return False
    return (len(_CJK_TOKEN_RE.findall(stripped)) / len(stripped)) >= 0.15


def _sonic_clauses(side: dict[str, Any]) -> tuple[list[str], list[str]]:
    """DES-68: read consumable sonic dramaturgy candidate clauses attached by direction_compile.py."""
    import os
    if os.environ.get('CP2_SONIC_DRAMATURGY', 'warning').strip().lower() == 'off':
        return [], []
    raw = side.get('sonic_audio_clauses')
    if not isinstance(raw, list):
        return [], []
    clauses: list[str] = []
    negatives: list[str] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        clause = str(item.get('clause') or '').strip()
        if clause and not (_BGM_CLAUSE_RE.search(clause) and not _PROHIBITION_SENT_RE.search(clause)):
            clauses.append(clause)
        for neg in item.get('negative_constraints') or []:
            if isinstance(neg, str) and neg.strip():
                negatives.append(neg.strip())
    return list(dict.fromkeys(clauses)), list(dict.fromkeys(negatives))


def _strip_buzzwords(text: str) -> str:
    out_lines: list[str] = []
    for line in text.splitlines():
        s = _BUZZWORD_RE.sub('', line)
        s = re.sub(r'[ \t]{2,}', ' ', s)
        s = re.sub(r'\s+([,.;])', r'\1', s)
        s = re.sub(r'(?:,\s*)+([.;]|$)', r'\1', s).strip()
        out_lines.append(s)
    return '\n'.join(out_lines).strip()


def _cap_negative_prompt(text: str, max_chars: int) -> str:
    if not text or len(text) <= max_chars:
        return text
    clauses = [c.strip() for c in re.split(r'[;,]', text.strip()) if c.strip()]
    if not clauses:
        return text[:max_chars].rstrip()
    kept: list[str] = []
    for c in clauses:
        cand = ', '.join(kept + [c])
        if len(cand) > max_chars:
            break
        kept.append(c)
    return ', '.join(kept) if kept else text[:max_chars].rstrip()


def _seedance_format_dialogue(text: str, side: dict[str, Any]) -> str:
    """Convert quoted dialogue into Seedance 2.6 `{dialogue}` syntax with explicit language + speaker."""
    if not text:
        return text
    lang_code = str(side.get('dialogue_language') or '').strip().lower().split('-', 1)[0]
    prompt_lang = str(side.get('prompt_language') or '').strip().lower()
    use_ko = prompt_lang.startswith('ko') or (not prompt_lang and _is_cjk_heavy(text))
    lang_name = (_LANG_NAMES_KO if use_ko else _LANG_NAMES_EN).get(lang_code, '')
    non_zh = bool(lang_code and lang_code != 'zh' and lang_name)
    quote_re = re.compile(r'(["“「])([^"”」\n]+)(["”」])')
    out_lines: list[str] = []
    for line in text.splitlines():
        m = quote_re.search(line)
        if not m:
            out_lines.append(line)
            continue
        head = line[:m.start()].rstrip()
        inner = m.group(2).strip()
        tail = line[m.end():]
        # Skip non-dialogue prose quotes (e.g., sign text without speech verb or colon)
        if not (head.endswith(':') or re.search(r'(?:말한다|외친다|속삭인다|묻는다|답한다|says?|speaks?|whispers?|shouts?)\s*$', head, re.I)):
            out_lines.append(line)
            continue
        # Match speech verb language to the line's own speaker head (avoid "Man speaks 영어로 말한다")
        has_cjk_head = _is_cjk_heavy(head)
        has_en_head = bool(re.search(r'[A-Za-z]', head))
        line_use_ko = True if has_cjk_head else (False if has_en_head else use_ko)
        line_lang_name = (_LANG_NAMES_KO if line_use_ko else _LANG_NAMES_EN).get(lang_code, '')
        line_non_zh = bool(lang_code and lang_code != 'zh' and line_lang_name)
        if line_non_zh:
            already_named = (
                line_lang_name.lower() in head.lower()
                or (_LANG_NAMES_KO.get(lang_code, '') and _LANG_NAMES_KO[lang_code] in head)
                or (_LANG_NAMES_EN.get(lang_code, '') and _LANG_NAMES_EN[lang_code].lower() in head.lower())
            )
            if not already_named:
                if line_use_ko:
                    base_head = head[:-1].rstrip() if head.endswith(':') else head
                    tone_m = re.search(r'(속삭인다|외친다|묻는다|답한다)', base_head)
                    tone_note = {
                        '속삭인다': '속삭이듯 ',
                        '외친다': '외치듯 ',
                        '묻는다': '묻듯 ',
                        '답한다': '답하듯 ',
                    }.get(tone_m.group(1), '') if tone_m else ''
                    base_head = re.sub(r'(?:이|가)?\s*(?:말한다|외친다|속삭인다|묻는다|답한다)(?=\s*,\s*in\s+the\s+voice\s+of\b|\s*$)', '', base_head).strip()
                    head = f'{base_head} — {tone_note}{line_lang_name}로 말한다' if ',' in base_head else f'{base_head} {tone_note}{line_lang_name}로 말한다'
                else:
                    base_head = head[:-1].rstrip() if head.endswith(':') else head
                    tone_m = re.search(r'\b(whispers?|shouts?)\s*$', base_head, flags=re.I)
                    tone_note = f' {tone_m.group(1).lower()}' if tone_m else ''
                    base_head = re.sub(r'\s*(?:says?|speaks?|whispers?|shouts?)\s*$', '', base_head, flags=re.I).strip()
                    verb = tone_note.strip() if tone_note else 'speaks'
                    head = f'{base_head} {verb} in {line_lang_name}:'
            elif head.endswith(':') and line_use_ko:
                head = head[:-1].rstrip()
        out_lines.append(f'{head} {{{inner}}}{tail}'.strip())
    return '\n'.join(out_lines)


def _seedance_format_shot_sfx(text: str) -> str:
    """Wrap per-shot `Sound:` clauses (standalone or inline) into Seedance 2.6 `<...>` angle brackets."""
    if not text:
        return text
    inline_re = re.compile(
        r'(?:Sound|효과음)\s*:\s*([^<\n]+?)(?='
        r'\s+(?:Rhythm|리듬|Props|Hands|Axis|Light|Emotion)\s*:'
        r'|\s+On-screen\s+characters\s+keep\s+their\s+mouths\s+closed'
        r'|\s+화면\s*안\s*인물은\s*입을\s*다물고'
        r'|\s+[^<\n:]{1,60}(?:,\s*in\s+the\s+voice\s+of\b|(?:말한다|외친다|속삭인다|speaks?|says?))'
        r'|$)',
        re.I,
    )

    def _repl(m: re.Match[str]) -> str:
        body = m.group(1).strip().rstrip('.!?')
        if not body:
            return m.group(0)
        if _PROHIBITION_SENT_RE.search(body) and not re.search(r'호흡|숨|발소리|바람|빗소리|타격|마찰|룸톤|스파크|전기음|breath|footstep|wind|rain|foley|sfx|ambien', body, re.I):
            return m.group(0)
        return f'<{body}>'

    return inline_re.sub(_repl, text)


def _seedance_format_sfx(b6_text: str) -> str:
    """Wrap non-prohibition ambient/SFX sentences inside Seedance 2.6 `<...>` angle brackets."""
    if not b6_text.strip():
        return b6_text
    parts: list[str] = []
    for seg in re.split(r'(?<=[.!?])\s+', b6_text.strip()):
        s = seg.strip()
        if not s:
            continue
        if s.startswith('<') and s.endswith('>'):
            parts.append(s)
        elif (
            _PROHIBITION_SENT_RE.search(s)
            or '{' in s
            or '"' in s
            or '“' in s
            or re.search(
                r'\b(?:dialogue|timbre|audio\s+\d|lip-sync|vocal|voice|off-screen|speaking|shouting|monotonous|emphasis|pacing|textures|breath\s+intakes|swallow(?:ing)?|sob(?:bing)?)\b'
                r'|대사|음색|립싱크|보컬|음성|화면\s*밖|입을\s*움직이지|강세|호흡|질감|감정\s*궤적|어절|소리\s*지르',
                s,
                re.I,
            )
        ):
            parts.append(s)
        else:
            parts.append(f'<{s.rstrip(".!?")}>')
    return ' '.join(parts)


def _ensure_tail_controls(b7_text: str, required: tuple[str, ...]) -> str:
    low = b7_text.lower()
    missing = [tok for tok in required if tok.lower() not in low]
    if not missing:
        return b7_text
    suffix = ', '.join(missing)
    head = b7_text.rstrip().rstrip(',')
    return f'{head}, {suffix}'.strip() if head else suffix


def _keyframe_cast_strip(b3: str, labels: dict[str, str], *, drop_unlabeled: bool = False) -> str:
    """Strip static physical appearance clauses from B3 when keyframes supply identity/look (FLF2V/Runway I2V)."""
    if not b3:
        return ''
    names = [lab for cid, lab in labels.items() if cid != 'NAR' and lab]
    head = (
        re.compile(rf'^({"|".join(re.escape(n) for n in sorted(names, key=len, reverse=True))}):\s*(.*)$', re.I | re.S)
        if names else None
    )
    out: list[str] = []
    for sent in rs._sentences(b3):
        if head is not None:
            m = head.match(sent)
            if m:
                clauses = [c.strip() for c in m.group(2).rstrip('.').split(',') if c.strip()]
                keep = [c for c in clauses if rs._WARDROBE.search(c)]
                if keep:
                    out.append(f'{m.group(1)}: {", ".join(keep)}.')
                continue
        if drop_unlabeled and not rs.SCENE_RULE.search(sent) and not rs.hard_rule(sent):
            continue
        out.append(sent)
    return ' '.join(out)


def _rewrite_negative_to_positive(b7_text: str, *, is_animation: bool = False) -> list[str]:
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
        notes.append('clean unobstructed animated frame' if is_animation else 'clean unobstructed photographic frame')
    if 'text' in lower or 'subtitle' in lower or 'caption' in lower or '자막' in lower:
        notes.append('pure visual frame free of burned-in typography')
    if 'morph' in lower or 'distort' in lower:
        notes.append('anatomically and geometrically consistent forms')
    if 'shake' in lower or '흔들' in lower:
        notes.append('stabilized cinema rig motion')
    if 'finger' in lower or 'hand' in lower:
        notes.append('natural five-finger hand anatomy')
    # DES-102 Q4: preserve acting, camera restraint, skin, tear, and silent-listener guards under positive_rewrite
    if any(k in lower for k in ('overacting', 'theatrical', '무대식', '과장')):
        notes.append('grounded naturalistic screen acting with restrained micro-expressions')
    if any(k in lower for k in ('screaming', 'shouting', '고함')):
        notes.append('dynamic vocal restraint with shifting volume and intimate breath pauses')
    if any(k in lower for k in ('orbit', 'crane', 'rapid camera', '환형', '급격한')):
        notes.append('quiet locked-off cinema framing with imperceptible handheld breath only')
    if any(k in lower for k in ('premature tears', 'decorative crying', 'sobbing', '조기 눈물', '울음')):
        notes.append('controlled emotional restraint holding tears until the true breaking beat')
    if any(k in lower for k in ('beauty', 'smoothing', 'retouch', '미용 보정')):
        notes.append('authentic unretouched natural skin texture, pores, and fatigue lines')
    if any(k in lower for k in ('teeth', 'lip sticking', 'lip-sync', 'gaze drift', '치아', '립싱크')):
        notes.append('natural teeth, clean syllable-accurate lip articulation, and steady eyeline')
    if any(k in lower for k in ('silent listener', 'lip movement', '무발화')):
        notes.append('on-screen listener keeps mouth closed and silent while reacting through eyes and breath')
    if any(k in lower for k in ('celebrity', 'real actor', '실존 배우')):
        notes.append('original grounded character likeness independent of real public figures')
    if not notes:
        notes.append('clean consistent animation rendering' if is_animation else 'clean natural photographic rendering')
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
                         today: datetime.date, *, target_model: str | None = None,
                         sample_text: str = '') -> dict[str, Any]:
    """The model's prompt length limit, from its researched spec first.

    1. model facts ``prompt_chars_max`` (verified, within TTL) for the project's model/host
    2. model facts ``prompt_tokens_max`` (verified) x profile ``chars_per_token`` (or ``cjk_chars_per_token``
       when ``sample_text`` is Hangul/CJK-heavy; defaults 4.0 EN / 1.6 CJK)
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
    if sample_text and _is_cjk_heavy(sample_text):
        en_cpt = float(model_profile.get('chars_per_token') or 4.0)
        cjk_cpt = float(model_profile.get('cjk_chars_per_token') or 1.6)
        stripped = re.sub(r'\s+', '', sample_text)
        cjk_frac = len(_CJK_TOKEN_RE.findall(stripped)) / max(1, len(stripped))
        if cjk_frac >= 0.45:
            cpt = cjk_cpt
        else:
            # Mixed EN/CJK prompt: blended effective chars/token from actual ratio
            cpt = round(1.0 / (cjk_frac / cjk_cpt + (1.0 - cjk_frac) / en_cpt), 3)
    else:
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
    target_model: str | None = None,
) -> dict[str, Any]:
    blockers: list[str] = []
    warnings: list[str] = []
    if model_profile.get('deprecated') is True:
        warnings.append(
            f"model {target_model or model_profile.get('id')} is deprecated "
            f"({model_profile.get('deprecated_reason', 'shut down')}); route to an active model"
        )
    limit = prompt_limit or resolve_prompt_limit(model_profile, facts, today, target_model=target_model)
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
    by_model_dur = model_profile.get('advisory_max_duration_s_by_model') or {}
    adv_max = by_model_dur.get(target_model) if (target_model and target_model in by_model_dur) else model_profile.get('advisory_max_duration_s')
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

    # Universal FLF2V & node_canvas compatibility checks (DES-47)
    if mode == 'flf2v':
        s_asp = side.get('start_frame_aspect')
        e_asp = side.get('end_frame_aspect')
        if s_asp and e_asp and not aspects_match(str(s_asp), str(e_asp)):
            blockers.append(f'flf2v aspect ratio mismatch: start_frame={s_asp} vs end_frame={e_asp}')
    target_host = str(side.get('target_host') or '').strip().lower()
    if target_host == 'dreamina_canvas':
        all_refs = list(side.get('references') or []) + list((refplan or {}).get('elements') or [])
        if mode == 'flf2v':
            if any(isinstance(r, dict) and str(r.get('role') or '') in ('element', 'element_ref') for r in all_refs):
                blockers.append('dreamina_canvas first_last_frame forbids Element nodes in frame slots')
        if mode == 't2v':
            if any(isinstance(r, dict) and r.get('delivery', 'reference') == 'reference' for r in all_refs):
                blockers.append('dreamina_canvas t2v forbids any media or text references')
        text_nodes = {str(x) for x in (side.get('text_context_nodes') or ()) if x}
        if text_nodes and any(f'{{{{node:{nid}}}}}' in b5_text for nid in text_nodes):
            blockers.append('dreamina_canvas forbids Text context nodes as inline {{node:...}} prompt placeholders')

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
            img_c = sum(
                1 for r in refs
                if isinstance(r, dict)
                and r.get('attach') not in ('prev_tail_video', 'prev_ref')
                and r.get('role') not in ('voice_sample', 'audio_ref', 'speech_video', 'music_rhythm_ref', 'bgm_ref', 'audio_ambience_ref')
            )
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
        elif re.search(r'\b(?:rain|wind|room|ambient|ambience|street|workshop)\b|빗소리|바람|룸톤|골목', s, re.I):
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
    *,
    target_model: str | None = None,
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

    by_model_res = model_profile.get('supported_resolutions_by_model') or {}
    prof_res = by_model_res.get(target_model) if (target_model and isinstance(by_model_res.get(target_model), list)) else model_profile.get('supported_resolutions')
    verified_res = _verified_fact('resolutions')
    raw_res: list[str] = []
    if isinstance(verified_res, list) and verified_res:
        raw_res = [str(r).strip().lower() for r in verified_res if str(r).strip()]
    elif isinstance(prof_res, list) and prof_res:
        raw_res = [str(r).strip().lower() for r in prof_res if str(r).strip()]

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


_FLF2V_ARCHETYPES_CACHE: dict[str, Any] | None = None
_DEFAULT_FLF2V_GUARDS = ('no black frames', 'no jump cuts', 'no unintended cuts', 'no morphing pop')
_FRAME_ANCHOR_TOKENS = {
    'seedance': ('@image1', '@image2'),
    'kling': ('<<<image_1>>>', '<<<image_2>>>'),
    'flow_r2v': ('[Image 1]', '[Image 2]'),
    'veo': ('[Image 1]', '[Image 2]'),
    'omni': ('[Image 1]', '[Image 2]'),
    'grok': ('@Image 1', '@Image 2'),
}


def _load_flf2v_archetypes() -> dict[str, Any]:
    global _FLF2V_ARCHETYPES_CACHE
    if _FLF2V_ARCHETYPES_CACHE is not None:
        return _FLF2V_ARCHETYPES_CACHE
    path = Path(__file__).resolve().parents[3] / 'references' / 'flf2v-transition-archetypes.yaml'
    if path.is_file():
        try:
            loaded = yaml.safe_load(path.read_text(encoding='utf-8'))
            if isinstance(loaded, dict) and isinstance(loaded.get('archetypes'), dict):
                _FLF2V_ARCHETYPES_CACHE = loaded
                return loaded
        except (OSError, yaml.YAMLError):
            pass
    _FLF2V_ARCHETYPES_CACHE = {'default_archetype': 'seamless_bridge', 'default_negative_guards': list(_DEFAULT_FLF2V_GUARDS), 'archetypes': {}}
    return _FLF2V_ARCHETYPES_CACHE


def _resolve_flf2v_archetype(side: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    catalog = _load_flf2v_archetypes()
    archetypes = catalog.get('archetypes') or {}
    raw = str(side.get('transition_archetype') or '').strip().lower().replace('-', '_')
    if raw and raw in archetypes:
        return raw, archetypes[raw]
    if raw:
        for name, cfg in archetypes.items():
            aliases = [str(a).strip().lower().replace('-', '_') for a in (cfg.get('aliases') or [])]
            if raw in aliases:
                return name, cfg
    default_key = str(catalog.get('default_archetype') or 'seamless_bridge')
    return default_key, archetypes.get(default_key) or {}


def _build_keyframe_bridge_block(
    side: dict[str, Any],
    paradigm_style: str,
    is_ko: bool,
    *,
    dialect: str = 'generic',
    compact: bool = False,
) -> str:
    """Build anchored, 3-phase timed Start->Mid-beat->End bridge prose for flf2v/keyframe_multi (DES-90/DES-91)."""
    dur = float(side.get('duration_s') or 0.0)
    start_state = _clean_text(side.get('start_state') or '')
    end_state = _clean_text(side.get('end_state') or '')
    mid_beats = [m for m in (side.get('mid_beats') or []) if isinstance(m, dict)]
    transitions = [t for t in (side.get('frame_transitions') or []) if isinstance(t, dict)]

    if paradigm_style == 'transition_bridge':
        arch_name, arch_cfg = _resolve_flf2v_archetype(side)
        tok_start, tok_end = _FRAME_ANCHOR_TOKENS.get(dialect, ('first frame', 'last frame'))
        if compact and not transitions and not mid_beats:
            eff_dur = dur if dur > 0 else 5.0
            t_a = round(eff_dur * 0.30, 1)
            t_b = round(eff_dur * 0.70, 1)
            t_c = round(eff_dur, 1)
            if side.get('prompt_language') == 'en' or not is_ko:
                s_part = f' ({start_state})' if start_state else ''
                e_part = f' ({end_state})' if end_state else ''
                return (
                    f'Transition smoothly from the first frame to the last frame via {arch_name.replace("_", " ")}: '
                    f'[0-{t_a:.1f}s] launch from {tok_start}{s_part}; '
                    f'[{t_a:.1f}-{t_b:.1f}s] continuous real-time motion locking identity and light; '
                    f'[{t_b:.1f}-{t_c:.1f}s] settle cleanly onto {tok_end}{e_part}.'
                )
            s_part = f' ({start_state})' if start_state else ''
            e_part = f' ({end_state})' if end_state else ''
            return (
                f'시작 프레임에서 끝 프레임으로 {arch_name} 전환: '
                f'[0-{t_a:.1f}s] {tok_start}{s_part} 출발, '
                f'[{t_a:.1f}-{t_b:.1f}s] 정체성·광원 고정 연속 이동, '
                f'[{t_b:.1f}-{t_c:.1f}s] {tok_end}{e_part} 안착.'
            )
        if side.get('prompt_language') == 'en' or not is_ko:
            head = (
                f'Transition smoothly from the first frame to the last frame ({tok_start} is the opening state; {tok_end} is the exact ending state)'
                f' via {arch_name.replace("_", " ")} motion.'
            )
            lines: list[str] = ['[Start Frame -> End Frame Transition]', head]
            if start_state:
                lines.append(f'Start State ({tok_start}): {start_state}')
        else:
            head = (
                f'시작 프레임에서 출발해 물리적 움직임과 카메라 궤적을 따라 끝 프레임에 자연스럽게 안착한다 '
                f'({tok_start}=출발 상태, {tok_end}=정확한 도착 상태, 전환 방식: {arch_name}).'
            )
            lines = ['[시작 프레임 -> 끝 프레임 전환 설계]', head]
            if start_state:
                lines.append(f'시작 상태 ({tok_start}): {start_state}')

        if transitions or mid_beats:
            for tr in transitions:
                t0 = tr.get('t_start')
                t1 = tr.get('t_end')
                tw = f'{float(t0):.2f}-{float(t1):.2f}s ' if (t0 is not None and t1 is not None) else ''
                desc = _clean_text(tr.get('motion') or tr.get('action') or '')
                cam = _clean_text(tr.get('camera_move') or '')
                cue = _clean_text(tr.get('kinetic_cue') or '')
                extra = '; '.join(x for x in (f'cam:{cam}' if cam else '', cue) if x)
                if desc:
                    lines.append(f'{tw}{desc}' + (f' ({extra})' if extra else ''))
            for mb in mid_beats:
                lbl = _clean_text(mb.get('label') or mb.get('panel_id') or 'Mid-beat')
                action = _clean_text(mb.get('action') or mb.get('phase') or '')
                cue = _clean_text(mb.get('kinetic_cue') or '')
                parts_mb = [p for p in (action, cue) if p]
                if parts_mb:
                    lines.append(f'중간 경유({lbl}): ' + ', '.join(parts_mb) if is_ko else f'Mid-beat ({lbl}): ' + ', '.join(parts_mb))
        else:
            # Synthesize clean 3-phase bridge timed to duration_s (0-30% / 30-70% / 70-100%)
            eff_dur = dur if dur > 0 else 5.0
            t_a = round(eff_dur * 0.30, 1)
            t_b = round(eff_dur * 0.70, 1)
            t_c = round(eff_dur, 1)
            pt = arch_cfg.get('phase_templates_ko' if is_ko else 'phase_templates_en') or {}
            if is_ko:
                lines.append(f'[0.0-{t_a:.1f}s] {pt.get("departure") or "첫 프레임의 정확한 자세·구도·조명에서 출발한다."}')
                lines.append(f'[{t_a:.1f}-{t_b:.1f}s] {pt.get("midpoint") or "정체성과 광원 방향을 유지한 채 연속적인 물리 변화와 카메라 이동을 수행한다."}')
                lines.append(f'[{t_b:.1f}-{t_c:.1f}s] {pt.get("arrival") or "속도를 줄이며 끝 프레임의 정확한 구도와 포즈에 안착한다."}')
            else:
                lines.append(f'[0.0-{t_a:.1f}s] {pt.get("departure") or "Launch smoothly from the exact first-frame posture, composition, and lighting."}')
                lines.append(f'[{t_a:.1f}-{t_b:.1f}s] {pt.get("midpoint") or "Execute continuous physical motion while locking identity, scale, and lighting direction."}')
                lines.append(f'[{t_b:.1f}-{t_c:.1f}s] {pt.get("arrival") or "Decelerate and settle cleanly onto the exact last-frame pose and composition."}')

        if end_state:
            tag = (
                f'도착 상태 ({tok_end}, {dur:.1f}s): ' if (is_ko and dur > 0)
                else (f'End State ({tok_end}, {dur:.1f}s): ' if dur > 0
                else (f'도착 상태 ({tok_end}): ' if is_ko else f'End State ({tok_end}): '))
            )
            lines.append(f'{tag}{end_state}')
        return '\n'.join(lines)

    if paradigm_style == 'keyframe_sequence':
        kf_list = side.get('keyframe_frames') or []
        if not (transitions or mid_beats):
            if kf_list:
                if is_ko:
                    bridges = ' -> '.join(f'키프레임 {i}' for i in range(1, len(kf_list) + 1))
                    return f'[{bridges}] 순서로 동작을 연결한다.'
                bridges = ' -> '.join(f'Keyframe {i}' for i in range(1, len(kf_list) + 1))
                return f'Follow [{bridges}] in continuous order.'
            return ''
        lines = []
        if kf_list:
            if is_ko:
                lines.append('[' + ' -> '.join(f'키프레임 {i}' for i in range(1, len(kf_list) + 1)) + '] 구간별 연속 동작:')
            else:
                lines.append('[' + ' -> '.join(f'Keyframe {i}' for i in range(1, len(kf_list) + 1)) + '] Segment choreography:')
        for tr in transitions:
            frm = tr.get('from', '?')
            to = tr.get('to', '?')
            t0 = tr.get('t_start')
            t1 = tr.get('t_end')
            tw = f'{float(t0):.2f}-{float(t1):.2f}s ' if (t0 is not None and t1 is not None) else ''
            desc = _clean_text(tr.get('motion') or tr.get('action') or '')
            cam = _clean_text(tr.get('camera_move') or '')
            cue = _clean_text(tr.get('kinetic_cue') or '')
            details = '; '.join(x for x in (desc, f'cam:{cam}' if cam else '', cue) if x)
            lines.append(f'{tw}[K{frm}->K{to}]: {details}')
        for mb in mid_beats:
            lbl = _clean_text(mb.get('label') or mb.get('panel_id') or 'Mid-beat')
            parts_mb = [p for p in (_clean_text(mb.get('action') or mb.get('phase') or ''), _clean_text(mb.get('kinetic_cue') or '')) if p]
            if parts_mb:
                lines.append(f'중간 경유({lbl}): ' + ', '.join(parts_mb) if is_ko else f'Mid-beat ({lbl}): ' + ', '.join(parts_mb))
        return '\n'.join(lines)
    return ''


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
    raw_mode = side.get('generation_mode') or (refplan or {}).get('mode') or 't2v'
    mode = normalize_paradigm(str(raw_mode))
    paradigm_style = str(side.get('paradigm_prompt_style') or default_style_for_mode(mode))
    resolved_model = target_model or (model_profile.get('models') or [model_profile.get('id')])[0]
    mute_dialogue = str(model_profile.get('dialogue_syntax') or '') == 'separate_only'
    is_ko = not str(side.get('prompt_language') or 'en').lower().startswith('en')
    labels = side.get('labels') or {}

    prep = rs.prepare(blocks, side, refplan, dialect, mute_dialogue=mute_dialogue)
    entries = prep['entries']
    if model_profile.get('supports_multishot_timeline') is False and len(entries) > 1:
        entries = entries[:1]
    b3_raw = _clean_text(prep['b3'])
    for inactive_clause in side.get('inactive_wardrobe_clauses') or ():
        ic = str(inactive_clause).strip()
        if ic and ic in b3_raw:
            b3_raw = re.sub(r'[ \t]{2,}', ' ', b3_raw.replace(ic, '')).strip()
    b4_raw = _clean_text(blocks.get('B4', ''))

    # Paradigm-specific prose shaping (always preserve 180°/axis/eyeline + lighting/texture/scale rules across all dialects)
    if paradigm_style == 'transition_bridge' or mode == 'flf2v':
        b3_raw = _keyframe_cast_strip(b3_raw, labels, drop_unlabeled=False) if b3_raw else ''
        if b4_raw:
            _axis_re = re.compile(
                r'\b(?:180(?:-degree)?|axis|eyeline|maintain|keeps?|stays?|always|consistent|continuity|no|never|not|only|screen\s+(?:left|right)|'
                r'lighting|light\s+direction|color\s+temperature|exposure|texture|material|lens|focal|scale|proportion)\b|'
                r'축|시선|연속|유지|금지|조명|광원|색온도|노출|질감|재질|렌즈|초점|비율|크기',
                re.I,
            )
            b4_rules = [s.strip() for s in re.split(r'(?<=[.!?])\s+|\n+', b4_raw.strip()) if s.strip() and _axis_re.search(s)]
            b4_raw = ' '.join(b4_rules) if b4_rules else ''
    elif paradigm_style == 'delta_motion' or mode == 'i2v':
        if side.get('start_frame') or dialect == 'runway':
            b3_raw = _keyframe_cast_strip(b3_raw, labels, drop_unlabeled=(dialect == 'runway')) if b3_raw else ''
            b4_raw = rs.trim_scene(b4_raw, rs.SCENE_RULE) if b4_raw else ''

    # Inline entity reference binding for Seedance / Kling / Flow / Veo / Omni / Grok / Dreamina node
    b3_raw = bind_inline_references(b3_raw, side, refplan, dialect=dialect)

    slot_lines = render_slot_mappings(side, refplan, dialect=dialect)
    b6_raw = _clean_text(blocks.get('B6', ''))
    shots_list = side.get('shots') or []
    all_silent = (
        side.get('audio_path') == 'silent'
        or (bool(shots_list) and all(s.get('cut_audio_path') == 'silent' or s.get('silent_cut') is True for s in shots_list if isinstance(s, dict)))
    )
    sonic_texts, sonic_negs = _sonic_clauses(side)
    # DES-101/DES-102: unified model_fit (hosts.yaml > facts > advisory_max_duration_s) + en_required auto-switch
    fit_spec = mfit_mod.resolve_fit(
        resolved_model,
        model_profile=model_profile,
        model_facts=model_facts,
        host=side.get('target_host'),
    )
    acting_is_ko = False if fit_spec['prompt_language_policy'] == 'en_required' else is_ko
    acting_blocks = ca_mod.compile_acting_blocks(
        side,
        is_ko=acting_is_ko,
        dialect=dialect,
        max_duration_s=fit_spec['max_duration_s'],
        max_prompt_chars=fit_spec['max_prompt_chars'],
    )
    if sonic_texts and not all_silent and side.get('audio_path') != 'separate' and not mute_dialogue:
        for sc in sonic_texts:
            if sc.lower() not in b6_raw.lower():
                b6_raw = f'{b6_raw} {sc}'.strip() if b6_raw else sc
    if acting_blocks['b6_clause'] and not all_silent and side.get('audio_path') != 'separate' and not mute_dialogue:
        b6_raw = f"{b6_raw} {acting_blocks['b6_clause']}".strip() if b6_raw else acting_blocks['b6_clause']
    if dialect == 'wan' and side.get('audio_path') in ('native', 'hybrid') and side.get('dialogue_language'):
        lang_code = str(side['dialogue_language']).strip().lower().split('-', 1)[0]
        ln_en = _LANG_NAMES_EN.get(lang_code)
        ln_ko = _LANG_NAMES_KO.get(lang_code)
        if ln_en and ln_en.lower() not in b6_raw.lower() and (not ln_ko or ln_ko not in b6_raw):
            b6_raw = f'{b6_raw} Natural {ln_en} speech with accurate lip-sync.'.strip()
    if dialect == 'flow_r2v' and b6_raw:
        b6_raw = _structure_veo_audio(b6_raw)

    # DES-91: Sync midpoint transition SFX on FLF2V bridges when native/hybrid audio is active
    is_flf_bridge = (paradigm_style == 'transition_bridge' or mode == 'flf2v')
    flf_arch_name, flf_arch_cfg = _resolve_flf2v_archetype(side) if is_flf_bridge else ('', {})
    if is_flf_bridge and not all_silent and side.get('audio_path') != 'separate' and not mute_dialogue:
        eff_dur_sfx = float(side.get('duration_s') or 0.0)
        t_mid = round((eff_dur_sfx if eff_dur_sfx > 0 else 5.0) * 0.5, 1)
        peak_sfx = str(flf_arch_cfg.get('peak_sfx_ko' if is_ko else 'peak_sfx_en') or '').strip()
        if peak_sfx and not re.search(r'\b(?:midpoint|whoosh|crossfade|transition\s+peak)\b|정점|교차페이드|후시음', b6_raw, re.I):
            cue_sfx = f'<{peak_sfx}>' if (dialect == 'seedance' and model_profile.get('sfx_syntax') == 'angle_brackets') else peak_sfx
            tag_sfx = f'전환 정점({t_mid:.1f}s): {cue_sfx}' if is_ko else f'Transition peak ({t_mid:.1f}s): {cue_sfx}'
            b6_raw = f'{b6_raw} {tag_sfx}'.strip() if b6_raw else tag_sfx

    neg_mode = str(model_profile.get('negative_prompt_mode') or 'inline_block')
    b7_raw = _clean_text(blocks.get('B7', '')).rstrip('.,; ')
    if sonic_negs:
        for sn in sonic_negs:
            if sn.lower() not in b7_raw.lower():
                b7_raw = f'{b7_raw}, {sn}'.strip(', ') if b7_raw else sn
    if acting_blocks['b7_negatives']:
        for an in acting_blocks['b7_negatives']:
            if an.lower() not in b7_raw.lower():
                b7_raw = f'{b7_raw}, {an}'.strip(', ') if b7_raw else an
    if b7_raw and not b7_raw.endswith(('.', '!', '?')):
        b7_raw = f'{b7_raw}.'

    if is_flf_bridge:
        flf_guards = tuple(str(g) for g in (flf_arch_cfg.get('negative_guards') or _DEFAULT_FLF2V_GUARDS) if g)
        if flf_guards:
            b7_raw = _ensure_tail_controls(b7_raw, flf_guards)

    if dialect == 'seedance' and model_profile.get('sfx_syntax') == 'angle_brackets':
        if all_silent and not side.get('non_silent_enforced'):
            b6_raw = ''
            b7_raw = _ensure_tail_controls(b7_raw, ('no subtitles', 'no audio'))
        else:
            b6_raw = _seedance_format_sfx(b6_raw)
            b7_raw = _ensure_tail_controls(b7_raw, ('no subtitles', 'no BGM'))

    _b1_low = str(blocks.get('B1') or '').lower()
    _gc_mf = str((genre_context or {}).get('medium_family') or '').lower()
    _is_anim_compile = (
        _gc_mf in ('anim_2d', 'anim_3d')
        or bool(re.search(r'\b(?:2d\s+animation|cel\s+animation|3d\s+cgi|3d\s+animation|stop[-\s]?motion|low[-\s]?poly\s+3d|anime)\b|2d\s*애니|3d\s*애니|셀\s*애니', _b1_low))
    )
    negative_prompt = ''
    negative_rewrite_notes: list[str] = []
    if neg_mode == 'separate_field':
        negative_prompt, b7_raw = b7_raw, ''
        max_neg = model_profile.get('max_negative_prompt_chars')
        if isinstance(max_neg, int) and max_neg > 0:
            negative_prompt = _cap_negative_prompt(negative_prompt, max_neg)
    elif neg_mode == 'positive_rewrite':
        negative_rewrite_notes, b7_raw = _rewrite_negative_to_positive(b7_raw, is_animation=_is_anim_compile), ''
        if is_flf_bridge:
            pos_guard = 'single unbroken continuous shot with zero black frames, jump cuts, or morphing pop'
            if not any('black frames' in n.lower() for n in negative_rewrite_notes):
                negative_rewrite_notes.append(pos_guard)

    ordered_keys = list(model_profile.get('block_order') or [
        'b1_shot', 'b2_intent', 'b3_subject', 'b4_setting', 'references', 'b5_action', 'b6_audio', 'b8_continuity', 'b7_negative'
    ])
    # Fit target: the limit from the model's researched spec (model facts), else the profile.
    prompt_limit = resolve_prompt_limit(model_profile, model_facts, now, target_model=resolved_model, sample_text=vpr_text)
    budget = prompt_limit['budget']
    max_beats = int(model_profile.get('max_beats') or 8)
    b2_intent_base = _clean_text(rs.strip_reference_sentences(blocks.get('B2', '')))
    b2_protected_parts: list[str] = []
    if genre_context and isinstance(genre_context.get('prompt_style_lock'), str) and genre_context['prompt_style_lock'].strip():
        b2_protected_parts.append(genre_context['prompt_style_lock'].strip())
    direction_text = _direction_clauses(side)
    if direction_text:
        b2_protected_parts.append(direction_text)
    silence_text = _silence_clause(side)
    if silence_text:
        b2_protected_parts.append(silence_text)
    curve_text = _curve_clause(side)
    if curve_text:
        b2_protected_parts.append(curve_text)
    hand_text = _hand_clause(side)
    if hand_text:
        b2_protected_parts.append(hand_text)
    des98_text = _des98_clause(side, is_ko)
    if des98_text:
        b2_protected_parts.append(des98_text)
    frame_ref_text = _frame_refinement_clause(side, is_ko)
    if frame_ref_text:
        b2_protected_parts.append(frame_ref_text)
    if acting_blocks['b2_clause']:
        b2_protected_parts.append(acting_blocks['b2_clause'])
    b2_protected = ' '.join(b2_protected_parts).strip()
    b2_full = ' '.join(x for x in (b2_intent_base, b2_protected) if x).strip()

    labels = side.get('labels') or {}

    def assemble(level: int, fit_chars: int | None = None,
                 caps: dict[str, int] | None = None) -> tuple[str, str, dict[str, str]]:
        timeline = rs.render_timeline(entries, level, max_beats, fit_chars) if entries else []
        b5_text = '\n'.join(timeline) if timeline else _clean_text(blocks.get('B5', ''))
        if acting_blocks['b5_clause']:
            if acting_blocks.get('has_inline_dialogue') and not side.get('preserve_raw_b5_with_acting'):
                b5_text = acting_blocks['b5_clause']
            else:
                b5_text = f"{b5_text}\n{acting_blocks['b5_clause']}".strip() if b5_text else acting_blocks['b5_clause']
        b5_text = bind_inline_references(b5_text, side, refplan, dialect=dialect)
        if dialect == 'seedance' and model_profile.get('dialogue_syntax') == 'braced_lang_speaker' and not all_silent:
            b5_text = _seedance_format_dialogue(b5_text, side)
            if model_profile.get('sfx_syntax') == 'angle_brackets':
                b5_text = _seedance_format_shot_sfx(b5_text)
        elif dialect == 'flow_r2v' and not all_silent and b5_text:
            b5_text = re.sub(r'(?:^|(?<=\s))Sound\s*:\s*', 'SFX: ', b5_text, flags=re.M | re.I)
        b1 = _clean_text(blocks.get('B1', ''))
        b3, b4, b6, b8 = b3_raw, b4_raw, b6_raw, _clean_text(blocks.get('B8', ''))
        if paradigm_style == 'transition_bridge' and b5_text:
            bridge = _build_keyframe_bridge_block(
                side, paradigm_style, is_ko, dialect=dialect,
                compact=rs.has(level, 'compact_refs') or rs.has(level, 'fit_sections'),
            )
            if bridge:
                b5_text = f'{bridge}\n{b5_text}'
            elif is_ko:
                if '시작 프레임' not in b5_text:
                    b5_text = f'시작 프레임에서 출발해 물리적 움직임과 카메라 궤적을 따라 끝 프레임에 자연스럽게 안착한다. {b5_text}'
            else:
                if 'first frame' not in b5_text.lower():
                    b5_text = f'Transition smoothly from the first frame to the last frame through continuous physical motion and camera trajectory. {b5_text}'
        elif paradigm_style == 'keyframe_sequence' and b5_text:
            bridge = _build_keyframe_bridge_block(side, paradigm_style, is_ko, dialect=dialect)
            if bridge and 'keyframe 1' not in b5_text.lower() and '키프레임 1' not in b5_text:
                b5_text = f'{bridge}\n{b5_text}'
        elif paradigm_style == 'continuation_delta' and b5_text:
            if 'continue' not in b5_text.lower() and '이어' not in b5_text:
                b5_text = (
                    f'직전 클립의 움직임과 시선을 반복 없이 자연스럽게 이어받는다. {b5_text}'
                    if is_ko else
                    f'Continue seamlessly from the incoming clip momentum without repeating prior action. {b5_text}'
                )
        if dialect == 'seedance' and model_profile.get('dialogue_syntax') == 'braced_lang_speaker' and not all_silent:
            b6 = _seedance_format_dialogue(b6, side)
        if rs.has(level, 'cast_essentials'):
            b3 = rs.cast_essentials(b3, labels)
        if rs.has(level, 'trim_scene'):
            b1 = rs.trim_scene(b1, rs.SCENE_RULE)
            b4 = rs.trim_scene(b4, rs.SCENE_RULE)
            b6 = rs.trim_scene(b6, rs.SOUND_RULE)
        section_map: dict[str, str] = {
            'b1_shot': b1,
            'b2_intent': b2_protected if rs.has(level, 'drop_intent') else b2_full,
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
        if acting_blocks.get('closing_mandate'):
            sections.append(acting_blocks['closing_mandate'])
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
    if prompt_limit['chars'] and len(compiled_prompt) > prompt_limit['chars']:
        # Hard-limit safety pass (e.g. Runway 1,000-char API limit): trim descriptive blocks first while preserving anchors/guards
        over = len(compiled_prompt) - prompt_limit['chars']
        trim_order = [k for k in ('b4_setting', 'b6_audio', 'b3_subject', 'b2_intent', 'b8_continuity', 'b5_action') if smap.get(k)]
        smap_hard = dict(smap)
        for tk in trim_order:
            if over <= 0:
                break
            cur = smap_hard[tk]
            keep_len = max(40 if tk != 'b5_action' else 160, len(cur) - over - 2)
            if keep_len < len(cur):
                smap_hard[tk] = rs.fit_text(cur, keep_len, rs.hard_rule)
                over = sum(len(smap_hard[k]) for k in ordered_keys if smap_hard.get(k)) + 2 * len([k for k in ordered_keys if smap_hard.get(k)]) + (len('Quality & style: ' + '; '.join(negative_rewrite_notes) + '.') + 2 if negative_rewrite_notes else 0) + 1 - prompt_limit['chars']
        sections_hard = [smap_hard[k] for k in ordered_keys if smap_hard.get(k)]
        if negative_rewrite_notes:
            sections_hard.append('Quality & style: ' + '; '.join(negative_rewrite_notes) + '.')
        if acting_blocks.get('closing_mandate'):
            sections_hard.append(acting_blocks['closing_mandate'])
        compiled_prompt = '\n\n'.join(sections_hard).strip() + '\n'
        b5_raw = smap_hard.get('b5_action', b5_raw)
        smap = smap_hard
    restructure = {
        'level': level, 'steps': list(rs.STEPS[:level]), 'budget_chars': budget,
        'cast_dropped': prep['cast_dropped'], 'unvoiced_lines': prep['unvoiced_lines'],
        'voice_bound': prep['voice_bound'], 'limit': prompt_limit,
    }

    provider_params: dict[str, Any] = {
        'generation_mode': mode,
        'paradigm_style': paradigm_style,
    }
    if side.get('preprod_mode') == 'frame_driven':
        provider_params['preprod_mode'] = 'frame_driven'
    if frame_ref_text:
        provider_params['frame_refinement_applied'] = True
    if acting_blocks['active']:
        provider_params['cinematic_acting_applied'] = True
        provider_params['model_fit'] = {
            'max_duration_s': fit_spec['max_duration_s'],
            'prompt_language_policy': fit_spec['prompt_language_policy'],
            'acting_language': 'ko' if acting_is_ko else 'en',
        }
        if acting_blocks['split_plan']:
            provider_params['acting_split_plan'] = acting_blocks['split_plan']
    if isinstance(side.get('duration_s'), (int, float)):
        edit_dur = float(side['duration_s'])
        provider_params['duration_s'] = side['duration_s']
        _host_key = str(side.get('target_host') or '').strip().lower()
        if _host_key == 'newtake_canvas':
            min_dur_s = 3
        elif _host_key == 'dreamina_canvas' or dialect in ('flow_r2v', 'veo', 'omni'):
            min_dur_s = 4
        elif dialect in ('kling', 'wan'):
            min_dur_s = 5
        else:
            min_dur_s = 1
        provider_params['requested_duration_s'] = max(min_dur_s, math.ceil(edit_dur))
    if isinstance(side.get('aspect'), str):
        provider_params['aspect'] = side['aspect']
        provider_params['aspect_ratio'] = side['aspect']
    quality_params, quality_warnings = resolve_production_quality(side, model_profile, model_facts, now, target_model=resolved_model)
    provider_params.update(quality_params)
    if isinstance(side.get('seed'), int):
        provider_params['seed'] = side['seed']
    if side.get('start_frame'):
        provider_params['start_frame'] = side['start_frame']
    if side.get('end_frame'):
        provider_params['end_frame'] = side['end_frame']
    if mode == 'keyframe_multi' and side.get('keyframe_frames'):
        provider_params['keyframe_refs'] = list(side['keyframe_frames'])
    if is_flf_bridge:
        provider_params['transition_archetype'] = flf_arch_name
    if side.get('recommended_head_trim_frames') is not None:
        provider_params['recommended_head_trim_frames'] = int(side['recommended_head_trim_frames'])
    if side.get('next_head_trim_frames') is not None:
        provider_params['next_head_trim_frames'] = int(side['next_head_trim_frames'])

    # Dialect-specific API payload parameters
    if dialect == 'seedance' and mode == 'flf2v':
        provider_params['dreamina_mode'] = 'first_last_frame'
        provider_params['frame_refs'] = [f for f in (side.get('start_frame'), side.get('end_frame')) if f]
    elif dialect in ('flow_r2v', 'veo', 'omni'):
        provider_params['generate_audio'] = side.get('audio_path') in ('native', 'hybrid')
        if mode == 'flf2v':
            provider_params['flow_command'] = '/animate'
            if side.get('start_frame'):
                provider_params['first_frame'] = side['start_frame']
            if side.get('end_frame'):
                provider_params['last_frame'] = side['end_frame']
    elif dialect == 'kling':
        provider_params['cfg_scale'] = float(side.get('cfg_scale', 0.5))
        provider_params['mode'] = str(side.get('kling_mode') or 'std')
        if side.get('camera_control') is not None:
            provider_params['camera_control'] = side['camera_control']
        elif mode == 'flf2v':
            # DES-91: avoid conflicting auto camera_control when start+end frames already lock trajectory
            provider_params['camera_control_omitted_reason'] = 'flf2v_frames_lock_trajectory'
        else:
            shot_cams = [str(s.get('camera') or '').strip() for s in (side.get('shots') or []) if isinstance(s, dict) and str(s.get('camera') or '').strip()]
            cam_cue = '; '.join(dict.fromkeys(shot_cams))
            if cam_cue:
                provider_params['camera_control'] = {'type': 'custom', 'cue': cam_cue}
        if mode == 'flf2v':
            if side.get('start_frame'):
                provider_params['image'] = side['start_frame']
            if side.get('end_frame'):
                provider_params['image_tail'] = side['end_frame']
    elif dialect == 'runway' and mode == 'flf2v':
        pimgs = []
        if side.get('start_frame'):
            pimgs.append({'uri': side['start_frame'], 'position': 'first'})
        if side.get('end_frame'):
            pimgs.append({'uri': side['end_frame'], 'position': 'last'})
        if pimgs:
            provider_params['promptImage'] = pimgs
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
        if mode == 'flf2v':
            if side.get('start_frame'):
                provider_params['first_frame_url'] = side['start_frame']
            if side.get('end_frame'):
                provider_params['last_frame_url'] = side['end_frame']

    # Host topology metadata (node_canvas)
    target_host = str(side.get('target_host') or '').strip().lower()
    binding_syntax = str(side.get('binding_syntax') or '').strip().lower()
    if binding_syntax == 'dreamina_node' or target_host == 'dreamina_canvas':
        provider_params['canvas_topology'] = 'node_canvas'
        provider_params['dreamina_mode'] = 'first_last_frame' if mode in ('i2v', 'flf2v') else ('t2v' if mode == 't2v' else 'm2v')
        if isinstance(side.get('canvas_node_map'), dict):
            provider_params['node_refs'] = dict(side['canvas_node_map'])
    elif binding_syntax == 'port_edge':
        provider_params['canvas_topology'] = 'node_canvas'
        ports: dict[str, Any] = {}
        if side.get('start_frame'):
            ports['first_frame'] = side['start_frame']
        if side.get('end_frame'):
            ports['last_frame'] = side['end_frame']
        if ports:
            provider_params['node_ports'] = ports

    if model_profile.get('strip_container_params_from_prose'):
        total_d = float(side['duration_s']) if isinstance(side.get('duration_s'), (int, float)) else None
        compiled_prompt, stripped_params = _strip_container_params(compiled_prompt, total_dur=total_d)
        provider_params.update(stripped_params)
        compiled_prompt = compiled_prompt.strip() + '\n'

    extra_warnings: list[str] = list(quality_warnings) + list(acting_blocks['warnings'])
    if paradigm_style == 'skin_and_sync' and any(re.search(pat, b5_raw, re.I) for pat, _ in _CAMERA_MOVE_PATTERNS):
        extra_warnings.append('skin_and_sync_camera_conflict: video_edit prompt mentions camera move that may fight driving video motion')
    if model_profile.get('strip_buzzwords'):
        compiled_prompt = _strip_buzzwords(compiled_prompt).strip() + '\n'
    if model_profile.get('single_camera_move_per_short_shot'):
        for idx, ent in enumerate(entries, 1):
            dur_s = float(ent.get('t1', 0)) - float(ent.get('t0', 0))
            if dur_s <= 3.5:
                shot_prose = ' '.join(x for k, x in ent.get('items', []) if k == 'action')
                moves_found: list[str] = []
                for pat, tag in _CAMERA_MOVE_PATTERNS:
                    if re.search(pat, shot_prose, re.I) and tag not in moves_found:
                        moves_found.append(tag)
                if len(moves_found) >= 2:
                    extra_warnings.append(f'short_shot_multiple_camera_moves (shot {idx}, {dur_s:g}s): {moves_found}')
    if model_profile.get('inline_camera_tags'):
        single_mv = bool(model_profile.get('single_camera_move_per_shot', True))
        compiled_prompt, cam_warns = _inject_inline_camera_tags(compiled_prompt.strip(), single_move=single_mv)
        compiled_prompt = compiled_prompt.strip() + '\n'
        extra_warnings.extend(cam_warns)

    compat = _compatibility_check(
        side, model_profile, model_facts, len(compiled_prompt), now,
        mode=mode, refplan=refplan, b5_text=b5_raw, prompt_limit=prompt_limit,
        target_model=resolved_model,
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
        'paradigm_style': paradigm_style,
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
