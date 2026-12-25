#!/usr/bin/env python3
"""DES-58 direction matching matrices: validate cross-references and compile cut direction.

The CSV files are the human-edited source of truth. This tool only validates and resolves IDs;
it does not generate media or rewrite prompts by itself.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path
from typing import Any

import shot_grammar

SCRIPT_DIR = Path(__file__).resolve().parent
PRE_ROOT = SCRIPT_DIR.parent
VIDEO_ROOT = PRE_ROOT.parent

CONFIDENCE_VALUES = {"I", "P", "V"}
TRUST_TIERS = {"INT", "T1", "T2", "T3"}
HOOK_TYPES = {"H1", "H2", "H3", "H4", "H5"}
ARC_SHAPES = {"rise", "fall", "wave", "plateau", "snap"}

MATRIX_SPECS: dict[str, dict[str, Any]] = {
    "emotion": {
        "path": "performance-director/references/emotion-direction-matrix.csv",
        "id_field": "emotion_id",
        "fields": [
            "emotion_id", "emotion_slug", "emotion_ko", "category", "intensity", "valence", "arousal", "power_relation", "scene_function",
            "sg_rule", "action_verb", "facial_action", "body_action", "proxemics", "status_shift",
            "sound_rule", "light_color_rule", "makeup_rule", "extras_rule", "transition_rule", "hook_rule",
            "avoid", "confidence", "evidence_refs",
        ],
        "required": [
            "emotion_id", "emotion_slug", "emotion_ko", "category", "intensity", "valence", "arousal", "power_relation", "scene_function",
            "sg_rule", "action_verb", "facial_action", "body_action", "proxemics", "status_shift",
            "sound_rule", "light_color_rule", "makeup_rule", "extras_rule", "avoid", "confidence", "evidence_refs",
        ],
    },
    "sound": {
        "path": "sound-designer/references/sound-emotion-matrix.csv",
        "id_field": "sound_rule",
        "fields": [
            "sound_rule", "emotion_id", "intensity_range", "ambience_layer", "sfx_layer", "voice_behavior", "silence_policy",
            "music_function", "music_density", "bpm_band", "ducking_rule", "stinger_rule", "jl_cut_hint", "mix_note",
            "avoid", "confidence", "evidence_refs",
        ],
        "required": [
            "sound_rule", "emotion_id", "intensity_range", "ambience_layer", "sfx_layer", "voice_behavior", "silence_policy",
            "music_function", "music_density", "ducking_rule", "jl_cut_hint", "mix_note", "avoid", "confidence", "evidence_refs",
        ],
    },
    "light_color": {
        "path": "lighting-director/references/light-color-matrix.csv",
        "id_field": "light_color_rule",
        "fields": [
            "light_color_rule", "emotion_id", "scene_function", "motivated_source", "key_direction", "key_quality", "fill_policy",
            "back_rim", "contrast_ratio", "lighting_psychology", "color_temp", "palette_role", "saturation", "exposure_note",
            "makeup_interaction", "transition_delta", "avoid", "confidence", "evidence_refs",
        ],
        "required": [
            "light_color_rule", "emotion_id", "scene_function", "motivated_source", "key_direction", "key_quality", "fill_policy",
            "contrast_ratio", "lighting_psychology", "color_temp", "palette_role", "saturation", "exposure_note",
            "makeup_interaction", "transition_delta", "avoid", "confidence", "evidence_refs",
        ],
    },
    "makeup": {
        "path": "costume-designer/references/makeup-continuity-matrix.csv",
        "id_field": "makeup_rule",
        "fields": [
            "makeup_rule", "state_name", "skin_texture", "sweat_tears", "bruise_scar", "fatigue_signs", "blood_level", "hair_state",
            "continuity_in", "continuity_out", "lighting_interaction", "color_interaction", "prompt_lock", "avoid", "confidence", "evidence_refs",
        ],
        "required": [
            "makeup_rule", "state_name", "skin_texture", "sweat_tears", "fatigue_signs", "blood_level", "hair_state",
            "continuity_in", "continuity_out", "lighting_interaction", "color_interaction", "prompt_lock", "avoid", "confidence", "evidence_refs",
        ],
    },
    "extras": {
        "path": "production-designer/references/environment-extras-matrix.csv",
        "id_field": "extras_rule",
        "fields": [
            "extras_rule", "scene_type", "crowd_density", "crowd_motion", "eyeline_rule", "social_distance", "noise_role",
            "background_story", "spatial_layers", "foreground_occlusion", "props_motion", "safety_control", "avoid", "confidence", "evidence_refs",
        ],
        "required": [
            "extras_rule", "scene_type", "crowd_density", "crowd_motion", "eyeline_rule", "social_distance", "noise_role",
            "background_story", "spatial_layers", "foreground_occlusion", "props_motion", "safety_control", "avoid", "confidence", "evidence_refs",
        ],
    },
    "transition": {
        "path": "film-editor/references/transition-mitigation-matrix.csv",
        "id_field": "transition_rule",
        "fields": [
            "transition_rule", "problem_type", "detected_by", "severity", "preferred_mitigation", "visual_rewrite", "audio_rewrite",
            "editorial_rewrite", "generation_rewrite", "fallback", "avoid", "confidence", "evidence_refs",
        ],
        "required": [
            "transition_rule", "problem_type", "detected_by", "severity", "preferred_mitigation", "visual_rewrite", "audio_rewrite",
            "editorial_rewrite", "generation_rewrite", "fallback", "avoid", "confidence", "evidence_refs",
        ],
    },
    "hook": {
        "path": "story-writer/references/hook-ending-matrix.csv",
        "id_field": "hook_rule",
        "fields": [
            "hook_rule", "h_type", "hook_tactic", "opening_use", "first_3s_visual", "first_dialogue_rule", "promise_payoff",
            "ending_use", "open_question_type", "next_episode_bridge", "loop_seam", "platform_fit", "avoid", "confidence", "evidence_refs",
        ],
        "required": [
            "hook_rule", "h_type", "hook_tactic", "opening_use", "first_3s_visual", "first_dialogue_rule", "promise_payoff",
            "ending_use", "open_question_type", "next_episode_bridge", "loop_seam", "platform_fit", "avoid", "confidence", "evidence_refs",
        ],
    },
    "family_map": {
        "path": "performance-director/references/emotion-family-map.csv",
        "id_field": "emotion_id",
        "fields": ["emotion_id", "family", "pad_v", "pad_a", "pad_d", "intensity_levels", "blend_with", "culture_notes",
                   "family_evidence", "confidence", "evidence_refs"],
        "required": ["emotion_id", "family", "pad_v", "pad_a", "pad_d", "intensity_levels", "family_evidence", "confidence", "evidence_refs"],
    },
    "facs_map": {
        "path": "performance-director/references/emotion-facs-map.csv",
        "id_field": "emotion_id",
        "fields": [
            "emotion_id", "intensity_min", "intensity_max", "facs_au", "facial_microaction_ko", "facial_microaction_en",
            "gaze_rule", "breath_rule", "physiology_rule", "negative_constraints", "evidence_refs", "confidence",
        ],
        "required": [
            "emotion_id", "intensity_min", "intensity_max", "facs_au", "facial_microaction_ko", "facial_microaction_en",
            "gaze_rule", "breath_rule", "physiology_rule", "negative_constraints", "evidence_refs", "confidence",
        ],
    },
    "sources": {
        "path": "../references/knowledge-source-registry.csv",
        "id_field": "source_id",
        "fields": [
            "source_id", "domain", "type", "title", "author_or_org", "site_or_publisher", "url", "access",
            "license_boundary", "trust_tier", "evidence_use", "retrieval_method", "last_checked", "notes",
        ],
        "required": [
            "source_id", "domain", "type", "title", "author_or_org", "access", "license_boundary", "trust_tier",
            "evidence_use", "retrieval_method", "last_checked",
        ],
    },
}

RULE_FIELD_TO_SECTION = {
    "sg_rule": "shot",
    "sound_rule": "sound",
    "light_color_rule": "light_color",
    "makeup_rule": "makeup",
    "extras_rule": "extras",
    "transition_rule": "transition",
    "hook_rule": "hook",
}
SECTION_TO_ID_FIELD = {
    "emotion": "emotion_id",
    "shot": "rule_id",
    "sound": "sound_rule",
    "light_color": "light_color_rule",
    "makeup": "makeup_rule",
    "extras": "extras_rule",
    "transition": "transition_rule",
    "hook": "hook_rule",
    "sources": "source_id",
}


def resolve_roots(root: str | Path | None = None) -> tuple[Path, Path]:
    if root is None:
        return VIDEO_ROOT, PRE_ROOT
    base = Path(root).resolve()
    if (base / "video-preproduction-skills").is_dir():
        return base, base / "video-preproduction-skills"
    if base.name == "video-preproduction-skills" and base.is_dir():
        return base.parent, base
    raise ValueError(f"root must be video-skills root or video-preproduction-skills: {base}")


def read_csv_rows(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        return list(reader.fieldnames or []), list(reader)


def matrix_path(pre_root: Path, rel: str) -> Path:
    if rel.startswith("../"):
        return (pre_root / rel).resolve()
    return pre_root / rel


def load_matrices(root: str | Path | None = None) -> dict[str, list[dict[str, str]]]:
    _video_root, pre_root = resolve_roots(root)
    result: dict[str, list[dict[str, str]]] = {}
    for section, spec in MATRIX_SPECS.items():
        _headers, rows = read_csv_rows(matrix_path(pre_root, spec["path"]))
        result[section] = rows
    return result


def load_shot_rules(root: str | Path | None = None) -> list[dict[str, str]]:
    _video_root, pre_root = resolve_roots(root)
    _headers, rows = read_csv_rows(pre_root / "cinematographer" / "references" / "shot-grammar-matrix.csv")
    return rows


def load_facs_map(root: str | Path | None = None) -> dict[str, list[dict[str, str]]]:
    """Load DES-92 FACS rows grouped by emotion id."""
    _video_root, pre_root = resolve_roots(root)
    _headers, rows = read_csv_rows(matrix_path(pre_root, MATRIX_SPECS["facs_map"]["path"]))
    grouped: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        grouped.setdefault(row.get("emotion_id", ""), []).append(row)
    return grouped


def index_rows(rows: list[dict[str, str]], id_field: str) -> dict[str, dict[str, str]]:
    return {row[id_field]: row for row in rows if row.get(id_field)}


def split_refs(value: str) -> list[str]:
    return [part.strip() for part in (value or "").split("|") if part.strip()]


def validate_matrices(root: str | Path | None = None) -> dict[str, Any]:
    errors: list[str] = []
    counts: dict[str, int] = {}
    matrices: dict[str, list[dict[str, str]]] = {}
    _video_root, pre_root = resolve_roots(root)

    for section, spec in MATRIX_SPECS.items():
        path = matrix_path(pre_root, spec["path"])
        if not path.is_file():
            errors.append(f"{section}: missing file {path}")
            matrices[section] = []
            continue
        headers, rows = read_csv_rows(path)
        matrices[section] = rows
        counts[section] = len(rows)
        if headers != spec["fields"]:
            missing = [field for field in spec["fields"] if field not in headers]
            extra = [field for field in headers if field not in spec["fields"]]
            errors.append(f"{section}: header mismatch missing={missing} extra={extra}")
        seen: set[str] = set()
        id_field = spec["id_field"]
        for line_no, row in enumerate(rows, start=2):
            rid = row.get(id_field, "")
            dedup_key = (
                f"{rid}:{row.get('intensity_min', '')}-{row.get('intensity_max', '')}"
                if section == "facs_map"
                else rid
            )
            label = f"{section}:{rid or f'line {line_no}'}"
            if not rid:
                errors.append(f"{label}: empty {id_field}")
            elif dedup_key in seen:
                errors.append(f"{label}: duplicate {id_field}")
            seen.add(dedup_key)
            for field in spec["required"]:
                if not str(row.get(field, "")).strip():
                    errors.append(f"{label}: missing required field {field}")
            confidence = row.get("confidence", "")
            if confidence and confidence not in CONFIDENCE_VALUES:
                errors.append(f"{label}: invalid confidence {confidence}; expected one of {sorted(CONFIDENCE_VALUES)}")
            if section == "sources":
                trust_tier = row.get("trust_tier", "")
                if trust_tier not in TRUST_TIERS:
                    errors.append(f"{label}: invalid trust_tier {trust_tier}; expected one of {sorted(TRUST_TIERS)}")

    emotion_ids = {row.get("emotion_id") for row in matrices.get("emotion", [])}
    for section in ("sound", "light_color", "facs_map"):
        for row in matrices.get(section, []):
            if row.get("emotion_id") not in emotion_ids:
                errors.append(f"{section}:{row.get(MATRIX_SPECS[section]['id_field'])}: unknown emotion_id {row.get('emotion_id')}")
    for row in matrices.get("facs_map", []):
        label = f"facs_map:{row.get('emotion_id')}"
        try:
            low = int(row.get("intensity_min", ""))
            high = int(row.get("intensity_max", ""))
            if not (1 <= low <= high <= 5):
                raise ValueError
        except ValueError:
            errors.append(f"{label}: intensity_min/intensity_max must satisfy 1 <= min <= max <= 5")

    try:
        shot_rows = load_shot_rules(root)
        shot_ids = {row.get("rule_id") for row in shot_rows}
    except (OSError, csv.Error) as exc:
        shot_ids = set()
        errors.append(f"shot: cannot load shot-grammar-matrix.csv: {exc}")

    emotion_sg_rules = {row.get("sg_rule") for row in matrices.get("emotion", [])}
    for rule_id in sorted(shot_ids - emotion_sg_rules):
        errors.append(f"shot:{rule_id}: shot rule without unified emotion row")

    section_ids = {
        section: {row.get(spec["id_field"]) for row in matrices.get(section, [])}
        for section, spec in MATRIX_SPECS.items()
    }
    lookup = {
        "shot": shot_ids,
        "sound": section_ids.get("sound", set()),
        "light_color": section_ids.get("light_color", set()),
        "makeup": section_ids.get("makeup", set()),
        "extras": section_ids.get("extras", set()),
        "transition": section_ids.get("transition", set()),
        "hook": section_ids.get("hook", set()),
    }
    for row in matrices.get("emotion", []):
        emotion_id = row.get("emotion_id", "")
        for field, section in RULE_FIELD_TO_SECTION.items():
            value = row.get(field, "")
            if value and value not in lookup[section]:
                errors.append(f"emotion:{emotion_id}: unknown {field} {value}")

    for row in matrices.get("hook", []):
        if row.get("h_type") not in HOOK_TYPES:
            errors.append(f"hook:{row.get('hook_rule')}: invalid h_type {row.get('h_type')}")

    source_ids = section_ids.get("sources", set())
    for section in ("emotion", "sound", "light_color", "makeup", "extras", "transition", "hook", "family_map", "facs_map"):
        id_field = MATRIX_SPECS[section]["id_field"]
        for row in matrices.get(section, []):
            for ref in split_refs(row.get("evidence_refs", "")):
                if ref not in source_ids:
                    errors.append(f"{section}:{row.get(id_field)}: unknown evidence ref {ref}")

    errors += _validate_family_map(matrices, emotion_ids)
    return {"ok": not errors, "counts": counts, "errors": errors}


FAMILIES = {"anger", "fear", "sadness", "joy", "awe", "disgust", "shame_guilt", "pride", "love_longing", "humor", "calm", "neutral"}
INTENSITY_LEVELS = re.compile(r"^[1-5](?:-[1-5])?$")


def _validate_family_map(matrices: dict, emotion_ids: set) -> list[str]:
    """DES-61 §4.1: the family/PAD map joins the emotion matrix by emotion_id (exactly one row each, no orphans)."""
    errors: list[str] = []
    rows = matrices.get("family_map", [])
    mapped = [r.get("emotion_id") for r in rows]
    for eid in sorted(emotion_ids - set(mapped)):
        errors.append(f"family_map:{eid}: emotion has no family-map row")
    for eid in sorted(set(mapped) - emotion_ids):
        errors.append(f"family_map:{eid}: orphan row, no such emotion")
    for r in rows:
        eid = r.get("emotion_id")
        if r.get("family") not in FAMILIES:
            errors.append(f"family_map:{eid}: family {r.get('family')!r} not in {sorted(FAMILIES)}")
        for axis in ("pad_v", "pad_a", "pad_d"):
            try:
                if not -1.0 <= float(r.get(axis, "")) <= 1.0:
                    raise ValueError
            except ValueError:
                errors.append(f"family_map:{eid}: {axis} must be a number in [-1, 1], got {r.get(axis)!r}")
        if not INTENSITY_LEVELS.match(str(r.get("intensity_levels", ""))):
            errors.append(f"family_map:{eid}: intensity_levels must look like '3' or '2-4' (1..5)")
        for blend in split_refs(r.get("blend_with", "")):
            if blend not in emotion_ids:
                errors.append(f"family_map:{eid}: blend_with {blend} is not an emotion")
        ev = (r.get("family_evidence") or "").strip()
        if ev != "unverified":
            sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
            import evidence_card_check as ecc  # noqa: PLC0415
            if not ecc.is_citable(ev):
                errors.append(f"family_map:{eid}: family_evidence {ev!r} is not 'unverified' and not a citable (read) evidence card")
    return errors


def _section_index(root: str | Path | None = None) -> dict[str, dict[str, dict[str, str]]]:
    matrices = load_matrices(root)
    result: dict[str, dict[str, dict[str, str]]] = {}
    for section, spec in MATRIX_SPECS.items():
        result[section] = index_rows(matrices.get(section, []), spec["id_field"])
    result["shot"] = index_rows(load_shot_rules(root), "rule_id")
    return result


def load_direction_indexes(root: str | Path | None = None) -> dict[str, dict[str, dict[str, str]]]:
    """Load all DES-58 matrices as ID-indexed lookup tables."""
    return _section_index(root)


def _resolve_linked(emotion: dict[str, str], indexes: dict[str, dict[str, dict[str, str]]]) -> tuple[dict[str, dict[str, str]], list[str]]:
    linked: dict[str, dict[str, str]] = {}
    errors: list[str] = []
    for field, section in RULE_FIELD_TO_SECTION.items():
        value = emotion.get(field, "")
        if not value:
            continue
        row = indexes.get(section, {}).get(value)
        if row is None:
            errors.append(f"emotion:{emotion.get('emotion_id')}: unknown {field} {value}")
        else:
            linked[section] = row
    return linked, errors


EMOTION_QUERY_SYNONYMS = {
    "박진감": ("추격", "동작", "급박"),
    "절박": ("위기", "패닉", "긴급", "탈출"),
    "다급": ("긴급", "위기", "추격"),
    "오열": ("슬픔", "고백", "눈물"),
    "탈출": ("추격", "위기", "긴급"),
}


def _query_with_synonyms(query: str) -> str:
    query_lower = query.lower()
    additions: list[str] = []
    for term, synonyms in EMOTION_QUERY_SYNONYMS.items():
        if term in query_lower:
            additions.extend(synonyms)
    return f"{query_lower} {' '.join(additions)}".strip()


def _emotion_direct_score(emotion: dict[str, str], query: str) -> tuple[int, list[str]]:
    """Score direct lexical overlap with the unified emotion row, beyond the camera-rule match."""
    query_lower = _query_with_synonyms(query)
    query_tokens = set(re.findall(r"[가-힣a-z0-9]+", query_lower))
    score = 0
    hits: list[str] = []
    fields = (
        "emotion_slug", "emotion_ko", "category", "scene_function", "action_verb",
        "facial_action", "body_action", "proxemics", "status_shift",
    )
    for field in fields:
        value = (emotion.get(field) or "").replace("_", " ").lower()
        if not value:
            continue
        if len(value) >= 2 and value in query_lower:
            score += 4
            hits.append(value)
        for token in re.findall(r"[가-힣a-z0-9]+", value):
            if len(token) < 2:
                continue
            if token in query_tokens:
                score += 2
                if token not in hits:
                    hits.append(token)
            elif shot_grammar._stem_hit(token, query_tokens):
                score += 1
                stem_label = f"{token}~"
                if stem_label not in hits:
                    hits.append(stem_label)
    return score, hits


MICRO_CUES = re.compile(r"미세|살짝|아주 약|첫 신호|티 ?(?:안|가 안)|거의 (?:드러나|보이|티)|micro|subtle", re.I)


def suggest_emotions(query: str, root: str | Path | None = None, top: int = 3) -> dict[str, Any]:
    """Suggest DES-58 emotion rows from a natural-language beat through the existing shot grammar matcher."""
    try:
        indexes = _section_index(root)
        shot_result = shot_grammar.match_query(query, top=len(load_shot_rules(root)))
    except (OSError, csv.Error, ValueError) as exc:
        return {"ok": False, "errors": [str(exc)], "query": query, "matches": []}

    shot_by_rule = {
        match.get("rule_id", ""): match
        for match in shot_result.get("matches", [])
        if match.get("rule_id")
    }
    candidates: list[dict[str, Any]] = []
    for emotion in indexes.get("emotion", {}).values():
        emotion_id = emotion.get("emotion_id", "")
        sg_rule = emotion.get("sg_rule", "")
        if not emotion_id:
            continue
        direct_score, emotion_hits = _emotion_direct_score(emotion, query)
        shot_match = shot_by_rule.get(sg_rule, {})
        shot_score = int(shot_match.get("score", 0) or 0)
        if shot_score == 0 and direct_score == 0:
            continue
        micro_unasked = str(emotion.get("intensity", "")).strip() == "1" and not MICRO_CUES.search(query)
        candidates.append({
            "micro_unasked": micro_unasked,
            "emotion_id": emotion_id,
            "emotion_slug": emotion.get("emotion_slug", ""),
            "emotion_ko": emotion.get("emotion_ko", ""),
            "scene_function": emotion.get("scene_function", ""),
            "sg_rule": sg_rule,
            "score": shot_score + direct_score,
            "shot_score": shot_score,
            "emotion_score": direct_score,
            "confidence": shot_match.get("confidence", "low"),
            "matched_keywords": shot_match.get("matched_keywords", []),
            "emotion_hits": emotion_hits,
            "rules": {
                field: emotion.get(field, "")
                for field in RULE_FIELD_TO_SECTION
                if emotion.get(field, "")
            },
        })
    # intensity-1 (micro) rows only rank first when the beat itself asks for a barely visible signal
    candidates.sort(key=lambda item: (item.pop("micro_unasked"), -int(item["score"]), item["emotion_id"]))
    matches = candidates[:top]
    return {"ok": True, "errors": [], "query": query, "matches": matches}


def match_emotion(emotion_id: str, root: str | Path | None = None) -> dict[str, Any]:
    try:
        indexes = _section_index(root)
    except (OSError, csv.Error, ValueError) as exc:
        return {"ok": False, "errors": [str(exc)], "emotion_id": emotion_id}
    emotion = indexes.get("emotion", {}).get(emotion_id)
    if emotion is None:
        return {"ok": False, "errors": [f"unknown emotion_id {emotion_id}"], "emotion_id": emotion_id}
    linked, errors = _resolve_linked(emotion, indexes)
    return {
        "ok": not errors,
        "errors": errors,
        "emotion_id": emotion_id,
        "emotion": emotion,
        "linked": linked,
    }


def validate_direction_row(
    row: dict[str, str],
    indexes: dict[str, dict[str, dict[str, str]]],
) -> tuple[list[str], list[str], dict[str, dict[str, str]], dict[str, str], str]:
    """Validate optional DES-58 direction refs on one board row using preloaded indexes."""
    errors: list[str] = []
    warnings: list[str] = []
    direction: dict[str, dict[str, str]] = {}
    rules: dict[str, str] = {}

    emotion_row = None
    emotion_id = (row.get("emotion_id") or "").strip()
    if emotion_id:
        emotion_row = indexes["emotion"].get(emotion_id)
        if emotion_row is None:
            errors.append(f"unknown emotion_id {emotion_id}")
        else:
            direction["emotion"] = emotion_row

    for field, section in RULE_FIELD_TO_SECTION.items():
        value = (row.get(field) or "").strip()
        if not value:
            continue
        rules[field] = value
        found = indexes.get(section, {}).get(value)
        if found is None:
            errors.append(f"unknown {field} {value}")
        else:
            direction[section] = found
        if emotion_row is not None:
            default = emotion_row.get(field, "")
            if default and value != default:
                warnings.append(f"{field} {value} overrides {emotion_id} default {default}")

    blend = [b for b in split_refs(row.get("emotion_blend", ""))]
    if blend and not emotion_id:
        errors.append("emotion_blend requires emotion_id")
    for b in blend:
        if b == emotion_id:
            errors.append(f"emotion_blend {b} equals emotion_id")
        elif b not in indexes["emotion"]:
            errors.append(f"unknown emotion_blend {b}")
    arc = (row.get("arc_shape") or "").strip()
    if arc and arc not in ARC_SHAPES:
        errors.append(f"unknown arc_shape {arc}; expected one of {sorted(ARC_SHAPES)}")

    hook_row = direction.get("hook")
    serial_hook_type = (row.get("hook_type") or "").strip()
    if hook_row is not None and serial_hook_type and hook_row.get("h_type") != serial_hook_type:
        errors.append(
            f"hook_rule {hook_row.get('hook_rule')} is {hook_row.get('h_type')} but hook_type is {serial_hook_type}"
        )

    for ref in split_refs(row.get("evidence_refs", "")):
        if ref not in indexes.get("sources", {}):
            errors.append(f"unknown evidence ref {ref}")

    return errors, warnings, direction, rules, emotion_id


def compile_cut(row: dict[str, str], root: str | Path | None = None) -> dict[str, Any]:
    try:
        indexes = _section_index(root)
    except (OSError, csv.Error, ValueError) as exc:
        return {"ok": False, "errors": [str(exc)], "warnings": [], "packet": {}}

    errors, warnings, direction, rules, emotion_id = validate_direction_row(row, indexes)
    packet = {
        "cut": row.get("cut", ""),
        "emotion_tag": row.get("emotion_tag", ""),
        "emotion_id": emotion_id,
        "rules": rules,
        "direction": direction,
    }
    return {"ok": not errors, "errors": errors, "warnings": warnings, "packet": packet}


def parse_row_spec(spec: str) -> dict[str, str]:
    row: dict[str, str] = {}
    for part in spec.split(","):
        if not part.strip():
            continue
        if "=" not in part:
            raise ValueError(f"row item must be key=value: {part}")
        key, value = part.split("=", 1)
        row[key.strip()] = value.strip()
    return row


def _print_result(result: dict[str, Any], as_json: bool) -> None:
    if as_json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return
    if result.get("ok"):
        print("PASS")
    else:
        print("FAIL")
    for error in result.get("errors", []):
        print(f"ERROR {error}")
    for warning in result.get("warnings", []):
        print(f"WARN {warning}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", help="video-skills root or video-preproduction-skills directory")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_validate = sub.add_parser("validate", help="validate all DES-58 CSV matrices")
    p_validate.add_argument("--json", action="store_true")

    p_match = sub.add_parser("match-emotion", help="resolve one emotion_id and its linked department rules")
    p_match.add_argument("--emotion-id", required=True)
    p_match.add_argument("--json", action="store_true")

    p_suggest = sub.add_parser("suggest-emotion", help="suggest emotion rows from a natural-language beat")
    p_suggest.add_argument("--query", required=True)
    p_suggest.add_argument("--top", type=int, default=3)
    p_suggest.add_argument("--json", action="store_true")

    p_compile = sub.add_parser("compile-cut", help="compile one board cut row into a direction packet")
    group = p_compile.add_mutually_exclusive_group(required=True)
    group.add_argument("--row", help="comma-separated key=value pairs")
    group.add_argument("--row-json", help="JSON object for the row")
    p_compile.add_argument("--json", action="store_true")

    args = parser.parse_args(argv)
    if args.cmd == "validate":
        result = validate_matrices(args.root)
    elif args.cmd == "match-emotion":
        result = match_emotion(args.emotion_id, args.root)
    elif args.cmd == "suggest-emotion":
        result = suggest_emotions(args.query, args.root, args.top)
    else:
        try:
            row = parse_row_spec(args.row) if args.row else json.loads(args.row_json)
            if not isinstance(row, dict):
                raise ValueError("row-json must be an object")
        except (ValueError, json.JSONDecodeError) as exc:
            result = {"ok": False, "errors": [str(exc)], "warnings": [], "packet": {}}
        else:
            result = compile_cut({str(k): str(v) for k, v in row.items()}, args.root)
    _print_result(result, args.json)
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
