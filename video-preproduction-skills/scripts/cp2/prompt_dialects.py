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
    'veo',
    'omni',
    'grok',
    'kling',
    'runway',
    'sora',
    'hailuo',
    'luma',
    'wan',
)

# DES-106 Axis A: 4-Family Model Prompt Dialect Mapping
MODEL_FAMILY_DIALECT_MAP = {
    'veo': 'dit_prose',
    'sora': 'dit_prose',
    'flow_r2v': 'dit_prose',
    'omni': 'dit_prose',
    'kling': 'i2v_motion_compact',
    'runway': 'i2v_motion_compact',
    'seedance': 'i2v_motion_compact',
    'hailuo': 'i2v_motion_compact',
    'luma': 'i2v_motion_compact',
    'wan': 'i2v_motion_compact',
    'grok': 'i2v_motion_compact',
}


def resolve_model_family_dialect(provider: str, *, mode: str = 'i2v') -> str:
    """Resolve DES-106 4-family prompt dialect (dit_prose | i2v_motion_compact | flf2v_trajectory | v2v_surface_80)."""
    m = (mode or '').strip().lower()
    if m in ('v2v', 'previs_v2v', 'controlnet'):
        return 'v2v_surface_80'
    if m == 'flf2v':
        return 'flf2v_trajectory'
    return MODEL_FAMILY_DIALECT_MAP.get((provider or '').strip().lower(), 'i2v_motion_compact')
_CJK_RE = re.compile(r'[\uac00-\ud7a3\u3040-\u30ff\u4e00-\u9fff]')
_SHEET_EXCLUDE_EN = 'character sheet grid, multiple poses, text labels'
_SHEET_EXCLUDE_KO = '캐릭터시트 분할 격자, 다중 포즈, 이름표 글자'
_IMAGE_ROLES = frozenset({
    'identity_ref', 'location_ref', 'prop_state', 'style_ref',
    'costume_ref', 'set_ref', 'env_ref', 'start_continuity', 'storyboard_ref',
    'first_frame', 'last_frame', 'keyframe_ref',
})
_TEXT_ROLES = frozenset({'text_context', 'text_ref'})
_FRAME_ROLE_LABELS_EN = {
    'first_frame': 'First Frame',
    'last_frame': 'Last Frame',
    'keyframe_ref': 'Keyframe',
}
_FRAME_ROLE_LABELS_KO = {
    'first_frame': '시작 프레임',
    'last_frame': '끝 프레임',
    'keyframe_ref': '키프레임',
}
_VIDEO_ROLES = frozenset({'prev_tail_video', 'prev_ref', 'speech_video', 'video_ref', 'motion_ref', 'camera_motion'})
_AUDIO_ROLES = frozenset({'voice_sample', 'audio_ref', 'audio_ambience_ref', 'music_rhythm_ref', 'bgm_ref'})


def _join(values: Any) -> str:
    if isinstance(values, list):
        return ', '.join(str(v) for v in values if str(v).strip())
    return str(values or '').strip()


def _is_sheet_item(item: dict[str, Any]) -> bool:
    return (
        item.get('attach') == 'character_sheet'
        or 'character_sheet' in str(item.get('role') or '')
        or 'sheet' in str(item.get('role') or '')
    )


def _slot_token(dialect: str, slot_num: int, name: str, media_kind: str = 'image', *, token_style: str = 'compact') -> str:
    if dialect == 'seedance':
        if token_style == 'spaced':
            prefix = {'video': '@Video ', 'audio': '@Audio '}.get(media_kind, '@Image ')
        else:
            prefix = {'video': '@video', 'audio': '@audio'}.get(media_kind, '@image')
        return f'{prefix}{slot_num} ({name})' if name else f'{prefix}{slot_num}'
    if dialect in ('flow_r2v', 'veo', 'omni'):
        prefix = {'video': 'Video', 'audio': 'Audio'}.get(media_kind, 'Image')
        return f'[{prefix} {slot_num}] {name}'.strip()
    if dialect == 'grok':
        idx0 = max(0, slot_num - 1)
        prefix = {'video': 'VIDEO', 'audio': 'AUDIO'}.get(media_kind, 'IMAGE')
        return f'<{prefix}_{idx0}> ({name})' if name else f'<{prefix}_{idx0}>'
    if dialect == 'kling':
        prefix = {'video': '<<<video_', 'audio': '<<<audio_'}.get(media_kind, '<<<image_')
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


def _bare_token(dialect: str, slot_num: int, media_kind: str = 'image', *, token_style: str = 'compact') -> str:
    if dialect == 'seedance':
        if token_style == 'spaced':
            return {'video': f'@Video {slot_num}', 'audio': f'@Audio {slot_num}'}.get(media_kind, f'@Image {slot_num}')
        return {'video': f'@video{slot_num}', 'audio': f'@audio{slot_num}'}.get(media_kind, f'@image{slot_num}')
    if dialect == 'grok':
        idx0 = max(0, slot_num - 1)
        prefix = {'video': 'VIDEO', 'audio': 'AUDIO'}.get(media_kind, 'IMAGE')
        return f'<{prefix}_{idx0}>'
    if dialect == 'kling':
        prefix = {'video': '<<<video_', 'audio': '<<<audio_'}.get(media_kind, '<<<image_')
        return f'{prefix}{slot_num}>>>'
    if dialect in ('flow_r2v', 'veo', 'omni'):
        prefix = {'video': 'Video', 'audio': 'Audio'}.get(media_kind, 'Image')
        return f'[{prefix} {slot_num}]'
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
                'attach': el.get('attach') or sref.get('attach'),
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
                'role': role,
                'attach': r.get('attach'),
            })
    # Also include voice_references declared on the sidecar when not already covered by refplan elements
    existing_assets = {str(it.get('asset') or '').split('@', 1)[0].strip() for it in items}
    vrefs = side.get('voice_references')
    if isinstance(vrefs, dict):
        for speaker_id, vinfo in sorted(vrefs.items()):
            if not isinstance(vinfo, dict) or not vinfo.get('ref'):
                continue
            v_ref = str(vinfo['ref'])
            v_base = v_ref.split('@', 1)[0].strip()
            if v_base in existing_assets:
                continue
            v_kind = str(vinfo.get('kind') or 'voice_sample')
            items.append({
                'slot_index': vinfo.get('slot_index') if isinstance(vinfo.get('slot_index'), int) else None,
                'label': str(vinfo.get('label') or (side.get('labels') or {}).get(speaker_id) or speaker_id),
                'imports': list(vinfo.get('imports') or ['audio_voice', 'emotion', 'tempo']),
                'excludes': list(vinfo.get('excludes') or ['bgm', 'background']),
                'media_kind': 'video' if v_kind == 'speech_video' else 'audio',
                'asset': v_ref,
                'role': v_kind,
                'attach': None,
            })
            existing_assets.add(v_base)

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
    # Video generation prompt slot mappings are unconditionally English.
    resolved_lang = 'en'
    token_style = str(side.get('reference_token_style') or 'compact').strip().lower()
    binding_syntax = str(side.get('binding_syntax') or '').strip().lower()
    node_map = side.get('canvas_node_map') if isinstance(side.get('canvas_node_map'), dict) else {}

    lines: list[str] = []
    for item in _collect_image_refs(side, refplan):
        if resolved_dialect == 'generic' and item.get('media_kind') in ('video', 'audio') and not (refplan and refplan.get('elements')):
            continue
        role_str = str(item.get('role') or '')
        label_str = str(item['label']).strip()
        asset_base = str(item.get('asset') or '').split('@', 1)[0].split('#', 1)[0].strip()
        node_id = node_map.get(asset_base) or node_map.get(str(item.get('asset') or '')) or node_map.get(label_str)
        if binding_syntax == 'dreamina_node' and node_id and role_str not in _TEXT_ROLES:
            token = f'{{{{node:{node_id}}}}} ({label_str})' if label_str else f'{{{{node:{node_id}}}}}'
        else:
            token = _slot_token(
                resolved_dialect,
                item['resolved_slot'],
                label_str,
                str(item.get('media_kind') or 'image'),
                token_style=token_style,
            )
        if role_str in _FRAME_ROLE_LABELS_EN and ('composition' in (item.get('imports') or []) or 'pose' in (item.get('imports') or []) or role_str in ('first_frame', 'last_frame')):
            role_tag = _FRAME_ROLE_LABELS_EN[role_str] if resolved_lang == 'en' else _FRAME_ROLE_LABELS_KO[role_str]
            if role_tag.lower() not in token.lower():
                token = f'[{role_tag}] {token}'
        imports = _join(item.get('imports'))
        excludes = _join(item.get('excludes'))
        if _is_sheet_item(item):
            if resolved_lang == 'en':
                if 'grid' not in excludes.lower() and 'sheet' not in excludes.lower():
                    excludes = f'{excludes}, {_SHEET_EXCLUDE_EN}' if excludes else _SHEET_EXCLUDE_EN
            else:
                if '격자' not in excludes and '캐릭터시트' not in excludes and '이름표' not in excludes:
                    excludes = f'{excludes}, {_SHEET_EXCLUDE_KO}' if excludes else _SHEET_EXCLUDE_KO
        if resolved_lang == 'en':
            if imports and excludes:
                lines.append(f'{token}: use only for {imports}; do not copy {excludes}.')
            elif imports:
                lines.append(f'{token}: use only for {imports}.')
            elif excludes:
                lines.append(f'{token}: do not copy {excludes}.')
            else:
                lines.append(f'{token}.')
        else:
            if imports and excludes:
                lines.append(f'{token}: {imports}에만 사용하고 {excludes}는 가져오지 마라.')
            elif imports:
                lines.append(f'{token}: {imports}에만 사용하라.')
            elif excludes:
                lines.append(f'{token}: {excludes}는 가져오지 마라.')
            else:
                lines.append(f'{token}.')
    return lines


def bind_inline_references(
    text: str,
    side: dict[str, Any],
    refplan: dict[str, Any] | None = None,
    *,
    dialect: str = 'generic',
) -> str:
    """Bind @imageN / <<<image_N>>> / [Image N] / {{node:<id>}} inline next to matching entity labels in prose."""
    binding_syntax = str(side.get('binding_syntax') or '').strip().lower()
    node_map = side.get('canvas_node_map') if isinstance(side.get('canvas_node_map'), dict) else {}
    text_node_ids = {str(x) for x in (side.get('text_context_nodes') or ()) if x}
    use_node_placeholders = binding_syntax == 'dreamina_node' and bool(node_map)
    if not use_node_placeholders and dialect not in ('seedance', 'kling', 'flow_r2v', 'veo', 'omni', 'grok'):
        return text
    if not text.strip():
        return text
    token_style = str(side.get('reference_token_style') or 'compact').strip().lower()
    updated = text
    for item in _collect_image_refs(side, refplan):
        role_str = str(item.get('role') or '')
        if role_str in _TEXT_ROLES:
            continue
        label = str(item.get('label') or '').strip()
        if not label or len(label) < 2:
            continue
        asset_base = str(item.get('asset') or '').split('@', 1)[0].split('#', 1)[0].strip()
        node_id = node_map.get(asset_base) or node_map.get(str(item.get('asset') or '')) or node_map.get(label)
        if use_node_placeholders and node_id:
            if str(node_id) in text_node_ids:
                continue  # Never emit inline {{node:...}} placeholders for Text context nodes
            tok = f'{{{{node:{node_id}}}}}'
        else:
            tok = _bare_token(dialect, item['resolved_slot'], str(item.get('media_kind') or 'image'), token_style=token_style)
        if not tok or tok.lower() in updated.lower():
            continue
        if _CJK_RE.search(label):
            pat = re.compile(
                rf'(?<![A-Za-z0-9\uac00-\ud7a3])({re.escape(label)})'
                r'(?=$|[\s,.;:!?()\[\]{"\'“”‘’}]|'
                r'(?:은|는|이|가|을|를|의|에|에게|께|와|과|도|만|로|으로|로서|로써|부터|까지)(?=$|[\s,.;:!?()]))'
            )
        else:
            pat = re.compile(rf'\b({re.escape(label)})\b', re.I)
        if pat.search(updated):
            updated = pat.sub(rf'\1 ({tok})', updated, count=1)
    return updated
