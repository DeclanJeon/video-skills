"""MPR (DES-38): the music brief compiles to the gemflow prompt; the prompt is never free-written."""
import copy
import json

import pytest
from cp2.ids import parse_ref

from music_prompt import lint_mpr, main, render_gemflow_prompt


def mpr(**override):
    data = dict(
        mus_id='MUS-01@v1', role='under_dialogue',
        target_duration_s=dict(value=None, source='post:picture_lock'),
        spec=dict(function='hold a restrained unease under a quiet kitchen argument',
                  genre='sparse chamber underscore', instruments=['upright piano', 'low string pad'],
                  tempo_bpm=[60, 68], key_mode_hint='minor', dynamics='warm and restrained',
                  ending='clean_tail', density_curve=[dict(t=0.0, level=1), dict(t=20.0, level=3), dict(t=30.0, level=1)]),
        dialogue_overlap=[dict(cut='S01-C02', intent='enter late and duck under speech')],
        vocal='none', exclusions=['vocals', 'choir', 'drums'], mood_refs=['warm', 'restrained'], extra_direction='',
        edit_plan=dict(strategy='trim_and_fade', loop_region_required=False),
        providers=dict(gemflow=dict(prompt='', clip=False, via=None)),
        rights_basis='UNVERIFIED: gemflow output commercial terms not confirmed', none_reason=None)
    for key, value in override.items():
        data[key] = value
    data['providers']['gemflow']['prompt'] = render_gemflow_prompt(data)
    return data


def codes(findings, severity='error'):
    return {f['code'] for f in findings if f['severity'] == severity}


def test_mpr_is_a_valid_artifact_id():
    assert parse_ref('MPR-01@v1').prefix == 'MPR'


def test_render_is_deterministic_and_english():
    first, second = render_gemflow_prompt(mpr()), render_gemflow_prompt(copy.deepcopy(mpr()))
    assert first == second and first.isascii()


def test_render_states_function_instruments_tempo_and_ending():
    text = render_gemflow_prompt(mpr())
    for part in ('hold a restrained unease', 'upright piano', 'low string pad', '60-68 BPM', 'minor',
                 'clean sustained tail', 'Avoid: vocals, choir, drums'):
        assert part in text


def test_render_marks_instrumental_and_protects_speech():
    text = render_gemflow_prompt(mpr())
    assert 'Instrumental only: no vocals, no singing, no humming.' in text
    for part in ('no sharp high frequencies', 'minimal melody', 'gradual entrance', 'do not overpower the dialogue'):
        assert part in text


def test_every_role_is_told_not_to_sing_or_hum():
    # Two independent walkthroughs (an instrumental cue sheet and an ElevenLabs demo) name humming/oohs explicitly:
    # a bare 'no vocals' leaves room for wordless voices.
    for role in ('under_dialogue', 'theme', 'stinger', 'loop', 'title'):
        text = render_gemflow_prompt(mpr(role=role, dialogue_overlap=[]))
        assert 'no singing, no humming' in text, role


def test_only_dialogue_cues_are_told_to_leave_room_for_speech():
    for role in ('theme', 'stinger', 'loop', 'title'):
        assert 'dialogue' not in render_gemflow_prompt(mpr(role=role, dialogue_overlap=[])), role


def test_non_dialogue_roles_do_not_get_the_speech_clause():
    text = render_gemflow_prompt(mpr(role='theme', dialogue_overlap=[]))
    assert 'speech' not in text


def test_valid_mpr_has_no_findings_except_the_unverified_rights_warning():
    findings = lint_mpr(mpr())
    assert not codes(findings) and codes(findings, 'warning') == {'M9'}


def test_music_not_needed_is_valid_with_a_reason():
    assert lint_mpr(dict(none_reason='requested: no background music', mus_id='MUS-01@v1')) == []


def test_none_reason_and_a_provider_prompt_together_is_ambiguous():
    assert 'M0' in codes(lint_mpr(mpr(none_reason='no music')))


def test_missing_required_fields_are_rejected():
    data = mpr()
    del data['spec']['instruments']
    assert 'M0' in codes(lint_mpr(data))


def test_too_many_instruments_are_rejected():
    assert 'M0' in codes(lint_mpr(mpr(spec={**mpr()['spec'], 'instruments': ['a', 'b', 'c', 'd']})))


def test_vocal_music_is_not_supported_yet():
    assert 'M1' in codes(lint_mpr(mpr(vocal=dict(lyrics_ref='MUS-01#lyrics', language='en'))))


@pytest.mark.parametrize('phrase', ['in the style of a famous composer', 'sounds like a known film theme',
                                    'inspired by a hit song', 'similar to another score'])
def test_style_imitation_is_rejected(phrase):
    assert 'M2' in codes(lint_mpr(mpr(extra_direction=phrase)))


def test_edit_plan_is_required_because_gemflow_has_no_length_control():
    data = mpr()
    data['edit_plan'] = {}
    assert 'M4' in codes(lint_mpr(data))


def test_loop_role_needs_a_loop_region_in_the_edit_plan():
    data = mpr(role='loop', dialogue_overlap=[])
    assert 'M4' in codes(lint_mpr(data))
    data['edit_plan'] = dict(strategy='loop_and_fade', loop_region_required=True)
    assert 'M4' not in codes(lint_mpr(data))


def test_under_dialogue_needs_overlap_and_a_density_curve():
    data = mpr(dialogue_overlap=[])
    assert 'M5' in codes(lint_mpr(data))
    data = mpr()
    data['spec']['density_curve'] = []
    data['providers']['gemflow']['prompt'] = render_gemflow_prompt(data)
    assert 'M5' in codes(lint_mpr(data))


def test_density_levels_must_be_zero_to_five_and_ordered():
    data = mpr()
    data['spec']['density_curve'] = [dict(t=5.0, level=2), dict(t=1.0, level=9)]
    data['providers']['gemflow']['prompt'] = render_gemflow_prompt(data)
    assert 'M13' in codes(lint_mpr(data))


def test_short_variant_only_for_short_roles():
    data = mpr()
    data['providers']['gemflow']['clip'] = True
    data['providers']['gemflow']['prompt'] = render_gemflow_prompt(data)
    assert 'M6' in codes(lint_mpr(data))
    data = mpr(role='stinger', dialogue_overlap=[])
    data['providers']['gemflow']['clip'] = True
    assert 'M6' not in codes(lint_mpr(data))


@pytest.mark.parametrize('via,blocked', [(None, False), ('gemini_web', False), ('api', True), ('flow', True)])
def test_paid_or_unknown_routes_cannot_be_preselected(via, blocked):
    data = mpr()
    data['providers']['gemflow']['via'] = via
    assert ('M7' in codes(lint_mpr(data))) is blocked


def test_music_text_must_not_leak_into_video_prompts():
    leaked = 'A warm line. ' + render_gemflow_prompt(mpr()).split('. ')[1] + '. More text.'
    assert 'M8' in codes(lint_mpr(mpr(), vpr_texts=(leaked,)))
    assert 'M8' not in codes(lint_mpr(mpr(), vpr_texts=('Two people argue in a workshop.',)))


def test_hand_edited_prompt_is_rejected():
    data = mpr()
    data['providers']['gemflow']['prompt'] += ' Make it epic.'
    assert 'M10' in codes(lint_mpr(data))


def test_duration_is_decided_by_post_not_preproduction():
    data = mpr()
    data['target_duration_s'] = dict(value=40, source='guess')
    assert 'M11' in codes(lint_mpr(data))
    assert 'M11' not in codes(lint_mpr(data, post=True))
    assert 'M11' in codes(lint_mpr(mpr(), post=True))     # post must supply the picture-lock length


def test_missing_rights_basis_warns():
    data = mpr()
    del data['rights_basis']
    assert 'M9' in codes(lint_mpr(data), 'warning')


def test_cli_fill_then_lint(tmp_path, capsys):
    data = mpr()
    data['providers']['gemflow']['prompt'] = 'stale'
    path = tmp_path / 'MPR-01.map.json'
    path.write_text(json.dumps(data), encoding='utf-8')
    argv = ['--map', str(path), '--json']
    assert main(['lint', *argv]) == 1
    assert main(['fill', '--map', str(path)]) == 0
    assert main(['lint', *argv]) == 0   # the unverified-rights warning does not block
    capsys.readouterr()


def test_clip_is_a_thirty_second_variant_so_it_cannot_serve_a_longer_cue():
    # gemflow's clip adds "30초 길이의 짧은 클립" on the web route and picks Lyria 3 Clip on the API route:
    # it is a ~30s variant, not a few-second stinger (observed: a clip request returned 31.2s).
    data = mpr(role='loop', dialogue_overlap=[], edit_plan=dict(strategy='loop_and_fade', loop_region_required=True))
    data['providers']['gemflow']['clip'] = True
    data['target_duration_s'] = dict(value=45.0, source='post:picture_lock:PL-1')
    assert 'M6' in codes(lint_mpr(data, post=True))
    data['target_duration_s'] = dict(value=20.0, source='post:picture_lock:PL-1')
    assert 'M6' not in codes(lint_mpr(data, post=True))
