"""Provider dialect slot-mapping serializers for video prompt compilation (DES-45).

Maps refplan/sidecar references (ordered by 1-based `slot_index` when present)
into provider-specific reference tokens (`@image1`, `[Image 1]`, `<<<image_1>>>`,
or generic labeled references) while preserving `imports` and `excludes` contracts.
"""
from __future__ import annotations

import re
from typing import Any

PROVIDER_DIALECTS = (
    'generic',
    'seedance',
    'flow_r2v',
    'kling',
    'runway',
    'sora',
    'hailuo',
    'luma',
    'wan',
)
_IMAGE_ROLES = frozenset({
    'identity_ref', 'location_ref', 'prop_state', 'style_ref',
    'costume_ref', 'set_ref', 'env_ref', 'start_continuity', 'storyboard_ref',
})
_VIDEO_ROLES = frozenset({'prev_tail_video', 'prev_ref', 'speech_video', 'video_ref'})
_AUDIO_ROLES = frozenset({'voice_sample', 'audio_ref', 'bgm_ref'})


def _join(values: Any) -> str:
    if isinstance(values, list):
        return ', '.join(str(v) for v in values if str(v).strip())
    return str(values or '').strip()


def _slot_token(dialect: str, slot_num: int, name: str, media_kind: str = 'image') -> str:
    if dialect == 'seedance':
        prefix = {'video': '@video', 'audio': '@audio'}.get(media_kind, '@image')
        return f'{prefix}{slot_num} ({name})' if name else f'{prefix}{slot_num}'
    if dialect == 'flow_r2v':
        return f'[Image {slot_num}] {name}'.strip()
    if dialect == 'kling':
        prefix = '<<<video_' if media_kind == 'video' else '<<<image_'
        return f'{prefix}{slot_num}>>> {name}'.strip()
    if dialect == 'runway':
        return f'Reference Image {slot_num} ({name})' if name else f'Reference Image {slot_num}'
    if dialect == 'sora':
        return f'Asset Ref {slot_num} ({name})' if name else f'Asset Ref {slot_num}'
    if dialect == 'hailuo':
        return f'[Ref {slot_num}] {name}'.strip()
    if dialect == 'luma':
        return f'Keyframe {slot_num} ({name})' if name else f'Keyframe {slot_num}'
    if dialect == 'wan':
        prefix = {'video': 'Video', 'audio': 'Audio'}.get(media_kind, 'Image')
        return f'{prefix} {slot_num} ({name})' if name else f'{prefix} {slot_num}'
    prefix = {'video': 'Video', 'audio': 'Audio'}.get(media_kind, 'Image')
    return f'{prefix} {slot_num} ({name})' if name else f'{prefix} {slot_num}'


def _bare_token(dialect: str, slot_num: int, media_kind: str = 'image') -> str:
    if dialect == 'seedance':
        return {'video': f'@video{slot_num}', 'audio': f'@audio{slot_num}'}.get(media_kind, f'@image{slot_num}')
    if dialect == 'kling':
        return f'<<<video_{slot_num}>>>' if media_kind == 'video' else f'<<<image_{slot_num}>>>'
    if dialect == 'flow_r2v':
        return f'[Image {slot_num}]'
    return ''


def _collect_image_refs(side: dict[str, Any], refplan: dict[str, Any] | None) -> list[dict[str, Any]]:
    side_by_ref = {
        str(r.get('ref', '')).split('@', 1)[0]: r
        for r in (side.get('references') or [])
        if isinstance(r, dict) and r.get('ref')
    }
    items: list[dict[str, Any]] = []
    if refplan and isinstance(refplan.get('elements'), list):
        for el in refplan['elements']:
            if not isinstance(el, dict) or el.get('delivery') != 'reference':
                continue
            role = str(el.get('role') or '')
            if role in _IMAGE_ROLES:
                media_kind = 'image'
            elif role in _VIDEO_ROLES:
                media_kind = 'video'
            elif role in _AUDIO_ROLES:
                media_kind = 'audio'
            else:
                continue
            asset_key = str(el.get('asset', '')).split('@', 1)[0].split('(', 1)[0].strip()
            sref = side_by_ref.get(asset_key, {})
            items.append({
                'slot_index': el.get('slot_index') if isinstance(el.get('slot_index'), int) else sref.get('slot_index'),
                'label': sref.get('label') or el.get('element') or asset_key,
                'imports': el.get('imports') or sref.get('imports') or [],
                'excludes': el.get('excludes') or sref.get('excludes') or [],
                'media_kind': media_kind,
                'asset': el.get('asset'),
                'role': role,
            })
    else:
        for r in (side.get('references') or []):
            if not isinstance(r, dict):
                continue
            attach = str(r.get('attach') or '')
            role = str(r.get('role') or '')
            if attach in ('prev_tail_video', 'prev_ref') or role in _VIDEO_ROLES:
                media_kind = 'video'
            elif role in _AUDIO_ROLES:
                media_kind = 'audio'
            else:
                media_kind = 'image'
            items.append({
                'slot_index': r.get('slot_index') if isinstance(r.get('slot_index'), int) else None,
                'label': r.get('label') or r.get('ref') or '',
                'imports': r.get('imports') or [],
                'excludes': r.get('excludes') or [],
                'media_kind': media_kind,
                'asset': r.get('ref'),
            })

    indexed = [
        (it['slot_index'] if isinstance(it.get('slot_index'), int) and it['slot_index'] > 0 else 10_000 + idx, idx, it)
        for idx, it in enumerate(items)
    ]
    indexed.sort(key=lambda pair: (pair[0], pair[1]))
    result: list[dict[str, Any]] = []
    per_kind: dict[str, int] = {}
    for _, _, it in indexed:
        kind = str(it.get('media_kind') or 'image')
        per_kind[kind] = per_kind.get(kind, 0) + 1  # unnumbered slots count within their own media kind
        slot_num = it['slot_index'] if isinstance(it.get('slot_index'), int) and it['slot_index'] > 0 else per_kind[kind]
        result.append({**it, 'resolved_slot': slot_num})
    return result


def render_slot_mappings(
    side: dict[str, Any],
    refplan: dict[str, Any] | None = None,
    *,
    dialect: str | None = None,
    lang: str | None = None,
) -> list[str]:
    """Render provider-specific reference slot mappings from sidecar/refplan."""
    resolved_dialect = (dialect or side.get('provider_dialect') or 'generic').strip().lower()
    if resolved_dialect not in PROVIDER_DIALECTS:
        raise ValueError(f'unknown provider_dialect: {resolved_dialect!r} (expected one of {PROVIDER_DIALECTS})')
    resolved_lang = 'en' if str(lang or side.get('prompt_language') or 'en').lower().startswith('en') else 'ko'

    lines: list[str] = []
    for item in _collect_image_refs(side, refplan):
        if dialect == 'generic' and item.get('media_kind') in ('video', 'audio') and not (refplan and refplan.get('elements')):
            continue
        token = _slot_token(resolved_dialect, item['resolved_slot'], str(item['label']).strip(), str(item.get('media_kind') or 'image'))
        imports = _join(item.get('imports'))
        excludes = _join(item.get('excludes'))
        if resolved_lang == 'en':
            lines.append(f'{token}: use only for {imports}; do not copy {excludes}.')
        else:
            lines.append(f'{token}: {imports}에만 사용하고 {excludes}는 가져오지 마라.')
    return lines


def bind_inline_references(
    text: str,
    side: dict[str, Any],
    refplan: dict[str, Any] | None = None,
    *,
    dialect: str = 'generic',
) -> str:
    """Bind @imageN / <<<image_N>>> inline next to matching entity labels in prose."""
    if dialect not in ('seedance', 'kling', 'flow_r2v') or not text.strip():
        return text
    updated = text
    for item in _collect_image_refs(side, refplan):
        label = str(item.get('label') or '').strip()
        if not label or len(label) < 2:
            continue
        tok = _bare_token(dialect, item['resolved_slot'], str(item.get('media_kind') or 'image'))
        if not tok or tok.lower() in updated.lower():
            continue
        pat = re.compile(rf'\b({re.escape(label)})\b', re.I)
        if pat.search(updated):
            updated = pat.sub(rf'\1 ({tok})', updated, count=1)
    return updated
