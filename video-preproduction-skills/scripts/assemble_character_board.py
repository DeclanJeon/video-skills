#!/usr/bin/env python3
"""Assemble a review character/space reference board from approved individual images.

This script never generates or edits the source references. It composes already
approved per-view PNGs into one user-facing board and writes a `.cells.json`
sidecar mapping every visible card/view back to its source file and SHA-256.

Manifest shape:

```json
{
  "columns": 3,
  "cards": [
    {"id": "CHR-01", "kind": "character", "state": "base", "label": "주인공 (눈은 초록)",
     "views": [
       {"role": "front", "image": "front.png"},
       {"role": "back", "image": "back.png"},
       {"role": "face", "image": "face.png"}
     ]},
    {"id": "ENV-01", "kind": "environment", "label": "노란 공간: 황금의 밀밭",
     "image": "wheat.png"}
  ]
}
```

Character cards require `front`, `back`, and `face` close-up roles. Additional
approved views may follow them, but the first three panes remain the canonical
review order. Labels are drawn by this assembler, never by an image model.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

REQUIRED_CHARACTER_ROLES = ('front', 'back', 'face')
ENVIRONMENT_KINDS = {'environment', 'location', 'space'}
ROLE_ALIASES = {
    'closeup': 'face',
    'close_up': 'face',
    'portrait': 'face',
    'wide': 'wide',
}
IMAGE_SUFFIXES = {'.png', '.jpg', '.jpeg'}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def _role(text: str) -> str:
    role = re.sub(r'[^a-z0-9]+', '_', str(text).strip().lower()).strip('_')
    return ROLE_ALIASES.get(role, role)


def _resolve_image(manifest: Path, value: str) -> Path:
    if not value or not str(value).strip():
        raise ValueError('image path must be nonempty')
    path = (manifest.parent / str(value)).resolve()
    if not path.is_file():
        raise ValueError(f'missing image: {value}')
    if path.suffix.lower() not in IMAGE_SUFFIXES:
        raise ValueError(f'unsupported image suffix: {path.name}')
    return path


def _load_manifest(path: Path) -> tuple[dict, list[dict]]:
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except json.JSONDecodeError as error:
        raise ValueError(f'bad manifest JSON: {error}') from error
    if not isinstance(data, dict) or not isinstance(data.get('cards'), list) or not data['cards']:
        raise ValueError('manifest requires a nonempty cards list')
    ids = set()
    cards = []
    for number, raw in enumerate(data['cards'], 1):
        if not isinstance(raw, dict):
            raise ValueError(f'card {number} must be an object')
        card_id = str(raw.get('id') or '').strip()
        label = str(raw.get('label') or '').strip()
        kind = str(raw.get('kind') or 'character').strip().lower()
        state = str(raw.get('state') or '').strip()
        if not card_id or not label:
            raise ValueError(f'card {number} requires id and label')
        key = (card_id, state)
        if key in ids:
            suffix = f' state {state}' if state else ''
            raise ValueError(f'duplicate card id: {card_id}{suffix}')
        ids.add(key)
        if kind in ENVIRONMENT_KINDS:
            kind = 'environment'
        elif kind != 'character':
            raise ValueError(f'unsupported card kind for {card_id}: {kind}')
        card = {'id': card_id, 'kind': kind, 'label': label, 'state': state}
        if kind == 'character':
            raw_views = raw.get('views')
            if not isinstance(raw_views, list) or not raw_views:
                raise ValueError(f'{card_id} requires views')
            by_role = {}
            order = []
            for item in raw_views:
                if not isinstance(item, dict):
                    raise ValueError(f'{card_id} view must be an object')
                role = _role(item.get('role') or '')
                if not role:
                    raise ValueError(f'{card_id} has a view without role')
                if role in by_role:
                    raise ValueError(f'{card_id} duplicates view role: {role}')
                by_role[role] = {
                    'role': role,
                    'path': _resolve_image(path, str(item.get('image') or '')),
                }
                order.append(role)
            missing = [role for role in REQUIRED_CHARACTER_ROLES if role not in by_role]
            if missing:
                raise ValueError(
                    f'{card_id} character card requires front, back, face views; missing {missing}'
                )
            canonical = list(REQUIRED_CHARACTER_ROLES)
            canonical.extend(role for role in order if role not in canonical)
            card['views'] = [by_role[role] for role in canonical]
        else:
            image = raw.get('image')
            if image:
                view = {'role': 'wide', 'path': _resolve_image(path, str(image))}
            else:
                raw_views = raw.get('views')
                if not isinstance(raw_views, list) or len(raw_views) != 1 or not isinstance(raw_views[0], dict):
                    raise ValueError(f'{card_id} environment card requires image or exactly one view')
                view = {
                    'role': _role(raw_views[0].get('role') or 'wide') or 'wide',
                    'path': _resolve_image(path, str(raw_views[0].get('image') or '')),
                }
            card['views'] = [view]
        cards.append(card)
    return data, cards


def _font(size: int):
    from PIL import ImageFont
    candidates = (
        '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc',
        '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
        '/usr/share/fonts/truetype/nanum/NanumGothic.ttf',
        '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
    )
    for candidate in candidates:
        if Path(candidate).is_file():
            try:
                return ImageFont.truetype(candidate, size=size)
            except OSError:
                pass
    return ImageFont.load_default()


def _fit_text(draw, text: str, font, width: int) -> str:
    if draw.textlength(text, font=font) <= width:
        return text
    ellipsis = '…'
    while text and draw.textlength(text + ellipsis, font=font) > width:
        text = text[:-1]
    return text.rstrip() + ellipsis


def _view_warnings(path: Path, width: int, height: int, kind: str) -> list[str]:
    warnings = []
    if width < 1024:
        warnings.append('source_width<1024px')
    if path.suffix.lower() != '.png':
        warnings.append('source_not_png')
    if kind == 'environment' and width and height:
        target = 16 / 9
        actual = width / height
        if abs(actual - target) / target > 0.08:
            warnings.append('environment_aspect_not_16_9')
    return warnings


def assemble_board(manifest: Path, out: Path, width: int | None = None,
                   columns: int | None = None, strict: bool = False) -> dict:
    """Compose the board and return its machine-readable mapping."""
    manifest = manifest.resolve()
    if not manifest.is_file():
        raise ValueError(f'missing manifest: {manifest}')
    out = out.resolve()
    if out.suffix.lower() != '.png':
        raise ValueError('expected PNG output')
    sidecar = out.with_suffix('.cells.json')
    if out.exists() or out.is_symlink() or sidecar.exists() or sidecar.is_symlink():
        raise ValueError('refusing to replace or reuse an existing board or mapping')
    data, cards = _load_manifest(manifest)
    width = int(width or data.get('width') or 2048)
    columns = int(columns or data.get('columns') or 3)
    if not 800 <= width <= 4096:
        raise ValueError('board width must be 800..4096 px')
    if not 1 <= columns <= 4:
        raise ValueError('columns must be 1..4')

    try:
        from PIL import Image, ImageDraw, ImageOps
    except ImportError as error:
        raise ValueError('Pillow is required for character board assembly') from error

    margin = max(24, round(width * 0.018))
    gap = max(16, round(width * 0.010))
    label_h = max(30, round(width * 0.022))
    card_w = (width - 2 * margin - (columns - 1) * gap) // columns
    if card_w < 180:
        raise ValueError('cards would be too narrow; reduce columns or increase width')
    body_h = round(card_w * 9 / 16)
    row_h = label_h + body_h
    rows = [group[start:start + columns]
            for group in ([card for card in cards if card['kind'] == kind]
                          for kind in ('character', 'environment'))
            for start in range(0, len(group), columns)]
    height = margin * 2 + len(rows) * row_h + (len(rows) - 1) * gap
    background = str(data.get('background') or '#f4f1e8')
    pane_background = str(data.get('card_background') or '#e9e9e7')
    font = _font(max(18, round(width * 0.012)))

    # Measure and validate all sources before writing anything.
    all_warnings = []
    for row, column, card in ((row, column, card) for row, group in enumerate(rows)
                              for column, card in enumerate(group)):
        row_width = len(rows[row]) * card_w + (len(rows[row]) - 1) * gap
        x = (width - row_width) // 2 + column * (card_w + gap)
        y = margin + row * (row_h + gap)
        card['position_px'] = [x, y, card_w, row_h]
        card['body_px'] = [x, y + label_h, card_w, body_h]
        card_warnings = []
        for view in card['views']:
            with Image.open(view['path']) as source:
                view['source_px'] = [source.width, source.height]
            view['sha256'] = _sha256(view['path'])
            warnings = _view_warnings(view['path'], *view['source_px'], card['kind'])
            if warnings:
                card_warnings.append({'id': card['id'], 'role': view['role'], 'warnings': warnings})
        card['warnings'] = card_warnings
        all_warnings.extend(card_warnings)
    if strict and all_warnings:
        raise ValueError(f'board warnings with --strict: {all_warnings[:3]}')

    board = Image.new('RGB', (width, height), background)
    draw = ImageDraw.Draw(board)
    for card in cards:
        x, y, current_card_w, _ = card['position_px']
        body_x, body_y, body_w, current_body_h = card['body_px']
        draw.text((x, y + 2), _fit_text(draw, card['label'], font, current_card_w),
                  fill='#151515', font=font)
        views = card['views']
        if card['kind'] == 'environment':
            view = views[0]
            draw.rectangle((body_x, body_y, body_x + body_w, body_y + current_body_h),
                           fill=pane_background)
            view['pane_px'] = [body_x, body_y, body_w, current_body_h]
            with Image.open(view['path']) as source:
                fitted = ImageOps.contain(source.convert('RGB'), (body_w, current_body_h))
            px = body_x + (body_w - fitted.width) // 2
            py = body_y + (current_body_h - fitted.height) // 2
            board.paste(fitted, (px, py))
            view['display_px'] = [fitted.width, fitted.height]
            view['position_px'] = [px, py, fitted.width, fitted.height]
            continue

        # 참고 보드처럼 같은 폭의 창을 틈 없이 붙이고 중앙 크롭으로 꽉 채운다.
        pane_w = current_card_w // len(views)
        widths = [pane_w] * len(views)
        widths[-1] = current_card_w - pane_w * (len(views) - 1)
        if min(widths) < 48:
            raise ValueError(f'{card["id"]} has too many views for the card width')
        pane_x = body_x
        for view, view_w in zip(views, widths):
            with Image.open(view['path']) as source:
                fitted = ImageOps.fit(source.convert('RGB'), (view_w, current_body_h))
            board.paste(fitted, (pane_x, body_y))
            view['pane_px'] = view['position_px'] = [pane_x, body_y, view_w, current_body_h]
            view['display_px'] = [view_w, current_body_h]
            pane_x += view_w

    board.save(out)
    result = {
        'sheet': out.name,
        'kind': 'cast_reference_board',
        'width': width,
        'height': height,
        'columns': columns,
        'background': background,
        'manifest': str(manifest),
        'warnings': all_warnings,
        'cards': [],
    }
    for card in cards:
        result['cards'].append({
            'id': card['id'],
            'state': card['state'],
            'kind': card['kind'],
            'label': card['label'],
            'position_px': card['position_px'],
            'body_px': card['body_px'],
            'warnings': card['warnings'],
            'views': [
                {
                    'role': view['role'],
                    'image': str(view['path']),
                    'sha256': view['sha256'],
                    'source_px': view['source_px'],
                    'display_px': view['display_px'],
                    'pane_px': view['pane_px'],
                    'position_px': view['position_px'],
                }
                for view in card['views']
            ],
        })
    sidecar.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True, help='board manifest JSON')
    parser.add_argument('--out', type=Path, required=True, help='output PNG path')
    parser.add_argument('--width', type=int, default=None, help='board width, default manifest or 2048')
    parser.add_argument('--columns', type=int, default=None, help='card columns, default manifest or 3')
    parser.add_argument('--strict', action='store_true', help='fail when source-quality warnings exist')
    args = parser.parse_args()
    try:
        data = assemble_board(args.manifest, args.out, width=args.width,
                              columns=args.columns, strict=args.strict)
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))
    print(f'{data["sheet"]}: {len(data["cards"])} cards, {data["width"]}x{data["height"]}')
    for item in data.get('warnings') or []:
        print(f'  경고 {item["id"]}/{item["role"]}: {", ".join(item["warnings"])}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
