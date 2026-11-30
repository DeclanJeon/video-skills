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

Usage
  python3 scripts/serial_lint.py --project 04_board [--bible 01_bible] [--json]
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

EMPTY = {'', '—', '-', 'none', 'n/a', 'na'}
HOOKS = {'H1', 'H2', 'H3', 'H4', 'H5'}
LEAK = re.compile(r'(유튜브|핫소재|벤치마크|레퍼런스|소재\s*출처|\d+화는\s*(아침|저녁|밤|곧|내일))')
SKIP = {'none', 'n/a', 'na', ''}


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
        elif hook.upper() not in HOOKS and hook.lower() not in SKIP:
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
        if not re.search(rf'\b{field}\b', blob):
            findings.append({'code': 'EP04', 'entity': 'SYN',
                             'message': f'missing {label} field ({field})'})
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--project', required=True, type=Path, help='board dir, or root containing 04_board/index.csv')
    parser.add_argument('--bible', type=Path, help='bible dir to check SYN/PLT fields (EP04)')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()

    index = find_index(args.project)
    if index is None:
        payload = {'ok': False, 'findings': [{'code': 'EP01', 'entity': 'index', 'message': 'index.csv not found'}]}
        print(json.dumps(payload, ensure_ascii=False) if args.json else 'index.csv not found', file=sys.stdout if args.json else sys.stderr)
        return 2

    findings = check_board(index)
    if args.bible:
        try:
            findings += check_bible(args.bible)
        except FileNotFoundError as exc:
            findings.append({'code': 'EP04', 'entity': 'SYN', 'message': str(exc)})

    ok = not findings
    if args.json:
        print(json.dumps({'ok': ok, 'index': str(index), 'findings': findings}, ensure_ascii=False, indent=1))
    else:
        print(f'{"PASS" if ok else "REVISE"}  {index}')
        for item in findings:
            print(f'  {item["code"]}  {item["entity"]}  {item["message"]}')
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
