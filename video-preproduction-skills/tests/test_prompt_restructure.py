"""Model-compatible prompt restructuring (DES-47 §restructure).

The model-neutral 8-block VPR is audit IR. Before submission it is restructured for the chosen
model (or the generic profile when none is chosen): separate-path lines are not quoted, every
voiced line names its audio slot, only the cast present in the take is described, reference
rules appear once, and the prompt is compressed into the profile's character budget.
"""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / 'video-preproduction-skills/scripts'), str(REPO / 'scripts')]

from cp2 import prompt_restructure as rs  # noqa: E402
from cp2.prompt_compile import compile_for_model  # noqa: E402
from cp2.references import render_reference_statements  # noqa: E402

PROFILE = {
    'id': 'test_wan', 'provider': 'test', 'models': ['test-wan'], 'dialect': 'wan',
    'block_order': ['b1_shot', 'b2_intent', 'references', 'b3_subject', 'b6_audio', 'b7_negative', 'b4_setting',
                    'b5_action', 'b8_continuity'],
    'negative_prompt_mode': 'inline_block', 'supported_modes': ['t2v', 'i2v', 'r2v'],
    'supports_multishot_timeline': True,
}

REFS = [
    {'ref': 'REF-dana', 'label': 'Dana face photo', 'role': 'identity_ref', 'imports': ['identity', 'face'], 'excludes': ['costume']},
    {'ref': 'REF-vanessa', 'label': 'Vanessa photo', 'role': 'identity_ref', 'imports': ['identity', 'face'], 'excludes': ['background']},
]
REFPLAN = {'mode': 'r2v', 'elements': [
    {'element': 'Dana face photo', 'delivery': 'reference', 'asset': 'REF-dana@v1', 'slot_index': 1,
     'role': 'identity_ref', 'imports': ['identity', 'face'], 'excludes': ['costume']},
    {'element': 'Vanessa photo', 'delivery': 'reference', 'asset': 'REF-vanessa@v1', 'slot_index': 2,
     'role': 'identity_ref', 'imports': ['identity', 'face'], 'excludes': ['background']},
    {'element': 'Vanessa voice', 'delivery': 'reference', 'asset': 'REF-voice-vanessa@v1', 'slot_index': 1,
     'role': 'voice_sample', 'imports': ['audio_voice'], 'excludes': ['text']},
]}


def _packet(extra_shots: int = 0):
    stmts = ' '.join(render_reference_statements(REFS, 'en'))
    shots_txt = [
        'Shot 1\nAxis: Vanessa screen right.\nLight: warm key.\nBeat 1\n'
        'Action: Vanessa points at the stain while Dana holds a tray.\n'
        'Props: Dana holds the tray with both hands.\n'
        'Emotion: contempt; face: faint smirk.\n'
        'Vanessa, flat and loud: "On your knees. Now."',
        'Shot 2\nAxis: Dana screen left.\nLight: warm key.\nBeat 1\n'
        'Action: Dana kneels beside the stain.\n'
        'Props: the tray rests on the floor.\n'
        "Narration, laid in during the edit; Dana's mouth stays closed and she does not speak: "
        '"A waitress kneels. An owner counts."',
    ]
    shots = [
        {'cut': 'S01-C01', 't': [0, 3], 'segments': [{'t': [0, 3], 'dialogue': ['D001'], 'speaker': 'CHR-02', 'onscreen': True}]},
        {'cut': 'S01-C02', 't': [3, 6], 'cut_audio_path': 'separate',
         'segments': [{'t': [3, 6], 'dialogue': ['D002'], 'speaker': 'NAR', 'onscreen': False}]},
    ]
    t = 6
    for k in range(extra_shots):
        n = len(shots) + 1
        shots_txt.append(f'Shot {n}\nAxis: Dana screen left.\nLight: warm key.\nBeat 1\n'
                         f'Action: The camera drifts slowly around the kneeling waitress, taking in the marble, the guests and the chandelier, moment {k}.\n'
                         'Props: her right hand on the cloth, her left hand flat on the marble.')
        shots.append({'cut': f'S01-C{n:02}', 't': [t, t + 2], 'segments': [{'t': [t, t + 2]}]})
        t += 2
    blocks = {
        'B1': 'Vertical 9:16 photoreal drama, one continuous take.',
        'B2': 'Dana is humiliated in the lobby. ' + stmts,
        'B3': ('Dana: 24-year-old Korean woman, white shirt and black apron. '
               'Vanessa: 27-year-old woman, red silk dress. '
               'Harold: 55-year-old man, silver-streaked hair. '
               'No staff uniform shows a name badge.'),
        'B4': 'A luxury hotel lobby with a red wine stain on the marble.',
        'B5': '\n'.join(shots_txt),
        'B6': 'Native room sound. Narration lines are replaced in the edit. No background music/score.',
        'B7': 'No captions, no subtitles, no text, no watermark.',
        'B8': 'End on Dana.',
    }
    prompt = '\n\n'.join(f'[{k}]\n{v}' for k, v in blocks.items())
    side = {
        'gen': 'GEN-01', 'duration_s': t, 'aspect': '9:16', 'audio_path': 'hybrid', 'hybrid_strategy': 'cut_level',
        'labels': {'CHR-01': 'Dana', 'CHR-02': 'Vanessa', 'CHR-04': 'Harold', 'NAR': "Dana's narration"},
        'shots': shots, 'references': REFS,
        'voice_references': {'CHR-02': {'kind': 'voice_sample', 'ref': 'REF-voice-vanessa@v1', 'sha256': 'a' * 64}},
        'block_markers': {f'B{i}': f'[B{i}]' for i in range(1, 9)},
    }
    return prompt, side


def _compile(profile=PROFILE, extra_shots=0):
    prompt, side = _packet(extra_shots)
    return compile_for_model(prompt, side, model_profile=profile, refplan=REFPLAN)


def test_separate_path_line_is_not_quoted():
    out = _compile()['compiled_prompt']
    assert 'A waitress kneels' not in out
    assert 'mouth' in out.lower()  # a silent, closed-mouth beat replaces the quote
    assert '"On your knees. Now."' in out


def test_voiced_line_names_its_audio_slot():
    out = _compile()['compiled_prompt']
    assert 'Vanessa, flat and loud, in the voice of Audio 1: "On your knees. Now."' in out


def test_cast_block_keeps_only_people_in_the_take():
    out = _compile()['compiled_prompt']
    assert 'Dana: 24-year-old' in out and 'Vanessa: 27-year-old' in out
    assert 'Harold' not in out
    assert 'No staff uniform shows a name badge.' in out


def test_reference_rules_appear_once():
    out = _compile()['compiled_prompt']
    assert out.count('Vanessa photo') == 1
    assert 'Do not copy its' not in out


def test_budget_compresses_into_beats_and_keeps_dialogue():
    profile = dict(PROFILE, prompt_budget_chars=1800, max_beats=6)
    res = _compile(profile, extra_shots=20)
    out = res['compiled_prompt']
    assert len(out) <= 1800, len(out)
    assert '"On your knees. Now."' in out
    assert 'Shot 22' not in out and 'Beat 1 (' in out
    assert res['restructure']['steps']
    assert not any('working budget' in w for w in res['compatibility']['warnings'])


def test_budget_overrun_is_reported_when_compression_cannot_fit():
    profile = dict(PROFILE, prompt_budget_chars=200)
    res = _compile(profile, extra_shots=4)
    assert any('working budget' in w for w in res['compatibility']['warnings'])


def test_generic_profile_is_registered_and_default(tmp_path):
    import model_prompt_adapter as mpa
    import provider_doc_sync as doc_sync
    _, profile = doc_sync.resolve_provider('generic')
    assert profile['dialect'] == 'generic' and isinstance(profile.get('prompt_budget_chars'), int)
    assert mpa.resolve_target_model(tmp_path, None) == 'generic'
    (tmp_path / '04_board').mkdir()
    (tmp_path / '04_board/index-header.json').write_text(json.dumps({'target_model': 'happywan'}))
    assert mpa.resolve_target_model(tmp_path, None) == 'happywan'
    assert mpa.resolve_target_model(tmp_path, 'wan-2.6') == 'wan-2.6'


def test_generic_dialect_numbers_media_separately():
    profile = dict(PROFILE, dialect='generic', id='generic')
    out = _compile(profile)['compiled_prompt']
    assert 'Image 1 (Dana face photo)' in out
    assert 'in the voice of Audio 1' in out


def test_slot_mapping_is_plain_english_for_wan_and_generic():
    out = _compile()['compiled_prompt']
    assert 'audio_voice' not in out
    assert 'Audio 1 (Vanessa voice): voice timbre only' in out
    assert 'Image 1 (Dana face photo): take only its identity, face; ignore its outfit.' in out


def test_over_max_after_restructuring_blocks_submission():
    profile = dict(PROFILE, prompt_budget_chars=200, max_prompt_chars=300)
    res = _compile(profile, extra_shots=4)
    assert res['compatibility']['ok'] is False
    assert any('max_prompt_chars' in b for b in res['compatibility']['blockers'])


def test_trim_delivery_keeps_name_binding_and_words():
    from cp2.prompt_restructure import trim_delivery
    line = 'Dana, low and exact, unhurried, without getting up, in the voice of Audio 4: "Move them."'
    assert trim_delivery(line) == 'Dana, low and exact, in the voice of Audio 4: "Move them."'
    assert trim_delivery('Silence; every mouth stays closed.') == 'Silence; every mouth stays closed.'


def test_nine_thousand_char_ir_fits_the_model_limit_without_losing_rules():
    prompt, side = _packet(extra_shots=60)
    assert len(prompt) > 9000
    profile = dict(PROFILE, max_prompt_chars=2500)  # no working budget: fit the hard limit itself
    res = compile_for_model(prompt, side, model_profile=profile, refplan=REFPLAN)
    out = res['compiled_prompt']
    assert len(out) <= 2500, len(out)
    assert res['compatibility']['ok'] is True
    assert 'in the voice of Audio 1: "On your knees. Now."' in out
    assert 'No background music/score.' in out
    assert 'No captions, no subtitles, no text, no watermark.' in out
    assert 'No staff uniform shows a name badge.' in out
    assert 'A waitress kneels' not in out
    assert res['restructure']['steps']


def test_final_fit_shrinks_long_descriptions_but_keeps_prohibitions_and_timeline():
    prompt, side = _packet(extra_shots=10)
    long_setting = ('A luxury hotel lobby with a red wine stain on the marble, ' + ', '.join(
        f'a carved pillar number {i}' for i in range(60)) + '. No guest face is shown up close.')
    prompt = prompt.replace('A luxury hotel lobby with a red wine stain on the marble.', long_setting)
    res = compile_for_model(prompt, side, model_profile=dict(PROFILE, prompt_budget_chars=1600, max_prompt_chars=1700), refplan=REFPLAN)
    out = res['compiled_prompt']
    assert 'fit_sections' in res['restructure']['steps']
    assert len(out) <= 1700, len(out)  # timeline may use room up to the hard limit
    assert 'No guest face is shown up close.' in out
    assert 'carved pillar number 59' not in out
    assert 'Beat 1 (' in out and '"On your knees. Now."' in out
    assert '…' not in out


def _mini(b5, shots, b3='Mina: a woman in a red coat. Joon: a man in a grey suit.', voice=None, refplan=None):
    prompt = f'[B1]\nMedium shot.\n[B3]\n{b3}\n[B5]\n{b5}\n[B6]\nRoom tone.\n[B7]\nNo text.'
    side = {'gen': 'GEN-01', 'duration_s': 10, 'audio_path': 'native', 'labels': {'MINA': 'Mina', 'JOON': 'Joon'},
            'shots': shots, 'references': [], 'voice_references': voice or {},
            'block_markers': {f'B{i}': f'[B{i}]' for i in range(1, 9)}}
    return compile_for_model(prompt, side, model_profile=PROFILE, refplan=refplan)


def test_inline_shot_headers_keep_their_action():
    shots = [{'t': [0, 5], 'segments': []}, {'t': [5, 10], 'segments': []}]
    out = _mini('Shot 1 (0-5s): Action: Mina walks in.\nShot 2 (5-10s): Action: Joon looks up.', shots)['compiled_prompt']
    assert 'Mina walks in.' in out and 'Joon looks up.' in out


def test_speakers_list_keeps_cast_and_binds_voice():
    refplan = {'mode': 'r2v', 'elements': [
        {'element': 'Mina voice', 'delivery': 'reference', 'asset': 'REF-v-mina@v1', 'role': 'voice_sample',
         'imports': ['audio_voice'], 'excludes': ['text']}]}
    shots = [{'t': [0, 10], 'segments': [{'t': [0, 10], 'dialogue': ['D1'], 'speakers': ['MINA']}]}]
    res = _mini('Shot 1\nShe turns, softly: "Hello."', shots,
                voice={'MINA': {'ref': 'REF-v-mina@v1', 'kind': 'voice_sample', 'sha256': 'a' * 64}}, refplan=refplan)
    assert 'Mina: a woman in a red coat.' in res['compiled_prompt']
    assert 'in the voice of Audio 1: "Hello."' in res['compiled_prompt']


def test_non_dialogue_quote_is_not_bound_and_does_not_shift_lines():
    refplan = {'mode': 'r2v', 'elements': [
        {'element': 'Mina voice', 'delivery': 'reference', 'asset': 'REF-v-mina@v1', 'role': 'voice_sample', 'slot_index': 1,
         'imports': ['audio_voice'], 'excludes': ['text']},
        {'element': 'Joon voice', 'delivery': 'reference', 'asset': 'REF-v-joon@v1', 'role': 'voice_sample', 'slot_index': 2,
         'imports': ['audio_voice'], 'excludes': ['text']}]}
    voice = {'MINA': {'ref': 'REF-v-mina@v1', 'kind': 'voice_sample', 'sha256': 'a' * 64},
             'JOON': {'ref': 'REF-v-joon@v1', 'kind': 'voice_sample', 'sha256': 'b' * 64}}
    shots = [{'t': [0, 10], 'segments': [{'t': [0, 5], 'dialogue': ['D1'], 'speaker': 'MINA'},
                                         {'t': [5, 10], 'dialogue': ['D2'], 'speaker': 'JOON'}]}]
    b5 = 'Shot 1\nA sign reads "OPEN".\nMina, bright: "Hi."\nJoon, flat: "Bye."'
    out = _mini(b5, shots, voice=voice, refplan=refplan)['compiled_prompt']
    assert 'A sign reads "OPEN".' in out
    assert 'Mina, bright, in the voice of Audio 1: "Hi."' in out
    assert 'Joon, flat, in the voice of Audio 2: "Bye."' in out


def test_unnumbered_audio_slot_matches_mapping_and_dialogue():
    refplan = {'mode': 'r2v', 'elements': [
        {'element': 'Mina photo', 'delivery': 'reference', 'asset': 'REF-mina@v1', 'role': 'identity_ref', 'imports': ['identity'], 'excludes': ['background']},
        {'element': 'Joon photo', 'delivery': 'reference', 'asset': 'REF-joon@v1', 'role': 'identity_ref', 'imports': ['identity'], 'excludes': ['background']},
        {'element': 'Mina voice', 'delivery': 'reference', 'asset': 'REF-v-mina@v1', 'role': 'voice_sample', 'imports': ['audio_voice'], 'excludes': ['text']}]}
    shots = [{'t': [0, 10], 'segments': [{'t': [0, 10], 'dialogue': ['D1'], 'speaker': 'MINA'}]}]
    out = _mini('Shot 1\nMina: "Hi."', shots, voice={'MINA': {'ref': 'REF-v-mina@v1', 'kind': 'voice_sample', 'sha256': 'a' * 64}},
                refplan=refplan)['compiled_prompt']
    assert 'Audio 1 (Mina voice)' in out and 'in the voice of Audio 1' in out
    assert 'Audio 3' not in out


def test_pronoun_sentences_follow_a_dropped_character():
    from cp2.prompt_restructure import prune_cast
    b3, dropped = prune_cast('Mina: a woman. Joon: a man. He has red hair. No one wears a badge.',
                             {'MINA': 'Mina', 'JOON': 'Joon'}, {'MINA'})
    assert dropped == ['JOON'] and 'red hair' not in b3 and 'No one wears a badge.' in b3


def test_outfit_note_follows_a_dropped_last_character():
    from cp2.prompt_restructure import prune_cast
    b3, dropped = prune_cast('Mina: a woman. Joon: a man. Joon outfit: grey suit, black tie. No one wears a badge.',
                             {'MINA': 'Mina', 'JOON': 'Joon'}, {'MINA'})
    assert dropped == ['JOON']
    assert 'grey suit' not in b3 and 'black tie' not in b3
    assert 'No one wears a badge.' in b3


def test_outfit_note_stays_with_a_present_last_character():
    from cp2.prompt_restructure import prune_cast
    b3, dropped = prune_cast('Mina: a woman. Joon: a man. Joon outfit: grey suit, black tie. No one wears a badge.',
                             {'MINA': 'Mina', 'JOON': 'Joon'}, {'JOON'})
    assert dropped == ['MINA']
    assert 'Joon outfit: grey suit, black tie.' in b3
    assert 'No one wears a badge.' in b3


def test_outfit_note_after_pronoun_follows_a_dropped_last_character():
    from cp2.prompt_restructure import prune_cast
    b3, dropped = prune_cast('Mina: a woman. Joon: a man. He is tall. Joon outfit: grey suit, black tie. No one wears a badge.',
                             {'MINA': 'Mina', 'JOON': 'Joon'}, {'MINA'})
    assert dropped == ['JOON']
    assert 'grey suit' not in b3 and 'black tie' not in b3
    assert 'No one wears a badge.' in b3


def test_dialogue_keeps_author_order_within_a_shot():
    shots = [{'t': [0, 10], 'segments': [{'t': [0, 10], 'dialogue': ['D1'], 'speaker': 'MINA'}]}]
    out = _mini('Shot 1\nMina: "Wait."\nShe runs to the door.', shots)['compiled_prompt']
    assert out.index('"Wait."') < out.index('She runs to the door.')


def test_wan_compile_does_not_emit_host_specific_sound_toggle():
    prompt, side = _packet()
    res = compile_for_model(prompt, side, model_profile=PROFILE, refplan=REFPLAN, today=TODAY)
    assert 'sound' not in res['provider_params']


# --- prompt limit comes from the model's spec (model facts) first -------------------------

import datetime  # noqa: E402

TODAY = datetime.date(2026, 12, 10)


def _facts(**fields):
    return {'model': 'test-wan', 'ttl_days': 30, 'facts': {
        k: {'value': v, 'status': 'verified', 'source': 'doc:https://example.test/api', 'verified_at': '2026-12-01'}
        for k, v in fields.items()}}


def test_verified_spec_limit_overrides_profile_estimate():
    from cp2.prompt_compile import resolve_prompt_limit
    prof = dict(PROFILE, max_prompt_chars=2500, prompt_budget_chars=2200, verification_status='advisory_seed')
    lim = resolve_prompt_limit(prof, _facts(prompt_chars_max=1200), TODAY)
    assert lim['chars'] == 1200 and lim['budget'] == 1200
    assert lim['source'] == 'model_facts' and lim['status'] == 'verified'


def test_token_limit_converts_to_chars():
    from cp2.prompt_compile import resolve_prompt_limit
    lim = resolve_prompt_limit(dict(PROFILE, chars_per_token=4.0), _facts(prompt_tokens_max=512), TODAY)
    assert lim['chars'] == 2048 and lim['unit'] == 'tokens' and lim['status'] == 'verified'


def test_unverified_limit_is_flagged_and_uses_profile_estimate():
    from cp2.prompt_compile import resolve_prompt_limit
    prof = dict(PROFILE, max_prompt_chars=2500, prompt_budget_chars=2200, verification_status='advisory_seed')
    lim = resolve_prompt_limit(prof, {'facts': {'prompt_chars_max': {'value': None, 'status': 'unverified'}}}, TODAY)
    assert (lim['chars'], lim['budget'], lim['source'], lim['status']) == (2500, 2200, 'profile', 'estimate')
    prompt, side = _packet()
    res = compile_for_model(prompt, side, model_profile=prof, refplan=REFPLAN, today=TODAY)
    assert any('prompt limit' in w and 'unverified' in w for w in res['compatibility']['warnings'])
    assert res['restructure']['limit']['status'] == 'estimate'


def test_no_limit_anywhere_falls_back_to_generic_default():
    from cp2.prompt_compile import GENERIC_PROMPT_CHARS, resolve_prompt_limit
    lim = resolve_prompt_limit(dict(PROFILE), None, TODAY)
    assert lim['chars'] == GENERIC_PROMPT_CHARS and lim['source'] == 'default'


def test_compression_follows_the_verified_spec_limit():
    prompt, side = _packet(extra_shots=20)
    prof = dict(PROFILE, max_prompt_chars=5000, verification_status='advisory_seed')
    res = compile_for_model(prompt, side, model_profile=prof, refplan=REFPLAN, today=TODAY,
                            model_facts=_facts(prompt_chars_max=1800))
    assert len(res['compiled_prompt']) <= 1800
    assert not any('prompt limit' in w for w in res['compatibility']['warnings'])


def test_profile_limit_per_model_version_and_tokens():
    from cp2.prompt_compile import resolve_prompt_limit
    prof = dict(PROFILE, max_prompt_chars=1500, max_prompt_chars_status='official',
                max_prompt_chars_by_model={'wan-2.2': 800, 'wan-3.0': 5000})
    assert resolve_prompt_limit(prof, None, TODAY, target_model='wan-2.2')['chars'] == 800
    assert resolve_prompt_limit(prof, None, TODAY, target_model='wan-2.6')['chars'] == 1500
    lim = resolve_prompt_limit(dict(PROFILE, max_prompt_tokens=1024, max_prompt_chars_status='official'), None, TODAY)
    assert (lim['chars'], lim['unit'], lim['status']) == (4096, 'tokens', 'verified')


def test_limit_status_is_separate_from_profile_verification():
    from cp2.prompt_compile import resolve_prompt_limit
    prof = dict(PROFILE, max_prompt_chars=2500, verification_status='experiment', max_prompt_chars_status='estimate')
    assert resolve_prompt_limit(prof, None, TODAY)['status'] == 'estimate'


def test_profile_host_measured_limit_status_is_verified():
    from cp2.prompt_compile import resolve_prompt_limit
    prof = dict(PROFILE, max_prompt_chars=3000, max_prompt_chars_status='verified')
    lim = resolve_prompt_limit(prof, None, TODAY)
    assert (lim['chars'], lim['source'], lim['status']) == (3000, 'profile', 'verified')


def test_every_registered_profile_states_how_its_limit_was_found():
    import provider_doc_sync as doc_sync
    from cp2.prompt_compile import resolve_prompt_limit
    for prov in doc_sync.load_registry()['providers']:
        _, prof = doc_sync.resolve_provider(prov['id'])
        assert prof.get('max_prompt_chars_status') in ('official', 'verified', 'estimate', 'policy'), prov['id']
        assert prof.get('max_prompt_chars_source'), prov['id']
        assert resolve_prompt_limit(prof, None, TODAY)['chars'] > 0


def test_digest_keeps_strongest_silent_shot_and_the_closing_shot():
    from cp2.prompt_restructure import render_timeline, STEPS
    def e(t, text, w, speech=None):
        items = [('action', text)] + ([('speech', speech)] if speech else [])
        return {'t0': t, 't1': t + 1, 'items': items, 'weight': w, 'speech': [speech] if speech else []}
    entries = [e(0, 'Calm.', 1), e(1, 'Peak chaos.', 5), e(2, 'Lull.', 2),
               e(3, 'Mid.', 1), e(4, 'Rise.', 4), e(5, 'Final payoff.', 2)]
    level = STEPS.index('digest_beats') + 1
    out = '\n'.join(render_timeline(entries, level, max_beats=2))
    assert 'Calm.' in out and 'Peak chaos.' in out and 'Lull.' not in out  # opener + strongest
    assert 'Rise.' in out and 'Final payoff.' in out


def test_action_prose_is_never_cut_inside_a_comma_clause():
    from cp2.prompt_restructure import _cut_clauses
    s = 'The camera pushes in as Dana, finished, lifts her chin and looks screen right; the noise has died down.'
    assert _cut_clauses(s, 40, sep=r';') == 'The camera pushes in as Dana, finished, lifts her chin and looks screen right.'


def test_final_fit_keeps_beat_opening_staging_even_on_voiced_shots():
    from cp2.prompt_restructure import render_timeline, STEPS
    def e(t, text, w, speech=None):
        items = [('action', text)] + ([('speech', speech)] if speech else [])
        return {'t0': t, 't1': t + 1, 'items': items, 'weight': w, 'speech': [speech] if speech else []}
    entries = [e(0, 'Dana still kneels at the stain; Harold strides in.', 2, 'Harold: "Who did it?"'),
               e(1, 'Long idle description of the chandelier and the guests and the marble.', 1),
               e(2, 'Filler.', 1), e(3, 'Alex stands still in the crowd.', 3), e(4, 'Close.', 2), e(5, 'End.', 1)]
    out = '\n'.join(render_timeline(entries, len(STEPS), max_beats=4, fit_chars=230))
    assert 'Dana still kneels at the stain' in out and '"Who did it?"' in out
    assert len(out) <= 230


def test_generic_policy_limit_warns_instead_of_blocking():
    profile = dict(PROFILE, dialect='generic', id='generic', prompt_budget_chars=200, max_prompt_chars=300,
                   max_prompt_chars_status='policy')
    res = _compile(profile, extra_shots=4)
    assert res['compatibility']['ok'] is True
    assert any('generic policy limit' in w for w in res['compatibility']['warnings'])


def test_storyboard_panel_slots_read_as_framing_guides_only():
    plan = {'elements': [
        {'element': 'storyboard frame 12.2-14.4s', 'delivery': 'reference', 'role': 'storyboard_ref',
         'asset': 'REF-panel-S01-C06-P1@v1', 'slot_index': 1, 'imports': ['composition', 'pose', 'camera_motion'],
         'excludes': ['identity', 'face', 'costume', 'color', 'text']}]}
    full = rs.plain_slot_lines({}, plan, 'wan', compact=False)
    assert full == ['Image 1 (storyboard frame 12.2-14.4s): take only its composition, pose, camera motion; '
                    'ignore its identity, face, outfit, colour grade, text.']
    assert rs.plain_slot_lines({}, plan, 'wan', compact=True) == ['Image 1 (storyboard frame 12.2-14.4s): framing only.']
