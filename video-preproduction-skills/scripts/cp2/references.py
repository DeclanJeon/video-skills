"""Reference role contract: what each attached asset is for, and what must not be copied.

A reference without an exclusion is an unbounded copy instruction. The prompt sidecar
therefore declares, per reference, ``imports`` (what to take) and ``excludes`` (what must
not be taken), and the rendered prompt must carry the matching sentence pair. Plain string
entries are the legacy form and are reported as unverified rather than silently passing.
"""
from typing import Any

from cp2.prompt_parse import INTERNAL_ID

ROLES = (
    'identity_ref',
    'start_continuity',
    'camera_motion',
    'location_ref',
    'motion_ref',
    'prop_state',
    'style_ref',
    # DES-37 reference plan: materials that previously had no role of their own
    'costume_ref',
    'set_ref',
    'env_ref',
    'audio_ambience_ref',
    'audio_ref',
    'music_rhythm_ref',
    # DES-49: a storyboard panel is a framing/blocking guide, never an identity or costume source
    'storyboard_ref',
    # Universal keyframe / FLF conditioning roles
    'first_frame',
    'last_frame',
    'keyframe_ref',
)
ATTRIBUTES = (
    'identity',
    'face',
    'costume',
    'material',
    'pose',
    'gaze',
    'action',
    'camera_motion',
    'lighting',
    'background',
    'color',
    'prop_state',
    'composition',
    'audio_voice',
    'rhythm',
    'tempo',
    'emotion',
    'bgm',
    'text',
)
ATTACHMENTS = (
    'panel',
    'prev_tail',
    'prev_tail_video',
    'prev_ref',
    'character_sheet',
    'location_sheet',
    'motion_ref',
    'end_panel',
    'shared_next_panel',
)
AUDIO_POLICIES = ('keep', 'strip')
MIN_TAIL_WINDOW_S = 3.0
STATEMENT_BLOCK = 'B2'


def declared_refs(side: dict) -> list[dict]:
    """Structured reference declarations only; legacy strings are not declarations."""
    refs = side.get('references')
    if not isinstance(refs, list):
        return []
    return [ref for ref in refs if isinstance(ref, dict)]


def legacy_refs(side: dict) -> list[str]:
    refs = side.get('references')
    if not isinstance(refs, list):
        return []
    return [ref for ref in refs if isinstance(ref, str)]


def _labels(values: Any) -> str:
    if not isinstance(values, list):
        return str(values)
    return ', '.join(str(value) for value in values if str(value).strip())


def render_reference_statements(refs: list, lang: str = 'ko') -> list[str]:
    """Sentence pair per declared reference: the only-for clause and the do-not-copy clause.

    Output is the canonical text the lint expects in the prompt body; authors paste it
    instead of paraphrasing, so a prompt cannot quietly soften an exclusion.
    """
    statements = []
    for ref in refs:
        if not isinstance(ref, dict):
            continue
        # `label` is what the prompt calls the reference: the artifact ID (`ref`) must never appear in the prompt (L8).
        name = str(ref.get('label') or ref.get('ref', '')).strip()
        use_for = _labels(ref.get('imports'))
        banned = _labels(ref.get('excludes'))
        if not name:
            continue
        if lang == 'en':
            parts = [f'Use {name} only for {use_for}. Do not copy its {banned}.']
            window = ref.get('window')
            if ref.get('attach') == 'prev_tail_video' and isinstance(window, dict):
                seconds = window.get('from_tail_s')
                parts.append(f'Continue from the last {seconds}s of the previous clip, '
                             f'do not repeat the same action, and do not use its audio.')
        else:
            parts = [f'{name}은 {use_for}에만 쓰고 {banned}는 복사하지 않는다.']
            window = ref.get('window')
            if ref.get('attach') == 'prev_tail_video' and isinstance(window, dict):
                seconds = window.get('from_tail_s')
                parts.append(f'직전 컷의 마지막 {seconds}초를 이어받되 같은 동작을 반복하지 않는다. '
                             f'원본 오디오는 쓰지 않는다.')
        statements.append(' '.join(parts))
    return statements


def _vocabulary_defects(ref: dict) -> list[str]:
    defects = []
    if ref.get('role') not in ROLES:
        defects.append(f"role {ref.get('role')!r} is not in {ROLES}")
    for field in ('imports', 'excludes'):
        values = ref.get(field)
        if not isinstance(values, list):
            defects.append(f'{field} must be a list')
            continue
        unknown = [value for value in values if value not in ATTRIBUTES]
        if unknown:
            defects.append(f'{field} values outside the controlled vocabulary: {unknown}')
    attach = ref.get('attach')
    if attach is not None and attach not in ATTACHMENTS:
        defects.append(f'attach {attach!r} is not in {ATTACHMENTS}')
    audio = ref.get('audio')
    if audio is not None and audio not in AUDIO_POLICIES:
        defects.append(f'audio {audio!r} is not in {AUDIO_POLICIES}')
    return defects


def _window_defects(ref: dict) -> list[str]:
    seconds = ref.get('window', {}).get('from_tail_s') if isinstance(ref.get('window'), dict) else None
    if not isinstance(seconds, (int, float)) or isinstance(seconds, bool):
        return ['prev_tail_video requires window.from_tail_s']
    if seconds < MIN_TAIL_WINDOW_S:
        return [f'window.from_tail_s {seconds} is shorter than {MIN_TAIL_WINDOW_S}s']
    return []


def lint_references(side: dict, blocks: dict) -> list[dict]:
    """L25–L28 findings for one prompt sidecar."""
    findings = []

    def add(code: str, message: str, severity: str = 'error') -> None:
        findings.append(dict(code=code, message=message, severity=severity))

    for name in legacy_refs(side):
        add('L25', f'{name}: reference has no role/imports/excludes declaration', 'unverified')

    body = ' '.join(blocks.get(STATEMENT_BLOCK, '').split())
    for ref in declared_refs(side):
        name = str(ref.get('ref', '')).strip()
        imports = ref.get('imports')
        excludes = ref.get('excludes')
        if not name:
            add('L25', 'reference entry has no ref id')
            continue
        if not isinstance(imports, list) or not imports:
            add('L25', f'{name}: imports must name what to take from this reference')
        if not isinstance(excludes, list) or not excludes:
            add('L25', f'{name}: excludes must name what this reference must not copy')
        if isinstance(imports, list) and isinstance(excludes, list) and set(imports) & set(excludes):
            overlap = sorted(set(imports) & set(excludes))
            add('L25', f'{name}: imports/excludes overlap ({", ".join(overlap)})')
        for statement in render_reference_statements([ref], _lang(side)):
            if ' '.join(statement.split()) not in body:
                add('L25', f'{name}: prompt {STATEMENT_BLOCK} is missing the statement "{statement}"')
        for defect in _vocabulary_defects(ref):
            add('L28', f'{name}: {defect}')
        if ref.get('attach') == 'prev_tail_video':
            for defect in _window_defects(ref):
                add('L27', f'{name}: {defect}')

    labels_seen: dict[str, str] = {}
    for ref in declared_refs(side):
        if 'label' not in ref:
            continue
        name = str(ref.get('ref', '')).strip() or '?'
        label = ref.get('label')
        if not isinstance(label, str) or not label.strip():
            add('L25', f'{name}: label must be a nonempty human-readable name')
        elif INTERNAL_ID.search(label):
            add('L25', f'{name}: label {label!r} looks like an internal ID; use words the provider can read')
        elif label.strip().lower() in labels_seen:
            add('L25', f'{name}: label {label!r} must be unique (also used by {labels_seen[label.strip().lower()]})')
        else:
            labels_seen[label.strip().lower()] = name

    voices = side.get('voice_references')
    if isinstance(voices, dict):
        for speaker, binding in voices.items():
            ref_id = binding.get('ref') if isinstance(binding, dict) else None
            for ref in declared_refs(side):
                if ref.get('ref') == ref_id and ref.get('audio') == 'strip':
                    add('L26', f'{speaker}: {ref_id} is attached with audio stripped and '
                               f'cannot serve as a voice source')

    if side.get('mode') == 'video_extend' and side.get('loop_ban') is not True:
        add('L27', 'mode=video_extend requires loop_ban=true')
    return findings


def _lang(side: dict) -> str:
    lang = side.get('prompt_language') or side.get('dialogue_language') or 'ko'
    return 'en' if str(lang).lower().startswith('en') else 'ko'
