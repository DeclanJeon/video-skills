#!/usr/bin/env python3
"""Story structure lint for SYN / PLT / SCR (DES-70 §3.6). Warning mode: nothing here blocks a stage.

  SL00  info     legacy project (no story_contract: 2), unknown length tier, assumed story_mode
  SL01  warning  story_core missing/invalid or a required field is empty (abstract `stakes.visible_as` included)
  SL02  warning  controlling_idea without value or cause
  SL03  warning  a beat changes no value (or states none); hook, setup and button beats are exempt
  SL04  warning  a beat names no conflict
  SL05  warning  two or more consecutive `and_then` links (list-like plot)
  SL06  warning  planted/paid-off setups that do not pair up (skipped when a THR ledger exists: DES-69 owns it)
  SL07  warning  crisis/climax without the protagonist's choice
  SL08  warning  no value axis changes over the whole story
  SL09  warning  unknown/missing beat function, duplicate beat id, function vs window disagreement
  SL10  warning  SCR scene without goal/obstacle/turn head, or a head pointing at a beat PLT lacks
  SL11  info     no bookends declared (micro tier)
  SL12  info     a beat sits outside the position seed of its function in the length tier
  SL13  warning  cut or speech-timing window too short for its action/dialogue density (DES-97)
  SL14  warning  reversed or inverted timecode in PLT beats or SCR cuts (DES-97)
  SL15  warning  audience_only knowledge term spoken in dialogue before character_learns (DES-97)
  SL16  warning  single scene overcrowded (>=4 beats in <=45s or >=4 distinct LOC tags) (DES-97)
  SL17  info     on-the-nose theme monologue, breather budget excess, or subplot_weave gap (DES-97)
  SL18  warn/inf speaker forbidden_words violation (warning) or cliche-guard pattern hit (info) (DES-97)
  SL19  info     spatial_metaphor inversion_scene or turning_prop missing from PLT/SCR (DES-99)
  SL20  info     protagonist.self_deception collapse_beat missing or ensemble_threads lacks convergence (DES-99)

The tool reads structure, never meaning: `lenses_not_checked` always lists what it cannot see.
Usage: story_lint.py --project ROOT [--json] [--strict]   (exit 1 only with --strict and an error finding; 2 unreadable project)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import story_doc as sd  # noqa: E402

SCHEMA = "story-lint-v1"
STRICT_CODES = {"SL01", "SL03", "SL09"}

_MICRO = ["logline", "protagonist.want", "opposition.on_screen", "stakes.STK", "stakes.visible_as", "ending.type"]
_SHORT = _MICRO + ["controlling_idea", "bookends"]
_MID = _SHORT + ["protagonist.need", "protagonist.flaw", "protagonist.decision_rule", "opposition.wants_same"]
REQUIRED_BY_TIER: dict[str, list[str]] = {"micro": _MICRO, "short": _SHORT, "mid": _MID, "long": _MID, "serial": _MID}
REQUIRED_BY_MODE: dict[str, list[str]] = {"argument": ["logline", "controlling_idea"], "ad": ["logline", "ending.type"]}

ABSTRACT_STAKES = {"명예", "행복", "자존심", "사랑", "인생", "미래", "꿈", "희망", "자유"}
_CONCRETE_REF = re.compile(r"\b(?:CHR|PRP|LOC|SET)-\w+")
_PLACEHOLDER = re.compile(r"^\s*<.*>\s*$")

CONFLICT_FUNCTIONS = {"inciting", "escalation", "contact", "reveal", "turn", "crisis", "climax"}
CHOICE_FUNCTIONS = {"crisis", "climax"}
VALUE_EXEMPT = {"hook", "setup", "button"}  # button shows aftermath; DES-70 §3.6 lists hook/setup, button added in implementation
BREATHER_TIERS = {"mid", "long", "serial"}
_KNOWLEDGE_LINE = re.compile(r"^\s*(audience_only|character_learns)\s*[—\-–:]\s*(.+?)\s*$", re.I)
_LOC_TAG = re.compile(r"(?<![A-Za-z0-9_])LOC-\d+(?![A-Za-z0-9_])")
_STOP_WORDS = {"이미", "그것", "이것", "정말", "아직", "다시", "때문", "결국", "있는", "없는", "하는", "되는", "사람", "자신"}

LENSES_CHECKED = [
    "story_core required fields by length tier", "beat value shift / conflict / link / choice fields",
    "setup-payoff pairing (when no THR ledger)", "beat function vocabulary and duplicates", "SCR scene heads",
]
LENSES_NOT_CHECKED = [
    "rules/timeline/state carryover (DES-69 QA-LOGIC)",
    "semantic judgement (QA1 lane D)",
]


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def thr_ids(project: Path) -> set[str] | None:
    """Thread ids of the DES-69 ledger `story-logic.json`; None when it is missing, unreadable or lists no thread."""
    data = _read_json(project / "story-logic.json")
    threads = data.get("threads") if isinstance(data, dict) else None
    if not isinstance(threads, list):
        return None
    ids = {str(t["id"]) for t in threads if isinstance(t, dict) and t.get("id")}
    return ids or None


def thr_present(project: Path) -> bool:
    """True when a thread ledger (DES-69) owns setup/payoff tracking for this project."""
    if thr_ids(project) is not None:
        return True
    for d in ("02_bible", "01_story", "01_script"):
        base = project / d
        if base.is_dir() and any(base.glob("THR*.md")):
            return True
    bible = _read_json(project / "series-bible.json")
    return isinstance(bible, dict) and bool(bible.get("threads"))


def _dig(data: dict, dotted: str) -> Any:
    cur: Any = data
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def _filled(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip()) and not _PLACEHOLDER.match(value)
    if isinstance(value, (dict, list)):
        return bool(value)
    return True


def _abstract(visible: str) -> bool:
    v = visible.strip()
    if _CONCRETE_REF.search(v):
        return False
    return v in ABSTRACT_STAKES or len(re.sub(r"\s", "", v)) <= 2


def _duration(project: Path, core: dict) -> float | None:
    gpr = _read_json(project / "00_brief/GPR.json")
    if isinstance(gpr, dict):
        axis = (gpr.get("axes") or {}).get("duration_s")
        if isinstance(axis, dict) and isinstance(axis.get("value"), (int, float)):
            return float(axis["value"])
    return None


def lint(project: Path, strict: bool = False) -> dict[str, Any]:
    findings: list[dict[str, str]] = []

    def add(code: str, severity: str, target: str, message: str, fix_hint: str = "") -> None:
        findings.append({"code": code, "severity": severity, "target": target, "message": message, "fix_hint": fix_hint})

    index = _read_json(project / "00_brief/index.json")
    index = index if isinstance(index, dict) else {}
    story_mode = index.get("story_mode") or "drama"
    serial = bool(index.get("serial"))
    docs = sd.load_story(project)
    core = docs.story_core
    result: dict[str, Any] = {
        "schema": SCHEMA, "contract": None, "story_mode": story_mode, "length_tier": None, "findings": findings,
        "lenses_checked": LENSES_CHECKED, "lenses_not_checked": LENSES_NOT_CHECKED,
    }

    def finish() -> dict[str, Any]:
        if strict:
            for f in findings:
                if f["code"] in STRICT_CODES and f["severity"] == "warning":
                    f["severity"] = "error"
        w = sum(1 for f in findings if f["severity"] in ("warning", "error"))
        i = sum(1 for f in findings if f["severity"] == "info")
        result["summary_line"] = f"구조 점검: 경고 {w}건 · 안내 {i}건" + (" (" + ", ".join(sorted({f['code'] for f in findings})) + ")" if findings else "")
        return result

    if docs.story_core_error:
        add("SL01", "warning", "story_core", docs.story_core_error, "SYN의 ## story_core 아래 ```json 블록을 올바른 JSON으로 고친다")
        return finish()
    if core is None:
        add("SL00", "info", "SYN", "story_core 블록 없음 — legacy 프로젝트로 보고 구조 검사를 건너뜀")
        return finish()
    if core.get("story_contract") != 2:
        add("SL00", "info", "story_core", f"story_contract={core.get('story_contract')!r} (2가 아님) — legacy로 보고 구조 검사를 건너뜀")
        return finish()
    result["contract"] = 2

    if "story_mode" not in index:
        add("SL00", "info", "00_brief/index.json", "story_mode 미지정 — drama로 가정")

    # ---- length tier
    duration = _duration(project, core)
    tier: str | None
    if core.get("length_tier"):
        tier = str(core["length_tier"])
        if tier not in sd.load_structure_profiles()["tiers"]:
            add("SL01", "warning", "story_core.length_tier", f"알 수 없는 length_tier {tier!r}")
            tier = sd.length_tier(duration, serial)
        elif not _filled(core.get("length_tier_reason")):
            add("SL01", "warning", "story_core.length_tier", "length_tier를 직접 지정하면 length_tier_reason이 필요하다")
    else:
        tier = sd.length_tier(duration, serial)
    if tier is None:
        add("SL00", "info", "length_tier", "길이를 알 수 없어(tier unknown) micro 최소 요구로 검사")
        tier = "micro"
    result["length_tier"] = tier

    # ---- SL01 / SL02 required fields
    required = REQUIRED_BY_MODE.get(story_mode) or REQUIRED_BY_TIER[tier]
    for path in required:
        if not _filled(_dig(core, path)):
            add("SL01", "warning", f"story_core.{path}", f"필수 필드 {path} 가 비어 있다 (length_tier={tier})", "값을 채운다")
    visible = _dig(core, "stakes.visible_as")
    if isinstance(visible, str) and _filled(visible) and _abstract(visible):
        add("SL01", "warning", "story_core.stakes.visible_as", f"visible_as {visible!r} 는 화면에서 보이는 사람·물건·장소가 아니다",
            "CHR-/PRP-/LOC- 참조나 구체 명사로 쓴다")
    ci = core.get("controlling_idea")
    if isinstance(ci, dict) and ("value" in ci or "cause" in ci):
        for key in ("value", "cause"):
            if not _filled(ci.get(key)):
                add("SL02", "warning", f"story_core.controlling_idea.{key}", f"controlling_idea.{key} 가 비어 있다")

    registry = sd.load_beat_registry()
    profiles = sd.load_structure_profiles()
    beats = docs.beats
    if not beats:
        add("SL00", "info", "PLT", "PLT에서 비트(## Bnn)를 찾지 못해 비트 검사를 건너뜀")
    ad = story_mode == "ad"
    argument = story_mode == "argument"

    # ---- beat level
    for dup in docs.duplicate_beats:
        add("SL09", "warning", dup, f"비트 id {dup} 가 중복되어 첫 번째만 읽었다")
    run = 0
    for b in beats:
        fn = b.function
        if not fn:
            add("SL09", "warning", b.id, "function 이 없다", "story-beat-functions.yaml 의 id 중 하나를 적는다")
        elif fn not in registry:
            add("SL09", "warning", b.id, f"function {fn!r} 는 레지스트리에 없다", "story-beat-functions.yaml 의 id 를 쓴다")
        elif b.window and registry[fn]["window"] != b.window:
            add("SL09", "warning", b.id, f"function {fn} 의 window 는 {registry[fn]['window']} 인데 {b.window} 로 선언되었다")
        known = fn if fn in registry else None
        breather_ok = known == "breather" and tier in BREATHER_TIERS
        if known and not ad and known not in VALUE_EXEMPT and not breather_ok:
            if b.value is None:
                add("SL03", "warning", b.id, "value 가 없거나 형식이 맞지 않다 (`<가치 축> + → -`)")
            elif b.value.start == b.value.end:
                add("SL03", "warning", b.id, f"가치 {b.value.axis} 가 {b.value.start} → {b.value.end} 로 바뀌지 않는다")
        if known in CONFLICT_FUNCTIONS and not ad and not argument and not b.fields.get("conflict"):
            add("SL04", "warning", b.id, "conflict 가 없다 (`A >< B (무엇을 두고)`)")
        if b.link == "and_then":
            run += 1
            if run == 2:
                add("SL05", "warning", b.id, "and_then 연결이 연속되어 사건 나열로 읽힌다", "but 또는 therefore 로 이을 수 있는지 본다")
        else:
            run = 0
        if known in CHOICE_FUNCTIONS and not ad and not argument and not b.fields.get("choice"):
            add("SL07", "warning", b.id, f"{known} 비트에 주인공의 choice 가 없다")

    # ---- SL08: net value change over all axes
    if not ad:
        axes: dict[str, list[sd.Beat]] = {}
        for b in beats:
            if b.value:
                axes.setdefault(b.value.axis, []).append(b)
        if len(axes) >= 1 and sum(len(v) for v in axes.values()) >= 2 and all(v[0].value.start == v[-1].value.end for v in axes.values()):
            ending = core.get("ending") if isinstance(core.get("ending"), dict) else {}
            open_ok = ending.get("type") == "open" and _filled(ending.get("open_reason"))
            add("SL08", "info" if open_ok else "warning", "PLT", "모든 가치 축의 순변화가 0이다 (시작과 끝이 같다)",
                "열린 결말이면 ending.open_reason 에 사유를 적는다" if not open_ok else "")

    # ---- SL06 setups
    if not ad:
        _check_setups(docs, project, add)

    # ---- SL10 scene heads
    ids = {b.id for b in beats}
    for sid, head in docs.scenes.items():
        missing = [name for name, val in (("목표", head.goal), ("장애", head.obstacle), ("전환", head.turn_beat)) if not val]
        if missing:
            add("SL10", "warning", sid, "씬 머리 누락: " + ", ".join(missing))
        elif beats and head.turn_beat not in ids:
            add("SL10", "warning", sid, f"전환 {head.turn_beat} 는 PLT 에 없는 비트다")

    # ---- SL11 / SL12
    if tier == "micro" and story_mode in ("drama", "mv") and not _filled(core.get("bookends")) and not any(f["target"] == "story_core.bookends" for f in findings):
        add("SL11", "info", "story_core.bookends", "bookends 미선언 (루프형이 아니면 시작·끝 이미지의 대비를 적어 둔다)")
    windows = (profiles.get("function_windows") or {}).get(tier)
    if windows and duration:
        for b in beats:
            if b.function in registry and b.t and b.function in windows:
                mid = (b.t[0] + b.t[1]) / 2 / duration * 100
                lo, hi = windows[b.function]
                if not lo <= mid <= hi:
                    add("SL12", "info", b.id, f"{b.function} 비트 중간이 {mid:.0f}% 지점 — {tier} 시드 {lo}-{hi}% 밖 (참고용)")
    _check_des97(docs, core, tier, profiles, ad, add)
    return finish()


def _clean_action_len(text: str) -> int:
    s = re.sub(r"`[^`]*`|S\d{2}-C\d{2}|\(\d+(?:\.\d+)?\s*[-–~]\s*\d+(?:\.\d+)?\s*s\)|AFP-\d+|재사용[^:]*:|신규 생성[^:]*:", "", text)
    return len(re.sub(r"\s+", "", s))


def _scene_num(sid: str | None) -> int | None:
    if not sid:
        return None
    m = re.search(r"S(\d{2})", sid)
    return int(m.group(1)) if m else None


def _extract_terms(phrase: str) -> list[str]:
    out = []
    for raw in re.split(r"[,·/]+", phrase):
        tok = raw.strip(" .!?'\"`()")
        if len(tok) >= 2 and tok not in _STOP_WORDS:
            out.append(tok)
    return out


def _check_des97(docs: sd.StoryDocs, core: dict, tier: str, profiles: dict, ad: bool, add) -> None:
    # ---- SL13: cut / speech-timing density
    for cut in docs.scr_cuts:
        dur = cut.get("duration")
        if dur is not None and dur <= 0.8 and _clean_action_len(cut.get("text", "")) >= 25:
            add("SL13", "warning", cut["scene"], f"{dur:.2f}s 컷에 행동 지문이 과밀하다 ({_clean_action_len(cut['text'])}자)",
                "컷 길이를 늘리거나 행동을 다음 컷으로 분할한다")
    for item in docs.speech_timing:
        dur = item.get("duration_s", item.get("duration"))
        if dur is None and isinstance(item.get("start"), (int, float)) and isinstance(item.get("end"), (int, float)):
            dur = float(item["end"]) - float(item["start"])
        txt = str(item.get("text") or "")
        if isinstance(dur, (int, float)) and dur <= 0.8 and len(re.sub(r"\s+", "", txt)) >= 12:
            target = str(item.get("id") or item.get("line_id") or "speech-timing")
            add("SL13", "warning", target, f"{dur:.2f}s 구간에 대사가 과밀하다 ({len(re.sub(r'\\s+', '', txt))}자)")

    # ---- SL14: reversed timecodes in PLT beats and SCR cuts
    prev_t: float | None = None
    for b in docs.beats:
        if not b.t:
            continue
        if b.t[1] < b.t[0]:
            add("SL14", "warning", b.id, f"비트 구간 역전: {b.t[0]}-{b.t[1]}s")
        elif prev_t is not None and b.t[0] < prev_t:
            add("SL14", "warning", b.id, f"비트 시작 시각 역전: {b.t[0]}s < 직전 {prev_t}s")
        prev_t = b.t[0]
    prev_c: float | None = None
    for cut in docs.scr_cuts:
        s, e = cut.get("start"), cut.get("end")
        if s is None or e is None:
            continue
        if e < s:
            add("SL14", "warning", cut["scene"], f"컷 구간 역전: {s}-{e}s")
        elif prev_c is not None and s < prev_c:
            add("SL14", "warning", cut["scene"], f"컷 시작 시각 역전: {s}s < 직전 {prev_c}s")
        prev_c = s

    # ---- SL15: premature knowledge leak candidates
    aud_only: list[tuple[str, int, str]] = []
    learned_at: dict[str, int] = {}
    for b in docs.beats:
        raw_k = b.fields.get("knowledge", "")
        mk = _KNOWLEDGE_LINE.match(raw_k)
        snum = _scene_num(b.scene)
        if not mk or snum is None:
            continue
        kind, payload = mk.group(1).lower(), mk.group(2)
        for term in _extract_terms(payload):
            if kind == "audience_only":
                aud_only.append((b.id, snum, term))
            elif kind == "character_learns":
                learned_at[term] = min(learned_at.get(term, snum), snum)
    if aud_only and docs.dialogue_entries:
        seen_leak: set[tuple[str, str]] = set()
        for bid, planted_s, term in aud_only:
            learn_s = learned_at.get(term)
            for d in docs.dialogue_entries:
                ds = _scene_num(d["scene"])
                if ds is None or term not in d["text"]:
                    continue
                is_leak = (learn_s is not None and ds < learn_s) or (learn_s is None and ds >= planted_s)
                if is_leak and (d["id"], term) not in seen_leak:
                    seen_leak.add((d["id"], term))
                    add("SL15", "warning", d["id"], f"미공개(audience_only) 정보 후보 {term!r} 가 대사에 노출됨 ({bid}/{d['scene']})",
                        "인물이 실제로 알게 되는 character_learns 비트 이후로 옮기거나 비언어로 암시한다")

    # ---- SL16: single scene overcrowding
    by_scene: dict[str, list[sd.Beat]] = {}
    for b in docs.beats:
        if b.scene:
            by_scene.setdefault(b.scene, []).append(b)
    for sid, sbeats in by_scene.items():
        timed = [b.t for b in sbeats if b.t]
        if len(sbeats) >= 4 and timed:
            span = max(t[1] for t in timed) - min(t[0] for t in timed)
            if span <= 45.0:
                add("SL16", "warning", sid, f"단일 씬에 비트 {len(sbeats)}개가 {span:.1f}s 안에 밀집됨",
                    "사건을 다음 씬으로 나누거나 불필요한 비트를 합친다")
    for sid, body in docs.scene_texts.items():
        locs = sorted(set(_LOC_TAG.findall(body)))
        if len(locs) >= 4:
            add("SL16", "warning", sid, f"단일 씬에 장소 태그가 {len(locs)}개 혼재됨 ({', '.join(locs)})",
                "장소 전환 단위로 씬을 분리한다")

    # ---- SL17: on-the-nose theme monologue / breather budget / subplot_weave gap
    if not ad and docs.dialogue_entries:
        ci = core.get("controlling_idea") if isinstance(core.get("controlling_idea"), dict) else {}
        val_word = str(ci.get("value") or "").strip()
        cause_words = [t for t in re.split(r"[\s,·/]+", str(ci.get("cause") or "")) if len(t) >= 2 and t not in _STOP_WORDS]
        tail_start = max(0, int(len(docs.dialogue_entries) * 0.8))
        for d in docs.dialogue_entries[tail_start:]:
            if not d["is_vo"]:
                continue
            hit_val = len(val_word) >= 2 and val_word in d["text"]
            hit_cause = [w for w in cause_words if w in d["text"]]
            if hit_val or len(hit_cause) >= 2:
                add("SL17", "info", d["id"], "마지막 구간 독백/VO가 통제 아이디어를 직접 낭독하는지 확인",
                    "대사 설명 대신 행동·소품 상태로 치환을 검토한다")
    breathers = [b for b in docs.beats if b.function == "breather"]
    if breathers and docs.beats:
        cap_pct = float(profiles.get("breather_max_pct", 15))
        pct = len(breathers) / len(docs.beats) * 100
        if tier == "micro":
            add("SL17", "info", breathers[0].id, "micro(≤60초) 계층에서 breather 비트는 권장하지 않는다")
        elif pct > cap_pct:
            add("SL17", "info", "PLT", f"breather 비트 비중 {pct:.0f}% 가 권장 상한 {cap_pct:.0f}% 를 초과한다")
    gap_max = int(profiles.get("subplot_gap_max_rows", 3))
    if len(docs.subplot_weave) >= gap_max:
        cols = list(docs.subplot_weave[0].keys())[1:]
        for col in cols:
            run = 0
            for row in docs.subplot_weave:
                val = (row.get(col) or "").strip()
                if not val or val in ("-", "—", "없음"):
                    run += 1
                    if run == gap_max:
                        add("SL17", "info", col, f"subplot_weave {col} 이 연속 {gap_max}행 이상 비어 있다")
                else:
                    run = 0

    # ---- SL18: voice_profiles forbidden_words (warning) + cliche-guard (info)
    if docs.voice_profiles_error:
        add("SL18", "warning", "voice_profiles", docs.voice_profiles_error)
    cliche_data = sd.load_cliche_guard()
    cliche_patterns = [
        (p["id"], p.get("label", p["id"]), [re.compile(rx) for rx in p.get("examples", []) if rx])
        for p in (cliche_data.get("global_patterns") or []) if isinstance(p, dict) and p.get("id")
    ]
    for d in docs.dialogue_entries:
        sp = d.get("speaker") or ""
        if sp and docs.voice_profiles:
            prof = docs.voice_profiles.get(sp)
            if isinstance(prof, dict):
                for fw in prof.get("forbidden_words") or []:
                    if isinstance(fw, str) and fw.strip() and fw in d["text"]:
                        add("SL18", "warning", d["id"], f"{sp} 금기어({fw!r}) 가 대사에 등장함",
                            "SYN voice_profiles 말투 지문에 맞춰 교체한다")
        for cid, label, regexes in cliche_patterns:
            if any(rx.search(d["text"]) for rx in regexes):
                add("SL18", "info", d["id"], f"클리셰 패턴 후보 [{cid}] {label}",
                    "references/cliche-guard.yaml 대체 가이드를 참고해 폴리싱한다")
                break

    # ---- SL19 (DES-99): spatial_metaphor realization check
    sm = core.get("spatial_metaphor") if isinstance(core.get("spatial_metaphor"), dict) else None
    if sm and any(_filled(sm.get(k)) for k in ("motif", "inversion_scene", "turning_prop")):
        inv_s = str(sm.get("inversion_scene") or "").strip()
        if _filled(inv_s) and docs.scenes and inv_s not in docs.scenes:
            add("SL19", "info", "story_core.spatial_metaphor.inversion_scene",
                f"spatial_metaphor 역전 씬 {inv_s} 가 SCR 에 없다",
                "SCR 씬 ID와 spatial_metaphor.inversion_scene 을 맞춘다")
        tprop = str(sm.get("turning_prop") or "").strip()
        if _filled(tprop):
            prop_tok = re.search(r"PRP-\d+", tprop)
            needle = prop_tok.group(0) if prop_tok else tprop
            combined_story = "\n".join(docs.scene_texts.values()) + "\n" + "\n".join(
                " ".join(b.fields.values()) for b in docs.beats
            )
            if needle and needle not in combined_story:
                add("SL19", "info", "story_core.spatial_metaphor.turning_prop",
                    f"spatial_metaphor 핵심 소품({needle})이 PLT/SCR 본문에 나타나지 않는다",
                    "전환 비트나 씬 지문에 핵심 소품을 배치한다")

    # ---- SL20 (DES-99): self_deception collapse_beat & ensemble_threads convergence
    prot = core.get("protagonist") if isinstance(core.get("protagonist"), dict) else {}
    sdec = prot.get("self_deception") if isinstance(prot.get("self_deception"), dict) else None
    if sdec and _filled(sdec.get("collapse_beat")):
        cbeat = str(sdec["collapse_beat"]).strip()
        beat_ids = {b.id for b in docs.beats}
        if beat_ids and cbeat not in beat_ids:
            add("SL20", "info", "story_core.protagonist.self_deception",
                f"self_deception 붕괴 비트 {cbeat} 가 PLT 에 없다",
                "PLT에 붕괴 비트를 추가하거나 collapse_beat를 실제 비트 ID로 맞춘다")
    if len(docs.ensemble_threads) >= 3:
        conv_vals: list[str] = []
        for row in docs.ensemble_threads:
            conv_key = next((k for k in row if "수렴" in k or "converg" in k.lower()), list(row.keys())[-1])
            val = (row.get(conv_key) or "").strip()
            tid = next((row[k] for k in row if k), "ENS")
            if not val or val in ("-", "—", "없음"):
                add("SL20", "info", tid, f"ensemble_threads {tid} 의 수렴 회차/씬이 비어 있다",
                    "독립 스레드가 메인 플롯과 만나는 수렴 지점을 명시한다")
            else:
                conv_vals.append(val)
        if conv_vals and len(set(conv_vals)) == len(conv_vals) and len(conv_vals) >= 3:
            add("SL20", "info", "PLT.ensemble_threads",
                "ensemble_threads 3개 이상 스레드가 공통 수렴 지점을 공유하지 않는다",
                "최소 2개 이상 스레드가 수렴하는 공통 회차/씬을 설계한다")

    # ---- SL21 (DES-105): Enter Late, Leave Early scene density guard
    _enter_filler_re = re.compile(
        r"(?:문을\s*두드|노크를?\s*하|들어와서?\s*인사|안녕하세요|자리에\s*앉아\s*물|차를?\s*마시며\s*인사|"
        r"\bknocks?\s+on\s+the\s+door\b|\bwalks?\s+in\s+and\s+greets?\b|\bsits?\s+down\s+and\s+sips?\b)",
        re.I,
    )
    _leave_filler_re = re.compile(
        r"(?:안녕히\s*가세요|잘\s*가라고?\s*인사|문을\s*닫고\s*나간\s*뒤\s*잠시|"
        r"\bthey\s+say\s+goodbye\b|\bwaves?\s+farewell\s+and\s+leaves?\b)",
        re.I,
    )
    for sid, stxt in sorted(docs.scene_texts.items()):
        non_empty = [ln.strip() for ln in stxt.splitlines() if ln.strip() and not ln.strip().startswith("#")]
        head_blob = " ".join(non_empty[:2])
        tail_blob = " ".join(non_empty[-2:]) if len(non_empty) >= 2 else ""
        if _enter_filler_re.search(head_blob):
            add("SL21", "warning", sid,
                f"{sid}: 씬 도입부가 일반 입장·노크·인사·착석 사족으로 시작함 (Enter Late 위반 후보)",
                "갈등이나 사건이 이미 시작된 지점에서 씬을 열어 밀도를 높인다")
        elif tail_blob and _leave_filler_re.search(tail_blob):
            add("SL21", "warning", sid,
                f"{sid}: 씬 말미에 불필요한 작별·퇴장 인사가 이어짐 (Leave Early 위반 후보)",
                "핵심 감정·정보 전환 직후 과감히 컷해 다음 씬으로 넘긴다")

    # ---- SL22 (DES-105): Macro Tension-Release Wave (prevent 4+ consecutive max-tension fatigue)
    _high_tension_re = re.compile(
        r"(?:폭발|살인|격투|추격|절규|비명|붕괴|총격|칼|독살|위기|절정|climax|explosion|fight|chase|murder|scream|crisis|attack|ambush)",
        re.I,
    )
    _breather_re = re.compile(
        r"(?:고요|숨을?\s*고르|휴식|미소|유머|잔잔|평온|이완|회상|quiet|breather|calm|relief|humor|smile|rest|tender)",
        re.I,
    )
    streak = 0
    streak_scenes: list[str] = []
    for sid, stxt in sorted(docs.scene_texts.items()):
        if _high_tension_re.search(stxt) and not _breather_re.search(stxt):
            streak += 1
            streak_scenes.append(sid)
            if streak == 4:
                add("SL22", "warning", ",".join(streak_scenes),
                    f"연속 {streak}씬({', '.join(streak_scenes)}) 이상 최고 긴장만 지속되어 이완(Breather) 구간이 없음",
                    "클라이맥스 전후에 짧은 숨 고르기·이완 씬을 배치해 낙차를 키운다")
        else:
            streak = 0
            streak_scenes = []


def _check_setups(docs: sd.StoryDocs, project: Path, add) -> None:
    order = {b.id: b.order for b in docs.beats}
    thr = thr_present(project)
    ledger_ids = thr_ids(project)
    planted: dict[str, str] = {}
    paid: dict[str, str] = {}
    for b in docs.beats:
        for kind, spid in b.setup_refs:
            (planted if kind == "plants" else paid).setdefault(spid, b.id)
    rows = {r["id"]: r for r in docs.setups}
    for spid, r in rows.items():
        if r["plant"]:
            planted.setdefault(spid, r["plant"])
        if r["payoff"]:
            paid.setdefault(spid, r["payoff"])
        if thr and not r["thr"]:
            add("SL06", "info", spid, f"{spid} 는 THR 에 등록되지 않았다 (THR 이 정본)")
        elif thr and ledger_ids is not None and r["thr"] not in ledger_ids:
            add("SL06", "info", spid, f"{spid} 의 thr {r['thr']} 가 story-logic.json threads 에 없다")
    if thr:
        return
    for spid in sorted(set(planted) | set(paid)):
        p, q = planted.get(spid), paid.get(spid)
        if p and not q:
            add("SL06", "warning", spid, f"{spid} 를 {p} 에서 심었지만 회수하는 비트가 없다")
        elif q and not p:
            add("SL06", "warning", spid, f"{spid} 를 {q} 에서 회수하지만 심은 비트가 없다")
        elif p in order and q in order and order[q] <= order[p]:
            add("SL06", "warning", spid, f"{spid} 의 회수({q})가 심기({p})보다 앞이거나 같다")
        elif (p and p not in order) or (q and q not in order):
            add("SL06", "warning", spid, f"{spid} 가 PLT 에 없는 비트를 가리킨다")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--project", required=True, type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true", help="promote SL01/SL03/SL09 to errors (exit 1)")
    args = ap.parse_args(argv)
    if not args.project.is_dir():
        print(f"error: project directory not found: {args.project}", file=sys.stderr)
        return 2
    result = lint(args.project, strict=args.strict)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(result["summary_line"])
        for f in result["findings"]:
            print(f"  {f['severity']:7} {f['code']} {f['target']}: {f['message']}")
    return 1 if args.strict and any(f["severity"] == "error" for f in result["findings"]) else 0


if __name__ == "__main__":
    raise SystemExit(main())
