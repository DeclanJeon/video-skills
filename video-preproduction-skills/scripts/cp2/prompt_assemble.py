"""Universal Preproduction-to-VPR Prompt Assembler (DES-07 / DES-47).

Deterministically harvests preproduction artifacts (direction-brief, GPR, DIR,
SCR, CHR/WRD/LOC/ENV/LGT/CTY/SND/LOOK/DNT/WLD, 03_conti CNT/CAM/LGT/LOOK/CTY/DNT,
DIRECTING_PLAN, board index.csv, ledger.json REF assets, direction-packet-v1.json,
sonic-dramaturgy-compile.json, MSC-*.map.json) and synthesizes canonical 8-block
`VPR-nn.md` + `VPR-nn.map.json` + `VPR-nn.refplan.json` + `batch.json` packets
with synchronized fixed-block hashes (L5), optional `direction_compile` attachment,
and model-compiled submission artifacts (`<model>.compiled.txt` and `<model>.payload.json`).

Never invents story content or spends credits.
"""
from __future__ import annotations

import csv
from decimal import Decimal
import hashlib
import json
import re
from pathlib import Path
from typing import Any

from cp2.paradigm_router import discover_cut_panels, resolve_surface, route_board_paradigms
from cp2.prompt_compile import compile_for_model
from cp2.prompt_parse import normalized_hash
from cp2.prompt_restructure import strip_bible_meta
from cp2.references import render_reference_statements
from cp2.refplanner import panel_ids as _board_panel_ids

_ID_RE = re.compile(
    r'(?<![A-Za-z0-9])(?:'
    r'[A-Z]{2,4}-\d+[A-Za-z0-9_-]*(?:@v\d+)?(?:#[A-Za-z0-9_-]+)?'
    r'|[A-Z]{2,4}\.[A-Z]?\d+'
    r'|[SCBP]\d{2}'
    r'|D\d{3}'
    r')(?![A-Za-z0-9])'
    r'|@v\d+'
)
_SCR_RAW_LINE_RE = re.compile(r'^\s*(?:[-*]\s+)?(D\d{3}):[ \t]*(.+?)\s*$')
_SCR_SPK_PREFIX_RE = re.compile(r'^([^:\n|]{1,24}?)\s*[:|]\s*(.+)$')
_DELIVERY_META_RE = re.compile(r'^\s*(?:전달\s*메타|meta)\s*:\s*(.+)$', re.I)
_CUT_HEADER_RE = re.compile(r'^\s*\[컷\s*(\d+)\s*(?:\|[^\]]*)?\]\s*$')
_HANGUL_RE = re.compile(r'[\uac00-\ud7a3]')
_KO_EMOTION_TO_EN = {
    '공포': 'fear', '보호': 'protective', '긴장': 'tense', '분노': 'anger',
    '슬픔': 'sorrow', '기쁨': 'joy', '불안': 'anxiety', '충격': 'shock',
    '체념': 'resignation', '경계': 'wary vigilance', '애정': 'affection',
    '냉소': 'cynical', '의심': 'suspicion', '결의': 'resolve', '절망': 'despair',
    '안도': 'relief', '혼란': 'confusion', '후회': 'regret', '수치': 'shame',
    '그리움': 'longing', '냉정': 'composed', '당황': 'flustered',
    '경악': 'astonishment', '억압': 'repressed',
}


def _translate_emotion_tag_en(raw: str) -> str:
    tokens = [t.strip() for t in re.split(r'[·,/|]+', raw) if t.strip()]
    mapped = [_KO_EMOTION_TO_EN.get(t, '' if _HANGUL_RE.search(t) else t) for t in tokens]
    return ', '.join(m for m in mapped if m)
_DEFAULT_MARKERS = {f'B{i}': f'[B{i}]' for i in range(1, 9)}
_SKIP_RENDER_MODES = frozenset({'still_motion', 'previs_v2v'})
_EMPTY_PAREN_RE = re.compile(r'\(\s*[~·,\-–—/]*\s*\)')
_NON_DIALOGUE_QUOTE_TRANS = str.maketrans({'"': "'", '“': "'", '”': "'", '「': "'", '」': "'"})
_LCUT_RE = re.compile(r'lcut:(D\d+)>([A-Za-z0-9_-]+)', re.I)
_MATERIAL_COLS = ('characters_visible', 'wardrobe', 'location', 'props', 'lighting', 'voice', 'voice_ref', 'ambience', 'sfx', 'music', 'motion_ref')
_NON_VIDEO_3D_EXTS = ('.bvh', '.fbx', '.glb', '.gltf', '.blend', '.obj')
_NAR_SPEAKER_RE = re.compile(r'^(?:nar|narrator|vo|voiceover|내레이션|나레이션|해설)(?:\b|\s*\(|$)', re.I)


def _is_narration_speaker(speaker: str, row: dict[str, Any] | None = None) -> bool:
    s = (speaker or '').strip()
    if s and _NAR_SPEAKER_RE.match(s):
        return True
    if row is not None and not s:
        sp_on = _split_list(row.get('speakers_onscreen'))
        sp_off = [_base_id(x) for x in _split_list(row.get('speakers_offscreen'))]
        if not sp_on and sp_off and all(_NAR_SPEAKER_RE.match(x) for x in sp_off):
            return True
    return False


def _narration_char_voice_id(speaker: str, info: dict[str, Any], row: dict[str, Any]) -> str | None:
    for cand in (
        speaker,
        str(row.get('speakers_offscreen') or ''),
        str(info.get('delivery') or ''),
        str(row.get('voice_ref') or ''),
        str(row.get('voice') or ''),
    ):
        m = re.search(r'(CHR-\d+)', cand)
        if m:
            return m.group(1)
    return None


def _parse_snd_cues(snd_text: str) -> dict[str, str]:
    """Extract per-cue descriptions for AMB/SFX/VOC/FOL from 02_bible/SND.md.

    For canonical 10/11-col markdown tables, reads `use_stage` (col 1) and skips
    `post_only`/`design_only` cues so they never leak into video generation prompts,
    and takes only the description column (`기능·감정·질감`) instead of the whole row.
    """
    out: dict[str, str] = {}
    if not snd_text:
        return out
    desc_col_idx: int | None = None
    stage_col_idx: int | None = None
    for ln in snd_text.splitlines():
        s = ln.strip()
        if not s:
            continue
        if s.startswith('|'):
            cells = [c.strip().strip('`').strip() for c in s.strip('|').split('|')]
            if all(re.fullmatch(r':?-{2,}:?', c.replace(' ', '')) for c in cells if c):
                continue
            low_cells = [c.lower() for c in cells]
            if any('use_stage' in c for c in low_cells):
                stage_col_idx = next((i for i, c in enumerate(low_cells) if 'use_stage' in c), 1)
                desc_col_idx = next(
                    (i for i, c in enumerate(cells) if any(k in c for k in ('기능', '감정', '질감', 'description', 'desc'))),
                    6 if len(cells) >= 7 else (len(cells) - 1),
                )
                continue
            if len(cells) >= 2:
                m_id = re.match(r'^(?:\*\*)?((?:AMB|SFX|VOC|FOL)-\d+[A-Za-z0-9_-]*)(?:\*\*)?', cells[0])
                if m_id:
                    cid = _base_id(m_id.group(1))
                    if stage_col_idx is not None and stage_col_idx < len(cells):
                        u_stage = cells[stage_col_idx].strip().lower()
                        if u_stage in ('post_only', 'design_only'):
                            continue
                    if desc_col_idx is not None and desc_col_idx < len(cells):
                        desc = cells[desc_col_idx]
                    elif len(cells) >= 7:
                        desc = cells[6]
                    else:
                        desc = cells[1]
                    desc = desc.strip()
                    if cid and desc and not desc.startswith('---'):
                        out.setdefault(cid, desc)
            continue
        m_row = re.match(r'^[-*]\s*(?:\*\*)?((?:AMB|SFX|VOC|FOL)-\d+[A-Za-z0-9_-]*)(?:\*\*)?\s*[:：]\s*(.+?)\s*$', s)
        if m_row:
            cid = _base_id(m_row.group(1))
            desc = m_row.group(2).strip()
            if cid and desc and not desc.startswith('---'):
                out.setdefault(cid, desc)
    return out


def _parse_vfx_sound_cues(project: Path) -> dict[str, str]:
    """Extract sound/impact hints from VFX-*.md in 02_bible and 03_conti."""
    out: dict[str, str] = {}
    for folder in (project / '02_bible', project / '03_conti'):
        if not folder.is_dir():
            continue
        for vf in sorted(folder.glob('VFX-*.md')):
            vid = _base_id(vf.stem)
            txt = vf.read_text(encoding='utf-8', errors='ignore')
            m_snd = re.search(r'(?:sound|sfx|audio|효과음|사운드|타격음)\s*[:：]\s*(.+)', txt, re.I)
            if m_snd:
                out[vid] = m_snd.group(1).strip()
            else:
                desc = _extract_md_section(txt, 'sound') or _extract_md_section(txt, 'sfx')
                if desc:
                    out[vid] = desc
    return out


def _parse_music_rhythm_cues(project: Path) -> dict[str, Any]:
    """Harvest BPM / tempo_groove / sync points from MSC-*.map.json and cue-sheet.json (for rhythm guidance only, never BGM generation)."""
    bpm: int | float | str | None = None
    groove = ''
    sync_points: list[dict[str, Any]] = []
    cut_hints: dict[str, str] = {}
    for msc_file in sorted((project / '02_bible').glob('MSC-*.map.json')) if (project / '02_bible').is_dir() else ():
        msc = _read_json(msc_file) or {}
        for cue in msc.get('cues') or []:
            if not isinstance(cue, dict):
                continue
            tb_raw = cue.get('tempo_bpm') if cue.get('tempo_bpm') is not None else cue.get('bpm')
            tb_label: int | float | str | None = None
            if isinstance(tb_raw, (int, float)) and not isinstance(tb_raw, bool):
                tb_label = tb_raw
            elif isinstance(tb_raw, list) and len(tb_raw) == 2 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in tb_raw):
                tb_label = f'{tb_raw[0]}-{tb_raw[1]}'
            elif isinstance(tb_raw, list) and len(tb_raw) == 1 and isinstance(tb_raw[0], (int, float)):
                tb_label = tb_raw[0]
            if tb_label is not None and bpm is None:
                bpm = tb_label
            if not groove and (cue.get('tempo_groove') or cue.get('feel') or cue.get('groove')):
                groove = str(cue.get('tempo_groove') or cue.get('feel') or cue.get('groove')).strip()
            scope = cue.get('scope') if isinstance(cue.get('scope'), dict) else {}
            cue_cuts = cue.get('cuts') or scope.get('cuts') or []
            dens = cue.get('density') or ('curved density' if cue.get('density_curve') else '')
            eng = cue.get('energy') or ('dynamic intensity' if cue.get('intensity_curve') else '')
            for c_id in cue_cuts:
                hint_bits = [f"{tb_label} BPM" if tb_label is not None else '', str(dens), str(eng)]
                h_str = ', '.join(x for x in hint_bits if x)
                if h_str:
                    cut_hints[_base_id(c_id)] = h_str
            for sp in cue.get('sync_points') or []:
                if isinstance(sp, dict):
                    sync_points.append(sp)
    cs = _read_json(project / 'cue-sheet.json') or {}
    for cue in cs.get('cues') or []:
        if not isinstance(cue, dict):
            continue
        if cue.get('tempo_groove') and not groove:
            groove = str(cue['tempo_groove']).strip()
        if isinstance(cue.get('sync_point_s'), (int, float)):
            sync_points.append({'t_s': float(cue['sync_point_s']), 'label': str(cue.get('label') or cue.get('id') or 'sync')})
    return {'bpm': bpm, 'groove': groove, 'sync_points': sync_points, 'cut_hints': cut_hints}


def _read_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def _base_id(val: Any) -> str:
    return str(val or '').split('@', 1)[0].split('#', 1)[0].split('(', 1)[0].strip()


def _split_list(val: Any) -> list[str]:
    if isinstance(val, list):
        return [str(v).strip() for v in val if str(v).strip()]
    out = []
    for item in str(val or '').split(';'):
        s = item.strip()
        if s and _base_id(s).lower() not in ('none', 'n/a', 'tbd', '-'):
            out.append(s)
    return out


def _extract_md_section(text: str, heading: str) -> str:
    m = re.search(rf'^##\s+{re.escape(heading)}\s*\n+(.+?)(?=\n##\s|\Z)', text or '', re.M | re.S | re.I)
    if not m:
        return ''
    lines = [
        ln.strip() for ln in m.group(1).splitlines()
        if ln.strip() and not ln.strip().startswith(('>', '<!--', '```'))
    ]
    return ' '.join(lines).strip()


def _extract_dnt_intent(text: str) -> str:
    direct = _extract_md_section(text, 'intent') or _extract_md_section(text, '연출 의도')
    if direct:
        return direct
    if not (text or '').strip():
        return ''
    parts: list[str] = []
    for sec in re.split(r'^##\s+', text, flags=re.M)[1:]:
        head = sec.splitlines()[0].strip() if sec.splitlines() else ''
        if head.lower() == 'visual_progression':
            continue
        for ln in sec.splitlines()[1:]:
            m = re.match(r'^\s*[1-6]\.\s*[^:：]+[:：]\s*(.+)$', ln)
            if m:
                val = m.group(1).strip()
                if val and not val.startswith('('):
                    parts.append(val)
    return ' '.join(parts).strip()


_PRODUCTION_PREFIX_RE = re.compile(
    r'^\s*(?:\[[A-Z0-9][^\]]*\]\s*|(?:신규\s*생성|재사용(?:\s*v\d+)?)\s*GEN-\d+\s*:\s*|서사보강[^:]*:\s*|AFP-\d+\s*\([^)]*\)\s*:\s*)+'
)
_RULE_ID_RE = re.compile(r'^(?:SND|MSC|LCM|MKP)-', re.I)


def _cut_prose(text: Any) -> str:
    """보드·콘티 메모에서 제작용 접두어(유닛 ID, 재사용 표기)를 뗀다."""
    return _PRODUCTION_PREFIX_RE.sub('', str(text or '')).strip()


def _subject_particle(word: str) -> str:
    last = word[-1:] if word else ''
    return '이' if '가' <= last <= '힣' and (ord(last) - 0xAC00) % 28 else '가'


def _strip_internal_ids(text: str) -> str:
    cleaned = _ID_RE.sub('', text or '')
    cleaned = _EMPTY_PAREN_RE.sub('', cleaned)
    cleaned = re.sub(r'\(\s*~\s*([^)]+)\)', r'(\1)', cleaned)
    cleaned = re.sub(r'[ \t]{2,}', ' ', cleaned)
    cleaned = re.sub(r'\s+([,.;:!?])', r'\1', cleaned)
    return cleaned.strip()


def _sanitize_non_dialogue_quotes(text: str) -> str:
    return (text or '').translate(_NON_DIALOGUE_QUOTE_TRANS)


def _clean_entity_label(raw_title: str, fallback: str) -> str:
    # Prefer explicit English parenthetical name (e.g. "서연 (Seoyeon)" -> "Seoyeon") for English prompts.
    m_en = re.search(r'\(([A-Za-z][A-Za-z0-9 _\-\']{1,40})\)', raw_title or '')
    if m_en:
        return m_en.group(1).strip()
    label = raw_title.split('(')[0].split('—')[0].strip()
    label = re.sub(r'^CHR-\d+\s*[—:\-]?\s*', '', label).strip()
    return label or fallback


def extract_clean_character_anchor(chr_markdown: str, wrd_markdown: str | None = None) -> str:
    """Extract clean character anchor text, preferring English (`## anchor_en`/`## prompt_en`) when present."""
    anchor = _extract_md_section(chr_markdown, 'anchor_en') or _extract_md_section(chr_markdown, 'anchor')
    if not anchor:
        body_lines = [
            ln.strip() for ln in (chr_markdown or '').splitlines()
            if ln.strip() and not ln.strip().startswith(('#', '>', '<!--', '```', '-'))
        ]
        anchor = ' '.join(body_lines).strip()
    anchor = strip_bible_meta(anchor)
    if wrd_markdown:
        outfit = (
            _extract_md_section(wrd_markdown, 'prompt_en')
            or _extract_md_section(wrd_markdown, 'anchor_en')
            or _extract_md_section(wrd_markdown, 'prompt')
            or _extract_md_section(wrd_markdown, 'anchor')
            or _extract_md_section(wrd_markdown, 'outfit')
        )
        if outfit:
            outfit = strip_bible_meta(outfit)
            if outfit.lower() not in anchor.lower():
                anchor = f'{anchor.rstrip(".")}. {outfit.rstrip(".")}.' if anchor else outfit
    return re.sub(r'\s{2,}', ' ', anchor).strip()


def _parse_screenplay(scr_path: Path) -> tuple[dict[str, dict[str, Any]], dict[int, str]]:
    """Parse dialogue lines (with optional bullets & `전달 메타:`) and `[컷 N | ...]` action prose."""
    if not scr_path.is_file():
        return {}, {}
    raw = scr_path.read_text(encoding='utf-8', errors='ignore')
    lines_out: dict[str, dict[str, Any]] = {}
    cut_actions: dict[int, str] = {}

    cur_cut: int | None = None
    cur_actions: list[str] = []
    seen_cuts: set[int] = set()
    repeated_cuts: set[int] = set()
    last_did: str | None = None
    in_dialogue = False

    def _flush_cut() -> None:
        if cur_cut is not None and cur_actions:
            joined = ' '.join(a.strip() for a in cur_actions if a.strip())
            joined = re.sub(r'\*\*(.+?)\*\*', r'\1', joined)
            joined = re.sub(r'`([^`]+)`', r'\1', joined)
            joined = re.sub(r'\s*\([^)]*(?:CHR|PRP|SP)-\d+[^)]*\)', '', joined)
            joined = re.sub(r'\s{2,}', ' ', joined).strip()
            if joined:
                cut_actions[cur_cut] = joined

    for ln in raw.splitlines():
        s = ln.strip()
        if s.startswith(('## ', '---')):
            _flush_cut()
            cur_cut, cur_actions, last_did, in_dialogue = None, [], None, False
            continue
        m_cut = _CUT_HEADER_RE.match(s)
        if m_cut:
            _flush_cut()
            cur_cut = int(m_cut.group(1))
            if cur_cut in seen_cuts:
                repeated_cuts.add(cur_cut)
            seen_cuts.add(cur_cut)
            cur_actions = []
            last_did = None
            in_dialogue = False
            continue
        m_meta = _DELIVERY_META_RE.match(s)
        if m_meta and last_did and last_did in lines_out:
            parts = [p.strip() for p in re.split(r'[|/]', m_meta.group(1)) if p.strip()]
            if parts and parts[0]:
                lines_out[last_did]['speaker'] = _base_id(parts[0])
            if len(parts) >= 2 and parts[1] and not _HANGUL_RE.search(parts[1]):
                lines_out[last_did]['delivery'] = parts[1]
            low_parts = {p.lower() for p in parts}
            if low_parts & {'오프', 'offscreen', 'off'}:
                lines_out[last_did]['onscreen'] = False
            elif low_parts & {'온', 'onscreen', 'on'}:
                lines_out[last_did]['onscreen'] = True
            # Keep raw SCR line verbatim so prompt_lint L2 matches index_lint.LINES exactly
            if lines_out[last_did].get('raw_text'):
                lines_out[last_did]['text'] = lines_out[last_did]['raw_text']
            continue
        m_d = _SCR_RAW_LINE_RE.match(s)
        if m_d:
            did = m_d.group(1).strip()
            raw_text = m_d.group(2).strip().strip('"“”「」')
            spk = ''
            text = raw_text
            m_spk = _SCR_SPK_PREFIX_RE.match(raw_text)
            if m_spk and not any(ch in m_spk.group(1) for ch in ('.', '!', '?', ',', '…')):
                spk = m_spk.group(1).strip()
                text = m_spk.group(2).strip().strip('"“”「」')
            if text:
                lines_out[did] = {'speaker': spk, 'text': text, 'raw_text': raw_text}
                last_did = did
                in_dialogue = True
            continue
        if s.startswith(('의도:', '서브텍스트:')):
            in_dialogue = True
            continue
        if cur_cut is not None and not in_dialogue and s:
            cur_actions.append(s)

    _flush_cut()
    for number in repeated_cuts:
        cut_actions.pop(number, None)
    return lines_out, cut_actions


def _parse_conti_files(project: Path) -> dict[str, Any]:
    conti_dir = project / '03_conti'
    cams: dict[str, str] = {}
    lgts: dict[str, str] = {}
    cnt_by_cut: dict[str, dict[str, str]] = {}
    cty_axis_notes = ''
    cty_by_cut: dict[str, dict[str, str]] = {}
    look_txt = ''
    dnt_txt = ''

    if not conti_dir.is_dir():
        return {'cams': cams, 'lgts': lgts, 'cnt_by_cut': cnt_by_cut, 'cty_axis_notes': cty_axis_notes, 'cty_by_cut': cty_by_cut, 'look': look_txt, 'dnt': dnt_txt}

    for cf in sorted((*conti_dir.glob('CAM-*.md'), *conti_dir.glob('CAM-LGT-LOOK*.md'))):
        cid = cf.stem
        txt = cf.read_text(encoding='utf-8', errors='ignore')
        m = re.search(r'카메라\s*셋업\s*:\s*(.+)', txt)
        if m:
            cams[cid] = m.group(1).strip()
        else:
            body = [ln.lstrip('- ').strip() for ln in txt.splitlines() if ln.strip() and not ln.startswith('#')]
            if body:
                cams[cid] = ' '.join(body)

    for lf in sorted((*conti_dir.glob('LGT-*.md'), *conti_dir.glob('CAM-LGT-LOOK*.md'))):
        lid = lf.stem
        txt = lf.read_text(encoding='utf-8', errors='ignore')
        body = [ln.lstrip('- ').strip() for ln in txt.splitlines() if ln.strip() and not ln.startswith('#')]
        if body:
            lgts[lid] = ' '.join(body)

    look_files = sorted((*conti_dir.glob('LOOK-*.md'), *conti_dir.glob('CAM-LGT-LOOK*.md')))
    if look_files:
        txt = look_files[0].read_text(encoding='utf-8', errors='ignore')
        body = [ln.lstrip('- ').strip() for ln in txt.splitlines() if ln.strip() and not ln.startswith('#') and '정본:' not in ln]
        look_txt = ' '.join(body).strip()

    dnt_path = conti_dir / 'DNT.md'
    if dnt_path.is_file():
        txt = dnt_path.read_text(encoding='utf-8', errors='ignore')
        dnt_txt = _extract_dnt_intent(txt)

    cnt_path = conti_dir / 'CNT.md'
    if cnt_path.is_file():
        raw = cnt_path.read_text(encoding='utf-8', errors='ignore')
        cur: str | None = None
        for ln in raw.splitlines():
            m = re.match(r'^#{2,3}\s+(S\d+-C\d+)\s*$', ln.strip())
            if m:
                cur = m.group(1)
                cnt_by_cut[cur] = {}
                continue
            if cur is None:
                continue
            m_body = re.match(r'^\s*-\s*내용\s*:\s*(.+)$', ln)
            if m_body:
                cnt_by_cut[cur]['content'] = m_body.group(1).strip()
            m_mv = re.search(r'camera_move\s*:\s*([a-zA-Z0-9_\-\s]+)', ln)
            if m_mv:
                cnt_by_cut[cur]['camera_move'] = m_mv.group(1).strip()
            m_act = re.search(r'연기·연출\s*:\s*([^|\n]+)', ln)
            if m_act:
                cnt_by_cut[cur]['note'] = m_act.group(1).strip()

    cty_path = conti_dir / 'CTY.md'
    if cty_path.is_file():
        raw = cty_path.read_text(encoding='utf-8', errors='ignore')
        cty_axis_notes = _extract_md_section(raw, '축')
        cur = None
        in_state = False
        for ln in raw.splitlines():
            s = ln.strip()
            m = re.match(r'^##\s+(S\d+-C\d+)\s*$', s)
            if m:
                cur = m.group(1)
                cty_by_cut[cur] = {}
                in_state = False
                continue
            if cur is None:
                continue
            if s.startswith('### 진입·이탈 상태'):
                in_state = True
                continue
            if s.startswith('### '):
                in_state = False
                continue
            if in_state and s:
                cty_by_cut[cur]['state'] = s

    return {
        'cams': cams,
        'lgts': lgts,
        'cnt_by_cut': cnt_by_cut,
        'cty_axis_notes': cty_axis_notes,
        'cty_by_cut': cty_by_cut,
        'look': look_txt,
        'dnt': dnt_txt,
    }


def _load_ledger_pins(project: Path) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    """Load current ledger pins indexed by artifact ID, relative path, and REF-* subset."""
    ledger = _read_json(project / 'ledger.json') or {}
    pins_by_id: dict[str, dict[str, Any]] = {}
    pins_by_path: dict[str, dict[str, Any]] = {}
    refs: dict[str, dict[str, Any]] = {}
    for aid, versions in (ledger.get('artifacts') or {}).items():
        if not isinstance(versions, list) or not versions:
            continue
        cur = [v for v in versions if isinstance(v, dict) and v.get('status') == 'current']
        if not cur:
            continue
        latest = cur[-1]
        ver = latest.get('version')
        rel_path = str(latest.get('path') or '').strip()
        sha = str(latest.get('sha256') or '').strip()
        pin_str = f'{aid}@v{ver}'
        meta = {'id': str(aid), 'pin': pin_str, 'asset': pin_str, 'path': rel_path, 'version': ver, 'sha256': sha}
        pins_by_id[str(aid)] = meta
        if rel_path:
            pins_by_path[rel_path] = meta
        if str(aid).startswith('REF-') and rel_path and (project / rel_path).is_file():
            eff_sha = sha
            if not eff_sha:
                import hashlib  # noqa: PLC0415
                eff_sha = hashlib.sha256((project / rel_path).read_bytes()).hexdigest()
            refs[str(aid)] = {'asset': pin_str, 'path': rel_path, 'version': ver, 'sha256': eff_sha}
    return pins_by_id, pins_by_path, refs


def _load_ledger_refs(project: Path) -> dict[str, dict[str, Any]]:
    _, _, refs = _load_ledger_pins(project)
    return refs


def _parse_wardrobes(bible_dir: Path) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    if not bible_dir.is_dir():
        return out
    for wf in sorted(bible_dir.glob('WRD-*.md')):
        wid = wf.stem
        txt = wf.read_text(encoding='utf-8', errors='ignore')
        prompt = (
            _extract_md_section(txt, 'prompt_en')
            or _extract_md_section(txt, 'anchor_en')
            or _extract_md_section(txt, 'prompt')
            or _extract_md_section(txt, 'anchor')
            or _extract_md_section(txt, 'outfit')
        )
        m_chr = re.search(r'(CHR-\d+)', txt)
        chr_id = m_chr.group(1) if m_chr else ''
        if not chr_id:
            m_stem = re.fullmatch(r'WRD-(\d+)[a-z]?', wid)
            if m_stem:
                chr_id = f'CHR-{m_stem.group(1)}'
        if prompt:
            out[wid] = {
                'chr_id': chr_id,
                'prompt': strip_bible_meta(prompt),
            }
    return out


def _parse_dialogue_text_col(row: dict[str, Any]) -> dict[str, str]:
    raw = str(row.get('dialogue_text') or '').strip()
    if not raw or not raw.startswith('{'):
        return {}
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            return {str(k): str(v) for k, v in parsed.items() if v}
    except json.JSONDecodeError:
        pass
    return {}


def _parse_end_state_col(row: dict[str, Any]) -> dict[str, Any] | None:
    raw = str(row.get('end_state') or '').strip()
    if not raw or not raw.startswith('{'):
        return None
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        return None


def _dialogue_ids(row: dict[str, Any]) -> list[str]:
    raw = str(row.get('dialogue') or '').strip()
    if not raw or raw.lower() in ('none', 'n/a', '-', 'false'):
        return []
    return list(dict.fromkeys(re.findall(r'D\d+', raw)))


def _active_lcut_ids(row: dict[str, Any]) -> list[str]:
    links = str(row.get('links') or row.get('audio_links') or '')
    return re.findall(r'lcut:(D\d+)>', links, re.I)


def group_cuts_into_gens(
    board_rows: list[dict[str, Any]],
    *,
    max_duration_s: float = 15.0,
    max_images: int = 6,
    max_audio: int = 2,
    max_videos: int = 2,
    screenplay_lines: dict[str, dict[str, Any]] | None = None,
    cut_decisions: dict[str, dict[str, Any]] | None = None,
    max_cuts_per_r2v: int = 0,
) -> list[list[dict[str, Any]]]:
    """Group consecutive board cuts into GEN batches without splitting active Dnnn spans or exceeding caps."""
    eligible = [
        r for r in board_rows
        if (r.get('cut') or '').strip() and str(r.get('render_mode') or '').strip().lower() not in _SKIP_RENDER_MODES
    ]
    if not eligible:
        return []

    def _row_dur(r: dict[str, Any]) -> float:
        try:
            return max(0.0, float(r.get('t_end') or 0) - float(r.get('t_start') or 0))
        except (TypeError, ValueError):
            return 0.0

    def _img_keys(rows: list[dict[str, Any]]) -> set[str]:
        keys: set[str] = set()
        for r in rows:
            for c in _split_list(r.get('characters_visible')):
                keys.add(_base_id(c))
            for loc in _split_list(r.get('location')):
                b = _base_id(loc)
                if b.startswith('LOC') or b.startswith('SET') or not b.startswith('ENV'):
                    keys.add(b)
        return {k for k in keys if k}

    def _aud_keys(rows: list[dict[str, Any]]) -> set[str]:
        keys: set[str] = set()
        for r in rows:
            if str(r.get('cut_audio_path') or 'native').lower() == 'native':
                v = _base_id(r.get('voice_ref'))
                if v and v.lower() not in ('none', 'n/a', 'tbd', '-'):
                    keys.add(v)
                elif str(r.get('has_speech') or '').lower() == 'true' or _dialogue_ids(r):
                    for sp in _split_list(r.get('speakers_onscreen')):
                        bs = _base_id(sp)
                        if bs and bs.lower() not in ('none', 'n/a', 'tbd', '-'):
                            keys.add(bs)
                mus_tok = _base_id(r.get('music_ref') or '')
                if mus_tok and mus_tok.startswith('REF-MUS-'):
                    keys.add(mus_tok)
        return {k for k in keys if k}

    decs = cut_decisions or {}
    groups: list[list[dict[str, Any]]] = []
    cur: list[dict[str, Any]] = []
    for row in eligible:
        cut_id = str(row.get('cut') or '').strip()
        row_dec = decs.get(cut_id) or {}
        if not cur:
            cur = [row]
            continue
        prev = cur[-1]
        prev_cut_id = str(prev.get('cut') or '').strip()
        prev_dec = decs.get(prev_cut_id) or {}
        cand = cur + [row]
        cand_dur = sum(_row_dur(r) for r in cand)
        prev_d = set(_dialogue_ids(prev))
        row_d = set(_dialogue_ids(row))
        shared_dialogue = bool(prev_d & row_d) or bool(set(_active_lcut_ids(prev)) & row_d)
        prev_loc = {_base_id(x) for x in _split_list(prev.get('location'))}
        row_loc = {_base_id(x) for x in _split_list(row.get('location'))}
        prev_scene = str(prev.get('scene') or '').strip()
        row_scene = str(row.get('scene') or '').strip()
        scene_break = bool(prev_scene and row_scene and prev_scene != row_scene)
        loc_break = bool(prev_loc and row_loc and not (prev_loc & row_loc))

        # Paradigm isolation & single-LOC purity on multishot r2v
        isolated_break = bool(prev_dec.get('isolate_packet') or row_dec.get('isolate_packet'))
        paradigm_break = bool(prev_dec.get('paradigm') and row_dec.get('paradigm') and prev_dec.get('paradigm') != row_dec.get('paradigm'))
        r2v_loc_purity = bool(row_dec.get('paradigm') == 'r2v' and prev_dec.get('paradigm') == 'r2v' and loc_break)
        r2v_cut_cap = bool(max_cuts_per_r2v > 0 and row_dec.get('paradigm') == 'r2v' and len(cand) > max_cuts_per_r2v)

        exceeds_dur = max_duration_s > 0 and cand_dur > max_duration_s + 1e-6
        exceeds_img = max_images > 0 and len(_img_keys(cand)) > max_images
        exceeds_aud = max_audio > 0 and len(_aud_keys(cand)) > max_audio
        vid_keys = {
            _base_id(mv)
            for r in cand
            for col_v in ('motion_ref', 'mocap')
            for mv in _split_list(r.get(col_v))
            if _base_id(mv) and (col_v == 'motion_ref' or not _base_id(mv).startswith('MOC-'))
        }
        exceeds_vid = max_videos > 0 and len(vid_keys) > max_videos

        if (isolated_break or paradigm_break or r2v_loc_purity or r2v_cut_cap or exceeds_dur or exceeds_img or exceeds_aud or exceeds_vid or (scene_break and loc_break)) and not (shared_dialogue and not exceeds_dur):
            groups.append(cur)
            cur = [row]
        else:
            cur.append(row)
    if cur:
        groups.append(cur)
    return groups


def _harvest_sources(project: Path) -> dict[str, Any]:
    brief = _read_json(project / '00_brief/direction-brief.json') or {}
    gpr = _read_json(project / '00_brief/GPR.json') or {}
    dir_vpr = _read_json(project / '00_brief/DIR/video-prompt-engineer.json') or {}
    dplan = _read_json(project / '02_bible/DIRECTING_PLAN.json') or {}
    header = _read_json(project / '04_board/index-header.json') or {}
    dir_packet = _read_json(project / '04_board/direction/direction-packet-v1.json')
    sonic_compile = _read_json(project / '04_board/direction/sonic-dramaturgy-compile.json')
    cty = _read_json(project / '02_bible/CTY.json') or {}

    scr_lines, scr_cut_actions = _parse_screenplay(project / '01_story/SCR.md')
    conti = _parse_conti_files(project)
    pins_by_id, pins_by_path, ledger_refs = _load_ledger_pins(project)

    bible_dir = project / '02_bible'
    wardrobes = _parse_wardrobes(bible_dir)
    characters: dict[str, dict[str, str]] = {}
    if bible_dir.is_dir():
        for cf in sorted(bible_dir.glob('CHR-*.md')):
            parts = cf.stem.split('-')
            cid = f'{parts[0]}-{parts[1]}' if len(parts) >= 2 else cf.stem
            txt = cf.read_text(encoding='utf-8', errors='ignore')
            m_title = re.search(r'^#\s+(?:CHR-\d+\s*[—:\-]?\s*)?(.+)$', txt, re.M)
            raw_title = m_title.group(1) if m_title else cid
            label = _clean_entity_label(raw_title, cid)
            label_ko = re.sub(r'^CHR-\d+\s*[—:\-]?\s*', '', raw_title.split('(')[0].split('—')[0]).strip() or label
            anchor = extract_clean_character_anchor(txt, None)
            characters[cid] = {'label': label, 'label_ko': label_ko, 'anchor': anchor}

    locations: dict[str, str] = {}
    if bible_dir.is_dir():
        for lf in sorted(bible_dir.glob('LOC-*.md')):
            lid = '-'.join(lf.stem.split('-')[:2])
            txt = lf.read_text(encoding='utf-8', errors='ignore')
            desc = (
                _extract_md_section(txt, 'anchor_en')
                or _extract_md_section(txt, 'prompt_en')
                or _extract_md_section(txt, 'anchor')
                or _extract_md_section(txt, 'prompt')
                or _extract_md_section(txt, 'description')
            )
            if not desc:
                lines = [ln.lstrip('- ').strip() for ln in txt.splitlines() if ln.strip() and not ln.startswith('#')]
                desc = ' '.join(lines[:2])
            locations[lid] = desc

    look_txt = (bible_dir / 'LOOK.md').read_text(encoding='utf-8', errors='ignore') if (bible_dir / 'LOOK.md').is_file() else ''
    lookdev = _read_json(bible_dir / 'LOOKDEV.json') if (bible_dir / 'LOOKDEV.json').is_file() else None
    anim2d_bible = _read_json(bible_dir / 'ANIM2D_BIBLE.json') if (bible_dir / 'ANIM2D_BIBLE.json').is_file() else None
    dnt_txt = (bible_dir / 'DNT.md').read_text(encoding='utf-8', errors='ignore') if (bible_dir / 'DNT.md').is_file() else ''
    wld_txt = (bible_dir / 'WLD.md').read_text(encoding='utf-8', errors='ignore') if (bible_dir / 'WLD.md').is_file() else ''
    snd_txt = (bible_dir / 'SND.md').read_text(encoding='utf-8', errors='ignore') if (bible_dir / 'SND.md').is_file() else ''
    snd_cues = _parse_snd_cues(snd_txt)
    vfx_sound_cues = _parse_vfx_sound_cues(project)
    music_rhythm = _parse_music_rhythm_cues(project)

    diegetic_clauses: list[str] = []
    for msc_file in sorted((*project.rglob('MSC-*.compile.json'), *project.rglob('MSC-*.map.json'))):
        msc = _read_json(msc_file) or {}
        for nc in msc.get('native_clauses') or []:
            if isinstance(nc, dict) and nc.get('mode') == 'diegetic' and nc.get('clause'):
                cl = str(nc['clause']).strip()
                if cl not in diegetic_clauses:
                    diegetic_clauses.append(cl)

    board_rows: list[dict[str, Any]] = []
    board_path = project / '04_board/index.csv'
    if board_path.is_file():
        with board_path.open(newline='', encoding='utf-8-sig') as f:
            board_rows = [r for r in csv.DictReader(f) if (r.get('cut') or '').strip()]

    # Auto-discover character voice reference assets on disk (bible/sheet/extracted/season/VOC)
    # so any available character voice asset is ALWAYS bound for vocal consistency.
    discovered_voices: dict[str, dict[str, Any]] = {}
    try:
        import voice_design_compiler as _vdc_pa  # noqa: PLC0415

        discovered_voices = _vdc_pa.discover_character_voice_assets(project)
        for _cid_v, _vmeta in discovered_voices.items():
            _rid = _vmeta['ref_id']
            if _rid not in ledger_refs:
                ledger_refs[_rid] = {
                    'asset': f'{_rid}@v1',
                    'pin': f'{_rid}@v1',
                    'path': _vmeta['path'],
                    'sha256': _vmeta['sha256'],
                    'source': _vmeta['source'],
                }
            if _rid not in pins_by_id:
                pins_by_id[_rid] = {
                    'pin': f'{_rid}@v1',
                    'path': _vmeta['path'],
                    'sha256': _vmeta['sha256'],
                }
    except Exception:
        discovered_voices = {}

    return {
        'brief': brief,
        'gpr': gpr,
        'dir_vpr': dir_vpr,
        'dplan': dplan,
        'header': header,
        'dir_packet': dir_packet,
        'sonic_compile': sonic_compile,
        'cty': cty,
        'conti': conti,
        'ledger_refs': ledger_refs,
        'pins_by_id': pins_by_id,
        'pins_by_path': pins_by_path,
        'discovered_voices': discovered_voices,
        'scr_lines': scr_lines,
        'scr_cut_actions': scr_cut_actions,
        'scene_direction': (_read_json(project / '06_prompt/scene-direction.json') or {}).get('cuts') or {},
        'acting_plan': _read_json(project / '06_prompt/acting-plan-v1.json'),
        'content_warnings': [],
        'characters': characters,
        'wardrobes': wardrobes,
        'locations': locations,
        'look': _extract_md_section(look_txt, 'anchor_en') or _extract_md_section(look_txt, 'anchor') or conti['look'] or _strip_internal_ids(look_txt[:240]),
        'lookdev': lookdev if isinstance(lookdev, dict) else None,
        'anim2d_bible': anim2d_bible if isinstance(anim2d_bible, dict) else None,
        'dnt': _extract_dnt_intent(dnt_txt) or conti['dnt'] or _strip_internal_ids(dnt_txt[:240]),
        'wld_forbidden': _extract_md_section(wld_txt, 'forbidden'),
        'snd_summary': _strip_internal_ids(_extract_md_section(snd_txt, 'ambience')[:180]),
        'snd_cues': snd_cues,
        'vfx_sound_cues': vfx_sound_cues,
        'music_rhythm': music_rhythm,
        'diegetic_clauses': diegetic_clauses,
        'board_rows': board_rows,
    }


def _dplan_beat_map(dplan: dict[str, Any]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for b in dplan.get('beats') or []:
        if not isinstance(b, dict):
            continue
        for c in b.get('cuts') or []:
            out[str(c)] = b
        if b.get('cut'):
            out[str(b['cut'])] = b
    return out


def _render_fixed_blocks(sources: dict[str, Any], aspect: str, audio_path: str, prompt_language: str = 'en') -> dict[str, str]:
    """Render invariant English B1/B2/B3/B4/B6/B7 blocks for video generation prompts."""
    del prompt_language  # Unconditional English for all video generation prompts
    look = _sanitize_non_dialogue_quotes(_strip_internal_ids(sources['look']))
    gpr = sources.get('gpr') if isinstance(sources.get('gpr'), dict) else {}
    route = str(gpr.get('route') or '')
    axes = gpr.get('axes') if isinstance(gpr.get('axes'), dict) else {}
    mf_vals = [str(v) for v in ((axes.get('medium_family') or {}).get('values') or [])]
    st_vals = [str(v) for v in ((axes.get('anim_style') or {}).get('values') or [])]
    lookdev = sources.get('lookdev') if isinstance(sources.get('lookdev'), dict) else None
    anim2d_bible = sources.get('anim2d_bible') if isinstance(sources.get('anim2d_bible'), dict) else None
    is_anim_3d = route == 'R-ANIM-3D' or 'anim_3d' in mf_vals or (lookdev is not None and lookdev.get('schema') == 'anim3d-lookdev/1')
    is_anim_2d = (not is_anim_3d) and (route == 'R-ANIM-2D' or 'anim_2d' in mf_vals or (anim2d_bible is not None and anim2d_bible.get('schema') == 'anim2d-bible/1'))
    orient = 'vertical ' if aspect.strip() in ('9:16', '4:5', '3:4', '2:3') else ('square ' if aspect.strip() == '1:1' else ('widescreen ' if aspect.strip() in ('16:9', '2.39:1', '21:9', '1.85:1') else ''))
    if is_anim_3d:
        style_lock = ''
        rig_note = ''
        neg_extra_3d: list[str] = []
        if lookdev:
            style_lock = str(lookdev.get('render_style_lock_en') or '').strip()
            rig = lookdev.get('three_point_rig') if isinstance(lookdev.get('three_point_rig'), dict) else {}
            mats = lookdev.get('materials') if isinstance(lookdev.get('materials'), dict) else {}
            rig_bits = [f"{k}: {rig[k]}" for k in ('key', 'fill', 'rim') if str(rig.get(k) or '').strip()]
            mat_bits = [f"{k}: {mats[k]}" for k in ('skin', 'hair', 'cloth', 'environment') if str(mats.get(k) or '').strip()]
            if rig_bits:
                rig_note += ' Three-point lighting: ' + '; '.join(rig_bits) + '.'
            if mat_bits:
                rig_note += ' Shader materials: ' + '; '.join(mat_bits[:2]) + '.'
            neg_extra_3d = [str(x).strip() for x in (lookdev.get('negative_locks') or []) if str(x).strip()]
        if not style_lock:
            try:
                import anim3d_lookdev as _a3d  # noqa: PLC0415
                style_lock = _a3d.resolve_style_lock(st_vals[0] if st_vals else None, language='en')
            except Exception:
                style_lock = 'Stylized 3D CGI animation, coherent three-point lighting rig, consistent PBR/stylized shader materials.'
        look_3d = '' if (look and (_HANGUL_RE.search(look) or look.strip() in style_lock or style_lock.strip() in look)) else look
        b1 = f'{aspect} {orient}{style_lock} 24fps smooth 3D keyframe motion, coherent three-point lighting rig and consistent shader materials.{rig_note} {look_3d or "Maintain consistent 3D models, materials, and palette throughout."}'.strip()
        b2_base = _sanitize_non_dialogue_quotes(_strip_internal_ids(sources['dnt'])) or 'Advance emotion through breath, gaze, posture, and concrete physical action.'
        extra_b7_locks = neg_extra_3d
    elif is_anim_2d:
        style_lock_2d = ''
        timing_2d = 'on twos'
        line_note_2d = ''
        neg_extra_2d: list[str] = []
        if anim2d_bible:
            style_lock_2d = str(anim2d_bible.get('render_style_lock_en') or '').strip()
            timing_2d = str(anim2d_bible.get('timing_default') or 'on twos').replace('_', ' ')
            lw = str(anim2d_bible.get('linework_rule') or '').strip()
            cc = anim2d_bible.get('color_chart') if isinstance(anim2d_bible.get('color_chart'), dict) else {}
            if lw:
                line_note_2d += f' Linework: {lw}.'
            sh_t = str(cc.get('shadow_tint') or '').strip()
            if sh_t:
                line_note_2d += f' Shadow tint: {sh_t}.'
            neg_extra_2d = [str(x).strip() for x in (anim2d_bible.get('negative_locks') or []) if str(x).strip()]
        if not style_lock_2d:
            try:
                import anim2d_bible as _a2d  # noqa: PLC0415
                pid_2d, pr_2d = _a2d.resolve_preset(st_vals[0] if st_vals else None)
                style_lock_2d = pr_2d['render_style_lock_en']
                timing_2d = str(pr_2d.get('timing_default') or timing_2d).replace('_', ' ')
                if not neg_extra_2d:
                    neg_extra_2d = [str(x).strip() for x in (pr_2d.get('negative_locks') or []) if str(x).strip()]
            except Exception:
                style_lock_2d = 'Classic theatrical 2D hand-drawn cel animation, crisp consistent ink linework, cohesive cel shading.'
        look_2d = '' if (look and (_HANGUL_RE.search(look) or look.strip() in style_lock_2d or style_lock_2d.strip() in look)) else look
        has_dialogue_2d = any(
            str(r.get('has_speech') or '').lower() == 'true' or bool(_dialogue_ids(r))
            for r in (sources.get('board_rows') or [])
        )
        lip_note_en = ' 2D lip-sync: use clean 3-shape mouth flaps without 3D facial morphing.' if has_dialogue_2d else ''
        b1 = f'{aspect} {orient}{style_lock_2d} Stepped 2D timing ({timing_2d}).{line_note_2d}{lip_note_en} {look_2d or "Coherent linework and palette throughout."}'.strip()
        b2_base = _sanitize_non_dialogue_quotes(_strip_internal_ids(sources['dnt'])) or 'Advance emotion through breath, gaze, posture, and concrete physical action.'
        extra_b7_locks = neg_extra_2d
    else:
        b1 = f'{aspect} {orient}cinematic live-action, 24fps natural motion blur, fine film grain, realistic skin texture. {look or "Coherent lighting and palette throughout."}'
        b2_base = _sanitize_non_dialogue_quotes(_strip_internal_ids(sources['dnt'])) or 'Advance emotion through breath, gaze, posture, and concrete physical action.'
        extra_b7_locks = []

    # Keep B3 invariant across all GENs (L5 baseline) and include canonical CHR + WRD sentences verbatim (RP2/RP7)
    wrd_by_chr: dict[str, list[str]] = {}
    for wid, winfo in sorted(sources['wardrobes'].items()):
        if winfo.get('chr_id') and winfo.get('prompt'):
            wrd_by_chr.setdefault(winfo['chr_id'], []).append(_sanitize_non_dialogue_quotes(winfo['prompt']).strip())
    b3_lines = []
    for cid, info in sorted(sources['characters'].items()):
        anc = _sanitize_non_dialogue_quotes(_strip_internal_ids(info['anchor']))
        wlist = wrd_by_chr.get(cid) or []
        if anc:
            if wlist:
                wjoined = ' '.join(w.rstrip('.') + '.' for w in wlist)
                b3_lines.append(f"{info['label']}: {anc.rstrip('.')}. Outfit: {wjoined}")
            else:
                b3_lines.append(f"{info['label']}: {anc}")
    b3_lines.append('All characters keep the same face, age, outfit, hair, and relative scale throughout. Do not imitate any real person.')
    b3 = '\n'.join(b3_lines) if b3_lines else 'No recurring named characters.'

    loc_parts = [_sanitize_non_dialogue_quotes(_strip_internal_ids(v)) for v in sources['locations'].values() if v.strip()]
    axis_note = _sanitize_non_dialogue_quotes(str(
        sources['cty'].get('summary')
        or _strip_internal_ids(sources['conti']['cty_axis_notes'])
        or 'Maintain the 180-degree axis and screen-left/right eyeline continuity across every cut.'
    ))
    b4 = ' '.join(p for p in loc_parts[:2] + [axis_note] if p).strip()

    snd_sum = _sanitize_non_dialogue_quotes(sources['snd_summary'])
    if audio_path == 'silent':
        b6 = 'SILENT. Nobody speaks, no dialogue, no voice, no background music.'
    elif audio_path == 'separate':
        b6 = f'Separate audio track supplied in post; no dialogue or voice is generated. {snd_sum} No background music/score.'
    else:
        diegetic = _sanitize_non_dialogue_quotes(' '.join(sources['diegetic_clauses']))
        b6 = (
            'Native synchronized audio including all diegetic sound (dialogue, natural breathing, ambient room tone, '
            f'physical foley, and synced SFX/VFX sound); strictly exclude OST and BGM. {diegetic} {snd_sum} '
            'No OST, no BGM, no background music, no score, no soundtrack.'
        )
    b6 = re.sub(r'\s{2,}', ' ', b6).strip()

    forb = _sanitize_non_dialogue_quotes(_strip_internal_ids(sources['wld_forbidden']))
    b7 = (
        'No subtitles, no captions, no readable text, no watermarks, no logos. '
        'No OST, no BGM, no background score. '
        'No extra characters, no costume changes, no face drift, no duplicated props, no forced smile, no camera gaze.'
    )
    if audio_path == 'silent':
        b7 += ' SILENT, no audio.'
    if extra_b7_locks:
        low_b7 = b7.lower()
        add_locks = [x for x in extra_b7_locks if x.lower() not in low_b7]
        if add_locks:
            b7 = (b7.rstrip('.') + '. No ' + ', no '.join(add_locks) + '.').strip()
    if forb:
        b7 = f'{b7} {forb}'.strip()
    return {'B1': b1, 'B2': b2_base, 'B3': b3, 'B4': b4, 'B6': b6, 'B7': b7}


def _resolve_gen_b4(sources: dict[str, Any], fixed_b4: str, rows: list[dict[str, Any]], prompt_language: str) -> str:
    is_en = prompt_language.startswith('en')
    active_locs = []
    active_scenes = set()
    for row in rows:
        sc = str(row.get('scene') or '').strip()
        if sc:
            active_scenes.add(sc)
        for loc in _split_list(row.get('location')):
            bl = _base_id(loc)
            if bl in sources['locations'] and bl not in active_locs:
                active_locs.append(bl)
    if not active_locs and not active_scenes:
        return fixed_b4
    loc_parts = [_strip_internal_ids(sources['locations'][lid]) for lid in active_locs[:2] if sources['locations'].get(lid)]
    axis_notes = str(sources['cty'].get('summary') or sources['conti']['cty_axis_notes'] or '')
    kept_axes = []
    for raw in re.split(r'(?<=[.!?])\s+|\s+-\s+', axis_notes):
        seg = raw.strip(' -')
        if not seg:
            continue
        if active_scenes and re.search(r'\bS\d+\b', seg):
            if any(sc in seg for sc in active_scenes):
                kept_axes.append(_strip_internal_ids(seg))
        else:
            kept_axes.append(_strip_internal_ids(seg))
    axis_line = ' '.join(kept_axes) if kept_axes else (
        'Maintain 180-degree axis and screen-left/right eyeline continuity.' if is_en
        else '180도 촬영 축과 화면 좌/우 시선 방향 연속성을 유지한다.'
    )
    return ' '.join(p for p in loc_parts + [axis_line] if p).strip() or fixed_b4


def _resolve_cut_wardrobes(rows: list[dict[str, Any]], wardrobes: dict[str, dict[str, str]]) -> dict[str, str]:
    """Map CHR-NN -> active WRD prompt text for ONLY the outfits appearing in this GEN."""
    active: dict[str, str] = {}
    for row in rows:
        for wref in _split_list(row.get('wardrobe')):
            wid = _base_id(wref)
            winfo = wardrobes.get(wid)
            if winfo and winfo.get('chr_id') and winfo['chr_id'] not in active:
                active[winfo['chr_id']] = winfo['prompt']
    return active


def _resolve_gen_b3(
    sources: dict[str, Any],
    fixed_b3: str,
    rows: list[dict[str, Any]],
    prompt_language: str,
) -> str:
    is_en = prompt_language.startswith('en')
    active_wrd = _resolve_cut_wardrobes(rows, sources['wardrobes'])
    if not active_wrd:
        return fixed_b3
    vis_chrs = {
        _base_id(c)
        for row in rows
        for c in _split_list(row.get('characters_visible'))
        if _base_id(c) in sources['characters']
    }
    b3_lines = []
    for cid in sorted(sources['characters']):
        if vis_chrs and cid not in vis_chrs:
            continue
        info = sources['characters'][cid]
        anc = _strip_internal_ids(info['anchor'])
        wrd = _strip_internal_ids(active_wrd.get(cid, ''))
        if anc and wrd:
            tag = 'Outfit' if is_en else '의상'
            b3_lines.append(f"{info['label']}: {anc.rstrip('.')}. {tag}: {wrd.rstrip('.')}.")
        elif anc:
            b3_lines.append(f"{info['label']}: {anc}")
    if is_en:
        b3_lines.append('All characters keep the same face, age, outfit, hair, and relative scale throughout. Do not imitate any real person.')
    else:
        b3_lines.append('공통 규칙: 모든 인물은 전 컷에서 같은 얼굴, 나이, 의상, 헤어, 상대적 크기를 유지한다. 실존 인물을 모방하지 않는다.')
    return '\n'.join(b3_lines)


def _load_model_facts(project: Path, header: dict[str, Any], target_model: str) -> dict[str, Any] | None:
    ref = header.get('model_facts_ref')
    if isinstance(ref, str) and (project / ref).is_file():
        return _read_json(project / ref)
    cand = project / 'model-facts' / f'{target_model}.json'
    if cand.is_file():
        return _read_json(cand)
    return None


def _design_pin(pins_by_id: dict[str, dict[str, Any]], raw_id: str, section: str | None = None) -> str:
    base = _base_id(raw_id)
    meta = pins_by_id.get(base)
    if meta:
        p = str(meta['pin'])
        return f'{p}#{section}' if section else p
    return f'{raw_id}#{section}' if (section and '#' not in str(raw_id)) else str(raw_id)


def _resolve_gen_refplan(
    gen_id: str,
    vpr_id: str,
    resolved_model: str,
    rows: list[dict[str, Any]],
    sources: dict[str, Any],
    is_en: bool,
    *,
    audio_path: str = 'native',
    gen_mode: str = 'r2v',
    cut_decision: dict[str, Any] | None = None,
    b3_text: str = '',
) -> tuple[dict[str, Any] | None, list[dict[str, Any]], dict[str, dict[str, Any]]]:
    """Build an RP0..RP9-compliant refplan and synchronized sidecar references & voice_references."""
    ledger_refs = sources['ledger_refs']
    pins_by_id = sources.get('pins_by_id') or {}
    pins_by_path = sources.get('pins_by_path') or {}
    cdec = cut_decision or {}

    labels = {cid: info['label'] for cid, info in sources['characters'].items()}
    ordered_chrs: list[str] = []
    ordered_voice_chrs: list[str] = []
    ordered_locs: list[str] = []
    ordered_prps: list[str] = []
    active_wrd_ids = {_base_id(w) for r in rows for w in _split_list(r.get('wardrobe'))}

    def _add_voice_chr(raw_tok: str) -> None:
        tok = str(raw_tok or '').strip()
        if not tok or _is_narration_speaker(tok, None):
            return
        bt = _base_id(tok)
        cid = bt if bt in labels else next((k for k, v in labels.items() if v == tok), '')
        if cid and cid in labels and cid not in ordered_voice_chrs:
            ordered_voice_chrs.append(cid)

    for row in rows:
        for c in _split_list(row.get('characters_visible')):
            bc = _base_id(c)
            if bc in labels:
                if bc not in ordered_chrs:
                    ordered_chrs.append(bc)
                if bc not in ordered_voice_chrs:
                    ordered_voice_chrs.append(bc)
        for sp_col in ('speakers_onscreen', 'speakers_offscreen'):
            for tok in _split_list(row.get(sp_col)):
                _add_voice_chr(tok)
        for did in _dialogue_ids(row):
            scr_spk = str((sources['scr_lines'].get(did) or {}).get('speaker') or '').strip()
            if scr_spk:
                _add_voice_chr(scr_spk)
        for loc in _split_list(row.get('location')):
            bl = _base_id(loc)
            if bl.startswith(('LOC', 'SET')) and bl not in ordered_locs:
                ordered_locs.append(bl)
        for prp in _split_list(row.get('props')):
            bp = _base_id(prp)
            if bp.startswith('PRP') and bp not in ordered_prps:
                ordered_prps.append(bp)

    elements: list[dict[str, Any]] = []
    uploads: list[dict[str, Any]] = []
    refs_out: list[dict[str, Any]] = []
    voice_refs_out: dict[str, dict[str, Any]] = {}
    covered_designs: set[str] = set()
    covered_assets: set[str] = set()
    slot_counts: dict[str, int] = {'image': 0, 'video': 0, 'audio': 0}

    def _rights_fields(base_target: str, role: str) -> dict[str, Any]:
        out_r: dict[str, Any] = {}
        r_key = f'REF-{base_target}-rights' if not base_target.startswith('REF-') else f'{base_target}-rights'
        if r_key in pins_by_id:
            out_r['rights_ref'] = pins_by_id[r_key]['pin']
            if role in ('identity_ref', 'voice_sample', 'speech_video'):
                out_r['consent_status'] = 'granted'
        else:
            out_r['rights_ref'] = 'project-local'
        return out_r

    def _push_ref(
        ref_id: str,
        design_pin: str,
        label: str,
        role: str,
        imports: list[str],
        excludes: list[str],
        attach: str | None = None,
        *,
        kind: str = 'image',
        voice_speaker: str | None = None,
    ) -> bool:
        meta = ledger_refs.get(ref_id)
        if not meta:
            return False
        asset_pin = str(meta['asset'])
        if _base_id(ref_id) in covered_assets:
            return True
        slot_counts[kind] = slot_counts.get(kind, 0) + 1
        s_idx = slot_counts[kind]
        el: dict[str, Any] = {
            'element': label,
            'design': design_pin,
            'delivery': 'reference',
            'asset': asset_pin,
            'role': role,
            'slot_index': s_idx,
            'imports': imports,
            'excludes': excludes,
            **_rights_fields(_base_id(design_pin), role),
        }
        if attach:
            el['attach'] = attach
        elements.append(el)
        uploads.append({
            'slot_index': s_idx,
            'kind': kind,
            'asset': asset_pin,
            'role': role,
            'path': meta['path'],
        })
        if role in ('voice_sample', 'speech_video') and voice_speaker:
            sha_val = str((pins_by_id.get(ref_id) or {}).get('sha256') or '')
            entry_v: dict[str, Any] = {
                'ref': asset_pin,
                'kind': role,
                'label': label,
                'slot_index': s_idx,
                'imports': imports,
                'excludes': excludes,
            }
            if sha_val:
                entry_v['sha256'] = sha_val
            voice_refs_out[voice_speaker] = entry_v
        else:
            ref_entry: dict[str, Any] = {
                'ref': asset_pin,
                'label': label,
                'role': role,
                'slot_index': s_idx,
                'imports': imports,
                'excludes': excludes,
            }
            if attach:
                ref_entry['attach'] = attach
            refs_out.append(ref_entry)
        covered_designs.add(_base_id(design_pin))
        covered_assets.add(_base_id(ref_id))
        return True

    # 1. Start / End frame panel uploads when registered in ledger
    panel_delivered: dict[str, str] = {}
    if gen_mode in ('flf2v', 'i2v'):
        for f_key, f_role, f_label_en, f_label_ko, f_attach in (
            ('start_frame', 'first_frame', 'Start Frame', '시작 프레임', None),
            ('end_frame', 'last_frame', 'End Frame', '끝 프레임', 'shared_next_panel' if cdec.get('end_source') == 'shared_next_panel' else 'end_panel'),
        ):
            if f_role == 'last_frame' and gen_mode != 'flf2v':
                continue
            f_path = str(cdec.get(f_key) or '').strip()
            if not f_path:
                continue
            p_meta = pins_by_path.get(f_path)
            if p_meta and str(p_meta['id']).startswith('REF-'):
                sht_pin = _design_pin(pins_by_id, str(rows[0].get('sheet') or 'SHT-01'))
                ok = _push_ref(
                    str(p_meta['id']),
                    sht_pin,
                    f_label_en if is_en else f_label_ko,
                    f_role,
                    ['composition', 'pose', 'lighting', 'identity'],
                    ['text'],
                    attach=f_attach,
                )
                if ok:
                    panel_delivered[Path(f_path).stem] = str(p_meta['pin'])

    # 2. Locked CHR / LOC / PRP references (kept even for i2v when registered so RP4 passes)
    for cid in ordered_chrs:
        num = cid.split('-')[1]
        cand_ids = []
        for wid in sorted(active_wrd_ids):
            m_var = re.fullmatch(rf'WRD-{re.escape(num)}([b-z])', wid)
            if m_var:
                cand_ids.append(f'REF-CHR-{num}{m_var.group(1)}-front')
        cand_ids.extend([f'REF-{cid}-front', f'REF-{cid}-sheet'])
        picked = next((rid for rid in cand_ids if rid in ledger_refs), None)
        if picked:
            _push_ref(
                picked,
                _design_pin(pins_by_id, cid, 'anchor'),
                labels[cid],
                'identity_ref',
                ['identity', 'face'],
                ['background', 'text', 'pose'],
                attach='character_sheet' if picked.endswith('-sheet') else None,
            )
    for lid in ordered_locs:
        if f'REF-{lid}' in ledger_refs:
            _push_ref(
                f'REF-{lid}',
                _design_pin(pins_by_id, lid),
                'office location' if is_en else '공간 배경',
                'location_ref',
                ['background', 'color', 'lighting'],
                ['identity', 'face', 'costume', 'pose'],
            )
    for idx_p, pid in enumerate(ordered_prps, 1):
        if f'REF-{pid}' in ledger_refs:
            _push_ref(
                f'REF-{pid}',
                _design_pin(pins_by_id, pid),
                f'key prop {idx_p}' if is_en else f'핵심 소품 {idx_p}',
                'prop_state',
                ['prop_state', 'material'],
                ['identity', 'face', 'background', 'pose'],
            )

    # 2b. DES-76 Character voice / speech-video references & reference music (rhythm only)
    if audio_path in ('native', 'hybrid'):
        for cid in ordered_voice_chrs:
            v_candidates = [
                f'REF-{cid}-voice',
                f'REF-{cid}-extracted-voice',
            ]
            for row in rows:
                for vr in _split_list(row.get('voice_ref')):
                    bv = _base_id(vr)
                    if bv.startswith(f'REF-{cid}-voice') or bv.startswith(f'REF-{cid}-extracted-voice'):
                        if bv not in v_candidates:
                            v_candidates.insert(0, bv)
            picked_v = next((rid for rid in v_candidates if rid in ledger_refs), None)
            if picked_v:
                _push_ref(
                    picked_v,
                    _design_pin(pins_by_id, cid, 'anchor'),
                    f"{labels[cid]} voice" if is_en else f"{labels[cid]} 음성",
                    'voice_sample',
                    ['audio_voice', 'emotion', 'tempo'],
                    ['bgm', 'background'],
                    kind='audio',
                    voice_speaker=cid,
                )
            sv_id = f'REF-{cid}-speech-video'
            if sv_id in ledger_refs and cid not in voice_refs_out:
                _push_ref(
                    sv_id,
                    _design_pin(pins_by_id, cid, 'anchor'),
                    f"{labels[cid]} speech video" if is_en else f"{labels[cid]} 발화 영상",
                    'speech_video',
                    ['audio_voice', 'emotion', 'tempo'],
                    ['bgm', 'background', 'costume'],
                    kind='video',
                    voice_speaker=cid,
                )
        mus_ref_hdr = _base_id((sources.get('header') or {}).get('music_reference'))
        mus_ref_cands = ([mus_ref_hdr] if mus_ref_hdr else []) + sorted(k for k in ledger_refs if k.startswith('REF-MUS-'))
        for mrid in mus_ref_cands:
            if mrid in ledger_refs:
                _push_ref(
                    mrid,
                    _design_pin(pins_by_id, mrid),
                    'reference music rhythm' if is_en else '참조 음악 리듬',
                    'music_rhythm_ref',
                    ['rhythm', 'tempo'],
                    ['bgm'],
                    kind='audio',
                )
                break

    # 2c. DES-82 Board motion_ref / mocap preview video references (never upload .bvh/.fbx/.glb directly!)
    seen_motion_ids: set[str] = set()
    motion_video_count = 0
    for row in rows:
        for col in ('motion_ref', 'mocap'):
            for mv in _split_list(row.get(col)):
                bm = _base_id(mv)
                if not bm or bm in seen_motion_ids:
                    continue
                seen_motion_ids.add(bm)
                cand_ids = [bm, f'REF-{bm}', f'REF-{bm}-preview']
                picked_m = next(
                    (rid for rid in cand_ids
                     if rid in ledger_refs and not str(ledger_refs[rid].get('path') or '').lower().endswith(_NON_VIDEO_3D_EXTS)),
                    None,
                )
                if picked_m:
                    motion_video_count += 1
                    m_label = (
                        'reference motion video' if is_en else '참조 동작 영상'
                    ) if motion_video_count == 1 else (
                        f'reference motion video {motion_video_count}' if is_en else f'참조 동작 영상 {motion_video_count}'
                    )
                    _push_ref(
                        picked_m,
                        _design_pin(pins_by_id, bm),
                        m_label,
                        'motion_ref',
                        ['camera_motion', 'pose', 'tempo'],
                        ['identity', 'face', 'costume', 'background', 'audio_voice', 'bgm'],
                        kind='video',
                    )

    # 3. Record delivery decisions for every remaining board material (RP1/RP2/RP4)
    needed_materials: list[str] = []
    music_materials: list[str] = []
    for row in rows:
        for col in _MATERIAL_COLS:
            for item in _split_list(row.get(col)):
                b = _base_id(item)
                if not b or b.lower().startswith(('none', 'n/a', 'tbd')):
                    continue
                if col == 'music':
                    if b not in music_materials:
                        music_materials.append(b)
                elif b not in needed_materials:
                    needed_materials.append(b)

    for mat in needed_materials:
        if mat in covered_designs or mat in covered_assets:
            continue
        prefix = mat.split('-')[0]
        if prefix == 'WRD':
            winfo = sources['wardrobes'].get(mat)
            w_prompt = _sanitize_non_dialogue_quotes(winfo['prompt']) if winfo and winfo.get('prompt') else ''
            if mat in pins_by_id and w_prompt and ' '.join(w_prompt.split()) in ' '.join(b3_text.split()):
                elements.append({
                    'element': f'{mat} wardrobe anchor',
                    'design': _design_pin(pins_by_id, mat, 'prompt'),
                    'delivery': 'text_anchor',
                    'text_block': 'B3',
                    'reason': 'canonical wardrobe prompt sentence in B3',
                })
            else:
                elements.append({
                    'element': mat,
                    'design': _design_pin(pins_by_id, mat),
                    'delivery': 'model_native',
                    'reason': 'wardrobe rendered from B3 description',
                })
        elif prefix in ('VOC', 'AMB', 'SFX') or (prefix == 'REF' and 'voice' in mat.lower()):
            if audio_path in ('separate', 'silent'):
                elements.append({
                    'element': mat,
                    'design': _design_pin(pins_by_id, mat),
                    'delivery': 'not_applicable',
                    'reason': f'audio_path={audio_path}: handled outside video generation',
                })
            else:
                elements.append({
                    'element': mat,
                    'design': _design_pin(pins_by_id, mat),
                    'delivery': 'model_native',
                    'reason': 'native audio path renders sound cues from B5/B6',
                })
        elif prefix == 'ENV' or prefix == 'LGT':
            elements.append({
                'element': mat,
                'design': _design_pin(pins_by_id, mat),
                'delivery': 'model_native',
                'reason': 'atmosphere/lighting rendered natively from B1/B4/B5 description',
            })
        else:
            elements.append({
                'element': mat,
                'design': _design_pin(pins_by_id, mat),
                'delivery': 'model_native',
                'reason': 'no registered REF asset; described in prompt IR',
            })
        covered_designs.add(mat)

    for mus in music_materials:
        if mus in covered_designs:
            continue
        elements.append({
            'element': mus,
            'design': _design_pin(pins_by_id, mus),
            'delivery': 'not_applicable',
            'reason': 'MUS is post_only and cannot enter generation',
        })
        covered_designs.add(mus)

    # 4. Panel decisions for RP8
    panel_plan: list[dict[str, Any]] = []
    seen_panels: set[str] = set()
    for row in rows:
        raw_p = str(row.get('panels') or '').strip()
        if not raw_p or raw_p.lower().startswith(('none', 'n/a', 'tbd')):
            continue
        for pid in _board_panel_ids(row):
            if pid in seen_panels:
                continue
            seen_panels.add(pid)
            if pid in panel_delivered:
                panel_plan.append({
                    'panel': pid,
                    'decision': 'reference',
                    'asset': panel_delivered[pid],
                    'reason': f'delivered as {gen_mode} frame guide',
                })
            else:
                panel_plan.append({
                    'panel': pid,
                    'decision': 'dropped',
                    'reason': 'panel not uploaded as a reference asset in this packet',
                })

    if not elements:
        return None, [], {}

    refplan: dict[str, Any] = {
        'schema': 'refplan-v1',
        'gen': gen_id,
        'vpr': f'{vpr_id}@v1',
        'model': resolved_model,
        'mode': gen_mode,
        'slot_budget': {'images': slot_counts['image'], 'videos': slot_counts['video'], 'audio': slot_counts['audio']},
        'elements': elements,
        'uploads': uploads,
    }
    if panel_plan:
        refplan['panel_plan'] = panel_plan
    return refplan, refs_out, voice_refs_out


def _build_gen_packet(
    gen_idx: int,
    rows: list[dict[str, Any]],
    sources: dict[str, Any],
    fixed: dict[str, str],
    *,
    aspect: str,
    audio_path: str,
    prompt_language: str,
    target_model: str,
    surface: dict[str, Any] | None = None,
    cut_decision: dict[str, Any] | None = None,
    model_facts: dict[str, Any] | None = None,
    node_alloc: dict[str, dict[str, str]] | None = None,
    baseline_pin: str | None = None,
    non_silent_enforced: bool = True,
) -> tuple[str, dict[str, Any], dict[str, Any] | None, list[dict[str, Any]]]:
    is_en = prompt_language.startswith('en')
    gen_id = f'GEN-{gen_idx:02d}'
    vpr_id = f'VPR-{gen_idx:02d}'
    dplan_map = _dplan_beat_map(sources['dplan'])
    labels = {cid: info['label'] for cid, info in sources['characters'].items()}
    axis_by_cut = sources['cty'].get('axis_by_cut') or {}
    conti = sources['conti']
    scr_actions = sources['scr_cut_actions']
    pins_by_id = sources.get('pins_by_id') or {}

    cdec = cut_decision or {}
    gen_mode = str(cdec.get('paradigm') or 'r2v')
    paradigm_style = str(cdec.get('prompt_style') or 'multishot_director')

    # Compute inactive wardrobe clauses for compile-time pruning (VPR IR B3 stays invariant for L5 + RP2)
    active_wrd_ids = {_base_id(w) for r in rows for w in _split_list(r.get('wardrobe'))}
    inactive_wrd_clauses: list[str] = []
    for wid, winfo in sorted(sources['wardrobes'].items()):
        if active_wrd_ids and wid not in active_wrd_ids and winfo.get('prompt'):
            inactive_wrd_clauses.append(_sanitize_non_dialogue_quotes(winfo['prompt']).strip().rstrip('.') + '.')

    refplan, refs_out, voice_refs_out = _resolve_gen_refplan(
        gen_id, vpr_id, target_model, rows, sources, is_en,
        audio_path=audio_path, gen_mode=gen_mode, cut_decision=cdec, b3_text=fixed['B3'],
    )
    b3_text = fixed['B3']
    b4_text = fixed['B4']
    narration_segments: list[dict[str, Any]] = []

    # Pre-bind Dreamina canvas node IDs matching build_canvas_graph()'s exact allocation order
    _CANVAS_AUDIO_ROLES = frozenset({'voice_sample', 'audio_ref', 'bgm_ref', 'music_rhythm_ref', 'audio_ambience_ref'})
    canvas_node_map: dict[str, str] = {}
    if node_alloc is not None and (surface or {}).get('binding_syntax') == 'dreamina_node' and gen_mode != 't2v':
        a_map = node_alloc.setdefault('assets', {})
        e_map = node_alloc.setdefault('elements', {})
        k_map = node_alloc.setdefault('keyframes', {})
        for f_key in ('start_frame', 'end_frame'):
            fp = str(cdec.get(f_key) or '').strip()
            if fp and gen_mode in ('i2v', 'flf2v'):
                if fp not in k_map:
                    k_map[fp] = f'kf_{len(k_map) + 1:02d}'
                f_label = 'Start Frame' if (f_key == 'start_frame' and is_en) else ('End Frame' if is_en else ('시작 프레임' if f_key == 'start_frame' else '끝 프레임'))
                canvas_node_map[f_label] = k_map[fp]
        # Follow refplan["elements"] exact order so asset_NN matches build_canvas_graph() 1-for-1
        rp_elements = (refplan or {}).get('elements') or []
        seen_rp_bases: set[str] = set()
        for el in rp_elements:
            if not isinstance(el, dict) or el.get('delivery') != 'reference':
                continue
            r_ref = str(el.get('asset') or '')
            r_base = _base_id(r_ref)
            r_role = str(el.get('role') or '')
            r_label = str(el.get('element') or r_ref)
            if not r_ref or r_role in ('first_frame', 'last_frame', 'keyframe_ref'):
                continue
            is_aud = r_role in _CANVAS_AUDIO_ROLES
            is_vid = r_role in ('motion_ref', 'camera_motion', 'speech_video', 'prev_tail_video', 'prev_ref')
            if gen_mode in ('flf2v', 'i2v') and not is_aud and not is_vid:
                continue
            if r_ref not in a_map:
                a_map[r_ref] = f'asset_{len(a_map) + 1:02d}'
            aid_node = a_map[r_ref]
            if gen_mode == 'r2v' and r_role == 'identity_ref':
                ek = f'elem:{r_base}'
                if ek not in e_map:
                    e_map[ek] = f'elem_{len(e_map) + 1:02d}'
                target_nid = e_map[ek]
            else:
                target_nid = aid_node
            canvas_node_map[r_base] = target_nid
            canvas_node_map[r_ref] = target_nid
            if r_label:
                canvas_node_map[r_label] = target_nid
            seen_rp_bases.add(r_base)
        for v_spk, v_info in sorted(voice_refs_out.items()):
            v_ref = str(v_info.get('ref') or '')
            v_base = _base_id(v_ref)
            if not v_ref or v_base in seen_rp_bases:
                continue
            v_label = str(v_info.get('label') or v_spk)
            if v_ref not in a_map:
                a_map[v_ref] = f'asset_{len(a_map) + 1:02d}'
            canvas_node_map[v_base] = a_map[v_ref]
            canvas_node_map[v_ref] = a_map[v_ref]
            if v_label:
                canvas_node_map[v_label] = a_map[v_ref]
            seen_rp_bases.add(v_base)

    shot_blocks: list[str] = []
    side_shots: list[dict[str, Any]] = []
    labels_out: dict[str, str] = dict(labels)
    gen_start = Decimal(str(rows[0].get('t_start') or 0))
    gen_end = Decimal(str(rows[-1].get('t_end') or gen_start))
    detected_ko_dialogue = False
    last_end_state: dict[str, Any] | None = None
    prev_cut_id = ''
    prev_spoken_dids: set[str] = set()
    prev_lcut_targets: set[tuple[str, str]] = set()

    for s_idx, row in enumerate(rows, 1):
        cut_id = str(row['cut']).strip()
        r_start = Decimal(str(row.get('t_start') or 0))
        r_end = Decimal(str(row.get('t_end') or r_start))
        t0 = float(r_start - gen_start)
        t1 = float(r_end - gen_start)
        beat = dplan_map.get(cut_id) or {}
        size = str(row.get('shot_size') or row.get('panel_scale') or beat.get('shot_size') or 'MS').strip()

        cam_id = _base_id(row.get('camera'))
        cam_desc = conti['cams'].get(cam_id, '')
        cnt_info = conti['cnt_by_cut'].get(cut_id) or {}
        cam_motion = str(row.get('camera_motion') or cnt_info.get('camera_move') or beat.get('camera') or '').strip()
        if cam_motion and cam_desc and cam_desc.lower() not in cam_motion.lower():
            cam = f'{cam_desc}; {cam_motion}'
        else:
            cam = (cam_motion or cam_desc or 'static').strip()
        cam_line = f'{size}, {cam}' if cam and cam.lower() not in size.lower() else size
        direction = (sources.get('scene_direction') or {}).get(cut_id) or {}
        cam_line = str(direction.get('camera') or cam_line).strip()

        m_cnum = re.search(r'C0*(\d+)$', cut_id)
        scr_act = scr_actions.get(int(m_cnum.group(1))) if m_cnum else None
        hint = _strip_internal_ids(str(beat.get('prompt_hint') or ''))
        action_src = (
            direction.get('action')
            or row.get('action')
            or row.get('summary')
            or row.get('description')
            or cnt_info.get('content')
            or scr_act
            or cnt_info.get('note')
            or _cut_prose(row.get('note'))
            or hint
        )
        if not action_src:
            sources['content_warnings'].append(f'{cut_id}: action missing (placeholder used); add CNT `- 내용:` or 06_prompt/scene-direction.json')
        action_raw = _sanitize_non_dialogue_quotes(_strip_internal_ids(_cut_prose(action_src) or 'Hold posture with subtle breathing.'))
        if action_src:
            sources.setdefault('shot_actions', {})[cut_id] = action_raw
        dir_perf = str(direction.get('performance') or '').strip()
        if dir_perf:
            performance = dir_perf
        else:
            raw_emo = str(row.get('emotion_tag') or '').strip()
            performance = _translate_emotion_tag_en(raw_emo) if (is_en and _HANGUL_RE.search(raw_emo)) else raw_emo
        performance = _sanitize_non_dialogue_quotes(_strip_internal_ids(performance))

        axis_line = _sanitize_non_dialogue_quotes(_strip_internal_ids(str(
            axis_by_cut.get(cut_id)
            or (conti['cty_by_cut'].get(cut_id) or {}).get('state')
            or ('Screen axis consistent' if is_en else '180도 축 유지')
        ))).strip()
        axis_line = re.sub(r'^Axis:\s*', '', axis_line, flags=re.I).strip()
        lgt_id = _base_id(row.get('lighting'))
        light_line = _sanitize_non_dialogue_quotes(_strip_internal_ids(str(
            row.get('light_note')
            or conti['lgts'].get(lgt_id)
            or ('Motivated soft key from screen left' if is_en else '화면 왼쪽 주광 유지')
        ))).strip()
        light_line = re.sub(r'^Light:\s*', '', light_line, flags=re.I).strip()
        props_raw = _sanitize_non_dialogue_quotes(_strip_internal_ids(str(row.get('props') or ''))).strip(' ;,')
        if props_raw.lower().startswith('none'):
            props_raw = ''
        if props_raw and any(w in props_raw.lower() for w in ('left hand', 'right hand', '왼손', '오른손')):
            if not any(w in props_raw.lower() for w in ('other hand', 'both hands', 'empty', '다른 손', '양손', '빈손')):
                props_raw += '; other hand empty' if is_en else '; 다른 손은 빈손'
        elif not props_raw:
            props_raw = 'Both hands empty.' if is_en else '손에 든 것 없음.'

        dids = _dialogue_ids(row)
        continues_here = [
            d for d in dids
            if d in prev_spoken_dids and (d, cut_id) in prev_lcut_targets
        ]
        spoken_here = [d for d in dids if d not in continues_here]

        dtext_col = _parse_dialogue_text_col(row)
        row_spk_on = [_base_id(x) for x in _split_list(row.get('speakers_onscreen'))]
        row_spk_off = [_base_id(x) for x in _split_list(row.get('speakers_offscreen'))]

        segments: list[dict[str, Any]] = []
        lines = [
            f'Shot {s_idx}',
            f'Axis: {axis_line}',
            f'Light: {light_line}',
            'Beat 1',
            f'Action: {cam_line}. {action_raw}',
            *([f'Performance: {performance}'] if performance else []),
            f'Props: {props_raw}',
        ]
        # DES-76: Per-cut native SFX / VFX sound / ambience / breathing / rhythm injection
        snd_cues = sources.get('snd_cues') or {}
        vfx_snd = sources.get('vfx_sound_cues') or {}
        mus_rhy = sources.get('music_rhythm') or {}
        cut_ap_eff = str(row.get('cut_audio_path') or '').strip().lower() or audio_path
        if cut_ap_eff not in ('separate', 'silent'):
            snd_parts: list[str] = []
            for col_name in ('ambience', 'sfx'):
                for tok in _split_list(row.get(col_name)):
                    bt = _base_id(tok)
                    if bt in snd_cues:
                        snd_parts.append(_sanitize_non_dialogue_quotes(_strip_internal_ids(snd_cues[bt])))
                    else:
                        cleaned_tok = _sanitize_non_dialogue_quotes(_strip_internal_ids(tok))
                        if cleaned_tok and not cleaned_tok.lower().startswith(('none', 'n/a', 'tbd')):
                            snd_parts.append(cleaned_tok)
            for vtok in _split_list(row.get('vfx')):
                bv = _base_id(vtok)
                if bv in vfx_snd:
                    snd_parts.append(_sanitize_non_dialogue_quotes(_strip_internal_ids(vfx_snd[bv])))
            breath_raw = str(row.get('breathing') or '').strip()
            if breath_raw and breath_raw.lower() not in ('none', 'n/a', '-'):
                snd_parts.append(_sanitize_non_dialogue_quotes(_strip_internal_ids(breath_raw)))
            elif _split_list(row.get('characters_visible')):
                snd_parts.append('natural soft character breathing' if is_en else '인물의 자연스러운 호흡 소리')
            if not snd_parts:
                fallback_snd = sources.get('snd_summary') or ('natural ambient room tone and subtle physical movement foley' if is_en else '자연스러운 공간 룸톤과 미세한 물리 동작음')
                snd_parts.append(fallback_snd)
            if direction.get('sfx'):
                snd_parts = [_sanitize_non_dialogue_quotes(str(direction['sfx']))]
            lines.append('Sound: ' + '; '.join(dict.fromkeys(p.strip().rstrip('.') for p in snd_parts if p.strip())))

            rhy_parts: list[str] = []
            for rk in ('rhythm', 'tempo', 'sound_rule'):
                rv = str(row.get(rk) or '').strip()
                if rv and rv.lower() not in ('none', 'n/a', '-') and not _RULE_ID_RE.match(rv):
                    rhy_parts.append(_sanitize_non_dialogue_quotes(_strip_internal_ids(rv)))
            if cut_id in (mus_rhy.get('cut_hints') or {}):
                rhy_parts.append(mus_rhy['cut_hints'][cut_id])
            elif mus_rhy.get('bpm') or mus_rhy.get('groove'):
                g_bits = [f"{mus_rhy['bpm']} BPM" if mus_rhy.get('bpm') else '', str(mus_rhy.get('groove') or '')]
                g_str = ' '.join(x for x in g_bits if x).strip()
                if g_str:
                    rhy_parts.append(f"paced to {g_str}" if is_en else f"{g_str} 리듬 호흡")
            for sp in mus_rhy.get('sync_points') or []:
                if not isinstance(sp, dict):
                    continue
                t_sp = sp.get('t_s')
                sp_cut = _base_id(str(sp.get('cut') or ''))
                if isinstance(t_sp, (int, float)) and float(r_start) <= float(t_sp) <= float(r_end):
                    rel_sp = float(t_sp) - float(r_start)
                    sp_lbl = _sanitize_non_dialogue_quotes(_strip_internal_ids(str(sp.get('label') or sp.get('event') or 'accent')))
                    rhy_parts.append(
                        f"sync accent at +{rel_sp:.1f}s ({sp_lbl})" if is_en else f"+{rel_sp:.1f}초 싱크 포인트({sp_lbl})"
                    )
                elif sp_cut and sp_cut == cut_id:
                    sp_ev = _sanitize_non_dialogue_quotes(_strip_internal_ids(str(sp.get('event') or sp.get('label') or sp.get('intent') or 'accent')))
                    rhy_parts.append(f"sync accent ({sp_ev})" if is_en else f"싱크 포인트({sp_ev})")
            if rhy_parts:
                lines.append('Rhythm: ' + ', '.join(dict.fromkeys(rhy_parts)))

        active_spoken_here: list[str] = []
        deferred_nar_here: list[str] = []
        if spoken_here:
            for did in spoken_here:
                info = dict(sources['scr_lines'].get(did) or {})
                if not info.get('text') and did in dtext_col:
                    info['text'] = dtext_col[did]
                info.setdefault('speaker', '')
                info.setdefault('text', '')
                spk_raw = info['speaker'] or (row_spk_on[0] if row_spk_on else (row_spk_off[0] if row_spk_off else ''))
                # DES-76: Defer NAR narration lines to Postproduction narration_plan (never speak in video model!)
                if _is_narration_speaker(spk_raw, row if not info['speaker'] else None):
                    chr_vid = _narration_char_voice_id(spk_raw, info, row)
                    nar_backend = 'fish-audio' if chr_vid else 'typecast'
                    nar_mode = 'voice_clone' if chr_vid else 'tts'
                    ext_vref = None
                    ext_vsha = None
                    if chr_vid:
                        for vcand in (f'REF-{chr_vid}-voice', f'REF-{chr_vid}-extracted-voice'):
                            if vcand in sources['ledger_refs']:
                                ext_vref = sources['ledger_refs'][vcand]['path']
                                ext_vsha = sources['ledger_refs'][vcand].get('sha256')
                                break
                    narration_segments.append({
                        'cut': cut_id,
                        'dialogue_id': did,
                        't_start': float(r_start),
                        't_end': float(r_end),
                        'text': info['text'],
                        'speaker': spk_raw or 'NAR',
                        'character_voice_id': chr_vid,
                        'backend': nar_backend,
                        'mode': nar_mode,
                        'voice_ref': ext_vref,
                        'voice_ref_sha256': ext_vsha,
                        'execution_stage': 'production',
                        'mix_stage': 'postproduction',
                    })
                    deferred_nar_here.append(did)
                    continue
                active_spoken_here.append(did)
                if _HANGUL_RE.search(info['text']):
                    detected_ko_dialogue = True
                spk_id = next(
                    (
                        cid for cid, lab in labels.items()
                        if lab == spk_raw
                        or (sources['characters'].get(cid) or {}).get('label_ko') == spk_raw
                        or cid == _base_id(spk_raw)
                    ),
                    '',
                )
                spk_label = labels.get(spk_id) or spk_raw or ('Speaker' if is_en else '화자')
                if 'onscreen' in info:
                    onscreen = bool(info['onscreen'])
                elif row_spk_off and not row_spk_on:
                    onscreen = False
                else:
                    onscreen = str(row.get('onscreen') or 'true').lower() != 'false'
                delivery = info.get('delivery', '')
                if onscreen:
                    if is_en:
                        tone = f' ({delivery})' if delivery else ''
                        lines.append(f'{spk_label}{tone}: "{info["text"]}"')
                    else:
                        tone = f', {delivery}' if delivery else ''
                        lines.append(f'{spk_label}{tone}{_subject_particle(tone or spk_label)} 말한다: "{info["text"]}"')
                else:
                    if is_en:
                        lines.append(f'On-screen characters keep their mouths closed and do not speak; off-screen voice only. {spk_label}: "{info["text"]}"')
                    else:
                        lines.append(f'화면 안 인물은 입을 다물고 말하지 않는다. 목소리는 화면 밖에서만 들린다. {spk_label}: "{info["text"]}"')
                seg_entry: dict[str, Any] = {
                    'seg': f'{cut_id}.b1',
                    't': [t0, t1],
                    'intensity': int(row.get('intensity') or 3),
                    'dialogue': [did],
                    'speaker': spk_id or spk_label,
                    'onscreen': onscreen,
                    'mode': 'normal',
                    'pauses': 0,
                    'characters': [_base_id(c) for c in _split_list(row.get('characters_visible'))],
                }
                if spk_id and spk_id in labels:
                    seg_entry['speakers'] = [spk_id]
                labels_out.setdefault(seg_entry['speaker'], spk_label)
                segments.append(seg_entry)
        if not active_spoken_here:
            if audio_path == 'silent' and not non_silent_enforced:
                lines.append('SILENT. Nobody speaks, no dialogue, no voice, no background music.')
            if not segments:
                segments.append({
                    'seg': f'{cut_id}.b1',
                    't': [t0, t1],
                    'intensity': int(row.get('intensity') or 3),
                    'characters': [_base_id(c) for c in _split_list(row.get('characters_visible'))],
                })

        end_st = _parse_end_state_col(row)
        if end_st:
            last_end_state = end_st

        # DES-105: inject compiled English optical stacking / counterpoint / shutter / catchlight / lookroom / offscreen clause
        opt_clause_meta: dict[str, Any] = {}
        try:
            import directing_stack_engine as _dse_pa  # noqa: PLC0415

            opt_clause_meta = _dse_pa.build_optical_clause(row)
            if opt_clause_meta.get('compiled_optical_en'):
                lines.append(f"Optical & Directing Stack: {opt_clause_meta['compiled_optical_en']}")
        except Exception:
            opt_clause_meta = {}

        shot_blocks.append('\n'.join(lines))
        shot_dict: dict[str, Any] = {
            'cut': cut_id,
            't': [t0, t1],
            'shot_size': size,
            'has_speech': bool(active_spoken_here),
            'cut_audio_path': 'native' if (non_silent_enforced and str(row.get('cut_audio_path') or '').lower() == 'silent') else str(row.get('cut_audio_path') or audio_path),
            'characters_visible': [_base_id(c) for c in _split_list(row.get('characters_visible'))],
            'segments': segments,
        }
        if opt_clause_meta.get('recipes_used'):
            shot_dict['directing_stack'] = opt_clause_meta['recipes_used']
        if opt_clause_meta.get('counterpoint_active'):
            shot_dict['counterpoint_active'] = True
        if continues_here:
            shot_dict['continues'] = continues_here
        if deferred_nar_here:
            shot_dict['deferred_narration'] = deferred_nar_here
        side_shots.append(shot_dict)

        prev_cut_id = cut_id
        prev_spoken_dids = set(active_spoken_here) | set(continues_here)
        seg_col = str(row.get('segments') or '')
        prev_lcut_targets = {(m.group(1), m.group(2)) for m in _LCUT_RE.finditer(seg_col)}

    # Fallback character-sheet refs only when no ledger pins exist at all
    if not refs_out and not sources['ledger_refs']:
        vis_chrs = {c for s in side_shots for c in s.get('characters_visible') or [] if c in labels}
        for cid in sorted(vis_chrs):
            refs_out.append({
                'ref': f'REF-{cid}-sheet',
                'label': f'{labels[cid]} reference sheet' if is_en else f'{labels[cid]} 캐릭터 시트',
                'role': 'identity_ref',
                'attach': 'character_sheet',
                'imports': ['identity', 'face', 'costume'],
                'excludes': ['background', 'text', 'pose'],
            })

    b2_text = fixed['B2']
    if refs_out:
        ref_stmts = ' '.join(render_reference_statements(refs_out, 'en' if is_en else 'ko'))
        b2_text = f'{b2_text} {ref_stmts}'.strip()
    if voice_refs_out:
        v_notes = [
            (
                f"Match {vinfo.get('label', spk)}'s timbre, intonation, breathing, and speaking pace from the attached voice reference; do not copy background music."
                if is_en else
                f"{vinfo.get('label', spk)}는 첨부 참조 음성의 음색·억양·호흡·발화 속도만 따르고 원본 배경음악은 가져오지 않는다."
            )
            for spk, vinfo in sorted(voice_refs_out.items())
        ]
        b2_text = f"{b2_text} {' '.join(v_notes)}".strip()

    b5_text = '\n\n'.join(shot_blocks)
    if gen_mode == 'flf2v':
        _t_arch = str(cdec.get('transition_archetype') or 'seamless_bridge')
        if is_en:
            _anchor_line = (
                f'Transition smoothly from the first frame to the last frame via {_t_arch.replace("_", " ")} motion, '
                f'settling cleanly onto the exact ending frame.'
            )
            _guard_note = 'no black frames, no jump cuts, no unintended cuts, no morphing pop.'
        else:
            _anchor_line = (
                f'시작 프레임에서 출발해 {_t_arch} 궤적을 따라 끝 프레임의 정확한 구도에 자연스럽게 안착한다.'
            )
            _guard_note = '블랙 프레임 금지, 점프 컷 금지, 모핑 금지.'
        if _anchor_line.lower()[:20] not in b5_text.lower():
            b5_text = f'{_anchor_line}\n\n{b5_text}' if b5_text else _anchor_line
        if 'no black frames' not in b2_text.lower() and '블랙 프레임 금지' not in b2_text:
            b2_text = f'{b2_text} {_guard_note}'.strip()
    if last_end_state:
        st_summary = _sanitize_non_dialogue_quotes(_strip_internal_ids(', '.join(f'{k}={v}' for k, v in last_end_state.items() if v)))
        b8_text = (
            f'Hold final frame cleanly ({st_summary}); preserve continuity into the next shot.'
            if is_en else
            f'마지막 프레임의 상태를 유지한 채 끝낸다 ({st_summary}).'
        )
    else:
        b8_text = (
            'Hold final frame cleanly; preserve positions, gaze, hands, and prop state for continuity into the next shot.'
            if is_en else
            '마지막 프레임의 인물 위치, 시선, 손, 소품 상태를 그대로 유지한 채 끝낸다.'
        )

    vpr_blocks = {
        'B1': fixed['B1'],
        'B2': b2_text,
        'B3': b3_text,
        'B4': b4_text,
        'B5': b5_text,
        'B6': fixed['B6'],
        'B7': fixed['B7'],
        'B8': b8_text,
    }
    vpr_text = '\n\n'.join(f'[{k}]\n{vpr_blocks[k]}' for k in ('B1', 'B2', 'B3', 'B4', 'B5', 'B6', 'B7', 'B8')) + '\n'
    fixed_hashes = {k: normalized_hash(vpr_blocks[k]) for k in ('B1', 'B3', 'B4', 'B6', 'B7')}
    dlg_lang = str((sources['header'] or {}).get('dialogue_language') or ('ko' if (detected_ko_dialogue or not is_en) else 'en'))
    unreferenced_spk_ids: set[str] = set()
    if audio_path in ('native', 'hybrid'):
        for sh in side_shots:
            if sh.get('cut_audio_path') in ('separate', 'silent'):
                continue
            for sg in sh.get('segments') or []:
                if not sg.get('dialogue'):
                    continue
                spks = sg.get('speakers') or ([sg['speaker']] if sg.get('speaker') else [])
                for spk in spks:
                    if spk not in voice_refs_out:
                        unreferenced_spk_ids.add(spk)

    side: dict[str, Any] = {
        'id': vpr_id,
        'version': 1,
        'gen': gen_id,
        'prompt_profile': 'full_8block',
        'provider_dialect': None,
        'target_model': target_model,
        'target_host': (surface or {}).get('host'),
        'binding_syntax': (surface or {}).get('binding_syntax'),
        'generation_mode': gen_mode,
        'paradigm_prompt_style': paradigm_style,
        'block_markers': dict(_DEFAULT_MARKERS),
        'duration_s': float(gen_end - gen_start),
        'global_offset_s': float(gen_start),
        'aspect': aspect,
        'audio_path': audio_path,
        'non_silent_enforced': non_silent_enforced,
        'prompt_language': 'en' if is_en else 'ko',
        'dialogue_language': dlg_lang,
        'fixed_block_hash': fixed_hashes,
        'labels': labels_out,
        'shots': side_shots,
        'references': refs_out,
        'voice_references': voice_refs_out,
        'diegetic_music': [],
        'sources': {
            'has_direction_plan': bool(sources['dplan']),
            'has_direction_packet': bool(sources['dir_packet']),
            'has_sonic_compile': bool(sources['sonic_compile']),
            'has_conti': bool(sources['conti']['cams'] or sources['conti']['cnt_by_cut']),
            'has_ledger_refs': bool(sources['ledger_refs']),
            'scr_cut_actions': len(sources['scr_cut_actions']),
            'wardrobes_loaded': len(sources['wardrobes']),
            'diegetic_clause_count': len(sources['diegetic_clauses']),
        },
    }
    if baseline_pin:
        side['fixed_block_baseline'] = baseline_pin
    if unreferenced_spk_ids:
        side['unreferenced_native_voices'] = sorted(unreferenced_spk_ids)
    if 'SCR' in pins_by_id:
        side['screenplay'] = pins_by_id['SCR']['pin']
    if isinstance(model_facts, dict) and isinstance(model_facts.get('facts'), dict):
        side['model_facts'] = model_facts['facts']
    if inactive_wrd_clauses:
        side['inactive_wardrobe_clauses'] = inactive_wrd_clauses
    if canvas_node_map:
        side['canvas_node_map'] = canvas_node_map
    if cdec.get('start_frame'):
        side['start_frame'] = cdec['start_frame']
        if cdec.get('start_frame_aspect'):
            side['start_frame_aspect'] = cdec['start_frame_aspect']
    if gen_mode == 'flf2v':
        if cdec.get('end_frame'):
            side['end_frame'] = cdec['end_frame']
            if cdec.get('end_frame_aspect'):
                side['end_frame_aspect'] = cdec['end_frame_aspect']
        if cdec.get('end_source'):
            side['end_frame_source'] = cdec['end_source']
    if cdec.get('keyframe_frames'):
        side['keyframe_frames'] = list(cdec['keyframe_frames'])
    # DES-91: Preserve FLF2V / keyframe_multi bridge choreography & boundary trim metadata
    if cdec.get('transition_archetype'):
        side['transition_archetype'] = str(cdec['transition_archetype'])
    # DES-98: Pass through optional emotion_coord / palette_id / gobo_id / set_architecture_lock from board row or cdec
    _r0_des98 = rows[0] if rows else {}
    for _k98 in ('emotion_coord', 'palette_id', 'gobo_id'):
        _v98 = cdec.get(_k98) if cdec.get(_k98) not in (None, '') else _r0_des98.get(_k98)
        if _v98 not in (None, ''):
            side[_k98] = _v98
    if 'set_architecture_lock' in cdec:
        side['set_architecture_lock'] = bool(cdec['set_architecture_lock'])
    # DES-102: Auto-consume 06_prompt/acting-plan-v1.json (acting_sub_beats/listener_reaction/vocal_dynamics/acting_restraints)
    if sources.get('acting_plan'):
        from cp2 import cinematic_acting as _ca102  # noqa: PLC0415
        _row_scenes = [
            m.group(0)
            for r in rows
            for m in [re.search(r'\bS\d{2}\b', str(r.get('scene') or r.get('cut') or ''))]
            if m
        ]
        _ap_fields = _ca102.extract_acting_plan_for_gen(sources['acting_plan'], gen_id, scene_ids=_row_scenes)
        for _k102, _v102 in _ap_fields.items():
            if _k102 not in side and _v102:
                side[_k102] = _v102
    if isinstance(cdec.get('flf2v_compatibility'), dict):
        side['flf2v_compatibility'] = dict(cdec['flf2v_compatibility'])
    if cdec.get('mid_beats'):
        side['mid_beats'] = list(cdec['mid_beats'])
    if cdec.get('frame_transitions'):
        side['frame_transitions'] = list(cdec['frame_transitions'])
    if cdec.get('sub_packets'):
        side['sub_packets'] = list(cdec['sub_packets'])
    if cdec.get('recommended_head_trim_frames') is not None:
        side['recommended_head_trim_frames'] = int(cdec['recommended_head_trim_frames'])
    if cdec.get('next_head_trim_frames') is not None:
        side['next_head_trim_frames'] = int(cdec['next_head_trim_frames'])
    if cdec.get('pair_index') is not None:
        side['pair_index'] = int(cdec['pair_index'])
    if cdec.get('parent_gen'):
        side['parent_gen'] = str(cdec['parent_gen'])
    if gen_mode in ('flf2v', 'keyframe_multi'):
        _s_state = str(cdec.get('start_state') or '').strip()
        if not _s_state and rows:
            _r0 = rows[0]
            _r0_sz = str(_r0.get('shot_size') or _r0.get('panel_scale') or '').strip()
            _r0_act = _sanitize_non_dialogue_quotes(_strip_internal_ids(str(_r0.get('action') or _r0.get('summary') or '').strip()))
            _r0_st = str(_r0.get('start_state') or '').strip()
            _s_state = _r0_st or ', '.join(x for x in (_r0_sz, _r0_act) if x)
        if _s_state:
            side['start_state'] = _s_state
        _e_state = str(cdec.get('end_state') or '').strip()
        if not _e_state and last_end_state:
            _e_state = _sanitize_non_dialogue_quotes(_strip_internal_ids(', '.join(f'{k}={v}' for k, v in last_end_state.items() if v)))
        elif not _e_state and rows:
            _rl = rows[-1]
            _rl_sz = str(_rl.get('shot_size') or _rl.get('panel_scale') or '').strip()
            _rl_act = _sanitize_non_dialogue_quotes(_strip_internal_ids(str(_rl.get('action') or _rl.get('summary') or '').strip()))
            _e_state = ', '.join(x for x in (_rl_sz, _rl_act) if x)
        if _e_state:
            side['end_state'] = _e_state
        if cdec.get('end_source') == 'shared_next_panel' and 'next_head_trim_frames' not in side:
            side['next_head_trim_frames'] = 8
    return vpr_text, side, refplan, narration_segments


def assemble_project_prompts(
    project: Path,
    *,
    target_model: str | None = None,
    out_dir: Path | None = None,
    prompt_language: str = 'en',
    audio_path: str | None = None,
    max_duration_s: float = 15.0,
    max_images: int = 6,
    max_audio: int = 2,
    host: str | None = None,
    requested_paradigm: str = 'auto',
    emit_canvas_graph: bool = False,
    allow_silent_override: bool = False,
    write_files: bool = True,
) -> dict[str, Any]:
    """Assemble preproduction artifacts into 8-block VPR IR + sidecars + refplans + compiled model prompts."""
    # Unconditional English for all video generation prompts (spoken dialogue stays in its spoken language).
    prompt_language = 'en'
    project = project.resolve()
    sources = _harvest_sources(project)
    header = sources['header']
    resolved_model = target_model or str(header.get('target_model') or 'generic')
    brief_axes = sources['brief'].get('axes', {})
    brief_aspect = (
        brief_axes.get('format_style', {}).get('structured', {}).get('aspect')
        or brief_axes.get('format', {}).get('structured', {}).get('aspect')
    )
    aspect = str(header.get('aspect') or brief_aspect or '9:16')
    raw_audio_path = str(audio_path or header.get('audio_path') or 'native')
    non_silent_warnings: list[str] = []
    if raw_audio_path == 'silent' and not allow_silent_override:
        non_silent_warnings.append('DES-76: audio_path="silent" coerced to "native" (zero-silent-video contract); live ambience/breathing/SFX kept.')
        raw_audio_path = 'native'
    audio_path = raw_audio_path if raw_audio_path in ('native', 'separate', 'hybrid', 'silent') else 'native'
    non_silent_enforced = not allow_silent_override

    model_profile: dict[str, Any] | None = None
    try:
        import sys as _sys
        root_scripts = Path(__file__).resolve().parents[3] / 'scripts'
        if str(root_scripts) not in _sys.path:
            _sys.path.insert(0, str(root_scripts))
        import provider_doc_sync as doc_sync  # noqa: PLC0415
        _, model_profile = doc_sync.resolve_provider(resolved_model)
        by_dur = model_profile.get('advisory_max_duration_s_by_model') or {}
        if max_duration_s == 15.0:
            if resolved_model in by_dur:
                max_duration_s = float(by_dur[resolved_model])
            elif isinstance(model_profile.get('advisory_max_duration_s'), (int, float)):
                max_duration_s = float(model_profile['advisory_max_duration_s'])
    except (KeyError, ImportError, OSError):
        model_profile = None

    surface = resolve_surface(
        resolved_model,
        host=host,
        model_profile=model_profile,
        header=header,
    )
    panels_by_cut = discover_cut_panels(
        project,
        sources['board_rows'],
        sources['ledger_refs'],
        pins_by_path=sources.get('pins_by_path'),
    )
    has_refs = any(k.startswith(('REF-CHR-', 'REF-LOC-')) for k in sources['ledger_refs'])
    kf_plan = route_board_paradigms(
        sources['board_rows'],
        surface,
        panels_by_cut=panels_by_cut,
        has_identity_or_loc_refs=has_refs,
        requested_paradigm=requested_paradigm,
    )
    dec_by_cut = {d['cut']: d for d in kf_plan['cut_decisions']}

    groups = group_cuts_into_gens(
        sources['board_rows'],
        max_duration_s=max_duration_s,
        max_images=max_images,
        max_audio=max_audio,
        screenplay_lines=sources['scr_lines'],
        cut_decisions=dec_by_cut,
    )
    fixed = _render_fixed_blocks(sources, aspect, audio_path, prompt_language)
    expected_fixed_hashes = {k: normalized_hash(fixed[k]) for k in ('B1', 'B3', 'B4', 'B6', 'B7')}
    model_facts_doc = _load_model_facts(project, header, resolved_model)

    # Pin GEN-01 baseline only if ledger GEN-01 exists and matches our fixed_block_hash
    baseline_pin: str | None = None
    gen1_meta = (sources.get('pins_by_id') or {}).get('GEN-01')
    if gen1_meta and gen1_meta.get('path'):
        g1_doc = _read_json(project / str(gen1_meta['path']))
        if isinstance(g1_doc, dict) and g1_doc.get('fixed_block_hash') == expected_fixed_hashes:
            baseline_pin = str(gen1_meta['pin'])

    dest = (out_dir or (project / '06_prompt')).resolve()
    packets: list[dict[str, Any]] = []
    batch_entries: list[dict[str, Any]] = []
    node_alloc: dict[str, dict[str, str]] = {}

    if write_files:
        dest.mkdir(parents=True, exist_ok=True)
        (dest / 'GEN-01.json').write_text(
            json.dumps({'gen': 'GEN-01', 'fixed_block_hash': expected_fixed_hashes}, ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8',
        )

    # DES-91: Expand multi-panel flf2v_chain sub_packets into executable paired GEN tasks
    work_items: list[tuple[list[dict[str, Any]], dict[str, Any] | None]] = []
    for rows in groups:
        first_cut = str(rows[0].get('cut') or '').strip()
        cdec0 = dec_by_cut.get(first_cut)
        sub_pkts = cdec0.get('sub_packets') if (isinstance(cdec0, dict) and cdec0.get('paradigm') == 'flf2v' and len(rows) == 1) else None
        if isinstance(sub_pkts, list) and len(sub_pkts) >= 2:
            total_dur = max(0.0, float(rows[0].get('t_end') or 0) - float(rows[0].get('t_start') or 0))
            pair_dur = round(total_dur / len(sub_pkts), 3) if total_dur > 0 else 0.0
            for sp in sub_pkts:
                if not isinstance(sp, dict):
                    continue
                row_copy = dict(rows[0])
                if pair_dur > 0:
                    p0 = float(rows[0].get('t_start') or 0) + (int(sp.get('pair_index', 1)) - 1) * pair_dur
                    row_copy['t_start'] = f'{p0:.3f}'
                    row_copy['t_end'] = f'{p0 + pair_dur:.3f}'
                sub_dec = dict(cdec0)
                sub_dec.pop('sub_packets', None)
                sub_dec['start_frame'] = sp.get('start_frame')
                sub_dec['end_frame'] = sp.get('end_frame')
                sub_dec['start_frame_aspect'] = sp.get('start_frame_aspect') or cdec0.get('start_frame_aspect')
                sub_dec['end_frame_aspect'] = sp.get('end_frame_aspect') or cdec0.get('end_frame_aspect')
                sub_dec['end_source'] = 'end_panel'
                sub_dec['pair_index'] = int(sp.get('pair_index') or 1)
                sub_dec['recommended_head_trim_frames'] = int(sp.get('recommended_head_trim_frames') or 0)
                work_items.append(([row_copy], sub_dec))
        else:
            work_items.append((rows, cdec0))

    all_narration_segments: list[dict[str, Any]] = []
    for idx, (rows, cdec_override) in enumerate(work_items, 1):
        vpr_text, side, refplan, nar_segs = _build_gen_packet(
            idx, rows, sources, fixed,
            aspect=aspect, audio_path=audio_path,
            prompt_language=prompt_language, target_model=resolved_model,
            surface=surface, cut_decision=cdec_override,
            model_facts=model_facts_doc, node_alloc=node_alloc,
            baseline_pin=baseline_pin,
            non_silent_enforced=non_silent_enforced,
        )
        all_narration_segments.extend(nar_segs)
        vpr_path = dest / f'VPR-{idx:02d}.md'
        map_path = dest / f'VPR-{idx:02d}.map.json'
        rp_path = dest / f'VPR-{idx:02d}.refplan.json'
        entry: dict[str, Any] = {
            'gen': side['gen'],
            'cuts': [s['cut'] for s in side['shots']],
            'duration_s': side['duration_s'],
            'paradigm': side.get('generation_mode'),
            'paradigm_style': side.get('paradigm_prompt_style'),
            'vpr_path': str(vpr_path),
            'map_path': str(map_path),
        }
        if side.get('transition_archetype'):
            entry['transition_archetype'] = side['transition_archetype']
        if side.get('recommended_head_trim_frames') is not None:
            entry['recommended_head_trim_frames'] = side['recommended_head_trim_frames']
        if side.get('next_head_trim_frames') is not None:
            entry['next_head_trim_frames'] = side['next_head_trim_frames']
        if side.get('pair_index') is not None:
            entry['pair_index'] = side['pair_index']
        if write_files:
            vpr_path.write_text(vpr_text, encoding='utf-8')
            map_path.write_text(json.dumps(side, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
            if refplan is not None:
                rp_path.write_text(json.dumps(refplan, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
                entry['refplan_path'] = str(rp_path)
            if (project / '04_board/direction/direction-packet-v1.json').is_file():
                try:
                    import direction_compile as dc  # noqa: PLC0415
                    if dc.mode() != 'off':
                        dc.attach(project, map_path, max_prompt_chars=(model_profile or {}).get('max_prompt_chars'))
                        side = json.loads(map_path.read_text(encoding='utf-8'))
                except (OSError, ValueError, KeyError, ImportError) as exc:
                    non_silent_warnings.append(f'DES-80: direction_compile.attach failed for {side.get("gen")}: {exc}')
            if model_profile is not None:
                _genre_ctx = None
                if isinstance(sources.get('gpr'), dict) and sources['gpr']:
                    try:
                        from genre_crosswalk import resolve_genre_context as _rgc  # noqa: PLC0415
                        _genre_ctx = _rgc(sources['gpr'])
                    except (ImportError, ValueError):
                        _genre_ctx = None
                compiled = compile_for_model(
                    vpr_text, side, model_profile=model_profile,
                    refplan=refplan, target_model=resolved_model,
                    model_facts=model_facts_doc,
                    genre_context=_genre_ctx,
                )
                safe_model = resolved_model.replace('/', '_')
                c_txt = dest / f'VPR-{idx:02d}.{safe_model}.compiled.txt'
                c_pay = dest / f'VPR-{idx:02d}.{safe_model}.payload.json'
                c_txt.write_text(compiled['compiled_prompt'], encoding='utf-8')
                c_pay.write_text(json.dumps({
                    'target_model': compiled['target_model'],
                    'provider': compiled['provider'],
                    'dialect': compiled['dialect'],
                    'prompt': compiled['compiled_prompt'],
                    'negative_prompt': compiled['negative_prompt'],
                    'negative_rewrite_notes': compiled['negative_rewrite_notes'],
                    'provider_params': compiled['provider_params'],
                    'compatibility': compiled['compatibility'],
                }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
                entry['compiled_txt'] = str(c_txt)
                entry['payload_json'] = str(c_pay)
                entry['compatibility_ok'] = compiled['compatibility']['ok']
                entry['compiled_sha256'] = hashlib.sha256(c_txt.read_bytes()).hexdigest()
            rel_vpr = vpr_path.relative_to(project).as_posix() if vpr_path.is_relative_to(project) else str(vpr_path)
            rel_map = map_path.relative_to(project).as_posix() if map_path.is_relative_to(project) else str(map_path)
            rec: dict[str, Any] = {'gen': side['gen'], 'prompt': rel_vpr, 'map': rel_map,
                                   'target_model': resolved_model, 'host': surface['host']}
            if refplan is not None:
                rec['refplan'] = rp_path.relative_to(project).as_posix() if rp_path.is_relative_to(project) else str(rp_path)
            for key in ('compiled_txt', 'payload_json'):
                if entry.get(key):
                    artifact_path = Path(entry[key])
                    rec[key] = artifact_path.relative_to(project).as_posix() if artifact_path.is_relative_to(project) else str(artifact_path)
            if entry.get('compiled_sha256'):
                rec['compiled_sha256'] = entry['compiled_sha256']
            if entry.get('compatibility_ok') is not None:
                rec['compatibility_ok'] = entry['compatibility_ok']
            if side.get('recommended_head_trim_frames'):
                rec['recommended_head_trim_frames'] = side['recommended_head_trim_frames']
            if side.get('next_head_trim_frames'):
                rec['next_head_trim_frames'] = side['next_head_trim_frames']
            if side.get('transition_archetype'):
                rec['transition_archetype'] = side['transition_archetype']
            batch_entries.append(rec)
        if entry.get('compiled_txt'):
            compiled = Path(entry['compiled_txt']).read_text(encoding='utf-8')
            lost = [c for c in entry['cuts'] if sources.get('shot_actions', {}).get(c, '')[:24] not in compiled]
            if lost:
                sources['content_warnings'].append(
                    f"{entry['gen']}: submission text drops the action of {len(lost)} cut(s) ({', '.join(lost[:4])}); "
                    'compile with scene_prompt_compile.py instead')
        packets.append(entry)

    narration_plan: dict[str, Any] = {
        'format': 'narration-plan/1',
        'design_stage': 'preproduction',
        'execution_stage': 'production',
        'mix_stage': 'postproduction',
        'default_tts_backend': 'typecast',
        'voice_clone_backend': 'fish-audio',
        'fallback': 'video_model_native',
        'segments': all_narration_segments,
    }
    narration_plan_path: str | None = None
    kf_plan_path: str | None = None
    canvas_graph_path: str | None = None
    transpiled_path: str | None = None
    if write_files and batch_entries:
        if all_narration_segments:
            np_path = dest / 'narration-plan-v1.json'
            np_path.write_text(json.dumps(narration_plan, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
            narration_plan_path = str(np_path)
        batch_path = dest / 'batch.json'
        runtime_s = str(header.get('runtime_s') or (sources['board_rows'][-1].get('t_end') if sources['board_rows'] else '0'))
        batch_doc: dict[str, Any] = {
            'batch_id': project.name,
            'index': '04_board/index.csv',
            'runtime_s': runtime_s,
            'target_model': resolved_model,
            'target_host': surface['host'],
            'topology': surface['topology'],
            'audio_path': audio_path,
            'non_silent_enforced': non_silent_enforced,
            'packets': batch_entries,
        }
        if all_narration_segments:
            batch_doc['narration_plan'] = narration_plan
        batch_path.write_text(json.dumps(batch_doc, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        kf_path = dest / 'keyframe-plan-v1.json'
        kf_path.write_text(json.dumps(kf_plan, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        kf_plan_path = str(kf_path)
        if surface['topology'] == 'node_canvas' or emit_canvas_graph:
            import sys as _sys
            prod_root = Path(__file__).resolve().parents[3] / 'video-production-skills'
            if str(prod_root) not in _sys.path:
                _sys.path.insert(0, str(prod_root))
            from production.canvas_graph import build_canvas_graph, transpile_canvas_graph  # noqa: PLC0415
            cg = build_canvas_graph(project, host=surface['host'], target_model=resolved_model, manifest_path=batch_path)
            cg_file = dest / 'canvas-graph-v1.json'
            cg_file.write_text(cg.model_dump_json(indent=2) + '\n', encoding='utf-8')
            canvas_graph_path = str(cg_file)
            tp = transpile_canvas_graph(cg)
            tp_file = dest / f"{surface['host']}.transpiled.json"
            tp_file.write_text(json.dumps(tp, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
            transpiled_path = str(tp_file)

    return {
        'ok': True,
        'project': str(project),
        'target_model': resolved_model,
        'host': surface['host'],
        'topology': surface['topology'],
        'prompt_language': prompt_language,
        'gen_count': len(packets),
        'audio_path': audio_path,
        'non_silent_enforced': non_silent_enforced,
        'warnings': non_silent_warnings + sources['content_warnings'],
        'narration_plan_path': narration_plan_path,
        'narration_segment_count': len(all_narration_segments),
        'paradigm_counts': kf_plan['paradigm_counts'],
        'keyframe_plan_path': kf_plan_path,
        'canvas_graph_path': canvas_graph_path,
        'transpiled_path': transpiled_path,
        'sources_found': {
            'direction_brief': bool(sources['brief']),
            'gpr': bool(sources['gpr']),
            'directing_plan': bool(sources['dplan']),
            'direction_packet': bool(sources['dir_packet']),
            'sonic_compile': bool(sources['sonic_compile']),
            'conti_cams': len(sources['conti']['cams']),
            'conti_cuts': len(sources['conti']['cnt_by_cut']),
            'scr_cut_actions': len(sources['scr_cut_actions']),
            'wardrobes': len(sources['wardrobes']),
            'ledger_refs': len(sources['ledger_refs']),
            'characters': len(sources['characters']),
            'locations': len(sources['locations']),
            'screenplay_lines': len(sources['scr_lines']),
            'board_rows': len(sources['board_rows']),
            'diegetic_clauses': len(sources['diegetic_clauses']),
        },
        'packets': packets,
    }
