#!/usr/bin/env python3
"""Validate a project's indexed storyboard against its local production ledger."""
import argparse
from collections import defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path
import re

from cp2.ids import RefError, parse_cut, parse_ref
from cp2.ledger import Ledger, artifact_key
from cp2.model_facts import audio_gate
from timeline_check import DIALOGUE, LCUT
import direction_matrix
import sonic_dramaturgy
from sonic_dramaturgy import _check_sound_token as check_sound_token

sonic_mode = sonic_dramaturgy.mode

STAGES = ('script', 'dnt', 'bible', 'board', 'sheet', 'prompt')
AUDIO_PATHS = ('native', 'separate', 'hybrid')
HYBRID_STRATEGIES = ('sfx_native', 'cut_level')
DELIVERY_ASPECTS = ('r9_16', 'r16_9')
VERTICAL_MODES = ('native_9x16', 'letterbox_16x9', 'dual')
PRODUCTION_TIERS = ('studio_full', 'hybrid_still_i2v', 'silent_animatic')
RENDER_MODES = ('i2v', 'still_motion', 'previs_v2v')
PREVIS_REF = re.compile(r'CAM-[0-9]{2}@v[1-9][0-9]*')
HEADER_SINGLE = 'BRF BOR SYN PLT SCR DNT WLD SND'.split()
ROUGH_HEADER_SINGLE = 'BRF BOR SYN PLT SCR WLD SND'.split()
REF_FIELDS = dict(beats='PLT', scene='SCR', speakers_onscreen='CHR', speakers_offscreen='CHR',
                  characters_visible='CHR', wardrobe='WRD', location='LOC SET ENV', props='PRP',
                  model_3d='MDL', mocap='MOC',
                  camera='CAM', lighting='LGT', look='LOOK', performance='CNT', voice='VOC',
                  voice_ref='REF', motion_ref='REF', ambience='AMB', sfx='SFX', music='MUS', vfx='VFX',
                  continuity='CTY CNT', scene_note='DNT', world_rules='WLD', sheet='SHT',
                  audio_prompt='APR', gen='GEN')
NARRATOR = 'NAR'
SPEAKER_FIELDS = ('speakers_onscreen', 'speakers_offscreen')
REQUIRED = (set(REF_FIELDS) - {'world_rules', 'sheet', 'audio_prompt', 'gen', 'voice_ref', 'motion_ref', 'mocap', 'model_3d'}) | {
    'cut', 't_start', 't_end', 'dialogue', 'transition_in', 'transition_out', 'panels'}
# DES-100: 10-column rough board profile for preprod_mode="frame_driven"
# (dialogue_text may be empty/"{}" on silent/action cuts; validated verbatim when dialogue exists).
ROUGH_BOARD_REQUIRED = {
    'cut', 'scene', 'beats', 'characters_visible', 'location', 'props',
    'panel_scale', 'start_source', 'end_state',
}
LINES = re.compile(r'^\s*(?:-\s+)?(D[0-9]{3}):[ \t]*(.+?)\s*$', re.M)


JOIN_RELATIONS = frozenset({'continuous_action', 'angle_change', 'reaction', 'spatial_move',
                            'time_elision', 'cross_cut', 'flashback', 'intentional_discontinuity'})
CHAIN_RELATIONS = frozenset({'continuous_action', 'angle_change', 'reaction', 'spatial_move'})
START_SOURCES = frozenset({'panel', 'prev_tail', 'prev_ref'})
ROUGH_START_SOURCES = START_SOURCES | frozenset({'ref_frame', 'flf2v'})
END_STATE_KEYS = ('position', 'posture', 'gaze', 'hands', 'props')
DIRECTION_FIELDS = ('emotion_id', 'sg_rule', 'sound_rule', 'light_color_rule', 'makeup_rule',
                    'extras_rule', 'transition_rule', 'hook_rule', 'evidence_refs', 'emotion_blend', 'arc_shape')


# IX17: sentence sections that are pasted into generation prompts verbatim (RP7) must not carry internal references.
# Same family as prompt_lint.INTERNAL_ID (L8), plus the WLD.F05 style document-rule reference; duplicated because
# prompt_lint imports this module.
PROMPT_SENTENCE_SECTION = {'CHR': 'anchor', 'WRD': 'prompt'}
PROMPT_UNSAFE = re.compile(r'(?<![A-Za-z0-9])(?:[A-Z]{2,4}-\d|[A-Z]{2,4}\.[A-Z]?\d|[SCBP]\d{2}(?![A-Za-z0-9])|D\d{3}(?![A-Za-z0-9]))')


def prompt_sentence(text: str, section: str) -> str | None:
    found = re.findall(rf'^##[ \t]+{re.escape(section)}[ \t]*\r?\n(.*?)(?=^#{{1,2}}[ \t]|\Z)', text, re.M | re.S)
    return found[0].strip() if len(found) == 1 else None


def is_none(value: str) -> bool:
    return bool(re.fullmatch(r'none(?:\([^\n]+\))?|—', value))


def check_join_contract(rows: list[dict], add) -> None:
    """IX12-IX14: every cut states how it joins the previous cut and what state it ends in.

    A relation that continues the same place and time (chain relations) must start from the previous
    accepted take (prev_tail / prev_ref); starting from the storyboard panel needs a recorded reason.
    """
    previous_scene = None
    for position, row in enumerate(rows):
        cut = row.get('cut') or ''
        try:
            scene = parse_cut(cut)[0]
        except RefError:
            continue
        relation = (row.get('join_relation') or '').strip()
        source = (row.get('start_source') or '').strip()
        exception = (row.get('join_exception') or '').strip()
        if position > 0:
            if relation not in JOIN_RELATIONS:
                add('IX12', f'{cut}.join_relation', f'join_relation must be one of {sorted(JOIN_RELATIONS)}')
            else:
                if source not in START_SOURCES:
                    add('IX13', f'{cut}.start_source', f'start_source must be one of {sorted(START_SOURCES)}')
                elif relation in CHAIN_RELATIONS:
                    if scene != previous_scene:
                        add('IX13', f'{cut}.join_relation', f'{relation} cannot cross scenes; use time_elision, cross_cut or flashback')
                    elif source == 'panel' and not exception:
                        add('IX13', f'{cut}.start_source',
                            f'{relation} continues the scene: start from prev_tail/prev_ref or record join_exception')
        raw = (row.get('end_state') or '').strip()
        try:
            state = json.loads(raw)
        except json.JSONDecodeError:
            state = None
        if not isinstance(state, dict) or any(not str(state.get(key, '')).strip() for key in END_STATE_KEYS):
            add('IX14', f'{cut}.end_state', f'end_state must be a JSON object with non-empty {list(END_STATE_KEYS)}')
        bridge = (row.get('bridge_strategy') or '').strip()
        if bridge and bridge not in {
            'none', 'prev_tail_flf2v', 'video_extend', 'j_cut', 'l_cut',
            'match_cut', 'dissolve', 'dip', 'whip_pan', 'cutaway', 'scale_punch_in',
        }:
            add('IX15', f'{cut}.bridge_strategy', f'unknown bridge_strategy: {bridge}')
        previous_scene = scene


def lint_project(project: Path, stage: str) -> list[dict]:
    if stage in ('script', 'dnt'):  # DES-36 §6.2: content checks live in cp2.stage_gate
        from cp2 import stage_gate
        root = Path(project).resolve(strict=True)
        return stage_gate.check_script(root) if stage == 'script' else stage_gate.check_dnt(root)
    book = Ledger.load(project)
    root = book.root / '04_board'
    result = []
    used = set()
    documents = {}

    def add(code: str, target: str, message: str) -> None:
        result.append(dict(code=code, target=target, message=message))

    def sd10_add(code: str, _severity: str, target: str, message: str) -> None:
        # DES-68 §2.7: index_lint owns the board grammar surface of SD10; sonic_dramaturgy.py validate owns
        # the strict escalation, so the same input is never reported twice by one gate.
        add(code, target, message)

    def resolve(value: str, target: str, prefixes: str) -> str | None:
        try:
            pin = parse_ref(value)
        except RefError:
            add('IX02', target, f'invalid reference {value}')
            return None
        if pin.prefix not in prefixes.split():
            add('IX02', target, f'{value} is not a {prefixes} reference')
            return None
        if pin.draft:
            add('IX03', target, f'draft reference is not accepted at gate: {value}')
            return None
        if pin.version is None:
            add('IX07', target, f'missing version pin: {value}')
            return None
        item = book.resolve(value)
        if not item:
            add('IX02', target, f'unregistered {value}')
            return None
        if item['status'] != 'current':
            add('IX03', target, f'{value} is {item["status"]}')
            return None
        key = artifact_key(value)
        version = (key, pin.version)
        if version not in documents:
            file = (book.root / item['path']).resolve()
            if not file.is_relative_to(book.root) or not file.is_file():
                add('IX02', target, f'artifact file missing or outside project: {value}')
                return None
            raw = file.read_bytes()
            if sha256(raw).hexdigest() != item['sha256']:
                add('IX03', target, f'artifact differs from registered hash: {value}')
                return None
            documents[version] = raw.decode('utf-8') if file.suffix.lower() in {'.md', '.txt'} else ''
        text = documents[version]
        locator = '.'.join(part for part in (pin.anchor, pin.item) if part)
        if locator and not (re.search(rf'^#+[ \t]+{re.escape(locator)}(?:\s|$)', text, re.M)
                            or re.search(rf'\bid=["\']{re.escape(locator)}["\']', text)):
            add('IX02', target, f'locator is not declared: {value}')
            return None
        used.add(key)
        return text

    if stage == 'bible':
        inventory = book.root / 'bible-inventory.json'
        if not inventory.is_file():
            inventory = book.root / '02_bible' / 'bible-inventory.json'
        if not inventory.is_file():
            add('IX07', 'bible', 'bible-inventory.json is missing')
            return result
        data = json.loads(inventory.read_text(encoding='utf-8'))
        if not isinstance(data, dict) or not isinstance(data.get('entries'), list):
            raise ValueError('invalid bible inventory')
        screenplay = data.get('screenplay')
        if not isinstance(screenplay, str):
            add('IX07', 'bible.screenplay', 'screenplay pin is required')
        else:
            resolve(screenplay, 'bible.screenplay', 'SCR')
        for entry in data['entries']:
            entity, kind = entry['entity'], entry['kind']
            if kind not in {'CHR', 'LOC', 'SET', 'ENV', 'PRP', 'WRD', 'VOC', 'MDL', 'MOC'}:
                add('IX02', entity, f'invalid bible kind: {kind}')
            elif not entry.get('ref'):
                add('IX01', entity, 'screenplay entity lacks an assigned bible reference')
            else:
                text = resolve(entry['ref'], entity, kind)
                section = PROMPT_SENTENCE_SECTION.get(kind)
                sentence = prompt_sentence(text, section) if (text and section) else None
                hit = PROMPT_UNSAFE.search(sentence) if sentence else None
                if hit:
                    add('IX17', entity, f'{entry["ref"]}#{section} contains an internal reference ({hit.group(0)}) that would be pasted into prompts; '
                                        'write a prompt-ready sentence and keep cross-references outside it')
                if text and kind in ('CHR', 'ENV', 'LOC', 'PRP'):          # DES-61: optional structured blocks, validated only when present
                    import bible_blocks
                    for problem in bible_blocks.validate(kind, text):
                        add({'CHR': 'IX19', 'ENV': 'IX20', 'LOC': 'IX21', 'PRP': 'IX22'}[kind], entity, f'{entry["ref"]}: {problem}')
        return result

    header_file = root / 'index-header.json'
    if not header_file.is_file():
        add('IX07', 'header', 'index-header.json is missing')
        return result
    header = json.loads(header_file.read_text(encoding='utf-8'))
    if not isinstance(header, dict):
        raise ValueError('index header must be a JSON object')
    from cp2 import stage_gate as _stage_gate
    frame_driven_mode = (
        str(header.get('preprod_mode') or '').strip().lower() == 'frame_driven'
        or _stage_gate.preprod_mode(book.root) == 'frame_driven'
    )
    script = None
    snd_text = None
    header_single_keys = ROUGH_HEADER_SINGLE if frame_driven_mode else HEADER_SINGLE
    for key in HEADER_SINGLE:
        value = header.get(key)
        if isinstance(value, str) and value.strip():
            text = resolve(value, key, key)
            if key == 'SCR':
                script = text
            elif key == 'SND':
                snd_text = text
        elif key in header_single_keys:
            add('IX07', key, 'missing header reference')
    for key in ('LOOK', 'BMK', 'QAR'):
        values = header.get(key, [] if key in ('QAR',) or (frame_driven_mode and key == 'LOOK') else None)
        if (not isinstance(values, list) or any(not isinstance(v, str) for v in values)
                or (not values and ((key == 'LOOK' and not frame_driven_mode) or (key == 'BMK' and not header.get('bmk_unknown_reason'))))):
            add('IX07', key, 'invalid reference list or missing benchmark reason')
            continue
        for value in values:
            resolve(value, key, key)
    for key in ('runtime_s', 'aspect', 'fps', 'audio_path'):
        if not header.get(key):
            add('IX07', key, 'missing header field')
    delivery_aspect = header.get('delivery_aspect')
    if delivery_aspect is not None:
        items = delivery_aspect if isinstance(delivery_aspect, list) else [delivery_aspect]
        if not items or any(item not in DELIVERY_ASPECTS for item in items):
            add('IX15', 'delivery_aspect', f'delivery_aspect must be one of {sorted(DELIVERY_ASPECTS)} (or a list of them)')
    vertical_mode = header.get('vertical_mode')
    if vertical_mode is not None and vertical_mode not in VERTICAL_MODES:
        add('IX15', 'vertical_mode', f'vertical_mode must be one of {sorted(VERTICAL_MODES)}')
    audio_path = header.get('audio_path')
    hybrid_strategy = header.get('hybrid_strategy')
    if audio_path and audio_path not in AUDIO_PATHS:
        add('IX08', 'audio_path', f'invalid audio_path: {audio_path}')
    elif audio_path == 'hybrid' and hybrid_strategy not in HYBRID_STRATEGIES:
        add('IX08', 'hybrid_strategy', 'hybrid audio_path requires hybrid_strategy (sfx_native or cut_level)')
    elif audio_path != 'hybrid' and hybrid_strategy:
        add('IX08', 'hybrid_strategy', 'hybrid_strategy is only allowed when audio_path is hybrid')

    production_tier = header.get('production_tier')
    if production_tier is not None and production_tier not in PRODUCTION_TIERS:
        add('IX12', 'production_tier', f'invalid production_tier: {production_tier}')
    effective_tier = production_tier if production_tier in PRODUCTION_TIERS else 'studio_full'

    model_facts = None
    if isinstance(header.get('model_facts'), dict):
        model_facts = header['model_facts']
    elif isinstance(header.get('model_facts_ref'), str) and header['model_facts_ref'].strip():
        mf_path = (book.root / header['model_facts_ref']).resolve()
        if mf_path.is_relative_to(book.root) and mf_path.is_file():
            try:
                loaded_mf = json.loads(mf_path.read_text(encoding='utf-8'))
                if isinstance(loaded_mf, dict):
                    model_facts = loaded_mf
            except (OSError, json.JSONDecodeError):
                if stage == 'prompt':
                    add('IX11', 'model_facts_ref', 'unreadable model_facts_ref JSON')
        elif stage == 'prompt':
            add('IX11', 'model_facts_ref', 'model_facts_ref missing or outside project')

    if stage == 'prompt' and model_facts is not None and audio_path in AUDIO_PATHS:
        allowed, reasons = audio_gate(model_facts, audio_path, header.get('dialogue_language'))
        if not allowed:
            add('IX11', 'audio_path', f'audio_path={audio_path} conflicts with model_facts: {", ".join(reasons)}')

    voice_ref_supported = False
    if isinstance(model_facts, dict):
        facts_map = model_facts.get('facts', {})
        for k in ('voice_reference', 'speech_video_reference'):
            entry = facts_map.get(k, {})
            if isinstance(entry, dict) and entry.get('status') == 'verified' and isinstance(entry.get('value'), dict) and entry['value'].get('supported') is True:
                voice_ref_supported = True
                break

    if book.status('REF-SOUND-SOURCES') == 'current':
        src_rec = book.artifacts['REF-SOUND-SOURCES'][-1]
        src_path = (book.root / src_rec['path']).resolve()
        if src_path.is_relative_to(book.root) and src_path.is_file() and src_path.suffix.lower() == '.csv':
            with src_path.open(newline='', encoding='utf-8-sig') as sstream:
                for srow in csv.DictReader(sstream):
                    cid = (srow.get('cue_id') or '').strip()
                    cref = (srow.get('cue_ref') or '').strip()
                    ustage = (srow.get('use_stage') or '').strip()
                    if ustage and (cid.startswith('MUS-') or cref.startswith('MUS-')) and ustage != 'post_only':
                        add('IX09', cid or cref, f'MUS cue must use use_stage=post_only, got {ustage}')
    if snd_text and re.search(r'\bMUS-[0-9]{2}\b[^\n]*\bgeneration_input\b', snd_text):
        add('IX09', 'SND', 'MUS cues must not be marked generation_input')

    index = root / 'index.csv'
    if not index.is_file():
        add('IX01', 'index', 'index.csv is missing')
        return result
    with index.open(newline='', encoding='utf-8-sig') as stream:
        reader = csv.DictReader(stream)
        fieldnames = set(reader.fieldnames or ())
        rows = list(reader)
    if not rows:
        add('IX01', 'index', 'index has no cuts')
    if frame_driven_mode and rows and 'dialogue_text' not in fieldnames:
        add('IX01', 'index.dialogue_text', 'rough board requires dialogue_text column (may be empty/{} on silent cuts)')
    direction_indexes = None
    if not frame_driven_mode and any(any((row.get(field) or '').strip() for field in DIRECTION_FIELDS) for row in rows):
        try:
            direction_indexes = direction_matrix.load_direction_indexes()
        except (OSError, ValueError, csv.Error) as exc:
            add('IX18', 'direction_matrix', f'cannot load DES-58 direction matrices: {exc}')
    source = {}
    for line, text in LINES.findall(script or ''):
        if line in source:
            add('IX05', line, 'dialogue ID repeated in screenplay')
        source[line] = text
    seen, allocations, links = set(), defaultdict(list), set()
    i2v_count = 0
    still_count = 0
    for row in rows:
        cut = row.get('cut') or ''
        try:
            if parse_cut(cut)[2] is not None or cut in seen:
                raise RefError(cut)
            seen.add(cut)
        except RefError:
            add('IX02', cut, 'expected a unique cut ID')
        if not frame_driven_mode and direction_indexes is not None and any((row.get(field) or '').strip() for field in DIRECTION_FIELDS):
            direction_errors, _warnings, _direction, _rules, _emotion_id = direction_matrix.validate_direction_row(row, direction_indexes)
            for message in direction_errors:
                add('IX18', f'{cut}.direction', message)
        raw_rm = (row.get('render_mode') or '').strip()
        if not frame_driven_mode and raw_rm and raw_rm not in RENDER_MODES:
            add('IX12', f'{cut}.render_mode', f'invalid render_mode: {raw_rm}')
        cut_mode = raw_rm or ('still_motion' if effective_tier == 'silent_animatic' else 'i2v')
        if not frame_driven_mode and raw_rm == 'still_motion' and effective_tier not in ('hybrid_still_i2v', 'silent_animatic'):
            add('IX12', f'{cut}.render_mode', 'still_motion requires production_tier=hybrid_still_i2v or silent_animatic')
        if not frame_driven_mode and raw_rm == 'previs_v2v':
            if effective_tier == 'silent_animatic':
                add('IX12', f'{cut}.render_mode', 'previs_v2v is not allowed in production_tier=silent_animatic')
            if not PREVIS_REF.fullmatch((row.get('previs_ref') or '').strip()):
                add('IX16', f'{cut}.previs_ref', 'previs_v2v requires previs_ref like CAM-03@v2')
        elif cut_mode == 'still_motion':
            still_count += 1
        else:
            i2v_count += 1
        if frame_driven_mode:
            # DES-100 r3: start_source and end_state are auto-derived by rough_board_anchors.py / project_pre_to_pro.py,
            # so blank/TBD values do not block IX01 (explicit invalid start_source values still fail IX02).
            required = set(ROUGH_BOARD_REQUIRED) - {'start_source', 'end_state'}
            src_val = (row.get('start_source') or '').strip()
            if src_val and src_val != 'TBD' and src_val not in ROUGH_START_SOURCES:
                add('IX02', f'{cut}.start_source', f'start_source must be one of {sorted(ROUGH_START_SOURCES)}')
        else:
            required = REQUIRED | ({'sheet'} if stage in {'sheet', 'prompt'} else set())
            if stage == 'prompt':
                need_apr = (
                    audio_path == 'separate'
                    or (audio_path == 'hybrid' and (hybrid_strategy == 'sfx_native' or row.get('cut_audio_path') == 'separate'))
                )
                if cut_mode not in ('still_motion', 'previs_v2v'):
                    required |= {'gen'}
                if need_apr:
                    required |= {'audio_prompt'}
        for field in sorted(required):
            if not (row.get(field) or '').strip() or row[field].strip() == 'TBD':
                add('IX01', f'{cut}.{field}', 'required value missing')
        panel_value = (row.get('panels') or '').strip()
        if panel_value and panel_value != 'TBD':
            parts = [p.strip() for p in panel_value.split(';')]
            panels = [f'{cut}-{p}' if p.startswith('P') and i else p for i, p in enumerate(parts)]
            if len(set(panels)) != len(panels) or any(
                not re.fullmatch(rf'{re.escape(cut)}-P[1-9][0-9]*', panel) for panel in panels
            ):
                add('IX02', f'{cut}.panels', 'panel IDs must be unique and belong to the cut')
        for field, kinds in REF_FIELDS.items():
            value = (row.get(field) or '').strip()
            if not value or is_none(value) or value == 'TBD':
                continue
            for part in value.split(';'):
                # Parenthetical display modifiers are not artifact locators.
                token = part.strip().split('(', 1)[0].strip()
                if token == NARRATOR and field in SPEAKER_FIELDS:
                    # Reserved voice-only speaker (DES-03). It has no record or version; a face makes it a CHR.
                    if field == 'speakers_onscreen':
                        add('IX11', f'{cut}.{field}', 'NAR is voice-only; an on-screen speaker must be a CHR')
                    continue
                resolve(token, f'{cut}.{field}', kinds)
        for token in (row.get('segments') or '').split(';'):
            if match := LCUT.fullmatch(token.strip()):
                line, target = match.groups()
                links.add((line, cut, target))
        if not frame_driven_mode and sonic_mode() != 'off':  # DES-68: machine-readable sound notation; off keeps byte-identical output
            for field in ('ambience', 'sfx', 'music'):
                value = (row.get(field) or '').strip()
                if not value or value == 'TBD':
                    continue
                for token in [t.strip() for t in value.split(';') if t.strip()]:
                    check_sound_token(cut, field, token, sd10_add)
        dialogue = (row.get('dialogue') or '').strip()
        ids = [i.strip() for i in dialogue.split(';')] if dialogue and not is_none(dialogue) else []
        raw_dtext = (row.get('dialogue_text') or '').strip()
        if frame_driven_mode and not ids and raw_dtext and not is_none(raw_dtext):
            try:
                parsed_dt = json.loads(raw_dtext)
            except json.JSONDecodeError:
                parsed_dt = None
                add('IX06', cut, 'dialogue_text must be a valid JSON object mapping dialogue IDs to screenplay lines')
            if isinstance(parsed_dt, dict):
                ids = [str(k).strip() for k in parsed_dt.keys()]
            elif parsed_dt is not None:
                add('IX06', cut, 'dialogue_text must be a JSON object mapping dialogue IDs to screenplay lines')
        if not frame_driven_mode and ids and is_none(row.get('voice') or ''):
            add('IX01', f'{cut}.voice', 'dialogue requires a voice reference')
        if (not frame_driven_mode and ids and voice_ref_supported and audio_path in ('native', 'hybrid')
                and hybrid_strategy != 'sfx_native' and row.get('cut_audio_path') not in ('separate', 'silent')):
            vref_val = (row.get('voice_ref') or '').strip()
            if not vref_val or is_none(vref_val) or vref_val == 'TBD':
                add('IX10', f'{cut}.voice_ref', 'dialogue on voice-reference-capable native path requires voice_ref')
        if ids and script is not None:
            try:
                snippets = json.loads(row.get('dialogue_text') or '{}')
            except json.JSONDecodeError:
                snippets = None
            if not isinstance(snippets, dict) or set(snippets) != set(ids) or any(snippets[i] != source.get(i) for i in ids):
                add('IX06', cut, 'dialogue_text must match the screenplay by ID')
        for line in ids:
            if not DIALOGUE.fullmatch(line) or (script is not None and line not in source):
                add('IX05', cut, f'undeclared screenplay line: {line}')
            allocations[line].append(cut)
    if not frame_driven_mode and header.get('continuity_contract') == 2:
        check_join_contract(rows, add)
    for line in sorted(set(source) - allocations.keys()):
        add('IX05', line, 'dialogue is not allocated to a cut')
    order = {row.get('cut'): i for i, row in enumerate(rows)}
    for line, cuts in allocations.items():
        if any(order[b] != order[a] + 1 or (line, a, b) not in links for a, b in zip(cuts, cuts[1:])):
            add('IX05', line, 'duplicate dialogue without adjacent L-cut')
    unused_prefixes = {'CHR', 'LOC', 'PRP'} if frame_driven_mode else {'CHR', 'LOC', 'PRP', 'WRD', 'VOC'}
    for artifact in sorted(book.artifacts.keys() - used):
        if parse_ref(artifact).prefix in unused_prefixes and book.status(artifact) == 'current':
            add('IX04', artifact, 'active bible artifact is not used by the board')
    if effective_tier == 'hybrid_still_i2v' and (i2v_count == 0 or still_count == 0):
        add('IX12', 'production_tier', 'hybrid_still_i2v requires at least one i2v cut and one still_motion cut')
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', required=True, type=Path)
    parser.add_argument('--stage', required=True, choices=STAGES)
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    try:
        findings = lint_project(args.project, args.stage)
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.error(str(error))
    print(json.dumps(findings, ensure_ascii=False, indent=2) if args.json else '\n'.join(
        f'{item["code"]} {item["target"]}: {item["message"]}' for item in findings) or 'index OK')
    return int(bool(findings))


if __name__ == '__main__':
    raise SystemExit(main())
