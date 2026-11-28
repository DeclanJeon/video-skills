"""Synthetic sequence/storyboard fixture builders in DES-03 vocabulary.
# Provenance: contents-production-skills@fcb657e video-production-assets/scripts/sequence_test_fixture.py (blob 0957d62ed77e964cb094b0fde46b44631ad98511) + test_validate_storyboard.py (blob 362bb056272eab110434a5d2644490b940b86076) + sequence_context.py (blob 5e30926fe4bbce64222a225baba4d36845f17054)

These synthetic fixtures validate data/evidence gates and rhythm math only;
they are never perceptual or artistic approval of media.
"""
from __future__ import annotations

import copy
import hashlib
from pathlib import Path
from PIL import Image

from sequence_contract import FORMAT, frame_at, parse_fps

RHYTHM_VALID = {
    'intent': 'test intent',
    'curve': [
        {
            'id': 'RB01',
            'beat_ids': ['B01'],
            'shot_ids': ['S01-C01'],
            'energy': 2,
            'cadence': 'steady',
            'planned_duration_s': 2.0,
            'cut_out_phase': 'settle',
            'exit_handle_frames': 0,
            'reason': 'test reason',
        },
        {
            'id': 'RB02',
            'beat_ids': ['B02', 'B03'],
            'shot_ids': ['S01-C02'],
            'energy': 4,
            'cadence': 'peak',
            'planned_duration_s': 2.0,
            'cut_out_phase': 'impact',
            'exit_handle_frames': 2,
            'reason': 'test reason',
        },
    ],
}


def project():
    return {
        'schema_version': '1.1',
        'project_id': 'PRJ-test',
        'version': '1',
        'aspect_ratio': '16:9',
        'target_duration_s': 2,
        'fps': 24,
        'audio_mode': 'no_audio',
        'scenes': [{'id': 'S01', 'purpose': 'show sum'}],
        'characters': [],
        'shots': [
            {
                'id': 'S01-C01',
                'scene_id': 'S01',
                'character_ids': [],
                'start_s': 0,
                'end_s': 2,
                'source_duration_s': 2,
                'source_duration_status': 'estimated',
                'purpose': 'show',
                'start_state': '2 + 3',
                'end_state': '5',
            }
        ],
        'claims': [],
        'artifacts': [
            {
                'id': 'CNT',
                'type': 'plan',
                'version': '1',
                'status': 'draft',
                'dependencies': [],
                'dependency_versions': {},
            }
        ],
        'asset_registry': [],
        'audio_cues': [],
        'captions': [],
        'issues': [],
        'delivery_spec': {},
        'delivery_checks': [],
    }


def shot(
    shot_id,
    start,
    end,
    beats,
    chars=(),
    speech=(),
    cues=(),
    start_state='test state',
    end_state='test end state',
):
    return {
        'id': shot_id,
        'scene_id': 'S01',
        'character_ids': list(chars),
        'start_s': start,
        'end_s': end,
        'source_duration_s': end - start,
        'source_duration_status': 'estimated',
        'purpose': 'test purpose',
        'start_state': start_state,
        'end_state': end_state,
        'beat_ids': list(beats),
        'camera': {
            'shot_size': 'medium',
            'angle': 'eye level',
            'framing': 'center',
            'movement': 'static',
            'start': 'test framing start',
            'end': 'test framing end',
        },
        'spatial': {'mode': 'not_applicable', 'reason': 'no numeric spatial requirement'},
        'vfx': {'enabled': False, 'description': 'no vfx'},
        'speech': list(speech),
        'audio_cue_ids': list(cues),
    }


def panel(panel_id, shot_id, frame, role, image, beats=(), characters=(), cues=(), speech=()):
    return {
        'id': panel_id,
        'shot_id': shot_id,
        'frame_time_s': frame,
        'role': role,
        'beat_ids': list(beats),
        'visible_character_ids': list(characters),
        'audio_cue_ids': list(cues),
        'speech_ids': list(speech),
        'visual_action': 'test action',
        'reveals': 'test reveal',
        'withholds': 'none',
        'continuity': 'test continuity',
        'image_asset_id': image,
    }


def board():
    """A complete valid DES-03 production board: 2 cuts (S01-C01, S01-C02), 3 beats, 24 fps."""
    p = project()
    p['audio_mode'] = 'dialogue'
    p['target_duration_s'] = 4
    p['characters'] = [{'id': 'CHR-01', 'locked_traits': {'trait': 'test fixture'}}]
    p['artifacts'] = [
        {
            'id': 'CNT',
            'type': 'plan',
            'version': '1',
            'status': 'draft',
            'dependencies': [],
            'dependency_versions': {},
        },
        {
            'id': 'SYN',
            'type': 'synopsis',
            'version': '1',
            'status': 'approved',
            'approval': {'by': 'test user', 'at': '2026-10-04', 'evidence': 'test approval record'},
            'dependencies': [],
            'dependency_versions': {},
        },
        {
            'id': 'VOC-01',
            'type': 'voice_profile',
            'version': '1',
            'status': 'draft',
            'dependencies': [],
            'dependency_versions': {},
        },
    ]
    p['audio_cues'] = [{'id': 'MUS-01', 'start_s': 0, 'end_s': 4, 'layer': 'music'}]
    p['asset_registry'] = [
        {'id': aid, 'kind': 'image', 'version': '1', 'status': 'planned'}
        for aid in ('REF-01', 'REF-02', 'REF-03', 'REF-04', 'REF-05')
    ]
    p['shots'] = [
        shot(
            'S01-C01',
            0,
            2,
            ('B01',),
            chars=('CHR-01',),
            cues=('MUS-01',),
            speech=(
                {
                    'id': 'D001',
                    'kind': 'dialogue',
                    'character_id': 'CHR-01',
                    'text': 'test line',
                    'start_s': 0,
                    'end_s': 1,
                    'voice_artifact_id': 'VOC-01',
                    'lip_sync': 'required',
                    'performance': 'flat',
                },
            ),
        ),
        shot(
            'S01-C02',
            2,
            4,
            ('B02', 'B03'),
            cues=('MUS-01',),
            speech=(
                {
                    'id': 'D002',
                    'kind': 'narration',
                    'character_id': None,
                    'text': 'test narration',
                    'start_s': 2,
                    'end_s': 3,
                    'voice_artifact_id': 'VOC-01',
                    'lip_sync': 'not_applicable',
                    'performance': 'calm',
                },
            ),
        ),
    ]
    p['storyboard'] = {
        'synopsis_artifact_id': 'SYN',
        'beats': [
            {
                'id': b,
                'synopsis_locator': f'paragraph {i + 1}',
                'event': f'test event {i + 1}',
                'emotion': f'test emotion {i + 1}',
            }
            for i, b in enumerate(('B01', 'B02', 'B03'))
        ],
        'panels': [
            panel('S01-C01-P1', 'S01-C01', 0, 'start', 'REF-01'),
            panel('S01-C01-P2', 'S01-C01', 47 / 24, 'end', 'REF-02'),
            panel('S01-C02-P1', 'S01-C02', 2, 'start', 'REF-03'),
            panel('S01-C02-P2', 'S01-C02', 3, 'action_peak', 'REF-04'),
            panel('S01-C02-P3', 'S01-C02', 95 / 24, 'end', 'REF-05'),
        ],
    }
    panel_links = {
        'S01-C01-P1': (('B01',), ('CHR-01',), ('MUS-01',), ('D001',)),
        'S01-C01-P2': (('B01',), ('CHR-01',), ('MUS-01',), ()),
        'S01-C02-P1': (('B02',), (), ('MUS-01',), ('D002',)),
        'S01-C02-P2': (('B02',), (), ('MUS-01',), ()),
        'S01-C02-P3': (('B03',), (), ('MUS-01',), ()),
    }
    for pn in p['storyboard']['panels']:
        pn['beat_ids'], pn['visible_character_ids'], pn['audio_cue_ids'], pn['speech_ids'] = (
            list(values) for values in panel_links[pn['id']]
        )
    return p


def with_rhythm(p, rhythm):
    p = copy.deepcopy(p)
    p['storyboard']['rhythm'] = copy.deepcopy(rhythm)
    return p


def check(target, kind, observed, method='frame_step'):
    return {
        'target': target,
        'kind': kind,
        'status': 'pass',
        'method': method,
        'evidence_asset_id': 'EVIDENCE',
        'observed_asset_ids': observed,
        'asset_versions': {aid: '1' for aid in observed},
        'observation': 'synthetic observation for testing record validation only',
    }


def _bootstrap_projection(p):
    fps = parse_fps(p['fps'])
    shots = sorted(p['shots'], key=lambda s: s['start_s'])
    storyboard = p.get('storyboard', {})
    panels = storyboard.get('panels', [])
    beats = {b['id']: b for b in storyboard.get('beats', [])}
    cuts, links, requirements = [], [], []
    for s in shots:
        start, end = frame_at(s['start_s'], fps), frame_at(s['end_s'], fps)
        sid = s['id']
        selected = sorted((pn for pn in panels if pn['shot_id'] == sid), key=lambda pn: pn['frame_time_s'])
        cuts.append({
            'cut_id': sid,
            'shot_id': sid,
            'scene_id': s['scene_id'],
            'final_in_frame': start,
            'final_out_frame': end,
            'source_asset_id': None,
            'source_in_frame': None,
            'source_out_frame': None,
            'source_fps': None,
            'source_frame_count': None,
            'playback_rate': 1,
            'transition': 'hard_cut',
            'evidence': 'planned',
            'planned_panel_ids': [pn['id'] for pn in selected],
        })
        for bid in s.get('beat_ids', []):
            beat = beats.get(bid, {})
            requirements.append({
                'key': f'{sid}:beat:{bid}',
                'kind': 'beat',
                'entity_id': bid,
                'shot_id': sid,
                'source_locator': beat.get('synopsis_locator'),
                'description': beat.get('event'),
                'cut_ids': [sid],
                'panel_ids': [pn['id'] for pn in selected if bid in pn.get('beat_ids', [])],
                'final_in_frame': start,
                'final_out_frame': end,
                'evidence': 'planned',
            })
        requirements.append({
            'key': f'{sid}:direction:{sid}',
            'kind': 'direction',
            'entity_id': sid,
            'shot_id': sid,
            'source_locator': f'{sid}/purpose+camera+states',
            'cut_ids': [sid],
            'panel_ids': [pn['id'] for pn in selected],
            'final_in_frame': start,
            'final_out_frame': end,
            'direction': {k: copy.deepcopy(s.get(k)) for k in ('purpose', 'camera', 'start_state', 'end_state')},
            'evidence': 'planned',
        })
        for sp in s.get('speech', []):
            requirements.append({
                'key': f'{sid}:speech:{sp["id"]}',
                'kind': 'speech',
                'entity_id': sp['id'],
                'shot_id': sid,
                'source_locator': f'{sid}/speech/{sp["id"]}',
                'text': sp['text'],
                'character_id': sp.get('character_id'),
                'cut_ids': [sid],
                'panel_ids': [pn['id'] for pn in selected if sp['id'] in pn.get('speech_ids', [])],
                'final_in_frame': frame_at(sp['start_s'], fps),
                'final_out_frame': frame_at(sp['end_s'], fps),
                'evidence': 'planned',
            })
    by_shot = {s['id']: s for s in shots}
    for previous, following in zip(cuts, cuts[1:]):
        links.append({
            'key': f'{previous["cut_id"]}->{following["cut_id"]}',
            'from_cut_id': previous['cut_id'],
            'to_cut_id': following['cut_id'],
            'relation': 'unresolved',
            'history_shot_ids': [],
            'state_out': {},
            'state_in': {},
            'allowed_changes': [],
            'planned_out_state': by_shot[previous['shot_id']]['end_state'],
            'planned_in_state': by_shot[following['shot_id']]['start_state'],
            'planned_out_panel_id': (previous['planned_panel_ids'] or [None])[-1],
            'planned_in_panel_id': (following['planned_panel_ids'] or [None])[0],
            'evidence': 'planned',
        })
    shot_ids = [s['id'] for s in shots]
    return {
        'format': FORMAT,
        'phase': 'plan',
        'owner': {
            'project_id': p['project_id'],
            'project_version': p['version'],
            'artifact_id': None,
            'artifact_version': None,
        },
        'inputs': {'artifact_versions': {}, 'assets': {}},
        'time_basis': {'fps': {'num': fps.numerator, 'den': fps.denominator}, 'frame_origin': 0, 'audio_sample_rate': 48000},
        'requirements': requirements,
        'links': links,
        'cuts': cuts,
        'checks': [],
        'audio_tracks': [],
        'policy': {'duration': 'fixed', 'anchors': [], 'locked_one_take_shot_ids': []},
        'focus': {'shot_ids': shot_ids, 'context_shot_ids': shot_ids},
    }


def prepared_plan(root: Path):
    p = board()
    p['artifacts'].append({
        'id': 'EDL',
        'type': 'EDL',
        'version': '1',
        'status': 'approved',
        'approval': {'by': 'fixture', 'at': '2026-11-17', 'evidence': 'synthetic test authorization'},
        'dependencies': [],
        'dependency_versions': {},
        'execution_scope': {'shot_ids': ['S01-C01', 'S01-C02'], 'operations': ['edit', 'export']},
    })
    for row in p['asset_registry']:
        path = root / f'{row["id"]}.png'
        Image.new('RGB', (16, 16), 'white').save(path)
        row.update(path=path.name, sha256=hashlib.sha256(path.read_bytes()).hexdigest(), status='verified')
    evidence = root / 'evidence.txt'
    evidence.write_text('synthetic declarations; not actual quality inspection')
    p['asset_registry'].append({
        'id': 'EVIDENCE',
        'version': '1',
        'kind': 'document',
        'status': 'available',
        'path': evidence.name,
        'sha256': hashlib.sha256(evidence.read_bytes()).hexdigest(),
    })
    q = _bootstrap_projection(p)
    q['owner'].update(artifact_id='EDL', artifact_version='1')
    q['inputs'] = {
        'artifact_versions': {'EDL': '1', 'SYN': '1'},
        'assets': {a['id']: {'version': a['version'], 'sha256': a['sha256']} for a in p['asset_registry']},
    }
    q['links'][0].update(relation='angle_change', state_out={'door': 'closed'}, state_in={'door': 'closed'})
    for pn in p['storyboard']['panels']:
        q['checks'].append(check('panel:' + pn['id'], 'plan_image', [pn['image_asset_id']], 'opened_image'))
    q['checks'].append(check('scope', 'plan_timing', [], 'continuous_playback'))
    return p, q
