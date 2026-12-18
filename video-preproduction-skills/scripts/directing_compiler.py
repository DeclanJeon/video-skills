#!/usr/bin/env python3
"""DES-66 script-to-directing compiler (offline, deterministic).

Subcommands:
  plan      compile a script markdown or script-beats-v1 JSON into directing-plan-v1
  check     validate a plan (DC-01..DC-09; DC-11 with --plt)
  profiles  list genre directing profiles (GDP) and match axes
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import statistics
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

try:  # PyYAML is present in this repo, but keep a JSON fallback for portability.
    import yaml  # type: ignore
except Exception:  # pragma: no cover
    yaml = None

SCRIPT_DIR = Path(__file__).resolve().parent
PRE_ROOT = SCRIPT_DIR.parent
REPO_ROOT = PRE_ROOT.parent
PROFILES_DIR = REPO_ROOT / "genre-kb" / "profiles"
sys.path.insert(0, str(SCRIPT_DIR))

import story_doc  # noqa: E402

try:
    import genre_profile as gp  # type: ignore
except Exception:  # pragma: no cover
    gp = None
try:
    import direction_matrix as dm  # type: ignore
except Exception:  # pragma: no cover
    dm = None

DEPARTMENTS = [
    "production-director", "story-writer", "cinematographer", "lighting-director",
    "performance-director", "film-editor", "sound-designer", "storyboard-artist",
    "video-prompt-engineer", "costume-designer", "production-designer",
    "assistant-director", "production-qa",
]
REQUIRED_DEPTS = [
    "cinematographer", "lighting-director", "performance-director",
    "film-editor", "sound-designer", "video-prompt-engineer",
]
FALLBACK_CHAIN = ["escalation", "turn", "contact", "hook"]
CLOSE_SIZES = {"ECU", "CU", "MCU", "OTS"}
WIDE_SIZES = {"WS", "EWS", "WS/EIS"}
STATIC_CAMERAS = {"locked_off_hold", "static", "tripod_lock"}
JL_TRANSITIONS = {"j_cut", "l_cut", "jl_cut"}
REQUIRED_BEAT_FIELDS = ["shot_size", "camera", "duration_s", "sound", "emotion_id"]
PROFILE_SCHEMA = "genre-directing-profile-v1"
PLAN_SCHEMA = "directing-plan-v1"


# ───────────────────────── helpers ─────────────────────────
def load_data(text: str) -> Any:
    if yaml is not None:
        return yaml.safe_load(text)
    return json.loads(text)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_plan_hash(plan: dict[str, Any]) -> str:
    clone = {k: v for k, v in plan.items() if k not in ("generated_at", "plan_sha256")}
    blob = json.dumps(clone, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def profile_path(profile_id: str, profiles_dir: Path | None = None) -> Path:
    return (profiles_dir or PROFILES_DIR) / f"{profile_id}.yaml"


def load_profile(profile_id: str, profiles_dir: Path | None = None) -> tuple[dict[str, Any] | None, str | None, str | None]:
    path = profile_path(profile_id, profiles_dir)
    if not path.is_file():
        # Profile files may use a descriptive filename (<slug>.yaml) while declaring
        # profile_id inside; resolve by declared profile_id as a deterministic fallback.
        root = profiles_dir or PROFILES_DIR
        if root.is_dir():
            for candidate in sorted(root.glob("*.yaml")):
                try:
                    cand = load_data(candidate.read_bytes().decode("utf-8"))
                except Exception:
                    continue
                if isinstance(cand, dict) and str(cand.get("profile_id") or candidate.stem) == profile_id:
                    path = candidate
                    break
    if not path.is_file():
        return None, None, f"profile not found: {profile_id}"
    raw = path.read_bytes()
    try:
        data = load_data(raw.decode("utf-8"))
    except Exception as exc:
        return None, None, f"profile parse error ({profile_id}): {exc}"
    if not valid_profile(data):
        return None, None, f"profile schema violation: {profile_id}"
    return data, sha256_bytes(raw), None


def valid_profile(data: Any) -> bool:
    if not isinstance(data, dict):
        return False
    if data.get("schema") != PROFILE_SCHEMA:
        return False
    if not isinstance(data.get("profile_id"), str) or not data["profile_id"]:
        return False
    if not isinstance(data.get("match"), dict) or not data["match"]:
        return False
    if not isinstance(data.get("bands"), dict):
        return False
    if not isinstance(data.get("beats"), list):
        return False
    if not isinstance(data.get("do_not", []), list):
        return False
    for key, val in data.get("match", {}).items():
        if not isinstance(val, list) or not all(isinstance(x, str) for x in val):
            return False
    for beat in data.get("beats", []):
        if not isinstance(beat, dict) or not beat.get("function"):
            return False
    return True


def list_profiles(profiles_dir: Path | None = None) -> list[tuple[str, dict[str, Any], str, Path]]:
    root = profiles_dir or PROFILES_DIR
    out = []
    if not root.is_dir():
        return out
    for path in sorted(root.glob("*.yaml")):
        try:
            raw = path.read_bytes()
            data = load_data(raw.decode("utf-8"))
        except Exception:
            continue
        if not isinstance(data, dict):
            continue
        pid = data.get("profile_id") or path.stem
        out.append((str(pid), data, sha256_bytes(raw), path))
    return out


def round4(x: float) -> float:
    return round(float(x) + 0.0, 4)


def round2(x: float) -> float:
    return round(float(x) + 0.0, 2)


def hamilton(weights: list[float], total: float) -> list[float]:
    """Largest remainder allocation to 0.01s units (deterministic)."""
    if not weights:
        return []
    units = int(round(total * 100))
    sw = sum(weights)
    if sw <= 0:
        weights = [1.0] * len(weights)
        sw = float(len(weights))
    quotas = [units * w / sw for w in weights]
    floors = [int(math.floor(q + 1e-12)) for q in quotas]
    remainders = [quotas[i] - floors[i] for i in range(len(quotas))]
    left = units - sum(floors)
    order = sorted(range(len(quotas)), key=lambda i: (-remainders[i], i))
    for i in order[:left]:
        floors[i] += 1
    return [u / 100.0 for u in floors]


# ───────────────────────── profiles / GPR ─────────────────────────
def profile_match_axes(profile: dict[str, Any]) -> list[str]:
    return list(profile.get("match", {}).keys())


def gpr_axis_values(gpr: dict[str, Any], axis: str) -> list[str]:
    ax = (gpr.get("axes") or {}).get(axis) or {}
    vals = ax.get("values") if isinstance(ax, dict) else ax
    if isinstance(vals, str):
        return [vals]
    return [str(v) for v in (vals or [])]


def candidate_profiles(gpr: dict[str, Any], profiles: list[tuple[str, dict, str, Path]]) -> list[tuple[tuple, dict, str]]:
    """Match GDP profiles against GPR facets; returns sorted (score_key, profile, sha)."""
    scored = []
    for pid, prof, psha, _ in profiles:
        match = prof.get("match") or {}
        matched_axes = 0
        matched_pairs = 0
        first_axis_rank = 10**6
        match_any = False
        for idx, (axis, allowed) in enumerate(match.items()):
            gvals = set(gpr_axis_values(gpr, axis))
            if not gvals:
                continue
            hits = len(gvals & set(str(x) for x in allowed))
            if hits:
                match_any = True
                matched_axes += 1
                matched_pairs += hits
                first_axis_rank = min(first_axis_rank, idx)
        if match_any:
            scored.append(((-matched_axes, -matched_pairs, first_axis_rank, pid), prof, psha))
    scored.sort(key=lambda x: x[0])
    return scored


def _tied_top_candidates(cands: list[tuple[tuple, dict, str]]) -> bool:
    """True when two or more candidates share the best match score (ignoring profile_id tiebreak)."""
    if len(cands) < 2:
        return False
    top = cands[0][0][:-1]
    return any(c[0][:-1] == top for c in cands[1:])


def build_gpr(request: str, fmt: str | None = None, aspect: str | None = None, gpr_path: str | None = None) -> dict[str, Any]:
    if gpr_path:
        gpr = json.loads(Path(gpr_path).read_text(encoding="utf-8"))
    elif gp is not None and request:
        gpr = gp.build(request)
    else:
        gpr = {"axes": {}, "route": "R-LIVE"}
    axes = gpr.setdefault("axes", {})
    if fmt:
        axes["format"] = {"values": [fmt], "source": "explicit", "confidence": 1.0, "evidence": ["--format"]}
    if aspect:
        axes["aspect"] = {"values": [aspect], "source": "explicit", "confidence": 1.0, "evidence": ["--aspect"]}
    gpr.setdefault("route", "R-LIVE")
    return gpr


def profile_gpr(profile: dict[str, Any], fmt: str | None = None, aspect: str | None = None) -> dict[str, Any]:
    axes: dict[str, Any] = {}
    for axis, vals in (profile.get("match") or {}).items():
        axes[axis] = {"values": list(vals), "source": "profile", "confidence": 0.7, "evidence": [f"profile:{profile.get('profile_id')}"]}
    if fmt:
        axes["format"] = {"values": [fmt], "source": "explicit", "confidence": 1.0, "evidence": ["--format"]}
    if aspect:
        axes["aspect"] = {"values": [aspect], "source": "explicit", "confidence": 1.0, "evidence": ["--aspect"]}
    return {"axes": axes, "route": "R-LIVE"}


# ───────────────────────── script parsing ─────────────────────────
FUNC_KEYWORDS: list[tuple[str, list[str]]] = [
    ("reveal", ["reveal", "정체", "드러", "폭로", "밝혀", "발각", "들통", "정체가"]),
    ("contact", ["접촉", "시선", "손", "닿", "만지", "포옹", "키스", "스치", "contact", "touch"]),
    ("turn", ["반전", "전환", "결심", "고백", "결정", "변화", "turn"]),
    ("escalation", ["갈등", "반박", "위협", "굴욕", "대립", "충돌", "압박", "conflict", "escalat"]),
    ("ecu_insert", ["ecu", "인서트", "클로즈업 인서트", "insert"]),
    ("dual_rhythm", ["이중 리듬", "dual rhythm", "dual_rhythm"]),
]
KNOWN_FUNCTIONS = {"hook", "escalation", "contact", "reveal", "turn", "button", "dual_rhythm", "ecu_insert"}


def classify_function(text: str, index: int, total: int, heading: str = "") -> tuple[str, float, str]:
    low = text.lower()
    head_low = (heading or "").lower()
    explicit = re.search(r"(?:function\s*[:=]\s*|\[|\()?\b(hook|escalation|contact|reveal|turn|button|dual_rhythm|ecu_insert)\b", low)
    if explicit and (re.search(r"function\s*[:=]", low) or f"[{explicit.group(1)}]" in low or f"({explicit.group(1)})" in low):
        return explicit.group(1), 0.95, "explicit"
    if re.match(r"^\s*(?:#+\s*)?(?:b\d+\s*)?[\[\(]?(hook|escalation|contact|reveal|turn|button)\b", low):
        return re.match(r"^\s*(?:#+\s*)?(?:b\d+\s*)?[\[\(]?(hook|escalation|contact|reveal|turn|button)", low).group(1), 0.9, "heading"
    if index == 0:
        return "hook", 0.7, "position_first"
    if index == total - 1:
        return "button", 0.7, "position_last"
    for scope, label in ((head_low, "heading_keyword"), (low, "keyword")):
        for func, words in FUNC_KEYWORDS:
            if any(w in scope for w in words):
                return func, 0.8 if label == "heading_keyword" else 0.75, label
    if index == 1:
        return "escalation", 0.55, "position_second"
    return "escalation", 0.4, "default_escalation"


def parse_markdown_beats(text: str) -> list[dict[str, Any]]:
    lines = text.splitlines()
    sections: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    scene_re = re.compile(r"^\s*(?:SCENE\b|S\d+\b|\[(\d{1,2}):(\d{2})\])", re.I)
    heading_re = re.compile(r"^\s*(#{1,6})\s*(.+?)\s*$")
    dialogue_re = re.compile(r'^\s*(?:[-*]\s*)?(?:"|“|대사\s*[:：]|\*\*[^*]+\*\*\s*[:：]|[-*]\s*["“])')
    for raw in lines:
        line = raw.rstrip()
        hm = heading_re.match(line)
        if hm:
            current = {"heading": hm.group(2).strip(), "lines": [], "explicit_time": None}
            sections.append(current)
            continue
        sm = scene_re.match(line)
        if sm:
            is_time_only = sm.group(1) is not None and not re.match(r"^\s*(?:SCENE|S\d+)\b", line, re.I)
            if is_time_only and current is not None:
                if current.get("explicit_time") is None:
                    current["explicit_time"] = int(sm.group(1)) * 60 + int(sm.group(2))
                current["lines"].append(line)
                continue
            if current is None or current["lines"] or current["heading"]:
                t = None
                if sm.group(1) is not None:
                    t = int(sm.group(1)) * 60 + int(sm.group(2))
                current = {"heading": line.strip(), "lines": [], "explicit_time": t}
                sections.append(current)
                continue
        if current is None:
            if line.strip():
                current = {"heading": "", "lines": [], "explicit_time": None}
                sections.append(current)
            else:
                continue
        if line.strip():
            current["lines"].append(line)
    beats: list[dict[str, Any]] = []
    for idx, sec in enumerate(sections):
        heading = sec["heading"]
        body_lines = [l for l in sec["lines"] if l.strip()]
        if not heading and not body_lines:
            continue
        dialogue_lines = [l.strip() for l in body_lines if dialogue_re.match(l)]
        has_dialogue = bool(dialogue_lines)
        summary = heading if heading else (body_lines[0].strip() if body_lines else "")
        combined = "\n".join([heading] + body_lines)
        func, conf, fsrc = classify_function(f"{heading}\n{combined}", idx, len(sections), heading=heading)
        explicit_dur = None
        dur_m = re.search(r"\((\d+(?:\.\d+)?)\s*s\)", heading)
        if dur_m:
            explicit_dur = float(dur_m.group(1))
        beats.append({
            "id": f"M{len(beats) + 1:02d}",
            "function": func,
            "function_source": fsrc,
            "summary": summary.strip("# ").strip() or func,
            "dialogue": " ".join(dialogue_lines)[:400],
            "has_dialogue": has_dialogue,
            "text": combined,
            "duration_s": explicit_dur,
            "t_start": sec.get("explicit_time"),
        })
    return beats


def parse_beats_json(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema") != "script-beats-v1" or not isinstance(data.get("beats"), list):
        raise ValueError("--beats must be a script-beats-v1 object with a beats array")
    out = []
    for i, b in enumerate(data["beats"], 1):
        if not isinstance(b, dict):
            raise ValueError("beat entries must be objects")
        dur = b.get("duration_s")
        if dur is None and b.get("t_end") is not None and b.get("t_start") is not None:
            dur = float(b["t_end"]) - float(b["t_start"])
        dialogue = b.get("dialogue_ko") or b.get("dialogue_en") or b.get("dialogue") or ""
        text = " ".join(str(x) for x in [b.get("function", ""), b.get("summary", ""), b.get("emotion", ""), dialogue] if x)
        func = b.get("function")
        if func not in KNOWN_FUNCTIONS:
            func, _, _ = classify_function(text, i - 1, len(data["beats"]))
        out.append({
            "id": str(b.get("id") or f"M{i:02d}"),
            "function": func,
            "function_source": "input",
            "summary": str(b.get("summary") or func),
            "dialogue": str(dialogue),
            "has_dialogue": bool(str(dialogue).strip()),
            "text": text,
            "duration_s": float(dur) if dur is not None else None,
            "t_start": b.get("t_start"),
            "emotion": b.get("emotion", ""),
            "evidence": b.get("evidence") if isinstance(b.get("evidence"), list) else [],
        })
    return out


# ───────────────────────── PLT input (DES-70 §3.5) ─────────────────────────
EMO_ID = re.compile(r"^EMO-\d+$")
PLT_STORY_KEYS = ("conflict", "turn", "link", "choice", "knowledge", "status_shift", "setup_payoff")


def resolve_plt_version(project: Path | None, plt_path: Path) -> str:
    """Pinned PLT version: ledger.json current entry, else a `version: vN` header line, else `unpinned`."""
    root = project or plt_path.resolve().parent.parent
    ledger = root / "ledger.json"
    if ledger.is_file():
        try:
            data = json.loads(ledger.read_text(encoding="utf-8"))
            entries = (data.get("artifacts") or {}).get("PLT") if isinstance(data, dict) and isinstance(data.get("artifacts"), dict) else None
            current = [e for e in (entries or []) if isinstance(e, dict) and e.get("status") == "current"]
            if current:
                return f"v{int(current[-1]['version'])}"
        except (OSError, ValueError, KeyError, TypeError):
            pass
    try:
        for line in plt_path.read_text(encoding="utf-8").splitlines()[:15]:
            m = re.match(r"^\s*version\s*[:：]\s*v?(\d+)\s*$", line)
            if m:
                return f"v{m.group(1)}"
    except OSError:
        pass
    return "unpinned"


def parse_plt_beats(plt_text: str, scr_text: str | None, plt_version: str) -> list[dict[str, Any]]:
    """Macro beats from a PLT (and optionally its SCR) in the shape `compile_plan` consumes."""
    beats, _dups = story_doc.parse_plt(plt_text)
    registry = story_doc.load_beat_registry()
    scenes, intents = story_doc.parse_scr(scr_text or "")
    dialogue = story_doc.scene_dialogue(scr_text or "")
    out: list[dict[str, Any]] = []
    for idx, b in enumerate(beats):
        lines = dialogue.get(b.scene or "", [])
        spoken = " ".join(text for _, text in lines)
        summary = str(b.fields.get("summary") or "").strip()
        emotion = str(b.fields.get("emotion") or "").strip()
        text = " ".join(x for x in (b.function or "", summary, emotion, spoken) if x)
        fallback = False
        if b.function in registry:
            dp = registry[b.function]["dplan_function"]
            func = dp if isinstance(dp, str) else str(dp["value"])
            fallback = isinstance(dp, dict) and bool(dp.get("fallback"))
            fsrc = "plt"
        else:  # missing or unknown function: story_lint reports SL09, the compiler falls back to position/keywords
            func, _, fsrc = classify_function(text, idx, len(beats))
        story: dict[str, Any] = {}
        if b.value:
            story["value"] = {"axis": b.value.axis, "from": b.value.start, "to": b.value.end}
        for key in PLT_STORY_KEYS:
            if b.fields.get(key):
                story[key] = b.fields[key]
        head = scenes.get(b.scene or "")
        if head and (head.goal or head.obstacle):
            story["scene_head"] = {k: v for k, v in (("goal", head.goal), ("obstacle", head.obstacle)) if v}
        refs = [d for d, _ in lines if d in intents]
        if refs:
            story["intent_refs"] = refs
        out.append({
            "id": b.id, "plt_id": b.id, "plt_ref": f"PLT@{plt_version}.{b.id}",
            "function": func, "function_source": fsrc,
            "function_registry": "fallback" if fallback else "", "plt_function": b.function or "",
            "summary": summary or (b.function or func), "dialogue": spoken[:400], "has_dialogue": bool(lines),
            "text": text, "duration_s": (b.t[1] - b.t[0]) if b.t else None, "t_start": b.t[0] if b.t else None,
            "emotion_hint": emotion, "story": story or None,
        })
    return out


def load_visual_progression(project: Path | None) -> dict[str, Any] | None:
    """The DNT `## visual_progression` block when it is readable and declares `visual_contract: 1`; otherwise None."""
    if project is None:
        return None
    import visual_progression_check as vp  # noqa: PLC0415

    data, err = vp.load_progression(project)
    return data if data and not err and data.get("visual_contract") == 1 else None


def emotion_from_plt(hint: str) -> dict[str, Any] | None:
    """A PLT `emotion: EMO-nn` is authoritative; audience labels and unknown ids return None (text matching decides)."""
    if dm is None or not EMO_ID.match(hint or ""):
        return None
    try:
        res = dm.match_emotion(hint)
    except Exception:
        return None
    if not res.get("ok"):
        return None
    row = res["emotion"]
    return {
        "emotion_id": hint,
        "sg_rule": row.get("sg_rule") or "SG-00",
        "emotion_source": "plt",
        "emotion_confidence": "P",
        "emotion_evidence": [f"DES-58:{hint}", f"plt:{hint}"],
        "rules": {f: row.get(f, "") for f in dm.RULE_FIELD_TO_SECTION if row.get(f)},
    }


# ───────────────────────── compiler ─────────────────────────
def beat_template(profile: dict[str, Any], function: str) -> tuple[dict[str, Any] | None, str, bool]:
    beats = [b for b in profile.get("beats", []) if isinstance(b, dict)]
    by_func = {b.get("function"): b for b in beats}
    if function in by_func:
        return by_func[function], "profile", False
    for cand in FALLBACK_CHAIN:
        if cand in by_func:
            return by_func[cand], "fallback", True
    for cand in [b for b in beats]:
        if cand.get("function") in ("escalation", "hook") or True:
            return cand, "fallback", True
    return None, "fallback", True


def field_from_template(profile: dict[str, Any], function: str, field: str, template: dict[str, Any]) -> tuple[Any, str, bool]:
    if template.get(field) not in (None, ""):
        return template[field], "profile" if template.get("_matched") else "fallback", False
    beats = {b.get("function"): b for b in profile.get("beats", []) if isinstance(b, dict)}
    for cand in FALLBACK_CHAIN + [function]:
        b = beats.get(cand)
        if b and b.get(field) not in (None, ""):
            return b[field], "fallback", True
    defaults = {
        "light": "motivated single source",
        "color": "single scene color temperature",
        "sound": "room tone",
        "performance": "held gaze",
        "transition": "hard_cut",
        "prompt_hint": "single motivated shot",
    }
    return defaults.get(field, ""), "fallback", True


def emotion_for(text: str, function: str) -> dict[str, Any]:
    if dm is not None:
        try:
            res = dm.suggest_emotions(text, top=1)
            matches = res.get("matches") or []
            if matches:
                m = matches[0]
                eid = m.get("emotion_id") or ""
                if eid:
                    num = re.sub(r"\D", "", eid) or "00"
                    conf = "P" if m.get("confidence") in ("high", "medium") else "I"
                    rules = m.get("rules") or {}
                    return {
                        "emotion_id": eid,
                        "sg_rule": m.get("sg_rule") or "SG-00",
                        "emotion_source": f"matrix:DSE-EMO-{num}",
                        "emotion_confidence": conf,
                        "emotion_evidence": [f"DES-58:{eid}", f"matrix:{m.get('sg_rule')}"],
                        "rules": rules,
                    }
        except Exception:
            pass
    if function == "hook":
        eid, sg = "EMO-03", "SG-07"
    else:
        eid, sg = "EMO-00", "SG-00"
    return {
        "emotion_id": eid,
        "sg_rule": sg,
        "emotion_source": "fallback",
        "emotion_confidence": "I",
        "emotion_evidence": ["fallback:function-mapping"],
        "rules": {},
    }


def allocate_counts(n: int, weights: list[float]) -> list[int]:
    if not weights:
        return [n]
    if n < len(weights):
        weights = weights[:]
    units = n
    sw = sum(weights)
    quotas = [units * w / sw for w in weights]
    floors = [max(1, int(math.floor(q + 1e-12))) for q in quotas]
    # ensure at least 1 each
    diff = n - sum(floors)
    remainders = [quotas[i] - math.floor(quotas[i]) for i in range(len(quotas))]
    order = sorted(range(len(quotas)), key=lambda i: (-remainders[i], i))
    if diff > 0:
        for i in order:
            if diff <= 0:
                break
            floors[i] += 1
            diff -= 1
    elif diff < 0:
        for i in reversed(order):
            while diff < 0 and floors[i] > 1:
                floors[i] -= 1
                diff += 1
    return floors


def choose_sizes(slot_count: int, has_dialogue: list[bool], templates: list[dict[str, Any]],
                 functions: list[str], profile: dict[str, Any]) -> list[tuple[str, str]]:
    bands = profile.get("bands") or {}
    cu_band = (bands.get("cu_share") or {}).get("band") or [0.35, 0.5639]
    target_cu = (bands.get("cu_share") or {}).get("target", 0.45)
    lo_cu = max(0.35, float(cu_band[0]))
    hi_cu = min(0.5639, float(cu_band[1]))
    target_cu = min(max(float(target_cu), lo_cu + 0.005), hi_cu - 0.005)
    close_count = max(sum(1 for d in has_dialogue if d), int(round(slot_count * target_cu)))
    close_count = min(slot_count, max(close_count, int(math.ceil(lo_cu * slot_count))))
    if close_count / slot_count > hi_cu and sum(1 for d in has_dialogue if d) / slot_count <= hi_cu:
        close_count = int(math.floor(hi_cu * slot_count))
    close = [False] * slot_count
    for i, d in enumerate(has_dialogue):
        if d:
            close[i] = True
    need = close_count - sum(close)
    if need > 0:
        candidates = [i for i in range(slot_count) if not close[i]]
        for k in range(need):
            if not candidates:
                break
            idx = candidates[round((k + 0.5) * len(candidates) / need) % len(candidates)]
            # simpler deterministic spread
            idx = candidates[min(len(candidates) - 1, (k * len(candidates)) // max(1, need))]
            close[idx] = True
    # wide count <= 30%, target ~20%
    wide_count = min(int(math.floor(0.30 * slot_count)), max(0, int(round(slot_count * 0.20))))
    nonclose = [i for i in range(slot_count) if not close[i]]
    wide = set()
    if nonclose and wide_count:
        for k in range(min(wide_count, len(nonclose))):
            idx = nonclose[(k * len(nonclose)) // min(wide_count, len(nonclose))]
            while idx in wide and idx + 1 < slot_count:
                idx += 1
            wide.add(idx)
    out: list[tuple[str, str]] = []
    for i in range(slot_count):
        templ = templates[i].get("shot_size", "CU")
        if close[i]:
            if has_dialogue[i]:
                size = templ if templ in CLOSE_SIZES else "CU"
            else:
                size = templ if templ in CLOSE_SIZES else "CU"
        elif i in wide:
            size = "WS"
        elif functions[i] == "contact" or templ == "INSERT":
            size = "INSERT"
        else:
            size = "MS"
        src = "profile" if size == templ else "rule:DES-31"
        out.append((size, src))
    return out


def build_dept_packets(beats: list[dict[str, Any]], profile: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    ids = [b["beat_id"] for b in beats]
    packets: dict[str, list[dict[str, Any]]] = {d: [] for d in DEPARTMENTS}
    def add(dept: str, rule: str, ref: str, beat_ids: list[str]) -> None:
        packets[dept].append({"rule": rule, "ref": ref, "beats": beat_ids})

    add("production-director", "Compile and lock directing plan before P1/P3 gates", "DES-66", ids)
    add("story-writer", "Beat functions, summaries, and dialogue coverage", "profile.structure", ids)
    add("cinematographer", "Shot size and camera selection within DES-31 rhythm", "profile.beats + DES-31", ids)
    add("lighting-director", "Motivated single source and scene color temperature per beat", "profile.color_light_notes", ids)
    add("performance-director", "Emotion/sg_rule and performance direction per beat", "DES-58 + profile.beats", ids)
    add("film-editor", "Cut rhythm, transitions, and J/L cut budget", "DES-31 + rhythm_plan", ids)
    add("sound-designer", "Sound cue, silence policy, and onset density", "profile.sound_cues + matrix:sound", ids)
    add("storyboard-artist", "Beat-to-panel shot list and camera coverage", "profile.beats", ids)
    add("video-prompt-engineer", "Atomic visual prompt hints per beat", "profile.beats.prompt_hint", ids)
    add("costume-designer", "Character identifying contrast pair and continuity", "profile.color_light_notes", ids)
    add("production-designer", "Location color separation and props continuity", "profile.color_light_notes", ids)
    add("assistant-director", "Beat call sheet with t_start/t_end durations", "rhythm_plan + beats", ids)
    add("production-qa", "Verify DC-01..DC-09 and Q&A questions", "DES-66/DES-67", ids)
    # ensure required packets are non-empty with a concrete item even for sparse profiles
    for dept in REQUIRED_DEPTS:
        if not packets[dept]:
            add(dept, "Apply profile defaults per beat", f"profile:{profile.get('profile_id')}", ids)
    return packets


def rhythm_from_beats(beats: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(beats)
    if n == 0:
        return {
            "asl_s": 0.0, "frac_lt_2_5s": 0.0, "cuts_target": 0, "frac_gt_5s": 0.0,
            "cv": 0.0, "cu_share": 0.0, "ws_share": 0.0, "static_streak_max": 0,
            "dr10_ok": True, "jl_cut_share": 0.0, "band_source": "profile.rhythm + DES-31",
            "override_reason": None,
        }
    ds = [float(b.get("duration_s") or 0.0) for b in beats]
    mean = sum(ds) / n
    cv = (statistics.pstdev(ds) / mean) if mean else 0.0
    sizes = [b.get("shot_size") for b in beats]
    cams = [b.get("camera") for b in beats]
    trans = [b.get("transition") for b in beats]
    streak = cur = 0
    for cam in cams:
        if cam in STATIC_CAMERAS:
            cur += 1
            streak = max(streak, cur)
        else:
            cur = 0
    dr10 = all(b.get("shot_size") in CLOSE_SIZES for b in beats if b.get("has_dialogue"))
    return {
        "asl_s": round4(mean),
        "frac_lt_2_5s": round4(sum(1 for d in ds if d < 2.5) / n),
        "cuts_target": n,
        "frac_gt_5s": round4(sum(1 for d in ds if d > 5.0) / n),
        "cv": round4(cv),
        "cu_share": round4(sum(1 for s in sizes if s in CLOSE_SIZES) / n),
        "ws_share": round4(sum(1 for s in sizes if s in WIDE_SIZES) / n),
        "static_streak_max": streak,
        "dr10_ok": bool(dr10),
        "jl_cut_share": round4(sum(1 for t in trans if t in JL_TRANSITIONS) / n),
        "band_source": "profile.rhythm + DES-31",
        "override_reason": None,
    }


def compile_plan(macro_beats: list[dict[str, Any]], profile: dict[str, Any], psha: str,
                 gpr: dict[str, Any], fmt: str, aspect: str, duration: float,
                 warnings: list[str], open_questions: list[str],
                 visual_progression: dict[str, Any] | None = None) -> dict[str, Any]:
    bands = profile.get("bands") or {}
    asl_spec = bands.get("asl_s") or {}
    asl_band = asl_spec.get("band") or [2.5175, 3.2]
    asl_target = float(asl_spec.get("target", 2.88))
    asl_target = min(max(asl_target, float(asl_band[0])), min(float(asl_band[1]), 3.2))
    n = max(len(macro_beats), int(round(duration / asl_target)))
    # Keep mean ASL within profile band & DES-31 upper bound
    min_n = int(math.ceil(duration / min(float(asl_band[1]), 3.2)))
    max_n = max(min_n, int(math.floor(duration / float(asl_band[0])))) if float(asl_band[0]) > 0 else n
    n = min(max(n, min_n), max_n)
    n = max(n, 3)

    # Macro weights: explicit duration if present, else profile beat default (or 3s)
    weights = []
    for i, mb in enumerate(macro_beats):
        if mb.get("duration_s"):
            w = float(mb["duration_s"])
        else:
            templ, _, _ = beat_template(profile, mb["function"])
            w = float(templ.get("duration_s", 3.0)) if templ else 3.0
            if i == 0:
                w = max(w, 3.0)
        weights.append(max(0.1, w))
    counts = allocate_counts(n, weights)

    # expand shots
    shot_funcs: list[str] = []
    shot_macros: list[dict[str, Any]] = []
    for mb, cnt in zip(macro_beats, counts):
        for _ in range(cnt):
            shot_funcs.append(mb["function"])
            shot_macros.append(mb)
    n = len(shot_funcs)

    # durations: short/long pattern satisfying profile bands & DES-31
    frac_spec = bands.get("frac_lt_2_5s") or {}
    frac_target = float(frac_spec.get("target", 0.55))
    frac_target = min(max(frac_target, 0.4938), 0.6723)
    k_short = int(round(n * min(max(frac_target, 0.5), 0.56)))
    # ensure fraction stays in band and >= DES-31 floor
    while k_short / n < max(0.35, 0.4938) and k_short < n:
        k_short += 1
    while k_short / n > 0.6723 and k_short > 0:
        k_short -= 1
    short_pat = [0.5, 0.7, 0.9, 1.1]
    long_pat = [1.8, 1.9, 2.0, 2.1]
    weights_d: list[float] = []
    si = li = 0
    for i in range(n):
        is_short = ((i + 1) * k_short // n) > (i * k_short // n)
        if is_short:
            weights_d.append(short_pat[si % 4]); si += 1
        else:
            weights_d.append(long_pat[li % 4]); li += 1
    durations = hamilton(weights_d, duration)

    # templates per shot
    templates: list[dict[str, Any]] = []
    template_match: list[bool] = []
    for fn in shot_funcs:
        t, src, used_fb = beat_template(profile, fn)
        t = dict(t or {})
        t["_matched"] = (src == "profile")
        t["_fallback_used"] = used_fb
        templates.append(t)
    has_dialogue = [bool(m.get("has_dialogue")) for m in shot_macros]
    sizes = choose_sizes(n, has_dialogue, templates, shot_funcs, profile)

    # assignment of close/wide already satisfies profile cu_share; cameras avoid 3 static
    static_prev: list[bool] = []
    jl_target = max(int(math.ceil(0.27 * n)), int(math.ceil(0.25 * n)))
    jl_indices = set()
    if n > 1:
        for k in range(min(jl_target, n - 1)):
            jl_indices.add((k * (n - 1)) // min(jl_target, n - 1))
    # macro emotion cache
    emo_cache: dict[str, dict[str, Any]] = {}
    color_note = ""
    for note in profile.get("color_light_notes", []):
        if isinstance(note, dict) and note.get("text"):
            color_note = str(note["text"])
            break
    sound_cue = ""
    for cue in profile.get("sound_cues", []):
        if isinstance(cue, dict) and cue.get("text"):
            sound_cue = str(cue["text"])
            break

    beats_out: list[dict[str, Any]] = []
    t_cursor = 0.0
    for i in range(n):
        mb = shot_macros[i]
        fn = shot_funcs[i]
        templ = templates[i]
        size, size_src = sizes[i]
        # camera
        cam, cam_src, _ = field_from_template(profile, fn, "camera", templ)
        if cam in STATIC_CAMERAS and len(static_prev) >= 2 and static_prev[-1] and static_prev[-2]:
            cam = "slow_push_in"
            cam_src = "rule:DES-31"
        if size in WIDE_SIZES and cam in STATIC_CAMERAS:
            cam = "slow_push_in"
            cam_src = "rule:DES-31"
        static_prev.append(cam in STATIC_CAMERAS)
        # transition
        trans_t, trans_src, _ = field_from_template(profile, fn, "transition", templ)
        if i in jl_indices:
            trans = "j_cut" if (i % 2 == 0) else "l_cut"
            trans_src = "rule:DES-31"
        else:
            trans = trans_t
        # emotion
        cache_key = mb.get("id", fn)
        if cache_key not in emo_cache:
            emo_cache[cache_key] = (emotion_from_plt(mb.get("emotion_hint", ""))
                                    or emotion_for(f"{fn} {mb.get('summary','')} {mb.get('dialogue','')}", fn))
        emo = emo_cache[cache_key]
        light, light_src, _ = field_from_template(profile, fn, "light", templ)
        if not light:
            light = color_note or "motivated single source"
        sound, sound_src, _ = field_from_template(profile, fn, "sound", templ)
        if not sound:
            sound = sound_cue or "room tone"
        perf, perf_src, _ = field_from_template(profile, fn, "performance", templ)
        hint, hint_src, _ = field_from_template(profile, fn, "prompt_hint", templ)
        rules = emo.get("rules") or {}
        light_rule = rules.get("light_color_rule", "")
        sound_rule = rules.get("sound_rule", "")
        color = templ.get("color") or (color_note if color_note else "single scene color temperature")
        if light_rule:
            color = f"{color} [{light_rule}]"
        evidence = list(templ.get("evidence") or [])
        if not evidence:
            evidence = list((profile.get("evidence_refs") or [])[:2]) or [f"profile:{profile.get('profile_id')}"]
        for ev in emo.get("emotion_evidence", []):
            if ev and ev not in evidence:
                evidence.append(ev)
        if light_rule and light_rule not in evidence:
            evidence.append(light_rule)
        if sound_rule and sound_rule not in evidence:
            evidence.append(sound_rule)
        dur = round2(durations[i])
        t_start = round2(t_cursor)
        t_end = round2(t_cursor + dur)
        t_cursor += dur
        primary_src = "fallback" if (
            templ.get("_fallback_used") or emo["emotion_source"] == "fallback"
        ) else "profile"
        beat_confidence = templ.get("confidence", "P") if templ.get("confidence") in ("O", "P", "I") else "P"
        if templ.get("_fallback_used") or emo["emotion_source"] == "fallback":
            beat_confidence = "I"
        field_sources = {
            "shot_size": size_src,
            "camera": cam_src,
            "duration_s": "rule:DES-31",
            "transition": trans_src,
            "emotion_id": emo["emotion_source"],
            "light": light_src,
            "sound": sound_src,
            "performance": perf_src,
            "prompt_hint": hint_src,
        }
        beat = {
            "beat_id": f"B{i + 1:02d}",
            "beat_ref": mb.get("plt_ref") or f"PLT@v1.B{i + 1:02d}",
            "macro_beat_id": mb.get("id", ""),
            "t_start": t_start,
            "t_end": t_end,
            "duration_s": dur,
            "function": fn,
            "summary": mb.get("summary", fn),
            "has_dialogue": bool(has_dialogue[i]),
            "emotion_id": emo["emotion_id"],
            "sg_rule": emo["sg_rule"],
            "shot_size": size,
            "camera": cam,
            "light": light,
            "color": color,
            "sound": sound,
            "performance": perf,
            "transition": trans,
            "prompt_hint": hint,
            "override_reason": None,
            "evidence": evidence,
            "source": primary_src,
            "confidence": beat_confidence,
            "field_sources": field_sources,
            "classification": {
                "function": fn,
                "source": mb.get("function_source", "input"),
                "confidence": 0.75 if templ.get("_matched") else 0.6,
            },
        }
        if mb.get("story"):
            beat["story"] = json.loads(json.dumps(mb["story"]))
        if mb.get("plt_function") and mb["plt_function"] != fn:
            beat["classification"]["plt_function"] = mb["plt_function"]
        if mb.get("function_registry") == "fallback":
            beat["field_sources"]["function"] = "registry_fallback"
        if light_rule:
            beat["light_color_rule"] = light_rule
        if sound_rule:
            beat["sound_rule"] = sound_rule
        beats_out.append(beat)

    if visual_progression:   # DES-73 §3.1: the DNT map's per-beat targets travel with the beat (hints; departments decide)
        targets = {str(k["beat"]): k["targets"] for k in visual_progression.get("key_beats") or []
                   if isinstance(k, dict) and k.get("beat") and isinstance(k.get("targets"), dict) and k["targets"]}
        for b in beats_out:
            if b.get("macro_beat_id") in targets:
                b["visual_targets"] = dict(targets[b["macro_beat_id"]])
    rhythm = rhythm_from_beats(beats_out)
    # never rules
    never_rules = []
    for idx, rule in enumerate(profile.get("do_not", []) or [], 1):
        if not isinstance(rule, dict):
            continue
        never_rules.append({
            "id": f"DN-{idx:02d}",
            "text": rule.get("text", ""),
            "strength": "never",
            "confidence": rule.get("confidence", "P"),
            "evidence": list(rule.get("evidence") or []),
            "forbids": list(rule.get("forbids") or []),
        })
    ready = not open_questions
    plan = {
        "schema": PLAN_SCHEMA,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "profile_id": profile.get("profile_id"),
        "profile_sha256": psha,
        "gpr": gpr,
        "format": {"id": fmt, "aspect": aspect, "duration_s": duration},
        "ready": ready,
        "never_rules": never_rules,
        "rhythm_plan": rhythm,
        "beats": beats_out,
        "dept_packets": build_dept_packets(beats_out, profile),
        "conflicts": [],
        "open_questions": list(open_questions),
        "warnings": list(warnings),
    }
    if visual_progression:
        plan["visual_progression"] = json.loads(json.dumps(visual_progression))
    plt_ref = next((str(mb["plt_ref"]).split(".")[0] for mb in macro_beats if mb.get("plt_ref")), None)
    if plt_ref:
        plan["plt_ref"] = plt_ref   # e.g. "PLT@v3": which PLT version the beats were compiled from
    plan["plan_sha256"] = canonical_plan_hash(plan)
    return plan


# ───────────────────────── check ─────────────────────────
def add_code(codes: list[dict[str, Any]], code: str, severity: str, message: str, beat_id: str | None = None) -> None:
    item: dict[str, Any] = {"code": code, "severity": severity, "message": message}
    if beat_id is not None:
        item["beat_id"] = beat_id
    codes.append(item)


def check_plan(plan: dict[str, Any], profiles_dir: Path | None = None,
               script_text: str | None = None, plt_text: str | None = None) -> dict[str, Any]:
    codes: list[dict[str, Any]] = []
    if not isinstance(plan, dict):
        add_code(codes, "DC-01", "error", "plan must be a JSON object")
        return {"ok": False, "codes": codes, "plan_sha256": None}
    plan_hash = canonical_plan_hash(plan)

    # DC-01 profile
    pid = plan.get("profile_id")
    profile = None
    if not pid:
        add_code(codes, "DC-01", "error", "profile_id missing")
    else:
        profile, psha, err = load_profile(str(pid), profiles_dir)
        if err:
            add_code(codes, "DC-01", "error", err)
        elif plan.get("profile_sha256") and plan.get("profile_sha256") != psha:
            add_code(codes, "DC-01", "error", f"profile_sha256 mismatch for {pid}")

    # DC-02 beats
    beats = plan.get("beats")
    if not isinstance(beats, list) or len(beats) < 3:
        add_code(codes, "DC-02", "error", "script produced fewer than 3 beats; provide at least 5 beats")
        beats = beats if isinstance(beats, list) else []
    if script_text is not None:
        parsed = parse_markdown_beats(script_text)
        if len(parsed) < 3:
            add_code(codes, "DC-02", "error", f"script parses to {len(parsed)} beats (<3)")

    # DC-03 required fields per beat
    for idx, b in enumerate(beats, 1):
        if not isinstance(b, dict):
            add_code(codes, "DC-03", "error", "beat entry is not an object", f"B{idx:02d}")
            continue
        bid = str(b.get("beat_id") or f"B{idx:02d}")
        missing = []
        for field in REQUIRED_BEAT_FIELDS:
            val = b.get(field)
            if field == "duration_s":
                dur_ok = (
                    isinstance(val, (int, float))
                    and not isinstance(val, bool)
                    and math.isfinite(float(val))
                    and float(val) > 0
                )
                if not dur_ok:
                    missing.append(field)
            elif val is None or val == "":
                missing.append(field)
        if missing:
            add_code(codes, "DC-03", "error", f"missing required beat field(s): {', '.join(missing)}", bid)

    # DC-04 duration sum
    fmt_obj = plan.get("format") if isinstance(plan.get("format"), dict) else {}
    fmt_dur = fmt_obj.get("duration_s")

    def _valid_dur(v: Any) -> bool:
        return (
            isinstance(v, (int, float))
            and not isinstance(v, bool)
            and math.isfinite(float(v))
            and float(v) > 0
        )

    ds = [float(b.get("duration_s")) for b in beats if isinstance(b, dict) and _valid_dur(b.get("duration_s"))]
    if _valid_dur(fmt_dur) and beats:
        if len(ds) != len(beats):
            add_code(codes, "DC-04", "error", "some beats have no numeric duration_s")
        else:
            total = sum(ds)
            if abs(total - float(fmt_dur)) / float(fmt_dur) > 0.05:
                add_code(codes, "DC-04", "error", f"sum(duration_s)={total:.2f} differs from format.duration_s={fmt_dur:.2f} by >5%")
    else:
        add_code(codes, "DC-04", "error", "format.duration_s missing or not a positive finite number")

    # DC-05 rhythm plan bands / DES-31
    rhythm = plan.get("rhythm_plan")
    if not isinstance(rhythm, dict):
        add_code(codes, "DC-05", "error", "rhythm_plan missing")
    else:
        recomputed = rhythm_from_beats([b for b in beats if isinstance(b, dict)])
        # Global rhythm_plan checks require rhythm_plan.override_reason; beat-level
        # override_reason applies only to beat-level deviations.
        override = bool(str(rhythm.get("override_reason") or "").strip())
        valid_rhythm = True
        for key in ("asl_s", "frac_lt_2_5s", "frac_gt_5s", "cv", "cu_share", "ws_share", "jl_cut_share"):
            rv = rhythm.get(key)
            if (
                not isinstance(rv, (int, float))
                or isinstance(rv, bool)
                or not math.isfinite(float(rv))
            ):
                add_code(codes, "DC-05", "error", f"rhythm_plan.{key} missing or not a finite number")
                valid_rhythm = False
            elif abs(float(rv) - float(recomputed.get(key))) > 0.001:
                add_code(codes, "DC-05", "error", f"rhythm_plan.{key}={rv} does not match beats-derived {recomputed.get(key)}")
        for key in ("cuts_target", "static_streak_max"):
            rv = rhythm.get(key)
            if isinstance(rv, bool) or not isinstance(rv, int):
                add_code(codes, "DC-05", "error", f"rhythm_plan.{key} missing or not an integer")
                valid_rhythm = False
            elif rv != recomputed.get(key):
                add_code(codes, "DC-05", "error", f"rhythm_plan.{key}={rv} does not match beats-derived {recomputed.get(key)}")
        dr10 = rhythm.get("dr10_ok")
        if not isinstance(dr10, bool):
            add_code(codes, "DC-05", "error", "rhythm_plan.dr10_ok missing or not a boolean")
            valid_rhythm = False
        elif dr10 != recomputed.get("dr10_ok"):
            add_code(codes, "DC-05", "error", f"rhythm_plan.dr10_ok={dr10} does not match beats-derived {recomputed.get('dr10_ok')}")
        if not override and valid_rhythm:
            violations = []
            # profile bands with same names only
            bands = (profile or {}).get("bands") or {}
            for key in ("asl_s", "frac_lt_2_5s", "cu_share"):
                band = (bands.get(key) or {}).get("band")
                val = rhythm.get(key)
                if band and isinstance(val, (int, float)):
                    lo, hi = float(band[0]), float(band[1])
                    if val < lo - 1e-9 or val > hi + 1e-9:
                        violations.append(f"{key}={val} outside profile band [{lo}, {hi}]")
            # DES-31 constraints
            checks = [
                ("asl_s", lambda v: v <= 3.2, "<=3.2"),
                ("frac_lt_2_5s", lambda v: v >= 0.35, ">=0.35"),
                ("cu_share", lambda v: v >= 0.35, ">=0.35"),
                ("frac_gt_5s", lambda v: v <= 0.15, "<=0.15"),
                ("cv", lambda v: v >= 0.35, ">=0.35"),
                ("ws_share", lambda v: v <= 0.30, "<=0.30"),
                ("static_streak_max", lambda v: v <= 2, "<=2"),
                ("jl_cut_share", lambda v: v >= 0.25, ">=0.25"),
            ]
            for key, pred, desc in checks:
                val = rhythm.get(key)
                if isinstance(val, (int, float)) and not pred(float(val)):
                    violations.append(f"{key}={val} violates DES-31 {desc}")
            if rhythm.get("dr10_ok") is not True:
                violations.append("dr10_ok must be true")
            if rhythm.get("cuts_target") != len(beats):
                violations.append(f"cuts_target={rhythm.get('cuts_target')} != len(beats)={len(beats)}")
            for msg in violations:
                add_code(codes, "DC-05", "error", msg)

    # DC-06 dept packets
    packets = plan.get("dept_packets")
    if not isinstance(packets, dict):
        add_code(codes, "DC-06", "error", "dept_packets missing")
    else:
        missing_keys = [d for d in DEPARTMENTS if d not in packets]
        if missing_keys:
            add_code(codes, "DC-06", "error", f"dept_packets missing department keys: {', '.join(missing_keys)}")
        for dept in REQUIRED_DEPTS:
            items = packets.get(dept)
            if not isinstance(items, list) or len(items) == 0:
                add_code(codes, "DC-06", "error", f"dept_packets.{dept} is empty or missing")

    # DC-07 evidence for O/P confidence
    for idx, b in enumerate(beats, 1):
        if not isinstance(b, dict):
            continue
        if b.get("confidence") in ("O", "P") and not (isinstance(b.get("evidence"), list) and b.get("evidence")):
            add_code(codes, "DC-07", "warning", "confidence O/P without evidence", str(b.get("beat_id") or f"B{idx:02d}"))
    for nr in plan.get("never_rules", []) or []:
        if isinstance(nr, dict) and nr.get("confidence") in ("O", "P") and not (isinstance(nr.get("evidence"), list) and nr.get("evidence")):
            add_code(codes, "DC-07", "warning", f"never rule {nr.get('id','')} confidence O/P without evidence")

    # DC-08 never rules conflict
    for nr in plan.get("never_rules", []) or []:
        if not isinstance(nr, dict) or nr.get("strength", "never") != "never":
            continue
        for forb in nr.get("forbids") or []:
            if not isinstance(forb, dict):
                continue
            field = forb.get("field")
            values = forb.get("values") or []
            if not field or not isinstance(values, list):
                continue
            for b in beats:
                if not isinstance(b, dict):
                    continue
                if b.get(field) in values:
                    add_code(codes, "DC-08", "error",
                             f"never rule {nr.get('id','')} forbids {field}={b.get(field)}",
                             str(b.get("beat_id") or ""))

    # DC-11 (warning): every beat_ref must name a beat of the PLT it was compiled from (DES-70 §3.5)
    if plt_text is not None:
        plt_ids = {b.id for b in story_doc.parse_plt(plt_text)[0]}
        for idx, b in enumerate(beats, 1):
            if not isinstance(b, dict):
                continue
            m = re.match(r"^PLT@(v\d+|unpinned)\.(B\d{2})$", str(b.get("beat_ref") or ""))
            if not m or m.group(2) not in plt_ids:
                add_code(codes, "DC-11", "warning", f"beat_ref {b.get('beat_ref')!r} does not resolve to a beat of the given PLT",
                         str(b.get("beat_id") or f"B{idx:02d}"))

    # DC-09 ready false without questions
    if plan.get("ready") is False and not (plan.get("open_questions") or []):
        add_code(codes, "DC-09", "error", "ready=false but open_questions is empty")

    codes.sort(key=lambda c: (c["code"], c.get("beat_id", ""), c["message"]))
    ok = not any(c.get("severity") == "error" for c in codes)
    return {"ok": ok, "codes": codes, "plan_sha256": plan_hash}


# ───────────────────────── CLI ─────────────────────────
def resolve_profile_and_gpr(args: argparse.Namespace, profiles_dir: Path | None) -> tuple[dict[str, Any] | None, str | None, dict[str, Any], list[str], list[str], list[dict[str, Any]]]:
    errors: list[str] = []
    open_q: list[str] = []
    warnings: list[str] = []
    profiles = list_profiles(profiles_dir)
    fmt = args.format
    aspect = args.aspect
    profile = None
    psha = None
    gpr: dict[str, Any] = {}
    request = args.request
    genre = args.genre
    if args.profile:
        profile, psha, err = load_profile(args.profile, profiles_dir)
        if err:
            errors.append(err)
        if request or args.gpr:
            gpr = build_gpr(request or " ", fmt, aspect, args.gpr)
        else:
            gpr = profile_gpr(profile or {}, fmt, aspect)
    elif request:
        gpr = build_gpr(request, fmt, aspect, args.gpr)
        cands = candidate_profiles(gpr, profiles)
        if not cands:
            errors.append("no profile matches request facets")
        else:
            if _tied_top_candidates(cands):
                open_q.append("multiple profile candidates: " + ", ".join(c[1].get("profile_id", "") for c in cands) + "; confirm with --profile")
            profile, psha, err = load_profile(str(cands[0][1].get("profile_id")), profiles_dir)
            if err:
                errors.append(err)
    elif genre:
        profiles_by_id = {pid: (pid, prof, sha, path) for pid, prof, sha, path in profiles}
        if genre in profiles_by_id:
            _, prof, sha, _ = profiles_by_id[genre]
            profile, psha = prof, sha
            gpr = profile_gpr(profile, fmt, aspect)
        else:
            gpr = build_gpr(genre, fmt, aspect, args.gpr)
            cands = candidate_profiles(gpr, profiles)
            if not cands:
                errors.append("no profile matches genre facets")
            else:
                if _tied_top_candidates(cands):
                    open_q.append("multiple profile candidates: " + ", ".join(c[1].get("profile_id", "") for c in cands) + "; confirm with --profile")
                profile, psha, err = load_profile(str(cands[0][1].get("profile_id")), profiles_dir)
                if err:
                    errors.append(err)
    else:
        errors.append("profile_missing: provide --profile, --request, or --genre")
    if profile is not None:
        # ensure format/aspect defaults
        if not fmt:
            fm = profile.get("match", {}).get("format") or []
            fmt = fm[0] if fm else (gpr_axis_values(gpr, "format") or ["micro_drama"])[0]
        if not aspect:
            am = profile.get("match", {}).get("aspect") or []
            aspect = am[0] if am else (gpr_axis_values(gpr, "aspect") or ["r9_16"])[0]
    else:
        fmt = fmt or (gpr_axis_values(gpr, "format") or ["micro_drama"])[0]
        aspect = aspect or (gpr_axis_values(gpr, "aspect") or ["r9_16"])[0]
    # store resolved for caller
    args._resolved_format = fmt
    args._resolved_aspect = aspect
    return profile, psha, gpr, warnings, open_q, [{"message": e} for e in errors]


def cmd_profiles(args: argparse.Namespace) -> int:
    profiles = list_profiles(getattr(args, "profiles_dir", None))
    out_profiles = []
    axes: list[str] = []
    for pid, prof, sha, _ in profiles:
        for ax in prof.get("match", {}).keys():
            if ax not in axes:
                axes.append(ax)
        out_profiles.append({
            "profile_id": prof.get("profile_id", pid),
            "title": prof.get("title", ""),
            "status": prof.get("status", "seed"),
            "match": prof.get("match", {}),
            "profile_sha256": sha,
        })
    result = {"schema": "genre-directing-profiles-v1", "profiles": out_profiles, "match_axes": axes}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def cmd_plan(args: argparse.Namespace) -> int:
    def hard_fail(code: str, message: str, open_questions: list[str] | None = None) -> int:
        payload = {
            "ok": False,
            "codes": [{"code": code, "severity": "error", "message": message}],
            "open_questions": open_questions or [],
        }
        print(json.dumps(payload, ensure_ascii=False))
        return 2

    profiles_dir = getattr(args, "profiles_dir", None)
    profile, psha, gpr, warnings, open_q, errs = resolve_profile_and_gpr(args, profiles_dir)
    if errs or profile is None:
        msg = "; ".join(str(e.get("message")) for e in errs) or "profile_missing"
        return hard_fail("DC-01", msg, open_q)

    plt_path: Path | None = None
    plt_project: Path | None = Path(args.project) if getattr(args, "project", None) else None
    if getattr(args, "plt", None):
        plt_path = Path(args.plt)
    elif plt_project is not None:
        plt_path = story_doc.find_story_file(plt_project, "PLT*.md")
    if plt_path is not None:
        try:
            plt_text = plt_path.read_text(encoding="utf-8")
        except OSError as exc:
            return hard_fail("DC-02", f"cannot read PLT: {exc}")
        scr_file = (story_doc.find_story_file(plt_project, "SCR*.md") if plt_project is not None
                    else next(iter(sorted(plt_path.parent.glob("SCR*.md"))), None))
        scr_text = scr_file.read_text(encoding="utf-8", errors="replace") if scr_file else None
        macro_beats = parse_plt_beats(plt_text, scr_text, resolve_plt_version(plt_project, plt_path))
    elif args.script:
        try:
            script_text = Path(args.script).read_text(encoding="utf-8")
            macro_beats = parse_markdown_beats(script_text)
        except OSError as exc:
            return hard_fail("DC-02", f"cannot read script: {exc}")
    elif args.beats:
        try:
            macro_beats = parse_beats_json(Path(args.beats))
        except Exception as exc:
            print(json.dumps({"ok": False, "codes": [{"code": "DC-02", "severity": "error", "message": str(exc)}], "open_questions": []}, ensure_ascii=False))
            return 2
    else:
        print(json.dumps({"ok": False, "codes": [{"code": "DC-02", "severity": "error", "message": "provide --script, --beats, --plt or --project"}], "open_questions": []}, ensure_ascii=False))
        return 2
    if len(macro_beats) < 3:
        return hard_fail("DC-02", f"script produced {len(macro_beats)} beats (<3); provide at least 5 beats", ["대본에 최소 5개 비트를 작성해 주세요."])

    fmt = args._resolved_format
    aspect = args._resolved_aspect
    if args.duration is None:
        duration = 90.0
    else:
        duration = float(args.duration)
        if not math.isfinite(duration) or duration <= 0:
            return hard_fail("DC-04", "--duration must be a positive finite number")
    visual_root = plt_project or (plt_path.resolve().parent.parent if plt_path is not None else None)
    plan = compile_plan(macro_beats, profile, psha or "", gpr, fmt, aspect, duration, warnings, open_q,
                        visual_progression=load_visual_progression(visual_root))
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(plan, ensure_ascii=False, indent=2))
    else:
        print(f"plan: profile={plan['profile_id']} beats={len(plan['beats'])} ready={plan['ready']} sha256={plan['plan_sha256'][:12]}")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    try:
        plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
    except Exception as exc:
        result = {"ok": False, "codes": [{"code": "DC-01", "severity": "error", "message": f"cannot parse plan: {exc}"}], "plan_sha256": None}
        print(json.dumps(result, ensure_ascii=False))
        return 2
    script_text = None
    if args.script:
        try:
            script_text = Path(args.script).read_text(encoding="utf-8")
        except OSError as exc:
            result = {"ok": False, "codes": [{"code": "DC-02", "severity": "error", "message": f"cannot read script: {exc}"}], "plan_sha256": None}
            print(json.dumps(result, ensure_ascii=False))
            return 2
    plt_text = None
    if getattr(args, "plt", None):
        try:
            plt_text = Path(args.plt).read_text(encoding="utf-8")
        except OSError as exc:
            result = {"ok": False, "codes": [{"code": "DC-02", "severity": "error", "message": f"cannot read PLT: {exc}"}], "plan_sha256": None}
            print(json.dumps(result, ensure_ascii=False))
            return 2
    result = check_plan(plan, getattr(args, "profiles_dir", None), script_text, plt_text)
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["ok"] else 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_plan = sub.add_parser("plan", help="compile script/beats into directing-plan-v1")
    p_plan.add_argument("--script")
    p_plan.add_argument("--beats")
    p_plan.add_argument("--plt", help="PLT.md with `function:` per beat (DES-70); SCR is read from the same folder")
    p_plan.add_argument("--project", help="project root: auto-finds 01_story/PLT*.md and SCR*.md (then 01_script/)")
    p_plan.add_argument("--genre")
    p_plan.add_argument("--profile")
    p_plan.add_argument("--request")
    p_plan.add_argument("--format")
    p_plan.add_argument("--aspect")
    p_plan.add_argument("--duration", type=float)
    p_plan.add_argument("--gpr")
    p_plan.add_argument("--out")
    p_plan.add_argument("--json", action="store_true")
    p_plan.add_argument("--profiles-dir", type=Path, help=argparse.SUPPRESS)
    p_plan.set_defaults(func=cmd_plan)

    p_check = sub.add_parser("check", help="validate directing plan (DC-01..DC-09, DC-11 with --plt)")
    p_check.add_argument("--plan", required=True)
    p_check.add_argument("--script")
    p_check.add_argument("--plt", help="PLT.md: enables DC-11 (beat_ref must resolve to a PLT beat)")
    p_check.add_argument("--json", action="store_true")
    p_check.add_argument("--profiles-dir", type=Path, help=argparse.SUPPRESS)
    p_check.set_defaults(func=cmd_check)

    p_profiles = sub.add_parser("profiles", help="list genre directing profiles")
    p_profiles.add_argument("--json", action="store_true")
    p_profiles.add_argument("--profiles-dir", type=Path, help=argparse.SUPPRESS)
    p_profiles.set_defaults(func=cmd_profiles)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
