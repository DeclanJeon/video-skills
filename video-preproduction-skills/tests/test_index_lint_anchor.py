"""IX17: CHR #anchor and WRD #prompt sentences go into generation prompts verbatim, so they must be prompt-ready."""
import json

import pytest
from cp2.ledger import Ledger
from index_lint import lint_project


def _project(tmp_path, chr_text, wrd_text):
    book = Ledger.load(tmp_path)
    scr = tmp_path / 'SCR.md'
    scr.write_text('## S01\n- D001: 잠깐.\n')
    book.register('SCR', scr, 1, [])
    for key, text in (('CHR-01', chr_text), ('WRD-01a', wrd_text)):
        path = tmp_path / f'{key}.md'
        path.write_text(text)
        book.register(key, path, 1, [])
    data = {'screenplay': 'SCR@v1', 'entries': [
        {'entity': 'knight', 'kind': 'CHR', 'ref': 'CHR-01@v1'},
        {'entity': 'knight outfit', 'kind': 'WRD', 'ref': 'WRD-01a@v1'}]}
    (tmp_path / 'bible-inventory.json').write_text(json.dumps(data))
    return tmp_path


CLEAN_CHR = '# CHR-01\n\n## anchor\n\n20대 후반 남성, 은회색 장발, 황금빛 눈.\n\n## persona\n\n- 욕망: 이름을 되찾기\n'
CLEAN_WRD = '# WRD-01a\n\n## prompt\n\n네이비 벨벳 더블릿, 아이보리 린넨 셔츠.\n\n## 씬 상태\n\n인물 핀: CHR-01@v1 · 사용 씬: S01\n'


def codes(project):
    return [(f['code'], f['target']) for f in lint_project(project, 'bible') if f['code'] == 'IX17']


def test_prompt_ready_sections_pass(tmp_path):
    assert codes(_project(tmp_path, CLEAN_CHR, CLEAN_WRD)) == []


@pytest.mark.parametrize('bad', ['황금빛 눈(CHR-01과 같은 색).', '상처 없음(WLD.F05).', '장면 S01 기준.', '대사 D001 직전.'])
def test_internal_reference_in_anchor_is_flagged(tmp_path, bad):
    chr_text = f'# CHR-02\n\n## anchor\n\n큰 회색늑대, {bad}\n\n## persona\n\n-\n'
    assert codes(_project(tmp_path, chr_text, CLEAN_WRD)) == [('IX17', 'knight')]


def test_internal_reference_in_wardrobe_prompt_is_flagged(tmp_path):
    wrd = '# WRD-01a\n\n## prompt\n\n더블릿(CHR-01 전용).\n\n## 씬 상태\n\n-\n'
    assert codes(_project(tmp_path, CLEAN_CHR, wrd)) == [('IX17', 'knight outfit')]


def test_references_outside_the_sentence_sections_are_fine(tmp_path):
    # the scene-state section of WRD-01a in CLEAN_WRD names CHR-01@v1 and is not part of the prompt sentence
    assert codes(_project(tmp_path, CLEAN_CHR, CLEAN_WRD)) == []


def test_missing_section_is_not_ix17(tmp_path):
    # an absent '## anchor' is a design gap for the character-designer, not an ID leak; IX17 stays silent
    assert codes(_project(tmp_path, '# CHR-01\n\n본문만 있음\n', CLEAN_WRD)) == []


def test_crlf_files_are_still_checked(tmp_path):
    chr_text = '# CHR-02\r\n\r\n## anchor\r\n\r\n큰 늑대(CHR-01과 같은 눈).\r\n\r\n## persona\r\n\r\n-\r\n'
    assert codes(_project(tmp_path, chr_text, CLEAN_WRD)) == [('IX17', 'knight')]


def test_units_and_plain_numbers_are_not_flagged(tmp_path):
    chr_text = '# CHR-01\n\n## anchor\n\n키 약 185cm, 어깨높이 90cm, 20대 후반, #8a8f98 빛깔의 머리.\n\n## persona\n\n-\n'
    assert codes(_project(tmp_path, chr_text, CLEAN_WRD)) == []


def test_model_style_tokens_follow_the_same_rule_as_prompt_lint_l8(tmp_path):
    # `FX-3` or `P90` in a prompt would be rejected by L8 anyway; IX17 reports it earlier, at the bible gate.
    chr_text = '# CHR-01\n\n## anchor\n\n허리에 P90 모양의 가죽 주머니.\n\n## persona\n\n-\n'
    assert codes(_project(tmp_path, chr_text, CLEAN_WRD)) == [('IX17', 'knight')]
