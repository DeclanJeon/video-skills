"""Reference planner (DES-49): decide what a generation (take) receives from the preproduction material.

Inputs are the board rows of one GEN, a catalog of the project's uploadable assets, and the verified
reference caps of the chosen model/mode. The output is a reference plan (DES-37) that

  * gives every visible character, location and native speaker its reference first (locked materials
    are never downgraded; if they do not fit the cap the GEN must be split),
  * spends the remaining image slots on the storyboard panels that carry the most framing information,
    keeping a reserve and the share of the prompt that slot lines may take,
  * records a decision for every panel of the take (`panel_plan`), so a dropped panel is a stated choice,
  * lists the exact upload order (`uploads`), so submission can never reorder slots.

Pure functions only; the CLI (scripts/refplan_build.py) does the file work.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

PLANNER_VERSION = 1
PANEL_IMPORTS = ['composition', 'pose', 'camera_motion']
PANEL_EXCLUDES = ['identity', 'face', 'costume', 'color', 'text']
SLOT_LINE_CHARS = 85           # one compact "Image N (...): composition only." slot line (the compiler compacts when tight)
DEFAULT_RESERVE = 1            # image slots left free for a retry or a late fix
SHOT_RANK = {'ECU': 5, 'CU': 4, 'MCU': 3, 'MS': 2, 'MWS': 2, 'WS': 1, 'EWS': 0, 'OTS': 3, 'INSERT': 4}
PHASE_BONUS = {
    'impact_ecu': 2.5,
    'launch': 1.8,
    'finisher': 1.8,
    'recoil': 1.2,
    'anticipation': 1.2,
    'lock_on': 1.0,
    'spatial_move': 0.6,
    'approach': 0.6,
}


class PlanError(ValueError):
    """The GEN cannot be planned inside the model caps (split the take or change the model/mode)."""


def base(ref: Any) -> str:
    return str(ref or '').strip().split('@', 1)[0].split('#', 1)[0].split('(', 1)[0].strip()


def parts(value: Any) -> list[str]:
    out = []
    for item in str(value or '').split(';'):
        item = item.strip()
        if item and not re.match(r'^(none|n/a)\b', item, re.I) and item != 'TBD':
            out.append(item)
    return out


def window(row: dict) -> tuple[float, float]:
    return float(row['t_start']), float(row['t_end'])


def panel_ids(row: dict) -> list[str]:
    cut = row['cut']
    ids = []
    for index, part in enumerate(parts(row.get('panels'))):
        ids.append(f'{cut}-{part}' if part.startswith('P') and index else part)
    return ids


def _fmt(seconds: float) -> str:
    return f'{seconds:.1f}'.rstrip('0').rstrip('.') if seconds % 1 else str(int(seconds))


def panel_scores(rows: list[dict], *, frame_phases: dict[str, str] | None = None) -> dict[str, dict[str, Any]]:
    """How much framing information each panel carries for the take (higher = keep first)."""
    total = sum(window(r)[1] - window(r)[0] for r in rows) or 1.0
    seen: set[str] = set()
    scores: dict[str, dict[str, Any]] = {}
    previous_size = None
    last = len(rows) - 1
    frame_phases = frame_phases or {}
    for index, row in enumerate(rows):
        start, end = window(row)
        size = str(row.get('shot_size') or '').upper().split('/')[0].strip()
        chars = {base(c) for c in parts(row.get('characters_visible'))}
        reasons, score = [], 0.0
        share = (end - start) / total
        score += 4.0 * share
        if share >= 0.12:
            reasons.append('long cut')
        if index == 0:
            score += 3.0
            reasons.append('opening frame')
        if index == last:
            score += 2.0
            reasons.append('closing frame')
        if previous_size is not None and size != previous_size and size in SHOT_RANK and previous_size in SHOT_RANK:
            jump = abs(SHOT_RANK[size] - SHOT_RANK[previous_size])
            score += 0.6 * jump
            if jump >= 2:
                reasons.append('shot size change')
        new = chars - seen
        if new and index:
            score += 1.2
            reasons.append('new character in frame')
        motion = str(row.get('camera_motion') or '').lower()
        if motion and not re.search(r'\bstatic\b', motion):
            score += 0.8
            reasons.append('camera move')
        if len(chars) >= 2:
            score += 0.6
            reasons.append('blocking of several people')
        if str(row.get('has_speech')).lower() == 'true':
            score += 0.5
        seen |= chars
        previous_size = size or previous_size
        row_phase = str(row.get('action_phase') or row.get('phase') or '').strip().lower()
        for panel in panel_ids(row):
            ph = str(frame_phases.get(panel) or row_phase).strip().lower()
            p_bonus = PHASE_BONUS.get(ph, 0.0)
            p_reasons = list(reasons)
            if p_bonus > 0:
                p_reasons.append(f'action phase:{ph}')
            scores[panel] = dict(cut=row['cut'], score=round(score + p_bonus, 3), t_start=start, t_end=end,
                                 why=', '.join(p_reasons) or 'continuity')
    return scores


def _screen_time(rows: list[dict]) -> dict[str, float]:
    time: dict[str, float] = {}
    for row in rows:
        start, end = window(row)
        for char in parts(row.get('characters_visible')):
            time[base(char)] = time.get(base(char), 0.0) + (end - start)
    return time


def _first_speech(rows: list[dict]) -> dict[str, float]:
    first: dict[str, float] = {}
    for row in rows:
        if str(row.get('has_speech')).lower() != 'true' or str(row.get('cut_audio_path') or 'native') != 'native':
            continue
        key = base(row.get('voice_ref'))
        if key and key not in first:
            first[key] = window(row)[0]
    return first


def _row_emotion_target(rows: list[dict]) -> dict[str, Any]:
    """Dominant exact emotion target for one GEN, with mixed-emotion evidence retained."""
    totals: dict[str, float] = {}
    order: list[str] = []
    family_by_emotion: dict[str, str] = {}
    state_by_emotion: dict[str, str] = {}
    first_family = ''
    first_state = ''
    for row in rows:
        try:
            duration = max(0.0, window(row)[1] - window(row)[0])
        except (KeyError, TypeError, ValueError):
            duration = 0.0
        emotion = str(row.get('emotion_id') or '').strip()
        family = str(row.get('emotion_family') or '').strip()
        state = str(row.get('emotion_state') or '').strip()
        if family and not first_family:
            first_family = family
        if state and not first_state:
            first_state = state
        if not emotion:
            continue
        if emotion not in totals:
            order.append(emotion)
            totals[emotion] = 0.0
        totals[emotion] += duration
        if family and emotion not in family_by_emotion:
            family_by_emotion[emotion] = family
        if state and emotion not in state_by_emotion:
            state_by_emotion[emotion] = state
    dominant = max(order, key=lambda emotion: totals[emotion]) if order else ''
    return {
        'emotion_id': dominant,
        'emotion_family': (family_by_emotion.get(dominant) if dominant else first_family) or '',
        'emotion_state': (state_by_emotion.get(dominant) if dominant else first_state) or '',
        'mixed_emotion_ids': order if len(order) > 1 else [],
    }


def _identity_score(asset: dict, target: dict[str, Any]) -> int:
    """Emotion fit score; ties deliberately keep the legacy catalog order."""
    if not target or not (target.get('emotion_id') or target.get('emotion_family') or target.get('emotion_state')):
        return 0
    asset_emotion = str(asset.get('emotion_id') or '').strip()
    asset_family = str(asset.get('emotion_family') or '').strip()
    asset_states = {str(asset.get(key) or '').strip() for key in ('emotion_state', 'anchor_state') if str(asset.get(key) or '').strip()}
    score = 0
    target_emotion = str(target.get('emotion_id') or '').strip()
    target_family = str(target.get('emotion_family') or '').strip()
    target_state = str(target.get('emotion_state') or '').strip()
    if target_emotion:
        if asset_emotion == target_emotion:
            score += 100
        elif asset_emotion:
            score -= 50
    if target_family:
        if asset_family == target_family:
            score += 40
        elif asset_family:
            score -= 10
    if target_state and target_state in asset_states:
        score += 25
    return score


def _select_identity_asset(candidates: list[dict], target: dict[str, Any]) -> dict | None:
    if not candidates:
        return None
    return max(enumerate(candidates), key=lambda pair: (_identity_score(pair[1], target), -pair[0]))[1]


def _element(asset: dict) -> dict:
    keys = ('element', 'design', 'asset', 'role', 'imports', 'excludes',
            'rights_ref', 'consent_status', 'consent_ref',
            'emotion_id', 'emotion_family', 'emotion_state', 'anchor_state')  # round 15 intake record + DES-92 emotion anchors
    return {k: asset[k] for k in keys if k in asset} | {'delivery': 'reference'}


def plan_references(gen: str, rows: list[dict], catalog: dict, caps: dict, *, vpr: str | None = None,
                    model: str | None = None, mode: str = 'r2v', reserve: int = DEFAULT_RESERVE,
                    max_panels: int | None = None, slot_chars_budget: int | None = None,
                    panel_assets: dict[str, dict] | None = None) -> dict:
    """Plan one GEN. `caps` = {'images': n, 'videos': n, 'audio': n} for the chosen mode.

    catalog['assets'] rows: asset, element, kind (image|audio), role, subject, imports, excludes, design, path,
    rights_ref (rights-ledger pin), consent_status/consent_ref for identity/voice assets.
    catalog['elements']: pass-through delivery rows (text anchors, model_native, not_applicable), each with an
    optional `subjects` list: kept only when one of the subjects (CHR/LOC/PRP) is used by the take.
    catalog['panel_blocklist']: {panel_id: reason} for panels that must not be uploaded.
    catalog['costume_mismatch_default']: subjects (CHR ids) drawn in a wardrobe that contradicts their locked
        costume reference in every panel of the sheet; a panel showing one of them is dropped (a prompt-level
        "ignore the costume" instruction does not hold: the pilot copied the panel's clothes).
    catalog['panel_conformance']: {panel_id: {'costume_mismatch': [subjects]}} per-panel override of the default
        (an empty list marks a panel that conforms; a listed subject blocks the panel even if the board row does
        not list that character as visible - the sheet may draw people the board forgot).
    catalog['panels_disabled']: reason; when present no panel is uploaded and every panel records that reason.
    panel_assets: {panel_id: {asset, path, sheet}} for panels that can be registered and uploaded.
    """
    if not rows:
        raise PlanError(f'{gen}: no board rows')
    rows = sorted(rows, key=lambda r: window(r))
    image_cap, audio_cap = int(caps.get('images', 0)), int(caps.get('audio', 0))
    video_cap = int(caps.get('videos', 0))
    assets = [a for a in catalog.get('assets', []) if isinstance(a, dict)]
    by_subject: dict[str, list[dict]] = {}
    for a in assets:
        by_subject.setdefault(base(a.get('subject')), []).append(a)

    screen = _screen_time(rows)
    chars = sorted(screen, key=lambda c: (-screen[c], c))
    locations = []
    for row in rows:
        for loc in parts(row.get('location')):
            if base(loc) not in locations:
                locations.append(base(loc))

    required: list[dict] = []     # images, in slot order
    notes: list[str] = []
    emotion_target = _row_emotion_target(rows)
    if emotion_target['mixed_emotion_ids']:
        notes.append('emotion_anchor_split_advisory: one GEN mixes exact emotion_ids '
                     + ', '.join(emotion_target['mixed_emotion_ids'])
                     + '; split the GEN when one identity anchor cannot honestly cover both states')
    for char in chars:               # per character: the face, then its costume (the order the pilots validated)
        for role in ('identity_ref', 'costume_ref'):
            candidates = [a for a in by_subject.get(char, []) if a.get('kind', 'image') == 'image' and a.get('role') == role]
            if not candidates:
                continue
            if role == 'identity_ref':
                selected = _select_identity_asset(candidates, emotion_target)
                required.append(selected)
                if _identity_score(selected, emotion_target) > 0:
                    state = str(selected.get('emotion_state') or selected.get('anchor_state') or selected.get('emotion_id') or '').strip()
                    if state:
                        notes.append(f'emotion_anchor:{char}:{state}')
            else:
                required.append(candidates[0])
    for loc in locations:
        for a in by_subject.get(loc, []):
            if a.get('kind', 'image') == 'image' and a.get('role') in ('location_ref', 'set_ref'):
                required.append(a)
                break
    for a in assets:  # pinned materials the author marked as always needed (e.g. a hero prop)
        if a.get('always') and a.get('kind', 'image') == 'image' and a not in required:
            required.append(a)
    for char in chars:
        if char not in by_subject and not any(base(s) == char for e in catalog.get('elements', [])
                                              for s in e.get('subjects', [])):
            notes.append(f'{char} is on screen for {screen[char]:.1f}s but the catalog has no asset or text anchor for it')

    voices = _first_speech(rows)
    audio_assets = []
    for key in sorted(voices, key=lambda k: voices[k]):
        match = next((a for a in assets if a.get('kind') == 'audio' and base(a.get('asset')) == key), None)
        if match is None:
            notes.append(f'{key}: native speech without a voice sample in the catalog')
        else:
            audio_assets.append(match)

    if len(required) > image_cap:
        raise PlanError(f'{gen}: {len(required)} required image references exceed the cap of {image_cap}; '
                        'split the take or choose a mode/model with more slots (locked materials are not downgraded)')
    if len(audio_assets) > audio_cap:
        raise PlanError(f'{gen}: {len(audio_assets)} native speakers exceed the audio cap of {audio_cap}; '
                        'split the take so that each GEN has at most that many voices')

    motion_keys: list[str] = []
    _non_video_3d_exts = ('.bvh', '.fbx', '.glb', '.gltf', '.blend', '.obj')
    for row in rows:
        for col in ('motion_ref', 'mocap'):
            for mv in parts(row.get(col)):
                bm = base(mv)
                if bm and bm not in motion_keys:
                    motion_keys.append(bm)
    video_assets: list[dict] = []
    for key in motion_keys:
        match = next(
            (a for a in assets
             if base(a.get('asset')) == key
             and (a.get('kind') == 'video' or a.get('role') in ('motion_ref', 'camera_motion'))
             and not str(a.get('path') or '').lower().endswith(_non_video_3d_exts)),
            None,
        )
        if match is not None:
            video_assets.append(match)
        elif not key.startswith('MOC-'):
            notes.append(f'{key}: motion_ref without a video asset in the catalog')
    if video_assets and video_cap > 0 and len(video_assets) > video_cap:
        raise PlanError(f'{gen}: {len(video_assets)} motion video references exceed the video cap of {video_cap}')

    action_priority = bool(catalog.get('action_keyframe_priority')) or any(
        str(r.get('segment') or '').strip() == 'action' or str(r.get('action_pack') or '').strip()
        for r in rows
    )
    eff_reserve = max(0, reserve)
    if action_priority and image_cap >= 4 and panel_assets:
        if image_cap - len(required) - eff_reserve < 2:
            eff_reserve = 0
            notes.append('action_keyframe_priority: reserve=0 to fit >=2 sequential action pose panels')
        if image_cap - len(required) < 2:
            loc_idx = next(
                (i for i, a in enumerate(required) if a.get('role') in ('location_ref', 'set_ref')),
                None,
            )
            if loc_idx is not None:
                demoted = required.pop(loc_idx)
                notes.append(
                    f"action_keyframe_priority: location_ref ({demoted.get('asset')}) deferred to baked action pose panels"
                )

    free = image_cap - len(required) - eff_reserve
    if slot_chars_budget is not None:
        free = min(free, max(0, slot_chars_budget // SLOT_LINE_CHARS - len(required) - len(audio_assets) - len(video_assets)))
    if max_panels is not None:
        free = min(free, max_panels)
    free = max(0, free)

    scores = panel_scores(rows, frame_phases=catalog.get('frame_phases'))
    panel_assets = panel_assets or {}
    blocked = catalog.get('panel_blocklist', {}) or {}
    candidates = []
    for panel, info in scores.items():
        if panel in blocked:
            continue
        if panel not in panel_assets:
            continue
        candidates.append((panel, info))
    cutoff = None

    mismatch_default = {base(x) for x in catalog.get('costume_mismatch_default', []) or []}
    conformance = catalog.get('panel_conformance', {}) or {}
    visible_by_cut = {r['cut']: {base(c) for c in parts(r.get('characters_visible'))} for r in rows}

    def costume_conflict(panel: str, cut: str) -> list[str]:
        marked = conformance.get(panel, {}).get('costume_mismatch')
        if marked is not None:  # an explicit per-panel finding stands even when the board does not list the character
            return sorted({base(x) for x in marked})
        return sorted(mismatch_default & visible_by_cut.get(cut, set()))

    disabled = catalog.get('panels_disabled')
    if disabled:
        chosen = set()
    else:  # a panel that contradicts a locked costume is not a candidate at all
        candidates = [(p, i) for p, i in candidates if not costume_conflict(p, i['cut'])]
        ranked = sorted(candidates, key=lambda pi: (-pi[1]['score'], pi[1]['t_start']))
        chosen = {p for p, _ in ranked[:free]}
        cutoff = ranked[free - 1][1]['score'] if free and len(ranked) >= free else None
    panel_plan = []
    panel_elements = []
    for panel, info in sorted(scores.items(), key=lambda pi: pi[1]['t_start']):
        entry = dict(cut=info['cut'], panel=panel, score=info['score'])
        if panel in chosen:
            meta = panel_assets[panel]
            view = re.search(r'-P(\d+)$', panel)  # panels of one cut share a time window; the label must stay unique (L25)
            label = f'storyboard frame {_fmt(info["t_start"])}-{_fmt(info["t_end"])}s' + (f', view {view.group(1)}' if view else '')
            panel_elements.append(dict(
                element=label, design=meta.get('design') or meta.get('sheet'), delivery='reference',
                asset=meta['asset'], role='storyboard_ref', imports=list(PANEL_IMPORTS),
                excludes=list(PANEL_EXCLUDES), panel=panel, cut=info['cut'],
                t_start=info['t_start'], t_end=info['t_end']))
            entry.update(decision='reference', asset=meta['asset'], why=info['why'])
        elif disabled:
            entry.update(decision='dropped', reason=f'panels disabled for this plan: {disabled}')
        elif panel in blocked:
            entry.update(decision='dropped', reason=f'blocked: {blocked[panel]}')
        elif costume_conflict(panel, info['cut']):
            who = ', '.join(costume_conflict(panel, info['cut']))
            entry.update(decision='dropped', costume_conflict=costume_conflict(panel, info['cut']),
                         reason=f'costume mismatch: the panel draws {who} in a wardrobe that contradicts the locked costume reference')
        elif panel not in panel_assets:
            entry.update(decision='dropped', reason='panel file is not registered as an uploadable asset')
        else:
            entry.update(decision='dropped', reason=(
                f'slot budget: {free} panel slot(s) after {len(required)} required images and a reserve of '
                f'{max(0, reserve)}; score {info["score"]} is below the cutoff {cutoff}' if free else
                f'no free image slot after {len(required)} required images and a reserve of {max(0, reserve)}'))
        panel_plan.append(entry)

    elements: list[dict] = []
    slot = 0
    for a in required + [dict(e, role=e['role']) for e in panel_elements]:
        slot += 1
        el = _element(a)
        el['slot_index'] = slot
        for key in ('panel', 'cut', 't_start', 't_end'):
            if key in a:
                el[key] = a[key]
        elements.append(el)
    audio_slot = 0
    for a in audio_assets:
        audio_slot += 1
        elements.append(_element(a) | {'slot_index': audio_slot})
    video_slot = 0
    for a in video_assets:
        video_slot += 1
        elements.append(_element(a) | {'slot_index': video_slot})

    used = {base(a.get('subject')) for a in required + audio_assets}
    used |= set(chars) | set(locations)
    for row in rows:
        used |= {base(p) for p in parts(row.get('props'))}
    for static in catalog.get('elements', []):
        subjects = [base(s) for s in static.get('subjects', [])]
        if subjects and not (set(subjects) & used):
            continue
        elements.append({k: v for k, v in static.items() if k != 'subjects'})

    for el in elements:  # round 15: missing rights record is a note, never silent
        if el.get('delivery') != 'reference':
            continue
        if not el.get('rights_ref'):
            notes.append(f"{el.get('element')}: no rights_ref (rights-ledger pin) recorded for upload asset {el.get('asset')}")
        if el.get('role') in ('identity_ref', 'voice_sample', 'speech_video') and el.get('consent_status') != 'granted':
            notes.append(f"{el.get('element')}: {el.get('role')} without granted consent (consent_status={el.get('consent_status')!r}); confirm consent before upload")
    uploads = [dict(slot_index=el['slot_index'],
                    kind='audio' if el['role'] == 'voice_sample' else ('video' if el['role'] in ('motion_ref', 'camera_motion', 'speech_video') else 'image'),
                    asset=el['asset'], role=el['role'],
                    path=next((a.get('path') for a in assets if a.get('asset') == el['asset']),
                              (panel_assets.get(el.get('panel', ''), {}) or {}).get('path')))
               for el in elements if el.get('delivery') == 'reference']
    return dict(
        gen=gen, vpr=vpr, model=model, mode=mode,
        slot_budget=dict(images=len(required) + len(panel_elements), videos=len(video_assets), audio=len(audio_assets)),
        elements=elements, panel_plan=panel_plan, uploads=uploads,
        planner=dict(version=PLANNER_VERSION, caps=dict(images=image_cap, audio=audio_cap, **({'videos': video_cap} if 'videos' in caps else {})), reserve=reserve,
                     required_images=len(required), panel_slots=len(panel_elements), notes=notes))


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def upload_order(plan: dict, project: Path | None = None) -> list[dict]:
    """The upload sequence for the submitter: images, videos, then audio, each in slot order, with file hashes."""
    rows = []
    for kind in ('image', 'video', 'audio'):
        for item in sorted((u for u in plan.get('uploads', []) if u.get('kind') == kind), key=lambda u: u['slot_index']):
            row = dict(item)
            if project is not None and item.get('path'):
                file = (project / item['path']).resolve()
                row['file'] = str(file)
                row['sha256'] = file_sha256(file) if file.is_file() else None
            rows.append(row)
    return rows
