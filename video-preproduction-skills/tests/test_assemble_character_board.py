import json

import pytest

from assemble_character_board import assemble_board


def _png(path, size, color):
    from PIL import Image
    Image.new('RGB', size, color).save(path)


def _write_manifest(tmp_path, cards):
    manifest = tmp_path / 'board.json'
    manifest.write_text(json.dumps({'columns': 3, 'cards': cards}, ensure_ascii=False), encoding='utf-8')
    return manifest


def test_cast_board_composes_character_cards_and_environment_cards(tmp_path):
    pytest.importorskip('PIL.Image')
    from PIL import Image

    images = tmp_path / 'images'
    images.mkdir()
    for role, color in [('front', 'red'), ('back', 'green'), ('face', 'blue')]:
        _png(images / f'{role}.png', (1024, 1536), color)
    _png(images / 'wheat.png', (1600, 900), 'gold')

    manifest = _write_manifest(tmp_path, [
        {
            'id': 'CHR-01',
            'kind': 'character',
            'label': '주인공 (눈은 초록)',
            'views': [
                {'role': 'face', 'image': 'images/face.png'},
                {'role': 'front', 'image': 'images/front.png'},
                {'role': 'back', 'image': 'images/back.png'},
            ],
        },
        {
            'id': 'CHR-02',
            'state': 'cursed',
            'kind': 'character',
            'label': '친구 · 저주받은 모습 (눈은 노랑)',
            'views': [
                {'role': 'front', 'image': 'images/front.png'},
                {'role': 'back', 'image': 'images/back.png'},
                {'role': 'face', 'image': 'images/face.png'},
            ],
        },
        {
            'id': 'CHR-02',
            'state': 'true',
            'kind': 'character',
            'label': '친구 · 진짜 모습 (눈은 빨강)',
            'views': [
                {'role': 'front', 'image': 'images/front.png'},
                {'role': 'back', 'image': 'images/back.png'},
                {'role': 'face', 'image': 'images/face.png'},
            ],
        },
        {
            'id': 'ENV-01',
            'kind': 'environment',
            'label': '노란 공간: 황금의 밀밭',
            'image': 'images/wheat.png',
        },
    ])
    out = tmp_path / 'REF-CAST-BOARD-01.png'

    data = assemble_board(manifest, out, width=1200)

    assert out.is_file() and out.with_suffix('.cells.json').is_file()
    with Image.open(out) as board:
        assert board.width == 1200
        assert board.height > 500
    assert data['columns'] == 3
    assert len(data['cards']) == 4
    first = data['cards'][0]
    assert [view['role'] for view in first['views']] == ['front', 'back', 'face']
    assert all(len(view['sha256']) == 64 for view in first['views'])
    assert data['cards'][1]['id'] == data['cards'][2]['id'] == 'CHR-02'
    assert data['cards'][1]['state'] == 'cursed'
    assert data['cards'][2]['state'] == 'true'
    assert data['cards'][3]['kind'] == 'environment'
    assert data['cards'][3]['position_px'][1] > first['position_px'][1]
    # 참고 보드처럼 3창은 같은 폭으로 틈 없이 이어지고 그림이 창을 꽉 채운다.
    panes = [view['pane_px'] for view in first['views']]
    assert max(p[2] for p in panes) - min(p[2] for p in panes) <= 2
    assert all(a[0] + a[2] == b[0] for a, b in zip(panes, panes[1:]))
    assert all(view['display_px'] == view['pane_px'][2:] for view in first['views'])
    # 마지막 행이 열 수보다 적으면 스크린샷처럼 가운데 정렬한다.
    env_x = data['cards'][3]['position_px'][0]
    env_w = data['cards'][3]['position_px'][2]
    assert abs((env_x + env_w / 2) - 600) < 2


def test_character_card_requires_front_back_and_face(tmp_path):
    pytest.importorskip('PIL.Image')
    images = tmp_path / 'images'
    images.mkdir()
    _png(images / 'front.png', (1024, 1536), 'red')
    _png(images / 'back.png', (1024, 1536), 'green')
    manifest = _write_manifest(tmp_path, [{
        'id': 'CHR-01',
        'kind': 'character',
        'label': '주인공',
        'views': [
            {'role': 'front', 'image': 'images/front.png'},
            {'role': 'back', 'image': 'images/back.png'},
        ],
    }])
    out = tmp_path / 'REF-CAST-BOARD-01.png'

    with pytest.raises(ValueError, match='front.*back.*face'):
        assemble_board(manifest, out, width=1200)

    assert not out.exists()
    assert not out.with_suffix('.cells.json').exists()


def test_refuses_to_replace_existing_board(tmp_path):
    pytest.importorskip('PIL.Image')
    images = tmp_path / 'images'
    images.mkdir()
    for role in ('front', 'back', 'face'):
        _png(images / f'{role}.png', (1024, 1536), 'red')
    manifest = _write_manifest(tmp_path, [{
        'id': 'CHR-01',
        'kind': 'character',
        'label': '주인공',
        'views': [{'role': role, 'image': f'images/{role}.png'} for role in ('front', 'back', 'face')],
    }])
    out = tmp_path / 'REF-CAST-BOARD-01.png'
    out.write_bytes(b'prior')

    with pytest.raises(ValueError, match='refusing to replace'):
        assemble_board(manifest, out, width=1200)

    assert out.read_bytes() == b'prior'
    assert not out.with_suffix('.cells.json').exists()


def test_strict_fails_on_low_resolution_sources(tmp_path):
    pytest.importorskip('PIL.Image')
    images = tmp_path / 'images'
    images.mkdir()
    for role in ('front', 'back', 'face'):
        _png(images / f'{role}.png', (512, 768), 'red')
    manifest = _write_manifest(tmp_path, [{
        'id': 'CHR-01',
        'kind': 'character',
        'label': '주인공',
        'views': [{'role': role, 'image': f'images/{role}.png'} for role in ('front', 'back', 'face')],
    }])
    out = tmp_path / 'REF-CAST-BOARD-01.png'

    with pytest.raises(ValueError, match='strict'):
        assemble_board(manifest, out, width=1200, strict=True)

    assert not out.exists()
    assert not out.with_suffix('.cells.json').exists()


def test_environment_cards_start_below_characters_even_when_row_has_room(tmp_path):
    pytest.importorskip('PIL.Image')
    for name in ('front', 'back', 'face'):
        _png(tmp_path / f'{name}.png', (1024, 1536), 'red')
    _png(tmp_path / 'wide.png', (1600, 900), 'blue')
    views = [{'role': role, 'image': f'{role}.png'} for role in ('front', 'back', 'face')]
    environment = {'id': 'ENV-01', 'kind': 'environment', 'label': '밀밭', 'image': 'wide.png'}
    manifest = _write_manifest(tmp_path, [
        environment,
        {'id': 'CHR-01', 'kind': 'character', 'label': '주인공', 'views': views},
        {'id': 'CHR-02', 'kind': 'character', 'label': '친구', 'views': views},
    ])

    data = assemble_board(manifest, tmp_path / 'board.png', width=1200)

    env, first, second = (card['position_px'] for card in data['cards'])
    assert first[1] == second[1] < env[1]
    assert abs((env[0] + env[2] / 2) - 600) < 2
