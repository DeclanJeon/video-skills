#!/usr/bin/env python3
"""MPR music brief -> gemflow prompt, and its lint (DES-38).

The prompt in an MPR is *compiled* from the brief's fields. Hand-edited prompts are rejected (M10),
so a brief and the text sent to gemflow cannot drift apart. gemflow has no length parameter, so the
brief must carry an edit plan; the post editor trims, loops and fades to the picture-lock length.

Exit codes follow prompt_lint: 0 pass, 1 blocked, 2 input error, 3 unverified.
"""
import argparse
import json
import re
from pathlib import Path

ROLES = ('under_dialogue', 'theme', 'stinger', 'loop', 'title')
SHORT_ROLES = ('stinger', 'title', 'loop')
CLIP_SECONDS = 30  # nominal; one observed clip request returned 31.2s
ENDINGS = ('clean_tail', 'sustained', 'abrupt_ok')
EDIT_STRATEGIES = ('trim_and_fade', 'loop', 'loop_and_fade', 'as_is')
ALLOWED_VIA = (None, 'gemini_web')  # paid or unknown routes are chosen only after the user approves them
MAX_INSTRUMENTS = 3
MUS_PIN = re.compile(r'MUS-[0-9]{2}@v[1-9][0-9]*')
IMITATION = re.compile(
    r'\bin the style of\b|\bsounds? like\b|\breminiscent of\b|\binspired by\b|\bsimilar to\b|\bin the vein of\b'
    r'|\bremix of\b|\bcover of\b|\bfeat\.|\bà la\b|\bala\b', re.I)
ROLE_PHRASE = {
    'under_dialogue': 'Background underscore for a spoken scene',
    'theme': 'Recurring theme',
    'stinger': 'Short musical stinger',
    'loop': 'Seamless background loop',
    'title': 'Title music',
}
LEVEL_WORD = ('silent', 'very sparse', 'sparse', 'moderate', 'full', 'dense')
ENDING_TEXT = {
    'clean_tail': 'End with a clean sustained tail, not an abrupt cut.',
    'sustained': 'Hold a sustained final chord.',
    'abrupt_ok': 'A short decisive ending is fine.',
}


def _tempo(value) -> str:
    return f'{value[0]}-{value[1]}' if isinstance(value, list) else str(value)


def _density(curve: list) -> str:
    if not curve:
        return ''
    points = sorted(curve, key=lambda p: p['t'])
    clamp = lambda level: min(max(level, 0), len(LEVEL_WORD) - 1)  # invalid levels are reported by lint (M13), never crash
    first, peak, last = clamp(points[0]['level']), clamp(max(p['level'] for p in points)), clamp(points[-1]['level'])
    if first == peak == last:
        return f'Texture stays {LEVEL_WORD[first]} throughout.'
    return f'Texture starts {LEVEL_WORD[first]}, reaches {LEVEL_WORD[peak]}, and settles {LEVEL_WORD[last]}.'


def render_gemflow_prompt(mpr: dict) -> str:
    """Deterministic English prompt: role and function, style, tempo, dynamics, texture, speech, ending, avoid."""
    spec = mpr['spec']
    parts = [f'{ROLE_PHRASE[mpr["role"]]}: {spec["function"]}.']
    instruments = ' and '.join(spec['instruments']) if len(spec['instruments']) < 3 else \
        ', '.join(spec['instruments'][:-1]) + f' and {spec["instruments"][-1]}'
    parts.append(f'Style: {spec["genre"]} featuring {instruments}.')
    tempo = f'Tempo: about {_tempo(spec["tempo_bpm"])} BPM'
    parts.append(tempo + (f', {spec["key_mode_hint"]} feel.' if spec.get('key_mode_hint') else '.'))
    parts.append(f'Dynamics: {spec["dynamics"]}.')
    if density := _density(spec.get('density_curve') or []):
        parts.append(density)
    if mpr['role'] == 'under_dialogue':
        parts.append('Keep the mid range open for speech: no sharp high frequencies, minimal melody, gradual entrance; '
                     'do not overpower the dialogue.')
    parts.append(ENDING_TEXT[spec['ending']])
    parts.append('Instrumental only: no vocals, no singing, no humming.')  # a bare 'no vocals' leaves room for wordless voices
    if mpr.get('exclusions'):
        parts.append(f'Avoid: {", ".join(mpr["exclusions"])}.')
    if mpr.get('mood_refs'):
        parts.append(f'Mood: {", ".join(mpr["mood_refs"])}.')
    if (mpr.get('extra_direction') or '').strip():
        parts.append(mpr['extra_direction'].strip())
    return ' '.join(parts)


def _norm(text: str) -> str:
    return ' '.join(re.sub(r'[^\w\s]', ' ', text.lower()).split())


def lint_mpr(mpr: dict, *, vpr_texts: tuple[str, ...] = (), post: bool = False) -> list[dict]:
    findings: list[dict] = []

    def add(code: str, message: str, severity: str = 'error') -> None:
        findings.append(dict(code=code, message=message, severity=severity))

    gemflow = (mpr.get('providers') or {}).get('gemflow')
    if mpr.get('none_reason'):
        if gemflow:
            add('M0', 'none_reason and a provider prompt are both set; music is either needed or not')
        return findings
    if not MUS_PIN.fullmatch(str(mpr.get('mus_id', ''))):
        add('M0', 'mus_id must be a versioned MUS pin such as MUS-01@v1')
    if mpr.get('role') not in ROLES:
        add('M0', f'role must be one of {ROLES}')
    spec = mpr.get('spec')
    needed = ('function', 'genre', 'instruments', 'tempo_bpm', 'dynamics', 'ending')
    if not isinstance(spec, dict) or any(not spec.get(k) for k in needed):
        add('M0', f'spec needs {needed}')
        return findings
    if not isinstance(spec['instruments'], list) or not 1 <= len(spec['instruments']) <= MAX_INSTRUMENTS:
        add('M0', f'instruments needs 1-{MAX_INSTRUMENTS} entries')
    if spec['ending'] not in ENDINGS:
        add('M0', f'ending must be one of {ENDINGS}')
    tempo = spec['tempo_bpm']
    values = tempo if isinstance(tempo, list) else [tempo]
    if len(values) not in (1, 2) or any(isinstance(v, bool) or not isinstance(v, int) or not 30 <= v <= 240 for v in values) \
            or values != sorted(values):
        add('M0', 'tempo_bpm must be an integer or an ordered [low, high] pair within 30-240')
    if not isinstance(gemflow, dict) or not isinstance(gemflow.get('prompt'), str):
        add('M0', 'providers.gemflow.prompt is required')
        return findings
    if any(f['code'] == 'M0' for f in findings):
        return findings

    if mpr.get('vocal') != 'none':
        add('M1', 'vocal music is not supported yet: gemflow lyric length limits are unverified; use vocal: "none"')
    for label, text in (('function', spec['function']), ('genre', spec['genre']), ('dynamics', spec['dynamics']),
                        ('extra_direction', mpr.get('extra_direction') or ''), ('mood_refs', ' '.join(mpr.get('mood_refs') or [])),
                        ('instruments', ' '.join(spec['instruments']))):
        if IMITATION.search(text):
            add('M2', f'{label}: name sound, feeling and function instead of another work or artist')
    plan = mpr.get('edit_plan') or {}
    if plan.get('strategy') not in EDIT_STRATEGIES:
        add('M4', f'edit_plan.strategy must be one of {EDIT_STRATEGIES}: gemflow cannot set the length')
    if mpr.get('role') == 'loop' and not (plan.get('loop_region_required') is True and 'loop' in str(plan.get('strategy'))):
        add('M4', 'a loop needs a loop strategy and loop_region_required=true in the edit plan')
    curve = spec.get('density_curve') or []
    if mpr.get('role') == 'under_dialogue':
        if not mpr.get('dialogue_overlap'):
            add('M5', 'under_dialogue needs dialogue_overlap (where speech sits and how the music ducks)')
        if not curve:
            add('M5', 'under_dialogue needs a density_curve')
    times = [p.get('t') for p in curve if isinstance(p, dict)]
    if any(not isinstance(p, dict) or isinstance(p.get('level'), bool) or p.get('level') not in range(6) for p in curve) \
            or times != sorted(times):
        add('M13', 'density_curve needs ordered times and integer levels 0-5')
    if gemflow.get('clip'):
        # clip = a ~30 second variant (web route appends a 30-second request; API route uses Lyria 3 Clip). It is not
        # a few-second stinger and it cannot cover a longer cue.
        if mpr.get('role') not in SHORT_ROLES:
            add('M6', f'the 30-second variant (clip) is only for {SHORT_ROLES}')
        target = (mpr.get('target_duration_s') or {}).get('value')
        if post and isinstance(target, (int, float)) and not isinstance(target, bool) and target > CLIP_SECONDS:
            add('M6', f'clip yields about {CLIP_SECONDS}s but the cue needs {target}s; drop clip or plan a loop')
    if gemflow.get('via') not in ALLOWED_VIA:
        add('M7', f'via must be null or gemini_web; paid routes are chosen only after the user approves them')
    try:
        compiled = render_gemflow_prompt(mpr)
    except (KeyError, TypeError, IndexError) as error:
        compiled = None
        add('M0', f'the brief cannot be compiled: {error!r}')
    if compiled is not None and gemflow['prompt'] != compiled:
        add('M10', 'providers.gemflow.prompt differs from the compiled prompt; run `music_prompt.py fill`')
    elif compiled is not None:
        sentences = [_norm(s) for s in re.split(r'(?<=[.!?])\s+', gemflow['prompt']) if len(s.split()) >= 5]
        for text in vpr_texts:
            body = _norm(text)
            if any(s in body for s in sentences):
                add('M8', 'music brief text appears in a video/image prompt; music is post_only')
                break
    duration = (mpr.get('target_duration_s') or {}).get('value')
    if post:
        if isinstance(duration, bool) or not isinstance(duration, (int, float)) or duration <= 0:
            add('M11', 'post must set target_duration_s.value from the picture lock')
    elif duration is not None:
        add('M11', 'target_duration_s.value is decided by post from the picture lock; leave it null in preproduction')
    basis = mpr.get('rights_basis')
    if not basis:
        add('M9', 'rights_basis is missing', 'warning')
    elif str(basis).upper().startswith('UNVERIFIED'):
        add('M9', 'commercial terms of the gemflow output are unverified; the CueSheet must settle this', 'warning')
    return findings


def _load(path: Path) -> dict:
    data = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data, dict):
        raise ValueError(f'{path.name} is not a JSON object')
    return data


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='cmd', required=True)
    for name in ('render', 'fill', 'lint'):
        sub.add_parser(name).add_argument('--map', dest='sidecar', type=Path, required=True)
    sub.choices['lint'].add_argument('--vpr', type=Path, action='append', default=[])
    sub.choices['lint'].add_argument('--post', action='store_true')
    sub.choices['lint'].add_argument('--json', action='store_true')
    args = parser.parse_args(argv)
    try:
        data = _load(args.sidecar)
        if args.cmd == 'render':
            print(render_gemflow_prompt(data))
            return 0
        if args.cmd == 'fill':
            data.setdefault('providers', {}).setdefault('gemflow', {})['prompt'] = render_gemflow_prompt(data)
            args.sidecar.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
            return 0
        findings = lint_mpr(data, vpr_texts=tuple(p.read_text(encoding='utf-8') for p in args.vpr), post=args.post)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))
    print(json.dumps(findings, ensure_ascii=False, indent=2) if args.json else '\n'.join(
        f'{f["severity"]} {f["code"]}: {f["message"]}' for f in findings) or 'music brief OK')
    if any(f['severity'] == 'error' for f in findings):
        return 1
    return 3 if any(f['severity'] == 'unverified' for f in findings) else 0


if __name__ == '__main__':
    raise SystemExit(main())
