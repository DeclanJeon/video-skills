"""DES-101: High-density cinematic acting compiler.

Compiles optional sidecar acting structures into model-aware prompt clauses while
keeping all existing sidecars (without DES-101 keys) 100% byte-identical:
  1. `acting_sub_beats`  — 2-5s emotional micro-beat progression inside long takes
                           + automatic `split_plan` for short-clip models (e.g. 8s Veo / 10s Kling).
  2. `facs_acting`       — Ekman FACS AU dual notation (natural muscle prose + AU codes)
                           backed by `performance-director/references/emotion-facs-map.csv`.
  3. `listener_reaction` — Off-screen L-Cut dialogue + 3-stage silent on-screen listener acting
                           (prevents erroneous lip-sync on silent listeners).
  4. `vocal_dynamics` & `acting_restraints`
                         — Word emphasis, breath/swallow cues, tail hold, and anti-overacting
                           guards routed through the model's negative-prompt mode.
"""
from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Any

from cp2.prompt_parse import INTERNAL_ID

DES101_KEYS = (
    "acting_sub_beats",
    "facs_acting",
    "listener_reaction",
    "vocal_dynamics",
    "acting_restraints",
    "word_triggers",
    "shot_continuity_anchors",
    "core_mandate",
    "spatial_identity_lock",
)

AU_CODE_RE = re.compile(r"^AU(?:[1-9]|[1-3][0-9]|4[0-6])$")

AU_GLOSS: dict[str, tuple[str, str]] = {
    "AU1": ("눈썹 안쪽 올림", "inner brow raise"),
    "AU2": ("눈썹 바깥쪽 올림", "outer brow raise"),
    "AU4": ("눈썹 하압", "brow lowerer"),
    "AU5": ("윗눈꺼풀 들림", "upper lid raise"),
    "AU6": ("볼 올림", "cheek raise"),
    "AU7": ("눈꺼풀 조임", "lid tightener"),
    "AU9": ("코 찡그림", "nose wrinkler"),
    "AU10": ("윗입술 올림", "upper lip raise"),
    "AU12": ("입꼬리 당김", "lip corner pull"),
    "AU14": ("보조개 조임", "dimpler"),
    "AU15": ("입꼬리 내림", "lip corner depressor"),
    "AU17": ("턱 올림", "chin raiser"),
    "AU20": ("입꼬리 수평 당김", "lip stretcher"),
    "AU23": ("입술 조임", "lip tightener"),
    "AU24": ("입술 누름", "lip pressor"),
    "AU25": ("입술 벌어짐", "lips part"),
    "AU26": ("턱 벌림", "jaw drop"),
    "AU27": ("입 크게 벌림", "mouth stretch"),
}

RESTRAINT_PRESETS: dict[str, tuple[str, ...]] = {
    "intimate_drama": (
        "no_stage_overacting",
        "no_constant_screaming",
        "no_orbit_camera",
        "no_beauty_smoothing",
        "no_mouth_lip_glitches",
    ),
    "restrained_grief": (
        "no_stage_overacting",
        "no_early_tears",
        "no_decorative_crying",
        "no_beauty_smoothing",
        "no_mouth_lip_glitches",
    ),
    "quiet_tension": (
        "no_stage_overacting",
        "no_orbit_camera",
        "no_fast_push_in",
        "no_beauty_smoothing",
        "no_direct_camera_gaze",
    ),
}

RESTRAINT_TEXT: dict[str, tuple[str, str]] = {
    "no_stage_overacting": ("과장된 무대식 연기 금지", "no theatrical stage overacting"),
    "no_constant_screaming": ("전 구간 일정한 고함 금지", "no constant monotonous screaming"),
    "no_orbit_camera": ("환형·승강·급격한 카메라 무빙 금지", "no orbiting, crane, or rapid camera moves"),
    "no_early_tears": ("감정 붕괴 전 조기 눈물 금지", "no premature tears before emotional break"),
    "no_decorative_crying": ("장식적 울음 금지", "no decorative fashion tears"),
    "no_celebrity_likeness": ("실존 배우·유명인 모방 금지", "no real actor or celebrity likeness"),
    "no_beauty_smoothing": ("미용 보정·피부 뭉개기 금지", "no beauty smoothing or skin retouching"),
    "no_mouth_lip_glitches": (
        "이상 치아·입술 엉킴·립싱크 어긋남·시선 드리프트 금지",
        "no abnormal teeth, lip sticking, lip-sync drift, or gaze drift",
    ),
    "no_fast_push_in": ("급격한 푸시인 금지", "no rapid push-in"),
    "no_direct_camera_gaze": ("카메라 정면 응시 금지", "no direct camera lens gaze"),
}

_FACS_CACHE: dict[str, dict[str, str]] | None = None
_FACS_ROWS_CACHE: dict[str, list[dict[str, str]]] | None = None
_YAML_DB_CACHE: dict[str, dict[str, Any]] = {}


def _pre_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _facs_csv_path() -> Path:
    return _pre_root() / "performance-director" / "references" / "emotion-facs-map.csv"


def load_facs_rows() -> dict[str, list[dict[str, str]]]:
    """Load all rows (including 3-tier intensity rows) from emotion-facs-map.csv grouped by emotion_id."""
    global _FACS_ROWS_CACHE
    if _FACS_ROWS_CACHE is not None:
        return _FACS_ROWS_CACHE
    path = _facs_csv_path()
    grouped: dict[str, list[dict[str, str]]] = {}
    if path.is_file():
        with path.open(newline="", encoding="utf-8-sig") as handle:
            for row in csv.DictReader(handle):
                eid = (row.get("emotion_id") or "").strip().upper()
                if eid:
                    grouped.setdefault(eid, []).append({k: (v or "").strip() for k, v in row.items()})
    _FACS_ROWS_CACHE = grouped
    return grouped


def load_facs_map() -> dict[str, dict[str, str]]:
    """Load default (highest-intensity) FACS row per emotion_id for backward compatibility."""
    global _FACS_CACHE
    if _FACS_CACHE is not None:
        return _FACS_CACHE
    rows = {eid: items[-1] for eid, items in load_facs_rows().items() if items}
    _FACS_CACHE = rows
    return rows


def lookup_facs_row(emotion_id: str | None, intensity: int | None = None) -> dict[str, str] | None:
    """Resolve the intensity-matched FACS row (suppressed 1-2 / fracture 3 / collapse 4-5)."""
    eid = str(emotion_id or "").strip().upper()
    if not eid:
        return None
    items = load_facs_rows().get(eid) or []
    if not items:
        return None
    if intensity is not None:
        for row in items:
            try:
                lo = int(row.get("intensity_min") or 1)
                hi = int(row.get("intensity_max") or 5)
                if lo <= int(intensity) <= hi:
                    return row
            except ValueError:
                continue
    return items[-1]


def _load_yaml_db(rel_path: str) -> dict[str, Any]:
    if rel_path not in _YAML_DB_CACHE:
        import yaml  # noqa: PLC0415

        path = _pre_root() / rel_path
        if path.is_file():
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
            _YAML_DB_CACHE[rel_path] = data if isinstance(data, dict) else {}
        else:
            _YAML_DB_CACHE[rel_path] = {}
    return _YAML_DB_CACHE[rel_path]


def load_arc_recipes() -> list[dict[str, Any]]:
    return list(_load_yaml_db("performance-director/references/emotion-arc-recipes.yaml").get("recipes") or [])


def load_listener_catalog() -> list[dict[str, Any]]:
    return list(_load_yaml_db("performance-director/references/listener-reaction-catalog.yaml").get("patterns") or [])


def load_vocal_lexicon() -> dict[str, Any]:
    return dict(_load_yaml_db("sound-designer/references/vocal-delivery-lexicon.yaml"))


def load_restraint_presets() -> list[dict[str, Any]]:
    return list(_load_yaml_db("cinematographer/references/cinematic-restraint-presets.yaml").get("presets") or [])


def _sanitize_prose(text: str) -> str:
    """Ensure internal artifact/emotion IDs (L8 / IX17) never leak into compiled prompts."""
    cleaned = INTERNAL_ID.sub("", str(text or ""))
    return re.sub(r"[ \t]{2,}", " ", cleaned).strip()


def _ga_i(word: str) -> str:
    """Return natural Korean subject particle ('이' with final consonant, '가' without)."""
    s = re.sub(r"[\s\"'”’)\]]+$", "", str(word or ""))
    if not s:
        return "가"
    code = ord(s[-1])
    if 0xAC00 <= code <= 0xD7A3:
        return "이" if (code - 0xAC00) % 28 != 0 else "가"
    return "가"


def _dir_label(direction: str, *, is_ko: bool) -> str:
    if not direction:
        return ""
    if not is_ko:
        return direction
    return {"left": "좌측", "right": "우측", "center": "중앙"}.get(direction.strip().lower(), direction)


_FACIAL_ANATOMY_GROUPS: tuple[re.Pattern[str], ...] = (
    re.compile(r"눈썹|미간|brow|furrow", re.I),
    re.compile(r"눈꺼풀|눈시울|눈물|눈가|동공|eyelid|eye(?:s|\b)|tear", re.I),
    re.compile(r"콧망울|콧등|코\s*찡|nostril|nose", re.I),
    re.compile(r"입술|입꼬리|치아|입가|lip|mouth|teeth", re.I),
    re.compile(r"이마|턱|광대|볼|jaw|chin|forehead|cheek", re.I),
)


def _has_facial_muscle_detail(text: str, muscle: str = "") -> bool:
    """True when physical_action already describes facial muscle detail (avoid repeating CSV muscle prose)."""
    s = str(text or "").strip()
    if len(s) < 20:
        return False
    hits = sum(1 for pat in _FACIAL_ANATOMY_GROUPS if pat.search(s))
    if hits >= 2:
        return True
    if hits >= 1 and len(s) >= 28:
        return True
    if muscle:
        s_toks = {w for w in re.findall(r"[가-힣]{2,}|[A-Za-z]{4,}", s.lower())}
        m_toks = {w for w in re.findall(r"[가-힣]{2,}|[A-Za-z]{4,}", muscle.lower())}
        if len(s_toks & m_toks) >= 2:
            return True
    return False


_NEGATIVE_FAMILIES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("overacting", re.compile(r"overact|theatrical|stage|melodram|cartoon|early\s+explosion|무대식|과장된\s*연기|과장", re.I)),
    ("screaming", re.compile(r"scream|shout|yell|shriek|고함|절규", re.I)),
    ("early_tears", re.compile(r"premature\s+tear|no\s+tears\s+yet|early\s+tear|조기\s*눈물", re.I)),
    ("crying_style", re.compile(r"decorative\s+(?:crying|fashion\s+tear|tear)|fashion\s+tear|sobbing|loud\s+crying|hysterical|장식적\s*울음|오열", re.I)),
    ("orbit_camera", re.compile(r"orbit|crane|rapid\s+camera|whip|환형|급격한\s*카메라", re.I)),
    ("fast_push", re.compile(r"rapid\s+push|fast\s+push|급격한\s*푸시", re.I)),
    ("beauty_skin", re.compile(r"beauty|smooth|retouch|airbrush|clean\s+skin|미용\s*보정|피부\s*뭉개", re.I)),
    ("mouth_lip_glitches", re.compile(r"abnormal\s+teeth|lip\s+stick|lip-sync\s+drift|gaze\s+drift|이상\s*치아|입술\s*엉킴", re.I)),
    ("silent_listener", re.compile(r"silent\s+listener|lip\s+movement.*silent|무발화", re.I)),
    ("celebrity", re.compile(r"celebrity|real\s+actor|실존\s*배우", re.I)),
    ("camera_gaze", re.compile(r"camera\s+lens\s+gaze|direct\s+camera|camera\s+gaze|camera-aware|카메라\s*정면", re.I)),
    ("flailing", re.compile(r"flail|waving\s+arms|팔\s*휘두|wild\s+gesture", re.I)),
    ("flat_face", re.compile(r"relaxed.*face|calm\s+neutral|blank\s+stare|heroic\s+smile|무표정", re.I)),
)


_KO_ROLE_TO_EN: dict[str, str] = {
    "남자": "Man",
    "여자": "Woman",
    "소년": "Boy",
    "소녀": "Girl",
    "노인": "Elder",
    "어머니": "Mother",
    "아버지": "Father",
}


def _negative_family(text: str) -> str | None:
    for fam, pat in _NEGATIVE_FAMILIES:
        if pat.search(text):
            return fam
    return None


def parse_au_codes(raw: Any) -> list[str]:
    if not raw:
        return []
    tokens: list[str] = []
    if isinstance(raw, str):
        tokens = re.split(r"[\s,+;/|]+", raw.strip())
    elif isinstance(raw, (list, tuple)):
        for item in raw:
            tokens.extend(re.split(r"[\s,+;/|]+", str(item or "").strip()))
    out: list[str] = []
    for tok in tokens:
        norm = tok.strip().upper()
        if AU_CODE_RE.fullmatch(norm) and norm not in out:
            out.append(norm)
    return out


def format_au_list(codes: list[str], *, is_ko: bool = False, compact: bool = False) -> str:
    if not codes:
        return ""
    if compact:
        return "+".join(codes)
    idx = 0 if is_ko else 1
    labeled = [f"{c} {AU_GLOSS[c][idx]}" if c in AU_GLOSS else c for c in codes]
    return ", ".join(labeled)


def _collect_sub_beats(side: dict[str, Any]) -> list[dict[str, Any]]:
    beats: list[dict[str, Any]] = []
    top = side.get("acting_sub_beats")
    if isinstance(top, list):
        beats.extend(b for b in top if isinstance(b, dict))
    for shot in side.get("shots") or []:
        if isinstance(shot, dict) and isinstance(shot.get("acting_sub_beats"), list):
            beats.extend(b for b in shot["acting_sub_beats"] if isinstance(b, dict))
    return beats


def _collect_listeners(side: dict[str, Any]) -> list[dict[str, Any]]:
    listeners: list[dict[str, Any]] = []
    top = side.get("listener_reaction")
    if isinstance(top, dict):
        listeners.append(top)
    elif isinstance(top, list):
        listeners.extend(x for x in top if isinstance(x, dict))
    for shot in side.get("shots") or []:
        if isinstance(shot, dict):
            lr = shot.get("listener_reaction")
            if isinstance(lr, dict):
                listeners.append(lr)
    return listeners


def has_acting_controls(side: dict[str, Any]) -> bool:
    if any(side.get(k) for k in DES101_KEYS):
        return True
    for shot in side.get("shots") or []:
        if isinstance(shot, dict) and (shot.get("acting_sub_beats") or shot.get("listener_reaction")):
            return True
    return False


def validate(side: dict[str, Any]) -> list[str]:
    """Validate optional DES-101 acting fields; returns list of human-readable errors."""
    errs: list[str] = []
    beats = _collect_sub_beats(side)
    prev_end: float | None = None
    for i, b in enumerate(beats):
        t = b.get("t")
        if not isinstance(t, (list, tuple)) or len(t) != 2:
            errs.append(f"acting_sub_beats[{i}]: t must be [start_s, end_s]")
            continue
        try:
            a, e = float(t[0]), float(t[1])
        except (TypeError, ValueError):
            errs.append(f"acting_sub_beats[{i}]: t values must be numeric")
            continue
        if a < 0 or e <= a:
            errs.append(f"acting_sub_beats[{i}]: invalid span [{a}, {e}]")
        if prev_end is not None and a < prev_end - 0.001:
            errs.append(f"acting_sub_beats[{i}]: start {a}s overlaps previous end {prev_end}s")
        prev_end = e
        raw_au = b.get("facs_au")
        if raw_au:
            raw_tokens = (
                [x for x in re.split(r"[\s,+;/|]+", raw_au.strip()) if x]
                if isinstance(raw_au, str)
                else [str(x).strip() for x in raw_au if str(x).strip()]
                if isinstance(raw_au, (list, tuple))
                else []
            )
            bad = [tok for tok in raw_tokens if not AU_CODE_RE.fullmatch(tok.upper())]
            if bad:
                errs.append(f"acting_sub_beats[{i}]: invalid FACS AU code(s): {bad}")
    for i, lr in enumerate(_collect_listeners(side)):
        stages = lr.get("stages")
        if stages is not None and (not isinstance(stages, list) or not stages):
            errs.append(f"listener_reaction[{i}]: stages must be a non-empty list")
    return errs


def plan_model_splits(sub_beats: list[dict[str, Any]], max_duration_s: float) -> list[dict[str, Any]]:
    """Split long acting_sub_beats timelines into prev_tail-chained clips for short-clip models."""
    if not sub_beats or max_duration_s <= 0:
        return []
    valid: list[tuple[float, float, dict[str, Any]]] = []
    for b in sub_beats:
        t = b.get("t")
        if isinstance(t, (list, tuple)) and len(t) == 2:
            try:
                a, e = float(t[0]), float(t[1])
                if e > a:
                    valid.append((a, e, b))
            except (TypeError, ValueError):
                continue
    if not valid:
        return []
    valid.sort(key=lambda x: x[0])
    total_span = valid[-1][1] - valid[0][0]
    if total_span <= max_duration_s + 0.01:
        return []

    clips: list[dict[str, Any]] = []
    cur_start = valid[0][0]
    cur_end = cur_start
    cur_beats: list[dict[str, Any]] = []
    prev_carry_au: list[str] = []
    prev_phase = ""

    def flush() -> None:
        nonlocal prev_carry_au, prev_phase
        if not cur_beats:
            return
        idx = len(clips) + 1
        clips.append({
            "clip_index": idx,
            "t_start": round(cur_start, 2),
            "t_end": round(cur_end, 2),
            "duration_s": round(cur_end - cur_start, 2),
            "start_source": "initial" if idx == 1 else "prev_tail",
            "carry_au": list(prev_carry_au),
            "carry_phase": prev_phase,
            "sub_beat_count": len(cur_beats),
            "phases": [str(x.get("phase") or f"beat_{k + 1}") for k, x in enumerate(cur_beats)],
        })
        last = cur_beats[-1]
        prev_carry_au = parse_au_codes(last.get("facs_au"))
        prev_phase = str(last.get("phase") or "")

    for a, e, beat in valid:
        if cur_beats and (e - cur_start) > max_duration_s + 0.01:
            flush()
            cur_start = a
            cur_end = a
            cur_beats = []
        # If a single sub-beat itself exceeds max_duration_s, chunk it cleanly
        if (e - a) > max_duration_s + 0.01:
            cursor = a
            while cursor < e - 0.01:
                nxt = min(e, cursor + max_duration_s)
                cur_start, cur_end = cursor, nxt
                cur_beats = [beat]
                flush()
                cur_beats = []
                cursor = nxt
            cur_start = e
            cur_end = e
            continue
        if not cur_beats:
            cur_start = a
        cur_end = max(cur_end, e)
        cur_beats.append(beat)
    flush()
    return clips


def _resolve_restraints(raw: Any, *, is_ko: bool, prefer_en: bool = False) -> list[str]:
    if not raw:
        return []
    items = [raw] if isinstance(raw, str) else list(raw) if isinstance(raw, (list, tuple)) else []
    expanded: list[str] = []
    for item in items:
        key = str(item or "").strip()
        if not key:
            continue
        if key in RESTRAINT_PRESETS:
            expanded.extend(RESTRAINT_PRESETS[key])
        else:
            expanded.append(key)
    out: list[str] = []
    idx = 1 if (prefer_en or not is_ko) else 0
    for token in expanded:
        text = RESTRAINT_TEXT[token][idx] if token in RESTRAINT_TEXT else _sanitize_prose(token)
        if text and text not in out:
            out.append(text)
    return out


def compile_acting_blocks(
    side: dict[str, Any],
    *,
    is_ko: bool = False,
    dialect: str = "generic",
    max_duration_s: float | None = None,
    max_prompt_chars: int | None = None,
) -> dict[str, Any]:
    """Compile optional DES-101 fields into B2/B5/B6/B7 prompt fragments and split guidance."""
    if not has_acting_controls(side):
        return {
            "active": False,
            "b2_clause": "",
            "b5_clause": "",
            "b6_clause": "",
            "b7_negatives": [],
            "closing_mandate": "",
            "has_inline_dialogue": False,
            "split_plan": [],
            "warnings": [],
        }

    facs_map = load_facs_map()
    compact = (dialect == "runway") or (isinstance(max_prompt_chars, int) and max_prompt_chars <= 1200)
    b2_parts: list[str] = []
    b5_lines: list[str] = []
    b6_parts: list[str] = []
    b7_negatives: list[str] = []
    seen_neg_families: set[str] = set()
    warnings: list[str] = []

    def add_neg(text: str) -> None:
        val = _sanitize_prose(text)
        if not val:
            return
        if val.lower() in {n.lower() for n in b7_negatives}:
            return
        fam = _negative_family(val)
        if fam is not None:
            if fam in seen_neg_families:
                return
            seen_neg_families.add(fam)
        b7_negatives.append(val)

    # Seed explicit acting_restraints first so canonical restraint phrases win over verbose CSV duplicates
    restraints_first = _resolve_restraints(
        side.get("acting_restraints"),
        is_ko=is_ko,
        prefer_en=(dialect in ("kling", "veo", "flow_r2v", "omni", "runway", "wan", "sora", "seedance")),
    )
    for r in restraints_first:
        add_neg(r)

    def _format_word_triggers(triggers: Any) -> str:
        if not isinstance(triggers, list) or not triggers:
            return ""
        segs_wt: list[str] = []
        when_ko = {"on": "발화 시", "after": "직후", "before": "직전", "on_hear": "들은 직후"}
        when_en = {"on": "on saying", "after": "immediately after", "before": "right before", "on_hear": "upon hearing"}
        for tr in triggers:
            if not isinstance(tr, dict):
                continue
            ph = _sanitize_prose(str(tr.get("phrase") or ""))
            act = _sanitize_prose(str(tr.get("action") or ""))
            wh = str(tr.get("when") or "on").strip().lower()
            if not (ph and act):
                continue
            if is_ko:
                segs_wt.append(f'"{ph}" {when_ko.get(wh, "발화 시")} → {act}')
            else:
                segs_wt.append(f'{when_en.get(wh, "on saying")} "{ph}" -> {act}')
        return "; ".join(segs_wt)

    # 0. Bookend opening anti-thesis (`core_mandate`) + 5-axis spatial/identity invariance (`spatial_identity_lock`)
    closing_mandate = ""
    mandate = side.get("core_mandate")
    if isinstance(mandate, str) and mandate.strip():
        m_txt = _sanitize_prose(mandate)
        b2_parts.append(m_txt)
        closing_mandate = (f"핵심 요구: {m_txt}" if is_ko else f"Core mandate: {m_txt}")
    elif isinstance(mandate, dict):
        not_this = _sanitize_prose(str(mandate.get("not_this") or ""))
        but_this = _sanitize_prose(str(mandate.get("but_this") or ""))
        power = _sanitize_prose(str(mandate.get("power_source") or ""))
        if not_this and but_this:
            b2_parts.append(
                f"{not_this}{_ga_i(not_this)} 아니라 {but_this}." if is_ko else f"Not {not_this}, but {but_this}."
            )
        if power:
            closing_mandate = (
                f"핵심 요구: {but_this + ' — ' if but_this else ''}화면의 힘은 {power}."
                if is_ko
                else f"Core mandate: {but_this + ' — ' if but_this else ''}the visual power comes from {power}."
            )

    sp_lock = side.get("spatial_identity_lock")
    if isinstance(sp_lock, dict):
        dist = sp_lock.get("distance_m")
        left_raw = _sanitize_prose(str(sp_lock.get("left") or ""))
        right_raw = _sanitize_prose(str(sp_lock.get("right") or ""))
        left_s = left_raw if is_ko else _KO_ROLE_TO_EN.get(left_raw, left_raw)
        right_s = right_raw if is_ko else _KO_ROLE_TO_EN.get(right_raw, right_raw)
        axes = [str(a) for a in (sp_lock.get("invariance_axes") or ("face", "age", "wardrobe", "hairstyle", "standing_position"))]
        axis_ko_map = {
            "face": "얼굴",
            "age": "나이",
            "wardrobe": "의상",
            "hairstyle": "헤어",
            "standing_position": "서 있는 위치",
        }
        if is_ko:
            loc_bits = []
            if isinstance(dist, (int, float)) and dist > 0:
                loc_bits.append(f"두 인물은 약 {dist:g}m 거리로 마주 선다")
            if left_s and right_s:
                loc_bits.append(f"180도 축 엄수(좌측: {left_s}, 우측: {right_s}, 시선 정확 일치)")
            inv_str = "·".join(axis_ko_map.get(a, a) for a in axes)
            loc_bits.append(f"전 구간 {inv_str} 불변(드리프트 금지)")
            b2_parts.append(". ".join(loc_bits) + ".")
        else:
            loc_bits = []
            if isinstance(dist, (int, float)) and dist > 0:
                loc_bits.append(f"Both stand face-to-face {dist:g}m apart")
            if left_s and right_s:
                loc_bits.append(f"180-degree axis ({left_s} left, {right_s} right, exact eyeline)")
            inv_str = ", ".join(axes)
            loc_bits.append(f"invariant {inv_str} with no drift")
            b2_parts.append(", ".join(loc_bits) + ".")

    # 1. FACS acting block (`facs_acting`)
    facs_cfg = side.get("facs_acting")
    if isinstance(facs_cfg, dict):
        eid = str(facs_cfg.get("emotion_id") or "").strip().upper()
        f_int = facs_cfg.get("intensity")
        row = lookup_facs_row(eid, int(f_int) if isinstance(f_int, int) else None) if eid else None
        include_au = bool(facs_cfg.get("include_au_codes", True))
        au_start = parse_au_codes(facs_cfg.get("au_codes")) or (parse_au_codes(row.get("facs_au")) if row else [])
        au_end = parse_au_codes(facs_cfg.get("end_au_codes"))
        micro = _sanitize_prose(
            str(facs_cfg.get("facial_microaction") or "")
            or (row.get("facial_microaction_ko" if is_ko else "facial_microaction_en") if row else "")
        )
        if micro:
            b2_parts.append(micro)
        if include_au and au_start:
            au_str = format_au_list(au_start, is_ko=is_ko, compact=compact)
            if au_end:
                end_str = format_au_list(au_end, is_ko=is_ko, compact=compact)
                b2_parts.append(
                    f"표정 FACS 제어({au_str} → 말미 {end_str})" if is_ko
                    else f"Facial FACS control ({au_str}, transitioning at end to {end_str})"
                )
            else:
                b2_parts.append(f"표정 FACS 제어({au_str})" if is_ko else f"Facial FACS control ({au_str})")
        if row and not compact:
            if is_ko and row.get("gaze_rule"):
                b2_parts.append(_sanitize_prose(row["gaze_rule"]))
            if is_ko and row.get("breath_rule"):
                b2_parts.append(_sanitize_prose(row["breath_rule"]))
        if row and row.get("negative_constraints"):
            for nc in row["negative_constraints"].split("|"):
                add_neg(nc)
        if facs_cfg.get("suppress_overacting"):
            for item in _resolve_restraints(["no_stage_overacting"], is_ko=is_ko, prefer_en=(dialect != "generic")):
                add_neg(item)

    # 2 & 3. Chronologically merged timeline: sub-beats (`acting_sub_beats`), silent listener L-cuts (`listener_reaction`),
    # and inline shot continuity anchors (`match_shot` / `closer_than_shot`)
    sub_beats = _collect_sub_beats(side)
    split_plan: list[dict[str, Any]] = []
    timeline_events: list[tuple[float, int, list[str]]] = []
    seq_counter = 0
    has_inline_dialogue = False
    consumed_match_shots: set[tuple[Any, Any]] = set()
    consumed_closer_shots: set[tuple[Any, Any]] = set()
    allow_dialogue = side.get("audio_path") not in ("silent", "separate")

    def _format_anchor_match(s_idx: Any, m_ref: Any) -> str:
        s_lbl = f"Shot {s_idx}" if s_idx else ("이 샷" if is_ko else "This shot")
        return (
            f"{s_lbl}: Shot {m_ref}과 완전히 동일한 방향·초점거리·조명을 유지하며 하드컷한다."
            if is_ko
            else f"{s_lbl}: Hard-cut matching Shot {m_ref}'s exact camera direction, focal length, and lighting."
        )

    def _format_anchor_closer(s_idx: Any, c_ref: Any) -> str:
        s_lbl = f"Shot {s_idx}" if s_idx else ("이 샷" if is_ko else "This shot")
        return (
            f"{s_lbl}: 직전 Shot {c_ref}보다 얼굴에 더 가까이 붙은 극클로즈업(ECU)으로 하드컷한다."
            if is_ko
            else f"{s_lbl}: Hard-cut tighter to the face than Shot {c_ref} in extreme close-up."
        )

    def _format_inline_dialogue(speaker_raw: str, line_text: str, *, offscreen: bool = False) -> str:
        spk = _sanitize_prose(speaker_raw) or ("화자" if is_ko else "Speaker")
        txt = _sanitize_prose(line_text)
        if is_ko:
            if offscreen:
                return f'{spk}(화면 밖) 말한다: "{txt}"'
            return f'{spk}{_ga_i(spk)} 말한다: "{txt}"'
        spk_en = _KO_ROLE_TO_EN.get(spk, spk)
        if offscreen:
            return f'{spk_en} (off-screen) speaks: "{txt}"'
        return f'{spk_en} speaks: "{txt}"'

    # Collect all continuity anchors so we can place match_shot / closer_than_shot inline at exact cut timestamps
    raw_anchors: list[dict[str, Any]] = [
        a for a in (side.get("shot_continuity_anchors") or []) if isinstance(a, dict)
    ]
    for sh in side.get("shots") or []:
        if isinstance(sh, dict) and (sh.get("match_shot") or sh.get("closer_than_shot")):
            cand = {
                "shot_index": sh.get("shot_index"),
                **({"match_shot": sh["match_shot"]} if sh.get("match_shot") else {}),
                **({"closer_than_shot": sh["closer_than_shot"]} if sh.get("closer_than_shot") else {}),
            }
            if cand not in raw_anchors:
                raw_anchors.append(cand)
    anchor_by_shot: dict[Any, dict[str, Any]] = {
        a["shot_index"]: a for a in raw_anchors if a.get("shot_index") is not None
    }

    compact_au = compact or (len(sub_beats) >= 5)
    if sub_beats:
        if isinstance(max_duration_s, (int, float)) and max_duration_s > 0:
            split_plan = plan_model_splits(sub_beats, float(max_duration_s))
            if split_plan:
                warnings.append(
                    f"acting_sub_beats span exceeds model max_duration_s={max_duration_s:g}s; "
                    f"generated {len(split_plan)}-clip prev_tail split_plan (DES-101)"
                )
        clip_dur = float(side.get("duration_s") or 0.0)
        t_offset = float(side.get("global_offset_s") or 0.0)
        use_window = bool(split_plan and clip_dur > 0)
        for beat in sub_beats:
            t = beat.get("t")
            a_val: float | None = None
            e_val: float | None = None
            if isinstance(t, (list, tuple)) and len(t) == 2:
                try:
                    a_val, e_val = float(t[0]), float(t[1])
                except (TypeError, ValueError):
                    a_val = e_val = None
            if use_window and a_val is not None and e_val is not None:
                if e_val <= t_offset + 0.01 or a_val >= t_offset + clip_dur - 0.01:
                    continue
            b_int = beat.get("intensity")
            row = lookup_facs_row(beat.get("emotion_id"), int(b_int) if isinstance(b_int, int) else None)
            au_codes = parse_au_codes(beat.get("facs_au")) or (parse_au_codes(row.get("facs_au")) if row else [])
            segs: list[str] = []
            phys_key = "physical_action" if beat.get("physical_action") else ("physical_ko" if is_ko else "physical_en")
            phys_txt = _sanitize_prose(str(beat.get(phys_key) or ""))
            if phys_txt:
                segs.append(phys_txt)
            muscle = _sanitize_prose(
                str(beat.get("facial_muscle") or beat.get("facial_muscle_ko" if is_ko else "facial_muscle_en") or "")
                or (row.get("facial_microaction_ko" if is_ko else "facial_microaction_en") if row else "")
            )
            if muscle and not _has_facial_muscle_detail(phys_txt, muscle):
                segs.append(muscle)
            gaze_val = beat.get("gaze") or beat.get("gaze_ko" if is_ko else "gaze_en")
            if gaze_val:
                segs.append(_sanitize_prose(str(gaze_val)))
            if au_codes:
                au_txt = format_au_list(au_codes, is_ko=is_ko, compact=compact_au)
                segs.append(f"[FACS: {au_txt}]")
            restrain_val = _sanitize_prose(str(beat.get("hold_restrain") or beat.get("hold_restrain_ko" if is_ko else "hold_restrain_en") or ""))
            if restrain_val:
                segs.append(restrain_val)
            wt_txt = _format_word_triggers(beat.get("word_triggers"))
            if wt_txt:
                segs.append((f"단어 트리거({wt_txt})" if is_ko else f"Word triggers ({wt_txt})"))
            vd = beat.get("vocal_dynamics")
            if isinstance(vd, dict) and allow_dialogue:
                vd_bits = []
                if vd.get("volume"):
                    vd_bits.append(str(vd["volume"]))
                if vd.get("pace"):
                    vd_bits.append(str(vd["pace"]))
                if vd.get("breath"):
                    br_txt = _sanitize_prose(str(vd["breath"]))
                    # Avoid repeating identical double-question pacing when hold_restrain already states it
                    if not (
                        restrain_val
                        and re.search(r"첫\s*질문|흡기|first\s+question|inhale", restrain_val, re.I)
                        and re.search(r"첫\s*질문|흡기|first\s+question|inhale", br_txt, re.I)
                    ):
                        vd_bits.append(br_txt)
                if isinstance(vd.get("emphasis"), list) and vd["emphasis"]:
                    emph = ", ".join(f'"{x}"' for x in vd["emphasis"] if str(x).strip())
                    if emph:
                        vd_bits.append((f"강조 {emph}" if is_ko else f"emphasize {emph}"))
                if vd_bits:
                    segs.append(("보컬: " if is_ko else "Vocal: ") + ", ".join(vd_bits))
            if row and row.get("negative_constraints"):
                for nc in row["negative_constraints"].split("|"):
                    add_neg(nc)

            event_lines: list[str] = []
            b_shot_idx = beat.get("shot_index")
            c_ref = beat.get("closer_than_shot") or (anchor_by_shot.get(b_shot_idx) or {}).get("closer_than_shot")
            if c_ref and (b_shot_idx, c_ref) not in consumed_closer_shots:
                event_lines.append(_format_anchor_closer(b_shot_idx, c_ref))
                consumed_closer_shots.add((b_shot_idx, c_ref))

            if segs:
                if a_val is not None and e_val is not None:
                    a_disp = max(0.0, a_val - t_offset) if use_window else a_val
                    e_disp = min(clip_dur, e_val - t_offset) if use_window else e_val
                    event_lines.append(f"{a_disp:g}-{e_disp:g}s: " + " ".join(segs))
                else:
                    event_lines.append(" ".join(segs))

            d_txt = str(beat.get("dialogue_text") or "").strip()
            if d_txt and allow_dialogue:
                event_lines.append(_format_inline_dialogue(str(beat.get("speaker") or ""), d_txt, offscreen=False))
                has_inline_dialogue = True

            if event_lines:
                sort_t = a_val if a_val is not None else 99999.0 + seq_counter
                timeline_events.append((sort_t, 10 + seq_counter, event_lines))
                seq_counter += 1

    # 3. Off-screen L-Cut silent listener reaction (`listener_reaction`)
    for lr in _collect_listeners(side):
        listener_raw = _sanitize_prose(str(lr.get("listener") or ("청자" if is_ko else "Listener")))
        off_spk_raw = _sanitize_prose(str(lr.get("offscreen_speaker") or ("화자" if is_ko else "Off-screen speaker")))
        listener = listener_raw if is_ko else _KO_ROLE_TO_EN.get(listener_raw, listener_raw)
        off_spk = off_spk_raw if is_ko else _KO_ROLE_TO_EN.get(off_spk_raw, off_spk_raw)
        direction_raw = _sanitize_prose(str(lr.get("offscreen_direction") or ""))
        direction_disp = _dir_label(direction_raw, is_ko=is_ko)
        silent_lock = _sanitize_prose(
            str(lr.get("silent_constraint") or "")
            or (
                f"{listener}는 전 구간 무발화이며 입을 움직여 대사를 따라하지 않고 과장된 동작을 하지 않는다"
                if is_ko
                else f"{listener} remains completely silent with closed/non-speaking lips and no theatrical reaction"
            )
        )
        dir_phrase = (
            f" ({direction_disp} 방향 화면 밖에서 음성이 들림)" if (direction_disp and is_ko)
            else f" (voice coming from off-screen {direction_disp})" if direction_disp
            else ""
        )
        lr_lines: list[str] = []
        lr_shot_idx = lr.get("shot_index")
        m_ref = lr.get("match_shot") or (anchor_by_shot.get(lr_shot_idx) or {}).get("match_shot")
        if m_ref and (lr_shot_idx, m_ref) not in consumed_match_shots:
            lr_lines.append(_format_anchor_match(lr_shot_idx, m_ref))
            consumed_match_shots.add((lr_shot_idx, m_ref))
        lr_lines.append(
            f"[리스너 침묵 반응] {off_spk}는 화면 밖에서 말하고{dir_phrase}, {silent_lock}."
            if is_ko
            else f"[Silent Listener Reaction] {off_spk} speaks off-screen{dir_phrase}; {silent_lock}."
        )
        lr_start_t: float | None = None
        for st in lr.get("stages") or []:
            if not isinstance(st, dict):
                continue
            detail = _sanitize_prose(str(st.get("detail") or ""))
            state = _sanitize_prose(str(st.get("state") or ""))
            st_au = parse_au_codes(st.get("facs_au"))
            t = st.get("t")
            prefix = ""
            if isinstance(t, (list, tuple)) and len(t) == 2:
                try:
                    t0_s, t1_s = float(t[0]), float(t[1])
                    if lr_start_t is None:
                        lr_start_t = t0_s
                    prefix = f"{t0_s:g}-{t1_s:g}s"
                except (TypeError, ValueError):
                    prefix = ""
            body = " — ".join(x for x in (state, detail) if x)
            if st_au:
                body += f" [FACS: {format_au_list(st_au, is_ko=is_ko, compact=compact_au)}]"
            st_wt = _format_word_triggers(st.get("word_triggers"))
            if st_wt:
                body += (f" ({st_wt})" if st_wt else "")
            if body:
                lr_lines.append(f"{prefix}: {body}" if prefix else body)

        off_txt = str(lr.get("offscreen_dialogue_text") or "").strip()
        if off_txt and allow_dialogue:
            lr_lines.append(_format_inline_dialogue(off_spk, off_txt, offscreen=True))
            has_inline_dialogue = True

        sort_t = lr_start_t if lr_start_t is not None else 99999.0 + seq_counter
        timeline_events.append((sort_t, 5 + seq_counter, lr_lines))
        seq_counter += 1

        b6_parts.append(
            f"{off_spk}의 음성은 화면 밖{(' ' + direction_disp) if direction_disp else ''}에서 선명하게 이어지며, 화면 속 {listener}는 입을 움직이지 않는다."
            if is_ko
            else f"{off_spk}'s voice continues clearly off-screen{(' from the ' + direction_disp) if direction_disp else ''}; on-screen {listener} does not move lips."
        )
        add_neg("no lip movement or lip-sync on silent listener")

    timeline_events.sort(key=lambda ev: (ev[0], ev[1]))
    for _, _, ev_lines in timeline_events:
        b5_lines.extend(ev_lines)

    # 3b. Top-level word triggers (`word_triggers`) & any unconsumed continuity anchors
    top_wt = _format_word_triggers(side.get("word_triggers"))
    if top_wt:
        b5_lines.append(f"단어 트리거: {top_wt}." if is_ko else f"Word-triggered beats: {top_wt}.")

    for anc in raw_anchors:
        s_idx = anc.get("shot_index")
        if anc.get("match_shot") and (s_idx, anc["match_shot"]) not in consumed_match_shots:
            b5_lines.append(_format_anchor_match(s_idx, anc["match_shot"]))
            consumed_match_shots.add((s_idx, anc["match_shot"]))
        if anc.get("closer_than_shot") and (s_idx, anc["closer_than_shot"]) not in consumed_closer_shots:
            b5_lines.append(_format_anchor_closer(s_idx, anc["closer_than_shot"]))
            consumed_closer_shots.add((s_idx, anc["closer_than_shot"]))

    # 4. Vocal dynamics (`vocal_dynamics`)
    vd_top = side.get("vocal_dynamics")
    if isinstance(vd_top, dict) and side.get("audio_path") not in ("silent", "separate"):
        arc = _sanitize_prose(str(vd_top.get("arc") or ""))
        if arc:
            b6_parts.append(
                f"보컬 감정 궤적: {arc}. 전 구간 동일한 강도로 소리 지르지 않는다."
                if is_ko
                else f"Vocal emotional arc: {arc}. Do not sustain monotonous shouting across the clip."
            )
        emph_list = vd_top.get("word_emphasis")
        if isinstance(emph_list, list):
            emph_segs = []
            for item in emph_list:
                if isinstance(item, dict) and item.get("phrase"):
                    ph = _sanitize_prose(str(item["phrase"]))
                    st = _sanitize_prose(str(item.get("style") or ("강조" if is_ko else "emphasized")))
                    emph_segs.append(f'"{ph}"({st})')
            if emph_segs:
                b6_parts.append(
                    ("어절 강세·완급: " if is_ko else "Vocal pacing & emphasis: ") + ", ".join(emph_segs) + "."
                )
        nonverbal = vd_top.get("nonverbal_audio")
        if isinstance(nonverbal, list) and nonverbal:
            nv = ", ".join(_sanitize_prose(str(x)) for x in nonverbal if str(x).strip())
            if nv:
                b6_parts.append(
                    f"비언어 호흡·음성 질감 유지: {nv}."
                    if is_ko
                    else f"Preserve natural vocal textures: {nv}."
                )
        tail_hold = vd_top.get("tail_hold_s")
        if isinstance(tail_hold, (int, float)) and not isinstance(tail_hold, bool) and tail_hold > 0:
            b5_lines.append(
                f"말미 표정을 약 {tail_hold:g}초 유지한 뒤 페이드 없이 즉시 하드컷한다."
                if is_ko
                else f"Hold the final facial expression for {tail_hold:g}s, then hard-cut cleanly with no fade."
            )

    return {
        "active": True,
        "b2_clause": " ".join(p for p in b2_parts if p).strip(),
        "b5_clause": "\n".join(line for line in b5_lines if line).strip(),
        "b6_clause": " ".join(p for p in b6_parts if p).strip(),
        "b7_negatives": b7_negatives,
        "closing_mandate": closing_mandate,
        "has_inline_dialogue": has_inline_dialogue,
        "split_plan": split_plan,
        "warnings": warnings,
    }


def extract_acting_plan_for_gen(
    plan: dict[str, Any] | None,
    gen_id: str,
    *,
    scene_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Extract DES-101 sidecar payload for a GEN packet from acting-plan-v1.json (single or multi-scene)."""
    if not isinstance(plan, dict) or plan.get("format") not in ("acting-plan/1", "acting-plan-project/1"):
        return {}
    scene_set = {str(s).strip() for s in (scene_ids or []) if str(s).strip()}

    # Locate target scene plan and matching clip record
    scene_plans: list[dict[str, Any]] = []
    if plan.get("format") == "acting-plan-project/1":
        scene_plans = [sp for sp in (plan.get("scenes") or []) if isinstance(sp, dict)]
    else:
        scene_plans = [plan]

    matched_scene: dict[str, Any] | None = None
    matched_clip: dict[str, Any] | None = None

    # 1. Exact GEN match across clips_by_gen or scene clips
    if isinstance(plan.get("clips_by_gen"), dict) and gen_id in plan["clips_by_gen"]:
        ref = plan["clips_by_gen"][gen_id]
        if isinstance(ref, dict):
            matched_clip = ref.get("clip") if isinstance(ref.get("clip"), dict) else ref
            sid = ref.get("scene_id")
            matched_scene = next((sp for sp in scene_plans if sp.get("scene_id") == sid), scene_plans[0] if scene_plans else None)
    if matched_clip is None:
        for sp in scene_plans:
            if scene_set and sp.get("scene_id") not in scene_set:
                continue
            for cl in sp.get("clips") or []:
                if isinstance(cl, dict) and cl.get("gen") == gen_id:
                    matched_scene = sp
                    matched_clip = cl
                    break
            if matched_clip is not None:
                break
    # 2. Fallback: first scene matching scene_ids (useful when board GEN numbering differs from planner)
    if matched_clip is None and scene_set:
        for sp in scene_plans:
            if sp.get("scene_id") in scene_set and (sp.get("clips") or []):
                matched_scene = sp
                matched_clip = sp["clips"][0]
                break
    if matched_scene is None or matched_clip is None:
        return {}

    sub_beats: list[dict[str, Any]] = []
    listeners: list[dict[str, Any]] = []
    shot_anchors: list[dict[str, Any]] = []
    for sh in matched_clip.get("shots") or []:
        if not isinstance(sh, dict):
            continue
        if isinstance(sh.get("acting_sub_beats"), list):
            sh_beats = [dict(b) for b in sh["acting_sub_beats"] if isinstance(b, dict)]
            if sh_beats and sh.get("closer_than_shot") and not sh_beats[0].get("closer_than_shot"):
                sh_beats[0]["closer_than_shot"] = sh["closer_than_shot"]
                if sh.get("shot_index") and not sh_beats[0].get("shot_index"):
                    sh_beats[0]["shot_index"] = sh["shot_index"]
            sub_beats.extend(sh_beats)
        if isinstance(sh.get("listener_reaction"), dict):
            lr_copy = dict(sh["listener_reaction"])
            if sh.get("shot_index") and not lr_copy.get("shot_index"):
                lr_copy["shot_index"] = sh["shot_index"]
            if sh.get("match_shot") and not lr_copy.get("match_shot"):
                lr_copy["match_shot"] = sh["match_shot"]
            listeners.append(lr_copy)
        if sh.get("match_shot") or sh.get("closer_than_shot"):
            shot_anchors.append({
                "shot_index": sh.get("shot_index"),
                **({"match_shot": sh["match_shot"]} if sh.get("match_shot") else {}),
                **({"closer_than_shot": sh["closer_than_shot"]} if sh.get("closer_than_shot") else {}),
            })

    out: dict[str, Any] = {}
    if sub_beats:
        out["acting_sub_beats"] = sub_beats
    if listeners:
        out["listener_reaction"] = listeners[0] if len(listeners) == 1 else listeners
    if shot_anchors:
        out["shot_continuity_anchors"] = shot_anchors
    if matched_scene.get("vocal_dynamics"):
        out["vocal_dynamics"] = matched_scene["vocal_dynamics"]
    if matched_scene.get("acting_restraints"):
        out["acting_restraints"] = list(matched_scene["acting_restraints"])
    if matched_scene.get("core_mandate"):
        out["core_mandate"] = matched_scene["core_mandate"]
    if matched_scene.get("spatial_identity_lock"):
        out["spatial_identity_lock"] = matched_scene["spatial_identity_lock"]
    return out


def load_acting_plan_for_gen(
    project: Path | str | None,
    gen_id: str,
    *,
    scene_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Read `<project>/06_prompt/acting-plan-v1.json` if present and return DES-101 sidecar fields."""
    if not project:
        return {}
    plan_path = Path(project) / "06_prompt" / "acting-plan-v1.json"
    if not plan_path.is_file():
        return {}
    try:
        import json  # noqa: PLC0415

        data = json.loads(plan_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return extract_acting_plan_for_gen(data, gen_id, scene_ids=scene_ids)
