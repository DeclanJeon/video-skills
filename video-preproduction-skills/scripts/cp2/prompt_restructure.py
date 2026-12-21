"""Restructure model-neutral VPR IR into a prompt the target video model can actually follow (DES-47).

The 8-block VPR is an audit document: it quotes every screenplay line, repeats the reference rules
in B2, describes the whole series cast in B3 and lists every board cut as a shot. A video model reads
none of that well. This module turns the parsed blocks into submission material:

1. lines on a separate/silent audio path are not quoted; the shot keeps a silent, closed-mouth beat,
   so a native-audio model is not invited to voice narration;
2. every voiced line names its audio reference slot ("in the voice of Audio 1"), the binding that
   ties a timbre sample to the face that speaks;
3. the cast block keeps only the people who appear in the take;
4. reference usage rules appear once (slot mapping), never again inside B2;
5. the prompt is compressed along ``STEPS`` until it fits the profile's ``prompt_budget_chars`` (or,
   without one, ``max_prompt_chars``). The final step splits the budget by priority: references,
   exclusions, look and ending stay whole; the timeline keeps at least ``TIMELINE_SHARE`` and never
   loses a dialogue line; cast, setting and sound shrink clause by clause, while sentences that state a
   prohibition (no / never / not / music) and the cast's general notes stay whole.

It is deterministic and never invents content: compression only drops, merges or shortens author text.
What cannot fit after the last step is reported, and over ``max_prompt_chars`` blocks submission.
"""
from __future__ import annotations

import re
from typing import Any

from cp2.prompt_dialects import _collect_image_refs, _slot_token
from cp2.prompt_parse import split_blocks

_REF_SENTENCE = re.compile(
    r'Use\s+[^.]+?\s+only\s+for\s+[^.]+?\.\s*Do\s+not\s+copy\s+its\s+[^.]+?\.\s*'
    r'|Continue\s+from\s+the\s+last\s+[^.]+?\.\s*'
    r'|[^.\n]+?(?:은|는)\s+[^.\n]+?에만\s+쓰고\s+[^.\n]+?(?:은|는)\s+복사하지\s+않는다\.\s*',
    re.I,
)
_QUOTE = re.compile(r'"[^"\n]+"|“[^”\n]+”|「[^」\n]+」')
_META_SKIP = re.compile(r'^Beat\s+\d+\b', re.I)
_PROPS = re.compile(r'^(?:Props|Hands|소품|손)\s*:\s*', re.I)
_EMOTION = re.compile(r'^(?:Emotion|감정)\s*:\s*', re.I)
_ACTION = re.compile(r'^(?:Action|동작)\s*:\s*', re.I)
_AXIS = re.compile(r'^(?:Axis|축)\s*:\s*', re.I)
_LIGHT = re.compile(r'^(?:Light|조명)\s*:\s*', re.I)
_SOUND = re.compile(r'^(?:Sound|효과음)\s*:\s*', re.I)
_RHYTHM = re.compile(r'^(?:Rhythm|리듬)\s*:\s*', re.I)
UNVOICED_PATHS = ('separate', 'silent')
SILENT_OFFSCREEN = 'A wordless pause, mouths closed.'
# Compression ladder, least important first. Each step keeps every earlier one. Dialogue lines,
# reference slots, the outfit lock, sound policy and exclusions are never dropped.
STEPS = ('drop_props', 'drop_idle_emotion', 'merge_beats', 'first_sentence', 'digest_beats', 'drop_intent',
         'compact_refs', 'face_only_emotion', 'cast_essentials', 'trim_scene', 'drop_face', 'fewer_beats',
         'trim_delivery', 'fit_sections')
TIMELINE_SHARE = 0.45  # minimum share of the budget the timeline keeps in the final fit step
_WARDROBE = re.compile(
    r'\b(?:shirt|apron|dress|suit|coat|jacket|vest|uniform|tie|skirt|trousers|pants|jeans|hoodie|sweater|'
    r'blouse|gown|cap|hat|helmet|glasses|earrings?|necklace|ring|watch|bracelet|jewel\w*|badge|scarf|gloves|'
    r'shoes|boots|heels|bun|ponytail|braid|tattoo|scar|mole|'
    r'fur|pelage|stripe[sd]?|spot(?:s|ted)?|pattern(?:s|ed)?|tail|ears?|whiskers?|paws?|claws?|snout|muzzle|'
    r'horns?|wings?|scales?|feathers?|taller|shorter|smaller|larger|giant|tiny|scale|height|proportion)\b'
    r'|코트|니트|블레이저|재킷|자켓|정장|셔츠|블라우스|티셔츠|스웨트셔츠|후드|가디건|조끼|넥타이|'
    r'바지|팬츠|청바지|데님|스커트|치마|원피스|드레스|앞치마|우비|유니폼|군복|한복|'
    r'안경|선글라스|모자|헬멧|귀걸이|목걸이|반지|시계|팔찌|배지|명찰|가방|토트백|백팩|'
    r'신발|부츠|운동화|스니커즈|구두|단발|장발|웨이브|포니테일|앞머리|점|흉터|주름|'
    r'털|무늬|줄무늬|얼룩|꼬리|귀|수염|동공|발톱|체형|체구|비율|크기|키|등신'
    r'|^no\s|\bno\s', re.I)
_CJK_RE = re.compile(r'[\uac00-\ud7a3\u3040-\u30ff\u4e00-\u9fff]')
_SHARED_KO_FOOTER = re.compile(
    r'(?:^|\n|\.\s+)(?=(?:공통\s*규칙\s*:|모든\s*인물|두\s*인물|세\s*인물|등장인물\s*모두|시종\s*같은\s*얼굴))'
)
_SPEECH_INTRO_RE = re.compile(
    r'(?:말한다|외친다|속삭인다|묻는다|답한다|울먹이며\s*말한다|speaks?(?:\s+in\s+[A-Za-z]+)?|says?|whispers?|shouts?)\s*$',
    re.I,
)
_BIBLE_META_RE = re.compile(r'(?:^|\n+|(?<=[.!?])\s+)\s*(?:LOCKED|FREE)\s*:\s*', re.I)


def strip_bible_meta(b3: str) -> str:
    """Strip raw character-bible LOCKED:/FREE: meta headers while preserving their content."""
    if not b3:
        return b3
    cleaned = _BIBLE_META_RE.sub(' ', b3)
    return re.sub(r'[ \t]{2,}', ' ', cleaned).strip()
# trim_scene keeps these sentences; the final fit keeps only hard prohibitions (_HARD_RULE) whole
SOUND_RULE = re.compile(r'\b(?:no|never|not|only|music|score|bgm)\b|배경음악|음악.*(?:금지|없음|제외)|무음|자막.*(?:금지|없음)', re.I)
SCENE_RULE = re.compile(
    r'\b(?:no|never|not|only|always|keeps?|stays?|maintain|coherent|consistent|stepped|on\s+twos|on\s+threes|'
    r'lip-sync|mouth\s+flaps|three-point|shader|linework|without)\b'
    r'|유지|금지|항상|타이밍|입\s*모양|선화|셰이더|3점\s*조명|하지\s*않는다',
    re.I,
)
_HARD_RULE = re.compile(r"\b(?:no|never|not|without|nobody|nothing)\b|n't\b|\b(?:music|score|bgm)\b|배경음악|음악.*(?:금지|없음|제외)|무음|자막.*(?:금지|없음)", re.I)


def has(level: int, step: str) -> bool:
    """True when the compression level includes ``step``."""
    return level > STEPS.index(step)


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r'(?<=[.!?])\s+|\n+', text.strip()) if s.strip()]


def cast_essentials(b3: str, labels: dict[str, str]) -> str:
    """Per character keep the first clause (who) and wardrobe/marker clauses; faces come from images."""
    names = [lab for cid, lab in labels.items() if cid != 'NAR' and lab]
    if not names:
        return b3
    head = re.compile(rf'^({"|".join(re.escape(n) for n in sorted(names, key=len, reverse=True))}):\s*(.*)$', re.I | re.S)
    out = []
    for sent in _sentences(b3):
        m = head.match(sent)
        if not m:
            out.append(sent)  # general notes (outfit lock, badge rule) stay whole
            continue
        clauses = [c.strip() for c in m.group(2).rstrip('.').split(',') if c.strip()]
        keep = clauses[:1] + [c for c in clauses[1:] if _WARDROBE.search(c)]
        out.append(f'{m.group(1)}: {", ".join(keep)}.')
    return ' '.join(out)


def trim_scene(text: str, rule: re.Pattern[str]) -> str:
    """First sentence plus every sentence that states a rule (negation, only, always, keeps)."""
    sents = _sentences(text)
    return ' '.join(s for i, s in enumerate(sents) if i == 0 or rule.search(s))


def fit_text(text: str, limit: int, keep_whole=None) -> str:
    """Shrink ``text`` toward ``limit`` without breaking rules.

    Sentences for which ``keep_whole(sentence)`` is true (rules: no / only / always / keeps) stay
    intact. The others shrink clause by clause from the end, each keeping at least its first clause,
    in proportion to their length. Nothing is cut mid-clause, so the result may stay above ``limit``.
    """
    if len(text) <= limit:
        return text
    sents = _sentences(text)
    whole = [bool(keep_whole and keep_whole(s)) for s in sents]
    fixed = sum(len(s) + 1 for s, w in zip(sents, whole) if w)
    flex = sum(len(s) + 1 for s, w in zip(sents, whole) if not w) or 1
    ratio = max(0.0, (limit - fixed) / flex)
    return ' '.join(s if w else _cut_clauses(s, int(len(s) * ratio)) for s, w in zip(sents, whole))


def _cut_clauses(sentence: str, limit: int, allow_empty: bool = False, sep: str = r'[,;]') -> str:
    """Keep leading clauses (split at ``sep``) up to ``limit`` and close the sentence.

    Lists (cast, setting, sound) split at commas; action prose splits only at semicolons, because a
    comma inside a clause ("as Dana, finished, lifts her chin") is not a safe cut point.
    The first clause is kept even when it alone is over ``limit``, unless ``allow_empty``.
    """
    if len(sentence) <= limit:
        return sentence
    end = sentence[-1] if sentence[-1] in '.!?' else '.'
    clauses = [c.strip() for c in re.split(sep, sentence.rstrip('.!?')) if c.strip()]
    if allow_empty and (not clauses or len(clauses[0]) + 1 > limit):
        return ''
    kept = clauses[:1]
    for c in clauses[1:]:
        if len(', '.join(kept + [c])) + 1 > limit:
            break
        kept.append(c)
    return ', '.join(kept) + end



def cast_note(labels: dict[str, str]):
    """In B3 the general notes (outfit lock, badge rule) stay whole; character sentences shrink."""
    names = [lab for cid, lab in labels.items() if cid != 'NAR' and lab]
    head = re.compile(rf'^(?:{"|".join(re.escape(n) for n in names)}):', re.I) if names else None
    return lambda s: head is None or not head.match(s)


def hard_rule(s: str) -> bool:
    return bool(_HARD_RULE.search(s))


def trim_delivery(line: str) -> str:
    """'Dana, low and exact, unhurried, ..., in the voice of Audio 4: "..."' -> keep name + first descriptor."""
    m = re.match(r'^(?P<head>[^"“「]*?)(?P<bind>,? in the voice of [^:"]+|\s*\(in the voice of [^)]+\))?\s*:\s*(?P<quote>["“「].*)$', line)
    if not m:
        return line
    head = [h.strip() for h in m.group('head').split(',') if h.strip()]
    bind = (m.group('bind') or '').strip()
    bind = (', ' + bind.lstrip(', ')) if bind and not bind.startswith('(') else (' ' + bind if bind else '')
    return f'{", ".join(head[:2])}{bind}: {m.group("quote")}'


def speech_floor(entries: list[dict[str, Any]], beats: int) -> int:
    """Characters the timeline needs for its dialogue and beat headers alone."""
    return sum(len(' '.join(trim_delivery(x) for x in e['speech'])) + 1 for e in entries) + 20 * max(1, beats)


PLAIN_DIALECTS = ('wan', 'generic')
_PLAIN = {
    'identity': 'identity', 'face': 'face', 'costume': 'outfit', 'background': 'location', 'material': 'surfaces',
    'pose': 'pose', 'lighting': 'lighting', 'color': 'colour grade', 'text': 'text', 'style': 'look',
    'prop': 'prop', 'motion': 'movement', 'audio_voice': 'voice timbre',
}


def _plain(values: Any) -> str:
    words = [_PLAIN.get(str(v), str(v).replace('_', ' ')) for v in (values or [])]
    return ', '.join(dict.fromkeys(w for w in words if w))


def plain_slot_lines(side: dict[str, Any], refplan: dict[str, Any] | None, dialect: str, compact: bool) -> list[str]:
    """Reference slot mapping in plain words (no schema jargon such as audio_voice)."""
    lines = []
    rank = {'image': 0, 'video': 1, 'audio': 2}
    items = sorted(_collect_image_refs(side, refplan),
                   key=lambda it: (rank.get(str(it.get('media_kind') or 'image'), 0), it['resolved_slot']))
    for item in items:
        kind = str(item.get('media_kind') or 'image')
        if dialect == 'generic' and kind in ('video', 'audio') and not (refplan and refplan.get('elements')):
            continue  # same rule as render_slot_mappings: no refplan, no uploadable media slots
        token = _slot_token(dialect, item['resolved_slot'], str(item['label']).strip(), kind)
        if kind == 'audio':
            if item.get('role') == 'music_rhythm_ref':
                lines.append(f'{token}: rhythm and tempo only.' if compact else
                             f'{token}: rhythm and tempo pacing only; do not copy its background music.')
            else:
                lines.append(f'{token}: voice timbre only.' if compact else
                             f'{token}: voice timbre only; the spoken words come from this prompt.')
        elif compact and item.get('role') == 'storyboard_ref':
            lines.append(f'{token}: framing only.')
        elif compact:
            lines.append(f'{token}: {_plain(item.get("imports"))} only.')
        elif not compact and (item.get('attach') == 'character_sheet' or 'sheet' in str(item.get('role') or '')):
            ex = _plain(item.get('excludes'))
            sheet_guard = 'character sheet grid, turnaround poses, text labels'
            if 'grid' not in ex.lower() and 'sheet' not in ex.lower():
                ex = f'{ex}, {sheet_guard}' if ex else sheet_guard
            lines.append(f'{token}: take only its {_plain(item.get("imports"))}; ignore its {ex}.')
        else:
            ex = _plain(item.get('excludes'))
            lines.append(f'{token}: take only its {_plain(item.get("imports"))}' + (f'; ignore its {ex}.' if ex else '.'))
    return lines



def strip_reference_sentences(text: str) -> str:
    """Remove rendered reference-rule sentences (they are carried once by the slot mapping)."""
    return re.sub(r'[ \t]{2,}', ' ', _REF_SENTENCE.sub('', text)).strip()


def _base(ref: Any) -> str:
    return str(ref or '').split('@', 1)[0].split('(', 1)[0].strip()


def _audio_slots(side: dict[str, Any], refplan: dict[str, Any] | None) -> dict[str, int]:
    """speaker -> audio slot number, numbered exactly as the slot mapping numbers its Audio rows."""
    by_asset = {_base(it.get('asset')): it['resolved_slot']
                for it in _collect_image_refs(side, refplan) if it.get('media_kind') == 'audio' and it.get('asset')}
    slots: dict[str, int] = {}
    for speaker, binding in (side.get('voice_references') or {}).items():
        if isinstance(binding, dict) and _base(binding.get('ref')) in by_asset:
            slots[speaker] = by_asset[_base(binding.get('ref'))]
    return slots


def _bind_voice(line: str, token: str) -> str:
    """Insert ', in the voice of <token>' right before the colon that introduces the quote."""
    m = _QUOTE.search(line)
    if not m:
        return line
    head, tail = line[:m.start()].rstrip(), line[m.start():]
    if head.endswith(':'):
        return f'{head[:-1]}, in the voice of {token}: {tail}'
    return f'{head} (in the voice of {token}) {tail}'.strip()


_INLINE_SHOT = re.compile(r'^Shot\s+(\d+)(?:\s*\([^)]*\))?\s*:\s*(.*)$', re.I)


def _shot_bodies(b5: str, count: int) -> dict[str, str]:
    """Shot bodies from standalone `Shot N` markers, else from inline `Shot N (0-5s): ...` headers."""
    if not count:
        return {}
    bodies = split_blocks(b5, {str(i): f'Shot {i}' for i in range(1, count + 1)})
    if any(bodies.values()):
        return bodies
    parsed: dict[str, list[str]] = {}
    cur = None
    for raw in b5.splitlines():
        line = raw.strip()
        if not line:
            continue
        m = _INLINE_SHOT.match(line)
        if m:
            cur = m.group(1)
            parsed.setdefault(cur, [])
            if m.group(2).strip():
                parsed[cur].append(m.group(2).strip())
        elif cur is not None:
            parsed[cur].append(line)
    return {k: '\n'.join(v) for k, v in parsed.items() if v}


def _speakers(seg: dict[str, Any]) -> list[str]:
    found = [seg['speaker']] if seg.get('speaker') else []
    return found + [s for s in (seg.get('speakers') or []) if s and s not in found]


def _label_in_text(label: str, text: str) -> bool:
    if _CJK_RE.search(label):
        return bool(re.search(rf'(?<![A-Za-z0-9\uac00-\ud7a3]){re.escape(label)}', text))
    return bool(re.search(rf'\b{re.escape(label)}\b', text, re.I))


def _match_line(head: str, pending: list[tuple[dict[str, Any], str]], labels: dict[str, str]):
    """Pick the dialogue id a quoted line voices: by speaker label in the line head, else in order.

    A quote is dialogue only when it is introduced by a colon, a speech verb, or names a pending
    speaker; otherwise (e.g. 'A sign reads "OPEN".') it is ordinary action text.
    """
    for n, (seg, _) in enumerate(pending):
        for spk in _speakers(seg):
            lab = labels.get(spk)
            if spk != 'NAR' and lab and _label_in_text(lab, head):
                return pending.pop(n)[0]
    stripped = head.rstrip()
    if (stripped.endswith(':') or _SPEECH_INTRO_RE.search(stripped)) and pending:
        return pending.pop(0)[0]
    return None


def prepare(blocks: dict[str, str], side: dict[str, Any], refplan: dict[str, Any] | None,
            dialect: str, *, mute_dialogue: bool = False) -> dict[str, Any]:
    """Parse shots into ordered entries and compute the cast/voice/narration rewrites."""
    shots = side.get('shots') or []
    labels: dict[str, str] = side.get('labels') or {}
    bodies = _shot_bodies(blocks.get('B5', ''), len(shots))
    slots = _audio_slots(side, refplan)
    audio_path = side.get('audio_path')
    entries: list[dict[str, Any]] = []
    present: set[str] = set()
    stats = {'unvoiced_lines': 0, 'voice_bound': 0}
    for i, shot in enumerate(shots, 1):
        body = bodies.get(str(i), '')
        t0, t1 = shot.get('t', [0, 0])
        items: list[tuple[str, str]] = []  # (kind, text) in author order
        pending = [(seg, line) for seg in shot.get('segments', []) for line in (seg.get('dialogue') or [])]
        for seg in shot.get('segments', []):
            present.update(s for s in _speakers(seg) if s != 'NAR')
            present.update(_base(c) for c in (seg.get('characters') or []))
        for raw in body.splitlines():
            line = raw.strip()
            if not line or _META_SKIP.match(line):
                continue
            quote = _QUOTE.search(line)
            seg = _match_line(line[:quote.start()], pending, labels) if quote else None
            if seg is not None:
                speaker = (_speakers(seg) or [None])[0]
                unvoiced = mute_dialogue or shot.get('cut_audio_path') in UNVOICED_PATHS or audio_path == 'separate'
                if unvoiced:
                    stats['unvoiced_lines'] += 1
                    if seg.get('onscreen') is False or speaker not in labels or speaker == 'NAR':
                        items.append(('speech', SILENT_OFFSCREEN))
                    else:
                        items.append(('speech', f'{labels[speaker]} mouths the words silently; no audible voice.'))
                    continue
                if speaker in slots:
                    line = _bind_voice(line, _slot_token(dialect, slots[speaker], '', 'audio'))
                    stats['voice_bound'] += 1
                items.append(('speech', line))
            elif _PROPS.match(line):
                items.append(('props', _PROPS.sub('', line)))
            elif _EMOTION.match(line):
                items.append(('emotion', 'Emotion: ' + _EMOTION.sub('', line)))
            elif _SOUND.match(line):
                items.append(('sound', _SOUND.sub('', line)))
            elif _RHYTHM.match(line):
                items.append(('rhythm', _RHYTHM.sub('', line)))
            elif _AXIS.match(line):
                items.append(('axis', _AXIS.sub('', line)))
            elif _LIGHT.match(line):
                items.append(('light', _LIGHT.sub('', line)))
            else:
                items.append(('action', _ACTION.sub('', line)))
        for key in ('characters', 'characters_visible'):
            present.update(_base(c) for c in (shot.get(key) or []))
        weight = max([s.get('intensity') or 0 for s in shot.get('segments', [])] or [0])
        entries.append({'t0': t0, 't1': t1, 'items': items, 'weight': weight,
                        'speech': [x for k, x in items if k == 'speech']})

    text_of_take = ' '.join(x for e in entries for _, x in e['items']) + ' ' + blocks.get('B8', '')
    for cid, label in labels.items():
        if cid != 'NAR' and label and _label_in_text(label, text_of_take):
            present.add(cid)
    b3_clean = strip_bible_meta(blocks.get('B3', ''))
    if present:
        b3, dropped = prune_cast(b3_clean, labels, present)
    else:  # nothing tells us who is in the take: keep the whole cast
        b3, dropped = b3_clean, []
    return {'entries': entries, 'b3': b3, 'cast_dropped': dropped, **stats}


def prune_cast(b3: str, labels: dict[str, str], present: set[str]) -> tuple[str, list[str]]:
    """Keep only "<Label>: ..." character sentences for people present in the take."""
    b3 = strip_bible_meta(b3)
    names = {cid: lab for cid, lab in labels.items() if cid != 'NAR' and lab}
    pattern = '|'.join(re.escape(lab) for lab in sorted(names.values(), key=len, reverse=True))
    if not pattern:
        return b3, []
    starts = [m for m in re.finditer(rf'(?:(?<=^)|(?<=\n)|(?<=[.!?]\s))({pattern})\s*:', b3, re.I)]
    if not starts:
        return b3, []
    pieces = [b3[:starts[0].start()]]
    dropped: list[str] = []
    for n, m in enumerate(starts):
        end = starts[n + 1].start() if n + 1 < len(starts) else len(b3)
        chunk = b3[m.start():end]
        tail = ''
        if n + 1 == len(starts):  # the last character sentence may be followed by general notes
            ko_cut = _SHARED_KO_FOOTER.search(chunk)
            en_cut = re.search(r'\.\s+(?=[A-Z])', chunk)
            if ko_cut:
                cut_pos = ko_cut.end()
                chunk, tail = chunk[:cut_pos], chunk[cut_pos:]
            elif en_cut:
                chunk, tail = chunk[:en_cut.end()], chunk[en_cut.end():]
        cid = next((c for c, lab in names.items() if lab.lower() == m.group(1).lower()), None)
        if cid is None or cid in present:
            pieces.append(chunk)
        else:
            dropped.append(cid)
            # "She has red hair." right after a dropped character still describes that character
            tail_sents = _sentences(tail)
            while tail_sents and re.match(r"^(?:She|He|They|Her|His|Their)\b", tail_sents[0]):
                tail_sents.pop(0)
            outfit = re.compile(rf'^{re.escape(m.group(1))}\s+outfit:', re.I)
            tail_sents = [s for s in tail_sents if not outfit.match(s)]
            tail = (' ' + ' '.join(tail_sents)) if tail_sents else ''
        pieces.append(tail)
    return re.sub(r'\s{2,}', ' ', ''.join(pieces)).strip(), dropped


def _first_sentence(text: str) -> str:
    m = re.search(r'^(.+?[.!?])(?:\s|$)', text)
    return m.group(1) if m else text


def render_timeline(entries: list[dict[str, Any]], level: int, max_beats: int = 8,
                    fit_chars: int | None = None) -> list[str]:
    """Timeline lines at a compression level (see STEPS). ``fit_chars`` caps the whole timeline."""
    def body(e: dict[str, Any], room: int | None = None) -> str:
        voiced = bool(e['speech'])
        speech_len = sum(len(trim_delivery(x) if has(level, 'trim_delivery') else x) + 1 for x in e['speech'])
        out: list[str] = []
        first_prose = True
        for kind, text in e['items']:
            if kind == 'speech':
                out.append(trim_delivery(text) if has(level, 'trim_delivery') else text)
                continue
            if kind == 'props' and has(level, 'drop_props'):
                continue
            if kind in ('axis', 'light'):
                if has(level, 'trim_scene') or has(level, 'first_sentence') or room is not None:
                    continue
                if text:
                    out.append(text)
                continue
            if kind == 'emotion':
                if has(level, 'drop_face') or (has(level, 'drop_idle_emotion') and not voiced):
                    continue
                if has(level, 'face_only_emotion'):
                    text = re.sub(r'^Emotion:\s*[^;]*;\s*face:\s*', 'Face: ', text, flags=re.I)
            if kind == 'props':
                text = f'Props: {text}'
            elif kind == 'sound':
                text = f'Sound: {text}'
                out.append(text)
                continue
            elif kind == 'rhythm':
                text = f'Rhythm: {text}'
                out.append(text)
                continue
            short = has(level, 'first_sentence') and (not voiced or has(level, 'fit_sections'))
            if short or room is not None:
                if kind != 'action' or not first_prose:
                    continue  # compressed shots keep only their first action sentence
                text = _first_sentence(text)
                if room is not None:
                    text = _cut_clauses(text, max(0, room - speech_len - 1), allow_empty=voiced, sep=r';')
            if kind == 'action':
                first_prose = False
            if text:
                out.append(text)
        return ' '.join(out).strip()

    beats_cap = max(3, max_beats // 2) if has(level, 'fewer_beats') else max_beats
    if not has(level, 'merge_beats') or len(entries) <= beats_cap:
        groups = [[e] for e in entries]
        kind = 'Shot'
    else:
        size = -(-len(entries) // beats_cap)
        groups = [entries[k:k + size] for k in range(0, len(entries), size)]
        kind = 'Beat'
    keeps: list[list[dict[str, Any]]] = []
    roles: dict[int, int] = {}  # id(entry) -> prose priority (lower = kept first)
    for n, group in enumerate(groups, 1):
        keep = group
        if kind == 'Beat' and has(level, 'digest_beats'):
            # digest: voiced shots stay; of the silent shots keep the strongest one (highest
            # intensity, later on ties) and, in the final beat, the closing shot (the payoff).
            # The beat's opening shot always stays: it carries the staging (who is where).
            idle = [e for e in group if not e['speech']]
            chosen = [max(reversed(idle), key=lambda e: e.get('weight', 0))] if idle else []
            if n == len(groups) and idle and idle[-1] not in chosen:
                chosen.append(idle[-1])
            keep = [e for e in group if e is group[0] or e['speech'] or any(e is c for c in chosen)]
            for c in chosen:
                roles.setdefault(id(c), 1 if c is not group[-1] or n != len(groups) else 2)
        if n == 1 or group[0]['speech']:
            roles[id(group[0])] = 0  # staging: the take's first shot and voiced beat openers
        keeps.append(keep)

    picked: dict[int, str] | None = None
    picked_sound: dict[int, str] = {}
    if fit_chars is not None:
        # Final fit: dialogue and beat headers are fixed; the remaining room goes to one action
        # sentence per shot in priority order - beat openers (staging), strongest silent shot,
        # closing shot, then the other voiced shots - whole sentence if it fits, else its first
        # semicolon clause, else nothing. Short native Sound: clauses are preserved when room allows.
        def speech_of(e):
            return [trim_delivery(x) if has(level, 'trim_delivery') else x for x in e['speech']]
        fixed = sum(22 + sum(len(x) + 1 for e in keep for x in speech_of(e)) for keep in keeps)
        room = fit_chars - fixed
        picked = {}

        def options(e):
            first = next((x for k, x in e['items'] if k == 'action'), '')
            sent = _first_sentence(first) if first else ''
            clause = _cut_clauses(sent, 0, sep=r';') if sent else ''
            return sent, clause

        def sound_option(e):
            raw = next((x for k, x in e['items'] if k == 'sound'), '')
            if not raw:
                return ''
            sc = _cut_clauses(_first_sentence(raw), 0, sep=r';').strip().rstrip('.')
            return f'Sound: {sc}.' if sc else ''

        def take(e, text):
            nonlocal room
            old = picked.get(id(e))
            extra = len(text) + (0 if old else 1) - (len(old) if old else 0)
            if text and extra <= room:
                picked[id(e)] = text
                room -= extra
                return True
            return False

        ranked = [sorted(keep, key=lambda e: roles.get(id(e), 3)) for keep in keeps]
        # pass 1: every beat gets its best-ranked sentence in its shortest form, cheapest beats first,
        # so that as many beats as possible keep some staging when the room is small
        firsts = []
        for beat in ranked:
            for e in beat:
                if options(e)[1]:
                    firsts.append((len(options(e)[1]), e))
                    break
        for _, e in sorted(firsts, key=lambda pair: pair[0]):
            take(e, options(e)[1])
        # pass 1.5: preserve one concise native Sound:, Rhythm:, Emotion:, Props: clause per shot when budget room allows
        picked_rhythm: dict[int, str] = {}
        picked_emotion: dict[int, str] = {}
        picked_props: dict[int, str] = {}
        for e in sorted((e for beat in ranked for e in beat), key=lambda e: roles.get(id(e), 3)):
            s_txt = sound_option(e)
            if s_txt and len(s_txt) + 1 <= room:
                picked_sound[id(e)] = s_txt
                room -= len(s_txt) + 1
            r_raw = next((x for k, x in e['items'] if k == 'rhythm'), '')
            if r_raw:
                r_txt = f"Rhythm: {_first_sentence(r_raw).strip().rstrip('.')}."
                if len(r_txt) + 1 <= room:
                    picked_rhythm[id(e)] = r_txt
                    room -= len(r_txt) + 1
            em_raw = next((x for k, x in e['items'] if k == 'emotion'), '')
            if em_raw:
                em_txt = _first_sentence(em_raw).strip().rstrip('.') + '.'
                if len(em_txt) + 1 <= room:
                    picked_emotion[id(e)] = em_txt
                    room -= len(em_txt) + 1
            pr_raw = next((x for k, x in e['items'] if k == 'props'), '')
            if pr_raw:
                pr_txt = _first_sentence(pr_raw).strip().rstrip('.') + '.'
                if len(pr_txt) + 1 <= room:
                    picked_props[id(e)] = pr_txt
                    room -= len(pr_txt) + 1
        # pass 2: in priority order, upgrade to whole sentences and add the rest
        for e in sorted((e for beat in ranked for e in beat), key=lambda e: roles.get(id(e), 3)):
            sent, clause = options(e)
            take(e, sent) or (id(e) not in picked and take(e, clause))

    def body_fit(e: dict[str, Any]) -> str:
        out, done, sound_done, rhy_done, em_done, pr_done = [], False, False, False, False, False
        for k, x in e['items']:
            if k == 'speech':
                out.append(trim_delivery(x) if has(level, 'trim_delivery') else x)
            elif k == 'action' and not done:
                done = True
                if id(e) in picked:
                    out.append(picked[id(e)])
            elif k == 'sound' and not sound_done:
                sound_done = True
                if id(e) in picked_sound:
                    out.append(picked_sound[id(e)])
            elif k == 'rhythm' and not rhy_done:
                rhy_done = True
                if id(e) in picked_rhythm:
                    out.append(picked_rhythm[id(e)])
            elif k == 'emotion' and not em_done:
                em_done = True
                if id(e) in picked_emotion:
                    out.append(picked_emotion[id(e)])
            elif k == 'props' and not pr_done:
                pr_done = True
                if id(e) in picked_props:
                    out.append(picked_props[id(e)])
        return ' '.join(out).strip()

    spans: list[list[Any]] = []
    for group, keep in zip(groups, keeps):
        render = body_fit if picked is not None else body
        text = ' '.join(b for b in (render(e) for e in keep) if b)
        if not text and spans:       # a beat with nothing to say is folded into the previous one
            spans[-1][1] = group[-1]['t1']
            continue
        spans.append([group[0]['t0'], group[-1]['t1'], text])
    return [f'{kind} {n} ({t0:g}-{t1:g}s): {text}'.rstrip(': ') for n, (t0, t1, text) in enumerate(spans, 1)]
