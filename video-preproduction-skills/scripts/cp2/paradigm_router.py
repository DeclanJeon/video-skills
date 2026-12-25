"""Universal Conditioning Paradigm Router & Surface Detector (DES-47).

Separates two orthogonal axes:
  1. Conditioning paradigm (per cut / GEN): t2v | i2v | flf2v | keyframe_multi | r2v | video_edit | video_extend
  2. Execution topology (per host surface): flat_call | node_canvas

Pure functions where possible; reads host recipes from `references/host-recipes/*.yaml`
and discovers existing storyboard panels across canonical project directories.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

import yaml

CHAIN_RELATIONS = frozenset({'continuous_action', 'angle_change', 'reaction', 'spatial_move'})
FLF_TRANSITION_RULES = frozenset({
    'in_camera_seam', 'match_cut', 'match_cut_graphic', 'match_cut_action',
    'occlusion_transition', 'rack_focus', 'whip_pan', 'pass_through', 'orbit_reveal',
    'same_pose_relight', 'doorframe_wipe_warp', 'momentum_match_cut',
    'axial_center_snap', 'pose_locked_outfit_snap',
})

_ARCHETYPE_DETECT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ('same_pose_relight', re.compile(r'\b(?:same[\s_-]?pose[\s_-]?relight|relight[\s_-]?flip|pose[\s_-]?locked[\s_-]?relight|lighting[\s_-]?flip)\b|포즈\s*고정\s*조명|조명\s*반전', re.I)),
    ('pose_locked_outfit_snap', re.compile(r'\b(?:pose[\s_-]?locked[\s_-]?outfit[\s_-]?snap|outfit[\s_-]?snap|costume[\s_-]?swap[\s_-]?locked)\b|포즈\s*고정\s*의상|의상\s*스냅', re.I)),
    ('doorframe_wipe_warp', re.compile(r'\b(?:doorframe[\s_-]?wipe[\s_-]?warp|doorframe[\s_-]?wipe|pillar[\s_-]?warp|era[\s_-]?door[\s_-]?wipe)\b|문틀\s*와이프|기둥\s*워프', re.I)),
    ('momentum_match_cut', re.compile(r'\b(?:momentum[\s_-]?match[\s_-]?cut|vector[\s_-]?match[\s_-]?cut|weight[\s_-]?shift[\s_-]?match)\b|모멘텀\s*매치|운동\s*매치\s*컷', re.I)),
    ('axial_center_snap', re.compile(r'\b(?:axial[\s_-]?center[\s_-]?snap|symmetry[\s_-]?snap|one[\s_-]?point[\s_-]?reset)\b|중앙\s*대칭\s*스냅|1점\s*투시\s*리셋', re.I)),
    ('pass_through', re.compile(r'\b(?:pass[\s_-]?through|fly[\s_-]?through|zoom[\s_-]?through|through[\s_-]?(?:door|window|portal|aperture))\b|통과\s*전환|문\s*통과', re.I)),
    ('whip_pan', re.compile(r'\b(?:whip[\s_-]?pan|swish[\s_-]?pan)\b|휩\s*팬', re.I)),
    ('rack_focus', re.compile(r'\b(?:rack[\s_-]?focus|focus[\s_-]?pull|depth[\s_-]?shift)\b|래크\s*포커스|초점\s*이동', re.I)),
    ('orbit_reveal', re.compile(r'\b(?:orbit[\s_-]?reveal|drone[\s_-]?orbit|180[\s_-]?orbit|arc[\s_-]?reveal|\borbit\b)\b|오빗\s*리빌|180도\s*회전', re.I)),
    ('match_cut_impact', re.compile(r'\b(?:match[\s_-]?cut(?:_(?:action|graphic|impact))?|hard[\s_-]?cut[\s_-]?impact|impact[\s_-]?cut|shoe[\s_-]?impact)\b|매치\s*컷|타격\s*전환', re.I)),
    ('occlusion_transition', re.compile(r'\b(?:occlusion[\s_-]?transition|foreground[\s_-]?wipe|object[\s_-]?wipe|\bwipe\b|ink[\s_-]?morph)\b|오클루전|차폐\s*전환|와이프\s*전환', re.I)),
)


def infer_transition_archetype(row: dict[str, Any] | None) -> str:
    """Infer canonical FLF2V transition archetype (DES-91) from a board row."""
    if not isinstance(row, dict):
        return 'seamless_bridge'
    explicit = str(row.get('transition_archetype') or '').strip().lower().replace('-', '_')
    if explicit:
        for name, pat in _ARCHETYPE_DETECT_PATTERNS:
            if explicit == name or pat.search(explicit):
                return name
        if explicit in ('seamless', 'seamless_bridge', 'continuous', 'smooth', 'bridge'):
            return 'seamless_bridge'
    blob = ' '.join(
        str(row.get(k) or '')
        for k in ('transition_rule', 'transition_out', 'transition', 'camera_motion', 'camera', 'notes')
    )
    for name, pat in _ARCHETYPE_DETECT_PATTERNS:
        if pat.search(blob):
            return name
    return 'seamless_bridge'


def _shot_scale_rank(val: Any) -> int | None:
    tok = str(val or '').strip().upper().split('/')[0].split()[0] if str(val or '').strip() else ''
    return _SHOT_SCALE_ORDER.get(tok)


def check_flf2v_pair_compatibility(
    row: dict[str, Any] | None,
    next_row: dict[str, Any] | None,
    start_info: dict[str, Any] | None,
    end_info: dict[str, Any] | None,
    *,
    transition_archetype: str = 'seamless_bridge',
    duration_s: float | None = None,
) -> dict[str, Any]:
    """Evaluate visual/temporal compatibility of a start->end FLF2V pair (DES-91)."""
    issues: list[dict[str, str]] = []
    scale_a = _shot_scale_rank((row or {}).get('shot_size') or (row or {}).get('panel_scale'))
    scale_b = _shot_scale_rank((next_row or {}).get('shot_size') or (next_row or {}).get('panel_scale'))
    scale_delta: int | None = abs(scale_a - scale_b) if (scale_a is not None and scale_b is not None) else None
    if scale_delta is not None and scale_delta >= 4 and transition_archetype == 'seamless_bridge':
        issues.append({
            'code': 'scale_jump',
            'severity': 'warning',
            'message': f'FLF2V shot scale jump ({scale_delta} ranks) without explicit whip_pan/pass_through/match_cut_impact/occlusion_transition risks morphing pop',
        })
    if scale_delta is not None and scale_delta >= 2 and transition_archetype in ('same_pose_relight', 'pose_locked_outfit_snap'):
        issues.append({
            'code': 'pose_lock_scale_drift',
            'severity': 'warning',
            'message': f'{transition_archetype} requires locked framing/posture, but shot scale shifts by {scale_delta} ranks',
        })
    s_asp = (start_info or {}).get('aspect')
    e_asp = (end_info or {}).get('aspect')
    if s_asp and e_asp and not aspects_match(s_asp, e_asp):
        issues.append({
            'code': 'aspect_mismatch',
            'severity': 'error',
            'message': f'start/end aspect mismatch: {s_asp} vs {e_asp}',
        })
    if isinstance(row, dict) and isinstance(next_row, dict):
        chars_a = {_base_id(c) for c in _split_list(row.get('characters_visible')) if _base_id(c)}
        chars_b = {_base_id(c) for c in _split_list(next_row.get('characters_visible')) if _base_id(c)}
        if chars_a and chars_b and len(chars_a ^ chars_b) >= 2 and transition_archetype == 'seamless_bridge':
            issues.append({
                'code': 'character_count_mismatch',
                'severity': 'warning',
                'message': f'character set changes sharply across seamless FLF2V boundary ({sorted(chars_a)} -> {sorted(chars_b)})',
            })
        lgt_a = _base_id(row.get('lighting'))
        lgt_b = _base_id(next_row.get('lighting'))
        if lgt_a and lgt_b and lgt_a != lgt_b and transition_archetype in ('seamless_bridge', 'pose_locked_outfit_snap'):
            issues.append({
                'code': 'lighting_shift_unbridged',
                'severity': 'warning',
                'message': f'lighting ID shifts ({lgt_a} -> {lgt_b}) without explicit transition archetype',
            })
    dur = duration_s
    if dur is None and isinstance(row, dict):
        try:
            t0 = float(row.get('t_start'))
            t1 = float(row.get('t_end'))
            if t1 > t0:
                dur = t1 - t0
        except (TypeError, ValueError):
            dur = None
    if dur is not None and dur > 0:
        if dur < 2.0:
            issues.append({
                'code': 'duration_too_short',
                'severity': 'warning',
                'message': f'FLF2V duration ({dur:.1f}s) < 2.0s may force rushed morphing',
            })
        elif dur > 8.0 and not (row or {}).get('mid_beats'):
            issues.append({
                'code': 'duration_too_long_unanchored',
                'severity': 'warning',
                'message': f'FLF2V duration ({dur:.1f}s) > 8.0s without mid_beats risks floating slow-motion',
            })
    return {
        'compatible': not any(i['severity'] == 'error' for i in issues),
        'scale_delta': scale_delta,
        'transition_archetype': transition_archetype,
        'issues': issues,
    }
INSERT_SHOT_SIZES = frozenset({'INSERT'})
DIEGETIC_EXCEPTIONS = frozenset({'onscreen_text', 'product_detail'})
_DIEGETIC_CUE_RE = re.compile(
    r'(?:(?<![A-Za-z0-9])(?:(?<!\bto\s)(?<!\bat\s)screen(?!\s+(?:left|right|center|top|bottom)\b)|smartphone|phone|phone_insert|pass_alert|vip_pass|sy[-_]?05|github|contract|clause|'
    r'dual_monitors|floor_insert|monitor|display|badge|card|sign|label|sticker|notebook|note|letter|'
    r'document|interface|ui|hud|text|logo|notification|ticket|screenplay|headline|caption)(?![A-Za-z0-9]))|'
    r'스마트폰|휴대폰|화면(?!\s*(?:좌|우|왼쪽|오른쪽|중앙))|모니터|명함|사원증|스티커|라벨|통지서|서류|문서|간판|글씨|문자|알림|티켓|패스|노트|카드|계약서',
    re.I,
)
_MAJOR_CAMERA_MOVE_RE = re.compile(
    r'\b(?:push[\s_-]?in|pull[\s_-]?out|dolly|crane|orbit|arc|tracking|whip[\s_-]?pan|reveal|rack[\s_-]?focus|tilt|pan|zoom|pedestal|truck|boom|handheld|fpv|steadicam|barrel[\s_-]?roll)\b|'
    r'푸시\s*인|풀\s*아웃|돌리|크레인|오비트|트래킹|휩\s*팬|래크\s*포커스|틸트|팬|줌|트럭|핸드헬드',
    re.I,
)
_SHOT_SCALE_ORDER = {
    'ELS': 0, 'EWS': 0, 'LS': 1, 'WS': 1, 'FS': 2, 'MFS': 2, 'MWS': 2, 'MS': 3, 'MCU': 4, 'OTS': 4, 'CU': 5, 'ECU': 6, 'INSERT': 6,
}

PARADIGM_STYLE_MAP: dict[str, str] = {
    't2v': 't2v_full',
    'i2v': 'delta_motion',
    'flf2v': 'transition_bridge',
    'keyframe_multi': 'keyframe_sequence',
    'r2v': 'multishot_director',
    'video_edit': 'skin_and_sync',
    'video_extend': 'continuation_delta',
}

_PANEL_DIRS = (
    '05_panels',
    '05_sheet/panels',
    '05_sheet/images/panels',
    '05_sheet/IMG',
    '05_sheets',
)
_IMAGE_EXTS = ('.png', '.jpg', '.jpeg', '.webp')


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _base_id(val: Any) -> str:
    return str(val or '').split('@', 1)[0].split('#', 1)[0].split('(', 1)[0].strip()


def _split_list(val: Any) -> list[str]:
    if isinstance(val, list):
        return [str(v).strip() for v in val if str(v).strip()]
    out: list[str] = []
    for item in str(val or '').split(';'):
        s = item.strip()
        if s and s.lower() not in ('none', 'n/a', 'tbd', '-'):
            out.append(s)
    return out


def normalize_paradigm(raw: str | None, *, frame_count: int | None = None) -> str:
    """Normalize provider/user mode aliases into the canonical ConditioningParadigm."""
    s = str(raw or 't2v').strip().lower().replace('-', '_')
    if s in ('first_last_frame', 'flf', 'flf2v', 'start_end', 'flow_animate_start_end', 'video_flf', 'firstlastframetovideo'):
        return 'flf2v'
    if s == 'frames2video':
        if frame_count is not None and frame_count >= 2:
            return 'flf2v'
        return 'i2v'
    if s in ('i2v_first', 'first_frame', 'i2v', 'flow_animate_start', 'video_i2v', 'imagetovideo'):
        return 'i2v'
    if s in ('keyframe_multi', 'keyframes', 'multi_keyframe', 'multikeyframetovideo'):
        return 'keyframe_multi'
    if s in ('r2v', 'm2v', 'mixed2video', 'r2v_ingredients', 'ingredients', 'multimodal', 'multi_modal', 'flow_ingredients', 'video_refs', 'referencetovideo'):
        return 'r2v'
    if s in ('video_edit', 'v2v', 'v2v_motion', 'previs_v2v', 'videotovideo'):
        return 'video_edit'
    if s in ('video_extend', 'extend', 'flow_extend'):
        return 'video_extend'
    if s in ('t2v', 'text2video', 'flow_video', 'video_t2v', 'emptylatentvideo'):
        return 't2v'
    return s


_PHASE_ANCHOR_PRIORITY = {
    'impact_ecu': 5,
    'finisher': 4,
    'launch': 4,
    'recoil': 3,
    'anticipation': 3,
    'lock_on': 2,
    'spatial_move': 1,
    'approach': 1,
}


def _anchor_keyframes(panels: list[dict[str, Any]], *, max_slots: int = 4) -> list[dict[str, Any]]:
    """Select up to `max_slots` keyframes keeping first, last, and highest-inflection intermediates in order."""
    if len(panels) <= max_slots:
        return list(panels)
    if max_slots <= 1:
        return [panels[0]]
    if max_slots == 2:
        return [panels[0], panels[-1]]
    mid_slots = max_slots - 2
    intermediates = list(enumerate(panels[1:-1], start=1))
    # Prefer panels tagged with high biomechanical phase; otherwise spread evenly across the middle span
    def _rank(pair: tuple[int, dict[str, Any]]) -> tuple[int, float]:
        idx, item = pair
        ph = str(item.get('phase') or '').strip().lower()
        prio = _PHASE_ANCHOR_PRIORITY.get(ph, 0)
        # Evenness tie-breaker prefers indices closest to evenly spaced targets
        targets = [(len(panels) - 1) * (j + 1) / (mid_slots + 1) for j in range(mid_slots)]
        dist = min(abs(idx - t) for t in targets)
        return (-prio, dist)

    picked = sorted(sorted(intermediates, key=_rank)[:mid_slots], key=lambda pair: pair[0])
    return [panels[0]] + [item for _, item in picked] + [panels[-1]]


def default_style_for_mode(mode: str | None) -> str:
    """Return the default prompt prose style for a canonical ConditioningParadigm."""
    return PARADIGM_STYLE_MAP.get(normalize_paradigm(mode), 't2v_full')


def load_host_recipes(root: Path | None = None) -> dict[str, dict[str, Any]]:
    base = (root or _repo_root()) / 'references' / 'host-recipes'
    recipes: dict[str, dict[str, Any]] = {}
    if not base.is_dir():
        return recipes
    for path in sorted(base.glob('*.yaml')):
        data = yaml.safe_load(path.read_text(encoding='utf-8'))
        if isinstance(data, dict) and data.get('id'):
            recipes[str(data['id'])] = data
    return recipes


def detect_host_from_probe(
    live_probe: dict[str, Any] | None = None,
    header: dict[str, Any] | None = None,
) -> str:
    """Infer host recipe ID from runtime tool probe payloads or board index header."""
    if isinstance(live_probe, dict):
        probe_host = str(live_probe.get('host') or live_probe.get('host_id') or '').strip().lower()
        if probe_host:
            return probe_host
        raw = json.dumps(live_probe, ensure_ascii=False).lower()
        modes = {str(m).lower() for m in (live_probe.get('modes') or live_probe.get('supported_modes') or [])}
        tools = {str(t).lower() for t in (live_probe.get('tools') or [])}
        if 'first_last_frame' in modes and 'm2v' in modes:
            return 'dreamina_canvas'
        if 'dreamina' in raw or ('canvas' in raw and 'first_last_frame' in raw):
            return 'dreamina_canvas'
        if 'director_studio' in raw or ('frames2video' in modes and 'mixed2video' in modes) or 'create_director_studio' in tools:
            return 'newtake_canvas'
        if 'creative_flow' in raw or 'flow_node_types' in raw or 'creative_add_flow_node' in tools:
            return 'elevenlabs_flow'
        if 'class_type' in live_probe or any(isinstance(v, dict) and 'class_type' in v for v in live_probe.values()):
            return 'comfyui_graph'
        if 'flow_project_uuid' in live_probe or 'gemflow' in raw or live_probe.get('via') == 'flow':
            return 'gemflow_flow'

    if isinstance(header, dict):
        for key in ('target_host', 'execution_host', 'host'):
            val = str(header.get(key) or '').strip()
            if val:
                return val
    return 'standard_api'


_HOST_ALIASES = {
    'gflow': 'gemflow_flow',
    'dreamina': 'dreamina_canvas',
    'newtake': 'newtake_canvas',
    'elevenlabs': 'elevenlabs_flow',
}


def resolve_surface(
    target_model: str,
    *,
    host: str | None = None,
    model_profile: dict[str, Any] | None = None,
    model_facts: dict[str, Any] | None = None,
    live_probe: dict[str, Any] | None = None,
    header: dict[str, Any] | None = None,
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """Resolve effective execution topology, paradigm map, binding syntax, and constraints."""
    recipes = load_host_recipes(repo_root)
    chosen_host = str(host or '').strip()
    if not chosen_host or chosen_host.lower() == 'auto':
        chosen_host = detect_host_from_probe(live_probe, header)
    chosen_host = _HOST_ALIASES.get(chosen_host.lower(), chosen_host)
    recipe = recipes.get(chosen_host) or recipes.get('standard_api') or {
        'id': 'standard_api',
        'topology': 'flat_call',
        'tool_family': 'rest_sdk',
        'paradigm_map': {k: k for k in PARADIGM_STYLE_MAP},
        'binding_syntax': 'dialect_slot',
        'constraints': {'flf2v_requires_matching_aspect': True},
    }
    recipe_id = str(recipe['id'])
    paradigm_map = {str(k): str(v) for k, v in (recipe.get('paradigm_map') or {}).items()}
    host_paradigms = set(paradigm_map.keys())

    if model_profile and isinstance(model_profile.get('supported_modes'), list) and model_profile['supported_modes']:
        model_modes = {normalize_paradigm(m) for m in model_profile['supported_modes']}
        effective = sorted(host_paradigms & model_modes)
    else:
        effective = sorted(host_paradigms)

    # Intersect with verified model_facts.mode_reference_caps if present
    fdict = (model_facts or {}).get('facts') or {}
    mrc = fdict.get('mode_reference_caps')
    if isinstance(mrc, dict) and mrc.get('status') == 'verified' and isinstance(mrc.get('value'), dict):
        verified_modes = {normalize_paradigm(k) for k, v in mrc['value'].items() if isinstance(v, dict)}
        if verified_modes:
            inter = sorted(set(effective) & verified_modes)
            if inter:
                effective = inter

    if not effective:
        effective = sorted(host_paradigms)

    # Preserve canonical priority ordering
    order = ['t2v', 'i2v', 'flf2v', 'keyframe_multi', 'r2v', 'video_edit', 'video_extend']
    effective.sort(key=lambda m: order.index(m) if m in order else 99)

    constraints = dict(recipe.get('constraints') or {})
    if isinstance(live_probe, dict) and isinstance(live_probe.get('constraints'), dict):
        constraints.update(live_probe['constraints'])

    supports_multishot = bool((model_profile or {}).get('supports_multishot_timeline', True))
    return {
        'host': recipe_id,
        'topology': str(recipe.get('topology') or 'flat_call'),
        'tool_family': str(recipe.get('tool_family') or 'rest_sdk'),
        'binding_syntax': str(recipe.get('binding_syntax') or 'dialect_slot'),
        'target_model': target_model,
        'effective_paradigms': effective,
        'paradigm_map': paradigm_map,
        'ports': dict(recipe.get('ports') or {}),
        'constraints': constraints,
        'supports_multishot_timeline': supports_multishot,
        'node_reference_format': recipe.get('node_reference_format'),
        'edge_reference_format': recipe.get('edge_reference_format'),
    }


def _image_dimensions(path: Path) -> tuple[int, int] | None:
    if not path.is_file():
        return None
    try:
        from PIL import Image  # noqa: PLC0415
        with Image.open(path) as im:
            w, h = im.size
            if w > 0 and h > 0:
                return int(w), int(h)
    except Exception:
        return None
    return None


def aspect_label(size: tuple[int, int] | None) -> str | None:
    if not size or size[0] <= 0 or size[1] <= 0:
        return None
    w, h = size
    g = math.gcd(w, h)
    rw, rh = w // g, h // g
    ratio = w / h
    common = (
        ('16:9', 16 / 9),
        ('9:16', 9 / 16),
        ('1:1', 1.0),
        ('4:3', 4 / 3),
        ('3:4', 3 / 4),
        ('21:9', 21 / 9),
    )
    for lbl, target in common:
        if abs(ratio - target) / target <= 0.04:
            return lbl
    return f'{rw}:{rh}'


def aspects_match(a: str | None, b: str | None) -> bool:
    if not a or not b:
        return True
    if a == b:
        return True
    try:
        aw, ah = (float(x) for x in a.split(':', 1))
        bw, bh = (float(x) for x in b.split(':', 1))
        ra, rb = aw / ah, bw / bh
        return abs(ra - rb) / max(ra, rb) <= 0.05
    except (ValueError, ZeroDivisionError):
        return a.strip().lower() == b.strip().lower()


def _panel_sort_key(panel_id: str) -> tuple[int, int, str]:
    pid = panel_id.upper()
    if pid.endswith(('-START', '-OPEN', '-P01', '-P1')):
        return (0, 1, pid)
    if pid.endswith(('-END', '-CLOSE', '-OUT')):
        return (9, 999, pid)
    m = re.search(r'-P0*(\d+)$', pid)
    if m:
        return (1, int(m.group(1)), pid)
    return (2, 0, pid)


def _panel_id_belongs_to_cut(stem: str, cut_id: str) -> bool:
    u_stem = stem.upper()
    u_cut = cut_id.upper()
    return u_stem == u_cut or u_stem.startswith(u_cut + '-') or u_stem.startswith(u_cut + '_')


def discover_cut_panels(
    project: Path,
    board_rows: list[dict[str, Any]],
    ledger_refs: dict[str, dict[str, Any]] | None = None,
    *,
    pins_by_path: dict[str, dict[str, Any]] | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Discover per-cut storyboard panel assets across all canonical panel directories + ledger."""
    project = project.resolve()
    cuts = [str(r.get('cut') or '').strip() for r in board_rows if (r.get('cut') or '').strip()]
    found: dict[str, dict[str, dict[str, Any]]] = {c: {} for c in cuts}
    path_index = pins_by_path or {}

    def _register(cut_id: str, panel_id: str, abs_path: Path, asset_ref: str | None = None) -> None:
        if not abs_path.is_file():
            return
        try:
            rel = abs_path.relative_to(project).as_posix()
        except ValueError:
            rel = str(abs_path)
        key = panel_id.upper()
        if key in found[cut_id]:
            return
        if not asset_ref and rel in path_index:
            asset_ref = str(path_index[rel].get('pin') or path_index[rel].get('asset') or '')
        dims = _image_dimensions(abs_path)
        found[cut_id][key] = {
            'panel_id': panel_id,
            'path': rel,
            'abs_path': str(abs_path),
            'asset': asset_ref,
            'width': dims[0] if dims else None,
            'height': dims[1] if dims else None,
            'aspect': aspect_label(dims),
        }

    # 1. Explicit panel dirs in priority order
    for rel_dir in _PANEL_DIRS:
        pdir = project / rel_dir
        if not pdir.is_dir():
            continue
        for fp in sorted(pdir.iterdir()):
            if not fp.is_file() or fp.suffix.lower() not in _IMAGE_EXTS:
                continue
            for cut_id in cuts:
                if _panel_id_belongs_to_cut(fp.stem, cut_id):
                    _register(cut_id, fp.stem, fp)

    # 2. Cells JSON mapping under 05_sheet/
    sheet_dir = project / '05_sheet'
    if sheet_dir.is_dir():
        for cf in sorted(sheet_dir.glob('SHT-*.cells.json')):
            try:
                data = json.loads(cf.read_text(encoding='utf-8'))
            except (OSError, json.JSONDecodeError):
                continue
            cells = data.get('cells') if isinstance(data, dict) else None
            if not isinstance(cells, list):
                continue
            for cell in cells:
                if not isinstance(cell, dict):
                    continue
                pid = str(cell.get('panel_id') or cell.get('id') or '').strip()
                p_rel = str(cell.get('source_path') or cell.get('path') or '').strip()
                if not pid or not p_rel:
                    continue
                p_abs = (project / p_rel) if not Path(p_rel).is_absolute() else Path(p_rel)
                for cut_id in cuts:
                    if _panel_id_belongs_to_cut(pid, cut_id):
                        _register(cut_id, pid, p_abs)

    # 3. Ledger PNL-* / IMG-* entries
    for aid, meta in (ledger_refs or {}).items():
        if not str(aid).startswith(('PNL-', 'IMG-', 'REF-PNL-')):
            continue
        rel = str(meta.get('path') or '')
        if not rel:
            continue
        p_abs = project / rel
        stem = Path(rel).stem
        for cut_id in cuts:
            if _panel_id_belongs_to_cut(str(aid), cut_id) or _panel_id_belongs_to_cut(stem, cut_id):
                _register(cut_id, stem or str(aid), p_abs, asset_ref=str(meta.get('asset') or aid))

    return {
        cut_id: sorted(items.values(), key=lambda x: _panel_sort_key(str(x['panel_id'])))
        for cut_id, items in found.items()
    }


def _is_diegetic_insert(row: dict[str, Any]) -> bool:
    shot_size = str(row.get('shot_size') or row.get('panel_scale') or '').strip().upper().split('/')[0]
    res_exc = str(row.get('resolution_exception') or '').strip().lower()
    if shot_size in INSERT_SHOT_SIZES:
        return True
    if res_exc in DIEGETIC_EXCEPTIONS:
        return True
    try:
        dur = float(row.get('t_end') or 0) - float(row.get('t_start') or 0)
        if 0 < dur < 1.2:
            return False  # keep sub-1.2s micro-cuts inside parent r2v beat
    except (TypeError, ValueError):
        pass
    blob = ' '.join(
        str(row.get(k) or '')
        for k in ('props', 'end_state', 'action', 'summary', 'description', 'notes')
    )
    chars_vis = str(row.get('characters_visible') or '').strip().lower()
    if _DIEGETIC_CUE_RE.search(blob) and (shot_size in ('CU', 'ECU', 'INSERT') or chars_vis.startswith('none(')):
        return True
    if _DIEGETIC_CUE_RE.search(blob) and shot_size in ('MCU', ''):
        return bool(re.search(r'(?<![A-Za-z0-9])(?:text|ui|screen|phone_insert|pass_alert|vip_pass|label|sticker|card|badge|pass)(?![A-Za-z0-9])|글씨|문자|스티커|라벨|명함|사원증|패스|화면', blob, re.I))
    return False


def _has_major_transition(row: dict[str, Any], next_row: dict[str, Any] | None) -> bool:
    trans = str(row.get('transition_rule') or row.get('transition_out') or row.get('transition') or '').strip().lower()
    if trans in FLF_TRANSITION_RULES:
        return True
    cam = str(row.get('camera_motion') or row.get('camera') or '')
    size_a = str(row.get('shot_size') or row.get('panel_scale') or '').strip().upper().split('/')[0]
    size_b = str((next_row or {}).get('shot_size') or (next_row or {}).get('panel_scale') or '').strip().upper().split('/')[0]
    if _MAJOR_CAMERA_MOVE_RE.search(cam) and size_a in _SHOT_SCALE_ORDER and size_b in _SHOT_SCALE_ORDER:
        if abs(_SHOT_SCALE_ORDER[size_a] - _SHOT_SCALE_ORDER[size_b]) >= 1:
            return True
    end_st = str(row.get('end_state') or '').strip()
    if end_st and end_st.lower() not in ('none', '{}', 'null') and _MAJOR_CAMERA_MOVE_RE.search(cam):
        return True
    return False


def _same_scene_and_loc(a: dict[str, Any], b: dict[str, Any]) -> bool:
    sa, sb = str(a.get('scene') or '').strip(), str(b.get('scene') or '').strip()
    if sa and sb and sa != sb:
        return False
    la = {_base_id(x) for x in _split_list(a.get('location')) if _base_id(x)}
    lb = {_base_id(x) for x in _split_list(b.get('location')) if _base_id(x)}
    if la and lb and not (la & lb):
        return False
    return True


def route_board_paradigms(
    board_rows: list[dict[str, Any]],
    surface: dict[str, Any],
    *,
    panels_by_cut: dict[str, list[dict[str, Any]]] | None = None,
    has_identity_or_loc_refs: bool = False,
    preprod_plan: bool = False,
    requested_paradigm: str = 'auto',
) -> dict[str, Any]:
    """Route every board cut to its optimal conditioning paradigm + keyframe plan."""
    effective = list(surface.get('effective_paradigms') or ['t2v'])
    effective_set = set(effective)
    panels = panels_by_cut or {}
    req_norm = normalize_paradigm(requested_paradigm) if requested_paradigm and requested_paradigm.lower() != 'auto' else 'auto'

    decisions: list[dict[str, Any]] = []
    additional_panels: list[dict[str, Any]] = []
    shared_boundaries: list[dict[str, Any]] = []

    for idx, row in enumerate(board_rows):
        cut_id = str(row.get('cut') or '').strip()
        if not cut_id:
            continue
        rm = str(row.get('render_mode') or '').strip().lower()
        if rm in ('still_motion', 'previs_v2v'):
            p_key = 'video_edit' if rm == 'previs_v2v' else 'still_motion'
            decisions.append({
                'cut': cut_id,
                'paradigm': p_key,
                'host_mode': (surface.get('paradigm_map') or {}).get(p_key, p_key),
                'prompt_style': 'skin_and_sync' if rm == 'previs_v2v' else 'still_only',
                'isolate_packet': True,
                'reason': f'board render_mode={rm}',
                'start_frame': None,
                'end_frame': None,
                'end_source': 'none',
            })
            continue

        cut_panels = list(panels.get(cut_id) or [])
        next_row = board_rows[idx + 1] if idx + 1 < len(board_rows) else None
        next_cut = str(next_row.get('cut') or '').strip() if next_row else ''
        next_panels = list(panels.get(next_cut) or []) if next_cut else []
        explicit_row_mode = str(row.get('paradigm') or row.get('generation_mode') or '').strip()
        explicit_end_panel = str(row.get('end_panel') or '').strip()

        start_info = cut_panels[0] if cut_panels else None
        end_info = cut_panels[-1] if len(cut_panels) >= 2 else None
        if explicit_end_panel:
            match_end = next((p for p in cut_panels if explicit_end_panel in (p.get('panel_id'), p.get('path'))), None)
            end_info = match_end or {'panel_id': explicit_end_panel, 'path': explicit_end_panel, 'aspect': start_info.get('aspect') if start_info else None}

        chosen = ''
        reason = ''
        end_source = 'none'
        isolate = False
        fallback_from: str | None = None
        fallback_reason: str | None = None
        keyframe_frames: list[dict[str, Any]] = []

        if req_norm != 'auto' or explicit_row_mode:
            target = normalize_paradigm(explicit_row_mode, frame_count=len(cut_panels)) if explicit_row_mode else req_norm
            if target in effective_set:
                chosen = target
                reason = 'explicit_override'
                isolate = chosen in ('flf2v', 'i2v', 'keyframe_multi', 'video_edit', 'video_extend')
                if chosen == 'flf2v' and end_info is not None:
                    end_source = 'end_panel'
                elif chosen == 'flf2v' and preprod_plan:
                    end_source = 'end_panel'
                    additional_panels.append({'cut': cut_id, 'panel_id': f'{cut_id}-END', 'reason': 'explicit flf2v arrival frame'})
                elif chosen == 'keyframe_multi':
                    keyframe_frames = _anchor_keyframes(cut_panels, max_slots=4)
            else:
                fallback_from = target
                fallback_reason = f'{target} unsupported on {surface.get("host")}/{surface.get("target_model")}'

        if not chosen:
            # Rule A: Diegetic text / UI / close-up prop insert isolation
            if _is_diegetic_insert(row) and 'i2v' in effective_set and (preprod_plan or start_info is not None):
                chosen = 'i2v'
                isolate = True
                reason = 'diegetic_insert_locked_first_frame'
            # Rule C: 3+ panels on one cut -> keyframe_multi (inflection-anchored + mid_beats preserved, never silently sliced)
            elif len(cut_panels) >= 3 and 'keyframe_multi' in effective_set:
                chosen = 'keyframe_multi'
                isolate = True
                reason = 'multi_keyframe_cut_panels'
                keyframe_frames = _anchor_keyframes(cut_panels, max_slots=4)
            # Rule C2: 3+ panels on a model without keyframe_multi -> overlap-chained flf2v sub_packets (when flf2v supported)
            elif len(cut_panels) >= 3 and 'flf2v' in effective_set:
                chosen = 'flf2v'
                isolate = True
                end_source = 'end_panel'
                reason = 'multi_keyframe_flf2v_chain'
            # Rule B: First + Last Frame (flf2v)
            elif 'flf2v' in effective_set and (end_info is not None or _has_major_transition(row, next_row)):
                if end_info is not None:
                    chosen = 'flf2v'
                    isolate = True
                    end_source = 'end_panel'
                    reason = 'cut_has_start_and_end_panels'
                elif next_row is not None and str(next_row.get('join_relation') or '').strip() in CHAIN_RELATIONS and _same_scene_and_loc(row, next_row):
                    next_open = next_panels[0] if next_panels else None
                    if next_open is not None and aspects_match(start_info.get('aspect') if start_info else None, next_open.get('aspect')):
                        chosen = 'flf2v'
                        isolate = True
                        end_info = next_open
                        end_source = 'shared_next_panel'
                        reason = 'chained_cut_shared_boundary_keyframe'
                        shared_boundaries.append({
                            'from_cut': cut_id,
                            'to_cut': next_cut,
                            'shared_panel': next_open['path'],
                            'panel_id': next_open['panel_id'],
                        })
                    elif preprod_plan:
                        chosen = 'flf2v'
                        isolate = True
                        end_source = 'end_panel'
                        reason = 'major_transition_planned_flf2v'
                        additional_panels.append({
                            'cut': cut_id,
                            'panel_id': f'{cut_id}-END',
                            'reason': f'arrival frame for {cut_id} transition to {next_cut}',
                            'share_with_next': next_cut,
                        })
                    else:
                        fallback_from = 'flf2v'
                        fallback_reason = 'no end frame available on disk for chained transition cut'
                elif preprod_plan:
                    chosen = 'flf2v'
                    isolate = True
                    end_source = 'end_panel'
                    reason = 'major_transition_planned_flf2v'
                    additional_panels.append({
                        'cut': cut_id,
                        'panel_id': f'{cut_id}-END',
                        'reason': f'dedicated arrival frame for {cut_id}',
                    })
                else:
                    fallback_from = 'flf2v'
                    fallback_reason = 'no end frame available on disk for non-chained transition cut'

        # Rule D: Multishot r2v vs single-frame i2v vs t2v
        if not chosen:
            if 'r2v' in effective_set and (has_identity_or_loc_refs or preprod_plan):
                chosen = 'r2v'
                isolate = False
                reason = 'ingredients_multishot_default'
            elif 'i2v' in effective_set and (preprod_plan or start_info is not None):
                chosen = 'i2v'
                isolate = True
                reason = 'single_first_frame_default'
            elif 't2v' in effective_set:
                chosen = 't2v'
                isolate = not bool(surface.get('supports_multishot_timeline', True))
                reason = 'text_to_video_default'
            else:
                chosen = effective[0]
                isolate = chosen != 'r2v'
                reason = 'surface_first_supported_mode'

        entry: dict[str, Any] = {
            'cut': cut_id,
            'paradigm': chosen,
            'host_mode': (surface.get('paradigm_map') or {}).get(chosen, chosen),
            'prompt_style': default_style_for_mode(chosen),
            'isolate_packet': isolate,
            'reason': reason,
            'start_frame': start_info['path'] if (start_info and chosen in ('i2v', 'flf2v', 'keyframe_multi')) else None,
            'start_frame_asset': start_info.get('asset') if (start_info and chosen in ('i2v', 'flf2v', 'keyframe_multi')) else None,
            'start_frame_aspect': start_info.get('aspect') if (start_info and chosen in ('i2v', 'flf2v', 'keyframe_multi')) else None,
            'end_frame': end_info['path'] if (end_info and chosen == 'flf2v') else None,
            'end_frame_asset': end_info.get('asset') if (end_info and chosen == 'flf2v') else None,
            'end_frame_aspect': end_info.get('aspect') if (end_info and chosen == 'flf2v') else None,
            'end_source': end_source if chosen == 'flf2v' else 'none',
        }
        if keyframe_frames:
            entry['keyframe_frames'] = [k['path'] for k in keyframe_frames]
            if len(cut_panels) > len(keyframe_frames):
                chosen_paths = {k['path'] for k in keyframe_frames}
                entry['all_keyframe_frames'] = [k['path'] for k in cut_panels]
                entry['mid_beats'] = [
                    {'panel_id': k.get('panel_id'), 'path': k['path'], 'index': pi + 1}
                    for pi, k in enumerate(cut_panels)
                    if k['path'] not in chosen_paths
                ]
        if chosen == 'flf2v':
            t_arch = infer_transition_archetype(row)
            compat_next = next_row if end_source == 'shared_next_panel' else None
            compat = check_flf2v_pair_compatibility(
                row, compat_next, start_info, end_info,
                transition_archetype=t_arch,
            )
            entry['transition_archetype'] = t_arch
            entry['flf2v_compatibility'] = compat
            if end_source == 'shared_next_panel' and shared_boundaries and shared_boundaries[-1].get('from_cut') == cut_id:
                shared_boundaries[-1]['transition_archetype'] = t_arch
                shared_boundaries[-1]['recommended_head_trim_frames'] = 8
                shared_boundaries[-1]['compatibility'] = compat
                entry['next_head_trim_frames'] = 8
            row_start_state = str(row.get('start_state') or '').strip()
            row_end_state = str(row.get('end_state') or '').strip()
            if row_start_state:
                entry['start_state'] = row_start_state
            if row_end_state:
                entry['end_state'] = row_end_state
        if chosen == 'flf2v' and len(cut_panels) >= 3:
            entry['all_keyframe_frames'] = [k['path'] for k in cut_panels]
            entry['sub_packets'] = [
                {
                    'pair_index': pi + 1,
                    'mode': 'flf2v',
                    'start_frame': cut_panels[pi]['path'],
                    'end_frame': cut_panels[pi + 1]['path'],
                    'start_panel_id': cut_panels[pi].get('panel_id'),
                    'end_panel_id': cut_panels[pi + 1].get('panel_id'),
                    'start_frame_aspect': cut_panels[pi].get('aspect'),
                    'end_frame_aspect': cut_panels[pi + 1].get('aspect'),
                    'recommended_head_trim_frames': 8 if pi > 0 else 0,
                }
                for pi in range(len(cut_panels) - 1)
            ]
        if fallback_from:
            entry['fallback_from'] = fallback_from
            entry['fallback_reason'] = fallback_reason
        decisions.append(entry)

    counts: dict[str, int] = {}
    for d in decisions:
        p = str(d['paradigm'])
        counts[p] = counts.get(p, 0) + 1

    return {
        'format': 'keyframe-plan/1',
        'host': surface.get('host'),
        'topology': surface.get('topology'),
        'binding_syntax': surface.get('binding_syntax'),
        'target_model': surface.get('target_model'),
        'effective_paradigms': effective,
        'paradigm_counts': counts,
        'shared_boundaries': shared_boundaries,
        'p5_additional_panels_needed': additional_panels,
        'cut_decisions': decisions,
    }
