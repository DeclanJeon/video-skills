"""L25–L28: reference role contract (imports/excludes) and extension mode."""
from copy import deepcopy
from hashlib import sha256

import pytest
from cp2.ledger import Ledger
from cp2.prompt_parse import normalized_hash
from cp2.references import render_reference_statements
from prompt_lint import lint


@pytest.fixture
def packet(tmp_path):
    script = tmp_path / 'SCR.md'
    script.write_text('- D001: 기다려.\n', encoding='utf-8')
    Ledger.load(tmp_path).register('SCR', script, 1, [])
    blocks = {f'B{i}': '설명' for i in range(1, 9)}
    blocks.update(B5='“기다려.”', B7='No captions, no text, no watermarks.')
    side = dict(duration_s=2, screenplay='SCR@v1', dialogue_language='ko', labels={'CHR-01': '진행자'},
                block_markers={b: f'[{b}]' for b in blocks},
                fixed_block_hash={b: normalized_hash(blocks[b]) for b in ('B1','B3','B4','B6','B7')},
                references=[
                    dict(ref='REF-CHR-01-front', role='identity_ref', imports=['face'],
                         excludes=['costume', 'background']),
                ],
                shots=[dict(t=[0,2],segments=[dict(t=[0,2],dialogue=['D001'],speaker='CHR-01',onscreen=False)])])
    blocks['B2'] = '\n'.join(render_reference_statements(side['references'], 'ko'))
    return tmp_path, blocks, side


def codes(packet):
    root, blocks, side = packet
    prompt = '\n'.join(f'{side["block_markers"][key]}\n{value}' for key, value in blocks.items())
    return {f['code']: f for f in lint('video', prompt, deepcopy(side), root)}


def test_declared_reference_with_statement_is_clean(packet):
    assert not (set(codes(packet)) & {'L25', 'L26', 'L27', 'L28'})


def test_every_rendered_sentence_must_appear_in_prompt(packet):
    root, blocks, side = packet
    blocks['B2'] = '설명'
    assert 'L25' in codes(packet)


def test_missing_excludes_is_an_error(packet):
    packet[2]['references'][0]['excludes'] = []
    packet[1]['B2'] = '\n'.join(render_reference_statements(packet[2]['references'], 'ko'))
    finding = codes(packet)['L25']
    assert finding['severity'] == 'error'
    assert 'excludes' in finding['message']


def test_missing_imports_is_an_error(packet):
    packet[2]['references'][0]['imports'] = []
    packet[1]['B2'] = '\n'.join(render_reference_statements(packet[2]['references'], 'ko'))
    assert 'L25' in codes(packet)


def test_overlapping_imports_and_excludes_is_rejected(packet):
    packet[2]['references'][0]['excludes'] = ['face', 'costume']
    packet[1]['B2'] = '\n'.join(render_reference_statements(packet[2]['references'], 'ko'))
    finding = codes(packet)['L25']
    assert finding['severity'] == 'error'
    assert 'overlap' in finding['message']


def test_legacy_plain_string_reference_is_unverified_not_passed(packet):
    packet[2]['references'] = ['REF-CHR-01-front']
    finding = codes(packet)['L25']
    assert finding['severity'] == 'unverified'
    assert 'REF-CHR-01-front' in finding['message']


@pytest.mark.parametrize('field, value', [
    ('role', 'whatever_i_want'),
    ('imports', ['vibes']),
    ('excludes', ['vibes']),
])
def test_out_of_vocabulary_values_are_rejected(packet, field, value):
    packet[2]['references'][0][field] = value
    assert 'L28' in codes(packet)


def test_stripped_audio_reference_cannot_be_a_voice_source(packet):
    packet[2]['references'][0].update(audio='strip')
    packet[2]['voice_references'] = {
        'CHR-01': {'kind': 'voice_sample', 'ref': 'REF-CHR-01-front', 'sha256': sha256(b'').hexdigest()},
    }
    packet[1]['B2'] = '\n'.join(render_reference_statements(packet[2]['references'], 'ko'))
    finding = codes(packet)['L26']
    assert finding['severity'] == 'error'


def test_extension_requires_tail_window_and_loop_ban(packet):
    packet[2]['mode'] = 'video_extend'
    assert 'L27' in codes(packet)


def test_extension_with_window_and_loop_ban_is_clean(packet):
    packet[2].update(mode='video_extend', loop_ban=True)
    packet[2]['references'][0].update(attach='prev_tail_video', audio='strip',
                                      window={'from_tail_s': 4.0})
    packet[1]['B2'] = '\n'.join(render_reference_statements(packet[2]['references'], 'ko'))
    assert 'L27' not in codes(packet)


def test_extension_window_shorter_than_three_seconds_is_rejected(packet):
    packet[2].update(mode='video_extend', loop_ban=True)
    packet[2]['references'][0].update(attach='prev_tail_video', window={'from_tail_s': 1.5})
    assert 'L27' in codes(packet)


def test_statement_language_follows_declaration(packet):
    packet[2]['references'][0]['ref'] = 'REF-CHR-01-front'
    en = render_reference_statements(packet[2]['references'], 'en')
    assert en and 'only for' in en[0] and 'Do not copy' in en[0]
    ko = render_reference_statements(packet[2]['references'], 'ko')
    assert ko and '에만' in ko[0] and '복사하지 않는다' in ko[0]


# ---- label: the prompt must not contain an internal ID (L8), yet L25 demands the reference be named (DES-07 principle 4)
def test_id_style_reference_name_puts_an_internal_id_in_the_prompt(packet):
    # The packet above is what 'a declared reference is clean' uses; the full lint also runs L8 on the very same prompt.
    assert 'L8' in codes(packet)


def with_label(packet, label='the front identity sheet of the man'):
    root, blocks, side = packet
    side['references'][0]['label'] = label
    blocks['B2'] = '\n'.join(render_reference_statements(side['references'], 'ko'))
    return packet


def test_render_names_the_reference_by_its_label():
    ref = dict(ref='REF-CHR-01-front', label='the front sheet', imports=['face'], excludes=['costume'])
    assert render_reference_statements([ref], 'en') == ['Use the front sheet only for face. Do not copy its costume.']


def test_a_label_keeps_ids_out_of_the_prompt_and_still_satisfies_l25(packet):
    found = codes(with_label(packet))
    assert 'L8' not in found and not (set(found) & {'L25', 'L26', 'L27', 'L28'})
    assert 'REF-CHR-01' not in packet[1]['B2']


def test_the_label_is_required_in_the_prompt_like_the_name_was(packet):
    with_label(packet)
    packet[1]['B2'] = '설명'
    assert 'L25' in codes(packet)


def test_a_label_may_not_itself_look_like_an_internal_id(packet):
    found = codes(with_label(packet, 'REF-CHR-01-front'))
    assert 'L25' in found and 'label' in found['L25']['message']


def test_labels_must_be_unique_or_the_provider_cannot_tell_references_apart(packet):
    root, blocks, side = packet
    with_label(packet)
    side['references'].append(dict(ref='REF-LOC-01-view-front', label='the front identity sheet of the man',
                                   role='location_ref', imports=['background'], excludes=['face']))
    blocks['B2'] = '\n'.join(render_reference_statements(side['references'], 'ko'))
    found = codes(packet)
    assert 'L25' in found and 'unique' in found['L25']['message']


def test_an_empty_label_is_rejected(packet):
    assert 'L25' in codes(with_label(packet, '   '))


def test_reference_statement_language_uses_prompt_language_over_dialogue_language(packet):
    root, blocks, side = packet
    side['prompt_language'] = 'en'
    side['dialogue_language'] = 'ko'
    blocks['B2'] = '\n'.join(render_reference_statements(side['references'], 'en'))
    assert 'L25' not in codes(packet)
