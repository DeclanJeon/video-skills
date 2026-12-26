#!/usr/bin/env python3
"""Deterministic orchestrator stage-bridge dispatcher for video-skills.

Inspects a video project directory read-only, identifies the active pipeline stage
(S0..QAF including P5B_VOICE), emits exact department SKILL.md files and design
contracts to read, verified CLI commands to run, exit gates, and forbidden shortcuts.

Exit codes:
  0  valid bridge manifest emitted
  2  invalid CLI arguments or missing project directory (when --project is required)
  3  --strict and a stage gap, integrity problem or unmet gate was found (DES-36 B2)

Judgement lives in video-preproduction-skills/scripts/cp2/stage_gate.py (lowest unsatisfied
gate). This script only reports (--json), plans (--plan, read-only) or runs the current
stage's gate commands (--advance).
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import date, datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import socket
import subprocess
import sys
import time
from typing import Any
import yaml

ROOT = Path(__file__).resolve().parents[1]
PRE_SCRIPTS = ROOT / "video-preproduction-skills" / "scripts"
if str(PRE_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(PRE_SCRIPTS))

from cp2 import animatic_gate, credit_gate, stage_gate  # noqa: E402  (single source of truth for stage judgement, DES-36)
import score_map  # noqa: E402

STAGES = (
    "S0", "P0", "P1", "QA1", "P2", "DNT", "P3", "P4", "QA2",
    "P5", "QA3", "P5B_VOICE", "ANIM", "QA-A", "P6", "QA4", "GEN", "QA5", "P7", "QAF",
)
EXIT_STRICT = 3

MEDIUM_CONTRACT_ROUTES = {
    "R-MOTION-COMIC": "video-preproduction-skills/docs/design/25-motion-comic-contract.md",
}


def _route_registry_entry(route: str | None) -> dict[str, Any] | None:
    if not route:
        return None
    try:
        data = json.loads((ROOT / "references/route-registry.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data.get("routes", {}).get(route)


def _route_contract_doc(route: str | None) -> str | None:
    """references/route-registry.json is the single canon (W6) for route contracts.

    Registry doc paths are relative to video-preproduction-skills; the bridge emits
    repo-root-relative paths, so the package prefix is added here.
    """
    entry = _route_registry_entry(route)
    if not entry:
        return None
    doc = entry.get("contract_doc")
    return f"video-preproduction-skills/{doc}" if doc else None


def _with_medium_contract(spec: dict[str, Any], route: str | None) -> dict[str, Any]:
    """DES-25~27 are draft contracts: never hide the medium gap from a bridge plan.

    The active route's registry contract doc is mandatory reading at every stage so no
    bridge plan can proceed unaware of it; routes without a contract doc are a known gap
    (see route-registry.json null entries)."""
    doc = MEDIUM_CONTRACT_ROUTES.get(route or "") or _route_contract_doc(route)
    if doc and doc not in spec["mandatory_read_skills"]:
        spec["mandatory_read_skills"] = [*spec["mandatory_read_skills"], doc]
    return spec


DRAMA_KEYWORDS = (
    "drama", "thriller", "romance", "mystery", "horror", "story", "episode",
    "드라마", "로판", "스릴러", "공포", "사연", "단편영화",
)


def _read_json_status(path: Path) -> tuple[dict[str, Any] | None, str]:
    """(data, status): status is ok | missing | corrupt.

    Round 14: a corrupt ledger must not collapse into "absent" — the resume
    action for the two is opposite. Existing callers keep using _read_json.
    """
    if not path.is_file():
        return None, "missing"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None, "corrupt"
    if not isinstance(data, dict):
        return None, "corrupt"
    return data, "ok"


def _read_json(path: Path) -> dict[str, Any] | None:
    return _read_json_status(path)[0]


def _read_gate_strict(project: Path | None) -> bool:
    if project is None:
        return False
    data = _read_json(project / "ledger.json") or {}
    return data.get("gate_strict") is True


def _profile_by_id(profile_id: str) -> Path | None:
    root = ROOT / "genre-kb" / "profiles"
    direct = root / f"{profile_id}.yaml"
    if direct.is_file():
        return direct
    if root.is_dir():
        for cand in sorted(root.glob("*.yaml")):
            try:
                data = yaml.safe_load(cand.read_text(encoding="utf-8"))
            except Exception:
                continue
            if isinstance(data, dict) and str(data.get("profile_id") or cand.stem) == profile_id:
                return cand
    return None


def _profile_from_value(project: Path, value: Any) -> Path | None:
    if not isinstance(value, str) or not value.strip():
        return None
    raw = value.strip()
    cand = Path(raw)
    if cand.is_absolute():
        return cand if cand.is_file() else None
    for base in (project, ROOT):
        p = base / cand
        if p.is_file():
            return p
    return _profile_by_id(cand.stem) if cand.suffix == ".yaml" else _profile_by_id(raw)


def _resolve_project_profile(project: Path) -> Path | None:
    header = _read_json(project / "04_board/index-header.json") or {}
    for key in ("profile_path", "profile", "genre_profile"):
        found = _profile_from_value(project, header.get(key))
        if found:
            return found
    for rel in (
        "00_brief/profile.yaml",
        "00_brief/genre_profile.yaml",
        "02_bible/profile.yaml",
        "02_bible/genre_profile.yaml",
        "quality_gap/profile.yaml",
    ):
        cand = project / rel
        if cand.is_file():
            return cand
    for rel in ("00_brief/GPR.json", "02_brief/GPR.json"):
        gpr = _read_json(project / rel)
        if not isinstance(gpr, dict):
            continue
        for key in ("profile_path", "profile", "genre_profile"):
            found = _profile_from_value(project, gpr.get(key))
            if found:
                return found
        pid = gpr.get("profile_id") or gpr.get("genre_profile_id")
        if isinstance(pid, str) and pid.strip():
            found = _profile_by_id(pid.strip())
            if found:
                return found
    return None


def _animatic_version_key(path: Path) -> tuple[int, str]:
    m = re.search(r"v(\d+)", path.parent.name)
    return (int(m.group(1)) if m else -1, str(path))


def _resolve_strict_command(cmd: str, project: Path) -> tuple[str, list[str]]:
    """Resolve DES-66/67 strict-gate artifact placeholders; return (command, missing placeholders)."""
    missing: list[str] = []
    if "<DIRECTING_PLAN_JSON>" in cmd:
        plan = project / "02_bible/DIRECTING_PLAN.json"
        if plan.is_file():
            cmd = cmd.replace("<DIRECTING_PLAN_JSON>", shlex.quote(str(plan)))
        else:
            missing.append("<DIRECTING_PLAN_JSON>")
    if "<PROFILE_YAML>" in cmd:
        profile = _resolve_project_profile(project)
        if profile is not None:
            cmd = cmd.replace("<PROFILE_YAML>", shlex.quote(str(profile)))
        else:
            missing.append("<PROFILE_YAML>")
    if "<ANIMATIC_ANALYSIS_JSON>" in cmd:
        candidates = sorted((project / "06_animatic").glob("*/animatic-analysis.json"), key=_animatic_version_key)
        if not candidates and (project / "06_animatic/animatic-analysis.json").is_file():
            candidates = [project / "06_animatic/animatic-analysis.json"]
        if candidates:
            cmd = cmd.replace("<ANIMATIC_ANALYSIS_JSON>", shlex.quote(str(candidates[-1])))
        else:
            missing.append("<ANIMATIC_ANALYSIS_JSON>")
    if "<GAP_ANALYSIS_DIR>" in cmd:
        dirs = [project / rel for rel in ("qa/analysis", "analysis", "08_post/analysis", "final/analysis") if (project / rel).is_dir()]
        if dirs:
            cmd = cmd.replace("<GAP_ANALYSIS_DIR>", shlex.quote(str(dirs[0])))
        else:
            missing.append("<GAP_ANALYSIS_DIR>")
    return cmd, missing


def _has_files(directory: Path, pattern: str = "*", *, recursive: bool = False) -> bool:
    if not directory.is_dir():
        return False
    it = directory.rglob(pattern) if recursive else directory.glob(pattern)
    return any(p.is_file() for p in it)


def _any_dir_has_files(project: Path, names: tuple[str, ...], pattern: str = "*", *, recursive: bool = False) -> bool:
    return any(_has_files(project / name, pattern, recursive=recursive) for name in names)


def _load_board_rows(board_csv: Path) -> list[dict[str, str]]:
    if not board_csv.is_file():
        return []
    try:
        with board_csv.open(newline="", encoding="utf-8") as handle:
            return list(csv.DictReader(handle))
    except (OSError, csv.Error):
        return []


def _parse_speaker_tokens(raw: str) -> list[str]:
    if not raw or raw.startswith("none"):
        return []
    return re.findall(r"CHR-[0-9]+|NAR", raw)


def _audit_audio_path(project: Path, header: dict[str, Any] | None, rows: list[dict[str, str]]) -> dict[str, Any]:
    audio_path = (header or {}).get("audio_path")
    model_facts_rel = (header or {}).get("model_facts_ref")
    model_facts = _read_json(project / model_facts_rel) if isinstance(model_facts_rel, str) else None

    custom_audio_clone = None
    if model_facts:
        vr = (model_facts.get("facts") or {}).get("voice_reference")
        if isinstance(vr, dict):
            val = vr.get("value")
            if isinstance(val, dict) and "custom_audio_clone" in val:
                custom_audio_clone = bool(val["custom_audio_clone"])

    speaker_cuts: Counter[str] = Counter()
    speaker_gens: dict[str, set[str]] = {}
    all_dialogue_gens: set[str] = set()
    for row in rows:
        dialogue = (row.get("dialogue") or "").strip()
        if not dialogue or dialogue.startswith("none"):
            continue
        gen_id = (row.get("gen") or "").strip().split("@", 1)[0]
        if gen_id:
            all_dialogue_gens.add(gen_id)
        speakers = set(_parse_speaker_tokens(row.get("speakers_onscreen") or ""))
        speakers.update(_parse_speaker_tokens(row.get("speakers_offscreen") or ""))
        for spk in speakers:
            speaker_cuts[spk] += 1
            if gen_id:
                speaker_gens.setdefault(spk, set()).add(gen_id)

    single_gen_multishot = len(all_dialogue_gens) == 1
    if not all_dialogue_gens and (header or {}).get("multishot_single_gen") is True:
        runtime = (header or {}).get("runtime_s")
        max_dur = ((model_facts or {}).get("facts") or {}).get("max_duration_s", {}).get("value") if isinstance(model_facts, dict) else None
        if isinstance(runtime, (int, float)) and isinstance(max_dur, (int, float)) and runtime <= max_dur:
            single_gen_multishot = True

    if single_gen_multishot:
        recurring_speakers = []
    elif speaker_gens:
        recurring_speakers = sorted(spk for spk, gens in speaker_gens.items() if len(gens) >= 2)
    else:
        recurring_speakers = sorted(spk for spk, count in speaker_cuts.items() if count >= 2)

    warnings: list[str] = []
    if audio_path == "native" and recurring_speakers and custom_audio_clone is False:
        warnings.append(
            "audio_path='native' with recurring speakers "
            f"({', '.join(recurring_speakers)}) while model_facts.voice_reference.custom_audio_clone=false: "
            "2-Tier Voice-Lock recommends hybrid ('Voice-First Hybrid' via P5B_VOICE: separate locked voice "
            "for dialogue + sfx_native for non-dialogue cuts) unless a multi-cut F0 pilot proves <=25Hz drift."
        )
    elif audio_path == "native" and recurring_speakers and custom_audio_clone is None:
        warnings.append(
            "audio_path='native' with recurring speakers and unverified custom_audio_clone in model_facts: "
            "run pilot F0 check (check_voice_consistency.py) before batch generation."
        )

    return {
        "audio_path": audio_path,
        "custom_audio_clone": custom_audio_clone,
        "single_gen_multishot": single_gen_multishot,
        "recurring_speakers": recurring_speakers,
        "voice_policy": {
            "voice_clone_priority_1": "fish-audio",
            "voice_clone_stage": "preproduction",
            "narration_default_tts": "typecast",
            "narration_character_clone_tts": "fish-audio",
            "narration_design_stage": "preproduction",
            "narration_execution_stage": "production",
            "narration_mix_stage": "postproduction",
            "no_reference_voice_default": "video_model_native",
            "voice_fallback": "video_model_native",
            "bgm_ost_stage": "production",
            "bgm_ost_mix_stage": "postproduction",
            "music_priority_1": "ace-music",
            "extract_unreferenced_native_character_voice": True,
            "zero_silent_video_enforced": True,
        },
        "warnings": warnings,
    }


def _detect_is_drama(genre_arg: str | None, project: Path | None, header: dict[str, Any] | None, rows: list[dict[str, str]]) -> bool:
    if genre_arg == "drama":
        return True
    if genre_arg == "general":
        return False
    if project is not None:
        brief_idx = _read_json(project / "00_brief/index.json") or {}
        blob = json.dumps(brief_idx, ensure_ascii=False).lower()
        if any(kw in blob for kw in DRAMA_KEYWORDS):
            return True
    if header and header.get("production_tier") in ("studio_full", "hybrid_still_i2v"):
        has_dialogue = any((r.get("dialogue") or "").strip() and not (r.get("dialogue") or "").startswith("none") for r in rows)
        if has_dialogue:
            return True
    return False


POV_MASTERY_KEYWORDS = (
    "o-pov-mastery", "o-anti-ad", "competence_pov", "anti_ad_pov",
    "1인칭 알바", "고인물 시점", "반광고", "반-광고", "pov_mastery",
)


def _detect_is_pov_mastery(genre_arg: str | None, project: Path | None, header: dict[str, Any] | None) -> bool:
    if genre_arg in ("pov_mastery", "competence_pov", "anti_ad"):
        return True
    if project is not None:
        brief_idx = _read_json(project / "00_brief/index.json") or {}
        blob = json.dumps(brief_idx, ensure_ascii=False).lower()
        if any(kw in blob for kw in POV_MASTERY_KEYWORDS):
            return True
    if header:
        hblob = json.dumps(header, ensure_ascii=False).lower()
        if any(kw in hblob for kw in POV_MASTERY_KEYWORDS):
            return True
    return False


def _detect_is_ad(project: Path | None) -> bool:
    """DES-40: the project's GPR declares format `cf`."""
    return project is not None and stage_gate._is_ad(project)


HIST_STORYBOOK_KEYWORDS = (
    "o-hist-storybook", "historical_biography", "historical_storybook", "hist_storybook",
    "east_asian_ink_wash", "역사 인물", "역사 그림동화", "수묵담채", "수묵 그림동화",
)


def _detect_is_hist_storybook(genre_arg: str | None, project: Path | None, header: dict[str, Any] | None) -> bool:
    if genre_arg in ("historical_storybook", "hist_storybook"):
        return True
    if project is not None:
        brief_idx = _read_json(project / "00_brief/index.json") or {}
        blob = json.dumps(brief_idx, ensure_ascii=False).lower()
        if any(kw in blob for kw in HIST_STORYBOOK_KEYWORDS):
            return True
    if header:
        hblob = json.dumps(header, ensure_ascii=False).lower()
        if any(kw in hblob for kw in HIST_STORYBOOK_KEYWORDS):
            return True
    return False


_RHYTHM_MAP_CACHE: dict[str, Any] | None = None
_STORYBOOK_SUBGENRES = frozenset({
    "folklore_storybook", "fairy_tale", "historical_biography",
    "tactile_stage_story", "faith_bible_shorts",
})
_COMEDY_SUBVERSION_SIGNALS = frozenset({
    "black_comedy", "parody", "slapstick", "social_satire",
    "revenge_betrayal", "secret_heir", "after dark", "블랙코미디 비틀기",
})


def _load_rhythm_profile_map() -> dict[str, Any]:
    global _RHYTHM_MAP_CACHE
    if _RHYTHM_MAP_CACHE is not None:
        return _RHYTHM_MAP_CACHE
    path = ROOT / "references" / "rhythm-profile-map.yaml"
    if path.is_file():
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    else:
        data = {}
    _RHYTHM_MAP_CACHE = data if isinstance(data, dict) else {}
    return _RHYTHM_MAP_CACHE


def _gpr_values(gpr: dict[str, Any], key: str) -> set[str]:
    axes = gpr.get("axes")
    raw = gpr.get(key)
    if raw is None and isinstance(axes, dict):
        raw = axes.get(key)
    if isinstance(raw, dict):
        raw = raw.get("values") if "values" in raw else raw.get("value")
    if isinstance(raw, str):
        return {raw.strip().lower()} if raw.strip() else set()
    if isinstance(raw, list):
        return {str(v).strip().lower() for v in raw if str(v).strip()}
    return set()


def resolve_rhythm_profile(
    genre_arg: str | None,
    project: Path | None,
    header: dict[str, Any] | None,
    rows: list[dict[str, str]],
    *,
    is_ad: bool = False,
    is_drama: bool = False,
) -> str | None:
    """Resolve the drama_rhythm_lint profile via CLI override, GPR.json, and brief keywords."""
    rmap = _load_rhythm_profile_map()
    aliases = rmap.get("aliases") or {}
    profiles = rmap.get("profiles") or {}
    priority = rmap.get("priority") or [
        "pov_mastery", "analog_horror", "quiz_loop", "ambient_sleep",
        "microdrama_fast", "historical_storybook", "doc_essay_slow",
        "standard_drama", "short_drama",
    ]

    if genre_arg:
        norm_arg = str(aliases.get(genre_arg, genre_arg)).strip().lower()
        if norm_arg == "pov_mastery":
            return "pov_mastery"
        if is_ad:
            return None
        if norm_arg == "general":
            return None
        if norm_arg in profiles:
            return norm_arg

    if is_ad:
        return None

    gpr = (_read_json(project / "00_brief/GPR.json") or {}) if project is not None else {}
    gpr_sub = _gpr_values(gpr, "subgenre")
    gpr_aes = _gpr_values(gpr, "visual_aesthetic")
    gpr_fmt = _gpr_values(gpr, "format")
    gpr_ck = _gpr_values(gpr, "content_kind")
    gpr_dev = _gpr_values(gpr, "device")

    blob_parts: list[str] = []
    if project is not None:
        brief_idx = _read_json(project / "00_brief/index.json") or {}
        if brief_idx:
            blob_parts.append(json.dumps(brief_idx, ensure_ascii=False).lower())
    if header:
        blob_parts.append(json.dumps(header, ensure_ascii=False).lower())
    if gpr:
        blob_parts.append(json.dumps(gpr, ensure_ascii=False).lower())
    blob = "\n".join(blob_parts)

    has_comedy_subversion = bool(gpr_sub & _COMEDY_SUBVERSION_SIGNALS) or any(
        sig in blob for sig in _COMEDY_SUBVERSION_SIGNALS
    )
    is_pure_storybook = bool(gpr_sub & _STORYBOOK_SUBGENRES) and not has_comedy_subversion

    for prof in priority:
        spec = profiles.get(prof) or {}
        subgenres = {str(s).lower() for s in (spec.get("subgenres") or [])}
        aesthetics = {str(s).lower() for s in (spec.get("visual_aesthetics") or [])}
        formats = {str(s).lower() for s in (spec.get("formats") or [])}
        content_kinds = {str(s).lower() for s in (spec.get("content_kinds") or [])}
        devices = {str(s).lower() for s in (spec.get("devices") or [])}
        keywords = [str(k).lower() for k in (spec.get("keywords") or [])]

        if prof == "microdrama_fast":
            if (gpr_sub & subgenres) or (gpr_ck & content_kinds) or any(kw in blob for kw in keywords):
                return prof
            if (gpr_fmt & formats) and not is_pure_storybook:
                return prof
            continue

        if (gpr_sub & subgenres) or (gpr_aes & aesthetics) or (gpr_fmt & formats) or (gpr_ck & content_kinds) or (gpr_dev & devices):
            return prof
        if any(kw in blob for kw in keywords):
            return prof

    if genre_arg == "drama" or is_drama:
        return "short_drama"
    return None


def _qar_status(project: Path, header: dict[str, Any] | None, prefix: str) -> str:
    """Status of QAR-n evidence: pass | pass_with_residual | blocked | fail | missing (DES-36 §5)."""
    return stage_gate.qar_report(project, header, prefix)["status"]


def inspect_project(project: Path, *, goal: str = "final", endpoint: str = "full") -> dict[str, Any]:
    header = _read_json(project / "04_board/index-header.json")
    rows = _load_board_rows(project / "04_board/index.csv")
    brief_idx = _read_json(project / "00_brief/index.json")
    ledger = _read_json(project / "ledger.json")
    prod_ledger = _read_json(project / "production-ledger.json")
    delivery_manifest = _read_json(project / "09_delivery/manifest.json") or _read_json(project / "09_delivery/delivery_manifest.json")

    has_brief = _has_files(project / "00_brief")
    brief_ready = bool(brief_idx.get("ready", True)) if brief_idx is not None else has_brief
    has_script = _any_dir_has_files(project, ("01_story", "01_script"))
    has_assets = _any_dir_has_files(project, ("02_bible", "02_assets"))
    has_conti = _has_files(project / "03_conti")
    has_board = bool(rows) and header is not None
    has_sheets = _any_dir_has_files(project, ("05_sheet", "05_panels", "05_sheets"), recursive=True)
    has_prompts = _has_files(project / "06_prompt", "*.md", recursive=True)
    has_pro_input = (project / "production-input-v1.json").is_file()
    takes_dir = project / "07_takes"
    has_takes = takes_dir.is_dir() and any(
        p.is_file() and "hybrid_stills" not in p.parts for p in takes_dir.rglob("*.mp4")
    )
    has_delivery = delivery_manifest is not None or _has_files(project / "08_final", "*.mp4", recursive=True)

    qar1 = _qar_status(project, header, "QAR-1")
    qar2 = _qar_status(project, header, "QAR-2")
    qar3 = _qar_status(project, header, "QAR-3")
    qar_a = _qar_status(project, header, "QAR-A")
    qar4 = _qar_status(project, header, "QAR-4")
    animatic_state = animatic_gate.evaluate(project)
    prod_ns = prod_ledger.get("production") if isinstance(prod_ledger, dict) and isinstance(prod_ledger.get("production"), dict) else (prod_ledger or {})
    post_ns = prod_ledger.get("postproduction") if isinstance(prod_ledger, dict) and isinstance(prod_ledger.get("postproduction"), dict) else {}
    prod_ready_for_post = bool(prod_ns.get("selections") and (prod_ns.get("flow_reviews") or (project / "handoff.json").is_file() or (project / "09_delivery/handoff.json").is_file()))
    post_delivered = bool(post_ns.get("deliveries") or delivery_manifest is not None)

    gate = stage_gate.evaluate(project, goal=goal, endpoint=endpoint)
    accept = stage_gate.ACCEPT
    if gate["current"] is not None:
        detected = gate["current"]            # lowest unsatisfied gate; later artifacts are orphaned
    elif endpoint == "text":
        detected = "QA2"
    elif endpoint == "script":
        detected = "QA1"
    elif not gate["pre_complete"] and not gate["pipeline_exempt"]:
        detected = "QA4"                      # complete by files but unregistered/unusable for entry
    elif has_delivery and post_delivered:
        detected = "QAF"
    elif has_delivery or _any_dir_has_files(project, ("08_post", "07_post"), recursive=True):
        detected = "P7"
    elif has_takes and prod_ready_for_post:
        detected = "P7"
    elif has_takes:
        detected = "QA5"
    elif gate["route"] in ("R-ANIMATIC", "R-STILLS", "R-WEBTOON-SHORTS") and gate["pre_complete"]:
        detected = "P7"
    else:
        detected = "GEN"

    return {
        "detected_stage": detected,
        "production_tier": (header or {}).get("production_tier") or "unknown",
        "artifacts": {
            "ledger": ledger is not None,
            "production_ledger": prod_ledger is not None,
            "brief": has_brief,
            "brief_ready": brief_ready,
            "script": has_script,
            "assets": has_assets,
            "conti": has_conti,
            "board": has_board,
            "board_cuts": len(rows),
            "sheets": has_sheets,
            "animatic": bool(animatic_state.get("build_path")),
            "animatic_review": (project / "06_animatic/review.json").is_file(),
            "prompts": has_prompts,
            "production_input": has_pro_input,
            "takes": has_takes,
            "delivery_manifest": has_delivery,
            "prod_ready_for_post": prod_ready_for_post,
            "post_delivered": post_delivered,
        },
        "qar_status": {
            "QAR-1": qar1, "QAR-2": qar2, "QAR-3": qar3, "QAR-A": qar_a, "QAR-4": qar4,
        },
        "header": header,
        "rows": rows,
        "audio_path_audit": _audit_audio_path(project, header, rows),
        "score_audit": score_map.audit_project(project),
        "gate": gate,
    }


def _stage_spec(
    stage: str,
    project_str: str,
    is_drama: bool,
    is_pov_mastery: bool = False,
    is_hist_storybook: bool = False,
    is_ad: bool = False,
    rhythm_profile: str | None = None,
    is_serial: bool = False,
    is_logic: bool = False,
) -> dict[str, Any]:
    pre = "video-preproduction-skills"
    pro = "video-production-skills"
    post = "video-postproduction-skills"

    effective_profile = rhythm_profile
    if effective_profile is None and not is_ad:
        if is_pov_mastery:
            effective_profile = "pov_mastery"
        elif is_hist_storybook:
            effective_profile = "historical_storybook"
        elif is_drama:
            effective_profile = "short_drama"

    drama_skills = [f"{pre}/docs/design/31-narrative-drama-rhythm-contract.md"] if (is_drama or (effective_profile and not is_ad)) else []
    pov_skills = [f"{pre}/docs/design/32-ai-pov-mastery-and-anti-ad-contract.md"] if (is_pov_mastery or effective_profile == "pov_mastery") else []
    hist_skills = [f"{pre}/docs/design/33-historical-storybook-i2v-contract.md"] if (is_hist_storybook or effective_profile == "historical_storybook") else []
    if is_pov_mastery or effective_profile == "pov_mastery":
        drama_lint_cmd = [f"python3 {pre}/scripts/drama_rhythm_lint.py --board {project_str}/04_board/index.csv --profile pov_mastery --json"]
    elif is_ad:  # DES-40: 광고는 드라마 리듬 규칙을 적용하지 않는다
        drama_lint_cmd = [f"python3 {pre}/scripts/ad_lint.py --board {project_str}/04_board/index.csv --blueprint {project_str}/01_story/ad_blueprint.json --script {project_str}/01_story/SCR.md --json"]
    elif effective_profile == "short_drama":
        drama_lint_cmd = [f"python3 {pre}/scripts/drama_rhythm_lint.py --board {project_str}/04_board/index.csv --json"]
    elif effective_profile:
        drama_lint_cmd = [f"python3 {pre}/scripts/drama_rhythm_lint.py --board {project_str}/04_board/index.csv --profile {effective_profile} --json"]
    elif is_drama:
        drama_lint_cmd = [f"python3 {pre}/scripts/drama_rhythm_lint.py --board {project_str}/04_board/index.csv --json"]
    else:
        drama_lint_cmd = []
    ad_skills = [f"{pre}/docs/design/40-ad-blueprint-contract.md", f"{pre}/story-writer/references/ad-blueprint-procedure.md"] if is_ad else []
    ad_p1_cmd = [f"python3 {pre}/scripts/ad_blueprint_check.py --blueprint {project_str}/01_story/ad_blueprint.json --json"] if is_ad else []
    # DES-70 §3.8: story structure checks (warning mode) for P1 and QA1
    story_lint_cmd = f"python3 {pre}/scripts/story_lint.py --project {project_str} --json"
    story_p1_cmds = [
        story_lint_cmd,
        f"python3 {pre}/scripts/target_emotion_check.py --project {project_str}",
        *([f"python3 scripts/series_bible.py check {project_str}"] if is_serial else []),
    ]
    story_skills = [f"{pre}/docs/design/70-story-core-and-script-to-directing-handoff.md", "references/story-beat-functions.yaml"]
    # DES-69 QA-LOGIC: serial works and projects that keep a story-logic.json ledger
    logic_cmd = [f"python3 {pre}/scripts/story_logic.py check {project_str} --stage lite --json"] if is_logic else []
    logic_skills = [f"{pre}/docs/design/69-story-logic-gate-contract.md", f"{pre}/story-writer/references/story-logic-procedure.md"] if is_logic else []

    specs: dict[str, dict[str, Any]] = {
        "S0": {
            "phase_owner": "orchestrator",
            "next_stage": "P0",
            "mandatory_read_skills": [
                "SKILL.md",
                "references/phase-contract.md",
                f"{pre}/production-director/SKILL.md",
            ],
            "mandatory_commands": [
                "python3 scripts/preflight.py --mode onboarding --json",
                "python3 video-preproduction-skills/scripts/genre_profile.py \"<REQUEST>\" --json",
                "python3 scripts/project_home.py classify --request \"<REQUEST>\" --json",
                "python3 scripts/direction_brief.py check --project <ROOT> --json",
            ],
            "exit_gates": [
                "preflight onboarding passes (ready_to_run=true: python3, core Python deps, ffmpeg/ffprobe/libass, Korean font, ArtCraft FilmCraft/EffectCraft/SoundCraft or functional equivalents; duplicates auto-skipped; 3D engine selected by hardware spec Blender vs BoneDry+Three.js)",
                "S0 route and genre_profile determined",
                "S0b Direction Brief Lock completed before preproduction (7 planning axes + reference check, or user explicit '알아서'/complete brief; DES-63 §2.1); direction-brief.json exists in 00_brief/ and direction_brief.py check passes (warning mode by default; blocking 3 axes purpose/subject_message/constraints_endpoint explicit/choice/delegated under --strict)",
                "project_home decided (bucket fixed; new_bucket registered via add-bucket before create)",
            ],
            "forbidden_shortcuts": [
                "Skipping genre_profile.py or preflight.py",
                "Starting video-skills work while preflight onboarding ready_to_run is false (must ask user and provide official download URLs until all required slots are installed)",
                "Creating a project directory directly under Media_Studio (DES-42-HOME)",
                "Treating planning text as production completion",
                "Treating suggest_cards fallback/assumptions as confirmed direction without choice or delegated record in direction-brief.json",
            ],
        },
        "P0": {
            "phase_owner": "production-director",
            "next_stage": "P1",
            "mandatory_read_skills": [
                f"{pre}/production-director/SKILL.md",
                f"{pre}/concept-benchmark/SKILL.md",
                f"{pre}/docs/design/01-pipeline-and-gates.md",
                f"{pre}/docs/design/74-flash-safety-and-early-risk-register.md",
            ],
            "mandatory_commands": [
                f"python3 {pre}/scripts/genre_dir.py build --gpr <GPR.json> --out {project_str}/00_brief",
                f"python3 {pre}/scripts/concept_check.py <BRF_SELECTION_JSON> --v2",
                f"python3 {pre}/scripts/brief_risk_check.py --project {project_str} --json",
            ],
            "conditional_commands": [
                "python3 scripts/video_contact_sheet.py <REF_VIDEO> --out <NEW_EMPTY_DIR> --json",
            ],
            "exit_gates": [
                "concept_check blocking errors resolved (override reasons recorded in BRF)",
                "BRF, BMK (>=3 references or explicit unknown), BOR registered",
                "00_brief/index.json ready=true",
            ],
            "forbidden_shortcuts": ["Proceeding to P1 when genre_dir ready=false"],
        },
        "P1": {
            "phase_owner": "production-director",
            "next_stage": "QA1",
            "mandatory_read_skills": [
                f"{pre}/production-director/SKILL.md",
                f"{pre}/story-writer/SKILL.md",
                *pov_skills,
                *hist_skills,
                *ad_skills,
                *story_skills,
                *logic_skills,
            ],
            "mandatory_commands": [
                f"python3 {pre}/scripts/index_lint.py --project {project_str} --stage script",
                *ad_p1_cmd,
                *story_p1_cmds,
                *logic_cmd,
            ],
            "strict_gate_commands": [
                f"python3 {pre}/scripts/directing_compiler.py check --plan <DIRECTING_PLAN_JSON> --json",
                f"python3 {pre}/scripts/story_lint.py --project {project_str} --strict",
            ],
            "exit_gates": ["SYN (logline), PLT (every Bnn assigned to an Snn scene), SCR (Dnnn dialogue IDs) pass index_lint --stage script"]
            + (["ad_blueprint.json passes ad_blueprint_check (DES-40, 0 errors)"] if is_ad else []),
            "forbidden_shortcuts": ["Skipping QA1 audience reaction review", "Writing SCR before SYN story_core (contract 2, DES-70)"],
        },
        "QA1": {
            "phase_owner": "production-director",
            "next_stage": "P2",
            "mandatory_read_skills": [
                f"{pre}/audience-reaction-qa/SKILL.md",
                f"{pre}/docs/design/01-pipeline-and-gates.md",
                *pov_skills,
                *hist_skills,
                *logic_skills,
            ],
            "mandatory_commands": [
                story_lint_cmd,
                *logic_cmd,
                f"python3 {pre}/scripts/brief_risk_check.py --project {project_str} --stage qa1 --json",
                f"python3 {pre}/scripts/script_revision_lock.py check --project {project_str} --json",
            ],
            "exit_gates": ["QAR-1 PASS recorded; SCR locked"]
            + (["QA-LOGIC lite has no error findings (DES-69); the full stage runs under gate_strict"] if is_logic else []),
            "forbidden_shortcuts": ["Using inline self-check as independent QA1"],
        },
        "P2": {
            "phase_owner": "production-director",
            "next_stage": "DNT",
            "mandatory_read_skills": [
                f"{pre}/world-designer/SKILL.md",
                f"{pre}/character-designer/SKILL.md",
                f"{pre}/costume-designer/SKILL.md",
                f"{pre}/production-designer/SKILL.md",
                f"{pre}/sound-designer/SKILL.md",
                f"{pre}/docs/design/59-music-score-map-and-score-audit.md",
                f"{pre}/docs/design/11-sound-sourcing-integration.md",
                f"{pre}/docs/design/22-voice-music-vfx-design-contract.md",
                *pov_skills,
                *hist_skills,
            ],
            "mandatory_commands": [
                f"python3 {pre}/scripts/index_lint.py --project {project_str} --stage bible",
                f"python3 scripts/gallery_check.py check --project {project_str} --json",
            ],
            "exit_gates": [
                "CK-B bible index_lint passes",
                "Recurring characters (2+ cuts or series) have 02_assets/characters/<CHR-ID>/gallery.json (canon SHA-256 + golden_anchors + rejected); gallery_check passes (warning mode by default, canon SHA mismatch always error, --strict only after pilot; DES-63 §4.3)",
                "2-Tier Voice-Lock evaluated against model_facts (custom_audio_clone vs Voice-First Hybrid; without provided reference voice, default to video model native sound)",
                "Reference voice cloning routes to Fish Audio (Priority 1) for preproduction completion; narration intervals, voice, and source locked in preproduction (Typecast default, Fish Audio if preserving original character voice) for Production Wave 2 AI generation (Postproduction mixes only, DES-77)",
                "MUS cues marked use_stage='post_only'",
            ],
            "forbidden_shortcuts": [
                "Selecting audio_path='native' for recurring multi-cut drama speakers when custom_audio_clone=false without pilot",
                "Scheduling BGM/OST AI generation inside preproduction or postproduction (runs in Production Wave 2, DES-77)",
            ],
        },
        "DNT": {
            "phase_owner": "production-director",
            "next_stage": "P3",
            "mandatory_read_skills": [
                f"{pre}/production-director/SKILL.md",
                f"{pre}/production-director/assets/DNT-template.md",
                f"{pre}/docs/design/01-pipeline-and-gates.md",
                f"{pre}/docs/design/73-visual-progression-transition-grammar-and-directing-preview.md",
            ],
            "mandatory_commands": [
                f"python3 {pre}/scripts/index_lint.py --project {project_str} --stage dnt",
                f"python3 {pre}/scripts/visual_progression_check.py --project {project_str} --stage dnt --json",
            ],
            "strict_gate_commands": [
                f"python3 {pre}/scripts/visual_progression_check.py --project {project_str} --stage dnt --strict --json",
            ],
            "exit_gates": ["DNT has all 5 items for every SCR scene (the director's only own creative artifact)"],
            "forbidden_shortcuts": ["Opening the first P3 call sheet without a complete DNT"],
        },
        "P3": {
            "phase_owner": "production-director",
            "next_stage": "P4",
            "mandatory_read_skills": [
                f"{pre}/production-director/SKILL.md",
                f"{pre}/assistant-director/SKILL.md",
                f"{pre}/performance-director/SKILL.md",
                f"{pre}/cinematographer/SKILL.md",
                f"{pre}/lighting-director/SKILL.md",
                f"{pre}/sound-designer/SKILL.md",
                f"{pre}/vfx-supervisor/SKILL.md",
                f"{pre}/film-editor/SKILL.md",
                *drama_skills,
                *pov_skills,
                *hist_skills,
            ],
            "mandatory_commands": [f"python3 {pre}/scripts/visual_progression_check.py --project {project_str} --stage p3 --json"],
            "strict_gate_commands": [
                f"python3 {pre}/scripts/directing_compiler.py check --plan <DIRECTING_PLAN_JSON> --json",
            ],
            "exit_gates": [
                "DNT 5-item notes per scene + CNT + CTY written; ready for P4 board indexing",
                "DES-31 1-speaker-per-shot SRS, shot scales, and camera movement planned (if drama)",
            ],
            "forbidden_shortcuts": [
                "Packing 2+ speakers exchanging lines into one >4.0s static two-shot",
                "Leaving 3+ consecutive cuts static without horror stillness justification",
            ],
        },
        "P4": {
            "phase_owner": "production-director",
            "next_stage": "QA2",
            "mandatory_read_skills": [
                f"{pre}/storyboard-artist/SKILL.md",
                f"{pre}/assistant-director/SKILL.md",
                *drama_skills,
                *pov_skills,
                *hist_skills,
                *ad_skills,
            ],
            "mandatory_commands": [
                f"python3 {pre}/scripts/index_lint.py --project {project_str} --stage board",
                f"python3 {pre}/scripts/timeline_check.py --index {project_str}/04_board/index.csv --runtime <RUNTIME_S> --json",
                f"python3 scripts/flash_safety_check.py --design --project {project_str} --json",
                f"python3 {pre}/scripts/visual_progression_check.py --project {project_str} --stage board --json",
                f"python3 {pre}/scripts/transition_grammar_check.py --project {project_str} --json",
                f"python3 scripts/model_facts.py quanta --project {project_str}",
                f"python3 {pre}/scripts/cinematography_grammar_lint.py check --project {project_str} --json",
                f"python3 {pre}/scripts/action_choreography.py check --project {project_str} --json",
                f"python3 scripts/production_schedule.py build --project {project_str} --write --json",
                *drama_lint_cmd,
            ],
            "strict_gate_commands": [
                f"python3 {pre}/scripts/transition_grammar_check.py --project {project_str} --strict --json",
            ],
            "exit_gates": ["index_lint --stage board passes (IX08-IX14)", "timeline_check passes (0 gaps/overlaps)", "drama_rhythm_lint passes (if drama)", "model_facts quanta: cut durations expressible in the model's verified duration_quanta (skipped when unverified)"],
            "forbidden_shortcuts": ["Skipping board index_lint or drama_rhythm_lint"],
        },
        "QA2": {
            "phase_owner": "production-director",
            "next_stage": "P5",
            "mandatory_read_skills": [
                f"{pre}/production-qa/SKILL.md",
                f"{pre}/docs/design/01-pipeline-and-gates.md",
                *drama_skills,
                *pov_skills,
                *hist_skills,
            ],
            "mandatory_commands": [
                f"python3 {pre}/scripts/index_lint.py --project {project_str} --stage board",
                f"python3 {pre}/scripts/brief_risk_check.py --project {project_str} --stage qa2 --json",
                f"python3 {pre}/scripts/genre_dir.py lint --index {project_str}/00_brief/index.json --dept <DEPT> --dlv <DLV_YAML>",
                f"python3 {pre}/scripts/action_lint.py --shots <ACTION_SHOTS_CSV> --json",
                *drama_lint_cmd,
            ],
            "exit_gates": ["QAR-2 PASS recorded"],
            "forbidden_shortcuts": ["Treating QA2 design PASS as audio file sourcing PASS"],
        },
        "P5": {
            "phase_owner": "production-director",
            "next_stage": "QA3",
            "mandatory_read_skills": [
                f"{pre}/image-prompt-engineer/SKILL.md",
                f"{pre}/storyboard-artist/SKILL.md",
            ],
            "mandatory_commands": [
                f"python3 {pre}/scripts/index_lint.py --project {project_str} --stage sheet",
                f"python3 {pre}/scripts/check_sheet_evidence.py --project {project_str} --spec <SPEC_JSON>",
            ],
            "exit_gates": ["All panels + sheets generated, inspected, and indexed"],
            "forbidden_shortcuts": ["Marking prompt-only output as P5 complete"],
        },
        "QA3": {
            "phase_owner": "production-director",
            "next_stage": "ANIM",
            "mandatory_read_skills": [
                f"{pre}/production-qa/SKILL.md",
                f"{pre}/docs/design/01-pipeline-and-gates.md",
            ],
            "mandatory_commands": [
                f"python3 {pre}/scripts/check_sheet_evidence.py --project {project_str} --spec <SPEC_JSON>",
            ],
            "exit_gates": ["QAR-3 PASS recorded (identity, props, framing, expression verified)"],
            "forbidden_shortcuts": ["Passing cropped heads or mismatched expressions in panels"],
        },
        "P5B_VOICE": {
            "phase_owner": "orchestrator",
            "next_stage": "ANIM",
            "mandatory_read_skills": [
                "references/phase-contract.md",
                f"{pre}/sound-designer/SKILL.md",
                f"{pre}/sound-designer/references/voice-design.md",
                f"{pre}/assistant-director/SKILL.md",
                f"{pre}/video-prompt-engineer/SKILL.md",
            ],
            "mandatory_commands": [
                f"python3 {pro}/scripts/check_voice_consistency.py --manifest <VOICE_MANIFEST_JSON> --max-drift-hz 25 --json",
                f"python3 {pre}/scripts/timeline_check.py --index {project_str}/04_board/index.csv --runtime <RUNTIME_S> --json",
            ],
            "exit_gates": [
                "AP-AUD approval + REF-*-rights verified before voice generation",
                "Reference voice cloning uses Fish Audio (Priority 1) and completes in preproduction before QA4 so REF-CHR-*-voice binds to video model; all voice fallbacks route to video model native",
                "Locked speaker voices pass check_voice_consistency.py (F0 drift <= 25Hz)",
                "AD recalibrated measured speech durations in 04_board/index.csv",
            ],
            "forbidden_shortcuts": [
                "Generating paid TTS/voice clones without AP-AUD",
                "Deferring reference voice cloning for video-model conditioning past QA4 into production",
                "Skipping AD duration recalibration after voice synthesis",
            ],
        },
        "ANIM": {
            "phase_owner": "production-director",
            "next_stage": "QA-A",
            "mandatory_read_skills": [
                f"{pre}/production-qa/SKILL.md",
                f"{pre}/film-editor/SKILL.md",
                f"{pre}/film-editor/references/animatic-direction.md",
                f"{pre}/docs/design/64-animatic-review-gate-contract.md",
            ],
            "mandatory_commands": [
                f"python3 {pre}/scripts/animatic_review.py verify --project {project_str} --json",
            ],
            "conditional_commands": [
                f"python3 {pre}/scripts/animatic_review.py build --project {project_str} --json",
                f"python3 {pre}/scripts/animatic_review.py pack --project {project_str} --json",
            ],
            "strict_gate_commands": [
                f"python3 scripts/quality_gap.py check --mode animatic --analysis <ANIMATIC_ANALYSIS_JSON> --profile <PROFILE_YAML> --project {project_str} --json",
            ],
            "exit_gates": [
                "06_animatic/vNN/build.json pins current index/header/panels/story docs and animatic.mp4",
                "06_animatic/review.json pins that build; every cut has 4-axis pass (story_flow, rhythm, emotion_fit, legibility)",
                "evidence hashes (watched_video, video_sha256, sheet_sha256, opened_frames) verified",
                "animatic_review.py verify exits 0",
            ],
            "forbidden_shortcuts": [
                "Claiming rhythm PASS from the static storyboard sheet without building the animatic",
                "Reusing a stale review after index/panel/story/CAM inputs changed",
                "Treating machine timeline lints as a substitute for the per-cut human verdicts",
            ],
        },
        "QA-A": {
            "phase_owner": "production-director",
            "next_stage": "P6",
            "mandatory_read_skills": [
                f"{pre}/production-qa/SKILL.md",
                f"{pre}/docs/design/64-animatic-review-gate-contract.md",
            ],
            "mandatory_commands": [
                f"python3 {pre}/scripts/animatic_review.py verify --project {project_str} --json",
            ],
            "exit_gates": [
                "QAR-A PASS recorded in qa/QAR-A-rN.md and pins current build_sha256/review_sha256",
                "animatic_review.py verify exits 0 (all cuts pass, evidence hashes match)",
            ],
            "forbidden_shortcuts": [
                "Passing QA-A with an old QAR-A report that does not pin the current build/review",
                "Marking REVISE as pass_with_residual to bypass revise cuts",
            ],
        },
        "P6": {
            "phase_owner": "production-director",
            "next_stage": "QA4",
            "mandatory_read_skills": [
                f"{pre}/video-prompt-engineer/SKILL.md",
                f"{pre}/docs/design/59-music-score-map-and-score-audit.md",
                f"{pre}/docs/design/07-video-prompt-spec.md",
                "references/phase-contract.md",
                *pov_skills,
                *hist_skills,
            ],
            "mandatory_commands": [
                f"python3 {pre}/scripts/index_lint.py --project {project_str} --stage prompt",
                f"python3 {pre}/scripts/prompt_lint.py --kind video --prompt <VPR_MD> --map <SIDECAR_JSON> --project {project_str} --json",
                f"python3 {pre}/scripts/prompt_batch_check.py --project {project_str} --manifest <BATCH_MANIFEST_JSON> --json",
                f"python3 {pre}/scripts/directing_stack_engine.py check --project {project_str} --json",
                f"python3 {pre}/scripts/prompt_preflight_linter.py check-project --project {project_str} --json",
                f"python3 {pre}/scripts/pair_prompt_compiler.py export-ledger --project {project_str} --write --json",
                f"python3 {pre}/scripts/refplan_check.py --project {project_str} --refplan <REFPLAN_JSON> --map <SIDECAR_JSON> --prompt <VPR_MD> --json",
                f"python3 scripts/non_silent_video_gate.py check-project --project {project_str} --stage pre --json",
                f"python3 {pre}/scripts/prompt_fidelity_qa.py qa-loop --project {project_str} --min-score 95 --json",
            ],
            "exit_gates": [
                "VPRs + sidecars pass prompt_lint (L1-L33, VPC01-VPC07) and prompt_batch_check",
                "emotion_tag + facial_action bound on every dialogue shot",
                "Every GEN has VPR-nn.refplan.json passing refplan_check (RP0-RP9): one delivery decision per material (DES-37/DES-76)",
                "Default audio_path='native' (all non-OST/BGM diegetic sound: dialogue, breathing, room tone, foley, SFX/VFX) with character voice reference assets auto-bound when present",
                "Mandatory prompt_fidelity_qa.py >= 95.0% PASS recorded in 06_prompt/prompt-qa-report-v1.json (PQA01-PQA05; revise loop until >= 95%)",
            ],
            "forbidden_shortcuts": [
                "Including BGM/OST instructions in VPR B6",
                "Leaving the refplan to production: downgrading a reference to text or model_native is decided here, not at generation time",
            ],
        },
        "QA4": {
            "phase_owner": "production-director",
            "next_stage": "GEN",
            "mandatory_read_skills": [
                f"{pre}/production-qa/SKILL.md",
                "references/phase-contract.md",
            ],
            "mandatory_commands": [
                f"python3 {pre}/scripts/prompt_fidelity_qa.py verify --project {project_str} --min-score 95 --json",
                f"python3 {pre}/scripts/table_read_preview.py build-table-read --project {project_str} --write --json",
                f"python3 {pre}/scripts/table_read_preview.py verify-pilot --project {project_str} --json",
                f"python3 scripts/preprod_lookbook_packager.py build --project {project_str} --write --json",
                f"python3 scripts/flash_safety_check.py --design --project {project_str} --json",
                f"python3 scripts/project_pre_to_pro.py --project {project_str} --json",
                f"python3 scripts/model_prompt_adapter.py compile --project {project_str} --model <MODEL_ID> --json",
                f"python3 scripts/generation_manifest.py freeze --project {project_str} --manifest <BATCH_MANIFEST_JSON>",
            ],
            "strict_gate_commands": [
                f"python3 {pre}/scripts/directing_compiler.py check --plan <DIRECTING_PLAN_JSON> --json",
                f"python3 scripts/quality_gap.py check --analysis-dir <GAP_ANALYSIS_DIR> --label own --profile <PROFILE_YAML> --project {project_str} --json",
            ],
            "exit_gates": [
                "QAR-4 PASS recorded",
                "project_pre_to_pro.py emits production-input-v1.json + coverage + source_map",
                "generation-manifest-v1.json frozen by generation_manifest.py freeze (QA4 checks and every refplan clean, zero error/unverified)",
                "credit estimate made after the freeze (credit_estimate.py report records gmf_sha256) and approved by the user",
            ],
            "forbidden_shortcuts": [
                "Manually fabricating production-input-v1.json without project_pre_to_pro.py",
                "Changing a VPR, sidecar, refplan or reference file after the freeze without re-freezing and re-approving credits",
            ],
        },
        "GEN": {
            "phase_owner": "production-supervisor",
            "next_stage": "QA5",
            "mandatory_read_skills": [
                f"{pro}/production-supervisor/SKILL.md",
                f"{pro}/generation-operator/SKILL.md",
                f"{pro}/docs/operations.md",
                f"{pro}/docs/design/02-reference-continuity.md",
            ],
            "mandatory_commands": [
                "python3 scripts/video_providers.py detect",
                f"python3 scripts/video_providers.py check --project {project_str}",
                f"python3 scripts/provider_doc_sync.py check --model <MODEL_ID> --project {project_str} --json",
                f"python3 scripts/model_prompt_adapter.py compile --project {project_str} --model <MODEL_ID> --json",
                f"python3 scripts/generation_manifest.py compile-state --project {project_str}",
                f"python3 {pro}/scripts/production.py init {project_str}/production-ledger.json {project_str}/production-state-v1.json",
                f"python3 {pro}/scripts/production.py validate {project_str}/production-ledger.json",
                f"python3 {pro}/scripts/production.py ready {project_str}/production-ledger.json",
                f"python3 scripts/generation_manifest.py check --project {project_str}",
            ],
            "exit_gates": [
                "Production generation uses draft mode whenever supported, otherwise 480p (falling back to lowest supported resolution only when both are unsupported; postproduction owns 1080p upscale)",
                "Chain cuts use prev_tail/prev_ref after predecessor acceptance",
                "Zero ignored provider voice-binding warnings (e.g. character_voice_set_without_reply)",
                "Zero silent panel drops to REF-LOC on safety-filter fallback",
                "Every generation log entry carries an anchor receipt: anchor_delivered{chr,sha256,slot} or anchor_failed{chr,reason,override?}; recurring-character anchor failure without recorded user override stops and reports (silent anchor-less generation forbidden; gallery_check.py receipts)",
                "Zero generation-manifest guard rejections (undesigned_generation, prompt_not_qa4_approved, delivery_downgrade_unapproved, refplan_mismatch, gmf_scope_mismatch, gmf_credit_unbound); a rejection is return_to_pre (owner re-freezes after RUL), never filled by generating",
            ],
            "forbidden_shortcuts": [
                "Generating directly at 720p/1080p in production when draft mode or 480p is supported without an explicit user override",
                "Ignoring provider voice-binding warnings",
                "Dropping storyboard panel and falling back to REF-LOC on safety-filter error",
                "Setting CP2_GMF_LOCK=off to get past a guard",
                "Hand-writing the production State instead of generation_manifest.py compile-state",
                "Generating a missing reference asset during production",
                "Proceeding anchor-less after a reference upload failure without stopping, reporting, and recording the user override",
            ],
        },
        "QA5": {
            "phase_owner": "production-supervisor",
            "next_stage": "P7",
            "mandatory_read_skills": [
                f"{pro}/take-reviewer/SKILL.md",
                f"{pro}/continuity-reviewer/SKILL.md",
                f"{pro}/production-handoff/SKILL.md",
                f"{pro}/docs/design/04-qa-handoff.md",
                f"{pro}/take-reviewer/references/realism-defects.md",
                *pov_skills,
                *hist_skills,
            ],
            "mandatory_commands": [
                "python3 scripts/face_gate.py --gallery <CHR-ID>=<gallery.json> --expect <CHR-ID> --video <TAKE_MP4> --project <ROOT> --json",
                f"python3 {pro}/scripts/check_unwanted_speech.py --take <TAKE_MP4>",
                f"python3 {pro}/scripts/check_voice_consistency.py --board {project_str}/04_board/index.csv --takes-dir {project_str}/07_takes --max-drift-hz 25 --json",
                f"python3 scripts/non_silent_video_gate.py check-project --project {project_str} --stage pro --json",
                f"python3 scripts/extract_character_voices.py extract --project {project_str} --json",
                f"python3 scripts/production_audio_assets.py verify --project {project_str} --json",
            ],
            "exit_gates": [
                "All cuts accepted; Join/Flow reviews + G5 Handoff created",
                "check_voice_consistency.py passes (no F0 drift > 25Hz)",
                "Zero rlm_expression_mismatch, rlm_headroom_cropped, or prop_invariance defects",
                "face_gate v2 checked for recurring characters (multi-anchor, expect 1:1 assignment, 3-band pass/review/fail, video sampling; warning mode by default, review band goes to human check queue, face-qa.json accumulated; DES-63 §4.3)",
                "Zero silent takes (DES-76 NSV01/NSV02), unreferenced native character voices extracted to 07_takes/extracted_voices/, and Wave 2 VO/MX/FX audio stems verified at 48kHz (DES-77)",
            ],
            "forbidden_shortcuts": [
                "Using Whisper STT alone to pass voice consistency",
                "Marking conditional for voice_drift, rlm_expression_mismatch, or rlm_headroom_cropped",
            ],
        },
        "P7": {
            "phase_owner": "postproduction-supervisor",
            "next_stage": "QAF",
            "mandatory_read_skills": [
                f"{post}/SKILL.md",
                f"{post}/postproduction-supervisor/SKILL.md",
                f"{post}/picture-editor/SKILL.md",
                f"{post}/motion-compositor/SKILL.md",
                f"{post}/color-finisher/SKILL.md",
                f"{post}/sound-editor-mixer/SKILL.md",
                f"{pre}/docs/design/59-music-score-map-and-score-audit.md",
                f"{post}/caption-editor/SKILL.md",
                f"{post}/caption-direction/SKILL.md",
                f"{post}/finishing-operator/SKILL.md",
                *pov_skills,
                *hist_skills,
            ],
            "mandatory_commands": [
                f"python3 scripts/project_pro_to_post.py --project {project_str} --scaffold-missing --json",
                f"python3 {post}/scripts/postproduction.py intake {project_str}/production-ledger.json --request {project_str}/post-intake-request-v1.json",
                f"python3 {post}/scripts/postproduction.py inspect-env",
                f"python3 {post}/scripts/postproduction.py finish {project_str}/production-ledger.json <FINISH_SPEC_JSON>",
                f"python3 {pro}/scripts/check_voice_consistency.py --media <MASTER_MP4> --board {project_str}/04_board/index.csv --ost <MUS_STEM_WAV> --json",
                f"python3 {pro}/scripts/audio_seam_check.py --media <MASTER_MP4> --board {project_str}/04_board/index.csv --json",
                f"python3 scripts/loudness_balance_check.py --dx <DX_STEM_WAV> --mx <MX_STEM_WAV> --mix <MASTER_MP4> --json",
                "python3 scripts/non_silent_video_gate.py check-video <MASTER_MP4> --json",
                f"python3 {post}/caption-direction/scripts/build_ass.py <CUES_JSON> <OUT_ASS> --strict-orphan",
                f"python3 {post}/scripts/sensory_split_qc.py run --project {project_str} --video <MASTER_MP4> --write --json",
                f"python3 scripts/postmortem_feedback.py check --project {project_str} --json",
            ],
            "exit_gates": [
                "Low-res/draft/480p production takes upscaled to the delivery canvas (1080p class; cinemascope letterboxed inside 1920x1080) before caption/typography burn-in; IntakeRequest.upscale_plan pins clip/method/target and unknown-resolution clips, scaffold drafts are draft_unapproved and no scaffold edit-authority exists (real approver required)",
                "Post-mixed narration stems from Production Wave 2 narration_plan (Typecast default, Fish Audio if preserving character voice; fallback to video model native) and MX/FX stems integrated at 48kHz",
                "color_ops.shot_match + color_ops.color_qa (max Delta E <= 8.0) executed",
                "Continuous scene AMB bed + finish_ops.room_tone_fill + crossfade_join applied (seam dip ratio <= 10%)",
                "no_bare_sine_ost check passes on MUS stem",
                "build_ass.py --strict-orphan passes with 0 orphan-word errors",
            ],
            "forbidden_shortcuts": [
                "Upscaling to a non-1080p arbitrary multiplier instead of the canvas target (remote --raw-scale only with an explicit approval record), calling lanczos plain resize AI upscale, or upscaling after typography/caption burn-in",
                "Delivering bare procedural sine-wave drone as MUS stem",
                "Skipping shot_match, color_qa, or room_tone_fill",
                "Allowing single orphan-word second lines in drama captions",
            ],
        },
        "QAF": {
            "phase_owner": "postproduction-supervisor",
            "next_stage": "DONE",
            "mandatory_read_skills": [
                f"{post}/postproduction-qa/SKILL.md",
                f"{post}/docs/design/04-gates-and-delivery.md",
            ],
            "mandatory_commands": [
                f"python3 {pro}/scripts/check_voice_consistency.py --media <MASTER_MP4> --board {project_str}/04_board/index.csv --ost <MUS_STEM_WAV> --json",
                f"python3 {pro}/scripts/audio_seam_check.py --media <MASTER_MP4> --board {project_str}/04_board/index.csv --json",
                f"python3 scripts/loudness_balance_check.py --dx <DX_STEM_WAV> --mx <MX_STEM_WAV> --mix <MASTER_MP4> --json",
                "python3 scripts/flash_safety_check.py --video <MASTER_MP4> --json",
                "python3 scripts/non_silent_video_gate.py check-video <MASTER_MP4> --json",
            ],
            "exit_gates": [
                "PG5/PG6 + full-timeline watch/listen verified; master_delivered confirmed",
                "Final master passes non_silent_video_gate.py (zero-silent-video contract DES-76: NSV01/NSV02)",
            ],
            "forbidden_shortcuts": [
                "Declaring master_delivered from ffprobe/exit-0 alone without watch/listen QA",
            ],
        },
    }
    spec = specs[stage]
    _add_consistency_contract(spec, stage, project_str, pre)
    if stage == "QA1" and is_logic:
        spec["strict_gate_commands"] = [f"python3 {pre}/scripts/story_logic.py check {project_str} --stage full --json"]
    return spec


def _add_consistency_contract(spec: dict[str, Any], stage: str, project_str: str, pre: Any) -> None:
    """DES-96: QA stages of an enforced project must close the consistency loop."""
    scope = stage_gate.CONSISTENCY_SCOPE.get(stage)
    if not scope or not (Path(shlex.split(project_str)[0]) / "consistency/contract.json").is_file():
        return
    spec["mandatory_commands"] = [f"python3 {pre}/scripts/consistency.py check --project {project_str} --scope {scope}",
                                  *spec["mandatory_commands"]]
    spec["mandatory_read_skills"] = [*spec["mandatory_read_skills"], f"{pre}/production-qa/references/consistency-review.md"]
    spec["exit_gates"] = [*spec["exit_gates"], f"DES-96: consistency.py check --scope {scope} exits 0 (100% of required items)"]
    spec["forbidden_shortcuts"] = [*spec["forbidden_shortcuts"],
                                   "Closing a consistency item by residual_risk, waiver or inline self-review"]


def _resume_consistency_line(project: Path) -> str | None:
    """DES-96: score and the next move."""
    if not (project / "consistency/contract.json").is_file():
        return None
    try:
        import consistency_gate  # noqa: PLC0415

        state = consistency_gate.status(project)
    except Exception as error:  # noqa: BLE001
        return f"일관성: 확인 실패({type(error).__name__})"
    upcoming = state["next"]
    label = {"done": "완료", "fix": "수정", "review": "독립 검수", "ask_user": "사용자 결정 필요"}[upcoming["action"]]
    return f"일관성: {state['score']}% ({state['passed']}/{state['total']}) · 다음 {label} {len(upcoming['items'])}건"


def _uses_story_logic(project: Path | None) -> bool:
    """DES-69: QA-LOGIC applies to serial works and to any project that keeps a story-logic.json ledger."""
    return project is not None and (_is_serial(project) or (project / "story-logic.json").is_file())


# ---------------------------------------------------------------- story choices (DES-71)
_EXPERT_STOP = re.compile(r"QA1에서\s*보여줘|대본\s*확인")


def _read_json_file(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _brief_of(project: Path | None) -> dict[str, Any] | None:
    data = _read_json_file(project / "00_brief" / "direction-brief.json") if project is not None else None
    return data if isinstance(data, dict) else None


def _effective_endpoint(project: Path | None, requested: str) -> str:
    """`full` becomes `script` when direction-brief axis 7 says the user wants the script only (DES-71 §2.6b)."""
    if requested != "full" or project is None:
        return requested
    brief = _brief_of(project) or {}
    value = str(((brief.get("axes") or {}).get("constraints_endpoint") or {}).get("value") or "").strip().lower()
    return "script" if value == "script" else requested


def _story_choice(project: Path | None) -> dict[str, Any] | None:
    """What the user still has to see or decide about the story at S0b/P1: pitch cards, a script diagnosis, a delegated pick, or nothing."""
    if project is None:
        return None
    import story_doc as _sd  # noqa: PLC0415  (PRE_SCRIPTS is on sys.path)

    pre = "video-preproduction-skills"
    index = _read_json_file(project / "00_brief" / "index.json")
    mode = (index.get("story_mode") if isinstance(index, dict) else None) or "drama"
    brief = _brief_of(project) or {}
    docs = _sd.load_story(project)
    pitches = _read_json_file(project / "00_brief" / "story-pitches.json")
    project_str = shlex.quote(str(project))

    def out(kind: str, needed: bool, reason: str, command: str | None) -> dict[str, Any]:
        return {"needed": needed, "mode": kind, "reason": reason, "command": command}

    if mode == "none":
        return out("skip", False, "story_mode none: this route has no story to choose", None)
    if isinstance(pitches, dict) and isinstance(pitches.get("selection"), dict) and pitches["selection"].get("card"):
        return out("done", False, f"pitch {pitches['selection']['card']} selected", None)
    if brief.get("skill_mode") == "expert" and docs.story_core:
        return out("skip", False, "expert brief already carries a story_core", None)
    axis = (brief.get("axes") or {}).get("subject_message") or {}
    if axis.get("source") == "delegated":
        return out("delegated", True, "axis 4 delegated: write 2-3 cards, pick by the DES-71 §2.3 rule and tell the user in one line",
                   f"python3 scripts/story_pitch.py validate --project {project_str}")
    if docs.beats:
        return out("diagnose", True, "a script exists and no pitch was chosen: show the diagnosis card (max 3 items)",
                   f"python3 {pre}/scripts/story_lint.py --project {project_str} --json")
    return out("pitch", True, "story unsettled: show 2-3 pitch cards before locking the direction",
               f"python3 scripts/story_pitch.py validate --project {project_str}")


def _autonomy_mode(project: Path | None) -> str:
    if project is None:
        return "checkpoint_3"
    for rel in ("00_brief/index.json", "00_brief/direction-brief.json", "project_home.json"):
        doc = _read_json_file(project / rel)
        if isinstance(doc, dict):
            val = str(doc.get("autonomy_mode") or "").strip().lower()
            if val in ("checkpoint_3", "legacy_stepwise"):
                return val
    return "legacy_stepwise"


def _look_pick(project: Path | None, route: str | None) -> dict[str, Any] | None:
    """DES-73 §3.2 / DES-103 §2.1: whether the user is shown 2-3 style frames at the end of P2 (once per project).
    Under `autonomy_mode == 'checkpoint_3'`, if S0b already locked `format_style`, auto-delegate look frames and consolidate visual review at CP-PRE."""
    if project is None:
        return None
    import look_frames as _lf  # noqa: PLC0415

    if _autonomy_mode(project) == "checkpoint_3":
        brief = _brief_of(project) or {}
        fs_axis = (brief.get("axes") or {}).get("format_style") or {}
        if isinstance(fs_axis, dict) and fs_axis.get("source") in ("explicit", "choice", "delegated") and str(fs_axis.get("value") or "").strip():
            return {
                "mode": "delegated",
                "reason": "checkpoint_3: s0b_aesthetic_locked (visual review consolidated at CP-PRE)",
                "stop": False,
                "frames": str(_lf.frames_path(project).relative_to(project)),
                "command": f"python3 scripts/look_frames.py select --project {shlex.quote(str(project))} --option <ID> --source delegated --rule s0b_aesthetic_locked --raw 'DES-103 checkpoint_3'",
            }

    decision = _lf.decide(project, route)
    frames = _read_json_file(_lf.frames_path(project))
    stop = bool(decision["mode"] == "ask" and isinstance(frames, dict) and isinstance(frames.get("options"), list)
                and len(frames["options"]) >= 2 and not frames.get("selection"))
    return {**decision, "stop": stop, "frames": str(_lf.frames_path(project).relative_to(project)),
            "command": f"python3 scripts/look_frames.py select --project {shlex.quote(str(project))} --option <ID> --source choice --raw <사용자 원문>"}


def _directing_preview(project: Path | None) -> dict[str, Any] | None:
    if project is None:
        return None
    return {"command": f"python3 scripts/directing_summary.py --project {shlex.quote(str(project))} --write", "path_hint": "06_animatic/vNN/directing-summary.md",
            "note": "show this next to the credit notice; it never changes the approval basis (DES-73 §3.4)"}


def _risk_prefill(project: Path | None) -> dict[str, Any] | None:
    """DES-74 §3.2: categories the request/genre suggest looking at (always `unknown`, at most two user questions)."""
    if project is None:
        return None
    import brief_risk_check as _brc  # noqa: PLC0415  (PRE_SCRIPTS is on sys.path)

    return _brc.prefill(project)


def _story_summary(project: Path | None) -> dict[str, Any] | None:
    if project is None:
        return None
    brief = _brief_of(project) or {}
    text = " ".join([str(brief.get("request_raw") or ""), str(brief.get("notes") or "")] +
                    [str((a or {}).get("value") or "") for a in (brief.get("axes") or {}).values() if isinstance(a, dict)])
    stop = brief.get("skill_mode") == "expert" or bool(_EXPERT_STOP.search(text))
    return {"command": f"python3 scripts/story_pitch.py summary --project {shlex.quote(str(project))}", "stop": stop}


def _is_serial(project: Path | None) -> bool:
    """DES-17 round 12: derived from episode_structure (serial_episode|
    compilation) in GPR/index, pinned serial, or reasoned manual override —
    no longer the manual flag alone, so serial checks cannot silently stay
    off when nobody set `serial`."""
    if project is None:
        return False
    import serial_continuity as _sc  # noqa: PLC0415  (PRE_SCRIPTS already on sys.path)

    return _sc.is_serial_project(project)


def _serial_continuity(project: Path | None) -> dict[str, Any] | None:
    """Plan badge: serial verdict + bible presence + EPQ/foreshadow/recap
    counts + warning kinds (warning mode; never a strict finding)."""
    if project is None:
        return None
    try:
        import serial_continuity as _sc  # noqa: PLC0415

        report = _sc.check_project_bible(project)
    except Exception:  # noqa: BLE001 - a bible problem must not take the bridge down
        return None
    if not report["serial"]["serial"] and not report["bible_present"]:
        return None
    warnings = [f for f in report["findings"] if f["severity"] == "warning"]
    return {
        "serial": report["serial"]["serial"],
        "episode_structure": report["serial"]["episode_structure"],
        "compilation": report["serial"]["compilation"],
        "basis": report["serial"]["basis"],
        "source": report["serial"]["source"],
        "bible_present": report["bible_present"],
        "badges": report["badges"],
        "warning_kinds": sorted({f["kind"] for f in warnings}),
        "warnings": [f"{f['kind']}: {f['message']}" for f in warnings],
        "knowledge_review_queue": len(report["review_queue"]),
    }


def _previs_candidates(project: Path | None) -> list[dict[str, Any]]:
    """Read-only motion-mode recommendations per cut with a camera spec (DES-39 §4); never edits the board."""
    if project is None:
        return []
    try:
        from previs_v2v import bundle as previs_bundle  # noqa: PLC0415
    except ImportError:
        return []
    return previs_bundle.candidates_for_board(project)


def _previs_plan(project: Path | None) -> dict[str, Any] | None:
    """DES-60 §5.5: read-only automatic previs verdicts from structured direction data. Never edits the board,
    spends credits or accepts risk; the director applies `required`/`recommended` cuts with apply_previs_plan.py."""
    if project is None or not (project / "04_board" / "index.csv").is_file() or not (project / "04_board" / "index-header.json").is_file():
        return None
    try:
        from previs_v2v import planner  # noqa: PLC0415
        plan = planner.plan_project(project)
    except Exception:  # noqa: BLE001 - a planner problem must not take the whole bridge down
        return None
    cuts = plan["cuts"]
    needs_action = [c["cut"] for c in cuts if c["verdict"] in ("required", "recommended") and not c["already_applied"]]
    return {
        "plan_sha256": plan["plan_sha256"], "summary": plan["summary"],
        "cuts": [{"cut": c["cut"], "verdict": c["verdict"], "motion_class": c["motion_class"], "signal_source": c["signal_source"],
                  "reason": c["reasons"][-1] if c["reasons"] else "", "requires": c["requires"], "board_patch": c["board_patch"],
                  "already_applied": c["already_applied"], "fallback": c["fallback"]} for c in cuts],
        "required_unplanned": [c["cut"] for c in cuts if c["verdict"] == "required" and not c["already_applied"]],
        "unsupported": [c["cut"] for c in cuts if c["verdict"] == "unsupported"],
        "risk_review": [c["cut"] for c in cuts if c["verdict"] == "risk_review"],
        "signal_missing": [c["cut"] for c in cuts if c.get("signal_missing")],
        "needs_action": needs_action,
    }


def _tone_refs_badge(project: Path | None) -> dict[str, Any] | None:
    """Round 15: tone_refs warnings as a plan/resume badge (aggregate only,
    never a gate). Reads 00_brief/BRF.md tone_refs block if present."""
    if project is None:
        return None
    brf = project / "00_brief" / "BRF.md"
    if not brf.is_file():
        return None
    try:
        import tone_refs_check
        refs = tone_refs_check.read_refs(brf.read_text(encoding="utf-8"))
        if not refs:
            return None
        bmk_dir = project / "00_brief"
        texts = {p.stem: p.read_text(encoding="utf-8") for p in bmk_dir.glob("BMK-*.md")}
        findings = tone_refs_check.check(refs, texts)
    except Exception as exc:  # badge must never break plan/resume
        return {"refs": None, "warnings": None, "error": f"{type(exc).__name__}: {exc}"}
    warnings = [f for f in findings if f.get("severity") == "warning"]
    return {"refs": len(refs), "warnings": len(warnings),
            "codes": sorted({f["code"] for f in warnings}),
            "note": "warning badge only; judgement canon is tone_refs_check"}


def _direction_gate(project: Path | None) -> dict[str, Any] | None:
    """DES-61: emotion presence on dialogue cuts and packet freshness. Read-only; never blocks outside CP2_DIRECTION=on."""
    if project is None or not (project / "04_board" / "index.csv").is_file():
        return None
    try:
        import direction_gate  # noqa: PLC0415
        return direction_gate.evaluate(project)
    except Exception:  # noqa: BLE001 - a gate problem must not take the bridge down
        return None


def _emotion_action_gate(project: Path | None) -> dict[str, Any] | None:
    """DES-92: static emotion/action continuity findings. Read-only; strict only under CP2_EMOTION_ACTION=on."""
    if project is None or not (project / "04_board" / "index.csv").is_file():
        return None
    try:
        import emotion_action_lint  # noqa: PLC0415
        return emotion_action_lint.evaluate(project)
    except Exception:  # noqa: BLE001 - a gate problem must not take the bridge down
        return None


def _target_emotion(project: Path | None) -> list[dict[str, Any]] | None:
    """DES-62 E3: findings about the project's target emotion (warnings/info only; None when there is no board)."""
    if project is None or not (project / "04_board" / "index.csv").is_file():
        return None
    try:
        import target_emotion_check  # noqa: PLC0415
        return target_emotion_check.check_project(project)
    except Exception:  # noqa: BLE001
        return None


def _short_structure(project: Path | None) -> list[dict[str, Any]] | None:
    """DES-62 E4: second-level structure warnings (profile chosen by runtime; None without a board or runtime)."""
    if project is None or not (project / "04_board" / "index.csv").is_file() or not (project / "04_board" / "index-header.json").is_file():
        return None
    try:
        import csv as _csv  # noqa: PLC0415
        import short_structure_check  # noqa: PLC0415
        with (project / "04_board" / "index.csv").open(newline="", encoding="utf-8-sig") as fh:
            rows = [r for r in _csv.DictReader(fh) if (r.get("cut") or "").strip()]
        header = json.loads((project / "04_board" / "index-header.json").read_text(encoding="utf-8"))
        return short_structure_check.check_board(rows, header)
    except Exception:  # noqa: BLE001
        return None


def _relationship_dynamics(project: Path | None) -> dict[str, Any] | None:
    """DES-62 E12-D: status curve + flips per scene (structure only; None without a board or when no pair is trackable)."""
    if project is None or not (project / "04_board" / "index.csv").is_file():
        return None
    try:
        import csv as _csv  # noqa: PLC0415
        import direction_matrix  # noqa: PLC0415
        import relationship_dynamics_check  # noqa: PLC0415
        with (project / "04_board" / "index.csv").open(newline="", encoding="utf-8-sig") as fh:
            rows = [r for r in _csv.DictReader(fh) if (r.get("cut") or "").strip()]
        res = relationship_dynamics_check.check_board(rows, direction_matrix.load_direction_indexes()["emotion"])
        return res if res["status_curve"] else None
    except Exception:  # noqa: BLE001
        return None


def _direction_comparison(project: Path | None) -> dict[str, Any] | None:
    """DES-61 D5: counts of the advisory expected-vs-observed comparison (None when no `take-compare-v1.json` exists). Never a verdict."""
    if project is None:
        return None
    try:
        import direction_compare  # noqa: PLC0415
        return direction_compare.summary(project / "04_board" / "direction" / "take-compare-v1.json")
    except Exception:  # noqa: BLE001
        return None


def _outcome_ledger(project: Path | None) -> dict[str, Any] | None:
    """DES-61 D6: counts of reviewed takes in the outcome ledger (None when there is none). Calibration and promotion need the pre-registered minimum n."""
    if project is None:
        return None
    try:
        import outcome_ledger  # noqa: PLC0415
        return outcome_ledger.summary(project)
    except Exception:  # noqa: BLE001
        return None


def _gate_summary(gate: dict[str, Any]) -> dict[str, Any]:
    return {
        "current": gate["current"],
        "pre_complete": gate["pre_complete"],
        "preprod_mode": gate.get("preprod_mode", "standard"),
        "endpoint": gate["endpoint"],
        "route": gate["route"],
        "ledger": gate["ledger"],
        "stages": {
            s: {
                "required": e["required"], "exit": e["exit"], "missing": e["missing"],
                "problems": e["problems"], "waived": e["waived"], "skipped": e["skipped"],
            }
            for s, e in gate["stages"].items()
        },
        "orphaned": gate["orphaned"],
        "stale": gate["stale"],
        "unregistered": gate["unregistered"],
        "reuse": gate["reuse"],
        "entry_blockers": gate["entry_blockers"],
        "waivers": gate["waivers"],
        "qar": {k: {"status": v["status"], "path": v["path"], "reviewer_mode": v["reviewer_mode"]} for k, v in gate["qar"].items()},
        "warnings": gate["warnings"],
    }


def _strict_findings(gate: dict[str, Any], stage_gap: list[str], goal_warnings: list[str]) -> list[str]:
    """Conditions that make --strict exit with code 3 (DES-36 B2/B3)."""
    out = [f"stage_gap: {g}" for g in stage_gap]
    out += goal_warnings
    out += [f"orphaned: {x}" for x in gate["orphaned"]]
    out += [f"stale: {x}" for x in gate["stale"]]
    out += [f"unregistered: {x}" for x in gate["unregistered"]]
    for stage, entry in gate["stages"].items():
        out += [f"{stage}: {p}" for p in entry["problems"] if p.startswith("sha256 mismatch") or "blocked" in p]
    out += [w for w in gate["warnings"] if "reviewer_mode=inline" in w]
    return sorted(dict.fromkeys(out))


def _detect_direct_route(project: Path | None, route: str | None) -> str | None:
    if route in (
        "R-BRANDED-SHORTS-EDIT", "R-LONG-TO-SHORTS", "R-DUB-LOCALIZE",
        "R-REVIEW", "R-CAPTION-ONLY", "R-CODE-MOTION", "R-REMIX-SHORTS",
    ):
        return route
    if project is not None and (project / "00_review" / "review-intake-v1.json").is_file():
        return "R-REVIEW"
    if project is None or (project / "00_intake").is_dir():
        return None
    if (project / "branded-edit-request.json").is_file() or (project / "style_lock.json").is_file():
        return "R-BRANDED-SHORTS-EDIT"
    if (project / "analysis" / "highlight_proposals.json").is_file() or (project / "approval" / "clip_plan.approved.json").is_file():
        return "R-LONG-TO-SHORTS"
    if (project / "localization_plan.json").is_file():
        return "R-DUB-LOCALIZE"
    return None


def _branded_shorts_commands(project: Path | None, project_str: str) -> list[str]:
    if project is None:
        return [f"python3 scripts/branded_shorts.py analyze-clip <SOURCE_VIDEO> --out {project_str} --rights-confirmed"]
    cmds: list[str] = []
    if not (project / "analysis" / "clip-analysis.json").is_file():
        cmds.append(f"python3 scripts/branded_shorts.py analyze-clip <SOURCE_VIDEO> --out {project_str} --rights-confirmed")
    if not (project / "library" / "index.json").is_file():
        cmds.append(f"python3 scripts/branded_shorts.py extract-refs <REF_1> ... --out {project_str}")
    if not (project / "style_lock.json").is_file():
        cmds.append(f"python3 scripts/branded_shorts.py lock --project {project_str} --selection {project_str}/curation/selection.json --approved-by <NAME>")
    if not (project / "pipeline" / "storyboard-plan.json").is_file():
        cmds.extend([
            f"python3 scripts/branded_shorts.py init-pipeline --project {project_str}",
            f"python3 scripts/branded_shorts.py approve-pipeline --project {project_str} --stage roughcut --approved-by <NAME>",
            f"python3 scripts/branded_shorts.py approve-pipeline --project {project_str} --stage storyboard --approved-by <NAME>",
        ])
    if not (project / "renders" / "proxy-receipt.json").is_file():
        cmds.extend([
            f"python3 scripts/branded_shorts.py check-pipeline --project {project_str} --mode proxy",
            f"python3 scripts/branded_shorts.py render --project {project_str} --mode proxy",
        ])
    else:
        cmds.extend([
            f"python3 scripts/branded_shorts.py approve-pipeline --project {project_str} --stage sound --approved-by <NAME>",
            f"python3 scripts/branded_shorts.py hardware-report --project {project_str}",
            f"python3 scripts/branded_shorts.py check-pipeline --project {project_str} --mode master",
            f"python3 scripts/branded_shorts.py render --project {project_str} --mode master",
            f"python3 scripts/branded_shorts.py verify-style --video {project_str}/renders/master-r1.mp4 --style-lock {project_str}/style_lock.json --out {project_str} --expected-mode master",
        ])
    return cmds


def _apply_direct_route_spec(spec: dict[str, Any], direct_route: str, project: Path | None, project_str: str) -> None:
    spec["phase_owner"] = "postproduction"
    if direct_route == "R-BRANDED-SHORTS-EDIT":
        spec["mandatory_read_skills"] = list(dict.fromkeys([
            *spec["mandatory_read_skills"],
            "video-preproduction-skills/docs/design/41-branded-shorts-edit-route.md",
            "video-postproduction-skills/references/branded-shorts-edit.md",
            "references/creator-editing-playbook.md",
            "references/backend-registry.yaml",
            "references/schemas/branded-edit-request.schema.json",
            "references/schemas/style-component.schema.json",
            "references/schemas/style-lock.schema.json",
        ]))
        spec["mandatory_commands"] = _branded_shorts_commands(project, project_str)
        spec["exit_gates"] = [
            *spec["exit_gates"],
            "BrandedEditRequest rights_declaration.confirmed=true and human curation frozen in style_lock.json",
            "roughcut/storyboard human approval before proxy render; sound curation + hardware report before master render",
            "540x960 proxy render reviewed before 1080x1920 master render; verify-style reports 0 regressions",
        ]
        spec["forbidden_shortcuts"] = [
            *spec["forbidden_shortcuts"],
            "Creating a fake production Handoff for a user-owned clip",
            "Auto-adopting 12-axis style component cards without human curation",
            "Running heavy WhisperX locally instead of whisperx-colab remote-gpu or light fallback",
        ]
    elif direct_route == "R-LONG-TO-SHORTS":
        spec["mandatory_read_skills"] = list(dict.fromkeys([
            *spec["mandatory_read_skills"],
            "video-preproduction-skills/docs/design/42-longform-to-shorts-route.md",
            "references/backend-registry.yaml",
        ]))
        spec["mandatory_commands"] = [
            f"python3 scripts/longform_to_shorts.py analyze <SOURCE_VIDEO> --out {project_str} --rights-confirmed",
            f"python3 scripts/longform_to_shorts.py render {project_str}/approval/clip_plan.approved.json --out {project_str}/shorts",
            f"python3 scripts/longform_to_shorts.py package --out {project_str}/shorts",
        ]
        spec["exit_gates"] = [
            *spec["exit_gates"],
            "Source rights confirmed and clip_plan.approved.json approved by human before render",
        ]
        spec["forbidden_shortcuts"] = [
            *spec["forbidden_shortcuts"],
            "Auto-cutting or rendering clips from unapproved proposal plans",
        ]
    elif direct_route == "R-DUB-LOCALIZE":
        spec["mandatory_read_skills"] = list(dict.fromkeys([
            *spec["mandatory_read_skills"],
            "video-preproduction-skills/docs/design/43-dub-localize-route.md",
            "references/backend-registry.yaml",
        ]))
        spec["mandatory_commands"] = [
            f"python3 scripts/dub_localize.py validate {project_str}/localization_plan.json",
            f"python3 scripts/dub_localize.py align {project_str}/localization_plan.json {project_str}/dub_units.json --wav-dir {project_str}/dub/wav --out {project_str}/dub/alignment.json",
            f"python3 scripts/dub_localize.py mix {project_str}/localization_plan.json {project_str}/08_final/master.mp4 {project_str}/dub/alignment.json --wav-dir {project_str}/dub/wav --out {project_str}/dub/dub_master.mp4 --strict-approved",
            f"python3 scripts/dub_localize.py qa {project_str}/localization_plan.json {project_str}/dub/dub_master.mp4",
        ]
        spec["exit_gates"] = [
            *spec["exit_gates"],
            "rights_confirmed and voice_consent_confirmed verified before synthesis or mixing",
        ]
        spec["forbidden_shortcuts"] = [
            *spec["forbidden_shortcuts"],
            "Synthesizing or cloning voice without explicit voice_consent_confirmed",
        ]
    elif direct_route == "R-REVIEW":
        spec["mandatory_read_skills"] = list(dict.fromkeys([
            *spec["mandatory_read_skills"],
            "video-preproduction-skills/docs/design/89-video-review-mode-research-and-route-design.md",
            "references/korean-movie-review-playbook.md",
            "references/schemas/review-script-v1.schema.json",
            "references/schemas/review-edl-v1.schema.json",
            "references/review-caption-profiles/longform-ko-review-hud.json",
        ]))
        spec["mandatory_commands"] = [
            f"python3 scripts/review_mode.py intake --project {project_str} --source <SOURCE_VIDEO> --rights-status fair_use_critique --submode review_critique --archetype kr_ending_thesis",
            f"python3 scripts/review_mode.py plan-story --project {project_str} --archetype kr_ending_thesis",
            f"python3 scripts/review_mode.py script-lint --project {project_str}",
            f"python3 scripts/review_mode.py align --project {project_str} --vo <VO_WAV>",
            f"python3 scripts/review_mode.py match-beats --project {project_str}",
            f"python3 scripts/review_fairuse_lint.py {project_str}/03_edit/review-edl-v1.json --intake {project_str}/00_review/review-intake-v1.json --out {project_str}/04_qa/fairuse-report.json",
            f"python3 scripts/review_mode.py render --project {project_str}",
            f"python3 scripts/review_mode.py package --project {project_str}",
        ]
        spec["exit_gates"] = [
            *spec["exit_gates"],
            "VOICE_LOCKED narration aligned before beat matching (0% ASR typo script lock)",
            "RFU01-RFU14 fair-use & Content ID safety gate reports 0 BLOCK findings",
            "RSL00-RSL09 script lint passes with 0 BLOCK findings",
            "Human approved_by recorded on 03_edit/review-edl-v1.json before render",
            "non_silent_video_gate (NSV01-NSV04) passes and packaging-pack-v1.json emitted",
        ]
        spec["forbidden_shortcuts"] = [
            *spec["forbidden_shortcuts"],
            "Leaving source OST/BGM unmuted outside explicit DX_QUOTE windows",
            "Continuous raw source clips exceeding submode RFU01 hard cap without critique hold",
            "Forced mirror flipping or >20% destructive cropping as Content ID evasion",
            "Exposing ending tail (>85%) or full_spoiler phrasing under promo_cliffhanger",
            "Begging for subscribe/like/bell inside the first 30 seconds",
        ]
    elif direct_route == "R-CAPTION-ONLY":
        spec["mandatory_read_skills"] = list(dict.fromkeys([
            *spec["mandatory_read_skills"],
            "video-preproduction-skills/docs/design/34-caption-only-entry.md",
            "video-postproduction-skills/references/caption-only.md",
        ]))
        spec["mandatory_commands"] = [
            "python3 video-postproduction-skills/scripts/postproduction.py caption-plan --help",
            "python3 video-postproduction-skills/scripts/postproduction.py caption-render --help",
        ]
        spec["forbidden_shortcuts"] = [
            *spec["forbidden_shortcuts"],
            "Requiring fake PostIntake or PostState for caption-only requests",
        ]
    elif direct_route == "R-CODE-MOTION":
        spec["mandatory_read_skills"] = list(dict.fromkeys([
            *spec["mandatory_read_skills"],
            "references/code-motion-pipeline.md",
            "references/motion-graphics-and-broll-qa.md",
            "video-preproduction-skills/docs/design/30-rhythm-dual-format-and-motion-sfx-contract.md",
        ]))
        spec["mandatory_commands"] = [
            f"python3 scripts/motion_kit/source_audit.py {project_str}/06_sources",
            f"python3 scripts/motion_kit/rhythm_linter.py {project_str}/RHYTHM_SHEET.json",
        ]
    elif direct_route == "R-REMIX-SHORTS":
        spec["mandatory_read_skills"] = list(dict.fromkeys([
            *spec["mandatory_read_skills"],
            "references/remix-shorts-flucto.md",
            "video-postproduction-skills/caption-direction/SKILL.md",
        ]))
        spec["mandatory_commands"] = ["flucto search \"<TOPIC>\" --platform youtube --json"]


def build_bridge_payload(
    *,
    project: Path | None,
    stage: str,
    goal: str,
    genre: str | None,
    endpoint: str = "full",
    route_override: str | None = None,
) -> dict[str, Any]:
    inspection = inspect_project(project, goal=goal, endpoint=endpoint) if project is not None else None
    resolved_stage = inspection["detected_stage"] if (stage == "auto" and inspection) else stage
    if resolved_stage == "auto":
        resolved_stage = "S0"
    header = inspection["header"] if inspection else None
    rows = inspection["rows"] if inspection else []
    is_drama = _detect_is_drama(genre, project, header, rows)
    is_pov_mastery = _detect_is_pov_mastery(genre, project, header)
    is_hist_storybook = _detect_is_hist_storybook(genre, project, header)
    is_ad = _detect_is_ad(project)
    if is_ad:
        is_drama = False  # DES-40: 광고 경로에서는 드라마 린트·계약을 붙이지 않는다
    rhythm_profile = resolve_rhythm_profile(genre, project, header, rows, is_ad=is_ad, is_drama=is_drama)
    if rhythm_profile == "historical_storybook":
        is_hist_storybook = True
    elif rhythm_profile == "pov_mastery":
        is_pov_mastery = True
    project_str = shlex.quote(str(project)) if project is not None else "<PROJECT_ROOT>"
    route = route_override or (inspection["gate"]["route"] if inspection else None)
    direct_route = _detect_direct_route(project, route)
    if direct_route:
        route = direct_route
    spec = _with_medium_contract(dict(_stage_spec(
        resolved_stage,
        project_str,
        is_drama,
        is_pov_mastery=is_pov_mastery,
        is_hist_storybook=is_hist_storybook,
        is_ad=is_ad,
        rhythm_profile=rhythm_profile,
        is_serial=_is_serial(project),
        is_logic=_uses_story_logic(project),
    )), route)

    if direct_route:
        _apply_direct_route_spec(spec, direct_route, project, project_str)
    if is_ad and resolved_stage == "GEN":
        spec["mandatory_read_skills"] = list(dict.fromkeys([
            *spec["mandatory_read_skills"],
            "references/narrative-ad-production-contract.md",
        ]))
        spec["exit_gates"] = [
            *spec["exit_gates"],
            "Narrative-ad production QA: face_gate.py and voice_gate.py checks pass (color grading runs in P7)",
        ]
    elif is_ad and resolved_stage == "P7":
        spec["mandatory_read_skills"] = list(dict.fromkeys([
            *spec["mandatory_read_skills"],
            "references/narrative-ad-production-contract.md",
        ]))
        spec["exit_gates"] = [
            *spec["exit_gates"],
            "Narrative-ad post color QA: color_ops.shot_match / color_qa (and scripts/color_grade.py target balance) pass",
        ]

    if goal == "pre" and resolved_stage == "QA4":
        spec["next_stage"] = "DONE"
    if endpoint == "script" and resolved_stage == "QA1":
        spec["next_stage"] = "DONE"
        spec["endpoint_reached"] = "script"

    preprod_mode = (
        inspection["gate"].get("preprod_mode", "standard")
        if inspection and isinstance(inspection.get("gate"), dict)
        else (stage_gate.preprod_mode(project) if project is not None else "standard")
    )
    autonomy_mode = _autonomy_mode(project)
    if autonomy_mode == "checkpoint_3":
        if (preprod_mode == "frame_driven" and resolved_stage == "P4") or resolved_stage == "QA4":
            spec["mandatory_read_skills"] = list(dict.fromkeys([
                *spec["mandatory_read_skills"],
                "video-preproduction-skills/docs/design/103-three-checkpoint-autonomy-and-end-to-end-wiring.md",
            ]))
            spec["exit_gates"] = [
                *spec["exit_gates"],
                f"CP-PRE checkpoint report ready: python3 scripts/checkpoint_report.py report --project {project_str} --phase pre --write --json",
            ]
        elif resolved_stage == "GEN":
            spec["mandatory_read_skills"] = list(dict.fromkeys([
                *spec["mandatory_read_skills"],
                "video-preproduction-skills/docs/design/103-three-checkpoint-autonomy-and-end-to-end-wiring.md",
            ]))
            spec["exit_gates"] = [
                *spec["exit_gates"],
                f"CP-PRO checkpoint report ready (with rough-assembly preview): python3 scripts/checkpoint_report.py report --project {project_str} --phase pro --write --json",
            ]
        elif resolved_stage in ("P7", "QAF"):
            spec["exit_gates"] = [
                *spec["exit_gates"],
                f"CP-POST checkpoint report ready: python3 scripts/checkpoint_report.py report --project {project_str} --phase post --write --json",
            ]
    if preprod_mode == "frame_driven":
        if resolved_stage == "P4":
            voice_req = bool(
                inspection and isinstance(inspection.get("gate"), dict)
                and (inspection["gate"].get("stages") or {}).get("P5B_VOICE", {}).get("required")
            )
            spec["next_stage"] = "P5B_VOICE" if voice_req else ("DONE" if goal == "pre" else "GEN")
        elif resolved_stage == "GEN":
            spec["mandatory_read_skills"] = list(dict.fromkeys([
                *spec["mandatory_read_skills"],
                "video-preproduction-skills/docs/design/100-frame-driven-rough-preprod-mode.md",
                "video-preproduction-skills/docs/design/102-acting-knowledge-dbs-auto-planner-and-model-fit-qa.md",
            ]))
            spec["exit_gates"] = [
                *spec["exit_gates"],
                "DES-100 frame_driven loop per cut: (1) generate & lock Start/End reference frames from P2 sheets -> "
                "(2) refine & compile prompt via frame_refinement_note (+ optional acting_planner.py plan --all-scenes --write for drama/dialogue) -> "
                "(3) generate video & pass QA5 (NSV01-04 + continuity)",
            ]
    if is_drama and resolved_stage == "P6":
        spec["mandatory_read_skills"] = list(dict.fromkeys([
            *spec["mandatory_read_skills"],
            "video-preproduction-skills/docs/design/102-acting-knowledge-dbs-auto-planner-and-model-fit-qa.md",
        ]))

    if resolved_stage == "P1" and _is_serial(project):
        spec["mandatory_read_skills"] = list(dict.fromkeys([
            *spec["mandatory_read_skills"],
            "video-preproduction-skills/docs/design/104-character-persona-portable-voice-episode-assets-and-serial-narrative-engine.md",
        ]))
        spec["mandatory_commands"] = [
            *spec["mandatory_commands"],
            f"python3 video-preproduction-skills/scripts/narrative_arc_engine.py check --project {project_str} --json",
        ]
    if resolved_stage == "P2" and project is not None:
        spec["mandatory_commands"] = [
            *spec["mandatory_commands"],
            f"python3 video-preproduction-skills/scripts/character_persona_lint.py check --project {project_str} --json",
            f"python3 video-preproduction-skills/scripts/voice_design_compiler.py check --project {project_str} --json",
            f"python3 video-preproduction-skills/scripts/episode_asset_audit.py audit --project {project_str} --json",
            f"python3 video-preproduction-skills/scripts/scene_breakdown_sheet.py build --project {project_str} --write --json",
        ]
    if resolved_stage == "P4" and _is_serial(project):
        pre = "video-preproduction-skills"
        spec["mandatory_commands"] = [*spec["mandatory_commands"],
                                      f"python3 {pre}/scripts/serial_lint.py --project {project_str}/04_board --bible {project_str}/02_bible --series-bible {project_str}/series-bible.json --json"]

    previs_cuts = [r["cut"] for r in rows if (r.get("render_mode") or "").strip() == "previs_v2v"]
    pre = "video-preproduction-skills"
    previs_doc = f"{pre}/docs/design/39-previs-guided-motion-bundle.md"
    if previs_cuts and project is not None and resolved_stage in ("P6", "QA4", "GEN"):
        # DES-39: free steps (plate, bundle) belong to preproduction, the paid v2v step to production
        spec["mandatory_read_skills"] = [*spec["mandatory_read_skills"],
                                         f"{pre}/docs/design/35-previs-v2v-camera-lock-contract.md", previs_doc]
    if resolved_stage == "P6" and previs_cuts and project is not None:
        spec["mandatory_commands"] = [*spec["mandatory_commands"], *(
            f"python3 {pre}/scripts/previs_v2v/pipeline.py --project {project_str} --cut {cut} --stage {st} --json"
            for cut in previs_cuts for st in ("plate", "bundle"))]
        spec["exit_gates"] = [*spec["exit_gates"],
                              "previs_v2v cuts: plate rendered from the camera spec and a motion bundle built (panel + references + compiled prompt, DES-39)"]
        spec["forbidden_shortcuts"] = [*spec["forbidden_shortcuts"],
                                       "Writing the V2V prompt by hand instead of compiling it from the spec and bundle-input.json",
                                       "Sending the plate without the shot's reference images unless legacy_no_refs is recorded"]
    if resolved_stage == "QA4" and previs_cuts and project is not None:
        spec["mandatory_commands"] = [*spec["mandatory_commands"], *(
            f"python3 {pre}/scripts/previs_v2v/bundle.py check --project {project_str} --cut {cut} --json" for cut in previs_cuts)]
        spec["exit_gates"] = [*spec["exit_gates"], "motion bundle checks BN01-BN08 pass for every previs_v2v cut"]
    if resolved_stage == "GEN" and previs_cuts and project is not None:
        spec["mandatory_commands"] = [*spec["mandatory_commands"], *(
            f"python3 {pre}/scripts/previs_v2v/pipeline.py --project {project_str} --cut {cut} --stage v2v --json"
            for cut in previs_cuts)]
        spec["exit_gates"] = [*spec["exit_gates"],
                              "previs_v2v cuts: v2v ran only after the user approved the credit estimate; camera QA PASS backed by a visual evidence file (DES-35 PV07) and appearance/leak checks (DES-39 §9)"]
        spec["forbidden_shortcuts"] = [*spec["forbidden_shortcuts"],
                                       "Auto-accepting the Flow upload consent dialog or declaring PASS from automatic metrics alone",
                                       "Applying post-zoom rescale (--stage fix), stripping audio, or color grading inside GEN (moved to P7 Postproduction, DES-85)"]
    if resolved_stage == "P7" and previs_cuts and project is not None:
        post_dir = "video-postproduction-skills"
        spec["mandatory_commands"] = [*spec["mandatory_commands"], *(
            f"python3 {post_dir}/scripts/postproduction.py finish {project_str}/production-ledger.json <CAMERA_ZOOM_FIX_SPEC_JSON>  # DES-85/87 camera_zoom_fix for {cut} (after read-only previs_v2v --stage measure_fix writes 04_board/previs/{cut}/camera_fix.json)"
            for cut in previs_cuts)]
    hybrid_still_cuts = [r["cut"] for r in rows if (r.get("render_mode") or "").strip() == "still_motion"]
    if resolved_stage == "P7" and hybrid_still_cuts and project is not None:
        post_dir = "video-postproduction-skills"
        spec["mandatory_commands"] = [*spec["mandatory_commands"],
                                      f"python3 {post_dir}/scripts/postproduction.py finish {project_str}/production-ledger.json <HYBRID_STILL_SPEC_JSON>  # DES-85 hybrid_still_clip ({len(hybrid_still_cuts)} cut(s))"]

    if inspection and resolved_stage in ("P2", "P6", "P7") and inspection["score_audit"].get("status") != "absent":
        score_files = [item["path"] for item in inspection["score_audit"].get("files", [])]
        if resolved_stage in ("P2", "P6"):
            spec["mandatory_commands"] = [*spec["mandatory_commands"], *(
                f"python3 {pre}/scripts/score_map.py validate --map {project_str}/{rel} --board {project_str}/04_board/index.csv --json"
                for rel in score_files)]
        if resolved_stage == "P6":
            spec["mandatory_commands"] = [*spec["mandatory_commands"], *(
                f"python3 {pre}/scripts/score_map.py compile --map {project_str}/{rel} --board {project_str}/04_board/index.csv --out {project_str}/06_prompt/{Path(rel).name.replace('.map.json', '.compile.json')}"
                for rel in score_files)]
            spec["exit_gates"] = [*spec["exit_gates"],
                                  "DES-59 score compile produced native_clauses/post_deferred_cues/mpr_briefs without score_map validation errors"]
        if resolved_stage == "P7":
            spec["mandatory_commands"] = [*spec["mandatory_commands"],
                                          f"python3 {pre}/scripts/score_map.py audit --project {project_str} --json"]
            spec["exit_gates"] = [*spec["exit_gates"],
                                  "DES-59 score audit reviewed before final music sourcing/mixing"]

    bridge_warnings: list[str] = []
    goal_warnings: list[str] = []
    stage_gap: list[str] = []
    recommended_bridge_stage: str | None = None
    gate = None
    if inspection:
        gate = inspection["gate"]
        bridge_warnings.extend(inspection["audio_path_audit"]["warnings"])
        score_audit = inspection["score_audit"]
        if score_audit.get("status") in ("warn", "blocked"):
            bridge_warnings.append(
                f"score_audit: status={score_audit.get('status')} errors={score_audit.get('errors')} "
                f"warnings={score_audit.get('warnings')} unverified={score_audit.get('unverified')}"
            )
        audit = inspection["audio_path_audit"]
        if (audit.get("audio_path") in ("hybrid", "separate")) or (
            audit.get("audio_path") == "native" and audit.get("recurring_speakers") and audit.get("custom_audio_clone") is False
        ):
            recommended_bridge_stage = "P5B_VOICE"
        detected = inspection["detected_stage"]
        if goal == "pro" and STAGES.index(detected) < STAGES.index("GEN"):
            goal_warnings.append(f"goal='pro' requested while detected_stage='{detected}' (upstream preproduction incomplete)")
        elif goal == "post" and STAGES.index(detected) < STAGES.index("P7"):
            goal_warnings.append(f"goal='post' requested while detected_stage='{detected}' (upstream production incomplete)")
        bridge_warnings.extend(goal_warnings)
        if resolved_stage in STAGES and STAGES.index(resolved_stage) > STAGES.index(detected) and resolved_stage != "S0":
            missing = sorted(k for k, v in inspection["artifacts"].items() if not v)       # False 또는 0(board_cuts=0)
            pending = sorted(k for k, v in inspection["qar_status"].items() if v not in stage_gate.ACCEPT)
            gap = f"requested={resolved_stage} detected={detected} missing={missing} qar_not_passed={pending}"
            stage_gap.append(gap)
            bridge_warnings.append(f"stage_gap: {gap}")
        bridge_warnings.extend(gate["warnings"])
        if gate["orphaned"]:
            bridge_warnings.append(f"orphaned artifacts (later stage without earlier stages complete): {gate['orphaned']}")
        if gate["stale"]:
            bridge_warnings.append(f"stale artifacts: {gate['stale']}")
        if gate["unregistered"]:
            bridge_warnings.append(f"unregistered artifacts: {gate['unregistered']}")

    entry = _route_registry_entry(route)
    if entry is not None and not entry.get("contract_doc"):
        bridge_warnings.append(
            f"route {route} has no contract doc in references/route-registry.json; "
            "the bridge cannot enforce route-specific gates for it"
        )

    story_choice = _story_choice(project) if resolved_stage in ("S0", "P0", "P1") else None
    if story_choice and story_choice["needed"] and resolved_stage == "P1":
        bridge_warnings.append(f"story_choice: {story_choice['mode']} — {story_choice['reason']}")
    strict_findings = _strict_findings(gate, stage_gap, goal_warnings) if gate else []
    direction_gate_result = _direction_gate(project)
    if direction_gate_result:
        errors = [f for f in direction_gate_result["findings"] if f["severity"] == "error"]
        warns = [f for f in direction_gate_result["findings"] if f["severity"] == "warning"]
        if errors:
            strict_findings = sorted(dict.fromkeys([*strict_findings, *[f"{f['code']}: {f['message']}" for f in errors]]))
        if warns:
            bridge_warnings.append(f"direction: {len(warns)} warning(s) ({sorted({f['code'] for f in warns})}); run direction_gate.py for details")
    emotion_action_result = _emotion_action_gate(project)
    if emotion_action_result:
        errors = [f for f in emotion_action_result["findings"] if f["severity"] == "error"]
        warns = [f for f in emotion_action_result["findings"] if f["severity"] == "warning"]
        if errors:
            strict_findings = sorted(dict.fromkeys([*strict_findings, *[f"{f['code']}: {f['message']}" for f in errors]]))
        if warns:
            bridge_warnings.append(f"emotion_action: {len(warns)} warning(s) ({sorted({f['code'] for f in warns})}); run emotion_action_lint.py for details")
    serial_continuity = _serial_continuity(project)
    if serial_continuity:
        for warning in serial_continuity["warnings"]:
            bridge_warnings.append(f"serial: {warning}")
        if serial_continuity["knowledge_review_queue"]:
            bridge_warnings.append(
                f"serial: {serial_continuity['knowledge_review_queue']} knowledge-asymmetry "
                "review candidate(s); human review only, never auto-blocked")
    previs_plan = _previs_plan(project)
    if previs_plan:
        if previs_plan["required_unplanned"]:
            finding = f"previs_required_unplanned: {previs_plan['required_unplanned']} need previs_v2v (M4 complex motion); run apply_previs_plan.py"
            bridge_warnings.append(finding)
            strict_findings = sorted(dict.fromkeys([*strict_findings, finding]))
        if previs_plan["unsupported"]:
            bridge_warnings.append(f"previs_unsupported: {previs_plan['unsupported']} cannot use previs on the selected host/model; use the planned i2v fallback or change host")
        if previs_plan["risk_review"]:
            bridge_warnings.append(f"previs_risk_review: {previs_plan['risk_review']} need a director decision (record accepted_risk or use i2v)")

    if "strict_gate_commands" in spec:
        strict_enabled = _read_gate_strict(project)
        spec["gate_strict"] = strict_enabled
        spec["strict_gate_status"] = "enabled" if strict_enabled else "skipped"
        spec["strict_gate_reason"] = None if strict_enabled else "gate_strict=false"

    _gpr_doc = _read_json(project / "00_brief/GPR.json") if project is not None else None
    _mf_vals = (((_gpr_doc or {}).get("axes") or {}).get("medium_family") or {}).get("values") or []
    _is_anim_3d = route == "R-ANIM-3D" or "anim_3d" in _mf_vals
    _is_anim_2d = (not _is_anim_3d) and (route == "R-ANIM-2D" or "anim_2d" in _mf_vals)
    if _is_anim_3d and resolved_stage in ("P2", "P3", "P4", "P6", "QA4"):
        _ld_stage = {"P2": "p2", "P3": "p3", "P4": "board", "P6": "p6", "QA4": "p6"}[resolved_stage]
        _proj_arg = shlex.quote(str(project)) if project is not None else "<ROOT>"
        _ld_cmd = f"python3 video-preproduction-skills/scripts/anim3d_lookdev.py check --project {_proj_arg} --stage {_ld_stage} --json"
        if _ld_cmd not in spec["mandatory_commands"]:
            spec["mandatory_commands"] = [*spec["mandatory_commands"], _ld_cmd]
        if project is not None and resolved_stage in ("P2", "P3", "P4", "P6", "QA4"):
            import anim3d_lookdev as _a3d  # noqa: PLC0415
            _ares = _a3d.check_project(project, stage=_ld_stage)
            for _af in _ares.get("findings") or []:
                if _af.get("severity") == "error":
                    strict_findings = sorted(dict.fromkeys([*strict_findings, f"{_af['code']}: {_af['message']}"]))
    elif _is_anim_2d and resolved_stage in ("P2", "P3", "P4", "P6", "QA4"):
        _bd_stage = {"P2": "p2", "P3": "p3", "P4": "board", "P6": "p6", "QA4": "p6"}[resolved_stage]
        _proj_arg = shlex.quote(str(project)) if project is not None else "<ROOT>"
        _bd_cmd = f"python3 video-preproduction-skills/scripts/anim2d_bible.py check --project {_proj_arg} --stage {_bd_stage} --json"
        if _bd_cmd not in spec["mandatory_commands"]:
            spec["mandatory_commands"] = [*spec["mandatory_commands"], _bd_cmd]
        if project is not None and resolved_stage in ("P2", "P3", "P4", "P6", "QA4"):
            import anim2d_bible as _a2d  # noqa: PLC0415
            _bres = _a2d.check_project(project, stage=_bd_stage)
            for _bf in _bres.get("findings") or []:
                if _bf.get("severity") == "error":
                    strict_findings = sorted(dict.fromkeys([*strict_findings, f"{_bf['code']}: {_bf['message']}"]))
    if gate and gate.get("route") in ("R-ANIMATIC", "R-STILLS", "R-WEBTOON-SHORTS") and resolved_stage == "QA-A":
        spec["next_stage"] = "P7"

    return {
        "stage": resolved_stage,
        "goal": goal,
        "is_drama": is_drama,
        "is_pov_mastery": is_pov_mastery,
        "is_hist_storybook": is_hist_storybook,
        "rhythm_profile": rhythm_profile,
        "route": route,
        "preprod_mode": preprod_mode,
        "autonomy_mode": autonomy_mode,
        "medium_gap": bool((entry or {}).get("status") == "draft"),
        "production_tier": inspection["production_tier"] if inspection else "unknown",
        "recommended_bridge_stage": recommended_bridge_stage,
        "project": str(project) if project is not None else None,
        "inspection": (
            {
                "detected_stage": inspection["detected_stage"],
                "artifacts": inspection["artifacts"],
                "qar_status": inspection["qar_status"],
                "audio_path_audit": inspection["audio_path_audit"],
                "score_audit": inspection["score_audit"],
            }
            if inspection
            else None
        ),
        "gate": _gate_summary(gate) if gate else None,
        "previs_candidates": _previs_candidates(project),   # kept for compatibility; superseded by previs_plan (DES-60)
        "previs_plan": previs_plan,
        "direction_gate": direction_gate_result,
        "emotion_action": emotion_action_result,
        "serial_continuity": serial_continuity,
        "target_emotion": _target_emotion(project),
        "short_structure": _short_structure(project),
        "relationship_dynamics": _relationship_dynamics(project),
        "direction_comparison": _direction_comparison(project),
        "outcome_ledger": _outcome_ledger(project),
        "strict_findings": strict_findings,
        "bridge_warnings": bridge_warnings,
        "stage_gap": stage_gap,
        **({"story_choice": story_choice} if story_choice is not None else {}),
        **({"risk_prefill": _risk_prefill(project)} if resolved_stage in ("S0", "P0") and project is not None else {}),
        **({"look_pick": _look_pick(project, route)} if resolved_stage == "P2" and project is not None else {}),
        **({"directing_preview": _directing_preview(project)} if resolved_stage in ("QA-A", "QA4") and project is not None else {}),
        **({"story_summary": _story_summary(project)} if resolved_stage == "QA1" and project is not None else {}),
        **spec,
    }


def _story_backfill_needed(project: Path) -> list[str]:
    """DES-71 §2.6: return missing story_core/beat-function items when story_contract == 2."""
    import story_doc  # noqa: PLC0415
    docs = story_doc.load_story(project)
    core = docs.story_core if isinstance(docs.story_core, dict) else None
    plt_text = (docs.plt_path.read_text(encoding="utf-8", errors="replace")
                if docs.plt_path and docs.plt_path.is_file() else "")
    has_plt_contract2 = bool(re.search(r"story_contract\s*:\s*2\b", plt_text))
    if not ((core and core.get("story_contract") == 2) or has_plt_contract2):
        return []
    missing: list[str] = []
    if core is None or not any(str(core.get(k) or "").strip() for k in ("protagonist", "want", "central_conflict")):
        missing.append("story_core")
    if docs.beats and any(not str(b.fields.get("function") or "").strip() for b in docs.beats):
        missing.append("beat.function")
    return missing


def _resume_story_line(project: Path, gate: dict[str, Any]) -> str | None:
    """DES-71 §2.6: one-line story summary for --resume when story artifacts exist."""
    import story_doc  # noqa: PLC0415
    pitches_path = project / "00_brief" / "story-pitches.json"
    docs = story_doc.load_story(project)
    if not (pitches_path.is_file() or docs.syn_path or docs.plt_path or docs.scr_path):
        return None
    pitch_label = "미선택"
    pitches = _read_json(pitches_path)
    if isinstance(pitches, dict):
        sel = pitches.get("selection")
        if isinstance(sel, dict) and sel.get("option"):
            pitch_label = f"확정({sel['option']})"
    warn_count = 0
    try:
        import story_lint  # noqa: PLC0415
        rep = story_lint.lint(project)
        warn_count = sum(1 for f in rep.get("findings", []) if f.get("severity") in ("warning", "error"))
    except Exception:  # noqa: BLE001
        warn_count = 0
    logic_label = "해당 없음"
    if (project / "story-logic.json").is_file():
        try:
            import story_logic  # noqa: PLC0415
            res = story_logic.check(project, stage="lite")
            items = res.get("findings", []) if isinstance(res, dict) else res
            errs = sum(1 for f in items if f.get("severity") == "error")
            logic_label = "PASS" if errs == 0 else f"FAIL({errs} error)"
        except Exception:  # noqa: BLE001
            logic_label = "오류"
    qa1_status = ((gate.get("qar") or {}).get("QAR-1") or {}).get("status", "missing")
    return f"이야기: {pitch_label} / 구조 경고 {warn_count}건 / 논리 검수(QA-LOGIC) {logic_label} / QA1 {qa1_status}"


def _resume_visual_line(project: Path) -> str | None:
    """DES-73 §4: one-line visual summary for --resume when look/visual-progression artifacts exist."""
    look_path = project / "02_bible" / "look" / "look-frames.json"
    board_path = project / "04_board" / "index.csv"
    import visual_progression_check as vp  # noqa: PLC0415
    prog, _ = vp.load_progression(project)
    has_contract = bool(isinstance(prog, dict) and prog.get("visual_contract") == 1)
    if not (look_path.is_file() or has_contract):
        return None
    look_label = "미선택"
    look_data = _read_json(look_path)
    if isinstance(look_data, dict):
        sel = look_data.get("selection")
        if isinstance(sel, dict) and sel.get("option"):
            look_label = f"{sel['option']} 선택"
    vp_count = 0
    try:
        stage = "board" if board_path.is_file() else "dnt"
        vp_count = sum(1 for f in vp.check(project, stage=stage) if f.get("severity") in ("warning", "error"))
    except Exception:  # noqa: BLE001
        vp_count = 0
    tr_count = 0
    if board_path.is_file():
        try:
            import transition_grammar_check as tg  # noqa: PLC0415
            tr_count = sum(1 for f in tg.check_board(project) if f.get("severity") in ("warning", "error"))
        except Exception:  # noqa: BLE001
            tr_count = 0
    return f"룩: {look_label} / 시각 진행 경고 {vp_count} / 전환 경고 {tr_count}"


# ---------------------------------------------------------------- plan (DES-36 §8.4, read-only)
def build_plan(*, project: Path, goal: str, endpoint: str, genre: str | None) -> dict[str, Any]:
    gate = stage_gate.evaluate(project, goal=goal, endpoint=endpoint)
    direct = _detect_direct_route(project, gate["route"])
    if direct:
        project_str = shlex.quote(str(project))
        spec = dict(_stage_spec("S0", project_str, False))
        _apply_direct_route_spec(spec, direct, project, project_str)
        return {
            "project": str(project),
            "route": direct,
            "direct_route": True,
            "current": None,
            "pre_complete": True,
            "plan": [{
                "stage": "DIRECT",
                "status": "todo",
                "owner": spec["phase_owner"],
                "read": spec["mandatory_read_skills"],
                "commands": spec["mandatory_commands"],
                "exit_gates": spec["exit_gates"],
                "missing": [],
                "problems": [],
            }],
            "stops": [],
            "warnings": [],
        }
    header = _read_json(project / "04_board/index-header.json")
    rows = _load_board_rows(project / "04_board/index.csv")
    is_drama = _detect_is_drama(genre, project, header, rows)
    pov = _detect_is_pov_mastery(genre, project, header)
    hist = _detect_is_hist_storybook(genre, project, header)
    is_ad = _detect_is_ad(project)
    if is_ad:
        is_drama = False
    rhythm_profile = resolve_rhythm_profile(genre, project, header, rows, is_ad=is_ad, is_drama=is_drama)
    if rhythm_profile == "historical_storybook":
        hist = True
    elif rhythm_profile == "pov_mastery":
        pov = True
    project_str = shlex.quote(str(project))
    steps: list[dict[str, Any]] = []
    stops: list[dict[str, str]] = []
    current = gate["current"]
    if current is not None:
        start = stage_gate.PRE_STAGES.index(current)
        for st in stage_gate.PRE_STAGES[start:]:
            e = gate["stages"][st]
            if not e["required"]:
                continue
            spec = _with_medium_contract(dict(_stage_spec(st, project_str, is_drama, is_pov_mastery=pov, is_hist_storybook=hist, is_ad=is_ad, rhythm_profile=rhythm_profile, is_serial=_is_serial(project), is_logic=_uses_story_logic(project))), gate["route"])
            _mf_p = (((_read_json(project / "00_brief/GPR.json") or {}).get("axes") or {}).get("medium_family") or {}).get("values") or []
            if st in ("P2", "P3", "P4", "P6", "QA4"):
                _st_arg = {"P2": "p2", "P3": "p3", "P4": "board", "P6": "p6", "QA4": "p6"}[st]
                if gate["route"] == "R-ANIM-3D" or "anim_3d" in _mf_p:
                    spec["mandatory_commands"] = [*spec["mandatory_commands"], f"python3 video-preproduction-skills/scripts/anim3d_lookdev.py check --project {project_str} --stage {_st_arg} --json"]
                elif gate["route"] == "R-ANIM-2D" or "anim_2d" in _mf_p:
                    spec["mandatory_commands"] = [*spec["mandatory_commands"], f"python3 video-preproduction-skills/scripts/anim2d_bible.py check --project {project_str} --stage {_st_arg} --json"]
            unregistered = [Path(f).stem for f in e["found"] if f"unregistered: {Path(f).stem}" in e["problems"]]
            step = {
                "stage": st,
                "status": "complete" if e["exit"] else ("revalidate" if e["found"] else "todo"),
                "owner": spec["phase_owner"],
                "read": spec["mandatory_read_skills"],
                "commands": spec["mandatory_commands"],
                "exit_gates": spec["exit_gates"],
                "missing": e["missing"],
                "problems": e["problems"],
            }
            if e["found"] and st != current and st in stage_gate.PRE_STAGES and gate["orphaned"]:
                step["revalidate"] = [f for f in e["found"] if f in gate["orphaned"]]
            if unregistered:
                step["register_candidates"] = [f for f in e["found"] if Path(f).stem in unregistered]
            steps.append(step)
            if st == "P5":
                stops.append({"stage": st, "reason": "AP-IMG: paid image generation needs an estimated-credit notice and approval (DES-36 §8.3); free codex-imagen path needs none"})
            if st == "P5B_VOICE":
                stops.append({"stage": st, "reason": "AP-AUD: paid TTS/voice clone needs an estimated-credit notice, approval and REF-*-rights"})
            if st == "ANIM":
                anim = animatic_gate.evaluate(project)
                if anim.get("revise_cuts"):
                    targets = anim.get("revise_targets") or {}
                    detail = ", ".join(f"{c}->{targets.get(c, '?')}" for c in sorted(anim["revise_cuts"]))
                    stops.append({"stage": st, "reason": f"animatic revise cuts ({detail}): fix upstream (STB/index/hold->P4, CNT->P3, panel/camera->P5, timing->P5B_VOICE or P4) then rebuild/pack/record"})
            if st == "P0" and any("ready=false" in p for p in e["problems"]):
                stops.append({"stage": st, "reason": "genre_dir ready=false: answer the pending genre question before P1"})
            if st == "P0" and "BRF" in e["missing"] and not (project / "00_brief").is_dir():
                stops.append({"stage": st, "reason": "no topic/purpose yet: the user must supply it (S0b card suggestion may help)"})
            qa = gate["qar"].get(stage_gate.GATE_STAGES.get(st, ""), None)
            if qa and qa["status"] == "blocked":
                stops.append({"stage": st, "reason": f"{stage_gate.GATE_STAGES[st]} blocked (rights/safety): user decision needed"})
    backfill = _story_backfill_needed(project)
    if backfill:
        p1_step = next((s for s in steps if s.get("stage") == "P1"), None)
        lint_cmd = f"python3 {ROOT / 'video-preproduction-skills/scripts/story_lint.py'} --project {project_str} --json"
        if p1_step is not None:
            if "P1 보충: story_core/비트 필드" not in p1_step["problems"]:
                p1_step["problems"].append("P1 보충: story_core/비트 필드")
            if not any("story_lint.py" in c for c in p1_step["commands"]):
                p1_step["commands"].append(lint_cmd)
        else:
            p1_spec = _with_medium_contract(dict(_stage_spec("P1", project_str, is_drama, is_pov_mastery=pov, is_hist_storybook=hist, is_ad=is_ad, rhythm_profile=rhythm_profile, is_serial=_is_serial(project), is_logic=_uses_story_logic(project))), gate["route"])
            steps.insert(0, {
                "stage": "P1",
                "label": "P1 보충: story_core/비트 필드",
                "status": "revalidate",
                "owner": p1_spec["phase_owner"],
                "read": p1_spec["mandatory_read_skills"],
                "commands": [lint_cmd],
                "exit_gates": ["SYN story_core·PLT 비트 function 보충"],
                "missing": backfill,
                "problems": ["P1 보충: story_core/비트 필드"],
            })
    entry = None
    if endpoint not in ("text", "script") and not gate["pipeline_exempt"]:
        entry = {
            "after": "pre_complete",
            "requires": "estimated credit notice and user approval (DES-36 §8.3), then production",
            "command": f"python3 scripts/project_pre_to_pro.py --project {project_str} --json",
        }
    plan: dict[str, Any] = {
        "project": str(project),
        "goal": goal,
        "endpoint": endpoint,
        "preprod_mode": gate.get("preprod_mode", "standard"),
        "current": current,
        "pre_complete": gate["pre_complete"],
        "reuse": gate["reuse"],
        "orphaned": gate["orphaned"],
        "stale": gate["stale"],
        "unregistered": gate["unregistered"],
        "plan": steps,
        "stops": stops,
        "entry": entry,
        "warnings": gate["warnings"],
        "serial_continuity": _serial_continuity(project),
        "credit_gates": credit_gate.gate_badges(project),  # P5 AP-IMG/AP-AUD/AP-VID badges
        "tone_refs": _tone_refs_badge(project),  # round 15 warning badge (not a gate)
    }
    if plan["tone_refs"] and plan["tone_refs"].get("warnings"):
        plan["warnings"].append(
            f"tone_refs: {plan['tone_refs']['warnings']} warning(s) {plan['tone_refs']['codes']} "
            "(tone_refs_check.py check --brf 00_brief/BRF.md)")
    if goal in ("pro", "post") and current is not None:
        plan["request_scope"] = {
            "status": "blocked_G0",
            "message": f"goal={goal} requested but preproduction is incomplete (current={current}); no preproduction is created without the user widening the scope",
            "ask": "범위를 '보충 후 진행'으로 넓힐까요? (프리프로덕션을 위 계획대로 보충한 뒤 진행)",
        }
    return plan


# ---------------------------------------------------------------- resume (round 14, read-only aggregate)
# Aggregation only: this surface never passes a gate and creates no new state
# file (the optional .resume-session.json marker is the single opt-in write).
# The judgement canon stays in stage_gate / credit_gate / each subsystem.
RESUME_NOTICE_KO = (
    "집계일 뿐 정본이 아닙니다. 판정 정본은 각 게이트(stage_gate·credit_gate 등)이며, "
    "--resume 자체는 아무것도 통과시키지 않습니다."
)
RESUME_SESSION_NAME = ".resume-session.json"
RESUME_SESSION_RECENT_S = 30 * 60
RESUME_SCAN_FILE_CAP = 5000
RESUME_CHANGED_CAP = 50
RESUME_RECENT_CANDIDATE_CAP = 200
RESUME_RECENT_DEPTH = 2
MODEL_FACTS_EXPIRY_WARN_DAYS = 3

STAGE_LABEL_KO = {
    "S0": "요청·방향 확정", "P0": "기획·브리프", "P1": "이야기·대본", "QA1": "대본 검수",
    "P2": "세계관·캐릭터 설계", "DNT": "연출 노트", "P3": "콘티", "P4": "컷 보드",
    "QA2": "보드 검수", "P5": "패널·시트 이미지", "QA3": "시트 검수",
    "P5B_VOICE": "음성 고정", "ANIM": "가편집(애니매틱)", "QA-A": "가편집 검수",
    "P6": "생성 프롬프트", "QA4": "생성 전 최종 검수", "GEN": "영상 생성",
    "QA5": "테이크 검수·인계", "P7": "후반 작업", "QAF": "최종 검수·납품",
}
STAGE_NEXT_ACTION_KO = {
    "S0": "요청 범위와 방향(목적·주체·제약)을 확정하세요.",
    "P0": "브리프(BRF/BMK/BOR)를 등록하고 00_brief/index.json ready=true로 만드세요.",
    "P1": "로그라인·플롯·대본(SYN/PLT/SCR)을 완성해 index_lint --stage script를 통과시키세요.",
    "QA1": "QAR-1 검수를 받아 PASS를 기록하고 대본을 잠그세요.",
    "P2": "세계관·캐릭터·의상 설계를 등록하세요.",
    "DNT": "연출 노트를 확정하세요.",
    "P3": "콘티를 완성하세요.",
    "P4": "컷 보드(04_board/index.csv)를 완성하세요.",
    "QA2": "QAR-2 검수를 받아 PASS를 기록하세요.",
    "P5": "패널·시트 이미지를 만들고 원장에 등록하세요(유료 생성은 크레딧 승인 먼저).",
    "QA3": "QAR-3 검수를 받아 PASS를 기록하세요.",
    "P5B_VOICE": "화자 음성을 고정하고 voice-manifest를 등록하세요(유료 TTS/클론은 크레딧 승인 먼저).",
    "ANIM": "가편집본을 빌드해 흐름·리듬을 확인하세요.",
    "QA-A": "가편집 검수(QAR-A)를 기록하세요.",
    "P6": "생성 프롬프트를 컴파일하고 동결하세요.",
    "QA4": "QAR-4 검수를 받아 프리프로덕션을 완료하세요.",
    "GEN": "크레딧 승인 후 production 원장을 초기화하고 컷 생성을 제출하세요.",
    "QA5": "테이크를 검수·선정하고 G5 인계를 만드세요.",
    "P7": "후반 작업(편집·사운드·자막)을 진행해 최종본을 만드세요.",
    "QAF": "최종본을 직접 보고 들어 확인한 뒤 납품하세요.",
}
_DIRECTION_AXES_KO = {
    "purpose": ("① 목적·플랫폼·타깃", "P0"),
    "reference": ("② 레퍼런스 영상/링크/분위기", "P0"),
    "format_style": ("③ 포맷·장르·화풍", "P2"),
    "subject_message": ("④ 핵심 주체·스토리·메시지", "P0"),
    "length_rhythm": ("⑤ 길이·호흡·카메라 무드", "P3"),
    "sound_subtitle": ("⑥ 사운드·대사·자막 크기", "P5B_VOICE"),
    "constraints_endpoint": ("⑦ 제약·금지사항·종료점", "P0"),
}
_RESUME_KNOWN_JSON = (
    "ledger.json", "production-ledger.json", "production-state-v1.json",
    "00_brief/index.json", "00_brief/direction-brief.json", "00_brief/GPR.json",
    "04_board/index-header.json", "publish-package.json",
    "09_delivery/manifest.json", "09_delivery/delivery_manifest.json",
    RESUME_SESSION_NAME,
)


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat(timespec="seconds")


def _parse_iso(value: Any) -> float | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def _rel(project: Path, path: Path) -> str:
    try:
        return str(path.relative_to(project))
    except ValueError:
        return str(path)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _unknown_attempts(project: Path) -> list[dict[str, Any]]:
    """Attempts whose submission outcome is unknown — resubmission would risk double billing."""
    out: list[dict[str, Any]] = []
    for rel in ("production-ledger.json", "production-state-v1.json"):
        data = _read_json(project / rel)
        if not data:
            continue
        namespaces = [data.get("production"), data] if isinstance(data.get("production"), dict) else [data]
        for ns in namespaces:
            attempts = ns.get("attempts") if isinstance(ns, dict) else None
            if not isinstance(attempts, list):
                continue
            for attempt in attempts:
                if not isinstance(attempt, dict):
                    continue
                phase = str(attempt.get("phase") or attempt.get("status") or "").strip().lower()
                if phase not in ("unknown", "unknown_outcome"):
                    continue
                prepared = attempt.get("prepared") if isinstance(attempt.get("prepared"), dict) else {}
                out.append({
                    "attempt_id": attempt.get("id") or attempt.get("attempt_id"),
                    "job_id": attempt.get("job_id"),
                    "clip_id": prepared.get("clip_id") or attempt.get("clip_id"),
                    "phase": phase,
                    "source": rel,
                })
    # The same attempt may be mirrored in both files; keep one row per identity.
    seen: set[tuple[Any, Any]] = set()
    deduped: list[dict[str, Any]] = []
    for row in out:
        key = (row["attempt_id"], row["job_id"])
        if key in seen and key != (None, None):
            continue
        seen.add(key)
        deduped.append(row)
    return deduped


def _corrupt_json_hazards(project: Path, extra_rels: list[str]) -> list[dict[str, Any]]:
    hazards: list[dict[str, Any]] = []
    for rel in dict.fromkeys([*_RESUME_KNOWN_JSON, *extra_rels]):
        _data, status = _read_json_status(project / rel)
        if status == "corrupt":
            hazards.append({
                "kind": "corrupt_json", "severity": "high", "path": rel,
                "message_ko": f"{rel} 파일이 손상돼 읽을 수 없습니다(없는 파일이 아닙니다). "
                              "백업/원본에서 복구하거나 손상 원인을 확인하기 전에는 진행하지 마세요.",
            })
    return hazards


def _publish_stale_hazard(project: Path) -> dict[str, Any] | None:
    package = _read_json(project / "publish-package.json")
    if not package:
        return None
    stale: list[dict[str, Any]] = []
    for field in ("video", "thumbnail", "subtitles", "cue_sheet"):
        entry = package.get(field)
        if not isinstance(entry, dict) or not entry.get("path"):
            continue
        raw = str(entry["path"])
        target = (project / raw).resolve()
        if not target.is_relative_to(project.resolve()):
            stale.append({"field": field, "path": raw, "reason": "outside_project"})
            continue
        if entry.get("missing") or not target.is_file():
            stale.append({"field": field, "path": raw, "reason": "missing"})
            continue
        pinned = entry.get("sha256")
        if pinned and _sha256_file(target) != pinned:
            stale.append({"field": field, "path": raw, "reason": "sha256_mismatch"})
    if not stale:
        return None
    return {
        "kind": "publish_stale", "severity": "medium", "stale": stale,
        "message_ko": "게시 패키지(publish-package.json)를 만든 뒤 파일이 바뀌었거나 사라졌습니다. "
                      "게시 전에 패키지를 다시 만드세요.",
    }


def _model_facts_hazards(project: Path, header: dict[str, Any] | None, *, today: date | None = None) -> list[dict[str, Any]]:
    rels: list[str] = []
    ref = (header or {}).get("model_facts_ref")
    if isinstance(ref, str) and ref.strip():
        rels.append(ref.strip())
    rels += ["06_prompt/model-facts.json", "00_brief/model-facts.json", "model-facts.json"]
    path = next((project / rel for rel in dict.fromkeys(rels) if (project / rel).is_file()), None)
    if path is None:
        return []
    data = _read_json(path)
    if not data or not isinstance(data.get("facts"), dict):
        return []  # corrupt is reported by _corrupt_json_hazards via extra_rels
    today = today or date.today()
    try:
        ttl = int(data.get("ttl_days", 30))
    except (TypeError, ValueError):
        ttl = 30
    expiring: list[dict[str, Any]] = []
    for name, fact in sorted(data["facts"].items()):
        if not isinstance(fact, dict) or fact.get("status") != "verified":
            continue
        try:
            verified_at = date.fromisoformat(str(fact.get("verified_at")))
        except ValueError:
            continue
        expires_in = ttl - (today - verified_at).days
        if expires_in <= MODEL_FACTS_EXPIRY_WARN_DAYS:
            expiring.append({"fact": name, "verified_at": str(fact.get("verified_at")),
                             "expires_in_days": expires_in, "expired": expires_in < 0})
    if not expiring:
        return []
    return [{
        "kind": "model_facts_expiring", "severity": "medium", "path": _rel(project, path),
        "ttl_days": ttl, "facts": expiring,
        "message_ko": "모델 사실(model-facts) 검증이 만료됐거나 곧 만료됩니다. 제출 전에 재검증하세요.",
    }]


def _session_marker(project: Path) -> dict[str, Any] | None:
    return _read_json(project / RESUME_SESSION_NAME)


def _concurrent_session_hazard(project: Path, *, now_ts: float, session_id: str | None) -> dict[str, Any] | None:
    marker = _session_marker(project)
    if not marker:
        return None
    marked_ts = _parse_iso(marker.get("marked_at"))
    if marked_ts is None or now_ts - marked_ts > RESUME_SESSION_RECENT_S or marked_ts > now_ts + 300:
        return None
    if session_id and marker.get("session_id") == session_id:
        return None
    return {
        "kind": "concurrent_session", "severity": "medium",
        "session_id": marker.get("session_id"), "host": marker.get("host"),
        "marked_at": marker.get("marked_at"),
        "message_ko": "최근 30분 안에 다른 세션이 이 프로젝트를 재개 표시했습니다. "
                      "동시에 작업 중일 수 있으니 원장 경합에 주의하세요(강제 잠금은 없습니다).",
    }


def _mark_session(project: Path, *, session_id: str | None, goal: str, now_ts: float) -> dict[str, Any]:
    marker = {
        "session_id": session_id or f"{socket.gethostname()}-{os.getpid()}",
        "host": socket.gethostname(),
        "marked_at": _iso(now_ts),
        "goal": goal,
        "note": "resume session marker only; not a lock",
    }
    (project / RESUME_SESSION_NAME).write_text(
        json.dumps(marker, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return marker


def _scan_activity(project: Path, *, since_ts: float | None) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """mtime hints only — hash-based stale judgement stays the canon."""
    newest: tuple[float, str] | None = None
    changed: list[tuple[float, str]] = []
    scanned = 0
    truncated = False
    for path in project.rglob("*"):
        if scanned >= RESUME_SCAN_FILE_CAP:
            truncated = True
            break
        parts = path.relative_to(project).parts
        if any(p in (".git", "__pycache__") for p in parts) or path.name == RESUME_SESSION_NAME:
            continue
        try:
            if not path.is_file():
                continue
            mtime = path.stat().st_mtime
        except OSError:
            continue
        scanned += 1
        rel = str(path.relative_to(project))
        if newest is None or mtime > newest[0]:
            newest = (mtime, rel)
        if since_ts is not None and mtime > since_ts:
            changed.append((mtime, rel))
    last_activity = None
    if newest is not None:
        last_activity = {"at": _iso(newest[0]), "path": newest[1],
                         "basis": "mtime_hint", "hint_ko": "mtime 기준 힌트입니다(복사·동기화로 달라질 수 있음)."}
    changed.sort(reverse=True)
    changed_since = {
        "since": _iso(since_ts) if since_ts is not None else None,
        "basis": "mtime_hint",
        "hint_ko": "mtime 기준 힌트입니다. stale 판정 정본은 해시 대조입니다.",
        "files": [{"path": rel, "modified_at": _iso(mtime)} for mtime, rel in changed[:RESUME_CHANGED_CAP]],
        "count": len(changed),
        "truncated": truncated or len(changed) > RESUME_CHANGED_CAP,
        "scan_truncated": truncated,
    }
    return last_activity, changed_since


def _pending_decisions(project: Path, plan: dict[str, Any], gate: dict[str, Any],
                       inspection: dict[str, Any]) -> list[dict[str, Any]]:
    decisions: list[dict[str, Any]] = []

    def add(kind: str, question_ko: str, options: list[str], blocks_stage: str | None) -> None:
        row = {"kind": kind, "question_ko": question_ko, "options": options, "blocks_stage": blocks_stage}
        if row not in decisions:
            decisions.append(row)

    # Only stops at the current stage are decisions now; later AP-IMG/AP-AUD
    # stops in the plan become pending when that stage is reached.
    current_stage = gate.get("current") or inspection.get("detected_stage")
    for stop in plan.get("stops", []):
        if stop.get("stage") != current_stage:
            continue
        reason = str(stop.get("reason") or "")
        stage = stop.get("stage")
        if reason.startswith(("AP-IMG", "AP-AUD")):
            add("credit_approval",
                f"{reason.split(':')[0]} 유료 실행의 예상 크레딧을 승인하시겠습니까?",
                ["승인", "무료 경로로 진행", "보류"], stage)
        elif "blocked" in reason:
            add("qar_blocked", f"{stage} 검수가 권리/안전 사유로 막혀 있습니다. 어떻게 처리하시겠습니까?",
                ["사유 해소 후 재검수", "범위 축소", "보류"], stage)
        elif "animatic revise" in reason:
            add("animatic_revise", "가편집에서 수정 지목된 컷을 상류에서 고치시겠습니까?",
                ["수정 후 재빌드", "사유 기록하고 진행", "보류"], stage)
        elif "ready=false" in reason:
            add("genre_question", "장르 방향 질문에 답해 주세요.", ["답변", "알아서 위임"], stage)
        elif "no topic" in reason:
            add("topic", "만들 주제·목적을 알려 주세요.", ["주제 입력", "카드 제안 받기"], stage)
        else:
            add("stop", reason, ["진행", "보류"], stage)

    brief = _read_json(project / "00_brief/direction-brief.json")
    if brief and isinstance(brief.get("axes"), dict):
        for axis_id, (label_ko, blocks) in _DIRECTION_AXES_KO.items():
            axis = brief["axes"].get(axis_id)
            decided = (isinstance(axis, dict)
                       and axis.get("source") in ("explicit", "choice", "delegated")
                       and str(axis.get("value") or "").strip())
            if not decided:
                add("direction_open_axis", f"방향 축 {label_ko}을(를) 어떻게 정하시겠습니까?",
                    ["직접 정하기", "알아서 위임"], blocks)

    header = inspection.get("header") or {}
    rows = inspection.get("rows") or []
    has_dialogue = any((r.get("dialogue") or "").strip() and not (r.get("dialogue") or "").startswith("none")
                       for r in rows)
    audio_path = header.get("audio_path")
    if has_dialogue and (audio_path is None or str(audio_path).strip().lower() in ("", "undecided", "tbd", "unknown")):
        add("voice_undecided", "대사 음성 경로를 어떻게 정하시겠습니까?",
            ["native(모델 음성)", "hybrid(고정 음성+네이티브 효과음)", "separate(별도 음성 고정)"],
            "P5B_VOICE")

    for qar_id, entry in sorted((gate.get("qar") or {}).items()):
        if isinstance(entry, dict) and entry.get("status") == "blocked":
            stage = next((s for s, q in stage_gate.GATE_STAGES.items() if q == qar_id), None)
            add("qar_blocked", f"{qar_id} 검수가 권리/안전 사유로 막혀 있습니다. 어떻게 처리하시겠습니까?",
                ["사유 해소 후 재검수", "범위 축소", "보류"], stage)
    return decisions


def build_resume(*, project: Path, goal: str = "final", endpoint: str = "full",
                 genre: str | None = None, mark_session: bool = False,
                 session_id: str | None = None, changed_since: str | None = None,
                 now_ts: float | None = None, today: date | None = None) -> dict[str, Any]:
    """Read-only resume aggregate (round 14). No new state; optional session marker only."""
    project = project.resolve()
    now_ts = time.time() if now_ts is None else now_ts
    inspection = inspect_project(project, goal=goal, endpoint=endpoint)
    gate = inspection["gate"]
    plan = build_plan(project=project, goal=goal, endpoint=endpoint, genre=genre)
    detected = inspection["detected_stage"]
    header = inspection.get("header")

    # Hazards first: unknown/corrupt pin the next action to resolving them.
    hazards: list[dict[str, Any]] = []
    unknown = _unknown_attempts(project)
    if unknown:
        hazards.append({
            "kind": "unknown_attempt", "severity": "high", "count": len(unknown),
            "job_ids": [row["job_id"] for row in unknown],
            "attempts": unknown,
            "message_ko": f"제출 여부가 불명인 생성 시도 {len(unknown)}건이 있습니다. "
                          "재제출 금지 — 공급자 이력과 먼저 대조하세요(중복 과금 위험).",
        })
    extra_json: list[str] = []
    ref = (header or {}).get("model_facts_ref")
    if isinstance(ref, str) and ref.strip():
        extra_json.append(ref.strip())
    hazards.extend(_corrupt_json_hazards(project, extra_json))
    publish_hazard = _publish_stale_hazard(project)
    if publish_hazard:
        hazards.append(publish_hazard)
    hazards.extend(_model_facts_hazards(project, header, today=today))
    concurrent = _concurrent_session_hazard(project, now_ts=now_ts, session_id=session_id)
    if concurrent:
        hazards.append(concurrent)

    pending = _pending_decisions(project, plan, gate, inspection)

    marker = _session_marker(project)
    since_ts = _parse_iso(changed_since) if changed_since else (
        _parse_iso(marker.get("marked_at")) if marker else None)
    last_activity, changed = _scan_activity(project, since_ts=since_ts)
    changed["basis"] = "mtime_hint"
    changed["since_basis"] = "argument" if changed_since else ("session_marker" if marker and since_ts else None)

    if detected in STAGES:
        done, total = STAGES.index(detected), len(STAGES)
        label_ko = STAGE_LABEL_KO.get(detected, detected)
    else:
        done, total, label_ko = 0, len(STAGES), str(detected)

    blocking_kinds = [h["kind"] for h in hazards if h["kind"] in ("unknown_attempt", "corrupt_json")]
    if "unknown_attempt" in blocking_kinds:
        next_action = ("제출 불명 시도부터 공급자 이력과 대조하세요. 재제출하면 중복 과금될 수 있어 "
                       "생성 진행을 제안하지 않습니다.")
        if "corrupt_json" in blocking_kinds:
            next_action += " 손상된 JSON 파일도 함께 복구해야 합니다."
    elif "corrupt_json" in blocking_kinds:
        paths = ", ".join(h["path"] for h in hazards if h["kind"] == "corrupt_json")
        next_action = f"손상된 JSON({paths})을 복구하세요. 없는 파일이 아니므로 새로 만들면 기록이 사라집니다."
    elif pending:
        next_action = f"결정 대기 {len(pending)}건 중 첫 번째를 정해 주세요: {pending[0]['question_ko']}"
    elif plan.get("direct_route"):
        next_action = "직행 경로의 다음 명령을 실행하세요(--plan의 commands 참조)."
    else:
        next_action = STAGE_NEXT_ACTION_KO.get(detected, f"{detected} 단계를 진행하세요.")
        current = gate.get("current")
        entry = (gate.get("stages") or {}).get(current or "", {})
        missing = entry.get("missing") or []
        if current == detected and missing:
            next_action += f" (부족: {', '.join(str(m) for m in missing[:5])})"

    try:
        credit_gates = credit_gate.gate_badges(project)
    except Exception:  # noqa: BLE001 - aggregate must not die on one subsystem
        credit_gates = {}

    result: dict[str, Any] = {
        "project": str(project),
        "aggregate_only": True,
        "authoritative": False,
        "notice_ko": RESUME_NOTICE_KO,
        "detected_stage": detected,
        "pre_complete": gate["pre_complete"],
        "progress": {"done": done, "total": total, "label_ko": label_ko},
        "next_one_action_ko": next_action,
        "pending_decisions": pending,
        "hazards": hazards,
        "approvals": {"credit_gates": credit_gates},
        "tone_refs": _tone_refs_badge(project),
        "story_summary_line": _resume_story_line(project, gate),
        "visual_summary_line": _resume_visual_line(project),
        "consistency_line": _resume_consistency_line(project),
        "stale": gate["stale"],
        "orphaned": gate["orphaned"],
        "unregistered": gate["unregistered"],
        "last_activity": last_activity,
        "changed_since": changed,
        "session": {"marker": marker, "marked": False},
    }
    if mark_session:
        result["session"] = {"marker": _mark_session(project, session_id=session_id, goal=goal, now_ts=now_ts),
                             "marked": True}
    return result


def _is_project_dir(path: Path) -> bool:
    return any((path / marker).exists() for marker in (
        "ledger.json", "production-ledger.json", "00_brief", "04_board", "direction-brief.json"))


def build_resume_recent(*, root: Path, goal: str = "final", endpoint: str = "full",
                        genre: str | None = None, limit: int = 10,
                        now_ts: float | None = None) -> dict[str, Any]:
    """Recent projects under root (bucket/project, depth-capped, candidate-capped)."""
    root = root.resolve()
    candidates: list[Path] = []
    truncated = False

    def consider(path: Path) -> None:
        nonlocal truncated
        if len(candidates) >= RESUME_RECENT_CANDIDATE_CAP:
            truncated = True
            return
        if path.is_dir() and _is_project_dir(path):
            candidates.append(path)

    if _is_project_dir(root):
        consider(root)
    level = [p for p in sorted(root.iterdir()) if p.is_dir()] if root.is_dir() else []
    for depth in range(RESUME_RECENT_DEPTH):
        next_level: list[Path] = []
        for path in level:
            if path.name.startswith(".") or path.name == "__pycache__":
                continue
            consider(path)
            if depth + 1 < RESUME_RECENT_DEPTH:
                try:
                    next_level.extend(p for p in sorted(path.iterdir()) if p.is_dir())
                except OSError:
                    continue
        level = next_level

    def quick_activity(path: Path) -> float:
        newest = 0.0
        for marker in ("ledger.json", "production-ledger.json", "00_brief", "04_board"):
            try:
                newest = max(newest, (path / marker).stat().st_mtime)
            except OSError:
                continue
        return newest

    candidates = list(dict.fromkeys(candidates))
    candidates.sort(key=quick_activity, reverse=True)
    projects: list[dict[str, Any]] = []
    for path in candidates[:max(0, limit)]:
        try:
            resume = build_resume(project=path, goal=goal, endpoint=endpoint, genre=genre, now_ts=now_ts)
        except Exception as error:  # noqa: BLE001 - one broken project must not hide the rest
            projects.append({"project": str(path), "error": str(error)})
            continue
        projects.append({
            "project": str(path),
            "detected_stage": resume["detected_stage"],
            "progress": resume["progress"],
            "last_activity": resume["last_activity"],
            "has_hazards": bool(resume["hazards"]),
            "hazard_kinds": [h["kind"] for h in resume["hazards"]],
            "pending_decisions": len(resume["pending_decisions"]),
            "next_one_action_ko": resume["next_one_action_ko"],
        })
    return {
        "root": str(root),
        "aggregate_only": True,
        "authoritative": False,
        "notice_ko": RESUME_NOTICE_KO,
        "projects": projects,
        "scanned_candidates": len(candidates),
        "scan_truncated": truncated,
        "scan_caps": {"depth": RESUME_RECENT_DEPTH, "candidates": RESUME_RECENT_CANDIDATE_CAP, "limit": limit},
    }


# ---------------------------------------------------------------- advance (DES-36 B1)
def _resolve_placeholders(cmd: str, project: Path) -> str:
    header = _read_json(project / "04_board/index-header.json") or {}
    voice_manifest = next(
        (
            str(project / rel)
            for rel in (
                "05_voice/voice-manifest.json",
                "04_board/voice-manifest.json",
                "06_prompt/voice-manifest.json",
                "05_sheet/voice-manifest.json",
                "02_bible/voice/voice-manifest.json",
                "02_assets/voice/voice-manifest.json",
                "02_bible/voice-manifest.json",
                "02_assets/voice-manifest.json",
            )
            if (project / rel).is_file()
        ),
        None,
    )
    values = {
        "<RUNTIME_S>": str(header.get("runtime_s")) if header.get("runtime_s") not in (None, "") else None,
        "<GPR.json>": str(project / "00_brief/GPR.json") if (project / "00_brief/GPR.json").is_file() else None,
        "<BRF_SELECTION_JSON>": str(project / "00_brief/selection.json") if (project / "00_brief/selection.json").is_file() else None,
        "<POST_PROJECT_JSON>": str(project / "production-ledger.json") if (project / "production-ledger.json").is_file() else None,
        "<VOICE_MANIFEST_JSON>": voice_manifest,
    }
    for key, value in values.items():
        if key in cmd and value is not None:
            cmd = cmd.replace(key, shlex.quote(value))
    return cmd


def _evaluate_strict_commands(stage: str, project: Path, commands: list[str], gate_strict: bool) -> list[dict[str, Any]]:
    """Evaluate DES-66/67 strict gate commands. gate_strict is fail-closed for artifact absence.

    P1 is the only exception: DPLAN is owned by P2, so an absent artifact stays skipped at P1.
    """
    if not commands:
        return []
    if not gate_strict:
        return [{"command": c, "status": "skipped", "reason": "gate_strict=false"} for c in commands]
    results: list[dict[str, Any]] = []
    for cmd in commands:
        resolved, missing = _resolve_strict_command(cmd, project)
        if missing:
            if stage == "P1":
                results.append({"command": cmd, "status": "skipped",
                                "reason": "artifact absent (owned by P2): " + ", ".join(missing)})
            else:
                results.append({"command": cmd, "status": "failed",
                                "reason": "artifact absent: " + ", ".join(missing),
                                "missing": list(missing)})
        else:
            results.append(run_gate_command(resolved, project))
    return results


def run_gate_command(cmd: str, project: Path, *, timeout: int = 300) -> dict[str, Any]:
    resolved = _resolve_placeholders(cmd, project)
    if re.search(r"<[A-Za-z_.]+>", resolved):
        return {"command": cmd, "status": "skipped", "reason": "unresolved placeholder: " + ", ".join(sorted(set(re.findall(r"<[A-Za-z_.]+>", resolved))))}
    argv = shlex.split(resolved)
    if len(argv) < 2 or argv[0] != "python3" or not (ROOT / argv[1]).resolve().is_relative_to(ROOT):
        return {"command": cmd, "status": "skipped", "reason": "only python3 scripts inside the repository are run"}
    try:
        proc = subprocess.run(argv, cwd=str(ROOT), capture_output=True, text=True, timeout=timeout, shell=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        return {"command": cmd, "status": "failed", "reason": str(error)}
    tail = (proc.stdout + proc.stderr).strip().splitlines()[-12:]
    return {"command": cmd, "status": "passed" if proc.returncode == 0 else "failed", "exit_code": proc.returncode, "output_tail": tail}


def _run_stage_hook_nonblocking(project: Path) -> None:
    try:
        subprocess.run(
            [sys.executable, str(ROOT / "scripts/stage_hook.py"), "--project", str(project)],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=30,
            shell=False,
        )
    except Exception:
        pass


def advance(*, project: Path, goal: str, endpoint: str, genre: str | None) -> dict[str, Any]:
    """Run the current stage's gate commands; at QA4 with pre_complete run the production projection."""
    gate = stage_gate.evaluate(project, goal=goal, endpoint=endpoint)
    direct = _detect_direct_route(project, gate["route"])
    if direct:
        return {"stage": "DIRECT", "action": "direct_route", "route": direct, "results": [], "all_passed": True, "next": "DIRECT"}
    if gate["current"] is None:
        if not gate["pre_complete"]:
            return {"stage": None, "action": "blocked", "entry_blockers": gate["entry_blockers"], "results": []}
        if (project / "production-input-v1.json").is_file():
            info = inspect_project(project, goal=goal, endpoint=endpoint)
            post_stage = info.get("detected_stage") or "GEN"
            if post_stage in ("P7", "QAF") or _has_files(project / "08_final", "*.mp4", recursive=True):
                _run_stage_hook_nonblocking(project)
            return {
                "stage": post_stage,
                "action": "post_pre_stage",
                "results": [],
                "all_passed": True,
                "next": "DONE" if post_stage == "QAF" else post_stage,
            }
        cmd = f"python3 scripts/project_pre_to_pro.py --project {shlex.quote(str(project))} --json"
        result = run_gate_command(cmd, project)
        if result["status"] == "passed":
            _run_stage_hook_nonblocking(project)
        return {
            "stage": "QA4", "action": "entry", "results": [result],
            "all_passed": result["status"] == "passed",
            "next": "credit_estimate_and_user_approval" if result["status"] == "passed" else "QA4",
        }
    stage = gate["current"]
    payload = build_bridge_payload(project=project, stage=stage, goal=goal, genre=genre, endpoint=endpoint)
    results = [run_gate_command(c, project) for c in payload["mandatory_commands"]]
    gate_strict = _read_gate_strict(project)
    strict_commands = payload.get("strict_gate_commands", [])
    strict_results = _evaluate_strict_commands(stage, project, strict_commands, gate_strict)
    strict_ok = all(r["status"] in ("passed", "skipped") for r in strict_results)
    ok = all(r["status"] == "passed" for r in results) and strict_ok
    gate_after = stage_gate.evaluate(project, goal=goal, endpoint=endpoint)
    entry = gate_after["stages"][stage]
    advanced = ok and entry["exit"]
    if advanced:
        _run_stage_hook_nonblocking(project)
    return {
        "stage": stage, "action": "gate_commands", "results": results,
        "strict_results": strict_results, "gate_strict": gate_strict,
        "all_passed": ok, "stage_exit": entry["exit"], "missing": entry["missing"], "problems": entry["problems"],
        "next": payload["next_stage"] if advanced else stage,
        "note": "command success alone does not complete a stage: artifacts, ledger registration and QAR verdicts are required",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, help="Project root directory")
    parser.add_argument("--stage", default="auto", choices=("auto",) + STAGES)
    parser.add_argument("--goal", default="final", choices=("final", "pre", "pro", "post"))
    parser.add_argument("--endpoint", default="full", choices=("full", "text", "script"),
                        help="text = text-only preproduction (through QA2); script = locked script only (through QA1, DES-71); neither allows production entry")
    parser.add_argument(
        "--genre",
        choices=(
            "drama", "general", "pov_mastery", "competence_pov", "anti_ad", "anti_ad_pov",
            "historical_storybook", "hist_storybook", "analog_horror", "quiz_loop",
            "ambient_sleep", "microdrama_fast", "doc_essay_slow", "standard_drama", "short_drama",
        ),
    )
    parser.add_argument("--route", default=None, help="Optional explicit route override (e.g. R-BRANDED-SHORTS-EDIT)")
    parser.add_argument("--strict", action="store_true", help="exit 3 on stage gaps, integrity problems or unmet gates")
    parser.add_argument("--plan", action="store_true", help="read-only backfill plan for the missing preproduction stages")
    parser.add_argument("--advance", action="store_true", help="run the current stage's gate commands (writes nothing to the ledger)")
    parser.add_argument("--resume", action="store_true",
                        help="read-only resume aggregate: detected stage, progress, next one action, "
                             "pending decisions, hazards (unknown attempts, corrupt JSON, publish stale, "
                             "expiring model-facts), approvals, last activity. Aggregate only, not a gate.")
    parser.add_argument("--recent", action="store_true",
                        help="with --resume: list recent projects under --project (or cwd), depth/candidate capped")
    parser.add_argument("--recent-limit", type=int, default=10, help="max projects in --resume --recent output")
    parser.add_argument("--mark-session", action="store_true",
                        help="with --resume: leave an optional .resume-session.json marker (not a lock)")
    parser.add_argument("--session-id", default=None, help="session id for --mark-session / concurrent-session check")
    parser.add_argument("--changed-since", default=None,
                        help="ISO timestamp; --resume lists files modified after it (mtime hint)")
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args(argv)

    if sum(bool(x) for x in (args.plan, args.advance, args.resume)) > 1:
        print(json.dumps({"error": "--plan/--advance/--resume are mutually exclusive"}), file=sys.stderr)
        return 2
    if args.recent and not args.resume:
        print(json.dumps({"error": "--recent requires --resume"}), file=sys.stderr)
        return 2
    if args.stage != "S0" and args.project is None and not (args.resume and args.recent):
        print(json.dumps({"error": "--project is required unless --stage S0"}), file=sys.stderr)
        return 2
    if args.project is not None and not args.project.is_dir():
        print(json.dumps({"error": f"project directory not found: {args.project}"}), file=sys.stderr)
        return 2
    if (args.plan or args.advance or (args.resume and not args.recent)) and args.project is None:
        print(json.dumps({"error": "--plan/--advance/--resume require --project"}), file=sys.stderr)
        return 2
    project = args.project.resolve() if args.project else None
    args.endpoint = _effective_endpoint(project, args.endpoint)

    if args.resume and args.recent:
        recent = build_resume_recent(root=project or Path.cwd(), goal=args.goal,
                                     endpoint=args.endpoint, genre=args.genre, limit=args.recent_limit)
        if args.as_json:
            print(json.dumps(recent, ensure_ascii=False, indent=2))
        else:
            print(recent["notice_ko"])
            for row in recent["projects"]:
                if "error" in row:
                    print(f"- {row['project']}: error {row['error']}")
                else:
                    print(f"- {row['project']}: {row['detected_stage']} "
                          f"({row['progress']['label_ko']}) hazards={row['hazard_kinds']} "
                          f"decisions={row['pending_decisions']}")
        return 0
    if args.resume:
        resume = build_resume(project=project, goal=args.goal, endpoint=args.endpoint, genre=args.genre,
                              mark_session=args.mark_session, session_id=args.session_id,
                              changed_since=args.changed_since)
        if args.as_json:
            print(json.dumps(resume, ensure_ascii=False, indent=2))
        else:
            prog = resume["progress"]
            print(resume["notice_ko"])
            print(f"현재 단계: {resume['detected_stage']} ({prog['label_ko']}) 진행 {prog['done']}/{prog['total']}")
            print(f"다음 한 가지: {resume['next_one_action_ko']}")
            for hazard in resume["hazards"]:
                print(f"위험[{hazard['kind']}]: {hazard['message_ko']}")
            for decision in resume["pending_decisions"]:
                print(f"결정 대기[{decision['kind']}]: {decision['question_ko']} 선택지={decision['options']}")
            if resume["last_activity"]:
                print(f"마지막 활동(힌트): {resume['last_activity']['at']} {resume['last_activity']['path']}")
        return 0

    if args.plan:
        plan = build_plan(project=project, goal=args.goal, endpoint=args.endpoint, genre=args.genre)
        print(json.dumps(plan, ensure_ascii=False, indent=2) if args.as_json else
              f"current={plan['current']} pre_complete={plan['pre_complete']} steps={[s['stage'] for s in plan['plan']]}")
        return 0
    if args.advance:
        result = advance(project=project, goal=args.goal, endpoint=args.endpoint, genre=args.genre)
        print(json.dumps(result, ensure_ascii=False, indent=2) if args.as_json else
              f"stage={result['stage']} action={result['action']} passed={result.get('all_passed')}")
        return 0

    payload = build_bridge_payload(
        project=project,
        stage=args.stage,
        goal=args.goal,
        genre=args.genre,
        endpoint=args.endpoint,
        route_override=args.route,
    )
    if args.as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"Stage: {payload['stage']} (owner: {payload['phase_owner']}, next: {payload['next_stage']}, drama={payload['is_drama']})")
        for warn in payload["bridge_warnings"]:
            print(f"WARNING: {warn}")
        print("Read skills:")
        for path in payload["mandatory_read_skills"]:
            print(f"  - {path}")
        print("Run commands:")
        for cmd in payload["mandatory_commands"]:
            print(f"  - {cmd}")
    if args.strict and payload["strict_findings"]:
        for finding in payload["strict_findings"]:
            print(f"STRICT: {finding}", file=sys.stderr)
        return EXIT_STRICT
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
