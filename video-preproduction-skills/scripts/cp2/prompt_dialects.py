"""Provider dialect slot-mapping serializers for video prompt compilation (DES-45).

Maps refplan/sidecar references (ordered by 1-based `slot_index` when present)
into provider-specific reference tokens (`@image1`, `[Image 1]`, `<<<image_1>>>`,
or generic labeled references) while preserving `imports` and `excludes` contracts.
"""
from __future__ import annotations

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
    'costume_ref', 'set_ref', 'env_ref', 'start_continuity',
})


def _join(values: Any) -> str:
    if isinstance(values, list):
        return ', '.join(str(v) for v in values if str(v).strip())
    return str(values or '').strip()


def _slot_token(dialect: str, slot_num: int, name: str) -> str:
    if dialect == 'seedance':
        return f'@image{slot_num} ({name})' if name else f'@image{slot_num}'
    if dialect == 'flow_r2v':
        return f'[Image {slot_num}] {name}'.strip()
    if dialect == 'kling':
        return f'<<<image_{slot_num}>>> {name}'.strip()
    if dialect == 'runway':
        return f'Reference Image {slot_num} ({name})' if name else f'Reference Image {slot_num}'
    if dialect == 'sora':
        return f'Asset Ref {slot_num} ({name})' if name else f'Asset Ref {slot_num}'
    if dialect == 'hailuo':
        return f'[Ref {slot_num}] {name}'.strip()
    if dialect == 'luma':
        return f'@img{slot_num} ({name})' if name else f'@img{slot_num}'
    if dialect == 'wan':
        return f'Image {slot_num} ({name})' if name else f'Image {slot_num}'
    return f'Reference {slot_num} ({name})' if name else f'Reference {slot_num}'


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
            if role not in _IMAGE_ROLES:
                continue
            asset_key = str(el.get('asset', '')).split('@', 1)[0].split('(', 1)[0].strip()
            sref = side_by_ref.get(asset_key, {})
            items.append({
                'slot_index': el.get('slot_index') if isinstance(el.get('slot_index'), int) else sref.get('slot_index'),
                'label': sref.get('label') or el.get('element') or asset_key,
                'imports': el.get('imports') or sref.get('imports') or [],
                'excludes': el.get('excludes') or sref.get('excludes') or [],
            })
    else:
        for r in (side.get('references') or []):
            if not isinstance(r, dict):
                continue
            if r.get('attach') in ('prev_tail_video', 'prev_ref'):
                continue
            items.append({
                'slot_index': r.get('slot_index') if isinstance(r.get('slot_index'), int) else None,
                'label': r.get('label') or r.get('ref') or '',
                'imports': r.get('imports') or [],
                'excludes': r.get('excludes') or [],
            })

    indexed = [
        (it['slot_index'] if isinstance(it.get('slot_index'), int) and it['slot_index'] > 0 else 10_000 + idx, idx, it)
        for idx, it in enumerate(items)
    ]
    indexed.sort(key=lambda pair: (pair[0], pair[1]))
    result: list[dict[str, Any]] = []
    for pos, (_, _, it) in enumerate(indexed, 1):
        slot_num = it['slot_index'] if isinstance(it.get('slot_index'), int) and it['slot_index'] > 0 else pos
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
        token = _slot_token(resolved_dialect, item['resolved_slot'], str(item['label']).strip())
        imports = _join(item.get('imports'))
        excludes = _join(item.get('excludes'))
        if resolved_lang == 'en':
            lines.append(f'{token}: use only for {imports}; do not copy {excludes}.')
        else:
            lines.append(f'{token}: {imports}에만 사용하고 {excludes}는 복사하지 않는다.')
    return lines
