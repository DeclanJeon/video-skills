"""Extraction regressions; synthetic pixels prove order/IDs only, not story quality."""
# Provenance: contents-production-skills@fcb657e video-production-assets/scripts/test_split_storyboard.py (blob 0f3fb9034d912f4e18c4196c88df49d04ad79397)
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from split_storyboard import split_storyboard

SPLIT_CLI = Path(__file__).resolve().parents[1] / 'scripts' / 'split_storyboard.py'


def sheet(path, w, h, colors, boxes):
    """Paint a sheet with flat color regions for the given crop boxes."""
    im = Image.new('RGB', (w, h), (0, 0, 0))
    for color, (l, t, r, b) in zip(colors, boxes):
        for x in range(l, r):
            for y in range(t, b):
                im.putpixel((x, y), color)
    im.save(path)


def project(**kw):
    p = {
        'schema_version': '2.0',
        'project_id': 'test',
        'scenes': [{'id': 'S01', 'purpose': 'x'}],
        'characters': [{'id': 'CHR-01', 'locked_traits': 't'}],
        'audio_cues': [{'id': 'VOC-01', 'start_s': 0, 'end_s': 2, 'layer': 'voice'}],
        'cuts': [
            {
                'id': 'S01-C01',
                'scene_id': 'S01',
                'character_ids': ['CHR-01'],
                'beat_ids': ['B01'],
                'audio_cue_ids': ['VOC-01'],
            },
            {
                'id': 'S01-C02',
                'scene_id': 'S01',
                'character_ids': [],
                'beat_ids': ['B02'],
                'audio_cue_ids': [],
            },
        ],
        'asset_registry': [],
        'storyboard': {
            'synopsis_artifact_id': 'SYN',
            'beats': [{'id': 'B01'}, {'id': 'B02'}],
            'panels': [
                {
                    'id': 'S01-C01-P1',
                    'cut_id': 'S01-C01',
                    'source_sheet_asset_id': 'SHT-01',
                    'crop_box': [0, 0, 2, 2],
                    'image_asset_id': 'REF-01',
                },
                {
                    'id': 'S01-C02-P1',
                    'cut_id': 'S01-C02',
                    'image_asset_id': 'REF-01',
                },
            ],
        },
    }
    p.update(kw)
    return p


class SplitTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        (self.base / 'SHT-01.png').parent.mkdir(parents=True, exist_ok=True)
        sheet(self.base / 'SHT-01.png', 4, 2, [(255, 0, 0), (0, 255, 0)],
              [[0, 0, 2, 2], [2, 0, 4, 2]])
        sheet(self.base / 'clean1.png', 3, 3, [(0, 0, 255)], [[0, 0, 3, 3]])

    def tearDown(self):
        self.temp.cleanup()

    def ready_project(self):
        p = project()
        p['asset_registry'] = [
            {'id': 'SHT-01', 'kind': 'storyboard-sheet', 'version': '1',
             'status': 'verified', 'path': 'SHT-01.png'},
            {'id': 'REF-01', 'kind': 'panel', 'version': '1',
             'status': 'available', 'path': 'clean1.png'},
        ]
        return p

    def out(self, name='cuts'):
        return self.base / name

    def test_pixels_order_and_manifest(self):
        manifest = split_storyboard(self.ready_project(), self.base, self.out())
        files = sorted(f.name for f in self.out().iterdir())
        self.assertEqual(files, ['0001_S01-C01-P1.png', '0002_S01-C02-P1.png', 'split-manifest.json'])
        self.assertEqual(Image.open(self.out() / '0001_S01-C01-P1.png').getpixel((0, 0)), (255, 0, 0))
        self.assertEqual(Image.open(self.out() / '0002_S01-C02-P1.png').getpixel((0, 0)), (0, 0, 255))
        first, second = manifest['entries']
        self.assertEqual(first['sha256'],
                         hashlib.sha256((self.out() / '0001_S01-C01-P1.png').read_bytes()).hexdigest())
        self.assertEqual(first['cut_id'], 'S01-C01')
        self.assertEqual(first['beat_ids'], ['B01'])
        self.assertEqual(first['character_ids'], ['CHR-01'])
        self.assertEqual(first['audio_cue_ids'], ['VOC-01'])
        self.assertEqual(first['source_asset_id'], 'SHT-01')
        self.assertEqual(first['crop_box'], [0, 0, 2, 2])
        self.assertEqual(second['source_asset_id'], 'REF-01')
        self.assertEqual(second['sha256'],
                         hashlib.sha256((self.out() / '0002_S01-C02-P1.png').read_bytes()).hexdigest())
        # Clean cut pixels are preserved through PNG reencode.
        with Image.open(self.out() / '0002_S01-C02-P1.png') as out_im, \
                Image.open(self.base / 'clean1.png') as source_im:
            self.assertEqual((out_im.mode, out_im.size, out_im.tobytes()),
                             (source_im.mode, source_im.size, source_im.tobytes()))
        on_disk = json.loads((self.out() / 'split-manifest.json').read_text(encoding='utf-8'))
        self.assertEqual(on_disk, manifest)

    def test_second_crop_from_same_sheet(self):
        p = self.ready_project()
        p['storyboard']['panels'] = [
            {'id': 'S01-C01-P1', 'cut_id': 'S01-C01', 'source_sheet_asset_id': 'SHT-01',
             'crop_box': [0, 0, 2, 2]},
            {'id': 'S01-C01-P2', 'cut_id': 'S01-C01', 'source_sheet_asset_id': 'SHT-01',
             'crop_box': [2, 0, 4, 2]},
        ]
        split_storyboard(p, self.base, self.out())
        self.assertEqual(Image.open(self.out() / '0002_S01-C01-P2.png').getpixel((0, 0)), (0, 255, 0))

    def test_preflight_rejects_and_writes_nothing(self):
        cases = [
            ('overlap', lambda p: p['storyboard']['panels'].append(
                {'id': 'S01-C01-P3', 'cut_id': 'S01-C01', 'source_sheet_asset_id': 'SHT-01',
                 'crop_box': [1, 0, 3, 2]})),
            ('out of bounds', lambda p: p['storyboard']['panels'][0].update(crop_box=[0, 0, 9, 2])),
            ('inverted', lambda p: p['storyboard']['panels'][0].update(crop_box=[2, 0, 0, 2])),
            ('empty', lambda p: p['storyboard']['panels'][0].update(crop_box=[0, 0, 0, 2])),
            ('float crop', lambda p: p['storyboard']['panels'][0].update(crop_box=[0, 0, 1.5, 2])),
            ('bool crop', lambda p: p['storyboard']['panels'][0].update(crop_box=[0, 0, True, 2])),
            ('box without sheet', lambda p: p['storyboard']['panels'][0].pop('source_sheet_asset_id')),
            ('unknown sheet', lambda p: p['storyboard']['panels'][0].update(source_sheet_asset_id='NOPE')),
            ('planned sheet', lambda p: p['asset_registry'][0].update(status='planned')),
            ('missing file', lambda p: p['asset_registry'][1].update(path='gone.png')),
            ('unknown image', lambda p: p['storyboard']['panels'][1].update(image_asset_id='NOPE')),
            ('unsafe id', lambda p: p['storyboard']['panels'][0].update(id='../evil')),
            ('unknown cut', lambda p: p['storyboard']['panels'][0].update(cut_id='S99-C99')),
            ('unknown beat', lambda p: p['cuts'][0].update(beat_ids=['B99'])),
            ('escape path', lambda p: p['asset_registry'][1].update(path='../out.png')),
            ('absolute path', lambda p: p['asset_registry'][1].update(path=str(self.base / 'clean1.png'))),
            ('not object', lambda p: p['storyboard'].update(panels='x')),
            ('duplicate id', lambda p: p['storyboard']['panels'].append(
                dict(p['storyboard']['panels'][0]))),
        ]
        for n, (name, change) in enumerate(cases):
            with self.subTest(name=name):
                p = self.ready_project()
                change(p)
                with self.assertRaises(ValueError, msg=name):
                    split_storyboard(p, self.base, self.out(f'cuts{n}'))
                self.assertFalse(self.out(f'cuts{n}').exists(), name)

    def test_existing_output_refused(self):
        self.out().mkdir()
        with self.assertRaises(ValueError):
            split_storyboard(self.ready_project(), self.base, self.out())
        self.assertEqual(list(self.out().iterdir()), [])

    def test_collects_errors_before_output(self):
        p = self.ready_project()
        p['storyboard']['panels'][0].update(crop_box=[0, 0, 9, 2])
        p['storyboard']['panels'][1].update(image_asset_id='NOPE')
        with self.assertRaises(ValueError) as cm:
            split_storyboard(p, self.base, self.out())
        self.assertIn('outside image', str(cm.exception))
        self.assertIn('unknown image_asset_id', str(cm.exception))
        self.assertFalse(self.out().exists())

    def test_repeated_run_refuses(self):
        p = self.ready_project()
        split_storyboard(p, self.base, self.out())
        with self.assertRaises(ValueError):
            split_storyboard(p, self.base, self.out())
        files = sorted(f.name for f in self.out().iterdir())
        self.assertEqual(files, ['0001_S01-C01-P1.png', '0002_S01-C02-P1.png', 'split-manifest.json'])

    def test_project_not_mutated(self):
        p = self.ready_project()
        frozen = json.loads(json.dumps(p))
        split_storyboard(p, self.base, self.out())
        self.assertEqual(p, frozen)

    def test_clean_jpeg_reencoded_to_real_png(self):
        Image.new('RGB', (3, 3), (0, 0, 255)).save(self.base / 'clean.jpg')
        with Image.open(self.base / 'clean.jpg') as src:
            source_pixels = (src.mode, src.size, src.tobytes())
        p = self.ready_project()
        p['asset_registry'][1].update(path='clean.jpg')
        manifest = split_storyboard(p, self.base, self.out())
        out = self.out() / '0002_S01-C02-P1.png'
        with Image.open(out) as im:
            self.assertEqual(im.format, 'PNG')
            self.assertEqual((im.mode, im.size, im.tobytes()), source_pixels)
        self.assertEqual(manifest['entries'][1]['sha256'],
                         hashlib.sha256(out.read_bytes()).hexdigest())

    def test_duplicate_panel_id_rejected_case_insensitive(self):
        p = self.ready_project()
        p['storyboard']['panels'][1].update(id='s01-c01-p1')
        with self.assertRaises(ValueError) as cm:
            split_storyboard(p, self.base, self.out())
        self.assertIn('duplicate', str(cm.exception))
        self.assertFalse(self.out().exists())

    def test_empty_panels_rejected(self):
        p = self.ready_project()
        p['storyboard']['panels'] = []
        with self.assertRaises(ValueError):
            split_storyboard(p, self.base, self.out())

    def test_truncated_image_body_rejected(self):
        data = (self.base / 'clean1.png').read_bytes()
        (self.base / 'broken.png').write_bytes(data[:len(data) // 2])
        p = self.ready_project()
        p['asset_registry'][1].update(path='broken.png')
        with self.assertRaises(ValueError):
            split_storyboard(p, self.base, self.out())
        self.assertFalse(self.out().exists())

    def test_malformed_ids_and_tables_no_crash(self):
        p = self.ready_project()
        p['storyboard']['panels'][0].update(id=['S01-C01-P1'], cut_id=['S01-C01'])
        p['asset_registry'].append({'id': ['BAD'], 'status': 'available', 'path': 'x.png'})
        p['cuts'][0].update(beat_ids=[['B01']], audio_cue_ids='not-a-list',
                            character_ids=[{'id': 'CHR-01'}])
        p['storyboard']['beats'].append({'id': ['X']})
        with self.assertRaises(ValueError) as cm:
            split_storyboard(p, self.base, self.out())
        self.assertIn('unsafe panel id', str(cm.exception))
        self.assertFalse(self.out().exists())


def produced_sheet(path, size, pixels, panel_ids, bounds, bands,
                   traceability=None, source_sha256=None, index=1, count=1):
    """Write a PNG that mimics a produced SHT-nn storyboard sheet: flat pixel
    regions at recorded bounds plus storyboard_sheet.* text metadata."""
    from PIL import PngImagePlugin
    im = Image.new('RGB', size, (0, 0, 0))
    for color, box in pixels:
        for x in range(box[0], box[2]):
            for y in range(box[1], box[3]):
                im.putpixel((x, y), color)
    meta = PngImagePlugin.PngInfo()
    meta.add_text('storyboard_sheet.panel_ids', ','.join(panel_ids))
    meta.add_text('storyboard_sheet.panel_bounds',
                  json.dumps([{'panel_id': p, 'bounds': b}
                              for p, b in zip(panel_ids, bounds)]))
    meta.add_text('storyboard_sheet.scene_bounds', json.dumps(bands))
    meta.add_text('storyboard_sheet.panel_traceability',
                  json.dumps(traceability or [{'panel_id': p} for p in panel_ids]))
    meta.add_text('storyboard_sheet.source_sha256', json.dumps(source_sha256 or {}))
    meta.add_text('storyboard_sheet.sheet_index', str(index))
    meta.add_text('storyboard_sheet.sheet_count', str(count))
    im.save(path, pnginfo=meta)


class SheetModeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def proj(self):
        p = project()
        p['scenes'].append({'id': 'S02', 'purpose': 'y'})
        p['cuts'][1].update(id='S02-C01', scene_id='S02')
        p['storyboard']['panels'][1].update(id='S02-C01-P1', cut_id='S02-C01')
        sources = [('SHT-01', 'source-sheet.png', (10, 20, 30)),
                   ('REF-01', 'source-clean.png', (40, 50, 60))]
        for aid, name, color in sources:
            Image.new('RGB', (3, 3), color).save(self.base / name)
            path = self.base / name
            p['asset_registry'].append({
                'id': aid, 'kind': 'image', 'version': '1', 'status': 'available',
                'path': name, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
        return p

    def provenance(self, p, panel_ids):
        panels = {row['id']: row for row in p['storyboard']['panels']}
        cuts = {row['id']: row for row in p['cuts']}
        assets = {row['id']: row for row in p['asset_registry']}
        rows, hashes = [], {}
        for panel_id in panel_ids:
            panel = panels[panel_id]
            source_id = panel.get('source_sheet_asset_id') or panel.get('image_asset_id')
            source = assets[source_id]
            hashes[source_id] = source['sha256']
            rows.append({'panel_id': panel_id, 'source_asset_id': source_id,
                         'source_asset_version': source['version'],
                         'source_sha256': source['sha256'],
                         'cut_id': panel['cut_id'],
                         'scene_id': cuts[panel['cut_id']]['scene_id'],
                         'asset_version_refs': panel.get('asset_version_refs', {})})
        return rows, hashes

    def out(self, name='cuts'):
        return self.base / name

    def test_extracts_clean_panels_scene_dirs_and_overviews(self):
        p = self.proj()
        trace, hashes = self.provenance(p, ['S01-C01-P1'])
        produced_sheet(self.base / 'SHT-01.png', (20, 10),
                       [((255, 0, 0), [2, 2, 6, 6])],
                       ['S01-C01-P1'], [[2, 2, 6, 6]],
                       [{'scene_id': 'S01', 'bounds': [1, 1, 19, 9]}],
                       traceability=trace, source_sha256=hashes)
        trace, hashes = self.provenance(p, ['S02-C01-P1'])
        produced_sheet(self.base / 'SHT-02.png', (20, 10),
                       [((0, 255, 0), [3, 1, 7, 5])],
                       ['S02-C01-P1'], [[3, 1, 7, 5]],
                       [{'scene_id': 'S02', 'bounds': [1, 0, 19, 8]}],
                       traceability=trace, source_sha256=hashes, index=2, count=2)
        manifest = split_storyboard(p, self.base, self.out(),
                                    sheets=['SHT-01.png', 'SHT-02.png'])
        # Clean panel images are real recorded-bounds crops.
        p1 = Image.open(self.out() / 'scenes/S01/panels/0001_S01-C01-P1.png')
        self.assertEqual(p1.size, (4, 4))
        self.assertEqual(p1.getpixel((0, 0)), (255, 0, 0))
        p2 = Image.open(self.out() / 'scenes/S02/panels/0002_S02-C01-P1.png')
        self.assertEqual(p2.getpixel((0, 0)), (0, 255, 0))
        # Scene overview exists per scene and carries only its own band.
        o1 = Image.open(self.out() / 'scenes/S01/S01.png')
        self.assertEqual(o1.size, (18, 8))
        colors = {c for _, c in o1.getcolors(o1.width * o1.height)}
        self.assertIn((255, 0, 0), colors)
        self.assertNotIn((0, 255, 0), colors)
        # Manifest: exact paths, indices, checksums, sheet provenance.
        e1, e2 = manifest['entries']
        self.assertEqual(e1['file'], 'scenes/S01/panels/0001_S01-C01-P1.png')
        self.assertEqual((e1['panel_id'], e1['cut_id'], e1['scene_id']),
                         ('S01-C01-P1', 'S01-C01', 'S01'))
        self.assertEqual(e1['bounds'], [2, 2, 6, 6])
        self.assertEqual(e2['scene_id'], 'S02')
        self.assertEqual(e2['sheet_path'], 'SHT-02.png')
        self.assertEqual(e2['sheet_index'], 2)
        self.assertEqual(e1['sha256'],
                         hashlib.sha256((self.out() / e1['file']).read_bytes()).hexdigest())
        scenes = {s['scene_id']: s for s in manifest['scenes']}
        self.assertEqual(set(scenes), {'S01', 'S02'})
        self.assertEqual(scenes['S02']['panel_ids'], ['S02-C01-P1'])
        self.assertEqual([s['sheet_index'] for s in manifest['sheets']], [1, 2])
        on_disk = json.loads((self.out() / 'split-manifest.json').read_text())
        self.assertEqual(on_disk, manifest)

    def test_cli_sheet_mode_round_trip(self):
        p = self.proj()
        trace, hashes = self.provenance(p, ['S01-C01-P1'])
        produced_sheet(self.base / 'SHT-01.png', (20, 10),
                       [((255, 0, 0), [2, 2, 6, 6])],
                       ['S01-C01-P1'], [[2, 2, 6, 6]],
                       [{'scene_id': 'S01', 'bounds': [1, 1, 19, 9]}],
                       traceability=trace, source_sha256=hashes)
        trace, hashes = self.provenance(p, ['S02-C01-P1'])
        produced_sheet(self.base / 'SHT-02.png', (20, 10),
                       [((0, 255, 0), [3, 1, 7, 5])],
                       ['S02-C01-P1'], [[3, 1, 7, 5]],
                       [{'scene_id': 'S02', 'bounds': [1, 0, 19, 8]}],
                       traceability=trace, source_sha256=hashes, index=2, count=2)
        proj_path = self.base / 'project.json'
        proj_path.write_text(json.dumps(p), encoding='utf-8')
        run = subprocess.run(
            [sys.executable, str(SPLIT_CLI), str(proj_path),
             '--base-dir', str(self.base), '--output', str(self.out()),
             '--sheet', 'SHT-01.png', '--sheet', 'SHT-02.png'],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        payload = json.loads(run.stdout)
        self.assertTrue(payload['ok'])
        self.assertEqual(payload['files'], 2)
        self.assertEqual(payload['scenes'], 2)

    def test_missing_recorded_bounds_rejected_no_output(self):
        Image.new('RGB', (20, 10), (0, 0, 0)).save(self.base / 'plain.png')
        Image.new('RGB', (20, 10), (0, 0, 0)).save(self.base / 'plain2.png')
        with self.assertRaises(ValueError):
            split_storyboard(self.proj(), self.base, self.out(),
                             sheets=['plain.png', 'plain2.png'])
        self.assertFalse(self.out().exists())

    def test_coverage_mismatch_rejected_no_output(self):
        produced_sheet(self.base / 'only.png', (20, 10),
                       [((255, 0, 0), [2, 2, 6, 6])],
                       ['S01-C01-P1'], [[2, 2, 6, 6]],
                       [{'scene_id': 'S01', 'bounds': [1, 1, 19, 9]}])
        with self.assertRaisesRegex(ValueError, 'coverage'):
            split_storyboard(self.proj(), self.base, self.out(),
                             sheets=['only.png'])
        self.assertFalse(self.out().exists())

    def test_corrupt_second_sheet_leaves_no_partial_output(self):
        produced_sheet(self.base / 'good.png', (20, 10),
                       [((255, 0, 0), [2, 2, 6, 6])],
                       ['S01-C01-P1'], [[2, 2, 6, 6]],
                       [{'scene_id': 'S01', 'bounds': [1, 1, 19, 9]}])
        (self.base / 'bad.png').write_bytes(b'not an image')
        with self.assertRaises(ValueError):
            split_storyboard(self.proj(), self.base, self.out(),
                             sheets=['good.png', 'bad.png'])
        self.assertFalse(self.out().exists())
        self.assertEqual([f for f in self.base.iterdir()
                          if f.name.startswith('.cuts')], [])

    def test_existing_output_refused(self):
        self.out().mkdir()
        produced_sheet(self.base / 'SHT-01.png', (20, 10), [], ['S01-C01-P1'], [],
                       [{'scene_id': 'S01', 'bounds': [0, 0, 1, 1]}])
        with self.assertRaisesRegex(ValueError, 'already exists'):
            split_storyboard(self.proj(), self.base, self.out(), sheets=['SHT-01.png'])

    def test_sheet_output_cannot_escape_project_root(self):
        outside = self.base.parent / (self.base.name + '-escaped')
        with self.assertRaisesRegex(ValueError, 'inside'):
            split_storyboard(self.proj(), self.base, outside, sheets=['SHT-01.png'])
        self.assertFalse(outside.exists())

    def test_scene_id_cannot_escape_extraction_directory(self):
        p = self.proj()
        p['cuts'][0]['scene_id'] = '../../escape'
        produced_sheet(self.base / 'sheet.png', (20, 10),
                       [((255, 0, 0), [2, 2, 6, 6]), ((0, 255, 0), [10, 2, 14, 6])],
                       ['S01-C01-P1', 'S02-C01-P1'], [[2, 2, 6, 6], [10, 2, 14, 6]],
                       [{'scene_id': '../../escape', 'bounds': [1, 1, 7, 9]},
                        {'scene_id': 'S02', 'bounds': [9, 1, 19, 9]}])
        with self.assertRaisesRegex(ValueError, 'unsafe scene_id'):
            split_storyboard(p, self.base, self.out(), sheets=['sheet.png'])
        self.assertFalse(self.out().exists())

    def test_source_version_drift_blocks_extraction(self):
        p = self.proj()
        p['asset_registry'].append({'id': 'SOURCE', 'version': '2', 'sha256': 'current'})
        produced_sheet(self.base / 'sheet.png', (20, 10),
                       [((255, 0, 0), [2, 2, 6, 6]), ((0, 255, 0), [10, 2, 14, 6])],
                       ['S01-C01-P1', 'S02-C01-P1'], [[2, 2, 6, 6], [10, 2, 14, 6]],
                       [{'scene_id': 'S01', 'bounds': [1, 1, 7, 9]},
                        {'scene_id': 'S02', 'bounds': [9, 1, 19, 9]}],
                       traceability=[{'panel_id': 'S01-C01-P1', 'source_asset_id': 'SOURCE',
                                      'source_asset_version': '1'},
                                     {'panel_id': 'S02-C01-P1'}])
        with self.assertRaisesRegex(ValueError, 'changed since'):
            split_storyboard(p, self.base, self.out(), sheets=['sheet.png'])
        self.assertFalse(self.out().exists())

    def test_wrong_canonical_source_asset_rejected_before_extraction(self):
        p = self.proj()
        trace, hashes = self.provenance(p, ['S02-C01-P1'])
        trace[0]['panel_id'] = 'S01-C01-P1'
        produced_sheet(self.base / 'wrong.png', (20, 10),
                       [((255, 0, 0), [2, 2, 6, 6])],
                       ['S01-C01-P1'], [[2, 2, 6, 6]],
                       [{'scene_id': 'S01', 'bounds': [1, 1, 19, 9]}],
                       traceability=trace, source_sha256=hashes)
        with self.assertRaisesRegex(ValueError, 'source asset does not match canonical'):
            split_storyboard(p, self.base, self.out(), sheets=['wrong.png'])
        self.assertFalse(self.out().exists())

    def test_missing_source_traceability_is_rejected_before_extraction(self):
        p = self.proj()
        produced_sheet(self.base / 'missing-trace.png', (20, 10),
                       [((255, 0, 0), [2, 2, 6, 6])],
                       ['S01-C01-P1'], [[2, 2, 6, 6]],
                       [{'scene_id': 'S01', 'bounds': [1, 1, 19, 9]}])
        with self.assertRaisesRegex(ValueError, 'source asset version/hash changed'):
            split_storyboard(p, self.base, self.out(), sheets=['missing-trace.png'])
        self.assertFalse(self.out().exists())

    def test_forged_sheet_source_and_panel_pins_are_rejected(self):
        cases = [
            ('source_asset_id', 'REF-01', None, 'sheet source asset does not match canonical'),
            ('source_sha256', '0' * 64, None, 'source asset version/hash changed'),
            ('cut_id', 'S02-C01', None, 'cut/scene provenance does not match'),
            ('scene_id', 'S02', None, 'cut/scene provenance does not match'),
            ('asset_version_refs', {'REF-01': '2'}, {'REF-01': '1'},
             'sheet asset version pins do not match canonical'),
        ]
        for field, value, canonical_pins, diagnostic in cases:
            with self.subTest(field=field):
                p = self.proj()
                if canonical_pins is not None:
                    p['storyboard']['panels'][0]['asset_version_refs'] = canonical_pins
                trace, hashes = self.provenance(p, ['S01-C01-P1'])
                trace[0][field] = value
                produced_sheet(self.base / f'{field}.png', (20, 10),
                               [((255, 0, 0), [2, 2, 6, 6])],
                               ['S01-C01-P1'], [[2, 2, 6, 6]],
                               [{'scene_id': 'S01', 'bounds': [1, 1, 19, 9]}],
                               traceability=trace, source_sha256=hashes)
                with self.assertRaisesRegex(ValueError, diagnostic):
                    split_storyboard(p, self.base, self.out(), sheets=[f'{field}.png'])
                self.assertFalse(self.out().exists())

    def test_overlapping_scene_bands_are_rejected_with_disjoint_panel_bounds(self):
        p = self.proj()
        trace, hashes = self.provenance(p, ['S01-C01-P1', 'S02-C01-P1'])
        produced_sheet(self.base / 'overlapping-bands.png', (14, 14),
                       [((255, 0, 0), [2, 2, 4, 4]), ((0, 255, 0), [8, 8, 10, 10])],
                       ['S01-C01-P1', 'S02-C01-P1'], [[2, 2, 4, 4], [8, 8, 10, 10]],
                       [{'scene_id': 'S01', 'bounds': [1, 1, 12, 12]},
                        {'scene_id': 'S02', 'bounds': [1, 1, 12, 12]}],
                       traceability=trace, source_sha256=hashes)
        with self.assertRaisesRegex(ValueError, 'bounds overlap'):
            split_storyboard(p, self.base, self.out(), sheets=['overlapping-bands.png'])
        self.assertFalse(self.out().exists())

    def test_overlapping_panel_bounds_are_rejected_before_extraction(self):
        p = self.proj()
        p['cuts'][1]['scene_id'] = 'S01'
        trace, hashes = self.provenance(p, ['S01-C01-P1', 'S02-C01-P1'])
        produced_sheet(self.base / 'overlap.png', (14, 14),
                       [((255, 0, 0), [2, 2, 8, 8]), ((0, 255, 0), [5, 5, 10, 10])],
                       ['S01-C01-P1', 'S02-C01-P1'], [[2, 2, 8, 8], [5, 5, 10, 10]],
                       [{'scene_id': 'S01', 'bounds': [1, 1, 12, 12]},
                        {'scene_id': 'S02', 'bounds': [12, 1, 14, 12]}],
                       traceability=trace, source_sha256=hashes)
        with self.assertRaisesRegex(ValueError, 'bounds overlap'):
            split_storyboard(p, self.base, self.out(), sheets=['overlap.png'])
        self.assertFalse(self.out().exists())


if __name__ == '__main__':
    unittest.main()
