"""Reference Plan (DES-37): every cut material has exactly one delivery decision, made in preproduction."""
import copy
import datetime
import json

import pytest
from cp2.ledger import Ledger

from refplan_check import check_refplan, main

TODAY = datetime.date.today().isoformat()
WRD_TEXT = 'Man wears an old brown pinstriped short-sleeve work shirt.'
ANCHOR_TEXT = 'A man in his fifties.'


def register(book, root, name, text='# fixture\n', suffix='.md'):
    path = root / f'{name}{suffix}'
    path.write_text(text, encoding='utf-8')
    book.register(name, path, 1, [])


@pytest.fixture
def world(tmp_path):
    book = Ledger.load(tmp_path)
    register(book, tmp_path, 'CHR-01', f'## anchor\n{ANCHOR_TEXT}\n')
    register(book, tmp_path, 'WRD-01a', f'## prompt\n{WRD_TEXT}\n')
    for name in ('LOC-01', 'LGT-01', 'VOC-01', 'AMB-01', 'MUS-01', 'PRP-01'):
        register(book, tmp_path, name)
    for name, suffix in (('REF-CHR-01-front', '.png'), ('REF-LOC-01-view-front', '.png'), ('REF-CHR-01-voice', '.wav')):
        register(book, tmp_path, name, 'bytes', suffix)
    rows = [dict(cut='S01-C01', characters_visible='CHR-01@v1', wardrobe='WRD-01a@v1', location='LOC-01@v1',
                 props='none(없음)', lighting='LGT-01@v1', voice='VOC-01@v1', voice_ref='REF-CHR-01-voice@v1',
                 ambience='AMB-01@v1', sfx='none(없음)', music='none(요구: 배경음악 없음)')]
    plan = dict(gen='GEN-01', vpr='VPR-01@v1', model='m', mode='r2v',
                slot_budget=dict(images=3, videos=1, audio=2), elements=[
        dict(element='man.face', design='CHR-01@v1#anchor', delivery='reference', asset='REF-CHR-01-front@v1',
             role='identity_ref', imports=['identity', 'face'], excludes=['costume', 'background'], text_block='B3',
             rights_ref='REF-CHR-01-rights@v1', consent_status='granted'),
        dict(element='man.wardrobe', design='WRD-01a@v1#prompt', delivery='text_anchor', text_block='B3',
             reason='slot budget: images are spent on face and place'),
        dict(element='shed', design='LOC-01@v1', delivery='reference', asset='REF-LOC-01-view-front@v1',
             role='location_ref', imports=['background', 'material'], excludes=['face', 'costume'],
             rights_ref='REF-LOC-01-rights@v1'),
        dict(element='light', design='LGT-01@v1', delivery='model_native', reason='no light asset; described in B1'),
        dict(element='man.voice', design='VOC-01@v1', delivery='reference', asset='REF-CHR-01-voice@v1',
             role='voice_sample', imports=['audio_voice'], excludes=['face'],
             rights_ref='REF-CHR-01-voice-rights@v1', consent_status='granted'),
        dict(element='insects+leaves', design='AMB-01@v1', delivery='model_native', reason='native audio, B6 text'),
        dict(element='no music', design='MUS-01@v1', delivery='not_applicable', reason='post_only; user asked for none'),
    ])
    side = dict(
        block_markers={f'B{i}': f'[B{i}]' for i in range(1, 9)},
        shots=[dict(cut='S01-C01')],
        references=[
            dict(ref='REF-CHR-01-front', role='identity_ref', imports=['identity', 'face'], excludes=['costume', 'background']),
            dict(ref='REF-LOC-01-view-front', role='location_ref', imports=['background', 'material'], excludes=['face', 'costume'],
             rights_ref='REF-LOC-01-rights@v1'),
        ],
        voice_references={'CHR-01': dict(kind='voice_sample', ref='REF-CHR-01-voice@v1', sha256='0' * 64)},
        model_facts=dict(mode_reference_caps=dict(
            value=dict(r2v=dict(images=4, videos=1, audio=2)), status='verified', source='doc:fixture', verified_at=TODAY)),
    )
    prompt = '\n'.join(f'[B{i}]\n{ANCHOR_TEXT + " " + WRD_TEXT if i == 3 else "text"}' for i in range(1, 9))
    return dict(project=tmp_path, plan=plan, side=side, rows=rows, prompt=prompt)


def run(world, **override):
    data = {**world, **override}
    return check_refplan(data['plan'], data['side'], data['rows'], project=data['project'], prompt=data['prompt'])


def errors(findings, code=None):
    return [f for f in findings if f['severity'] == 'error' and (code is None or f['code'] == code)]


def element(world, name):
    return next(e for e in world['plan']['elements'] if e['element'] == name)


def test_complete_plan_passes(world):
    assert run(world) == []


def test_unknown_delivery_is_rejected(world):
    element(world, 'light')['delivery'] = 'improvise'
    assert errors(run(world), 'RP0')


def test_reference_row_needs_role_imports_excludes(world):
    del element(world, 'shed')['excludes']
    assert errors(run(world), 'RP0')


def test_non_reference_row_needs_a_reason(world):
    del element(world, 'light')['reason']
    assert errors(run(world), 'RP0')


def test_index_material_without_a_row_blocks(world):
    world['plan']['elements'] = [e for e in world['plan']['elements'] if e['element'] != 'man.wardrobe']
    found = errors(run(world), 'RP1')
    assert found and 'WRD-01a' in found[0]['message']


@pytest.mark.parametrize('smuggle', [
    dict(delivery='reference', asset='REF-CHR-01-front@v1', role='style_ref', imports=['color'], excludes=['face']),
    dict(delivery='model_native', reason='let the model add a score'),
])
def test_music_cannot_be_a_generation_input(world, smuggle):
    world['rows'][0]['music'] = 'MUS-01@v1(post_only)'
    element(world, 'no music').update(smuggle)
    assert errors(run(world), 'RP1')


def test_board_music_without_a_not_applicable_row_blocks(world):
    world['rows'][0]['music'] = 'MUS-01@v1(post_only)'
    world['plan']['elements'] = [e for e in world['plan']['elements'] if e['element'] != 'no music']
    assert errors(run(world), 'RP1')


def test_split_cut_uses_the_original_cut_rows(world):
    world['side']['shots'] = [dict(cut='S01-C01b', split_from='S01-C01')]
    assert run(world) == []


def test_text_anchor_must_equal_canonical_sentence(world):
    world['prompt'] = world['prompt'].replace(WRD_TEXT, 'Man wears a blue shirt.')
    assert errors(run(world), 'RP2')


def test_text_anchor_without_project_is_unverified_not_passed(world):
    found = check_refplan(world['plan'], world['side'], world['rows'], project=None, prompt=world['prompt'])
    assert any(f['code'] == 'RP2' and f['severity'] == 'unverified' for f in found)


def test_slot_budget_counts_predecessor_refs(world):
    world['plan']['slot_budget']['images'] = 2           # face + place fill it exactly
    assert not errors(run(world), 'RP3')
    world['side']['references'].append(dict(ref='GEN-00', role='start_continuity', attach='prev_tail',
                                           imports=['pose'], excludes=['face']))
    assert errors(run(world), 'RP3')                     # the previous clip's tail frame needs a slot too


def test_budget_may_not_exceed_verified_model_caps(world):
    world['plan']['slot_budget']['images'] = 5
    assert errors(run(world), 'RP3')


def test_unverified_model_caps_are_reported(world):
    world['side']['model_facts'] = {}
    found = run(world)
    assert not errors(found) and any(f['code'] == 'RP3' and f['severity'] == 'unverified' for f in found)


def test_locked_character_cannot_be_downgraded(world):
    face = element(world, 'man.face')
    face.update(delivery='model_native', reason='out of slots')
    for key in ('asset', 'role', 'imports', 'excludes'):
        face.pop(key)
    world['side']['references'].pop(0)
    assert errors(run(world), 'RP4')


def test_locked_downgrade_needs_a_current_ruling(world):
    face = element(world, 'man.face')
    face.update(delivery='model_native', reason='out of slots', rul_exception='RUL-01@v1')
    for key in ('asset', 'role', 'imports', 'excludes'):
        face.pop(key)
    world['side']['references'].pop(0)
    assert errors(run(world), 'RP4')   # RUL-01 is not registered
    register(Ledger.load(world['project']), world['project'], 'RUL-01')
    assert not errors(run(world), 'RP4')


def test_hero_prop_cannot_be_downgraded(world):
    world['rows'][0]['props'] = 'PRP-01@v1'
    world['plan']['elements'].append(dict(element='letter', design='PRP-01@v1', delivery='text_anchor', hero=True,
                                          text_block='B5', reason='slots'))
    assert errors(run(world), 'RP4')


def test_recurring_prop_without_hero_flag_cannot_be_model_native(world):
    # the failure seen in production: a prop shown in several cuts was left to the model and drifted between clips
    world['rows'][0]['props'] = 'PRP-01@v1'
    world['rows'].append(dict(world['rows'][0], cut='S01-C02'))
    world['plan']['elements'].append(dict(element='vouchers', design='PRP-01@v1', delivery='model_native',
                                          reason='described in B5'))
    found = errors(run(world), 'RP4')
    assert found and 'recurring prop' in found[0]['message']


def test_single_use_prop_may_stay_model_native(world):
    world['rows'][0]['props'] = 'PRP-01@v1'
    world['plan']['elements'].append(dict(element='vouchers', design='PRP-01@v1', delivery='model_native',
                                          reason='used once'))
    assert not errors(run(world), 'RP4')


def test_recurring_prop_passes_when_delivered_as_reference(world):
    register(Ledger.load(world['project']), world['project'], 'REF-PRP-01-front', 'bytes', '.png')
    world['rows'][0]['props'] = 'PRP-01@v1'
    world['rows'].append(dict(world['rows'][0], cut='S01-C02'))
    world['plan']['slot_budget']['images'] = 4
    world['plan']['elements'].append(dict(element='vouchers', design='PRP-01@v1', delivery='reference',
                                          asset='REF-PRP-01-front@v1', role='prop_state',
                                          imports=['prop_state', 'material'], excludes=['identity', 'background']))
    world['side']['references'].append(dict(ref='REF-PRP-01-front', role='prop_state',
                                            imports=['prop_state', 'material'], excludes=['identity', 'background']))
    assert not errors(run(world), 'RP4')


def test_reference_asset_must_be_registered(world):
    element(world, 'shed')['asset'] = 'REF-LOC-09-view-front@v1'
    world['side']['references'][1]['ref'] = 'REF-LOC-09-view-front'
    assert errors(run(world), 'RP5')


def test_sidecar_reference_missing_from_plan_blocks(world):
    world['side']['references'].append(dict(ref='REF-PRP-01', role='prop_state', imports=['prop_state'], excludes=['face']))
    assert errors(run(world), 'RP6')


def test_sidecar_reference_attributes_must_match_plan(world):
    world['side']['references'][0]['imports'] = ['identity']
    assert errors(run(world), 'RP6')


def test_voice_reference_must_match_plan(world):
    world['side']['voice_references']['CHR-01']['ref'] = 'REF-CHR-01-voice-b@v1'
    assert errors(run(world), 'RP6')


def test_cli_exit_codes(world, tmp_path, capsys):
    (world['project'] / '04_board').mkdir()
    header = list(world['rows'][0])
    (world['project'] / '04_board' / 'index.csv').write_text(
        ','.join(header) + '\n' + ','.join(world['rows'][0][k] for k in header) + '\n', encoding='utf-8')
    files = {name: world['project'] / name for name in ('plan.json', 'side.json', 'prompt.md')}
    files['plan.json'].write_text(json.dumps(world['plan']), encoding='utf-8')
    files['side.json'].write_text(json.dumps(world['side']), encoding='utf-8')
    files['prompt.md'].write_text(world['prompt'], encoding='utf-8')
    argv = ['--project', str(world['project']), '--refplan', str(files['plan.json']),
            '--map', str(files['side.json']), '--prompt', str(files['prompt.md']), '--json']
    assert main(argv) == 0
    broken = copy.deepcopy(world['plan'])
    broken['elements'][3]['delivery'] = 'improvise'
    files['plan.json'].write_text(json.dumps(broken), encoding='utf-8')
    assert main(argv) == 1
    capsys.readouterr()


def test_character_anchor_must_be_in_the_prompt_even_with_a_reference_image(world):
    # DES-07 B3 carries the anchor sentence verbatim; a face reference does not replace it.
    world['prompt'] = world['prompt'].replace(ANCHOR_TEXT, 'A man.')
    found = errors(run(world), 'RP7')
    assert found and 'CHR-01' in found[0]['message']


def test_character_design_must_pin_the_anchor_section(world):
    element(world, 'man.face')['design'] = 'CHR-01@v1'
    assert errors(run(world), 'RP7')


def test_anchor_text_may_sit_in_a_declared_block(world):
    element(world, 'man.face')['text_block'] = 'B4'
    world['prompt'] = world['prompt'].replace('[B4]\ntext', f'[B4]\n{ANCHOR_TEXT}')
    assert not errors(run(world), 'RP7')


def test_anchor_check_is_unverified_without_a_project(world):
    found = check_refplan(world['plan'], world['side'], world['rows'], project=None, prompt=world['prompt'])
    assert any(f['code'] == 'RP7' and f['severity'] == 'unverified' for f in found)
