# /// script
# requires-python = ">=3.12"
# dependencies = ["Pillow"]
# ///
"""웹툰 회차 이미지 코퍼스를 전수 측정한다(스킬 계약 검증용).

사용 예:
    python3 scripts/analyze_webtoon_corpus.py \
        --root ~/Documents/웹소설/archive/toon-11toon-3878/images \
        --out /tmp/webtoon-corpus.json

측정 항목: 크기·화면비·업스케일 배율, 밝기·대비, 잉크/여백 비율(글자·말풍선 밀도 추정),
dHash 지각 해시(중복·연속 컷 판정), 회차별 통계.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from PIL import Image, ImageFilter, ImageStat

TARGET_WIDTH = 1080      # 9:16 납품 기준
TARGET_HEIGHT = 1920
DHASH_SIZE = 8
NEAR_DUP_DISTANCE = 5


def dhash(image: Image.Image) -> int:
    """그레이스케일 8x8 차분 해시(64bit). 유사 이미지 판정에 쓴다."""
    small = image.convert('L').resize((DHASH_SIZE + 1, DHASH_SIZE), Image.LANCZOS)
    data = small.tobytes()  # PIL 12+: getdata 대신 바이트로 읽는다
    stride = DHASH_SIZE + 1
    bits = 0
    for row in range(DHASH_SIZE):
        base = row * stride
        for col in range(DHASH_SIZE):
            bits = (bits << 1) | (1 if data[base + col] > data[base + col + 1] else 0)
    return bits


def hamming(a: int, b: int) -> int:
    return (a ^ b).bit_count()


def measure(path: Path) -> dict:
    with Image.open(path) as raw:
        width, height = raw.size  # draft() 전에 원본 해상도를 먼저 읽는다
        raw.draft('RGB', (640, 640))  # 큰 파일은 축소 디코드
        image = raw.convert('RGB')
    gray = image.convert('L')
    stat = ImageStat.Stat(gray)
    small = gray.resize((max(1, width // 4), max(1, height // 4)), Image.LANCZOS)
    edges = small.filter(ImageFilter.FIND_EDGES)
    edge_pixels = edges.tobytes()
    pixels = small.tobytes()
    total = len(pixels) or 1
    ink = sum(1 for value in pixels if value < 96) / total
    paper = sum(1 for value in pixels if value > 232) / total
    edge = sum(1 for value in edge_pixels if value > 40) / total
    palette = image.resize((48, 48), Image.LANCZOS).convert('RGB')
    color_count = len(palette.getcolors(65536) or [])
    return {
        'path': str(path),
        'bytes': path.stat().st_size,
        'width': width,
        'height': height,
        'aspect': round(width / height, 4) if height else 0,
        'mean': round(stat.mean[0], 2),
        'std': round(stat.stddev[0], 2),
        'ink': round(ink, 4),
        'paper': round(paper, 4),
        'edge': round(edge, 4),
        'colors': color_count,
        'dhash': dhash(image),
        'upscale_to_1080': round(TARGET_WIDTH / width, 3) if width else 0,
    }


def uncover_height(width: int) -> int:
    """9:16 폭을 꽉 채우면 화면에 담기는 세로 픽셀 수(잘림 판단용)."""
    return round(TARGET_HEIGHT * width / TARGET_WIDTH) if width else 0


def summarise(rows: list[dict]) -> dict:
    by_episode: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        by_episode[Path(row['path']).parent.name].append(row)

    widths = Counter(row['width'] for row in rows)
    heights = Counter(row['height'] for row in rows)
    aspects = [row['aspect'] for row in rows]
    upscales = [row['upscale_to_1080'] for row in rows]

    near_dups = 0
    dup_examples: list[dict] = []
    for name, items in by_episode.items():
        for index in range(len(items) - 1):
            distance = hamming(items[index]['dhash'], items[index + 1]['dhash'])
            if distance <= NEAR_DUP_DISTANCE:
                near_dups += 1
                if len(dup_examples) < 5:
                    dup_examples.append({'episode': name, 'left': Path(items[index]['path']).name,
                                         'right': Path(items[index + 1]['path']).name,
                                         'distance': distance})

    def quota(flag) -> tuple[int, float]:
        hits = [row for row in rows if flag(row)]
        return len(hits), round(len(hits) / len(rows) * 100, 2)

    text_heavy = quota(lambda r: r['ink'] > 0.30 or (r['paper'] > 0.55 and r['edge'] > 0.06))
    soft_upscale = quota(lambda r: r['upscale_to_1080'] > 1.5)
    cropped = quota(lambda r: uncover_height(r['width']) < r['height'])

    episodes = []
    for name, items in sorted(by_episode.items()):
        sizes = Counter((row['width'], row['height']) for row in items)
        episodes.append({
            'episode': name,
            'pages': len(items),
            'median_width': sorted(row['width'] for row in items)[len(items) // 2],
            'median_height': sorted(row['height'] for row in items)[len(items) // 2],
            'distinct_sizes': len(sizes),
            'upscale_to_1080': round(TARGET_WIDTH / sizes.most_common(1)[0][0][0], 3),
            'text_heavy_pages': sum(1 for row in items if row['ink'] > 0.30),
            'near_dup_pairs': sum(1 for index in range(len(items) - 1)
                                  if hamming(items[index]['dhash'], items[index + 1]['dhash']) <= NEAR_DUP_DISTANCE),
        })

    return {
        'images': len(rows),
        'episodes': len(episodes),
        'total_bytes': sum(row['bytes'] for row in rows),
        'width_top': widths.most_common(5),
        'height_top': heights.most_common(5),
        'aspect': {'min': min(aspects), 'max': max(aspects),
                   'median': sorted(aspects)[len(aspects) // 2]},
        'upscale': {'min': min(upscales), 'max': max(upscales),
                    'median': sorted(upscales)[len(upscales) // 2],
                    'over_1_5x': soft_upscale},
        'text_heavy': text_heavy,
        'cropped_when_filling_width': cropped,
        'near_duplicate_pairs': near_dups,
        'near_duplicate_examples': dup_examples,
        'episodes_table': episodes,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description='웹툰 코퍼스 전수 측정')
    parser.add_argument('--root', type=Path, required=True, help='images/<회차>/ 폴더들의 상위 경로')
    parser.add_argument('--out', type=Path, help='결과 JSON 경로')
    parser.add_argument('--limit', type=int, help='앞에서부터 N장만(빠른 점검)')
    args = parser.parse_args()

    files = sorted(p for p in args.root.rglob('*')
                   if p.suffix.lower() in {'.jpg', '.jpeg', '.png', '.webp', '.gif'})
    if args.limit:
        files = files[:args.limit]
    rows = []
    for index, path in enumerate(files, 1):
        try:
            rows.append(measure(path))
        except Exception as error:  # 깨진 파일은 건너뛰고 보고한다
            print(f'실패 {path}: {error}')
        if index % 500 == 0:
            print(f'  {index}/{len(files)}', flush=True)

    report = summarise(rows)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps({'summary': report, 'images': rows},
                                       ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=1)[:4000])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
