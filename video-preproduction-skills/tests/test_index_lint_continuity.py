"""IX12-IX14: cut-to-cut join contract (design 2026-11-30). Opt-in via header continuity_contract=2."""
import csv
import json

import pytest
from cp2.ledger import Ledger
from index_lint import lint_project

END = {"position": "frame left, 1.2m from the gate", "posture": "standing, weight on the back foot", "gaze": "toward the lamp", "hands": "right hand on the intercom button", "props": "backpack on the left shoulder"}


@pytest.fixture
def project(tmp_path):
    root = tmp_path / '04_board'
    root.mkdir()
    book = Ledger.load(tmp_path)
    header = dict(BMK=[], bmk_unknown_reason='fixture', runtime_s=6, aspect='16:9', fps=24, audio_path='native', continuity_contract=2)
    for key in ('BRF', 'BOR', 'SYN', 'PLT', 'SCR', 'DNT', 'WLD', 'SND', 'LOOK-01', 'CAM-01', 'VOC-01'):
        path = tmp_path / f'{key}.md'
        path.write_text({'SCR': '## S01\n- D001: Wait.\n## S02\n', 'PLT': '## B01\n', 'DNT': '## S01\n## S02\n'}.get(key, '# Fixture\n'))
        book.register(key, path, 1, [])
        if key not in ('CAM-01', 'VOC-01'):
            header['LOOK' if key == 'LOOK-01' else key] = [f'{key}@v1'] if key == 'LOOK-01' else f'{key}@v1'
    base = dict.fromkeys('speakers_onscreen speakers_offscreen characters_visible wardrobe location props lighting performance ambience sfx music vfx continuity'.split(), 'none(test)')
    base.update(beats='PLT@v1#B01', camera='CAM-01@v1', look='LOOK-01@v1', transition_in='hardcut', transition_out='hardcut',
                audio_prompt='', adopted_take='', dialogue='none(silent beat)', dialogue_text='', voice='none(silent beat)')
    rows = []
    for cut, scene, dialogue in (('S01-C01', 'S01', 'D001'), ('S01-C02', 'S01', None), ('S02-C01', 'S02', None)):
        r = dict(base, cut=cut, t_start='0', t_end='2', scene=f'SCR@v1#{scene}', scene_note=f'DNT@v1#{scene}', panels=f'{cut}-P1',
                 join_relation='', start_source='', end_state=json.dumps(END), join_exception='')
        if dialogue:
            r.update(dialogue='D001', dialogue_text='{"D001":"Wait."}', voice='VOC-01@v1')
        rows.append(r)
    rows[0]['join_relation'] = 'none(first cut)'
    rows[1].update(join_relation='continuous_action', start_source='prev_tail')
    rows[2].update(join_relation='time_elision', start_source='panel')
    return tmp_path, root, header, rows


def run(project, header_update=None, **row_updates):
    path, root, header, rows = project
    header = {**header, **(header_update or {})}
    if header.get('continuity_contract') is None:
        header.pop('continuity_contract')
    for idx, update in row_updates.items():
        rows[int(idx)].update(update)
    (root / 'index-header.json').write_text(json.dumps(header))
    with (root / 'index.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)
    return [(f['code'], f['target']) for f in lint_project(path, 'board')]


def codes(findings):
    return {c for c, _ in findings}


def test_valid_join_contract_passes(project):
    assert run(project) == []


def test_second_cut_without_join_relation_is_ix12(project):
    assert ('IX12', 'S01-C02.join_relation') in run(project, **{'1': {'join_relation': ''}})


def test_unknown_join_relation_label_is_ix12(project):
    assert 'IX12' in codes(run(project, **{'1': {'join_relation': 'smooth'}}))


def test_chain_relation_that_starts_from_the_panel_without_exception_is_ix13(project):
    assert ('IX13', 'S01-C02.start_source') in run(project, **{'1': {'start_source': 'panel'}})


def test_chain_relation_that_starts_from_the_panel_with_exception_passes(project):
    assert run(project, **{'1': {'start_source': 'panel', 'join_exception': 'provider has no end-frame input'}}) == []


def test_unknown_start_source_is_ix13(project):
    assert 'IX13' in codes(run(project, **{'1': {'start_source': 'whatever'}}))


def test_chain_relation_across_scenes_is_ix13(project):
    assert 'IX13' in codes(run(project, **{'2': {'join_relation': 'continuous_action', 'start_source': 'prev_tail'}}))


@pytest.mark.parametrize('relation', ('time_elision', 'cross_cut', 'flashback', 'intentional_discontinuity'))
def test_non_chain_relation_may_start_from_the_panel(project, relation):
    assert run(project, **{'2': {'join_relation': relation, 'start_source': 'panel'}}) == []


@pytest.mark.parametrize('missing', sorted(END))
def test_end_state_missing_a_key_is_ix14(project, missing):
    state = {k: v for k, v in END.items() if k != missing}
    assert ('IX14', 'S01-C01.end_state') in run(project, **{'0': {'end_state': json.dumps(state)}})


def test_end_state_that_is_plain_prose_is_ix14(project):
    assert 'IX14' in codes(run(project, **{'0': {'end_state': 'she stands at the gate'}}))


def test_end_state_with_an_empty_value_is_ix14(project):
    assert 'IX14' in codes(run(project, **{'0': {'end_state': json.dumps({**END, 'hands': ' '})}}))


def test_projects_without_the_flag_are_not_checked(project):
    path, root, header, rows = project
    header.pop('continuity_contract')
    for r in rows:
        for k in ('join_relation', 'start_source', 'end_state', 'join_exception'):
            r.pop(k)
    assert run(project, header_update={'continuity_contract': None}) == []
