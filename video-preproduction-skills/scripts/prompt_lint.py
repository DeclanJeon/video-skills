#!/usr/bin/env python3
"""Validate structural prompt contracts. Unimplemented checks do not imply approval."""
import argparse
from decimal import InvalidOperation
from hashlib import sha256
import json
from pathlib import Path
import re

from cp2.ledger import Ledger
from cp2.model_facts import effective_status
from cp2.prompt_parse import INTERNAL_ID, extract_quotes, normalized_hash, split_blocks
from cp2.references import lint_references
from cp2.speech import count_units, rate_verdict
from index_lint import LINES
from timeline_check import DIALOGUE, seconds

VIDEO = {f'B{i}' for i in range(1, 9)}
FIXED = ('B1', 'B3', 'B4', 'B6', 'B7')
BANS = (
    r'\b(?:no|without) (?:subtitles?|captions?)\b|자막\s*(?:금지|없음)',
    r'\b(?:no|without) (?:readable )?text\b|(?:글자|텍스트)\s*(?:금지|없음)',
    r'\b(?:no|without) watermarks?\b|워터마크\s*(?:금지|없음)',
)
_REF_BGM_EXCLUSION = re.compile(
    r'Use\s+[^.\n]+?\s+only\s+for\s+(?![^.\n]*\b(?:bgm|ost|soundtrack|score|music|symphony|orchestra\w*|melody)\b)[^.\n]+?\.\s*'
    r'Do\s+not\s+copy\s+its\s+[^.\n]*\b(?:bgm|ost|music|score|soundtrack)\b[^.\n]*\.'
    r'|[^.\n]+?(?:은|는)\s+(?![^.\n]*(?:배경\s*음악|\bbgm\b|\bost\b|\bscore\b|음악|심포니|오케스트라|선율))[^.\n]+?에만\s+쓰고\s+'
    r'[^.\n]*?(?:\bbgm\b|\bost\b|배경\s*음악|음악)[^.\n]*?(?:은|는)\s+복사하지\s+않는다\.',
    re.I,
)
_NEGATED_EN = re.compile(
    r'\b(?:no|without|avoid|exclude|excluding|never(?:\s+(?:generate|add|include|use))?|do\s+not\s+(?:generate|add|include|use|copy|import|take))\s+'
    r'(?:any\s+|its\s+|the\s+|original\s+|source\s+)?(?:background\s+music|background\s+score|musical\s+score|orchestral\s+score|film\s+score|cinematic\s+score|soundtrack|bgm|ost|music|score)(?:\s*/\s*(?:bgm|ost|music|score))*\b',
    re.I,
)
_NEGATED_KO = re.compile(
    r'무음악(?:\s*(?:정적|여운|유지|구간))?'
    r'|(?:원본(?:\s*의)?\s*)?(?:배경\s*음악|배경\s*음원|영화\s*음악|음악|BGM|OST)(?:\([^)]*\))?(?:[·,/]\s*(?:배경\s*음악|배경\s*음원|영화\s*음악|효과음(?:\s*강화)?|내레이션|대사\s*음성|배경\s*잡음|무전\s*음성|음악|BGM|OST))*\s*(?:은|는|을|를|이|가)?\s*(?:모두\s*)?(?:별도\s*분리\s*트랙\s*방침[^\n.?!]*|금지|없음|없다|없는|제외|배제|포함하지\s*않\S*|생성하지\s*않\S*|합성하지\s*않\S*|넣지\s*않\S*|사용하지\s*않\S*|가져오지\s*않\S*|복사하지\s*않\S*|따르지\s*않\S*)'
    r'|(?:영상\s*생성\s*(?:단계)?에서|프롬프트에|B6에)\s*[^\n.?!]*?(?:음악|BGM|OST)[^\n.?!]*?(?:합성하지\s*않\S*|생성하지\s*않\S*|지시\s*금지|금지)'
)
_BGM_GLOBAL = re.compile(
    r'\b(?:bgm|ost|soundtrack|background\s+music|(?:background|film|musical|orchestral|cinematic)\s+score|music)\b'
    r'|배경\s*음악|배경\s*음원|영화\s*음악|사운드트랙|배경\s*스코어|오리지널\s*스코어'
    r'|음악(?:을|을\s*함께|\s*생성|\s*연주|\s*삽입|\s*추가|\s*흐른다|\s*깔린다|\s*울린다|\s*재생)',
    re.I,
)
_BGM_B6_EXTRA = re.compile(r'\bscore\b|음악', re.I)
_DIEGETIC_EXEMPT = re.compile(r'\bdiegetic\b[^\n.?!]{0,80}\bonly\b|화면\s*내\s*음원|극\s*중\s*음원', re.I)
_OFFSCREEN_SUPPRESS = re.compile(
    r'입을\s*다물|말하지\s*않|화면\s*밖|오프스크린'
    r'|\bmouths?\s+closed\b|\bdo(?:es)?\s+not\s+speak\b|\bnot\s+speaking\b|\boff[-\s]?screen\s+voice\b',
    re.I,
)
_SILENT_DECL = re.compile(r'\bSILENT\b|\bNobody\s+speaks\b|\bno\s+dialogue\b|무음|말하지\s*않|대사\s*없음', re.I)


def strip_negated_music_phrases(text: str) -> str:
    """Remove negated/excluded music declarations before scanning for BGM requests."""
    cleaned = _REF_BGM_EXCLUSION.sub(' ', text)
    cleaned = _NEGATED_EN.sub(' ', cleaned)
    cleaned = _NEGATED_KO.sub(' ', cleaned)
    return cleaned


def has_bgm_request(blocks: dict, side: dict, dialogue: list[str]) -> bool:
    """Detect non-diegetic BGM/OST generation requests across B1-B8 with negation & diegetic exemptions."""
    diegetic_ok = bool(side.get('diegetic_music')) and bool(_DIEGETIC_EXEMPT.search(blocks.get('B6', '')))
    for key in sorted(VIDEO):
        body = blocks.get(key, '')
        if not body:
            continue
        for line in set(dialogue):
            for left, right in (('"', '"'), ('“', '”'), ('「', '」')):
                body = body.replace(f'{left}{line}{right}', '')
        if key == 'B6' and diegetic_ok:
            # Exempt diegetic clause only if no extra non-diegetic BGM/OST remains after stripping diegetic phrases.
            body = re.sub(r'\bdiegetic\b[^\n.?!]*\bonly\b', ' ', body, flags=re.I)
        cleaned = strip_negated_music_phrases(body)
        if _BGM_GLOBAL.search(cleaned):
            return True
        if key == 'B6' and _BGM_B6_EXTRA.search(cleaned):
            return True
    return False


def interval(item: dict) -> tuple:
    start, end = map(seconds, item['t'])
    return start, end


def covers(items: list[dict], start, end) -> bool:
    if not items:
        return False
    cursor = start
    for item in items:
        left, right = interval(item)
        if left != cursor or not left < right <= end:
            return False
        cursor = right
    return cursor == end


def pinned_bytes(root: Path, pin: str, artifact: str) -> bytes:
    book = Ledger.load(root)
    if not re.fullmatch(rf'{re.escape(artifact)}@v[1-9][0-9]*', pin):
        raise ValueError(f'a pinned {artifact} record is required')
    record = book.resolve(pin)
    if not record or record['status'] != 'current':
        raise ValueError(f'{pin} is not current in the ledger')
    path = (book.root / record['path']).resolve()
    if not path.is_relative_to(book.root):
        raise ValueError('registered artifact path escapes project')
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != record['sha256']:
        raise ValueError(f'{pin} hash changed since registration')
    return raw


def screenplay(root: Path, pin: str) -> dict[str, str]:
    rows = LINES.findall(pinned_bytes(root, pin, 'SCR').decode('utf-8'))
    if len(rows) != len(dict(rows)):
        raise ValueError('duplicate screenplay dialogue IDs')
    return dict(rows)


def canonical_json(project: Path, pin: str, pattern: str) -> dict:
    match = re.fullmatch(rf'({pattern})@v[1-9][0-9]*', pin)
    if not match:
        raise ValueError(f'invalid evidence pin: {pin}')
    raw = pinned_bytes(project, pin, match[1]).decode('utf-8')
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        blocks = re.findall(r'^```prompt-evidence[ \t]*\r?\n(.*?)^```[ \t]*\r?$', raw, re.M | re.S)
        if len(blocks) != 1:
            raise ValueError(f'{pin} must have exactly one prompt-evidence block if not JSON') from None
        data = json.loads(blocks[0])
    if not isinstance(data, dict):
        raise ValueError(f'{pin} must contain a JSON object')
    return data


def direction_matches(body: str, prefix: str, expected: str) -> bool:
    if not expected.startswith(prefix) or len(expected.splitlines()) != 1:
        raise ValueError(f'canonical statement must be one {prefix} line')
    lines = [line.strip() for line in body.splitlines() if line.strip().startswith(prefix)]
    return lines == [expected]


_SPEECH_SUPPRESSION = re.compile(
    r"\b(?:nobody|no\s+one|no\s+voices?|no\s+murmur\w*|no\s+whisper\w*|no\s+dialogue|nothing\s+is\s+said)\b", re.I)
_SOUND_SOURCE = re.compile(
    r"\b(?:sounds?|ambien\w*|footsteps?|rain|wind|clink\w*|creak\w*|hum\w*|rustl\w*|breath\w*|"
    r"crackl\w*|tick\w*|echo\w*|birds?\w*|thunder|drip\w*|simmer\w*|fan)\b", re.I)


def native_audio_findings(blocks: dict, shots: list, shot_text: dict, add) -> None:
    """L23: a native-audio cut without dialogue that only says "nobody speaks" primes the model to mumble.

    Name the sound sources instead (rain, footsteps, cutlery). Explicitly silent cuts are exempt.
    L24: an ``Action:`` line of one or two words (e.g. a time marker copied from the script) carries no
    observable action.
    """
    for i, shot in enumerate(shots, 1):
        text = shot_text.get(str(i), '')
        spoken = any(seg.get('dialogue') for seg in shot.get('segments', []))
        silent = shot.get('cut_audio_path') == 'silent' or shot.get('silent_cut') is True
        if not spoken and not silent and _SPEECH_SUPPRESSION.search(text) and not _SOUND_SOURCE.search(text + ' ' + blocks.get('B2', '')):
            add('L23', f'shot {i}: only negative speech suppression; name the sound sources instead (rain, footsteps, cutlery)', 'warning')
        for line in text.splitlines():
            m = re.match(r'^\s*Action:[ \t]*(.+?)\s*$', line)
            if m and len(m.group(1).split()) <= 2:
                add('L24', f'shot {i}: Action line is a fragment ({m.group(1)!r}); describe an observable action', 'warning')
                break


def prose_findings(blocks: dict, shots: list, shot_text: dict, dialogue: list[str], add) -> None:
    # Strip only verified dialogue; quoted signs and other visual text remain.
    def without_dialogue(body: str) -> str:
        for line in set(dialogue):
            for left, right in (('"', '"'), ('“', '”'), ('「', '」')):
                body = body.replace(f'{left}{line}{right}', '')
        return body

    visual = without_dialogue('\n'.join(blocks.get(f'B{i}', '') for i in range(1, 6)))
    direction = re.compile(r'\b(?:turns?|moves?|looks?|faces?)\s+(?:to\s+the\s+)?(?:left|right)\b|(?:왼쪽|오른쪽)(?:을|으로)\s*(?:본다|돈다|향한다)', re.I)
    for line in visual.splitlines():
        if direction.search(line) and not re.search(r'\bscreen\b|\bcamera\b|\bcharacter(?:[’\x27]s)?\b|화면|인물 기준', line, re.I):
            add('L13', 'direction cue may lack a screen/character reference', 'warning')
            break
    if re.search(r'\b(?:first|last)\s+\d+(?:\.\d+)?\s+seconds?\b|(?:처음|마지막)\s*\d+(?:\.\d+)?\s*초|초반|후반', blocks.get('B6', ''), re.I):
        add('L14', 'check B6 for global relative timing', 'warning')

    for i, shot in enumerate(shots, 1):
        segments = shot.get('segments', [])
        intensities = [seg.get('intensity') for seg in segments]
        if len(intensities) > 1:
            if any(type(n) is not int or not 1 <= n <= 5 for n in intensities):
                add('L16', f'shot {i}: incomplete intensity values', 'unverified')
            elif len(set(intensities)) == 1:
                add('L16', f'shot {i}: all intensities are equal', 'warning')
        beats = split_blocks(shot_text.get(str(i), ''), {str(n): f'Beat {n}' for n in range(1, len(segments)+1)})
        if segments and len(beats) != len(segments):
            for rule in ('L11', 'L19'):
                add(rule, f'shot {i}: beat prose is not mapped to all segments', 'unverified')
        for n, beat in beats.items():
            text = without_dialogue(beat)
            if re.search(r'^(?:Emotion|감정):', text, re.M | re.I) and not re.search(r'^(?:Action|동작):[ \t]*\S', text, re.M | re.I):
                add('L11', f'shot {i}, beat {n}: emotion without explicit observable action', 'warning')
            if not re.search(r'^(?:Props|Hands|소품|손):[ \t]*\S', text, re.M | re.I):
                add('L19', f'shot {i}, beat {n}: hand/prop statement missing', 'warning')

    native_audio_findings(blocks, shots, shot_text, add)
    # Block only affirmative, stand-alone visual requirements; open-ended
    # semantic contradictions still require the QA reviewer.
    if re.search(BANS[1], blocks.get('B7', ''), re.I) and re.search(
        r'^\s*(?:the |a )?(?:sign|envelope|label)\s+(?:clearly\s+)?reads\s+[^\n]+$',
        visual, re.M | re.I
    ):
        add('L20', 'a visual object explicitly displays text forbidden by B7')

    # DES-45 P1-3: Selective slow-motion vs global slow-motion ban contradiction (L20)
    b7_text = blocks.get('B7', '')
    has_global_slomo_ban = bool(re.search(
        r'\b(?:no|without|avoid)\s+slow[-\s]?motion\b|슬로(?:우)?모션\s*(?:금지|없음)', b7_text, re.I
    ))
    has_selective_slomo = bool(re.search(r'\bselective(?:ly)?\b|선택적', b7_text, re.I))
    requests_slomo = any(
        s.get('tempo') in ('slow_motion', 'speed_ramp')
        or any(seg.get('tempo') in ('slow_motion', 'speed_ramp') for seg in s.get('segments', []))
        for s in shots
    ) or bool(re.search(r'\bslow[-\s]?motion\b|슬로(?:우)?모션', blocks.get('B5', ''), re.I))
    if requests_slomo and has_global_slomo_ban and not has_selective_slomo:
        add('L20', 'B7 bans slow motion globally while B5/shots request slow_motion or speed_ramp; use selective slow motion phrasing')


def reaction_order(project: Path, side: dict, line: str, word: str, reaction_at, window) -> str | None:
    """Check a linked reaction against cue bounds and optional pinned word timing."""
    reaction_at = seconds(reaction_at)
    start, end = map(seconds, window)
    if reaction_at < start:
        return 'error'
    if reaction_at >= end:
        return None
    try:
        event_map = canonical_json(project, side['stimulus_source'], 'CNT')
        if not side.get('screenplay') or not side.get('gen') or any(
            event_map.get(key) != side[key] for key in ('screenplay', 'gen')
        ):
            return 'unverified'
        events = [event for event in event_map['word_events']
                  if event['dialogue'] == line and event['word'] == word]
        if len(events) != 1:
            return 'unverified'
        offset = seconds(side['global_offset_s'])
        left, right = (seconds(events[0][key]) - offset for key in ('start_s', 'end_s'))
        if not start <= left < right <= end:
            return 'unverified'
    except (OSError, KeyError, TypeError, ValueError, InvalidOperation, AttributeError):
        return 'unverified'
    return 'error' if reaction_at < right else None


def identity_text(project: Path, refs: list[str]) -> str:
    if not isinstance(refs, list) or not refs:
        raise ValueError('identity_sources must be a nonempty list')
    chunks = []
    for ref in refs:
        match = re.fullmatch(r'((CHR-[0-9]{2}|WRD-[0-9]{2}[a-z])@v[1-9][0-9]*)#(anchor|prompt)', ref)
        if not match:
            raise ValueError(f'invalid identity source: {ref}')
        pin, artifact, anchor = match.groups()
        if anchor != ('anchor' if artifact.startswith('CHR-') else 'prompt'):
            raise ValueError(f'invalid identity locator: {ref}')
        text = pinned_bytes(project, pin, artifact).decode('utf-8')
        sections = re.findall(rf'^##[ \t]+{anchor}[ \t]*\n(.*?)(?=^#{{1,2}}[ \t]|\Z)', text, re.M | re.S)
        if len(sections) != 1 or not sections[0].strip():
            raise ValueError(f'identity source section missing or ambiguous: {ref}')
        chunks.append(sections[0].strip())
    return '\n'.join(chunks)


def _check_mkq02(prompt: str, side: dict, add) -> None:
    """DES-98 (MKQ-02): warn if a period costume preset conflicts with modern/anachronistic set architecture."""
    if side.get('set_architecture_lock') is False:
        return
    try:
        import des98_controls as dc
        res = dc.check_era_lock(prompt, set_architecture_lock=True)
    except Exception:
        return
    for f in res.get('findings') or []:
        add('MKQ-02', f['message'], 'warning')


def _check_des102_acting_density(prompt: str, side: dict, add) -> None:
    """DES-102 (AD01-AD08): check acting density & model-fit when DES-101 acting controls are present."""
    try:
        from cp2 import acting_density_lint as adl
        from cp2 import cinematic_acting as ca
        if not ca.has_acting_controls(side):
            return
        findings = adl.lint_compiled_prompt(
            {'compiled_prompt': prompt, 'target_model': side.get('target_model'), 'provider_params': side},
            side,
            target_model=side.get('target_model'),
        )
    except Exception:
        return
    for f in findings:
        add(f['code'], f['message'], f['severity'])


def lint(kind: str, prompt: str, side: dict, project: Path) -> list[dict]:
    results = []

    def add(code: str, message: str, severity: str = 'error') -> None:
        results.append(dict(code=code, message=message, severity=severity))

    blocks = split_blocks(prompt, side['block_markers'])
    if kind == 'image':
        if INTERNAL_ID.search(prompt) or extract_quotes(prompt):
            add('I4', 'internal ID or quoted text found in image prompt')
        if not all(re.search(p, prompt, re.I) for p in BANS[1:]):
            add('I5', 'explicit text and watermark exclusions are required')
        if re.search(r'\bthen\b', prompt, re.I):
            add('I6', 'inspect possible temporal chaining', 'warning')
        if 'identity_sources' not in side:
            add('I1', 'identity source pins not supplied', 'unverified')
        elif side['identity_sources'] == []:
            reason = side.get('identity_na_reason')
            try:
                evidence = canonical_json(project, side['sheet_baseline'], r'SHT-[0-9]{2}')
                empty_roster = evidence['visible_by_panel'][side['panel']] == []
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                empty_roster = False
            if not (empty_roster and isinstance(reason, str) and reason.strip() and not blocks.get('identity')):
                add('I1', 'zero-cast exception requires an empty registered panel roster, a reason, and no identity text')
        else:
            try:
                expected_identity = identity_text(project, side['identity_sources'])
            except (OSError, ValueError, KeyError, TypeError) as error:
                add('I1', str(error))
            else:
                if blocks.get('identity') != expected_identity:
                    add('I1', 'identity block differs from pinned character and wardrobe text')
        if not side.get('sheet_baseline'):
            for rule in ('I2', 'I3', 'I7'):
                add(rule, 'registered sheet baseline not supplied', 'unverified')
        else:
            try:
                sheet = canonical_json(project, side['sheet_baseline'], r'SHT-[0-9]{2}')
            except (OSError, ValueError, KeyError, TypeError) as error:
                for rule in ('I2', 'I3', 'I7'):
                    add(rule, str(error))
            else:
                panel = side.get('panel')
                composition = blocks.get('composition', '')
                visible = sheet.get('visible_by_panel', {}).get(panel)
                counts = [line.strip() for line in composition.splitlines() if line.strip().startswith('Visible people:')]
                if not isinstance(visible, list) or any(not isinstance(ref, str) for ref in visible):
                    add('I2', 'panel roster is absent or invalid')
                elif len(set(visible)) != len(visible) or counts != [f'Visible people: {len(visible)}']:
                    add('I2', 'prompt count differs from registered panel roster')
                digest = sheet.get('style_hash')
                if not re.fullmatch(r'[0-9a-f]{64}', str(digest)):
                    add('I3', 'registered style hash is invalid')
                elif not blocks.get('style') or normalized_hash(blocks['style']) != digest:
                    add('I3', 'panel style differs from the registered sheet style')
                axis = sheet.get('axis_by_panel', {}).get(panel)
                if not axis:
                    add('I7', 'registered axis statement not supplied', 'unverified')
                elif not direction_matches(composition, 'Axis:', axis):
                    add('I7', 'composition axis differs from sheet baseline')
        _check_mkq02(prompt, side, add)
        return results

    duration = seconds(side['duration_s'])
    shots = side['shots']
    if not covers(shots, 0, duration):
        add('L1', 'shots must cover the generation interval in order')
    segments = []
    for shot in shots:
        children = shot.get('segments', [])
        if not covers(children, *interval(shot)):
            add('L1', f'segments must cover shot {shot.get("cut", shot["t"])}')
        segments.extend(children)
    expected = []
    declared = [line for seg in segments for line in seg.get('dialogue', [])]
    try:
        source = screenplay(project, side.get('screenplay', '')) if declared or side.get('screenplay') else {}
    except (OSError, ValueError, KeyError) as error:
        add('L2', str(error))
        source = {}
    audio_path = side.get('audio_path')
    hybrid_strategy = side.get('hybrid_strategy')
    labels = side.get('labels', {})
    # L-cut: a line spoken in one shot and listed under ``continues`` in the following shots is
    # measured over its whole window, up to the end of the last shot that carries it.
    carry_end = {}
    for shot in shots:
        for line in shot.get('continues') or []:
            carry_end[line] = interval(shot)[1]
    for shot in shots:
        shot_audio = shot.get('cut_audio_path')
        for seg in shot.get('segments', []):
            ids = seg.get('dialogue', [])
            if not ids:
                continue
            speakers = seg.get('speakers') or ([seg['speaker']] if seg.get('speaker') else [])
            if not speakers or type(seg.get('onscreen')) is not bool:
                add('L4', f'{ids}: speaker and explicit onscreen boolean are required')
            if any(not labels.get(spk) for spk in speakers):
                add('L18', f'{ids}: sidecar speaker is not in labels')
            if (audio_path in ('native', 'hybrid') and hybrid_strategy != 'sfx_native'
                    and shot_audio not in ('separate', 'silent') and seg.get('onscreen') is False):
                if not _OFFSCREEN_SUPPRESS.search(blocks.get('B5', '')):
                    add('L4', f'{ids}: onscreen=false requires off-screen/closed-mouth suppression in B5')
            if not all(DIALOGUE.fullmatch(line) and line in source for line in ids):
                add('L2', f'{ids}: unknown screenplay dialogue ID')
                continue
            expected.extend(source[line] for line in ids)
            t0, t1 = interval(seg)
            t1 = max([t1] + [carry_end[line] for line in ids if line in carry_end])
            try:
                lang = side['dialogue_language']
                units, trusted = count_units(' '.join(source[line] for line in ids), lang)
                pauses = seg.get('pauses', 0)
                if type(pauses) is not int or pauses < 0:
                    raise ValueError('pauses must be a nonnegative integer')
                verdict = rate_verdict(units, float(t1-t0), lang, seg.get('mode', 'normal'), pauses, trusted and units > 0)
            except (ValueError, KeyError) as error:
                add('L3', f'{ids}: {error}', 'unverified')
            else:
                if verdict != 'ok':
                    add('L3', f'{ids}: estimated speech rate {verdict}',
                        {'block': 'error', 'warn': 'warning', 'unverified': 'unverified'}[verdict])
    if extract_quotes(blocks.get('B5', '')) != expected:
        add('L2', 'B5 quoted dialogue differs from sidecar-assigned screenplay lines')
    if len(declared) != len(set(declared)):
        add('L2', 'dialogue is assigned more than once in this generation')
    local_hashes = side.get('fixed_block_hash', {})
    baseline = None
    if side.get('fixed_block_baseline'):
        try:
            baseline = json.loads(pinned_bytes(project, side['fixed_block_baseline'], 'GEN-01'))['fixed_block_hash']
            if not isinstance(baseline, dict) or any(
                not re.fullmatch(r'[0-9a-f]{64}', str(baseline.get(name, ''))) for name in FIXED
            ):
                raise ValueError('baseline is missing valid fixed block hashes')
        except (OSError, ValueError, KeyError, TypeError) as error:
            add('L5', str(error))
            baseline = None
    else:
        add('L5', 'project baseline not pinned; local sidecar hashes are not independent evidence', 'unverified')
    has_silent_cut = side.get('cut_audio_path') == 'silent' or any(
        s.get('cut_audio_path') == 'silent' or s.get('silent_cut') is True for s in shots
    )
    has_hybrid_cut = audio_path == 'hybrid' or any(
        s.get('cut_audio_path') in ('separate', 'silent') for s in shots
    )
    exempt_baseline_blocks: set[str] = set()
    if has_hybrid_cut or has_silent_cut:
        exempt_baseline_blocks.add('B6')
    if has_silent_cut:
        exempt_baseline_blocks.update(('B1', 'B3', 'B7'))
    for name in FIXED:
        actual = normalized_hash(blocks.get(name, ''))
        local = local_hashes.get(name)
        if local and local != actual:
            add('L5', f'{name} differs from the local sidecar hash')
        if baseline is not None and name not in exempt_baseline_blocks and actual != baseline[name]:
            add('L5', f'{name} differs from the registered project baseline')

    cues = {}
    for seg in segments:
        for line in seg.get('dialogue', []):
            cues.setdefault(line, []).append(interval(seg))
    for seg in segments:
        link = seg.get('reaction_to', seg.get('stimulus'))
        if not link:
            continue
        line, word = link.get('dialogue'), link.get('word')
        windows = cues.get(line, [])
        if len(windows) != 1 or line not in source or not isinstance(word, str) or not word or word not in source[line]:
            add('L9', f'{line}: stimulus line, word or interval cannot be resolved', 'unverified')
            continue
        reaction_at, _ = interval(seg)
        verdict = reaction_order(project, side, line, word, reaction_at, windows[0])
        if verdict == 'error':
            add('L9', f'{line}: reaction precedes the resolved stimulus boundary')
        elif verdict == 'unverified':
            add('L9', f'{line}: within-cue reaction lacks unique pinned word timing', 'unverified')
    prompt_profile = side.get('prompt_profile') or 'full_8block'
    if prompt_profile not in ('full_8block', 'multishot_compact', 'action_timeline'):
        add('L12', f'unknown prompt_profile: {prompt_profile!r}')
    compact_profile = prompt_profile in ('multishot_compact', 'action_timeline')

    if not all(re.search(p, blocks.get('B7', ''), re.I) for p in BANS):
        add('L7', 'B7 requires explicit caption, text and watermark exclusions')
    if INTERNAL_ID.search(prompt):
        add('L8', 'an internal ID appears in the final prompt')
    required_blocks = {'B1', 'B3', 'B5', 'B6', 'B7'} if compact_profile else VIDEO
    missing = sorted(required_blocks - {key for key, text in blocks.items() if text})
    if missing:
        add('L12', f'missing or empty blocks: {", ".join(missing)}')
    if has_bgm_request(blocks, side, expected):
        add('L21', 'B1-B8 must not request non-diegetic BGM/OST generation')
    facts = side.get('model_facts', {})
    ttl = facts.get('ttl_days', side.get('ttl_days', 30))
    voice_ref_active = bool(side.get('voice_references')) or any(
        isinstance(facts.get(k), dict)
        and isinstance(facts[k].get('value'), dict)
        and facts[k]['value'].get('supported') is True
        for k in ('voice_reference', 'speech_video_reference')
    )
    if audio_path in ('native', 'hybrid') and hybrid_strategy != 'sfx_native' and voice_ref_active:
        vrefs = side.get('voice_references') or {}
        unreferenced_native = set(side.get('unreferenced_native_voices') or [])
        for shot in shots:
            if shot.get('cut_audio_path') in ('separate', 'silent'):
                continue
            for seg in shot.get('segments', []):
                if not seg.get('dialogue'):
                    continue
                speakers = seg.get('speakers') or ([seg['speaker']] if seg.get('speaker') else [])
                for spk in speakers:
                    if spk in unreferenced_native and spk not in vrefs:
                        continue
                    entry = vrefs.get(spk)
                    if (not isinstance(entry, dict) or not entry.get('ref')
                            or not re.fullmatch(r'[0-9a-f]{64}', str(entry.get('sha256', '')))):
                        add('L22', f'{spk}: missing or invalid voice_references entry for native/hybrid dialogue')
                if (seg.get('overlap') is True or len(speakers) > 1) and shot.get('cut_audio_path') != 'separate':
                    sv_max = facts.get('speech_video_reference', {}).get('value', {}).get('max_per_request')
                    if sv_max == 1:
                        add('L22', f'{seg.get("dialogue")}: overlap multi-speaker exceeds single speech_video_reference slot')

    need_separate_dialogue_ban = (
        audio_path == 'separate'
        or (audio_path == 'hybrid' and (hybrid_strategy == 'sfx_native' or any(s.get('cut_audio_path') == 'separate' for s in shots)))
    )
    if need_separate_dialogue_ban and re.search(
        r'\b(?:generate|synthesize) (?:the )?(?:dialogue|voice)\b|대사는 원생 생성한다', blocks.get('B6', ''), re.I
    ):
        add('L15', 'B6 requests dialogue generation on a separate audio path')
    if has_silent_cut:
        for blk in ('B1', 'B3', 'B5', 'B7'):
            if not _SILENT_DECL.search(blocks.get(blk, '')):
                add('L15', f'{blk}: explicit silent cut requires quad SILENT declaration')

    limit = facts.get('max_duration_s')
    ratios = facts.get('aspects')
    if not (isinstance(limit, dict) and isinstance(ratios, dict) and
            all(effective_status(x, ttl) == 'verified' for x in (limit, ratios)) and side.get('aspect')):
        add('L10', 'model duration or aspect evidence is not verified', 'unverified')
    elif duration > seconds(limit['value']) or side['aspect'] not in ratios['value']:
        add('L10', 'requested duration or aspect exceeds verified model support')
    if audio_path == 'native':
        na = facts.get('native_audio')
        if not (isinstance(na, dict) and effective_status(na, ttl) == 'verified'):
            add('L10', 'model native_audio evidence is not verified', 'unverified')
        elif na.get('value') is not True:
            add('L10', 'audio_path=native is not supported by verified model native_audio=false')
        elif declared:
            dl = facts.get('dialogue_languages')
            if not (isinstance(dl, dict) and effective_status(dl, ttl) == 'verified'):
                add('L10', 'model dialogue_languages evidence is not verified', 'unverified')
            elif not isinstance(dl.get('value'), list) or side.get('dialogue_language') not in dl['value']:
                add('L10', f'dialogue_language {side.get("dialogue_language")} is not in verified dialogue_languages')
    elif audio_path == 'hybrid' and hybrid_strategy == 'sfx_native':
        ns = facts.get('native_sfx')
        na = facts.get('native_audio')
        ns_ok = isinstance(ns, dict) and effective_status(ns, ttl) == 'verified' and ns.get('value') is True
        na_ok = isinstance(na, dict) and effective_status(na, ttl) == 'verified' and na.get('value') is True
        if not (ns_ok or na_ok):
            add('L10', 'hybrid sfx_native requires verified native_sfx or native_audio', 'unverified')
    # DES-45: Optional provider policy pre-checks from verified model_facts (warnings only)
    ext_face = facts.get('external_face_ref_allowed')
    if isinstance(ext_face, dict) and effective_status(ext_face, ttl) == 'verified' and ext_face.get('value') is False:
        has_ext_face_ref = any(
            isinstance(r, dict)
            and r.get('role') in ('identity_ref', 'character_sheet')
            and r.get('attach') not in ('prev_tail', 'prev_tail_video', 'prev_ref')
            and r.get('platform_native') is not True
            for r in (side.get('references') or [])
        )
        if has_ext_face_ref:
            add('L10', 'external_face_ref_allowed=false: external photorealistic face reference may be rejected by provider; use platform-native character generation or location_ref + text cast lock', 'warning')
    combat_pol = facts.get('combat_weapon_policy')
    if isinstance(combat_pol, dict) and effective_status(combat_pol, ttl) == 'verified' and combat_pol.get('value') == 'strict':
        if re.search(r'\b(?:arrow|bow|sword|gun|knife|stab|shoot|punch|kick|strike|blood|kill)\b|화살|칼|총|펀치|발차기|타격', blocks.get('B5', ''), re.I):
            add('L10', 'combat_weapon_policy=strict: combat/weapon cues in B5 may trigger provider safety refusal; route to permissive model or use non-combat choreography', 'warning')
    shot_text = split_blocks(blocks.get('B5', ''), {str(i): f'Shot {i}' for i in range(1, len(shots) + 1)})
    if compact_profile:
        # In compact profiles, inline Axis:/Light: lines are optional, but registered sidecar
        # direction sources must still resolve cleanly to valid CTY/LGT pins.
        for i, shot in enumerate(shots, 1):
            for rule, pin, pattern, key in (
                ('L6', side.get('axis_source'), 'CTY', 'axis_by_cut'),
                ('L17', shot.get('lighting'), r'LGT-[0-9]{2}', 'light_by_cut'),
            ):
                if pin:
                    try:
                        canon = canonical_json(project, pin, pattern)
                        _ = canon[key][shot['cut']]
                    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
                        add(rule, f'shot {i}: {error}', 'unverified')
    else:
        for i, shot in enumerate(shots, 1):
            for rule, pin, pattern, key, prefix in (
                ('L6', side.get('axis_source'), 'CTY', 'axis_by_cut', 'Axis:'),
                ('L17', shot.get('lighting'), r'LGT-[0-9]{2}', 'light_by_cut', 'Light:'),
            ):
                if not pin:
                    add(rule, f'shot {i}: no registered direction source', 'unverified')
                    continue
                try:
                    canon = canonical_json(project, pin, pattern)
                    expected_direction = canon[key][shot['cut']]
                    if not direction_matches(shot_text.get(str(i), ''), prefix, expected_direction):
                        add(rule, f'shot {i}: direction line missing, repeated, or differs from {pin}',
                            'warning' if rule == 'L17' else 'error')
                except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
                    add(rule, f'shot {i}: {error}', 'unverified')
    prose_findings(blocks, shots, shot_text, expected, add)
    if compact_profile:
        # In multishot_compact, per-beat Props/Hands warnings and Beat-mapped prose are optional;
        # keep blocking safety/timeline/quote rules intact.
        results[:] = [f for f in results if f['code'] not in ('L11', 'L19')]
    results.extend(lint_references(side, blocks))
    # DES-45 P1-2: Warn when a single identity_ref/character_sheet slot packs > 2 characters
    for ref in side.get('references') or []:
        if not isinstance(ref, dict):
            continue
        if ref.get('role') in ('identity_ref', 'character_sheet') or ref.get('attach') == 'character_sheet':
            chars = ref.get('characters')
            count = ref.get('cast_count') if isinstance(ref.get('cast_count'), int) else (len(chars) if isinstance(chars, list) else 0)
            if count > 2:
                add('L29', f'{ref.get("ref", "?")}: single reference slot binds {count} characters (>2); split into per-character slots to prevent drop/attribute bleed', 'warning')
    # DES-45 실측 보강 (L30): Warn when one hand holds a prop without stating the opposite hand's state
    for i, _shot in enumerate(shots, 1):
        body = shot_text.get(str(i), '')
        if not body:
            continue
        for line in set(expected):
            for left_q, right_q in (('"', '"'), ('“', '”'), ('「', '」')):
                body = body.replace(f'{left_q}{line}{right_q}', '')
        has_left = bool(re.search(r'\bleft\s+hand\b|왼손', body, re.I))
        has_right = bool(re.search(r'\bright\s+hand\b|오른손', body, re.I))
        has_other_or_both = bool(re.search(
            r'\b(?:both|other|free|opposite)\s+hands?\b|양손|두\s*손|다른\s*손|빈손|한\s*손은\s*비',
            body, re.I,
        ))
        has_hold = bool(re.search(
            r'\b(?:held|holds?|holding|grips?|gripping|carries|carrying|clutches?|clutching|wields?|wielding)\b|쥐고|들고|잡고|쥔\s*채',
            body, re.I,
        ))
        if (has_left ^ has_right) and has_hold and not has_other_or_both:
            add('L30', f'shot {i}: one hand holds a prop without stating the opposite hand state (e.g. "other hand empty") — risks symmetric prop duplication', 'warning')
    # DES-63 §4.2 (L31): Warn on statue/freeze wording that causes models to stiffen characters into statues
    statue_re = re.compile(
        r'\b(?:motionless|completely\s+still|very\s+still|stands?\s+still|does\s+not\s+move|without\s+moving|frozen\s+in\s+place)\b',
        re.I,
    )
    for i, _shot in enumerate(shots, 1):
        body = shot_text.get(str(i), '')
        if not body:
            continue
        cleaned = body
        for line in set(expected):
            for left_q, right_q in (('"', '"'), ('“', '”'), ('「', '」')):
                cleaned = cleaned.replace(f'{left_q}{line}{right_q}', '')
        m_st = statue_re.search(cleaned)
        if m_st:
            add('L31', f'shot {i}: statue wording {m_st.group(0)!r} risks freezing character into a rigid statue; describe subtle living posture instead', 'warning')
    # DES-63 §4.2 (L32): Warn when CU/ECU shot directs off-frame lower-body movement on Subject/Action lines
    lower_body_re = re.compile(r'\b(?:feet|steps?\s+forward|steps?\s+back|knees?|legs?|walks?\s+across)\b|발걸음|무릎|다리', re.I)
    bg_context_re = re.compile(r'\b(?:background|passersby|pedestrians|crowd)\b|배경|행인', re.I)
    for i, shot in enumerate(shots, 1):
        scale = str((shot.get('shot_size') or shot.get('scale') or '') if isinstance(shot, dict) else '').strip().upper()
        body = shot_text.get(str(i), '')
        if not scale and body:
            m_sc = re.search(r'\b(ECU|CU)\b', body.splitlines()[0] if body.splitlines() else '')
            if m_sc:
                scale = m_sc.group(1)
        if scale not in ('CU', 'ECU') or not body:
            continue
        for ln in body.splitlines():
            if not re.match(r'^\s*(?:Subject|Action)\s*:', ln, re.I):
                continue
            if bg_context_re.search(ln):
                continue
            m_lb = lower_body_re.search(ln)
            if m_lb:
                add('L32', f'shot {i} ({scale}): off-frame lower-body cue {m_lb.group(0)!r} in close-up Subject/Action line risks framing collapse', 'warning')
                break
    # DES-63 §4.2 (L33): Optional verbatim anchor check when same-language CHR ## anchor is present
    b3_text = (blocks.get('B3') or '').strip()
    if b3_text and project and Path(project).is_dir():
        chr_dir = Path(project) / '02_assets' / 'characters'
        if chr_dir.is_dir():
            b3_has_ko = bool(re.search(r'[\uac00-\ud7a3]', b3_text))
            for chr_id in sorted({c for c in (side.get('characters') or []) if isinstance(c, str)}):
                chr_file = chr_dir / f'{chr_id}.md'
                if not chr_file.is_file():
                    continue
                chr_txt = chr_file.read_text(encoding='utf-8', errors='ignore')
                m_anc = re.search(r'^##\s+anchor\s*\n+(.+?)(?:\n##\s|\Z)', chr_txt, re.M | re.S)
                if not m_anc:
                    continue
                anc_body = ' '.join(
                    ln.strip() for ln in m_anc.group(1).splitlines()
                    if ln.strip() and not ln.strip().startswith(('LOCKED:', 'FREE:', '>', '#', '<!--'))
                ).strip()
                if len(anc_body) < 12:
                    continue
                anc_has_ko = bool(re.search(r'[\uac00-\ud7a3]', anc_body))
                if anc_has_ko != b3_has_ko:
                    continue  # skip cross-language comparison (avoid false positive on translation)
                if anc_body.lower() not in re.sub(r'\s+', ' ', b3_text).lower():
                    add('L33', f'{chr_id}: B3 character anchor text deviates from CHR ## anchor verbatim wording (DRF-01 prompt rewording risk)', 'warning')
    # DES-47 (VPC01–VPC03): Universal pre-submission warnings for Seedance 2.6 & multishot reliability
    if len(shots) >= 3:
        for i, shot in enumerate(shots, 1):
            t = shot.get('t') if isinstance(shot, dict) else None
            if isinstance(t, list) and len(t) == 2:
                try:
                    sdur = float(t[1]) - float(t[0])
                except (TypeError, ValueError):
                    continue
                if sdur < 1.0:
                    add('VPC01', f'shot {i} ({sdur:.2f}s): micro-shot (<1.0s) in {len(shots)}-shot take risks being dropped by multishot video models', 'warning')
    cam_move_res = (
        ('push_in', r'\bpush(?:ing)?\s+in\b|\bdolly\s+in\b|\bzoom(?:ing)?\s+in\b|푸시\s*인|돌리\s*인|줌\s*인'),
        ('pull_out', r'\bpull(?:ing)?\s+(?:out|back)\b|\bdolly\s+out\b|\bzoom(?:ing)?\s+out\b|풀\s*아웃|돌리\s*아웃|줌\s*아웃'),
        ('pan', r'\bwhip\s+pan\b|\bpan(?:ning)?(?:\s+(?:left|right))?\b|휩\s*팬|패닝'),
        ('tilt', r'\btilt(?:ing)?(?:\s+(?:up|down))?\b|틸트'),
        ('orbit', r'\borbit(?:al|ing)?\b|\barc\b|오비트|회전\s*무빙'),
        ('tracking', r'\btracking\b|\bfollow\s+shot\b|트래킹'),
        ('crane', r'\bcrane\b|\bpedestal\b|크레인'),
    )
    for i, shot in enumerate(shots, 1):
        t = shot.get('t') if isinstance(shot, dict) else None
        body = shot_text.get(str(i), '')
        if not body or not (isinstance(t, list) and len(t) == 2):
            continue
        try:
            sdur = float(t[1]) - float(t[0])
        except (TypeError, ValueError):
            continue
        if sdur <= 3.0:
            found_moves = [name for name, pat in cam_move_res if re.search(pat, body, re.I)]
            if len(found_moves) >= 2:
                add('VPC02', f'shot {i} ({sdur:.1f}s): short shot combines >=2 camera moves ({", ".join(found_moves)}); limit to one primary move', 'warning')
    no_audio_global = bool(re.search(r'\bno\s+audio\b', blocks.get('B7', ''), re.I))
    for i, shot in enumerate(shots, 1):
        if not isinstance(shot, dict):
            continue
        body = shot_text.get(str(i), '')
        is_silent_cut = (shot.get('cut_audio_path') == 'silent') or (shot.get('silent_cut') is True) or no_audio_global
        if not is_silent_cut or not body:
            continue
        has_angle_sfx = bool(re.search(r'<[^<>\n]{2,}>', body))
        has_braced_speech = bool(re.search(r'\{[^{}\n]{2,}\}', body))
        has_pos_speech = bool(shot.get('has_speech') is True and shot.get('cut_audio_path') == 'silent')
        if has_angle_sfx or has_braced_speech or has_pos_speech:
            add('VPC03', f'shot {i}: silent/no-audio cut contains positive SFX (<...>) or speech directives; remove audio cues to avoid contradiction', 'warning')
    # DES-47 (VPC04–VPC06): Conditioning paradigm & node_canvas checks
    gen_mode_raw = str(side.get('generation_mode') or '').strip().lower()
    if gen_mode_raw in ('flf2v', 'first_last_frame', 'flf', 'start_end'):
        s_frame = side.get('start_frame')
        e_frame = side.get('end_frame')
        if not s_frame or not e_frame:
            add('VPC04', 'flf2v packet requires both start_frame and end_frame', 'error')
        s_asp = side.get('start_frame_aspect')
        e_asp = side.get('end_frame_aspect')
        if s_asp and e_asp and str(s_asp).strip() != str(e_asp).strip():
            add('VPC04', f'flf2v start/end frame aspect mismatch: {s_asp} vs {e_asp}', 'error')
        for r in side.get('references') or []:
            if not isinstance(r, dict):
                continue
            r_role = str(r.get('role') or '')
            r_attach = str(r.get('attach') or '')
            if r_role in ('element', 'element_ref') or (r_role in ('first_frame', 'last_frame') and r_attach == 'character_sheet'):
                add('VPC04', f'flf2v frame slot rejects {r_role}/{r_attach or "element"}', 'error')
        if len(shots) > 1:
            t_arch_check = str(side.get('transition_archetype') or '').strip().lower()
            allowed_multi = {'pass_through', 'whip_pan', 'match_cut_impact', 'occlusion_transition'}
            if t_arch_check in allowed_multi:
                add('VPC05', f'flf2v packet spans {len(shots)} shots under explicit {t_arch_check} archetype; verify transition seam timing', 'warning')
            else:
                add('VPC05', f'flf2v packet spans {len(shots)} shots without an explicit bridge archetype (pass_through/whip_pan/match_cut_impact/occlusion_transition); severe mid-clip morphing risk', 'warning')
        locs_seen = {
            str(s.get('location') or '').split('@', 1)[0].strip()
            for s in shots if isinstance(s, dict) and str(s.get('location') or '').strip()
        }
        if len(locs_seen) > 1:
            t_arch_check = str(side.get('transition_archetype') or '').strip().lower()
            if t_arch_check in {'pass_through', 'whip_pan', 'match_cut_impact', 'occlusion_transition'}:
                add('VPC05', f'flf2v spans multiple locations ({sorted(locs_seen)}) via explicit {t_arch_check} archetype; confirm occluder/portal/blur peak', 'warning')
            else:
                add('VPC05', f'flf2v packet spans multiple locations ({sorted(locs_seen)}) without bridge archetype; risks morphing slop', 'warning')
        # DES-91 (VPC08): FLF2V bridge prose anchor, landing beat, and anti-morph guard check
        b5_txt = str(blocks.get('B5') or '')
        b7_txt = str(blocks.get('B7') or '')
        b2_txt = str(blocks.get('B2') or '')
        has_anchor = bool(re.search(r'(?:@image1|@Image\s*1|\[Image\s*1\]|<<<image_1>>>|first\s+frame|start\s+frame|시작\s*프레임)', b5_txt, re.I)) and bool(
            re.search(r'(?:@image2|@Image\s*2|\[Image\s*2\]|<<<image_2>>>|last\s+frame|end\s+frame|끝\s*프레임)', b5_txt, re.I)
        )
        has_landing = bool(re.search(r'\b(?:settl(?:e|es|ing)|land(?:s|ing)?|arrive|arrival|end\s+state)\b|안착|착지|도착\s*상태', b5_txt, re.I))
        combined_guard = f'{b2_txt}\n{b5_txt}\n{b7_txt}'
        has_guard = bool(re.search(
            r'\b(?:(?:no|zero)\s+black\s+frames|(?:no|zero)\s+jump\s+cuts|no\s+morph(?:ing)?|unbroken\s+continuous|single\s+continuous\s+(?:take|shot))\b|'
            r'점프\s*컷\s*금지|블랙\s*프레임\s*금지|모핑\s*금지',
            combined_guard, re.I,
        ))
        missing_bridge: list[str] = []
        if not has_anchor:
            missing_bridge.append('start/end frame slot anchor')
        if not has_landing:
            missing_bridge.append('arrival/landing beat')
        if not has_guard:
            missing_bridge.append('anti-morph/continuous-take guard (no black frames, no jump cuts)')
        if missing_bridge:
            add('VPC08', f'flf2v prompt missing bridge elements: {", ".join(missing_bridge)}', 'warning')
        # DES-91 (VPC09): FLF2V tempo-vs-delta & boundary compatibility warnings
        try:
            dur_val = float(side.get('duration_s') or 0.0)
        except (TypeError, ValueError):
            dur_val = 0.0
        if 0 < dur_val < 2.0:
            add('VPC09', f'flf2v duration ({dur_val:.1f}s) < 2.0s risks rushed morphing between keyframes', 'warning')
        elif dur_val > 8.0 and not (side.get('mid_beats') or side.get('frame_transitions')):
            add('VPC09', f'flf2v duration ({dur_val:.1f}s) > 8.0s without mid_beats/frame_transitions risks floating slow-motion', 'warning')
        compat = side.get('flf2v_compatibility')
        if isinstance(compat, dict):
            for ci in compat.get('issues') or []:
                if isinstance(ci, dict) and ci.get('message'):
                    add('VPC09', f'flf2v compatibility [{ci.get("code", "issue")}]: {ci["message"]}', str(ci.get('severity') or 'warning'))
    target_host = str(side.get('target_host') or '').strip().lower()
    binding_syntax = str(side.get('binding_syntax') or '').strip().lower()
    if target_host == 'dreamina_canvas' or binding_syntax == 'dreamina_node':
        all_text = '\n'.join(str(v) for v in blocks.values())
        for nid in side.get('text_context_nodes') or []:
            if nid and f'{{{{node:{nid}}}}}' in all_text:
                add('VPC06', f'text_context node {nid} must not appear as inline {{{{node:{nid}}}}} placeholder', 'error')
        if gen_mode_raw == 't2v':
            refs = [r for r in (side.get('references') or []) if isinstance(r, dict)]
            if refs:
                add('VPC06', 'dreamina_canvas t2v node forbids any media or text reference attachments', 'error')
    # DES-76 (VPC07): Zero-silent-video contract enforcement
    if side.get('non_silent_enforced') is True:
        if str(side.get('audio_path') or '').strip().lower() == 'silent':
            add('VPC07', 'non_silent_enforced=true forbids audio_path="silent" video generation', 'error')
        for i, shot in enumerate(shots, 1):
            if isinstance(shot, dict) and (shot.get('cut_audio_path') == 'silent' or shot.get('silent_cut') is True):
                add('VPC07', f'shot {i}: non_silent_enforced=true forbids silent cut output', 'error')
        combined_audio_neg = f"{blocks.get('B6', '')}\n{blocks.get('B7', '')}"
        if (re.search(r'\bSILENT\b', combined_audio_neg)
                or re.search(r'\bno\s+audio\b|\bwithout\s+audio\b|\bmute\s+output\b|무음\s*컷', combined_audio_neg, re.I)):
            add('VPC07', 'non_silent_enforced=true forbids "no audio"/"SILENT"/"무음 컷" directives in B6/B7', 'error')
    _check_mkq02(prompt, side, add)
    _check_des102_acting_density(prompt, side, add)
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kind', choices=('video', 'image'), required=True)
    parser.add_argument('--prompt', type=Path, required=True)
    parser.add_argument('--map', dest='sidecar', type=Path, required=True)
    parser.add_argument('--project', type=Path, required=True)
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    try:
        findings = lint(args.kind, args.prompt.read_text(encoding='utf-8'),
                        json.loads(args.sidecar.read_text(encoding='utf-8')), args.project)
    except (OSError, ValueError, KeyError, TypeError, InvalidOperation, AttributeError) as error:
        parser.error(str(error))
    print(json.dumps(findings, ensure_ascii=False, indent=2) if args.json else '\n'.join(
        f'{f["severity"]} {f["code"]}: {f["message"]}' for f in findings) or 'prompt checks OK')
    if any(f['severity'] == 'error' for f in findings):
        return 1
    return 3 if any(f['severity'] == 'unverified' for f in findings) else 0


if __name__ == '__main__':
    raise SystemExit(main())
