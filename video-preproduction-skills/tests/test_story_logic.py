"""DES-69 story logic gate (QA-LOGIC): promises, world rules, state carry-over, timeline.

Regression fixtures are a miniature of the 2026-12-18 "어의님, 오늘 당직입니다" case, whose
first QA passed shape metrics (hooks, counts) yet missed 13 story-logic defects.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/story_logic.py'
FIX = ROOT / 'tests/fixtures/story_logic'
sys.path.insert(0, str(ROOT / 'scripts'))
import story_logic as sl  # noqa: E402


def project(tmp_path: Path, name: str) -> Path:
    dst = tmp_path / name
    shutil.copytree(FIX / name, dst)
    return dst


def codes(findings: list[dict], severity: str | None = None) -> set[str]:
    return {f['code'] for f in findings if severity is None or f['severity'] == severity}


def kinds(findings: list[dict]) -> set[str]:
    return {f['kind'] for f in findings}


def write_ledger(root: Path, ledger: dict, scripts: dict[str, str] | None = None) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / 'story-logic.json').write_text(json.dumps(ledger, ensure_ascii=False), encoding='utf-8')
    for rel, text in (scripts or {}).items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding='utf-8')
    return root


def base(**over) -> dict:
    ledger = {'schema': 'story-logic-v1', 'series': 't', 'final_episode': 'EP06',
              'episodes': [{'id': f'EP0{n}', 'script': f'scripts/ep0{n}.md'} for n in range(1, 7)]}
    ledger.update(over)
    return ledger


def blank_scripts() -> dict[str, str]:
    return {f'scripts/ep0{n}.md': f'# {n}\n' for n in range(1, 7)}


# ---- applicability -------------------------------------------------------------------

def test_absent_ledger_is_open_for_non_serial(tmp_path):
    assert sl.check(tmp_path) == []


def test_serial_project_without_ledger_warns(tmp_path):
    brief = tmp_path / '00_brief'
    brief.mkdir()
    (brief / 'index.json').write_text(
        json.dumps({'serial_override': {'serial': True, 'reason': 'test'}}), encoding='utf-8')
    findings = sl.check(tmp_path)
    assert codes(findings) == {'LG00'}
    assert findings[0]['severity'] == 'warning'
    assert findings[0]['kind'] == 'ledger_missing'


def test_invalid_ledger_json_is_an_error(tmp_path):
    (tmp_path / 'story-logic.json').write_text('{not json', encoding='utf-8')
    findings = sl.check(tmp_path)
    assert [f['kind'] for f in findings] == ['ledger_invalid']
    assert findings[0]['severity'] == 'error'


# ---- LG01 / LG02 world rules -------------------------------------------------------------

def test_l01_forbidden_phrase_in_script_is_flagged(tmp_path):
    ledger = base(world_rules=[{'id': 'R1', 'text': 'x', 'keywords': ['약방'],
                                'forbidden_phrases': ['내 약방에는 없는'], 'introduced_ep': 'EP06'}])
    scripts = blank_scripts()
    scripts['scripts/ep01.md'] = '서이: 내 약방에는 없는 풀이오.\n'
    findings = sl.check(write_ledger(tmp_path, ledger, scripts))
    hit = [f for f in findings if f['kind'] == 'rule_text_conflict']
    assert len(hit) == 1
    assert hit[0]['code'] == 'LG01' and hit[0]['severity'] == 'warning'
    assert hit[0]['ep'] == 'EP01' and hit[0]['line'] == 1 and hit[0]['rule'] == 'R1'


def test_l01_lines_written_before_the_rule_existed_are_reviewed(tmp_path):
    """RC1: a rule introduced at EP06 must send EP01 lines that touch it to review."""
    ledger = base(world_rules=[{'id': 'R1', 'text': 'x', 'keywords': ['내성'], 'introduced_ep': 'EP06'}])
    scripts = blank_scripts()
    scripts['scripts/ep01.md'] = '서이: 독에 내성이 있소.\n'
    scripts['scripts/ep06.md'] = '서이: 내성을 길렀소.\n'
    findings = sl.check(write_ledger(tmp_path, ledger, scripts))
    predates = [f for f in findings if f['kind'] == 'rule_predates']
    assert [(f['ep'], f['severity']) for f in predates] == [('EP01', 'review')]


def test_l02_unreviewed_rule_then_ack_closes_it(tmp_path):
    ledger = base(world_rules=[{'id': 'R1', 'text': 'x', 'keywords': ['내성'], 'introduced_ep': 'EP06'}])
    scripts = blank_scripts()
    scripts['scripts/ep01.md'] = '서이: 독에 내성이 있소.\n'
    root = write_ledger(tmp_path, ledger, scripts)
    before = sl.check(root)
    assert 'rule_not_reviewed' in kinds(before)
    sl.retrofit_ack(root, 'R1', 'ep01 내성 언급은 새 규칙과 일치')
    after = sl.check(root)
    assert 'rule_not_reviewed' not in kinds(after) and 'rule_predates' not in kinds(after)


def test_l02_changing_a_rule_reopens_review(tmp_path):
    ledger = base(world_rules=[{'id': 'R1', 'text': 'v1', 'keywords': ['내성'], 'introduced_ep': 'EP06'}])
    scripts = blank_scripts()
    scripts['scripts/ep02.md'] = '내성\n'
    root = write_ledger(tmp_path, ledger, scripts)
    sl.retrofit_ack(root, 'R1', 'ok')
    assert 'rule_not_reviewed' not in kinds(sl.check(root))
    data = json.loads((root / 'story-logic.json').read_text(encoding='utf-8'))
    data['world_rules'][0]['text'] = 'v2'
    (root / 'story-logic.json').write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
    assert 'rule_not_reviewed' in kinds(sl.check(root))


def test_retrofit_lists_affected_lines(tmp_path):
    ledger = base(world_rules=[{'id': 'R1', 'text': 'x', 'keywords': ['내성'], 'introduced_ep': 'EP06'}])
    scripts = blank_scripts()
    scripts['scripts/ep03.md'] = 'a\n내성 있음\n'
    report = sl.retrofit(write_ledger(tmp_path, ledger, scripts))
    assert report[0]['rule'] == 'R1' and report[0]['reviewed'] is False
    assert report[0]['lines'] == [{'ep': 'EP03', 'line': 2, 'text': '내성 있음'}]


# ---- LG03 threads -----------------------------------------------------------------------

THREADS = [
    {'id': 'T1', 'kind': 'question', 'text': 'q', 'keywords': ['비서실'], 'opened_ep': 'EP04', 'closure': None},
    {'id': 'T2', 'kind': 'threat', 'text': 'q', 'keywords': ['환'], 'opened_ep': 'EP02', 'closure': 'carryover'},
    {'id': 'T3', 'kind': 'promise', 'text': 'q', 'keywords': ['약속'], 'opened_ep': 'EP02',
     'closure': 'carryover', 'carryover_note': '시즌2로 이월'},
]


def test_l03_open_thread_is_warning_in_lite_error_in_full(tmp_path):
    root = write_ledger(tmp_path, base(threads=THREADS), blank_scripts())
    lite = [f for f in sl.check(root, 'lite') if f['kind'] == 'thread_unresolved']
    full = [f for f in sl.check(root, 'full') if f['kind'] == 'thread_unresolved']
    assert [(f['ref'], f['severity']) for f in lite] == [('T1', 'warning')]
    assert [(f['ref'], f['severity']) for f in full] == [('T1', 'error')]


def test_l03_carryover_needs_a_note(tmp_path):
    root = write_ledger(tmp_path, base(threads=THREADS), blank_scripts())
    unexplained = [f for f in sl.check(root) if f['kind'] == 'carryover_unexplained']
    assert [f['ref'] for f in unexplained] == ['T2']


def test_l03_resolved_thread_needs_closing_episode(tmp_path):
    threads = [{'id': 'T9', 'kind': 'debt', 'text': 'q', 'keywords': ['x'], 'opened_ep': 'EP01',
                'closure': 'resolved'}]
    root = write_ledger(tmp_path, base(threads=threads), blank_scripts())
    assert 'thread_closing_ep_missing' in kinds(sl.check(root))


# ---- declared closures must be verifiable in the script text (author claims are not evidence) -----------------

def test_closure_claim_without_a_scene_is_flagged(tmp_path):
    threads = [{'id': 'T1', 'kind': 'question', 'text': 'q', 'keywords': ['x'], 'opened_ep': 'EP01',
                'closure': 'resolved', 'closed_ep': 'EP05', 'closure_keywords': ['체포']}]
    root = write_ledger(tmp_path, base(threads=threads), blank_scripts())
    lite = [f for f in sl.check(root, 'lite') if f['kind'] == 'closure_not_in_script']
    full = [f for f in sl.check(root, 'full') if f['kind'] == 'closure_not_in_script']
    assert lite[0]['severity'] == 'warning' and full[0]['severity'] == 'error'
    (root / 'scripts/ep05.md').write_text('[에필로그] 비서실장 체포.\n', encoding='utf-8')
    assert 'closure_not_in_script' not in kinds(sl.check(root, 'full'))


def test_resolution_claim_without_a_scene_is_flagged(tmp_path):
    status = [{'entity': '서이', 'axis': 'health', 'state': '맥이 닫힘', 'set_ep': 'EP02', 'resolved_ep': 'EP04',
               'resolution_keywords': ['마셨']}]
    root = write_ledger(tmp_path, base(status=status), blank_scripts())
    assert 'resolution_not_in_script' in kinds(sl.check(root))
    (root / 'scripts/ep04.md').write_text('서이: 탕을 마셨소.\n', encoding='utf-8')
    assert 'resolution_not_in_script' not in kinds(sl.check(root))


def test_closure_without_verification_keywords_is_only_a_review_item(tmp_path):
    threads = [{'id': 'T1', 'kind': 'question', 'text': 'q', 'keywords': ['x'], 'opened_ep': 'EP01',
                'closure': 'resolved', 'closed_ep': 'EP05'}]
    status = [{'entity': '서이', 'axis': 'health', 'state': 's', 'set_ep': 'EP02', 'resolved_ep': 'EP04'}]
    findings = sl.check(write_ledger(tmp_path, base(threads=threads, status=status), blank_scripts()))
    by_kind = {f['kind']: f['severity'] for f in findings}
    assert by_kind['closure_unverified'] == 'review' and by_kind['resolution_unverified'] == 'review'


# ---- LG04 orphan promises ---------------------------------------------------------------

def test_l04_event_cue_without_thread_goes_to_review(tmp_path):
    scripts = blank_scripts()
    scripts['scripts/ep05.md'] = '이사장: 즉시 해임하고 경찰에 고발하겠습니다.\n'
    findings = sl.check(write_ledger(tmp_path, base(), scripts))
    orphans = [f for f in findings if f['kind'] == 'orphan_event_candidate']
    assert [(f['ep'], f['severity']) for f in orphans] == [('EP05', 'review')]


def test_l04_cue_covered_by_a_thread_or_status_keyword_is_quiet(tmp_path):
    scripts = blank_scripts()
    scripts['scripts/ep05.md'] = '이사장: 즉시 해임하고 경찰에 고발하겠습니다.\n'
    ledger = base(status=[{'entity': '서이', 'axis': 'employment', 'state': '해임', 'set_ep': 'EP05',
                           'resolved_ep': 'EP06', 'keywords': ['해임']}])
    assert 'orphan_event_candidate' not in kinds(sl.check(write_ledger(tmp_path, ledger, scripts)))


def test_lg04_collapse_word_is_not_a_cue_by_itself(tmp_path):
    """'쓰러' appears in nearly every action/medical script line; it is not an event worth a review item."""
    scripts = blank_scripts()
    scripts['scripts/ep02.md'] = '[컷2: 군졸이 몸이 굳어 쓰러짐]\n환자가 쓰러졌습니다.\n'
    assert 'orphan_event_candidate' not in kinds(sl.check(write_ledger(tmp_path, base(), scripts)))


def test_lg04_skips_hook_labels_caption_lines_and_review_sections(tmp_path):
    scripts = blank_scripts()
    scripts['scripts/ep03.md'] = ('**▶ PART 4 끝 (6:00) 훅: 이사장이 서이를 해임한다**\n'
                                  '첫 컷 자막: `Episode 3 · Part 4 — 해임`\n'
                                  '이사장: 서이를 해임하겠습니다.\n'
                                  '## 3화 점검\n- 해임 상태: 12화에서 복직\n- 고발 후속은 에필로그\n'
                                  '## 부록\n경찰이 체포했다.\n')
    findings = [f for f in sl.check(write_ledger(tmp_path, base(), scripts)) if f['kind'] == 'orphan_event_candidate']
    assert [(f['ep'], f['line']) for f in findings] == [('EP03', 3), ('EP03', 8)]


# ---- LG05 state carry-over ----------------------------------------------------------------

def test_l05_unresolved_status_before_final(tmp_path):
    ledger = base(status=[{'entity': '서이', 'axis': 'employment', 'state': '해임', 'set_ep': 'EP04'}])
    root = write_ledger(tmp_path, ledger, blank_scripts())
    lite = [f for f in sl.check(root, 'lite') if f['kind'] == 'status_unresolved']
    full = [f for f in sl.check(root, 'full') if f['kind'] == 'status_unresolved']
    assert lite[0]['severity'] == 'warning' and full[0]['severity'] == 'error'


def test_l05_persistent_status_is_allowed(tmp_path):
    ledger = base(status=[{'entity': '서이', 'axis': 'health', 'state': '평생 복용', 'set_ep': 'EP04',
                           'persistent': True}])
    assert 'status_unresolved' not in kinds(sl.check(write_ledger(tmp_path, ledger, blank_scripts()), 'full'))


def test_l05_resolution_before_setting_is_an_error(tmp_path):
    ledger = base(status=[{'entity': '서이', 'axis': 'health', 'state': 'x', 'set_ep': 'EP05',
                           'resolved_ep': 'EP02'}])
    findings = sl.check(write_ledger(tmp_path, ledger, blank_scripts()))
    assert [f['severity'] for f in findings if f['kind'] == 'status_resolved_before_set'] == ['error']


# ---- LG06 timeline ----------------------------------------------------------------------

CHARS = [{'id': 'A', 'origin_order': 1, 'arrival_order': 2, 'arrival_ep': 'EP01', 'first_seen_ep': 'EP01'},
         {'id': 'B', 'origin_order': 2, 'arrival_order': 1, 'arrival_ep': 'pre_series', 'first_seen_ep': 'EP01'}]


def test_l06_nonlinear_arrival_must_be_declared(tmp_path):
    ledger = base(timeline={'non_linear': False, 'characters': CHARS})
    findings = sl.check(write_ledger(tmp_path, ledger, blank_scripts()))
    assert [(f['kind'], f['severity']) for f in findings if f['code'] == 'LG06'] == [('nonlinear_undeclared', 'error')]


def test_l06_declared_nonlinear_needs_a_basis(tmp_path):
    ledger = base(timeline={'non_linear': True, 'arrival_basis': '', 'characters': CHARS})
    findings = sl.check(write_ledger(tmp_path, ledger, blank_scripts()))
    assert 'nonlinear_basis_missing' in kinds(findings)


def test_l06_declared_with_basis_is_clean(tmp_path):
    ledger = base(timeline={'non_linear': True, 'arrival_basis': '문은 도착 시점을 맞추지 않는다',
                            'characters': CHARS})
    assert not [f for f in sl.check(write_ledger(tmp_path, ledger, blank_scripts())) if f['code'] == 'LG06']


def test_l06_character_seen_before_arrival(tmp_path):
    chars = [{'id': 'A', 'origin_order': 1, 'arrival_order': 1, 'arrival_ep': 'EP04', 'first_seen_ep': 'EP02'}]
    findings = sl.check(write_ledger(tmp_path, base(timeline={'characters': chars}), blank_scripts()))
    assert 'seen_before_arrival' in kinds(findings)


# ---- LG07 late introductions --------------------------------------------------------------

def test_l07_critical_entity_introduced_in_last_two_episodes_without_plant(tmp_path):
    ledger = base(entities=[{'id': '송 약사', 'introduced_ep': 'EP05', 'critical': True},
                            {'id': '민 기장', 'introduced_ep': 'EP05', 'critical': True, 'planted_ep': 'EP02'},
                            {'id': '엑스트라', 'introduced_ep': 'EP06'}])
    findings = [f for f in sl.check(write_ledger(tmp_path, ledger, blank_scripts())) if f['code'] == 'LG07']
    assert [f['ref'] for f in findings] == ['송 약사']


# ---- LG08 stakes visibility ---------------------------------------------------------------

def test_l08_cost_must_be_shown_three_episodes_before_the_end(tmp_path):
    ledger = base(motivations=[{'entity': '서이', 'want': 'w', 'cost_of_choice': '소란',
                                'cost_keywords': ['소란'], 'shown_scenes': []}])
    root = write_ledger(tmp_path, ledger, blank_scripts())
    lite = [f for f in sl.check(root, 'lite') if f['kind'] == 'cost_not_shown']
    full = [f for f in sl.check(root, 'full') if f['kind'] == 'cost_not_shown']
    assert lite[0]['severity'] == 'warning' and full[0]['severity'] == 'error'


def test_l08_shown_scene_must_actually_contain_the_cost(tmp_path):
    ledger = base(motivations=[{'entity': '서이', 'want': 'w', 'cost_of_choice': '소란',
                                'cost_keywords': ['소란'],
                                'shown_scenes': [{'ep': 'EP02', 'note': '소개'}]}])
    scripts = blank_scripts()
    root = write_ledger(tmp_path, ledger, scripts)
    assert 'cost_not_in_script' in kinds(sl.check(root))
    (root / 'scripts/ep02.md').write_text('서이: 소란이 울고 있었소.\n', encoding='utf-8')
    assert not {'cost_not_in_script', 'cost_not_shown'} & kinds(sl.check(root, 'full'))


def test_l08_scene_too_close_to_the_finale_does_not_count(tmp_path):
    ledger = base(motivations=[{'entity': '서이', 'want': 'w', 'cost_of_choice': '소란',
                                'cost_keywords': ['소란'], 'shown_scenes': [{'ep': 'EP05', 'note': 'late'}]}])
    scripts = blank_scripts()
    scripts['scripts/ep05.md'] = '소란\n'
    assert 'cost_not_shown' in kinds(sl.check(write_ledger(tmp_path, ledger, scripts)))


# ---- LG09 resources -----------------------------------------------------------------------

def test_l09_resource_increase_needs_a_declared_refill(tmp_path):
    series = {'EP01': 8, 'EP02': 7, 'EP03': 9}
    res = [{'id': '침통', 'unit': '대', 'series': series}]
    root = write_ledger(tmp_path, base(resources=res), blank_scripts())
    assert [f['severity'] for f in sl.check(root) if f['kind'] == 'resource_increase'] == ['error']
    res[0]['refills'] = ['EP03']
    write_ledger(tmp_path, base(resources=res), blank_scripts())
    assert 'resource_increase' not in kinds(sl.check(tmp_path))


def test_l09_negative_resource(tmp_path):
    res = [{'id': '침통', 'unit': '대', 'series': {'EP01': 1, 'EP02': -1}}]
    assert 'resource_negative' in kinds(sl.check(write_ledger(tmp_path, base(resources=res), blank_scripts())))


# ---- LG10 independent logic review ------------------------------------------------------------

def test_l10_missing_report_is_error_only_at_full(tmp_path):
    root = write_ledger(tmp_path, base(), blank_scripts())
    assert 'lgr_missing' not in {f['kind'] for f in sl.check(root, 'lite') if f['severity'] == 'error'}
    assert [f['severity'] for f in sl.check(root, 'full') if f['kind'] == 'lgr_missing'] == ['error']


def test_report_skeleton_is_incomplete_until_filled(tmp_path):
    root = write_ledger(tmp_path, base(), blank_scripts())
    out = sl.write_report(root)
    text = out.read_text(encoding='utf-8')
    assert '점검한 렌즈' in text and '점검하지 않은 렌즈' in text and 'reviewer_mode' in text
    assert 'lgr_incomplete' in kinds(sl.check(root, 'full'))
    out.write_text('# LGR-1\nreviewer_mode: inline\n## 점검한 렌즈\n- verified: structural — 개수\n'
                   '## 점검하지 않은 렌즈\n- 의미 점검\n', encoding='utf-8')
    assert not {'lgr_missing', 'lgr_incomplete'} & kinds(sl.check(root, 'full'))


def test_report_does_not_overwrite_an_existing_review(tmp_path):
    root = write_ledger(tmp_path, base(), blank_scripts())
    (root / 'LGR-1.md').write_text('keep me', encoding='utf-8')
    with pytest.raises(FileExistsError):
        sl.write_report(root)


# ---- regression: the 2026-12-18 case ---------------------------------------------------------------

def test_regression_defect_project_surfaces_the_known_holes(tmp_path):
    findings = sl.check(project(tmp_path, 'defect'), 'full')
    assert {'LG01', 'LG02', 'LG03', 'LG04', 'LG05', 'LG06', 'LG07', 'LG08', 'LG09', 'LG10'} <= codes(findings)
    assert {'rule_text_conflict', 'rule_predates', 'thread_unresolved', 'status_unresolved',
            'nonlinear_undeclared', 'late_introduction', 'cost_not_shown', 'resource_increase',
            'orphan_event_candidate', 'carryover_unexplained', 'resolution_not_in_script'} <= kinds(findings)
    assert codes(findings, 'error') >= {'LG03', 'LG05', 'LG06', 'LG08', 'LG09', 'LG10'}


def test_regression_fixed_project_is_clean_after_rule_review(tmp_path):
    root = project(tmp_path, 'fixed')
    pending = sl.check(root, 'full')
    assert kinds(pending) == {'rule_predates', 'rule_not_reviewed'}  # only the retrofit review remains
    sl.retrofit_ack(root, 'R1', '1화 대사를 "약방 장부에 없는"으로 수정 완료')
    assert sl.check(root, 'full') == []


# ---- CLI ----------------------------------------------------------------------------------------

def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


def test_cli_exit_codes_and_json(tmp_path):
    defect = project(tmp_path, 'defect')
    bad = run('check', str(defect), '--stage', 'full', '--json')
    assert bad.returncode == 1
    payload = json.loads(bad.stdout)
    assert payload['stage'] == 'full' and payload['counts']['error'] >= 1
    assert payload['findings'] == sl.check(defect, 'full')

    fixed = project(tmp_path, 'fixed')
    assert run('retrofit', str(fixed), '--ack', 'R1', '--note', 'ok').returncode == 0
    ok = run('check', str(fixed), '--stage', 'full')
    assert ok.returncode == 0, ok.stdout


def test_cli_strict_turns_warnings_into_failures(tmp_path):
    root = write_ledger(tmp_path, base(threads=THREADS[1:2]), blank_scripts())
    assert run('check', str(root)).returncode == 0
    assert run('check', str(root), '--strict').returncode == 1


def test_cli_usage_errors(tmp_path):
    assert run('check', str(tmp_path / 'nope')).returncode == 2
    assert run('retrofit', str(tmp_path)).returncode == 2


def test_cli_init_creates_a_loadable_ledger_and_never_overwrites(tmp_path):
    assert run('init', str(tmp_path), '--series', '시험').returncode == 0
    data = json.loads((tmp_path / 'story-logic.json').read_text(encoding='utf-8'))
    assert data['schema'] == 'story-logic-v1' and data['series'] == '시험'
    marker = tmp_path / 'story-logic.json'
    marker.write_text(json.dumps({**data, 'series': '바뀜'}, ensure_ascii=False), encoding='utf-8')
    assert run('init', str(tmp_path)).returncode == 1
    assert json.loads(marker.read_text(encoding='utf-8'))['series'] == '바뀜'


def test_output_is_deterministic(tmp_path):
    root = project(tmp_path, 'defect')
    assert json.dumps(sl.check(root, 'full'), ensure_ascii=False) == json.dumps(sl.check(root, 'full'), ensure_ascii=False)


def test_lgr_asset_matches_the_script_template():
    asset = (ROOT / 'story-writer/assets/LGR-1-template.md').read_text(encoding='utf-8')
    assert asset == sl.LGR_TEMPLATE.format(series='')


def _qa1_pass_project(root: Path) -> None:
    (root / 'qa').mkdir(parents=True, exist_ok=True)
    (root / 'qa/QAR-1.md').write_text('# QAR-1\nverdict: PASS\n', encoding='utf-8')


def test_stage_gate_blocks_qa1_at_season_boundary_for_lg03_and_lg05(tmp_path):
    from cp2 import stage_gate  # noqa: PLC0415

    # 1. Open thread (LG03) at final episode blocks QA1
    root_lg03 = write_ledger(tmp_path / 'lg03', base(threads=[THREADS[0]]), blank_scripts())
    _qa1_pass_project(root_lg03)
    res_lg03 = stage_gate.evaluate(root_lg03)
    assert res_lg03['stages']['QA1']['exit'] is False
    assert any(p.startswith('QA-LOGIC LG03:') for p in res_lg03['stages']['QA1']['problems'])

    # 2. Unresolved status (LG05) at final episode blocks QA1
    unresolved = {'entity': '주인공', 'axis': 'employment', 'state': '해임', 'set_ep': 'EP01',
                  'resolved_ep': None, 'resolution_keywords': ['복직'], 'persistent': False, 'keywords': ['해임']}
    root_lg05 = write_ledger(tmp_path / 'lg05', base(status=[unresolved]), blank_scripts())
    _qa1_pass_project(root_lg05)
    res_lg05 = stage_gate.evaluate(root_lg05)
    assert res_lg05['stages']['QA1']['exit'] is False
    assert any(p.startswith('QA-LOGIC LG05:') for p in res_lg05['stages']['QA1']['problems'])

    # 3. Fixed fixture at final episode passes QA1
    fixed = project(tmp_path, 'fixed')
    _qa1_pass_project(fixed)
    res_fixed = stage_gate.evaluate(fixed)
    assert not any(p.startswith('QA-LOGIC ') for p in res_fixed['stages']['QA1']['problems'])
    assert res_fixed['stages']['QA1']['exit'] is True

    # 4. Mid-season (final_episode not yet in episodes) does not block QA1
    mid_data = base(threads=[THREADS[0]], status=[unresolved])
    mid_data['final_episode'] = 'EP12'
    root_mid = write_ledger(tmp_path / 'mid', mid_data, blank_scripts())
    _qa1_pass_project(root_mid)
    res_mid = stage_gate.evaluate(root_mid)
    assert res_mid['stages']['QA1']['exit'] is True

    # 5. Project without story-logic.json is unaffected
    no_logic = tmp_path / 'no_logic'
    _qa1_pass_project(no_logic)
    res_none = stage_gate.evaluate(no_logic)
    assert res_none['stages']['QA1']['exit'] is True
