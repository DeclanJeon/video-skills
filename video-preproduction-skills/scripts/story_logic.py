#!/usr/bin/env python3
"""Story logic gate QA-LOGIC (DES-69): promises, world rules, state carry-over, timeline.

Shape metrics (hooks, beat counts, QA1 audience reaction) cannot tell whether a script kept the
promises it made.  This gate reads a project ledger ``story-logic.json`` plus the script text and
surfaces candidates for a human/independent reviewer.  It never claims a story is logically sound:
every finding is a candidate, and a pass only means "no declared promise is open".

story-logic.json (project root, schema ``story-logic-v1``)
  {"schema": "story-logic-v1", "series": str, "final_episode": "EP12",
   "episodes": [{"id": "EP01", "script": "scripts/ep01.md"}, ...],
   "event_cues": ["해임", ...],                  # optional extra LG04 cue words
   "world_rules": [{"id": "R1", "text": str, "keywords": [...], "forbidden_phrases": [...],
                    "introduced_ep": "EP06", "cost": str, "version": 1}],
   "rule_reviews": [{"rule": "R1", "hash": "...", "note": str}],   # written by `retrofit --ack`
   "timeline": {"non_linear": bool, "arrival_basis": str,
                "characters": [{"id", "origin_order", "arrival_order",
                                "arrival_ep": "EP01"|"pre_series", "first_seen_ep"}]},
   "threads": [{"id": "T1", "kind": "question|threat|promise|debt|relationship|status", "text": str,
                "keywords": [...], "opened_ep": "EP04", "closure": null|"resolved"|"carryover"|"dropped",
                "closed_ep": "EP12", "closure_keywords": [...],   # words that must appear in closed_ep
                "carryover_note": str, "dropped_note": str}],
   "status": [{"entity", "axis": "health|status|legal|employment", "state", "set_ep",
               "resolved_ep", "resolution_keywords": [...], "persistent": bool, "keywords": [...]}],
   "entities": [{"id", "introduced_ep", "planted_ep", "critical": bool}],
   "motivations": [{"entity", "want", "cost_of_choice", "cost_keywords": [...],
                    "shown_scenes": [{"ep", "note"}]}],
   "resources": [{"id", "unit", "series": {"EP01": 8, ...}, "refills": ["EP05"]}]}

Checks (finding ``code``):
  LG00 ledger missing/invalid (serial project without a ledger only warns)
  LG01 rule/text: forbidden phrase present; lines written before the rule existed (review)
  LG02 rule changed or never reviewed after scripts exist (retrofit propagation)
  LG03 threads still open at the end (error in ``full``); carryover/drop without a note;
      a claimed closure whose keywords are absent from the closing episode (author claims are
      not evidence)
  LG04 event cues (arrest, firing, poisoning...) no thread/status covers (review candidates)
  LG05 negative state set and never resolved or declared persistent; a claimed resolution whose
      keywords are absent from the resolving episode
  LG06 non-linear arrival must be declared and explained; character seen before arrival
  LG07 critical entity introduced in the last two episodes with no earlier plant
  LG08 cost of the protagonist's final choice never shown >= 3 episodes before the end
  LG09 countable resources that increase without a declared refill or go negative
  LG10 independent logic review report (LGR-1.md) missing/incomplete (error in ``full``)

CLI:
  story_logic.py init PROJECT [--series NAME]
  story_logic.py check PROJECT [--stage lite|full] [--json] [--strict]
  story_logic.py retrofit PROJECT [--ack RULE_ID --note TEXT] [--json]
  story_logic.py report PROJECT
Exit: 0 ok (warnings/reviews only), 1 errors (or warnings under --strict, or init refusing to
overwrite), 2 usage.  ``review`` findings never fail the exit code.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

SCHEMA = 'story-logic-v1'
LEDGER = 'story-logic.json'
STAGES = ('lite', 'full')
# '쓰러' (collapse) is deliberately absent: it appears in almost every action/medical line.
DEFAULT_CUES = ('체포', '구속', '해임', '고발', '중독', '실종', '납치', '수배', '정직', '사망')
CUE_CAP_PER_EPISODE = 10
PREDATE_CAP_PER_RULE = 10
LGR_PLACEHOLDER = 'TODO'
LGR_PATHS = ('LGR-1.md', '01_story/LGR-1.md')

__all__ = ['check', 'retrofit', 'retrofit_ack', 'write_report', 'init_ledger', 'rule_hash', 'main']


# ---- ledger and script access -----------------------------------------------------------------

def ep_num(value) -> int | None:
    """EP12 -> 12.  'pre_series' -> 0.  Anything else -> None."""
    if value == 'pre_series':
        return 0
    match = re.search(r'(\d+)', str(value or ''))
    return int(match.group(1)) if match else None


def load_ledger(project: Path) -> dict | None:
    path = Path(project) / LEDGER
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data, dict):
        raise ValueError('ledger root must be an object')
    return data


def save_ledger(project: Path, ledger: dict) -> None:
    (Path(project) / LEDGER).write_text(
        json.dumps(ledger, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def read_scripts(project: Path, ledger: dict) -> tuple[dict[str, list[str]], list[dict]]:
    """Episode id -> script lines, plus findings for unreadable scripts."""
    scripts: dict[str, list[str]] = {}
    findings: list[dict] = []
    for entry in ledger.get('episodes') or []:
        ep, rel = entry.get('id'), entry.get('script')
        if not ep or not rel:
            continue
        path = Path(project) / rel
        if not path.is_file():
            findings.append(add_finding('LG00', 'warning', 'script_missing',
                                    f'{ep}: script file not found: {rel}', ep=ep))
            continue
        scripts[ep] = path.read_text(encoding='utf-8').splitlines()
    return scripts, findings


def add_finding(code: str, severity: str, kind: str, message: str, **extra) -> dict:
    out = {'code': code, 'severity': severity, 'kind': kind, 'message': message}
    out.update({k: v for k, v in extra.items() if v is not None})
    return out


def final_number(ledger: dict) -> int | None:
    final = ep_num(ledger.get('final_episode'))
    if final is not None:
        return final
    numbers = [ep_num(e.get('id')) for e in ledger.get('episodes') or []]
    numbers = [n for n in numbers if n is not None]
    return max(numbers) if numbers else None


def sorted_eps(scripts: dict[str, list[str]]) -> list[str]:
    return sorted(scripts, key=lambda e: (ep_num(e) if ep_num(e) is not None else 10**9, e))


def stage_severity(stage: str, lite: str = 'warning', full: str = 'error') -> str:
    return full if stage == 'full' else lite


# ---- world rules (LG01/LG02) --------------------------------------------------------------------------

def rule_hash(rule: dict) -> str:
    material = {k: rule.get(k) for k in ('text', 'keywords', 'forbidden_phrases', 'cost', 'version')}
    blob = json.dumps(material, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(blob.encode('utf-8')).hexdigest()[:16]


def reviewed_hashes(ledger: dict) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for item in ledger.get('rule_reviews') or []:
        out.setdefault(str(item.get('rule')), set()).add(str(item.get('hash')))
    return out


def keyword_lines(scripts: dict[str, list[str]], keywords: list[str]) -> list[dict]:
    hits = []
    for ep in sorted_eps(scripts):
        for number, text in enumerate(scripts[ep], 1):
            if any(k and k in text for k in keywords):
                hits.append({'ep': ep, 'line': number, 'text': text.strip()})
    return hits


def check_rules(ledger: dict, scripts: dict[str, list[str]]) -> list[dict]:
    findings: list[dict] = []
    reviews = reviewed_hashes(ledger)
    for rule in ledger.get('world_rules') or []:
        rid = str(rule.get('id'))
        keywords = [str(k) for k in rule.get('keywords') or []]
        for phrase in rule.get('forbidden_phrases') or []:
            for ep in sorted_eps(scripts):
                for number, text in enumerate(scripts[ep], 1):
                    if phrase and phrase in text:
                        findings.append(add_finding(
                            'LG01', 'warning', 'rule_text_conflict',
                            f'{rid} makes this line false: "{phrase}"', ep=ep, line=number, rule=rid))
        acknowledged = rule_hash(rule) in reviews.get(rid, set())
        hits = keyword_lines(scripts, keywords)
        if hits and not acknowledged:
            findings.append(add_finding(
                'LG02', 'warning', 'rule_not_reviewed',
                f'{rid} changed or was never reviewed; {len(hits)} script line(s) mention it '
                f'(run `retrofit --ack {rid} --note ...` after checking them)', rule=rid))
            introduced = ep_num(rule.get('introduced_ep'))
            if introduced is not None:
                early = [h for h in hits if (ep_num(h['ep']) or 0) < introduced][:PREDATE_CAP_PER_RULE]
                for hit in early:
                    findings.append(add_finding(
                        'LG01', 'review', 'rule_predates',
                        f'line written before {rid} existed (EP{introduced:02d}): {hit["text"][:60]}',
                        ep=hit['ep'], line=hit['line'], rule=rid))
    return findings


def retrofit(project: Path) -> list[dict]:
    """Per rule: review state and every script line that mentions it (for retrofit propagation)."""
    ledger = load_ledger(project)
    if ledger is None:
        raise FileNotFoundError(f'{LEDGER} not found in {project}')
    scripts, _ = read_scripts(project, ledger)
    reviews = reviewed_hashes(ledger)
    out = []
    for rule in ledger.get('world_rules') or []:
        rid = str(rule.get('id'))
        out.append({'rule': rid, 'hash': rule_hash(rule),
                    'reviewed': rule_hash(rule) in reviews.get(rid, set()),
                    'lines': keyword_lines(scripts, [str(k) for k in rule.get('keywords') or []])})
    return out


def retrofit_ack(project: Path, rule_id: str, note: str) -> dict:
    ledger = load_ledger(project)
    if ledger is None:
        raise FileNotFoundError(f'{LEDGER} not found in {project}')
    rules = {str(r.get('id')): r for r in ledger.get('world_rules') or []}
    if rule_id not in rules:
        raise KeyError(f'unknown rule {rule_id}')
    if not note.strip():
        raise ValueError('an acknowledgement needs a note')
    entry = {'rule': rule_id, 'hash': rule_hash(rules[rule_id]), 'note': note.strip()}
    ledger.setdefault('rule_reviews', []).append(entry)
    save_ledger(project, ledger)
    return entry


# ---- threads and state (LG03/LG04/LG05) -----------------------------------------------------------------

def verify_in_script(scripts: dict[str, list[str]], ep, keywords: list[str]) -> bool | None:
    """True/False when the episode script is readable; None when it cannot be checked."""
    lines = scripts.get(str(ep))
    if lines is None:
        return None
    return any(k and k in line for line in lines for k in keywords)


def check_threads(ledger: dict, scripts: dict[str, list[str]], stage: str) -> list[dict]:
    findings = []
    for thread in ledger.get('threads') or []:
        tid = str(thread.get('id'))
        closure = thread.get('closure')
        if not closure and not thread.get('closed_ep'):
            findings.append(add_finding('LG03', stage_severity(stage), 'thread_unresolved',
                                    f'{tid} ({thread.get("text", "")}) opened {thread.get("opened_ep")} '
                                    'and has no closure', ref=tid, ep=thread.get('opened_ep')))
        elif closure == 'resolved' and not thread.get('closed_ep'):
            findings.append(add_finding('LG03', 'warning', 'thread_closing_ep_missing',
                                    f'{tid} is resolved but names no closing episode', ref=tid))
        elif closure == 'resolved':
            keywords = [str(k) for k in thread.get('closure_keywords') or []]
            if not keywords:
                findings.append(add_finding('LG03', 'review', 'closure_unverified',
                                        f'{tid} claims closure in {thread.get("closed_ep")} but lists no '
                                        'closure_keywords to verify it against the script', ref=tid,
                                        ep=thread.get('closed_ep')))
            elif verify_in_script(scripts, thread.get('closed_ep'), keywords) is False:
                findings.append(add_finding('LG03', stage_severity(stage), 'closure_not_in_script',
                                        f'{tid} claims closure in {thread.get("closed_ep")} but none of '
                                        f'{keywords} appears in that script', ref=tid,
                                        ep=thread.get('closed_ep')))
        elif closure == 'carryover' and not str(thread.get('carryover_note') or '').strip():
            findings.append(add_finding('LG03', 'warning', 'carryover_unexplained',
                                    f'{tid} is carried over without saying why', ref=tid))
        elif closure == 'dropped' and not str(thread.get('dropped_note') or '').strip():
            findings.append(add_finding('LG03', 'warning', 'drop_unexplained',
                                    f'{tid} is dropped without saying why', ref=tid))
    return findings


META_LINE = re.compile(r'^\s*(\*\*▶|첫 컷 자막)')
HEADING = re.compile(r'^\s*#{1,6}\s+(.*)$')


def story_lines(lines: list[str]):
    """(line number, text) for narrative lines only: skips hook/caption labels and sections whose
    heading says it is a review/checklist ("점검"), which describe the story instead of telling it."""
    in_review = False
    for number, text in enumerate(lines, 1):
        heading = HEADING.match(text)
        if heading:
            in_review = '점검' in heading.group(1)
            continue
        if in_review or META_LINE.match(text):
            continue
        yield number, text


def check_event_cues(ledger: dict, scripts: dict[str, list[str]]) -> list[dict]:
    cues = list(DEFAULT_CUES) + [str(c) for c in ledger.get('event_cues') or []]
    covered = [str(k) for t in ledger.get('threads') or [] for k in t.get('keywords') or []]
    covered += [str(k) for s in ledger.get('status') or [] for k in s.get('keywords') or []]
    findings = []
    for ep in sorted_eps(scripts):
        count = 0
        for number, text in story_lines(scripts[ep]):
            if count >= CUE_CAP_PER_EPISODE:
                break
            if any(c in text for c in cues) and not any(k and k in text for k in covered):
                findings.append(add_finding('LG04', 'review', 'orphan_event_candidate',
                                        f'event with no thread/status entry: {text.strip()[:70]}',
                                        ep=ep, line=number))
                count += 1
    return findings


def check_status(ledger: dict, scripts: dict[str, list[str]], stage: str) -> list[dict]:
    findings = []
    final = final_number(ledger)
    for item in ledger.get('status') or []:
        ref = f'{item.get("entity")}:{item.get("axis")}'
        set_n, res_n = ep_num(item.get('set_ep')), ep_num(item.get('resolved_ep'))
        if set_n is not None and res_n is not None and res_n < set_n:
            findings.append(add_finding('LG05', 'error', 'status_resolved_before_set',
                                    f'{ref} resolves ({item.get("resolved_ep")}) before it is set '
                                    f'({item.get("set_ep")})', ref=ref))
        elif item.get('resolved_ep') and not item.get('persistent'):
            keywords = [str(k) for k in item.get('resolution_keywords') or []]
            if not keywords:
                findings.append(add_finding('LG05', 'review', 'resolution_unverified',
                                        f'{ref} claims resolution in {item.get("resolved_ep")} but lists no '
                                        'resolution_keywords to verify it against the script', ref=ref,
                                        ep=item.get('resolved_ep')))
            elif verify_in_script(scripts, item.get('resolved_ep'), keywords) is False:
                findings.append(add_finding('LG05', stage_severity(stage), 'resolution_not_in_script',
                                        f'{ref} claims resolution in {item.get("resolved_ep")} but none of '
                                        f'{keywords} appears in that script', ref=ref,
                                        ep=item.get('resolved_ep')))
        elif not item.get('resolved_ep') and not item.get('persistent'):
            at_finale = final is not None and set_n is not None and set_n >= final
            findings.append(add_finding(
                'LG05', 'warning' if at_finale else stage_severity(stage),
                'status_unresolved_at_finale' if at_finale else 'status_unresolved',
                f'{ref} "{item.get("state")}" set in {item.get("set_ep")} is never resolved '
                'or declared persistent', ref=ref, ep=item.get('set_ep')))
    return findings


# ---- timeline, introductions, stakes, resources (LG06-LG09) -----------------------------------------------

def check_timeline(ledger: dict) -> list[dict]:
    timeline = ledger.get('timeline') or {}
    chars = [c for c in timeline.get('characters') or [] if isinstance(c, dict)]
    findings = []
    ordered = [c for c in chars if isinstance(c.get('origin_order'), int) and isinstance(c.get('arrival_order'), int)]
    inversion = any(a['origin_order'] < b['origin_order'] and a['arrival_order'] > b['arrival_order']
                    for a in ordered for b in ordered)
    if inversion and not timeline.get('non_linear'):
        findings.append(add_finding('LG06', 'error', 'nonlinear_undeclared',
                                'characters arrive in a different order than they originate; '
                                'declare timeline.non_linear and explain it'))
    if timeline.get('non_linear') and not str(timeline.get('arrival_basis') or '').strip():
        findings.append(add_finding('LG06', 'error', 'nonlinear_basis_missing',
                                'non_linear is declared without timeline.arrival_basis'))
    for char in chars:
        arrival, seen = ep_num(char.get('arrival_ep')), ep_num(char.get('first_seen_ep'))
        if arrival and seen is not None and seen < arrival:
            findings.append(add_finding('LG06', 'warning', 'seen_before_arrival',
                                    f'{char.get("id")} is seen in {char.get("first_seen_ep")} before arriving '
                                    f'in {char.get("arrival_ep")}', ref=str(char.get('id'))))
    return findings


def check_entities(ledger: dict) -> list[dict]:
    final = final_number(ledger)
    findings = []
    for entity in ledger.get('entities') or []:
        introduced, planted = ep_num(entity.get('introduced_ep')), ep_num(entity.get('planted_ep'))
        if (entity.get('critical') and final is not None and introduced is not None
                and introduced >= final - 1 and (planted is None or planted >= introduced)):
            findings.append(add_finding('LG07', 'warning', 'late_introduction',
                                    f'{entity.get("id")} matters to the ending but is introduced in '
                                    f'{entity.get("introduced_ep")} with no earlier plant',
                                    ref=str(entity.get('id')), ep=entity.get('introduced_ep')))
    return findings


def check_motivations(ledger: dict, scripts: dict[str, list[str]], stage: str) -> list[dict]:
    final = final_number(ledger)
    findings = []
    for item in ledger.get('motivations') or []:
        cost = str(item.get('cost_of_choice') or '').strip()
        if not cost or final is None:
            continue
        keywords = [str(k) for k in item.get('cost_keywords') or []] or [cost]
        ref = str(item.get('entity'))
        early = [s for s in item.get('shown_scenes') or []
                 if (ep_num(s.get('ep')) is not None and ep_num(s.get('ep')) <= final - 3)]
        if not early:
            findings.append(add_finding('LG08', stage_severity(stage), 'cost_not_shown',
                                    f'{ref}: the cost of the final choice ("{cost}") is not shown at least '
                                    '3 episodes before the end', ref=ref))
            continue
        present = any(any(k in line for k in keywords)
                      for s in early for line in scripts.get(s.get('ep'), []))
        if not present:
            findings.append(add_finding('LG08', 'warning', 'cost_not_in_script',
                                    f'{ref}: shown scenes {[s.get("ep") for s in early]} never mention '
                                    f'"{cost}" in the script text', ref=ref))
    return findings


def check_resources(ledger: dict) -> list[dict]:
    findings = []
    for res in ledger.get('resources') or []:
        refills = {str(r) for r in res.get('refills') or []}
        series = res.get('series') or {}
        previous = None
        for ep in sorted(series, key=lambda e: (ep_num(e) if ep_num(e) is not None else 10**9, e)):
            value = series[ep]
            if not isinstance(value, (int, float)):
                continue
            if value < 0:
                findings.append(add_finding('LG09', 'error', 'resource_negative',
                                        f'{res.get("id")} is {value} in {ep}', ref=str(res.get('id')), ep=ep))
            if previous is not None and value > previous and ep not in refills:
                findings.append(add_finding('LG09', 'error', 'resource_increase',
                                        f'{res.get("id")} rises {previous}->{value} in {ep} without a '
                                        'declared refill', ref=str(res.get('id')), ep=ep))
            previous = value
    return findings


# ---- independent logic review (LG10) ---------------------------------------------------------------------------

def find_lgr(project: Path) -> Path | None:
    for rel in LGR_PATHS:
        if (Path(project) / rel).is_file():
            return Path(project) / rel
    return None


def lgr_incomplete_reason(text: str) -> str | None:
    mode = re.search(r'^reviewer_mode:\s*(.*)$', text, re.M)
    if not mode or not mode.group(1).strip() or mode.group(1).strip() == LGR_PLACEHOLDER:
        return 'reviewer_mode is missing or still TODO'
    for heading in ('점검한 렌즈', '점검하지 않은 렌즈'):
        match = re.search(rf'^#+\s*{heading}\s*$(.*?)(?=^#+\s|\Z)', text, re.M | re.S)
        items = [ln.strip('-* \t') for ln in (match.group(1) if match else '').splitlines() if ln.strip('-* \t')]
        if not items or all(item == LGR_PLACEHOLDER for item in items):
            return f'"{heading}" section is missing or empty'
    return None


def check_lgr(project: Path, stage: str) -> list[dict]:
    if stage != 'full':
        return []
    path = find_lgr(project)
    if path is None:
        return [add_finding('LG10', 'error', 'lgr_missing',
                        'no LGR-1.md independent logic review report (run `report` and have a reviewer '
                        'who did not write the script fill it in)')]
    reason = lgr_incomplete_reason(path.read_text(encoding='utf-8'))
    if reason:
        return [add_finding('LG10', 'error', 'lgr_incomplete', f'{path.name}: {reason}')]
    return []


LGR_TEMPLATE = """# LGR-1 — 논리 리뷰 보고
reviewer_mode: TODO
<!-- independent = 작성 컨텍스트와 분리된 리뷰어 / inline = 작성자가 직접 다시 읽음(독립 아님, 한계 명시) -->

시리즈: {series}

## 점검한 렌즈
<!-- 각 항목에 verified: structural(개수·존재) 또는 semantic(의미 점검)을 적는다 -->
- TODO

## 점검하지 않은 렌즈
<!-- 비워 두면 완료로 보지 않는다. 의학/법률 정확성, 시청 반응, 생성 가능성 등 -->
- TODO

## 발견
| # | 렌즈 | 증거(화·줄) | 지시 | 상태 |
|---|---|---|---|---|

## 렌즈 체크리스트 (리뷰어가 각 줄을 스스로 답한다)
- 각 사건이 만든 위협·상태·질문은 끝까지 닫혔는가 (닫는 화를 적는다)
- 세계 규칙을 어기는 대사가 있는가, 규칙이 생기기 전에 쓴 대사가 있는가
- 인물별 도착·출발 시점과 장면의 선후가 모순되지 않는가
- 주인공이 마지막에 치르는 대가가 앞의 3개 화 안에서 구체적 사람·물건으로 보였는가
- 인물이 태도를 바꾼 계기가 화면에 있는가
- 최종화에 처음 나오는 핵심 인물·설정이 있는가
"""


def write_report(project: Path) -> Path:
    project = Path(project)
    target = project / 'LGR-1.md'
    if target.exists():
        raise FileExistsError(f'{target} already exists; refusing to overwrite a review')
    ledger = load_ledger(project) or {}
    target.write_text(LGR_TEMPLATE.format(series=ledger.get('series', '')), encoding='utf-8')
    return target


# ---- entry points ---------------------------------------------------------------------------------------------

SEVERITY_ORDER = {'error': 0, 'warning': 1, 'review': 2}


def sort_key(f: dict):
    return (f['code'], SEVERITY_ORDER.get(f['severity'], 9), ep_num(f.get('ep')) or 0,
            f.get('line') or 0, f['kind'], str(f.get('ref') or f.get('rule') or ''))


def check(project: Path, stage: str = 'lite') -> list[dict]:
    project = Path(project)
    if stage not in STAGES:
        raise ValueError(f'stage must be one of {STAGES}')
    try:
        ledger = load_ledger(project)
    except (ValueError, json.JSONDecodeError) as error:
        return [add_finding('LG00', 'error', 'ledger_invalid', f'{LEDGER}: {error}')]
    if ledger is None:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        try:
            import serial_continuity as sc
            serial = sc.is_serial_project(project)
        except Exception:  # an unreadable brief never blocks a non-serial project
            serial = False
        if serial:
            return [add_finding('LG00', 'warning', 'ledger_missing',
                            f'serial project has no {LEDGER}; run `story_logic.py init`')]
        return []
    scripts, findings = read_scripts(project, ledger)
    findings += check_rules(ledger, scripts)
    findings += check_threads(ledger, scripts, stage)
    findings += check_event_cues(ledger, scripts)
    findings += check_status(ledger, scripts, stage)
    findings += check_timeline(ledger)
    findings += check_entities(ledger)
    findings += check_motivations(ledger, scripts, stage)
    findings += check_resources(ledger)
    findings += check_lgr(project, stage)
    return sorted(findings, key=sort_key)


def init_ledger(project: Path, series: str = '') -> Path:
    path = Path(project) / LEDGER
    if path.exists():
        raise FileExistsError(f'{path} already exists')
    template = {
        'schema': SCHEMA, 'series': series, 'final_episode': 'EP01',
        'episodes': [{'id': 'EP01', 'script': 'scripts/ep01.md'}],
        'world_rules': [], 'timeline': {'non_linear': False, 'arrival_basis': '', 'characters': []},
        'threads': [], 'status': [], 'entities': [], 'motivations': [], 'resources': [],
    }
    Path(project).mkdir(parents=True, exist_ok=True)
    save_ledger(project, template)
    return path


def counts(findings: list[dict]) -> dict[str, int]:
    return {sev: sum(1 for f in findings if f['severity'] == sev) for sev in ('error', 'warning', 'review')}


def render(findings: list[dict]) -> str:
    if not findings:
        return 'story-logic: no open findings (this is not proof the story is logically sound)'
    lines = []
    for f in findings:
        where = ' '.join(str(f[k]) for k in ('ep', 'line') if f.get(k) is not None)
        lines.append(f'{f["severity"].upper():7} {f["code"]} {f["kind"]:<26} {where:<9} {f["message"]}')
    c = counts(findings)
    lines.append(f'-- {c["error"]} error, {c["warning"]} warning, {c["review"]} review')
    return '\n'.join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description='Story logic gate (DES-69, QA-LOGIC)')
    sub = parser.add_subparsers(dest='cmd', required=True)
    p_init = sub.add_parser('init')
    p_init.add_argument('project')
    p_init.add_argument('--series', default='')
    p_check = sub.add_parser('check')
    p_check.add_argument('project')
    p_check.add_argument('--stage', choices=STAGES, default='lite')
    p_check.add_argument('--json', action='store_true')
    p_check.add_argument('--strict', action='store_true')
    p_retro = sub.add_parser('retrofit')
    p_retro.add_argument('project')
    p_retro.add_argument('--ack')
    p_retro.add_argument('--note', default='')
    p_retro.add_argument('--json', action='store_true')
    p_report = sub.add_parser('report')
    p_report.add_argument('project')
    args = parser.parse_args(argv)
    project = Path(args.project)

    if args.cmd == 'init':
        try:
            path = init_ledger(project, args.series)
        except FileExistsError as error:
            print(error, file=sys.stderr)
            return 1
        print(f'created {path}')
        return 0

    if not project.is_dir():
        print(f'project directory not found: {project}', file=sys.stderr)
        return 2

    if args.cmd == 'check':
        findings = check(project, args.stage)
        if args.json:
            print(json.dumps({'stage': args.stage, 'counts': counts(findings), 'findings': findings},
                             ensure_ascii=False, indent=2))
        else:
            print(render(findings))
        c = counts(findings)
        return 1 if c['error'] or (args.strict and c['warning']) else 0

    if args.cmd == 'retrofit':
        try:
            if args.ack:
                if not args.note.strip():
                    print('--ack needs --note explaining why the existing lines are consistent', file=sys.stderr)
                    return 2
                entry = retrofit_ack(project, args.ack, args.note)
                print(f'acknowledged {entry["rule"]} ({entry["hash"]})')
                return 0
            report = retrofit(project)
        except (FileNotFoundError, KeyError, ValueError) as error:
            print(error, file=sys.stderr)
            return 2
        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            for item in report:
                state = 'reviewed' if item['reviewed'] else 'NEEDS REVIEW'
                print(f'{item["rule"]} [{state}] {len(item["lines"])} line(s)')
                for hit in item['lines']:
                    print(f'  {hit["ep"]}:{hit["line"]}  {hit["text"][:80]}')
        return 0

    if args.cmd == 'report':
        if load_ledger(project) is None:
            print(f'{LEDGER} not found in {project}', file=sys.stderr)
            return 2
        try:
            print(f'created {write_report(project)}')
        except FileExistsError as error:
            print(error, file=sys.stderr)
            return 1
        return 0
    return 2


if __name__ == '__main__':
    raise SystemExit(main())
