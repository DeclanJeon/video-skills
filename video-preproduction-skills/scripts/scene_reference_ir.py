"""Ledger-backed reference IR for DES-94 production emission.

The scene compiler can discover useful files under ``05_sheet``, but a file
there is only a candidate. Production may use it only when the project ledger
pins the exact current path and bytes. This module performs that resolution
once so the QA VPR, sidecar and refplan can share the same reference facts.
"""
from __future__ import annotations

import json
import re
from hashlib import sha256
from pathlib import Path
from typing import Any

from cp2.prompt_parse import INTERNAL_ID

IMAGE_EXTS = {'.png', '.jpg', '.jpeg', '.webp', '.bmp', '.tif', '.tiff'}
VIDEO_EXTS = {'.mp4', '.mov', '.webm', '.mkv'}
AUDIO_EXTS = {'.wav', '.mp3', '.m4a', '.aac', '.flac', '.ogg'}

ROLE_CONTRACTS: dict[str, dict[str, Any]] = {
    'CHR': {
        'role': 'identity_ref',
        'imports': ['identity', 'face', 'material'],
        'excludes': ['costume', 'pose', 'background', 'text'],
        'fallback_label': 'character reference',
        'section': 'anchor',
    },
    'WRD': {
        'role': 'costume_ref',
        'imports': ['costume', 'material'],
        'excludes': ['identity', 'face', 'pose', 'background', 'text'],
        'fallback_label': 'costume reference',
        'section': 'prompt',
    },
    'LOC': {
        'role': 'location_ref',
        'imports': ['background', 'lighting', 'color'],
        'excludes': ['identity', 'face', 'costume', 'text'],
        'fallback_label': 'location reference',
        'section': None,
    },
    'SET': {
        'role': 'set_ref',
        'imports': ['background', 'lighting', 'color'],
        'excludes': ['identity', 'face', 'costume', 'text'],
        'fallback_label': 'set reference',
        'section': None,
    },
    'PRP': {
        'role': 'prop_state',
        'imports': ['prop_state', 'material'],
        'excludes': ['identity', 'face', 'background', 'text'],
        'fallback_label': 'prop reference',
        'section': None,
    },
}
PANEL_CONTRACT: dict[str, Any] = {
    'role': 'storyboard_ref',
    'imports': ['composition', 'camera_motion', 'lighting'],
    'excludes': ['identity', 'face', 'costume', 'color', 'material', 'text'],
    'fallback_label': 'storyboard panel',
    'section': None,
}


def _rel(path: str) -> str:
    return str(path or '').strip().replace('\\', '/').lstrip('./')


def _sha_file(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def _kind(path: str) -> str:
    ext = Path(path).suffix.lower()
    if ext in VIDEO_EXTS:
        return 'video'
    if ext in AUDIO_EXTS:
        return 'audio'
    return 'image'


def _load_artifacts(root: Path) -> dict[str, dict[str, Any]]:
    path = root / 'ledger.json'
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        return {}
    out: dict[str, dict[str, Any]] = {}
    for artifact, versions in (data.get('artifacts') or {}).items():
        if not isinstance(versions, list):
            continue
        rows = [v for v in versions if isinstance(v, dict)]
        current = next((v for v in reversed(rows) if v.get('status') == 'current'), None)
        latest = rows[-1] if rows else None
        out[str(artifact)] = {'versions': rows, 'current': current, 'latest': latest}
    return out


def _pin(artifact: str, version: dict[str, Any]) -> str:
    return f'{artifact}@v{version.get("version")}'


def _current_by_path(artifacts: dict[str, dict[str, Any]]) -> dict[str, list[tuple[str, dict[str, Any]]]]:
    out: dict[str, list[tuple[str, dict[str, Any]]]] = {}
    for artifact, entry in artifacts.items():
        current = entry.get('current')
        if not current:
            continue
        path = _rel(str(current.get('path') or ''))
        if path:
            out.setdefault(path, []).append((artifact, current))
    return out


def _candidates(path: str) -> list[str]:
    stem = Path(path).stem
    values = [stem]
    if not stem.startswith('REF-'):
        values.insert(0, f'REF-{stem}')
    return list(dict.fromkeys(values))


def _resolve(root: Path, rel_path: str, artifacts: dict[str, dict[str, Any]]) -> tuple[dict[str, Any] | None, str | None]:
    path = _rel(rel_path)
    file = root / path
    stem = Path(path).stem or path
    if not file.is_file():
        return None, f'{stem}: reference file missing at {path}'

    by_path = _current_by_path(artifacts).get(path, [])
    if len(by_path) > 1:
        names = ', '.join(sorted(a for a, _ in by_path))
        return None, f'{stem}: ambiguous ledger registrations for {path}: {names}'

    if len(by_path) == 1:
        artifact, current = by_path[0]
    else:
        existing = [c for c in _candidates(path) if c in artifacts]
        if not existing:
            return None, f'{stem}: not registered as a ledger-current reference artifact'
        if len(existing) > 1:
            return None, f'{stem}: ambiguous artifact ids {", ".join(existing)}'
        artifact = existing[0]
        current = artifacts[artifact].get('current')
        if not current:
            return None, f'{artifact}: no current registration (missing, stale or superseded)'
        registered_path = _rel(str(current.get('path') or ''))
        if registered_path != path:
            return None, f'{artifact}: path mismatch (ledger {registered_path or "<missing>"}, compiler selected {path})'

    registered_sha = str(current.get('sha256') or '').strip().lower()
    actual_sha = _sha_file(file)
    if not registered_sha:
        return None, f'{artifact}: ledger registration has no sha256 pin'
    if registered_sha != actual_sha:
        return None, f'{artifact}: sha256 mismatch for {path}'
    return {
        'artifact': artifact,
        'asset': _pin(artifact, current),
        'path': path,
        'sha256': actual_sha,
    }, None


def _prefix(ident: str) -> str:
    for prefix in ('CHR', 'WRD', 'LOC', 'SET', 'PRP'):
        if ident.startswith(f'{prefix}-'):
            return prefix
    return ''


def _is_panel(ident: str) -> bool:
    return bool(re.search(r'(?:^|[-_])P\d+$', ident)) or bool(re.match(r'^S\d+-.+', ident))


def _title(root: Path, ident: str) -> str:
    path = root / '02_bible' / f'{ident}.md'
    if not path.is_file():
        return ''
    text = path.read_text(encoding='utf-8', errors='ignore')
    match = re.search(r'(?m)^#\s+\S+\s*[—-]\s*([^(\n]+)', text)
    if not match:
        return ''
    label = ' '.join(match.group(1).split()).strip(' -—:')
    if not label or INTERNAL_ID.search(label):
        return ''
    return label


def _unique_label(base: str, used: set[str]) -> str:
    base = ' '.join(base.split()) or 'reference'
    label = base
    index = 2
    while label.lower() in used or INTERNAL_ID.search(label):
        label = f'{base} reference {index}'
        index += 1
    used.add(label.lower())
    return label


def _design_pin(artifacts: dict[str, dict[str, Any]], ident: str, section: str | None) -> tuple[str, str | None]:
    current = (artifacts.get(ident) or {}).get('current')
    if not current:
        warning = f'{ident}: design artifact is not ledger-current; production canonical pinning is incomplete'
        return ident, warning
    pin = _pin(ident, current)
    return f'{pin}#{section}' if section else pin, None


def _sheet_design(rows: list[dict[str, Any]], artifacts: dict[str, dict[str, Any]]) -> tuple[str, str | None]:
    sheet = next((str(r.get('sheet') or '').strip().split('@', 1)[0] for r in rows if str(r.get('sheet') or '').strip()), 'SHT-01')
    return _design_pin(artifacts, sheet, None)


def build_reference_ir(root: Path, clip: dict[str, Any], rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[str], list[str]]:
    """Resolve selected scene references to exact ledger-current assets.

    Returns ``(reference_ir, warnings, errors)``. Any resolution error makes the
    IR empty: callers must not emit a partial production reference contract.
    """
    root = Path(root)
    artifacts = _load_artifacts(root)
    warnings: list[str] = []
    errors: list[str] = []
    resolved: list[dict[str, Any]] = []
    used_labels: set[str] = set()
    panel_count = 0

    for item in clip.get('refs') or []:
        rel_path = _rel(str(item.get('path') or ''))
        ident = str(item.get('id') or '').strip()
        meta, error = _resolve(root, rel_path, artifacts)
        if error or meta is None:
            errors.append(error or f'{ident or rel_path}: reference resolution returned no metadata')
            continue

        prefix = _prefix(ident)
        panel = not prefix and _is_panel(ident)
        contract = PANEL_CONTRACT if panel else ROLE_CONTRACTS.get(prefix)
        if not contract:
            errors.append(f'{ident or rel_path}: cannot map reference to a controlled production role')
            continue

        if panel:
            panel_count += 1
            base_label = f'{(PANEL_CONTRACT["fallback_label"])} {panel_count}'
            design, warning = _sheet_design(rows, artifacts)
            subject = None
        else:
            base_label = _title(root, ident) or str(contract['fallback_label'])
            design, warning = _design_pin(artifacts, ident, contract.get('section'))
            subject = ident
        if warning and warning not in warnings:
            warnings.append(warning)

        resolved.append({
            **meta,
            'kind': _kind(rel_path),
            'role': contract['role'],
            'label': _unique_label(base_label, used_labels),
            'imports': list(contract['imports']),
            'excludes': list(contract['excludes']),
            'design': design,
            'subject': subject,
        })

    if errors:
        return [], warnings, errors

    counts: dict[str, int] = {}
    for ref in resolved:
        kind = ref['kind']
        counts[kind] = counts.get(kind, 0) + 1
        ref['slot_index'] = counts[kind]
    return resolved, warnings, []
