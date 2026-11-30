"""L23/L24: native-audio clarity warnings (design 2026-11-30)."""
from copy import deepcopy

import pytest
from cp2.ledger import Ledger
from cp2.prompt_parse import normalized_hash
from prompt_lint import lint


@pytest.fixture
def packet(tmp_path):
    script = tmp_path / 'SCR.md'
    script.write_text('- D001: Wait.\n', encoding='utf-8')
    Ledger.load(tmp_path).register('SCR', script, 1, [])
    blocks = {f'B{i}': 'Setting.' for i in range(1, 9)}
    blocks.update(B5='Shot 1\nBeat 1\nAction: she waits at the gate.\nProps: none', B7='No captions, no text, no watermark.')
    side = dict(duration_s=2, screenplay='SCR@v1', dialogue_language='en', labels={'CHR-01': 'Seoyun'},
                block_markers={b: f'[{b}]' for b in blocks}, audio_path='native',
                fixed_block_hash={b: normalized_hash(blocks[b]) for b in ('B1', 'B3', 'B4', 'B6', 'B7')},
                shots=[dict(t=[0, 2], cut='S01-C01', segments=[dict(t=[0, 2])])])
    return tmp_path, blocks, side


def findings(packet):
    root, blocks, side = packet
    prompt = '\n'.join(f'{side["block_markers"][k]}\n{v}' for k, v in blocks.items())
    return [f for f in lint('video', prompt, deepcopy(side), root) if f['code'] in ('L23', 'L24')]


def test_negative_only_speech_suppression_in_a_native_cut_without_dialogue_warns(packet):
    packet[1]['B5'] = 'Shot 1\nBeat 1\nAction: she waits. Nobody speaks, and no voices or murmuring are heard.\nProps: none'
    out = findings(packet)
    assert [f['code'] for f in out] == ['L23'] and out[0]['severity'] == 'warning'


def test_suppression_with_a_positive_sound_source_does_not_warn(packet):
    packet[1]['B5'] = 'Shot 1\nBeat 1\nAction: she waits while the sound of heavy rain and her footsteps fill the air. No voices.\nProps: none'
    assert findings(packet) == []


def test_silent_cut_is_exempt_from_l23(packet):
    packet[1]['B5'] = 'Shot 1\nBeat 1\nAction: she waits. SILENT: nobody speaks.\nProps: none'
    packet[2]['shots'][0]['cut_audio_path'] = 'silent'
    assert [f for f in findings(packet) if f['code'] == 'L23'] == []


def test_cut_with_dialogue_is_exempt_from_l23(packet):
    packet[1]['B5'] = 'Shot 1\nBeat 1\nAction: she waits. No voices but hers.\nProps: none\n\u201cWait.\u201d'
    packet[2]['shots'][0]['segments'][0].update(dialogue=['D001'], speaker='CHR-01', onscreen=True)
    assert [f for f in findings(packet) if f['code'] == 'L23'] == []


@pytest.mark.parametrize('action', ('Present.', 'Night.', 'Dawn grey.'))
def test_action_line_that_is_a_one_or_two_word_fragment_warns_l24(packet, action):
    packet[1]['B5'] = f'Shot 1\nBeat 1\nAction: {action}\nProps: none'
    assert [f['code'] for f in findings(packet)] == ['L24']


def test_full_action_sentence_does_not_warn_l24(packet):
    assert findings(packet) == []
