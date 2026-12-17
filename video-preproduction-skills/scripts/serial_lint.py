#!/usr/bin/env python3
"""Serial (episodic) narrative lint — DES-17 enforcement.

Checks an episode-based board index for the failure mode documented in
docs/design/17-episodic-serial-contract.md: an episode that opens on scenery,
ends on a conclusion, or leaves the world state unchanged.

Codes
  EP01  episode's first cut has no hook_type
  EP02  episode's last cut has no new_info / open_question
  EP03  episode start/end state identical (stasis)
  EP04  SYN is missing STK / antagonist / EPQ-01 (needs --bible)
  EP05  caption contains schedule or source leakage

Cross-episode continuity (warning mode, findings carry severity=warning and
do not fail the lint): with --series-bible (or a series-bible.json found at
the project root / beside the board) the EPQ/foreshadow ledgers, axis state
boundaries, forbidden states, recap/compilation/season badges and the
knowledge-asymmetry review queue from serial_continuity.py are reported
under EP02 (EPQ ledger) / EP03 (state) / EP04 (bible) with a `kind` field.
A missing series-bible on a serial project warns (EP04) instead of passing
silently.  EP04 field checks require field form (heading or `STK:` label)
outside HTML comments and code fences; a bare word mention no longer passes.

Usage
  python3 scripts/serial_lint.py --project 04_board [--bible 02_bible]
      [--series-bible series-bible.json] [--compilation] [--json]
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import serial_continuity as sc  # noqa: E402

EMPTY = {'', '—', '-', 'none', 'n/a', 'na'}
HOOKS = {'H1', 'H2', 'H3', 'H4', 'H5'}
LEAK = re.compile(r'(유튜브|핫소재|벤치마크|레퍼런스|소재\s*출처|\d+화는\s*(아침|저녁|밤|곧|내일))')


def has(value: str | None) -> bool:
    return (value or '').strip().lower() not in EMPTY


def find_index(project: Path) -> Path | None:
    for candidate in (project / 'index.csv', project / '04_board' / 'index.csv'):
        if candidate.is_file():
            return candidate
    return None


def group_by_episode(rows: list[dict]) -> dict[str, list[dict]]:
    if any((r.get('episode') or '').strip() for r in rows):
        out: dict[str, list[dict]] = {}
        for row in rows:
            ep = (row.get('episode') or 'EP00').strip() or 'EP00'
            out.setdefault(ep, []).append(row)
        return out
    return {'EP00': rows}


def check_board(index: Path) -> list[dict]:
    with index.open(newline='', encoding='utf-8-sig') as stream:
        rows = list(csv.DictReader(stream))
    findings: list[dict] = []
    if not rows:
        return [{'code': 'EP01', 'entity': 'index', 'message': 'index has no cuts'}]

    episodes = group_by_episode(rows)
    if list(episodes) == ['EP00']:
        findings.append({'code': 'EP01', 'entity': 'index',
                         'message': 'no episode column; serial checks ran on the whole board'})

    for ep, cuts in episodes.items():
        first, last = cuts[0], cuts[-1]
        hook = (first.get('hook_type') or '').strip()
        if not has(hook):
            findings.append({'code': 'EP01', 'entity': f'{ep}.{first.get("cut", "?")}',
                             'message': 'episode first cut has no hook_type (opens on scenery)'})
        elif hook.upper() not in HOOKS:
            findings.append({'code': 'EP01', 'entity': f'{ep}.{first.get("cut", "?")}',
                             'message': f'hook_type "{hook}" is not one of H1-H5'})

        if not has(last.get('new_info')):
            findings.append({'code': 'EP02', 'entity': f'{ep}.{last.get("cut", "?")}',
                             'message': 'episode last cut has no new_info for the viewer'})
        if not has(last.get('open_question')):
            findings.append({'code': 'EP02', 'entity': f'{ep}.{last.get("cut", "?")}',
                             'message': 'episode last cut leaves no open_question'})

        state_in = (first.get('state_in') or '').strip()
        state_out = (last.get('state_out') or '').strip()
        if not has(state_in) or not has(state_out):
            findings.append({'code': 'EP03', 'entity': ep,
                             'message': 'state_in/state_out missing; episode change cannot be verified'})
        elif state_in == state_out:
            findings.append({'code': 'EP03', 'entity': ep,
                             'message': f'episode ends in the same world state as it began ({state_in})'})

        caption = (last.get('caption') or '').strip()
        if caption and LEAK.search(caption):
            findings.append({'code': 'EP05', 'entity': f'{ep}.{last.get("cut", "?")}',
                             'message': 'caption leaks schedule or source material'})
    return findings


def board_summary(index: Path) -> tuple[list[dict], list[dict], dict]:
    """Per-episode board facts + utterances + end-state candidates (CTY last
    cut state_out is proposed as the episode end state, never auto-confirmed)."""
    with index.open(newline='', encoding='utf-8-sig') as stream:
        rows = list(csv.DictReader(stream))
    episodes, utterances, candidates = [], [], {}
    for ep, cuts in group_by_episode(rows).items():
        first, last = cuts[0], cuts[-1]
        episodes.append({'id': ep, 'hook_type': (first.get('hook_type') or '').strip(),
                         'open_question': (last.get('open_question') or '').strip(),
                         'cliffhanger': (last.get('caption') or '').strip()})
        if has(last.get('state_out')):
            candidates[ep] = last['state_out'].strip()
        for row in cuts:
            speakers = [t.strip() for t in re.split(r'[,;/]', row.get('speakers_onscreen') or '') if t.strip()]
            for field in ('dialogue', 'caption'):
                text = (row.get(field) or '').strip()
                if text and text.lower() not in EMPTY:
                    utterances.append({'episode': ep, 'speaker': speakers[0] if speakers else None,
                                       'text': text, 'source': f'board.{field}'})
    return episodes, utterances, candidates


_KIND_CODE = {'epq': 'EP02', 'foreshadow': 'EP02', 'recap': 'EP02', 'season': 'EP02',
              'compilation': 'EP02', 'fixed_term': 'EP04'}


def check_series_bible(path: Path | None, *, board_episodes, utterances,
                       compilation: bool = False) -> tuple[list[dict], list[dict], dict]:
    """Warning-mode cross-episode checks; missing bible warns, never blocks."""
    if path is None or not Path(path).is_file():
        return ([{'code': 'EP04', 'kind': 'series_bible_missing', 'severity': 'warning',
                  'entity': 'series-bible.json',
                  'message': 'serial board has no series-bible.json; cross-episode continuity '
                             'is unchecked (warning mode). Draft: scripts/series_bible.py draft '
                             '--board 04_board/index.csv'}], [], {'bible_present': False})
    data = sc._read_json(Path(path))
    if data is None:
        return ([{'code': 'EP04', 'kind': 'bible_unreadable', 'severity': 'error',
                  'entity': str(path), 'message': 'series-bible.json unreadable (invalid JSON)'}],
                [], {'bible_present': True})
    analysis = sc.analyze_bible(data, serial=True, compilation=compilation,
                                utterances=utterances, board_episodes=board_episodes)
    findings = []
    for f in analysis['findings']:
        code = next((c for prefix, c in _KIND_CODE.items() if f['kind'].startswith(prefix)), 'EP03')
        if f['kind'].startswith(('bible_', 'entity_', 'forbidden_legacy')):
            code = 'EP04'
        findings.append({'code': code, **f})
    return findings, analysis['review_queue'], {**analysis['badges'], 'bible_present': True}


def check_bible(bible: Path) -> list[dict]:
    findings: list[dict] = []
    texts = []
    for pattern in ('**/SYN*.md', '**/PLT*.md', '**/*SYN*', '**/*PLT*'):
        for path in bible.glob(pattern):
            if path.is_file():
                texts.append(path.read_text(encoding='utf-8', errors='ignore'))
    if not texts:
        raise FileNotFoundError(f'no SYN/PLT documents found under {bible}')
    blob = '\n'.join(texts)
    for field, label in (('STK', 'stakes (what the character can lose)'),
                         ('antagonist', 'on-screen obstruction'),
                         ('EPQ', 'episode question')):
        if not sc.has_field(blob, field):
            findings.append({'code': 'EP04', 'entity': 'SYN',
                             'message': f'missing {label} field ({field}: heading or label line, '
                                        'outside comments/code fences)'})
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--project', required=True, type=Path, help='board dir, or root containing 04_board/index.csv')
    parser.add_argument('--bible', type=Path, help='bible dir to check SYN/PLT fields (EP04)')
    parser.add_argument('--series-bible', type=Path,
                        help='series-bible.json for cross-episode continuity (warning mode); '
                             'auto-detected at project root when omitted')
    parser.add_argument('--compilation', action='store_true',
                        help='merged/compilation cut: duplicate hook/cliffhanger + recap badges')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()

    index = find_index(args.project)
    if index is None:
        payload = {'ok': False, 'findings': [{'code': 'EP01', 'entity': 'index', 'message': 'index.csv not found'}]}
        print(json.dumps(payload, ensure_ascii=False) if args.json else 'index.csv not found', file=sys.stdout if args.json else sys.stderr)
        return 2

    findings = check_board(index)
    board_eps, utterances, end_candidates = board_summary(index)
    series_bible = args.series_bible
    if series_bible is None:
        for candidate in (args.project / 'series-bible.json',
                          args.project.parent / 'series-bible.json',
                          index.parent.parent / 'series-bible.json'):
            if candidate.is_file():
                series_bible = candidate
                break
    sb_findings, review_queue, badges = check_series_bible(
        series_bible, board_episodes=board_eps, utterances=utterances,
        compilation=args.compilation)
    findings += sb_findings
    badges = {**badges, 'end_state_candidates': end_candidates}
    if args.bible:
        try:
            findings += check_bible(args.bible)
        except FileNotFoundError as exc:
            findings.append({'code': 'EP04', 'entity': 'SYN', 'message': str(exc)})

    errors = [f for f in findings if f.get('severity') != 'warning']
    warnings = [f for f in findings if f.get('severity') == 'warning']
    ok = not errors
    if args.json:
        print(json.dumps({'ok': ok, 'index': str(index), 'findings': findings,
                          'warnings': len(warnings), 'badges': badges,
                          'review_queue': review_queue}, ensure_ascii=False, indent=1))
    else:
        print(f'{"PASS" if ok else "REVISE"}  {index}')
        for item in findings:
            mark = 'warn' if item.get('severity') == 'warning' else '    '
            print(f'  {mark} {item["code"]}  {item["entity"]}  {item["message"]}')
        for item in review_queue:
            print(f'  review  {item["episode"]}  {item["message"]}')
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
