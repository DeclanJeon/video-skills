import pytest
from cp2.ledger import Ledger


def test_register_persist_and_propagate(tmp_path):
    book = Ledger.load(tmp_path)
    for artifact, version, deps in [('SCR', 1, []), ('CNT', 1, ['SCR@v1']), ('STB', 1, ['CNT@v1'])]:
        file = tmp_path / f'{artifact}-{version}.md'
        file.write_text(artifact)
        book.register(artifact, file, version, deps)
    assert Ledger.load(tmp_path).status('STB') == 'current'
    file = tmp_path / 'SCR-2.md'
    file.write_text('revision')
    book.register('SCR', file, 2, [])
    assert Ledger.load(tmp_path).status('CNT') == 'stale'
    assert Ledger.load(tmp_path).status('STB') == 'stale'
    assert book.status('SCR') == 'current'
    with pytest.raises(ValueError):
        book.register('VPR-01', file, 1, ['CNT@v1'])


def test_scoped_anchor_and_draft(tmp_path):
    book = Ledger.load(tmp_path)
    doc = tmp_path / 'doc.md'
    doc.write_text('fixture')
    book.register('CHR-01', doc, 1, [])
    book.register('CNT', doc, 1, ['CHR-01@v1#anchor'])
    book.register('STB', doc, 1, ['CHR-01@v1#persona'])
    assert book.mark_stale('CHR-01@draft#anchor') == []
    assert book.mark_stale('CHR-01#anchor') == ['CNT']
    assert Ledger.load(tmp_path).status('STB') == 'current'


def test_no_rewrite_or_unpinned_dependency(tmp_path):
    book = Ledger.load(tmp_path)
    doc = tmp_path / 'brief.md'
    doc.write_text('fixture')
    book.register('BRF', doc, 1, [])
    with pytest.raises(ValueError):
        book.register('BRF', doc, 1, [])
    with pytest.raises(ValueError):
        book.register('SYN', doc, 1, ['BRF'])
    with pytest.raises(ValueError):
        book.register('SYN', doc, 1, ['BRF@v3'])
    assert book.status('SYN') == 'missing'


def test_scene_anchor_pin_is_a_valid_consumes_ref(tmp_path):
    book = Ledger.load(tmp_path)
    doc = tmp_path / 'doc.md'
    doc.write_text('fixture')
    book.register('SCR', doc, 1, [])
    book.register('PLT', doc, 1, ['SCR@v1#S01'])
    assert Ledger.load(tmp_path).status('PLT') == 'current'


def test_bump_registers_the_next_version_and_clears_stale(tmp_path):
    book = Ledger.load(tmp_path)
    scr1 = tmp_path / 'scr1.md'; scr1.write_text('one')
    scr2 = tmp_path / 'scr2.md'; scr2.write_text('two')
    cnt1 = tmp_path / 'cnt1.md'; cnt1.write_text('cnt one')
    cnt2 = tmp_path / 'cnt2.md'; cnt2.write_text('cnt two')
    book.register('SCR', scr1, 1, [])
    book.register('CNT', cnt1, 1, ['SCR@v1'])
    book.register('SCR', scr2, 2, [])
    assert book.status('CNT') == 'stale'
    version = book.bump('CNT', cnt2, ['SCR@v2'])
    assert version == 2 and Ledger.load(tmp_path).status('CNT') == 'current'
    assert Ledger.load(tmp_path).resolve('CNT@v2')['consumes'] == ['SCR@v2']
