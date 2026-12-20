"""Compare complete GEN packets with the canonical cut-level allocation."""
from collections import Counter, defaultdict
from decimal import Decimal
import re

from cp2.ledger import Ledger
from timeline_check import DIALOGUE, LCUT, seconds

NON_PACKET_MODES = ('still_motion', 'previs_v2v')  # standalone clips: never inside a GEN packet (DES-16, DES-35)


def _split_boundary_violation(parts: list[tuple[Decimal, Decimal, list[dict]]], base_cut: str) -> str | None:
    """Return a PBG06 violation message if split segments divide a single line or lack a >=0.3s gap."""
    seen_lines: set[str] = set()
    part_windows: list[tuple[Decimal | None, Decimal | None]] = []
    for offset, _end, segs in parts:
        part_lines: set[str] = set()
        first_speech: Decimal | None = None
        last_speech: Decimal | None = None
        for seg in segs:
            lines = seg.get('dialogue') or []
            if not lines:
                continue
            s0, s1 = (seconds(x) + offset for x in seg['t'])
            first_speech = s0 if first_speech is None else min(first_speech, s0)
            last_speech = s1 if last_speech is None else max(last_speech, s1)
            for line in lines:
                if line in seen_lines:
                    return f'{base_cut}/{line}: dialogue ID split or duplicated across split segments'
                part_lines.add(line)
        seen_lines.update(part_lines)
        part_windows.append((first_speech, last_speech))
    for (_, prev_last), (next_first, _) in zip(part_windows, part_windows[1:]):
        if prev_last is not None and next_first is not None and (next_first - prev_last) < Decimal('0.3'):
            return f'{base_cut}: split boundary requires >= 0.3s non-speech gap between dialogue lines'
    return None


def _board_lcuts(board: list[dict]) -> set[tuple[str, str, str]]:
    """(line, from_cut, to_cut) L-cut links declared in the board ``segments`` column."""
    links = set()
    for row in board:
        for token in (row.get('segments') or '').split(';'):
            m = LCUT.fullmatch(token.strip())
            if m:
                links.add((m.group(1), row['cut'], m.group(2)))
    return links


def _shot_dialogue(shot: dict, previous: dict | None, links: set, add) -> Counter:
    """Dialogue a shot carries: lines spoken in its segments plus L-cut lines it ``continues``
    plus narration lines explicitly deferred to Postproduction (``deferred_narration``).

    A line that runs across a cut boundary is spoken once (in the shot where it starts) and is
    listed under ``continues`` in each following shot it spills into. A continuation is valid only
    when the immediately preceding shot of the same packet carries the line and the board declares
    the matching ``lcut:Dnnn>Snn-Cnn`` link.
    """
    spoken = Counter(line for seg in shot['segments'] for line in seg.get('dialogue', []))
    carried = Counter(shot.get('continues') or [])
    deferred_nar = Counter(shot.get('deferred_narration') or [])
    for line in sorted((set(spoken) | set(carried)) & set(deferred_nar)):
        add('PBG03', f'{shot["cut"]}/{line}: dialogue ID cannot be both spoken in video and deferred_narration')
    prior = set()
    if previous is not None:
        prior = {line for seg in previous['segments'] for line in seg.get('dialogue', [])} | set(previous.get('continues') or [])
    for line in carried:
        base_prev = previous and (previous.get('split_from') or previous['cut'])
        base = shot.get('split_from') or shot['cut']
        if line not in prior or (line, base_prev, base) not in links:
            add('PBG03', f'{shot["cut"]}/{line}: continues without the line in the preceding shot and a board lcut link')
    return spoken + carried + deferred_nar


def check_batch(board: list[dict], packets: list[dict], runtime: str, *, project=None) -> list[dict]:
    findings = []

    def add(code, message):
        findings.append(dict(code=code, message=message, severity='error'))

    duration = seconds(runtime)
    links = _board_lcuts(board)
    has_still = any((row.get('render_mode') or '').strip() in NON_PACKET_MODES for row in board)
    if not has_still:
        if not packets or not board or not duration:
            add('PBG01', 'nonempty board, packet list and positive runtime are required')
            return findings
        cursor = seconds(0)
        seen = set()
        actual = []
        has_split = False
        global_line_packets: dict[str, set[str]] = defaultdict(set)
        split_parts: dict[str, list[tuple[Decimal, Decimal, list[dict]]]] = defaultdict(list)

        for packet in packets:
            gen = packet['gen']
            offset = seconds(packet['global_offset_s'])
            span = seconds(packet['duration_s'])
            if not re.fullmatch(r'GEN-(?!00)[0-9]{2}', gen) or gen in seen or offset != cursor or not span:
                add('PBG01', f'{gen}: invalid/duplicate ID or expected global start {cursor} with positive duration')
            seen.add(gen)
            local = seconds(0)
            previous = None
            for shot in packet['shots']:
                left, right = map(seconds, shot['t'])
                if left != local or not left < right <= span:
                    add('PBG02', f'{gen}/{shot["cut"]}: invalid local cut range')
                local = right
                base_cut = shot.get('split_from') or shot['cut']
                if shot.get('split_from'):
                    has_split = True
                    split_parts[base_cut].append((offset, right + offset, shot.get('segments', [])))
                dialogue = _shot_dialogue(shot, previous, links, add)
                previous = shot
                for line in dialogue:
                    global_line_packets[line].add(gen)
                actual.append((base_cut, left + offset, right + offset, dialogue))
            if local != span:
                add('PBG02', f'{gen}: cuts do not reach GEN end')
            cursor = offset + span
        if cursor != duration:
            add('PBG01', f'batch ends at {cursor}, required {duration}')

        wanted = [(row['cut'], seconds(row['t_start']), seconds(row['t_end'])) for row in board]
        allocations = {row['cut']: Counter(DIALOGUE.findall(row.get('dialogue', ''))) for row in board}

        if not has_split:
            if [item[:3] for item in actual] != wanted or len({item[0] for item in wanted}) != len(wanted):
                add('PBG02', 'global cut IDs, order or intervals differ from board')
            for cut, _, _, dialogue in actual:
                if dialogue != allocations.get(cut):
                    add('PBG03', f'{cut}: dialogue allocation differs from board or contains duplicates')
        else:
            grouped_intervals: dict[str, list[tuple[Decimal, Decimal]]] = defaultdict(list)
            grouped_dialogue: dict[str, Counter] = defaultdict(Counter)
            ordered_cuts: list[str] = []
            for base_cut, g_start, g_end, dialogue in actual:
                if not ordered_cuts or ordered_cuts[-1] != base_cut:
                    ordered_cuts.append(base_cut)
                grouped_intervals[base_cut].append((g_start, g_end))
                grouped_dialogue[base_cut].update(dialogue)
            wanted_cuts = [item[0] for item in wanted]
            if ordered_cuts != wanted_cuts or len(set(wanted_cuts)) != len(wanted_cuts):
                add('PBG02', 'global cut IDs, order or intervals differ from board')
            else:
                for cut, w_start, w_end in wanted:
                    parts = grouped_intervals[cut]
                    contiguous = bool(parts) and parts[0][0] == w_start and parts[-1][1] == w_end and all(
                        a[1] == b[0] for a, b in zip(parts, parts[1:])
                    )
                    if not contiguous:
                        add('PBG02', f'{cut}: split intervals do not form a disjoint partition of board interval')
                    if grouped_dialogue[cut] != allocations.get(cut):
                        add('PBG03', f'{cut}: split dialogue union differs from board or contains duplicates')
    else:
        i2v_rows = [row for row in board if (row.get('render_mode') or 'i2v').strip() not in NON_PACKET_MODES]
        still_rows = [row for row in board if (row.get('render_mode') or '').strip() in NON_PACKET_MODES]
        if not board or not duration or (i2v_rows and not packets):
            add('PBG01', 'nonempty board, positive runtime, and packets for i2v cuts are required')
            return findings
        cursor = seconds(0)
        seen = set()
        actual = []
        has_split = False
        global_line_packets = defaultdict(set)
        split_parts = defaultdict(list)
        still_cuts = {row['cut']: (row.get('render_mode') or '').strip() for row in still_rows}

        for packet in packets:
            gen = packet['gen']
            offset = seconds(packet['global_offset_s'])
            span = seconds(packet['duration_s'])
            if not re.fullmatch(r'GEN-(?!00)[0-9]{2}', gen) or gen in seen or offset < cursor or offset + span > duration or not span:
                add('PBG01', f'{gen}: invalid/duplicate ID or overlapping/out-of-bounds global window')
            seen.add(gen)
            local = seconds(0)
            previous = None
            for shot in packet['shots']:
                left, right = map(seconds, shot['t'])
                if left != local or not left < right <= span:
                    add('PBG02', f'{gen}/{shot["cut"]}: invalid local cut range')
                local = right
                base_cut = shot.get('split_from') or shot['cut']
                if base_cut in still_cuts:
                    add('PBG02', f'{gen}/{base_cut}: {still_cuts[base_cut]} cut must not appear in GEN packet')
                if shot.get('split_from'):
                    has_split = True
                    split_parts[base_cut].append((offset, right + offset, shot.get('segments', [])))
                dialogue = _shot_dialogue(shot, previous, links, add)
                previous = shot
                for line in dialogue:
                    global_line_packets[line].add(gen)
                actual.append((base_cut, left + offset, right + offset, dialogue))
            if local != span:
                add('PBG02', f'{gen}: cuts do not reach GEN end')
            cursor = offset + span

        wanted_i2v = [(row['cut'], seconds(row['t_start']), seconds(row['t_end'])) for row in i2v_rows]
        allocations = {row['cut']: Counter(DIALOGUE.findall(row.get('dialogue', ''))) for row in i2v_rows}
        if not has_split:
            if [item[:3] for item in actual] != wanted_i2v or len({item[0] for item in wanted_i2v}) != len(wanted_i2v):
                add('PBG02', 'global i2v cut IDs, order or intervals differ from board')
            for cut, _, _, dialogue in actual:
                if dialogue != allocations.get(cut):
                    add('PBG03', f'{cut}: dialogue allocation differs from board or contains duplicates')
        else:
            grouped_intervals = defaultdict(list)
            grouped_dialogue = defaultdict(Counter)
            ordered_cuts = []
            for base_cut, g_start, g_end, dialogue in actual:
                if not ordered_cuts or ordered_cuts[-1] != base_cut:
                    ordered_cuts.append(base_cut)
                grouped_intervals[base_cut].append((g_start, g_end))
                grouped_dialogue[base_cut].update(dialogue)
            wanted_cuts = [item[0] for item in wanted_i2v]
            if ordered_cuts != wanted_cuts or len(set(wanted_cuts)) != len(wanted_cuts):
                add('PBG02', 'global i2v cut IDs, order or intervals differ from board')
            else:
                for cut, w_start, w_end in wanted_i2v:
                    parts = grouped_intervals[cut]
                    contiguous = bool(parts) and parts[0][0] == w_start and parts[-1][1] == w_end and all(
                        a[1] == b[0] for a, b in zip(parts, parts[1:])
                    )
                    if not contiguous:
                        add('PBG02', f'{cut}: split intervals do not form a disjoint partition of board interval')
                    if grouped_dialogue[cut] != allocations.get(cut):
                        add('PBG03', f'{cut}: split dialogue union differs from board or contains duplicates')

        all_intervals = sorted(
            [(s, e) for (_, s, e, _) in actual]
            + [(seconds(row['t_start']), seconds(row['t_end'])) for row in still_rows]
        )
        pos = seconds(0)
        for s, e in all_intervals:
            if s != pos or e <= s:
                add('PBG01', f'hybrid timeline gap or overlap at {pos}..{s}..{e}')
                break
            pos = e
        else:
            if pos != duration:
                add('PBG01', f'hybrid timeline ends at {pos}, required {duration}')

    for line, gens in global_line_packets.items():
        if len(gens) > 1:
            add('PBG06', f'{line}: single dialogue line split across multiple GEN packets ({sorted(gens)})')
    for base_cut, parts in split_parts.items():
        if len(parts) > 1:
            msg = _split_boundary_violation(parts, base_cut)
            if msg:
                add('PBG06', msg)

    # PBG05: conditional cross-packet voice_references consistency check
    voice_active = any(p.get('audio_path') in ('native', 'hybrid') for p in packets) and (
        any(p.get('voice_references') for p in packets)
        or any(
            p.get('model_facts', {}).get('voice_reference', {}).get('supported') is True
            or p.get('model_facts', {}).get('speech_video_reference', {}).get('supported') is True
            for p in packets
        )
    )
    if voice_active:
        book = Ledger.load(project) if project is not None else None
        baseline_refs: dict[str, tuple[str, str]] = {}
        unreferenced_speakers: set[str] = set()
        for packet in packets:
            if packet.get('audio_path') not in ('native', 'hybrid'):
                continue
            vrefs = packet.get('voice_references') or {}
            unref_here = set(packet.get('unreferenced_native_voices') or [])
            rul_pin = packet.get('voice_ref_exception_rul')
            rul_ok = bool(
                rul_pin
                and re.fullmatch(r'RUL-[0-9]{2}@v[1-9][0-9]*', str(rul_pin))
                and (book is None or (lambda rec: bool(rec and rec.get('status') == 'current'))(book.resolve(str(rul_pin))))
            )
            for shot in packet['shots']:
                if shot.get('cut_audio_path') in ('separate', 'silent'):
                    continue
                for seg in shot.get('segments', []):
                    if not seg.get('dialogue'):
                        continue
                    speakers = seg.get('speakers') or ([seg['speaker']] if seg.get('speaker') else [])
                    for spk in speakers:
                        if spk in unref_here and spk not in vrefs:
                            if spk in baseline_refs and not rul_ok:
                                add('PBG05', f'{packet["gen"]}/{spk}: voice_references dropped after earlier packet without approved RUL')
                            unreferenced_speakers.add(spk)
                            continue
                        entry = vrefs.get(spk)
                        if not isinstance(entry, dict) or not entry.get('ref') or not entry.get('sha256'):
                            add('PBG05', f'{packet["gen"]}/{spk}: missing voice_references entry')
                            continue
                        if spk in unreferenced_speakers and not rul_ok:
                            add('PBG05', f'{packet["gen"]}/{spk}: voice_references added after unreferenced packet without approved RUL')
                            continue
                        pair = (str(entry['ref']), str(entry['sha256']))
                        if spk not in baseline_refs:
                            baseline_refs[spk] = pair
                        elif baseline_refs[spk] != pair and not rul_ok:
                            add('PBG05', f'{packet["gen"]}/{spk}: voice_references mismatch across packets without approved RUL')

    for key, syntax in (('screenplay', r'SCR@v[1-9][0-9]*'), ('fixed_block_baseline', r'GEN-01@v[1-9][0-9]*')):
        if not packets:  # board of standalone clips only (no GEN packets to pin)
            break
        pin = packets[0].get(key, '')
        if not re.fullmatch(syntax, pin) or any(p.get(key) != pin for p in packets):
            add('PBG04', f'{key}: every packet must use the same valid version pin')
    return findings
