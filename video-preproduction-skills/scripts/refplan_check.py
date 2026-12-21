#!/usr/bin/env python3
"""Reference Plan check (DES-37).

Every material a generation cut needs gets exactly one delivery decision in preproduction:
upload it as a reference, paste its canonical sentence, leave it to the model with a stated reason,
or mark it not applicable. Production may not change that decision, so a missing or late-made
asset can never be improvised at generation time.

Exit codes follow prompt_lint: 0 pass, 1 blocked, 2 input error, 3 unverified.
"""
import argparse
import csv
import json
import re
from pathlib import Path

from cp2.ledger import Ledger, artifact_key
from cp2.model_facts import effective_status
from cp2.prompt_parse import split_blocks
from cp2.references import ATTRIBUTES, ROLES, declared_refs
from cp2.refplanner import panel_ids
from index_lint import is_none
from prompt_lint import pinned_bytes

DELIVERY = ('reference', 'text_anchor', 'model_native', 'not_applicable')
CANONICAL_SECTION = {'CHR': 'anchor', 'WRD': 'prompt'}  # B3 carries these sentences verbatim (DES-07)
LOCKED_PREFIXES = ('CHR', 'LOC', 'SET')  # DES-28 D2 sheet lock + recurring faces: never downgraded without a ruling
RECURRING_PROP_CUTS = 2  # a PRP that appears in this many board cuts is a continuity prop: locked like a hero prop
TEXT_BLOCKS = tuple(f'B{i}' for i in range(1, 7))
MATERIAL_COLUMNS = ('characters_visible', 'wardrobe', 'location', 'props', 'lighting',
                    'voice', 'voice_ref', 'ambience', 'sfx', 'motion_ref')
_NON_VIDEO_3D_EXTS = ('.bvh', '.fbx', '.glb', '.gltf', '.blend', '.obj')
ROLE_MODALITY = {
    'identity_ref': 'images', 'location_ref': 'images', 'prop_state': 'images', 'style_ref': 'images',
    'costume_ref': 'images', 'set_ref': 'images', 'env_ref': 'images', 'storyboard_ref': 'images',
    'first_frame': 'images', 'last_frame': 'images', 'keyframe_ref': 'images',
    'motion_ref': 'videos', 'camera_motion': 'videos', 'start_continuity': 'videos', 'speech_video': 'videos',
    'voice_sample': 'audio', 'audio_ambience_ref': 'audio', 'audio_ref': 'audio', 'music_rhythm_ref': 'audio',
}
VOICE_ROLES = ('voice_sample', 'speech_video')
PREDECESSOR_SLOT = {'prev_tail': 'images', 'prev_tail_video': 'videos', 'prev_ref': 'videos'}
RUL_PIN = re.compile(r'RUL-[0-9]{2}@v[1-9][0-9]*')
DESIGN_SECTION = re.compile(r'([A-Z]+-[0-9]{2}[a-z]?)@v([1-9][0-9]*)#([a-z][a-z0-9-]*)')


def base(ref: str) -> str:
    return artifact_key(ref.strip().split('(', 1)[0].strip())


def _squash(text: str) -> str:
    return ' '.join(text.split())


def _section(project: Path, design: str) -> str:
    match = DESIGN_SECTION.fullmatch(design)
    if not match:
        raise ValueError(f'text_anchor design must look like ID@vN#section: {design}')
    artifact, version, anchor = match.groups()
    text = pinned_bytes(project, f'{artifact}@v{version}', artifact).decode('utf-8')
    found = re.findall(rf'^##[ \t]+{re.escape(anchor)}[ \t]*\n(.*?)(?=^#{{1,2}}[ \t]|\Z)', text, re.M | re.S)
    if len(found) != 1 or not found[0].strip():
        raise ValueError(f'{design}: section missing or ambiguous')
    return found[0].strip()


def required_materials(rows: list[dict], cuts: set[str]) -> tuple[set[str], set[str]]:
    needed: set[str] = set()
    music: set[str] = set()
    for row in rows:
        if row.get('cut') not in cuts:
            continue
        for column in MATERIAL_COLUMNS:
            for part in (row.get(column) or '').split(';'):
                if part.strip() and not is_none(part.strip()) and part.strip() != 'TBD':
                    needed.add(base(part))
        for part in (row.get('music') or '').split(';'):
            if part.strip() and not is_none(part.strip()) and part.strip() != 'TBD':
                music.add(base(part))
    return needed, music


def check_refplan(plan: dict, side: dict, rows: list[dict], *, project: Path | None = None,
                  prompt: str | None = None) -> list[dict]:
    findings: list[dict] = []

    def add(code: str, message: str, severity: str = 'error') -> None:
        findings.append(dict(code=code, message=message, severity=severity))

    elements = plan.get('elements')
    if not isinstance(elements, list) or not elements:
        add('RP0', 'elements must be a nonempty list')
        return findings
    elements = [e for e in elements if isinstance(e, dict)]
    book = Ledger.load(project) if project is not None else None

    # RP0 structure and vocabulary
    slots_seen: dict[tuple[str, int], str] = {}
    for el in elements:
        name = el.get('element') or '?'
        if not isinstance(el.get('design'), str) or not el.get('design'):
            add('RP0', f'{name}: design must name the preproduction artifact it comes from')
            continue
        delivery = el.get('delivery')
        if delivery not in DELIVERY:
            add('RP0', f'{name}: delivery {delivery!r} is not one of {DELIVERY}')
            continue
        if delivery == 'reference':
            imports, excludes = el.get('imports'), el.get('excludes')
            if not isinstance(el.get('asset'), str) or not el['asset']:
                add('RP0', f'{name}: a reference row needs the asset to upload')
            if el.get('role') not in ROLES + VOICE_ROLES:  # voice roles live in sidecar voice_references, not references[]
                add('RP0', f'{name}: role {el.get("role")!r} is not in {ROLES + VOICE_ROLES}')
            if 'slot_index' in el and el['slot_index'] is not None:
                sidx = el['slot_index']
                if type(sidx) is not int or sidx < 1:
                    add('RP0', f'{name}: slot_index must be a positive integer (>= 1)')
                else:
                    mod = ROLE_MODALITY.get(el.get('role'), 'images')
                    if (mod, sidx) in slots_seen:
                        add('RP0', f'{name}: duplicate slot_index {sidx} for {mod} (already used by {slots_seen[(mod, sidx)]})')
                    else:
                        slots_seen[(mod, sidx)] = name
            for field, values in (('imports', imports), ('excludes', excludes)):
                if not isinstance(values, list) or not values:
                    add('RP0', f'{name}: {field} must be a nonempty list (what to take / what not to copy)')
                elif any(v not in ATTRIBUTES for v in values):
                    add('RP0', f'{name}: {field} values outside the controlled vocabulary')
            if isinstance(imports, list) and isinstance(excludes, list) and set(imports) & set(excludes):
                add('RP0', f'{name}: imports and excludes overlap')
        elif not isinstance(el.get('reason'), str) or not el['reason'].strip():
            add('RP0', f'{name}: {delivery} needs a stated reason')
        if delivery == 'text_anchor' and el.get('text_block') not in TEXT_BLOCKS:
            add('RP0', f'{name}: text_anchor needs text_block in {TEXT_BLOCKS}')
    budget = plan.get('slot_budget')
    if not isinstance(budget, dict) or any(not isinstance(budget.get(k), int) or budget[k] < 0
                                           for k in ('images', 'videos', 'audio')):
        add('RP0', 'slot_budget needs nonnegative integer images, videos and audio')
        budget = None
    if any(f['code'] == 'RP0' for f in findings):
        return findings

    designs = {base(e['design']): e for e in elements}
    assets = {base(e['asset']) for e in elements if e['delivery'] == 'reference'}

    # RP1 completeness against the board, and music never enters generation
    cuts = {s.get('split_from') or s['cut'] for s in side.get('shots', []) if isinstance(s, dict) and s.get('cut')}
    needed, music = required_materials(rows, cuts)
    covered = set(designs) | assets
    for missing in sorted(needed - covered):
        add('RP1', f'{missing}: used by these cuts but has no delivery decision')
    for el in elements:
        prefix = base(el['design']).split('-')[0]
        if prefix == 'MUS' and el['delivery'] != 'not_applicable':
            # DES-76: allow supplied reference music ONLY as a rhythm/tempo guide with explicit bgm exclusion
            if not (el['delivery'] == 'reference' and el.get('role') == 'music_rhythm_ref' and 'bgm' in (el.get('excludes') or [])):
                add('RP1', f'{el["element"]}: MUS is post_only and cannot be delivered to generation')
    for mus in sorted(music):
        if mus not in designs:
            add('RP1', f'{mus}: music listed on the board must appear as not_applicable (post_only)')
    previs_3d_refs: set[str] = set()
    for row in rows:
        if row.get('cut') not in cuts:
            continue
        for col in ('mocap', 'model_3d'):
            for part in (row.get(col) or '').split(';'):
                if part.strip() and not is_none(part.strip()) and part.strip() != 'TBD':
                    previs_3d_refs.add(base(part))
    for key, el in designs.items():
        if key not in needed and key not in music and key not in previs_3d_refs and el['delivery'] != 'not_applicable' and el.get('role') != 'storyboard_ref':
            add('RP1', f'{key}: not used by these cuts', 'warning')

    # RP2 canonical sentence for text_anchor
    blocks = None
    if prompt is not None:
        try:
            blocks = split_blocks(prompt, side['block_markers'])
        except (KeyError, ValueError) as error:
            add('RP2', f'prompt blocks cannot be split: {error}', 'unverified')
    for el in elements:
        if el['delivery'] != 'text_anchor':
            continue
        if project is None or blocks is None:
            add('RP2', f'{el["element"]}: canonical sentence not checked (project or prompt missing)', 'unverified')
            continue
        try:
            expected = _section(project, el['design'])
        except (OSError, ValueError) as error:
            add('RP2', f'{el["element"]}: {error}')
            continue
        if _squash(expected) not in _squash(blocks.get(el['text_block'], '')):
            add('RP2', f'{el["element"]}: {el["text_block"]} does not contain the canonical sentence of {el["design"]}')

    # RP7 identity sentences: a reference image never replaces the canonical B3 text of a character or wardrobe state
    for el in elements:
        prefix = base(el['design']).split('-')[0]
        if prefix not in CANONICAL_SECTION or el['delivery'] in ('not_applicable', 'text_anchor'):  # text_anchor: RP2
            continue
        match = DESIGN_SECTION.fullmatch(el['design'])
        if not match or match.group(3) != CANONICAL_SECTION[prefix]:
            add('RP7', f'{el["element"]}: {prefix} design must pin its canonical section '
                       f'(ID@vN#{CANONICAL_SECTION[prefix]}) so the prompt sentence can be checked')
            continue
        if project is None or blocks is None:
            add('RP7', f'{el["element"]}: canonical sentence not checked (project or prompt missing)', 'unverified')
            continue
        try:
            expected = _section(project, el['design'])
        except (OSError, ValueError) as error:
            add('RP7', f'{el["element"]}: {error}')
            continue
        block = el.get('text_block') or 'B3'
        if _squash(expected) not in _squash(blocks.get(block, '')):
            add('RP7', f'{el["element"]}: {block} does not carry the canonical sentence of {el["design"]}')

    # RP3 slot budget (plan rows + predecessor attachments from the sidecar)
    counts = {'images': 0, 'videos': 0, 'audio': 0}
    for el in elements:
        if el['delivery'] == 'reference':
            counts[ROLE_MODALITY[el['role']]] += 1
    for ref in declared_refs(side):
        slot = PREDECESSOR_SLOT.get(ref.get('attach'))
        if slot:
            counts[slot] += 1
    if budget is not None:
        for kind, used in counts.items():
            if used > budget[kind]:
                add('RP3', f'{kind}: {used} reference slots used, budget is {budget[kind]}')
    fact = (side.get('model_facts') or {}).get('mode_reference_caps')
    if not isinstance(fact, dict) or effective_status(fact, side.get('ttl_days', 30)) != 'verified':
        add('RP3', 'model mode_reference_caps is not verified; slot budget is unchecked', 'unverified')
    elif budget is not None:
        caps = (fact.get('value') or {}).get(plan.get('mode'))
        if not isinstance(caps, dict):
            add('RP3', f'no verified reference caps for mode {plan.get("mode")!r}')
        else:
            for kind in ('images', 'videos', 'audio'):
                if budget[kind] > caps.get(kind, 0):
                    add('RP3', f'slot_budget.{kind} {budget[kind]} exceeds the verified cap {caps.get(kind, 0)}')

    # RP4 locked materials stay references. A prop is locked when it is marked hero OR when it recurs on the board
    # (>= RECURRING_PROP_CUTS cuts): a recurring prop without a reference asset is re-imagined by the model in every GEN.
    prop_cuts: dict[str, int] = {}
    for row in rows:
        seen_here = set()
        for part in (row.get('props') or '').split(';'):
            if part.strip() and not is_none(part.strip()) and part.strip() != 'TBD':
                seen_here.add(base(part))
        for key in seen_here:
            prop_cuts[key] = prop_cuts.get(key, 0) + 1
    for el in elements:
        prefix = base(el['design']).split('-')[0]
        recurring = prefix == 'PRP' and prop_cuts.get(base(el['design']), 0) >= RECURRING_PROP_CUTS
        locked = prefix in LOCKED_PREFIXES or (prefix == 'PRP' and (el.get('hero') is True or recurring))
        if not locked or el['delivery'] == 'reference':
            continue
        ruling = el.get('rul_exception')
        if isinstance(ruling, str) and RUL_PIN.fullmatch(ruling):
            if book is None:
                add('RP4', f'{el["element"]}: ruling {ruling} not checked (project missing)', 'unverified')
                continue
            record = book.resolve(ruling)
            if record and record['status'] == 'current':
                continue
        why = (f'{prefix} appears in {prop_cuts.get(base(el["design"]), 0)} board cuts (recurring prop)'
               if recurring and el.get('hero') is not True else f'{prefix} is locked')
        add('RP4', f'{el["element"]}: {why} and must be a reference; '
                   'make its reference image in P5, or split the GEN, change model/mode, or record a current RUL (rul_exception)')

    # RP5 reference assets are registered, current and unchanged
    for el in elements:
        if el['delivery'] != 'reference':
            continue
        if project is None:
            add('RP5', f'{el["element"]}: {el["asset"]} registration not checked (project missing)', 'unverified')
            continue
        try:
            pinned_bytes(project, el['asset'], base(el['asset']))
        except (OSError, ValueError) as error:
            add('RP5', f'{el["element"]}: {error}')

    # RP6 the sidecar must declare exactly what the plan delivers
    side_refs = {base(r['ref']): r for r in declared_refs(side)
                 if isinstance(r.get('ref'), str) and r.get('attach') not in PREDECESSOR_SLOT}
    plan_refs = {base(e['asset']): e for e in elements if e['delivery'] == 'reference' and e['role'] not in VOICE_ROLES}
    for key in sorted(set(plan_refs) - set(side_refs)):
        add('RP6', f'{key}: in the plan but not declared in the sidecar references')
    for key in sorted(set(side_refs) - set(plan_refs)):
        add('RP6', f'{key}: declared in the sidecar but absent from the plan (undesigned reference)')
    for key in sorted(set(plan_refs) & set(side_refs)):
        a, b = plan_refs[key], side_refs[key]
        if (a['role'], set(a['imports']), set(a['excludes'])) != (b.get('role'), set(b.get('imports') or ()), set(b.get('excludes') or ())):
            add('RP6', f'{key}: role/imports/excludes differ between plan and sidecar')
    voices_side = {base(v['ref']) for v in (side.get('voice_references') or {}).values() if isinstance(v, dict) and v.get('ref')}
    voices_plan = {base(e['asset']) for e in elements if e['delivery'] == 'reference' and e['role'] in VOICE_ROLES}
    if voices_side != voices_plan:
        add('RP6', f'voice references differ: sidecar {sorted(voices_side)} vs plan {sorted(voices_plan)}')
    _panel_decisions(plan, elements, rows, cuts, add)
    _upload_order(plan, elements, project, add)
    # RP10 (round 15, warning mode): every uploaded reference carries a
    # rights_ref (rights-ledger pin); identity/voice also need granted
    # consent. Warnings, not errors, so legacy plans are not retro-blocked.
    for el in elements:
        if el['delivery'] != 'reference':
            continue
        if not (isinstance(el.get('rights_ref'), str) and el['rights_ref'].strip()):
            add('RP10', f"{el['element']}: reference upload without rights_ref "
                        '(rights-ledger pin: owner/license/consent record)', 'warning')
        if el.get('role') in ('identity_ref', 'voice_sample', 'speech_video') \
                and el.get('consent_status') != 'granted':
            add('RP10', f"{el['element']}: {el.get('role')} without granted consent "
                        f"(consent_status={el.get('consent_status')!r}); confirm consent before upload", 'warning')
    return findings


PANEL_FORBIDDEN_IMPORTS = ('identity', 'face', 'costume')
PANEL_DELIVERY_ROLES = ('storyboard_ref', 'first_frame', 'last_frame', 'keyframe_ref')


def _panel_decisions(plan: dict, elements: list[dict], rows: list[dict], cuts: set[str], add) -> None:
    """RP8: every storyboard panel of the take is either uploaded as a framing/keyframe guide or dropped with a reason."""
    expected: set[str] = set()
    for row in rows:
        if row.get('cut') in cuts and (row.get('panels') or '').strip() and not is_none((row.get('panels') or '').strip()):
            expected |= set(panel_ids(row))
    panel_refs = {base(e['asset']): e for e in elements if e['delivery'] == 'reference' and e['role'] in PANEL_DELIVERY_ROLES}
    for key, el in panel_refs.items():
        if el['role'] == 'storyboard_ref':
            bad = [v for v in PANEL_FORBIDDEN_IMPORTS if v in (el.get('imports') or [])]
            if bad:
                add('RP8', f'{el["element"]}: a storyboard panel is a framing guide and must not import {bad}')
        if 'composition' not in (el.get('imports') or []):
            add('RP8', f'{el["element"]}: a storyboard/keyframe panel must import composition')
    if not expected and not panel_refs:
        return
    decisions = plan.get('panel_plan')
    if not isinstance(decisions, list):
        add('RP8', f'the board has {len(expected)} storyboard panel(s) for these cuts but the plan has no panel_plan; '
                   'run refplan_build or record a decision (reference | dropped | not_applicable) for each panel')
        return
    seen: dict[str, dict] = {}
    for item in decisions:
        if not isinstance(item, dict) or not isinstance(item.get('panel'), str):
            add('RP8', 'panel_plan entries need a panel id')
            continue
        panel = item['panel']
        if panel in seen:
            add('RP8', f'{panel}: decided twice')
        seen[panel] = item
        decision = item.get('decision')
        if decision not in ('reference', 'dropped', 'not_applicable'):
            add('RP8', f'{panel}: decision must be reference, dropped or not_applicable')
        elif decision != 'reference' and not (isinstance(item.get('reason'), str) and item['reason'].strip()):
            add('RP8', f'{panel}: a {decision} panel needs a stated reason')
        elif decision == 'reference' and item.get('costume_conflict'):
            add('RP8', f'{panel}: a panel that contradicts the locked costume of {item["costume_conflict"]} cannot be a reference')
        elif decision == 'reference' and base(item.get('asset') or '') not in panel_refs:
            add('RP8', f'{panel}: decided as reference but no storyboard_ref element delivers {item.get("asset")}')
    for panel in sorted(expected - set(seen)):
        add('RP8', f'{panel}: storyboard panel has no decision in panel_plan')
    for panel in sorted(set(seen) - expected):
        add('RP8', f'{panel}: panel_plan names a panel that is not on the board for these cuts')
    delivered = {base(i.get('asset') or '') for i in seen.values() if i.get('decision') == 'reference'}
    for key, el in panel_refs.items():
        if el.get('role') == 'last_frame' and el.get('attach') == 'shared_next_panel':
            continue  # shared boundary keyframe belongs to the following cut's board row
        if key not in delivered:
            add('RP8', f'{el["element"]}: {el.get("role", "storyboard_ref")} is delivered but panel_plan does not decide it as reference')


def _upload_order(plan: dict, elements: list[dict], project: Path | None, add) -> None:
    """RP9: the frozen upload order equals the slot order, so a submitter cannot reorder references."""
    refs = [e for e in elements if e['delivery'] == 'reference']
    uploads = plan.get('uploads')
    if not isinstance(uploads, list):
        return  # hand-written plans (DES-37) stay valid; refplan_build always writes the list
    def kind(role: str) -> str:
        mod = ROLE_MODALITY.get(role, 'images')
        return {'images': 'image', 'videos': 'video', 'audio': 'audio'}.get(mod, 'image')
    want = {(kind(e['role']), e.get('slot_index')): base(e['asset']) for e in refs if e.get('slot_index')}
    have = {}
    for item in uploads:
        if not isinstance(item, dict):
            add('RP9', 'uploads entries must be objects')
            continue
        key = (item.get('kind'), item.get('slot_index'))
        if key in have:
            add('RP9', f'upload slot {key} is listed twice')
        have[key] = base(item.get('asset') or '')
    if want != have:
        add('RP9', f'uploads differ from the planned slots: plan {sorted(want.items(), key=str)} vs uploads {sorted(have.items(), key=str)}')
    for knd in ('image', 'video', 'audio'):
        numbers = sorted(n for (k, n) in want if k == knd)
        if numbers != list(range(1, len(numbers) + 1)):
            add('RP9', f'{knd} slots must be numbered 1..{len(numbers)} without gaps, got {numbers}')
    if project is not None:
        for item in uploads:
            if isinstance(item, dict) and item.get('path'):
                if item.get('kind') == 'video' and str(item['path']).lower().endswith(_NON_VIDEO_3D_EXTS):
                    add('RP9', f"{item.get('asset')}: non-video 3D/mocap file {item['path']} cannot be uploaded as a video reference")
                if not (project / item['path']).is_file():
                    add('RP9', f'{item.get("asset")}: upload file {item["path"]} does not exist')


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', type=Path, required=True)
    parser.add_argument('--refplan', type=Path, required=True)
    parser.add_argument('--map', dest='sidecar', type=Path, required=True)
    parser.add_argument('--prompt', type=Path, required=True)
    parser.add_argument('--board', type=Path, help='defaults to <project>/04_board/index.csv')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args(argv)
    try:
        board = args.board or args.project / '04_board' / 'index.csv'
        with board.open(newline='', encoding='utf-8-sig') as stream:
            rows = list(csv.DictReader(stream))
        findings = check_refplan(json.loads(args.refplan.read_text(encoding='utf-8')),
                                 json.loads(args.sidecar.read_text(encoding='utf-8')), rows,
                                 project=args.project, prompt=args.prompt.read_text(encoding='utf-8'))
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))
    print(json.dumps(findings, ensure_ascii=False, indent=2) if args.json else '\n'.join(
        f'{f["severity"]} {f["code"]}: {f["message"]}' for f in findings) or 'reference plan OK')
    if any(f['severity'] == 'error' for f in findings):
        return 1
    return 3 if any(f['severity'] == 'unverified' for f in findings) else 0


if __name__ == '__main__':
    raise SystemExit(main())
