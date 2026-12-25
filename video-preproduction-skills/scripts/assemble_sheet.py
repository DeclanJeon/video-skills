#!/usr/bin/env python3
"""Assemble existing panel PNGs in cut-index order; never generates panels.

납품 화면비와 패널 해상도를 시트 단계에서 확인하기 위해 다음을 지원한다.
- `--cell-aspect`: 셀 비율(예: `9:16`, `1:1`, `16:9`, `auto`=패널 실제 비율). 기본 `3:2`.
- `--captions`: 캡션 여러 개(`id,time,hold,aspect,scale,dialogue,camera`)를 줄 단위로 표기.
- 셀 기하 기록: `SHT-01.cells.json`에 원본 px·표시 px·배율·경고를 남긴다.
- `--strict`: 경고(1.5배 초과 업스케일, 너무 작은 표시 크기)가 있으면 실패 처리.
"""
import argparse
import csv
import sys
from hashlib import sha256
import json
from html import escape
from pathlib import Path
import re

from cp2.ids import parse_cut

CAPTIONS = ('id', 'time', 'hold', 'aspect', 'scale', 'dialogue', 'camera', 'emotion')
MIN_DISPLAY_WIDTH = 240     # A4/PDF 검토에서 패널이 읽히는 최소 표시 폭(px)
MAX_UPSCALE_WARN = 1.5      # 이보다 크게 확대해 쓰면 가독성 확인 대상


sys.path.insert(0, str(Path(__file__).resolve().parent))
from consistency_sources import sheet_row_hash  # noqa: E402

def parse_aspect(text: str) -> float | None:
    """'9:16' → 0.5625. 'auto'면 None(패널 실제 비율)."""
    if text in ('auto', '', None):
        return None
    match = re.fullmatch(r'\s*(\d+(?:\.\d+)?)\s*:\s*(\d+(?:\.\d+)?)\s*', str(text))
    if not match:
        raise ValueError(f'bad aspect: {text}')
    width, height = float(match.group(1)), float(match.group(2))
    if width <= 0 or height <= 0:
        raise ValueError(f'bad aspect: {text}')
    return width / height


CAPTION_FONTS = ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
                 "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
                 "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
                 "/System/Library/Fonts/AppleSDGothicNeo.ttc", "C:/Windows/Fonts/malgun.ttf")


def caption_font(size: int = 11):
    """A font with Hangul; PIL's built-in bitmap font draws every Korean caption as empty boxes."""
    from PIL import ImageFont

    for path in CAPTION_FONTS:
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    raise ValueError("no Korean font for sheet captions; install Noto Sans CJK or NanumGothic")


def _cell_caption(row: dict, panel: str, name: str) -> str:
    if name == 'id':
        return panel
    if name == 'time':
        return f'{row.get("t_start", "")}–{row.get("t_end", "")} s'
    if name == 'hold':
        try:
            hold = float(row.get('t_end') or 0) - float(row.get('t_start') or 0)
            return f'hold {hold:.1f}s'
        except (TypeError, ValueError):
            return 'hold ?'
    if name == 'dialogue':
        return row.get('dialogue', '') or ''
    if name == 'camera':
        return row.get('camera', '') or ''
    if name == 'emotion':
        return row.get('emotion_tag', '') or ''
    if name == 'aspect':
        return row.get('aspect', '') or ''
    if name == 'scale':
        return row.get('panel_scale', '') or ''
    return ''


def assemble(index: Path, images: Path, out: Path, cols: int, rows: int, caption: str = 'id',
             cell_aspect: str = '3:2', cell_width: int = 320, captions: str = '',
             strict: bool = False) -> list[dict]:
    if not 1 <= cols <= 8 or not 1 <= rows <= 8 or cols * rows > 8:
        raise ValueError('one sheet must contain at most eight cells')
    legend = [name.strip() for name in (captions or caption).split(',') if name.strip()]
    if not legend or any(name not in CAPTIONS for name in legend):
        raise ValueError(f'unsupported caption: {legend}; allowed {list(CAPTIONS)}')
    if out.suffix.lower() != '.png':
        raise ValueError('expected PNG output and a supported caption')
    if not 160 <= cell_width <= 1200:
        raise ValueError('cell width must be 160..1200 px')
    ratio = parse_aspect(cell_aspect)
    cell_h = round(cell_width / ratio) if ratio else None
    images = images.resolve(strict=True)
    cells = []
    used = set()
    with index.open(newline='', encoding='utf-8-sig') as stream:
        for row in csv.DictReader(stream):
            cut = row['cut']
            if parse_cut(cut)[2] is not None:
                raise ValueError(f'expected cut, not segment: {cut}')
            for entry in row['panels'].split(';'):
                panel = entry.strip()
                if re.fullmatch(r'P[1-9][0-9]*', panel):
                    panel = f'{cut}-{panel}'
                if not re.fullmatch(rf'{re.escape(cut)}-P[1-9][0-9]*', panel) or panel in used:
                    raise ValueError(f'invalid or duplicate panel: {panel}')
                used.add(panel)
                file = (images / f'{panel}.png').resolve()
                if not file.is_relative_to(images) or not file.is_file():
                    raise ValueError(f'missing PNG: {panel}')
                lines = [text for text in (_cell_caption(row, panel, name) for name in legend) if text]
                cells.append(dict(cell=f'cell-{len(cells)+1:02}', panel=panel, image=str(file),
                                  sha256=sha256(file.read_bytes()).hexdigest(), row_sha256=sheet_row_hash(row),
                                  caption=' | '.join(lines), captions=lines,
                                  source_aspect=row.get('aspect') or '',
                                  crop=(row.get('crop') or '').strip()))
    if not cells or len(cells) > cols*rows:
        raise ValueError('split panel index into nonempty sheets of the requested capacity')
    sidecar = out.with_suffix('.cells.json')
    html_path = out.with_suffix('.html')
    if any(path.exists() or path.is_symlink() for path in (out, html_path, sidecar)):
        raise ValueError('refusing to replace or reuse an existing sheet or mapping')
    data_warnings: list[dict] = []
    try:
        from PIL import Image, ImageDraw, ImageOps
    except ImportError:
        target = html_path
        figures = ''.join(f'<figure><img src="{escape(Path(c["image"]).as_uri(), quote=True)}" '
                          f'alt="{escape(c["panel"])}"><figcaption>{escape(c["caption"])}</figcaption></figure>'
                          for c in cells)
        target.write_text(
            '<!doctype html><meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            '<style>\n'
            f'main {{ display: grid; grid-template-columns: repeat({cols}, 1fr); }}\n'
            'img { max-width: 100%; }\n'
            'figcaption { overflow-wrap: anywhere; }\n'
            '@media (max-width: 40rem) {\n'
            '  body { margin: 1rem; }\n'
            '  main { grid-template-columns: minmax(0, 1fr); gap: 1rem; }\n'
            '  figure { margin: 0; }\n'
            '}\n'
            f'</style><main>{figures}</main>',
            encoding='utf-8',
        )
    else:
        target = out
        heights = []
        for cell in cells:
            with Image.open(cell['image']) as source:
                heights.append(source.height / source.width if source.width else 0)
        if cell_h is None:  # auto: 셀 높이는 가장 세로가 긴 패널에 맞춘다
            cell_h = round(cell_width * max(heights)) if heights else 210
        caption_lines = max(1, len(legend))
        footer = 12 + 14 * caption_lines
        # 1단계: 기하·경고를 먼저 계산한다(경고로 실패하면 시트를 남기지 않는다).
        for cell in cells:
            with Image.open(cell['image']) as source:
                if source.format != 'PNG':
                    raise ValueError(f'not a PNG: {cell["panel"]}')
                cell['source_px'] = [source.width, source.height]
                available = (cell_width-16, cell_h-8)
                scale = min(available[0]/source.width, available[1]/source.height)
                cell['scale'] = round(scale, 4)
                view = ImageOps.contain(source.convert('RGB'), available)
                cell['display_px'] = [view.width, view.height]
            target_w = 1920 if cell['source_px'][0] > cell['source_px'][1] else 1080
            cell['upscale_to_target_delivery'] = round(target_w / cell['source_px'][0], 3) \
                if cell['source_px'][0] else 0
            warnings = []
            if cell['display_px'][0] < MIN_DISPLAY_WIDTH:
                warnings.append(f'display_width<{MIN_DISPLAY_WIDTH}px')
            if cell['upscale_to_target_delivery'] > MAX_UPSCALE_WARN:
                warnings.append(f'upscale_gt_{MAX_UPSCALE_WARN}x')
            cell['warnings'] = warnings
        data_warnings = [{'panel': c['panel'], 'warnings': c['warnings']} for c in cells if c['warnings']]
    if strict and data_warnings:
        raise ValueError(f'sheet warnings with --strict: {data_warnings[:3]}')
    if target.suffix.lower() == '.png' and cells and 'display_px' in cells[0]:
        # 2단계: 통과한 기하로 시트를 그린다.
        sheet = Image.new('RGB', (cols*cell_width, rows*(cell_h+footer)), '#171717')
        draw = ImageDraw.Draw(sheet)
        font = caption_font()
        for n, cell in enumerate(cells):
            x = (n % cols)*cell_width
            y = (n // cols)*(cell_h+footer)
            with Image.open(cell['image']) as source:
                view = ImageOps.contain(source.convert('RGB'), (cell_width-16, cell_h-8))
            sheet.paste(view, (x+8, y+4))
            for line, text in enumerate(cell['captions'] or [cell['caption']]):
                draw.text((x+8, y+cell_h+4 + line*14), text[:45], fill='white', font=font)
        sheet.save(target)
    sidecar.write_text(json.dumps({'sheet': target.name, 'sheet_sha256': sha256(target.read_bytes()).hexdigest(),
                                   'cell_aspect': cell_aspect,
                                   'cell_px': [cell_width, cell_h], 'cols': cols, 'rows': rows,
                                   'warnings': data_warnings, 'cells': cells},
                                  ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    return cells


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('index', 'images', 'out'):
        p.add_argument(f'--{name}', type=Path, required=True)
    p.add_argument('--cols', type=int, default=4)
    p.add_argument('--rows', type=int, default=2)
    p.add_argument('--caption', choices=CAPTIONS, default='id')
    p.add_argument('--captions', default='', help='여러 캡션을 쉼표로: id,hold,aspect,scale')
    p.add_argument('--cell-aspect', default='3:2', help='셀 비율 9:16 | 1:1 | 16:9 | 3:2 | auto')
    p.add_argument('--cell-width', type=int, default=320, help='셀 폭(px), 기본 320')
    p.add_argument('--strict', action='store_true', help='업스케일 경고 등이 있으면 실패')
    args = p.parse_args()
    try:
        assemble(args.index, args.images, args.out, args.cols, args.rows, args.caption,
                 args.cell_aspect, args.cell_width, args.captions, args.strict)
    except (OSError, ValueError, KeyError) as error:
        p.error(str(error))
    data = json.loads(args.out.with_suffix('.cells.json').read_text(encoding='utf-8'))
    print(f'{data["sheet"]}: {len(data["cells"])} cells ({Path(data["sheet"]).suffix[1:]}, '
          f'{data["cell_aspect"]})')
    for item in data.get('warnings') or []:
        print(f'  경고 {item["panel"]}: {", ".join(item["warnings"])}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
