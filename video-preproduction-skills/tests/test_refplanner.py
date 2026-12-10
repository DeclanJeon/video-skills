"""Reference planner (DES-49): caps first, locked materials first, panels by value, every panel decided."""
import json

import pytest
from cp2.ledger import Ledger

import refplan_build
from cp2.refplanner import PlanError, panel_scores, plan_references, upload_order
from refplan_check import check_refplan

CAPS = dict(images=8, videos=0, audio=2)


def row(cut, t0, t1, size='MS', motion='static', chars='CHR-01@v1', speech='false', voice_ref='none(없음)',
        loc='LOC-01@v1', props='none(없음)', panel=None):
    return dict(cut=cut, t_start=str(t0), t_end=str(t1), shot_size=size, camera_motion=motion, characters_visible=chars,
                has_speech=speech, cut_audio_path='native', voice_ref=voice_ref, location=loc, props=props,
                panels=panel or f'{cut}-P1', gen='GEN-01@v1')


ROWS = [row('S01-C01', 0, 4, 'WS', 'slow push', 'CHR-01@v1;CHR-02@v1', 'true', 'REF-voice-b@v1'),
        row('S01-C02', 4, 6, 'MS', 'static'),
        row('S01-C03', 6, 12, 'CU', 'static', 'CHR-01@v1', 'true', 'REF-voice-a@v1'),
        row('S01-C04', 12, 14, 'MCU', 'static'),
        row('S01-C05', 14, 20, 'ECU', 'handheld', 'CHR-01@v1')]


def asset(name, role, subject, kind='image'):
    return dict(asset=f'{name}@v1', element=name, kind=kind, role=role, subject=subject, design=f'{subject}@v1',
                imports=['identity', 'face'] if role == 'identity_ref' else ['background', 'material'],
                excludes=['costume', 'background'] if role == 'identity_ref' else ['face', 'costume'],
                path=f'refs/{name}.png')


CATALOG = dict(assets=[
    asset('REF-a-face', 'identity_ref', 'CHR-01'), asset('REF-b-face', 'identity_ref', 'CHR-02'),
    asset('REF-lobby', 'location_ref', 'LOC-01'),
    asset('REF-voice-a', 'voice_sample', 'CHR-01', 'audio'), asset('REF-voice-b', 'voice_sample', 'CHR-02', 'audio'),
], elements=[dict(element='no music', design='MUS-01@v1', delivery='not_applicable', reason='post_only')])


def panels(rows):
    return {f'{r["cut"]}-P1': dict(asset=f'REF-panel-{r["cut"]}-P1@v1', path=f'05_sheet/panels/{r["cut"]}-P1.png',
                                   design='SHT-01@v1') for r in rows}


def plan(**kw):
    return plan_references('GEN-01', ROWS, CATALOG, kw.pop('caps', CAPS), model='m', mode='r2v',
                           panel_assets=panels(ROWS), **kw)


def test_required_references_come_first_and_panels_fill_the_rest():
    out = plan()
    images = [e for e in out['elements'] if e['delivery'] == 'reference' and e['role'] != 'voice_sample']
    assert [e['role'] for e in images[:3]] == ['identity_ref', 'identity_ref', 'location_ref']
    assert images[0]['asset'].startswith('REF-a-face')              # on screen longest -> slot 1
    assert [e['slot_index'] for e in images] == list(range(1, len(images) + 1))
    # 8 cap - 3 required - 1 reserve = 4 panel slots
    assert sum(e['role'] == 'storyboard_ref' for e in images) == 4
    assert out['slot_budget'] == dict(images=7, videos=0, audio=2)


def test_voices_follow_first_speech_and_respect_the_audio_cap():
    out = plan()
    voices = [e for e in out['elements'] if e.get('role') == 'voice_sample']
    assert [v['asset'] for v in voices] == ['REF-voice-b@v1', 'REF-voice-a@v1']   # b speaks first at 0s
    with pytest.raises(PlanError, match='audio cap'):
        plan(caps=dict(images=8, videos=0, audio=1))


def test_locked_references_are_never_downgraded_when_the_cap_is_too_small():
    with pytest.raises(PlanError, match='split the take'):
        plan(caps=dict(images=2, videos=0, audio=2))


def test_every_panel_has_a_decision_and_dropped_ones_say_why():
    out = plan()
    decided = {d['panel']: d for d in out['panel_plan']}
    assert set(decided) == {f'{r["cut"]}-P1' for r in ROWS}
    dropped = [d for d in decided.values() if d['decision'] == 'dropped']
    assert len(dropped) == 1 and 'slot budget' in dropped[0]['reason']
    assert decided['S01-C01-P1']['decision'] == 'reference'            # opening frame is always kept first
    assert decided['S01-C05-P1']['decision'] == 'reference'            # closing frame


def test_blocklisted_and_unregistered_panels_are_dropped_with_a_reason():
    catalog = dict(CATALOG, panel_blocklist={'S01-C01-P1': 'shows a wardrobe that contradicts the bible'})
    out = plan_references('GEN-01', ROWS, catalog, CAPS, panel_assets=panels(ROWS))
    first = next(d for d in out['panel_plan'] if d['panel'] == 'S01-C01-P1')
    assert first['decision'] == 'dropped' and 'wardrobe' in first['reason']
    missing = panels(ROWS)
    del missing['S01-C02-P1']
    out = plan_references('GEN-01', ROWS, CATALOG, CAPS, panel_assets=missing)
    assert next(d for d in out['panel_plan'] if d['panel'] == 'S01-C02-P1')['reason'].startswith('panel file is not registered')


def test_prompt_budget_limits_the_number_of_panel_slots():
    out = plan(slot_chars_budget=510)          # 510 // 85 = 6 slot lines; 3 images + 2 audio already use 5
    assert out['planner']['panel_slots'] == 1
    out = plan(max_panels=0)
    assert out['planner']['panel_slots'] == 0 and all(d['decision'] == 'dropped' for d in out['panel_plan'])


def test_panel_slots_exclude_identity_and_costume_and_import_composition():
    out = plan()
    panel = next(e for e in out['elements'] if e.get('role') == 'storyboard_ref')
    assert 'composition' in panel['imports'] and {'identity', 'face', 'costume'} <= set(panel['excludes'])
    assert panel['element'].startswith('storyboard frame ')


def test_scores_value_openings_long_cuts_and_shot_changes():
    scores = panel_scores(ROWS)
    assert scores['S01-C01-P1']['score'] > scores['S01-C02-P1']['score']
    assert 'opening frame' in scores['S01-C01-P1']['why'] and 'closing frame' in scores['S01-C05-P1']['why']


def test_upload_order_is_images_then_audio_in_slot_order(tmp_path):
    out = plan()
    (tmp_path / 'refs').mkdir()
    for u in out['uploads']:
        if u['path']:
            f = tmp_path / u['path']
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(b'x')
    order = upload_order(out, tmp_path)
    assert [o['kind'] for o in order] == ['image'] * 7 + ['audio'] * 2
    assert [o['slot_index'] for o in order[:7]] == list(range(1, 8)) and order[0]['sha256']


# --- RP8 / RP9 -------------------------------------------------------------------------------------------------
def checked(out, rows=ROWS, **side_kw):
    side = dict(block_markers={}, shots=[dict(cut=r['cut']) for r in rows], references=[], voice_references={},
                model_facts={}, **side_kw)
    return [f for f in check_refplan(out, side, rows) if f['code'] in ('RP8', 'RP9')]


def test_check_accepts_a_planned_panel_decision_set():
    assert checked(plan()) == []


def test_check_rejects_a_plan_without_panel_decisions_when_the_board_has_panels():
    out = plan()
    out.pop('panel_plan')
    assert any('no panel_plan' in f['message'] for f in checked(out))


def test_check_rejects_missing_unreasoned_and_forged_panel_decisions():
    out = plan()
    out['panel_plan'] = [d for d in out['panel_plan'] if d['panel'] != 'S01-C02-P1']
    assert any('S01-C02-P1' in f['message'] and 'no decision' in f['message'] for f in checked(out))
    out = plan()
    dropped = next(d for d in out['panel_plan'] if d['decision'] == 'dropped')
    dropped.pop('reason')
    assert any('needs a stated reason' in f['message'] for f in checked(out))
    out = plan()
    ref = next(d for d in out['panel_plan'] if d['decision'] == 'reference')
    ref['asset'] = 'REF-other@v1'
    assert any('no storyboard_ref element delivers' in f['message'] for f in checked(out))


def test_check_rejects_a_panel_that_imports_identity_or_costume():
    out = plan()
    panel = next(e for e in out['elements'] if e.get('role') == 'storyboard_ref')
    panel['imports'], panel['excludes'] = ['composition', 'costume'], ['identity', 'face', 'color', 'text']
    assert any('must not import' in f['message'] for f in checked(out))


def test_check_rejects_reordered_uploads():
    out = plan()
    out['uploads'][0]['slot_index'], out['uploads'][1]['slot_index'] = 2, 1
    assert any(f['code'] == 'RP9' for f in checked(out))


# --- CLI -------------------------------------------------------------------------------------------------------
def test_cli_builds_registers_and_writes_the_plan(tmp_path, monkeypatch):
    import csv
    monkeypatch.setenv('CP2_STAGE_LOCK', 'off')
    (tmp_path / '04_board').mkdir()
    with (tmp_path / '04_board' / 'index.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(ROWS[0]) + ['sheet'])
        writer.writeheader()
        writer.writerows([dict(r, sheet='SHT-01@v1') for r in ROWS])
    (tmp_path / '05_sheet' / 'panels').mkdir(parents=True)
    cells = []
    for r in ROWS:
        (tmp_path / '05_sheet' / 'panels' / f'{r["cut"]}-P1.png').write_bytes(b'png')
        cells.append(dict(panel=f'{r["cut"]}-P1', image=str(tmp_path / '05_sheet' / 'panels' / f'{r["cut"]}-P1.png')))
    (tmp_path / '05_sheet' / 'SHT-01.cells.json').write_text(json.dumps(dict(cells=cells)))
    (tmp_path / '06_prompt' / 'model-facts').mkdir(parents=True)
    (tmp_path / '06_prompt' / 'reference-catalog.json').write_text(json.dumps(CATALOG))
    (tmp_path / '05_sheet' / 'SHT-01.png').write_bytes(b'sheet')
    book = Ledger.load(tmp_path)
    book.register('SHT-01', '05_sheet/SHT-01.png', 1, [])
    out = tmp_path / 'plan.json'
    # no verified caps -> refuse, never guess
    assert refplan_build.main(['--project', str(tmp_path), '--gen', 'GEN-01', '--model', 'm', '--out', str(out)]) == 3
    import datetime
    (tmp_path / '06_prompt' / 'model-facts' / 'm.json').write_text(json.dumps(dict(facts=dict(mode_reference_caps=dict(
        value=dict(r2v=CAPS), status='verified', source='doc:test', verified_at=datetime.date.today().isoformat())))))
    assert refplan_build.main(['--project', str(tmp_path), '--gen', 'GEN-01', '--model', 'm', '--out', str(out),
                               '--register']) == 0
    written = json.loads(out.read_text())
    assert written['planner']['panel_slots'] == 4
    assert Ledger.load(tmp_path).resolve('REF-panel-S01-C01-P1@v1')['status'] == 'current'


# --- DES-49: panels whose costume contradicts the locked costume are never uploaded -----------------------------
def test_panels_that_contradict_a_locked_costume_are_dropped_not_uploaded():
    catalog = dict(CATALOG, costume_mismatch_default=['CHR-01'])
    out = plan_references('GEN-01', ROWS, catalog, CAPS, panel_assets=panels(ROWS))
    decisions = {d['panel']: d for d in out['panel_plan']}
    # CHR-01 is visible in every cut, so every panel is rejected
    assert all(d['decision'] == 'dropped' and d['costume_conflict'] == ['CHR-01'] for d in decisions.values())
    assert out['planner']['panel_slots'] == 0


def test_per_panel_conformance_overrides_the_default():
    catalog = dict(CATALOG, costume_mismatch_default=['CHR-01'],
                   panel_conformance={'S01-C05-P1': {'costume_mismatch': []}})
    out = plan_references('GEN-01', ROWS, catalog, CAPS, panel_assets=panels(ROWS))
    chosen = [d['panel'] for d in out['panel_plan'] if d['decision'] == 'reference']
    assert chosen == ['S01-C05-P1']


def test_panels_can_be_disabled_with_a_recorded_reason():
    out = plan_references('GEN-01', ROWS, dict(CATALOG, panels_disabled='pilot showed the panel clothes leak'), CAPS,
                          panel_assets=panels(ROWS))
    assert out['planner']['panel_slots'] == 0
    assert all(d['decision'] == 'dropped' and 'pilot showed' in d['reason'] for d in out['panel_plan'])
    assert checked(out) == []                       # RP8 accepts a fully dropped, reasoned panel plan


def test_check_rejects_a_costume_conflicting_panel_marked_as_reference():
    out = plan()
    next(d for d in out['panel_plan'] if d['decision'] == 'reference')['costume_conflict'] = ['CHR-01']
    assert any('contradicts the locked costume' in f['message'] for f in checked(out))


def test_a_characters_costume_follows_its_face_in_the_slot_order():
    catalog = dict(CATALOG, assets=CATALOG['assets'] + [asset('REF-a-wardrobe', 'costume_ref', 'CHR-01')])
    out = plan_references('GEN-01', ROWS, catalog, CAPS, panel_assets={})
    images = [e['asset'] for e in out['elements'] if e['delivery'] == 'reference' and e['role'] != 'voice_sample']
    assert images[:4] == ['REF-a-face@v1', 'REF-a-wardrobe@v1', 'REF-b-face@v1', 'REF-lobby@v1']


def test_an_explicit_panel_finding_blocks_even_when_the_board_row_omits_the_character():
    rows = [dict(r) for r in ROWS]
    rows[1] = dict(rows[1], characters_visible='CHR-02@v1')      # the board forgot that Dana is drawn in S01-C02
    catalog = dict(CATALOG, panel_conformance={'S01-C02-P1': {'costume_mismatch': ['CHR-01']}})
    out = plan_references('GEN-01', rows, catalog, CAPS, panel_assets=panels(rows))
    blocked = next(d for d in out['panel_plan'] if d['panel'] == 'S01-C02-P1')
    assert blocked['decision'] == 'dropped' and blocked['costume_conflict'] == ['CHR-01']
