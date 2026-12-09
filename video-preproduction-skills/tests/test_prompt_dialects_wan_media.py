from cp2.prompt_dialects import render_slot_mappings


def test_wan_dialect_numbers_audio_slots_as_audio_not_image():
    side = {'references': [{'ref': 'REF-face', 'label': 'Dana face', 'role': 'identity_ref',
                            'imports': ['face'], 'excludes': ['costume']}]}
    plan = {'elements': [
        {'element': 'Dana face', 'delivery': 'reference', 'asset': 'REF-face@v1', 'slot_index': 1,
         'role': 'identity_ref', 'imports': ['face'], 'excludes': ['costume']},
        {'element': 'Vanessa voice', 'delivery': 'reference', 'asset': 'REF-voice@v1', 'slot_index': 1,
         'role': 'voice_sample', 'imports': ['audio_voice'], 'excludes': ['text']},
    ]}
    lines = render_slot_mappings(side, plan, dialect='wan', lang='en')
    assert any(line.startswith('Image 1 (Dana face)') for line in lines)
    assert any(line.startswith('Audio 1 (Vanessa voice)') for line in lines)
    assert not any(line.startswith('Image 1 (Vanessa voice)') for line in lines)
