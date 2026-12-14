#!/usr/bin/env python3
"""DES-59 music score-map validation and deterministic native/post compilation."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

from cp2.ids import RefError, parse_cut, parse_ref
from music_prompt import EDIT_STRATEGIES, ENDINGS, MAX_INSTRUMENTS, ROLES, render_gemflow_prompt

FORMAT = "pre-music-score-map/1"
SCORE_MODES = ("picture_led", "music_led", "hybrid")
NATIVE_POLICIES = ("diegetic_only",)
NATIVE_MODES = ("none", "diegetic", "texture_experiment")
POST_MODES = ("none", "stock", "gemflow", "existing", "stock_or_gemflow")


def _finding(code: str, severity: str, message: str, path: str) -> dict[str, str]:
    return {"code": code, "severity": severity, "message": message, "path": path}


def load_score_map(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_board_rows(path: Path | None) -> list[dict[str, str]]:
    if path is None or not path.is_file():
        return []
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _parse_cut(value: Any) -> tuple[int, int, int | None] | None:
    if not isinstance(value, str):
        return None
    try:
        return parse_cut(value)
    except RefError:
        return None


def _parse_numbered_ref(value: Any, prefix: str) -> bool:
    if not isinstance(value, str):
        return False
    try:
        ref = parse_ref(value)
    except RefError:
        return False
    return ref.prefix == prefix and ref.number is not None and ref.version is not None


def _as_list(value: Any) -> list:
    return value if isinstance(value, list) else []


def _nonempty_string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def validate_score_map(score: dict[str, Any], board_rows: list[dict[str, str]] | None = None) -> list[dict[str, str]]:
    """Validate the structure and timeline coherence of a preproduction music score map."""
    findings: list[dict[str, str]] = []

    def add(code: str, message: str, path: str, severity: str = "error") -> None:
        findings.append(_finding(code, severity, message, path))

    if not isinstance(score, dict):
        return [_finding("S0", "error", "score map must be a JSON object", "$")]
    if score.get("format") != FORMAT:
        add("S0", f"format must be {FORMAT}", "$.format")
    if not _parse_numbered_ref(score.get("score_ref"), "MSC"):
        add("S1", "score_ref must be a versioned MSC pin such as MSC-01@v1", "$.score_ref")
    if score.get("score_mode") not in SCORE_MODES:
        add("S0", f"score_mode must be one of {SCORE_MODES}", "$.score_mode")
    if score.get("native_music_policy") not in NATIVE_POLICIES:
        add("S0", f"native_music_policy must be one of {NATIVE_POLICIES}", "$.native_music_policy")

    rows = board_rows or []
    order = {row.get("cut", ""): index for index, row in enumerate(rows)}
    board_cuts = set(order)

    def check_cut(value: Any, path: str, *, must_exist: bool = True) -> bool:
        parsed = _parse_cut(value)
        if parsed is None:
            add("S1", f"invalid cut id {value!r}", path)
            return False
        if must_exist and rows and value not in board_cuts:
            add("S1", f"cut {value} is not present in 04_board/index.csv", path)
            return False
        return True

    cue_scopes: list[tuple[str, set[str]]] = []
    cues = score.get("cues")
    if not isinstance(cues, list):
        add("S0", "cues must be a list", "$.cues")
        cues = []

    for index, cue in enumerate(cues):
        base = f"$.cues[{index}]"
        if not isinstance(cue, dict):
            add("S0", "cue must be an object", base)
            continue
        if not _parse_numbered_ref(cue.get("mus_id"), "MUS"):
            add("S1", "mus_id must be a versioned MUS pin such as MUS-01@v1", f"{base}.mus_id")
        for field in ("motif_id", "narrative_function"):
            if not _nonempty_string(cue.get(field)):
                add("S0", f"{field} is required and must be a non-empty string", f"{base}.{field}")
        if cue.get("role") not in ROLES:
            add("S0", f"role must be one of {ROLES}", f"{base}.role")
        native_mode = cue.get("native_music_mode")
        post_mode = cue.get("post_music_mode")
        if native_mode not in NATIVE_MODES:
            add("S0", f"native_music_mode must be one of {NATIVE_MODES}", f"{base}.native_music_mode")
        if post_mode not in POST_MODES:
            add("S0", f"post_music_mode must be one of {POST_MODES}", f"{base}.post_music_mode")
        if native_mode == "none" and post_mode == "none":
            add("S3", "a cue with no native or post execution is meaningless; use no_music_zones instead", base)

        scope = cue.get("scope")
        scope_cuts: list[str] = []
        if not isinstance(scope, dict) or not isinstance(scope.get("cuts"), list) or not scope.get("cuts"):
            add("S0", "scope.cuts must be a non-empty list", f"{base}.scope.cuts")
        else:
            scope_cuts = list(scope["cuts"])
            for cut_index, cut in enumerate(scope_cuts):
                check_cut(cut, f"{base}.scope.cuts[{cut_index}]")
            raw_scene = scope.get("scene")
            if raw_scene is not None and not isinstance(raw_scene, str):
                add("S0", "scope.scene must be a string when present", f"{base}.scope.scene")
            scene = raw_scene if isinstance(raw_scene, str) else ""
            for cut in scope_cuts:
                parsed = _parse_cut(cut)
                if parsed is not None and scene and scene != f"S{parsed[0]:02d}":
                    add("S1", f"scope.scene {scene} does not match cut {cut}", f"{base}.scope.scene")
                    break
        scope_cut_set = {cut for cut in scope_cuts if isinstance(cut, str)}
        cue_scopes.append((str(cue.get("mus_id") or f"cue[{index}]"), scope_cut_set))

        entry = cue.get("entry")
        exit_ = cue.get("exit")
        entry_cut = exit_cut = None
        if not isinstance(entry, dict) or not _nonempty_string(entry.get("event")):
            add("S0", "entry.event is required and must be a non-empty string", f"{base}.entry")
        else:
            entry_cut = entry.get("cut")
            if "offset_s" in entry and (isinstance(entry.get("offset_s"), bool) or not isinstance(entry.get("offset_s"), (int, float))):
                add("S0", "entry.offset_s must be a number of seconds", f"{base}.entry.offset_s")
            if check_cut(entry_cut, f"{base}.entry.cut") and scope_cuts and entry_cut not in scope_cuts:
                add("S2", "entry.cut must be inside scope.cuts", f"{base}.entry.cut")
        if not isinstance(exit_, dict) or not _nonempty_string(exit_.get("event")):
            add("S0", "exit.event is required and must be a non-empty string", f"{base}.exit")
        else:
            exit_cut = exit_.get("cut")
            if "offset_s" in exit_ and (isinstance(exit_.get("offset_s"), bool) or not isinstance(exit_.get("offset_s"), (int, float))):
                add("S0", "exit.offset_s must be a number of seconds", f"{base}.exit.offset_s")
            if check_cut(exit_cut, f"{base}.exit.cut") and scope_cuts and exit_cut not in scope_cuts:
                add("S2", "exit.cut must be inside scope.cuts", f"{base}.exit.cut")
        if rows and isinstance(entry_cut, str) and isinstance(exit_cut, str) and entry_cut in order and exit_cut in order and order[entry_cut] > order[exit_cut]:
            add("S2", "entry.cut cannot come after exit.cut in the board timeline", f"{base}.entry")

        for collection_field in ("sync_points", "intensity_curve", "density_curve"):
            value = cue.get(collection_field)
            if value is not None and not isinstance(value, list):
                add("S0", f"{collection_field} must be a list", f"{base}.{collection_field}")

        for point_index, point in enumerate(_as_list(cue.get("sync_points"))):
            point_path = f"{base}.sync_points[{point_index}]"
            if not isinstance(point, dict) or not _nonempty_string(point.get("event")) or not _nonempty_string(point.get("intent")):
                add("S0", "sync point needs cut, event, and intent as non-empty strings", point_path)
            else:
                check_cut(point.get("cut"), f"{point_path}.cut")

        for curve_name in ("intensity_curve", "density_curve"):
            previous_t = None
            for curve_index, point in enumerate(_as_list(cue.get(curve_name))):
                curve_path = f"{base}.{curve_name}[{curve_index}]"
                if not isinstance(point, dict):
                    add("S0", "curve point must be an object", curve_path)
                    continue
                level = point.get("level")
                if isinstance(level, bool) or not isinstance(level, int) or not 0 <= level <= 5:
                    add("S0", "curve level must be an integer from 0 to 5", f"{curve_path}.level")
                if curve_name == "intensity_curve":
                    check_cut(point.get("cut"), f"{curve_path}.cut")
                else:
                    t = point.get("t")
                    if isinstance(t, bool) or not isinstance(t, (int, float)) or t < 0:
                        add("S0", "density curve t must be a non-negative number", f"{curve_path}.t")
                    elif previous_t is not None and t < previous_t:
                        add("S0", "density curve points must be in ascending time order", f"{curve_path}.t")
                    previous_t = t if isinstance(t, (int, float)) else previous_t

        tempo = cue.get("tempo_bpm")
        values = tempo if isinstance(tempo, list) else [tempo]
        if len(values) not in (1, 2) or any(isinstance(v, bool) or not isinstance(v, int) or not 30 <= v <= 240 for v in values) or values != sorted(values):
            add("S0", "tempo_bpm must be an integer or ordered [low, high] pair within 30-240", f"{base}.tempo_bpm")
        instruments = cue.get("instruments")
        if post_mode in ("gemflow", "stock_or_gemflow"):
            if not isinstance(instruments, list) or not 1 <= len(instruments) <= MAX_INSTRUMENTS or (isinstance(instruments, list) and any(not isinstance(item, str) or not item.strip() for item in instruments)):
                add("S0", f"instruments needs 1-{MAX_INSTRUMENTS} non-empty string entries for a gemflow cue", f"{base}.instruments")
            if cue.get("ending") not in ENDINGS:
                add("S0", f"ending must be one of {ENDINGS}", f"{base}.ending")
            edit_plan = cue.get("edit_plan")
            if not isinstance(edit_plan, dict) or edit_plan.get("strategy") not in EDIT_STRATEGIES:
                add("S0", f"edit_plan.strategy must be one of {EDIT_STRATEGIES}", f"{base}.edit_plan.strategy")
            if cue.get("role") == "loop" and (not isinstance(edit_plan, dict) or edit_plan.get("loop_region_required") is not True or "loop" not in str(edit_plan.get("strategy"))):
                add("S0", "loop cues need a loop edit_plan strategy and loop_region_required=true", f"{base}.edit_plan.loop_region_required")
            if not _nonempty_string(cue.get("genre")) or not _nonempty_string(cue.get("dynamics")):
                add("S0", "genre and dynamics are required as non-empty strings for a gemflow cue", base)
            if not _as_list(cue.get("density_curve")):
                add("S0", "density_curve is required for a gemflow cue", f"{base}.density_curve")

        for list_field in ("exclusions", "mood_refs", "evidence_refs"):
            value = cue.get(list_field)
            if value is not None and (not isinstance(value, list) or any(not isinstance(item, str) or not item.strip() for item in value)):
                add("S0", f"{list_field} must be a list of non-empty strings", f"{base}.{list_field}")

        for text_field in ("key_mode_hint", "silence_policy", "ducking_intent", "loop_or_bridge_behavior"):
            value = cue.get(text_field)
            if value is not None and not isinstance(value, str):
                add("S0", f"{text_field} must be a string when present", f"{base}.{text_field}")

        if native_mode == "diegetic":
            source = cue.get("diegetic_source")
            if isinstance(source, dict):
                raw_description = source.get("description")
                if raw_description is not None and not isinstance(raw_description, str):
                    add("S0", "diegetic_source.description must be a string", f"{base}.diegetic_source.description")
                visible_source = raw_description.strip() if isinstance(raw_description, str) else ""
                prop = source.get("source_prop")
                if prop and not _parse_numbered_ref(prop, "PRP"):
                    add("S1", "diegetic_source.source_prop must be a versioned PRP pin", f"{base}.diegetic_source.source_prop")
            elif source is not None and not isinstance(source, str):
                add("S0", "diegetic_source must be a string or object", f"{base}.diegetic_source")
                visible_source = ""
            else:
                visible_source = source.strip() if isinstance(source, str) else ""
            if not visible_source:
                add("S3", "diegetic native music needs a visible in-world source", f"{base}.diegetic_source")
        elif native_mode == "texture_experiment":
            approval = cue.get("approval_ref")
            if not approval:
                add("S3", "texture_experiment requires an explicit approval_ref", f"{base}.approval_ref")
            elif not _parse_numbered_ref(approval, "RUL"):
                add("S1", "approval_ref must be a versioned RUL pin", f"{base}.approval_ref")
            else:
                add("S5", "non-diegetic native texture remains an experimental unverified path", base, severity="unverified")

        scoped_rows = [row for row in rows if row.get("cut") in scope_cut_set]
        for row in scoped_rows:
            cut = row.get("cut")
            row_score_ref = str(row.get("score_ref") or "").strip()
            if row_score_ref and row_score_ref != str(score.get("score_ref") or ""):
                add("S4", f"board score_ref mismatch at {cut}: {row_score_ref} != {score.get('score_ref')}", f"{base}.scope.cuts", severity="warning")
            row_native_mode = str(row.get("native_music_mode") or "").strip()
            if row_native_mode and row_native_mode != str(native_mode or ""):
                add("S4", f"board native_music_mode mismatch at {cut}: {row_native_mode} != {native_mode}", f"{base}.native_music_mode", severity="warning")
            row_post_mode = str(row.get("post_music_mode") or "").strip()
            if row_post_mode and row_post_mode != str(post_mode or ""):
                add("S4", f"board post_music_mode mismatch at {cut}: {row_post_mode} != {post_mode}", f"{base}.post_music_mode", severity="warning")
        has_dialogue = any(str(row.get("dialogue") or "").strip().lower() not in ("", "none", "no", "0") for row in scoped_rows)
        if has_dialogue and not _nonempty_string(cue.get("ducking_intent")):
            add("S3", "music under dialogue needs ducking_intent", f"{base}.ducking_intent")
        if cue.get("role") == "under_dialogue" and rows and not has_dialogue:
            add("S4", "under_dialogue cue has no dialogue in its scoped board cuts", f"{base}.role", severity="warning")

        if not _nonempty_string(cue.get("silence_policy")):
            add("S4", "cue has no explicit silence_policy", f"{base}.silence_policy", severity="warning")
        if not _nonempty_string(cue.get("loop_or_bridge_behavior")):
            add("S4", "cue has no explicit loop_or_bridge_behavior", f"{base}.loop_or_bridge_behavior", severity="warning")

    zones = score.get("no_music_zones", [])
    if zones is None:
        zones = []
    if not isinstance(zones, list):
        add("S0", "no_music_zones must be a list", "$.no_music_zones")
        zones = []
    zone_cuts: set[str] = set()
    for zone_index, zone in enumerate(zones):
        zone_path = f"$.no_music_zones[{zone_index}]"
        if not isinstance(zone, dict) or not _nonempty_string(zone.get("reason")):
            add("S0", "no_music zone needs a reason as a non-empty string", zone_path)
            continue
        cuts = zone.get("cuts")
        if not isinstance(cuts, list) or not cuts:
            add("S0", "no_music zone needs a non-empty cuts list", f"{zone_path}.cuts")
            continue
        for cut_index, cut in enumerate(cuts):
            if check_cut(cut, f"{zone_path}.cuts[{cut_index}]"):
                zone_cuts.add(cut)
    for mus_id, scope_set in cue_scopes:
        overlap = sorted(scope_set & zone_cuts)
        if overlap:
            add("S2", f"{mus_id} overlaps no_music_zones at {overlap}", "$.no_music_zones")

    for left_index, (left_id, left_cuts) in enumerate(cue_scopes):
        for right_id, right_cuts in cue_scopes[left_index + 1:]:
            overlap = sorted(left_cuts & right_cuts)
            if overlap:
                add("S4", f"{left_id} and {right_id} overlap at {overlap}; confirm this is an intentional crossfade or layer", "$.cues", severity="warning")

    if rows:
        covered_cuts = set().union(*(scope for _, scope in cue_scopes)) if cue_scopes else set()
        covered_cuts |= zone_cuts
        first_cut = rows[0].get("cut")
        last_cut = rows[-1].get("cut")
        if first_cut and first_cut not in covered_cuts:
            add("S4", f"first board cut {first_cut} has no music cue or explicit no_music zone", "$.cues", severity="warning")
        if last_cut and last_cut not in covered_cuts:
            add("S4", f"last board cut {last_cut} has no music cue or explicit no_music zone", "$.cues", severity="warning")

    return findings



def _source_description(source: Any) -> str:
    if isinstance(source, dict):
        return str(source.get("description") or "").strip()
    return str(source or "").strip()


def _dialogue_overlap(cue: dict[str, Any], board_rows: list[dict[str, str]] | None) -> list[dict[str, str]]:
    cuts = set(((cue.get("scope") or {}).get("cuts") or []))
    intent = str(cue.get("ducking_intent") or "").strip()
    overlap = []
    for row in board_rows or []:
        dialogue = str(row.get("dialogue") or "").strip().lower()
        if row.get("cut") in cuts and dialogue not in ("", "none", "no", "0"):
            overlap.append({"cut": row["cut"], "intent": intent or "duck under dialogue"})
    return overlap


def _mpr_id(mus_id: str) -> str:
    ref = parse_ref(mus_id)
    return f"MPR-{ref.number}@v{ref.version}"


def _compile_mpr(cue: dict[str, Any], board_rows: list[dict[str, str]] | None) -> dict[str, Any]:
    brief = {
        "mus_id": cue["mus_id"],
        "role": cue["role"],
        "target_duration_s": {"value": None, "source": "post:picture_lock"},
        "spec": {
            "function": cue["narrative_function"],
            "genre": cue.get("genre") or "",
            "instruments": list(cue.get("instruments") or []),
            "tempo_bpm": cue.get("tempo_bpm"),
            "key_mode_hint": cue.get("key_mode_hint") or "",
            "dynamics": cue.get("dynamics") or "",
            "ending": cue.get("ending"),
            "density_curve": list(cue.get("density_curve") or []),
        },
        "dialogue_overlap": _dialogue_overlap(cue, board_rows),
        "vocal": "none",
        "exclusions": list(cue.get("exclusions") or []),
        "mood_refs": list(cue.get("mood_refs") or []),
        "extra_direction": "",
        "edit_plan": dict(cue.get("edit_plan") or {}),
        "providers": {"gemflow": {"prompt": "", "clip": False, "via": None}},
        "rights_basis": "UNVERIFIED: gemflow output commercial terms not confirmed",
        "none_reason": None,
    }
    brief["providers"]["gemflow"]["prompt"] = render_gemflow_prompt(brief)
    return {"mpr_id": _mpr_id(cue["mus_id"]), "mus_id": cue["mus_id"], "brief": brief}


def compile_score_map(score: dict[str, Any], board_rows: list[dict[str, str]] | None = None) -> dict[str, Any]:
    """Compile one score map into native prompt clauses, post-deferred cues, and DES-38 MPR drafts."""
    findings = validate_score_map(score, board_rows)
    warnings = [f"{finding['code']}: {finding['message']}" for finding in findings if finding["severity"] in ("warning", "unverified")]
    native_clauses: list[dict[str, Any]] = []
    post_deferred_cues: list[dict[str, Any]] = []
    mpr_briefs: list[dict[str, Any]] = []
    has_errors = any(finding["severity"] == "error" for finding in findings)
    score_dict = score if isinstance(score, dict) else {}

    for cue in (score_dict.get("cues") or []) if not has_errors else []:
        if not isinstance(cue, dict):
            continue
        native_mode = cue.get("native_music_mode")
        post_mode = cue.get("post_music_mode")
        cuts = list(((cue.get("scope") or {}).get("cuts") or []))
        if native_mode == "diegetic":
            source = _source_description(cue.get("diegetic_source"))
            native_clauses.append({
                "mus_id": cue.get("mus_id"),
                "mode": "diegetic",
                "cuts": cuts,
                "source": source,
                "source_prop": (cue.get("diegetic_source") or {}).get("source_prop") if isinstance(cue.get("diegetic_source"), dict) else None,
                "clause": f"Diegetic {source} music only, audible inside the scene. No background score/BGM. No soundtrack.",
            })
        elif native_mode == "texture_experiment" and not any("texture_experiment" in warning for warning in warnings):
            warnings.append("texture_experiment is not compiled as a normal video-prompt clause")

        if post_mode != "none":
            post_deferred_cues.append({
                "mus_id": cue.get("mus_id"),
                "use_stage": "post_only",
                "post_music_mode": post_mode,
                "role": cue.get("role"),
                "motif_id": cue.get("motif_id"),
                "narrative_function": cue.get("narrative_function"),
                "scene": (cue.get("scope") or {}).get("scene"),
                "cuts": cuts,
                "entry": cue.get("entry"),
                "exit": cue.get("exit"),
                "sync_points": list(cue.get("sync_points") or []),
                "intensity_curve": list(cue.get("intensity_curve") or []),
                "density_curve": list(cue.get("density_curve") or []),
                "tempo_bpm": cue.get("tempo_bpm"),
                "key_mode_hint": cue.get("key_mode_hint"),
                "silence_policy": cue.get("silence_policy"),
                "ducking_intent": cue.get("ducking_intent"),
                "loop_or_bridge_behavior": cue.get("loop_or_bridge_behavior"),
                "evidence_refs": list(cue.get("evidence_refs") or []),
            })
            if post_mode in ("gemflow", "stock_or_gemflow"):
                mpr_briefs.append(_compile_mpr(cue, board_rows))

    return {
        "format": "music-score-compile/1",
        "score_ref": score_dict.get("score_ref"),
        "score_mode": score_dict.get("score_mode"),
        "native_music_policy": score_dict.get("native_music_policy"),
        "native_clauses": native_clauses,
        "post_deferred_cues": post_deferred_cues,
        "mpr_briefs": mpr_briefs,
        "warnings": warnings,
        "validation_findings": findings,
    }



def score_map_paths(project: Path) -> list[Path]:
    """Return project score maps in deterministic order."""
    paths: list[Path] = []
    for rel_dir in ("02_bible", "06_prompt"):
        directory = project / rel_dir
        if directory.is_dir():
            paths.extend(sorted(directory.glob("MSC-*.map.json")))
    return paths


def audit_project(project: Path) -> dict[str, Any]:
    """Audit every MSC score map against the project board and return a machine-readable summary."""
    project = Path(project)
    paths = score_map_paths(project)
    rows = load_board_rows(project / "04_board" / "index.csv")
    if not paths:
        return {
            "format": "music-score-audit/1",
            "status": "absent",
            "files": [],
            "errors": 0,
            "warnings": 0,
            "unverified": 0,
        }

    files: list[dict[str, Any]] = []
    error_count = warning_count = unverified_count = 0
    for path in paths:
        rel = str(path.relative_to(project)) if path.is_relative_to(project) else str(path)
        try:
            score = load_score_map(path)
            findings = validate_score_map(score, rows)
            compiled = compile_score_map(score, rows)
            score_ref = score.get("score_ref") if isinstance(score, dict) else None
            compiled_counts = {
                "native_clauses": len(compiled["native_clauses"]),
                "post_deferred_cues": len(compiled["post_deferred_cues"]),
                "mpr_briefs": len(compiled["mpr_briefs"]),
            }
        except (OSError, json.JSONDecodeError, TypeError, ValueError) as error:
            score_ref = None
            findings = [_finding("S0", "error", f"cannot load score map: {error}", "$")]
            compiled_counts = {"native_clauses": 0, "post_deferred_cues": 0, "mpr_briefs": 0}
        errors = sum(1 for finding in findings if finding["severity"] == "error")
        warnings = sum(1 for finding in findings if finding["severity"] == "warning")
        unverified = sum(1 for finding in findings if finding["severity"] == "unverified")
        error_count += errors
        warning_count += warnings
        unverified_count += unverified
        files.append({
            "path": rel,
            "score_ref": score_ref,
            "errors": errors,
            "warnings": warnings,
            "unverified": unverified,
            "findings": findings,
            "compiled_counts": compiled_counts,
        })

    status = "blocked" if error_count else "warn" if (warning_count or unverified_count) else "pass"
    return {
        "format": "music-score-audit/1",
        "status": status,
        "files": files,
        "errors": error_count,
        "warnings": warning_count,
        "unverified": unverified_count,
    }


def _print_findings(findings: list[dict[str, str]], as_json: bool) -> None:
    if as_json:
        print(json.dumps(findings, ensure_ascii=False, indent=2))
    else:
        print("\n".join(f"{finding['severity']} {finding['code']}: {finding['message']} ({finding['path']})" for finding in findings) or "score map OK")


def _finding_exit_code(findings: list[dict[str, str]]) -> int:
    if any(finding["severity"] == "error" for finding in findings):
        return 1
    if any(finding["severity"] == "unverified" for finding in findings):
        return 3
    return 0


DRAFT_FORMAT = "pre-music-score-draft/1"
DRAFT_PATH = "04_board/direction/score-map-draft.json"


def draft_from_direction(packet: dict[str, Any], emotions: dict[str, dict[str, str]]) -> dict[str, Any]:
    """DES-61 D3-5: an *intent draft* from the direction packet's sound rules, never a consumable score map.

    It uses its own format (`pre-music-score-draft/1`) so `validate`/`compile`/`audit` cannot treat it as a real MSC: the
    sound-designer must write the real `MSC-nn` (entry/exit events, sync points, motif, post mode). Consecutive cuts of a scene
    with the same sound rule become one draft cue; nothing is invented beyond the matrix row and the emotion intensity.
    """
    cues: list[dict[str, Any]] = []
    for cut_id, cut in packet.get("cuts", {}).items():
        snd = cut.get("sound")
        if not snd:
            continue
        scene = cut_id.split("-")[0]
        level = int(emotions.get((cut.get("emotion") or {}).get("id") or "", {}).get("intensity", 0) or 0) or None
        last = cues[-1] if cues else None
        if last and last["scope"]["scene"] == scene and last["sound_rule"] == snd["rule"]:
            last["scope"]["cuts"].append(cut_id)
            last["intensity_curve"].append({"cut": cut_id, "level": level})
            continue
        cues.append({"sound_rule": snd["rule"], "scope": {"scene": scene, "cuts": [cut_id]}, "music_function": snd["music_function"],
                     "music_density": snd["music_density"], "bpm_band": snd["bpm_band"], "ducking_intent": snd["ducking_rule"],
                     "silence_policy": snd["silence_policy"], "intensity_curve": [{"cut": cut_id, "level": level}],
                     "needs_from_sound_designer": ["mus_id", "motif_id", "role", "entry", "exit", "sync_points", "native_music_mode", "post_music_mode"]})
    return {"format": DRAFT_FORMAT, "status": "draft", "consumable": False, "source": "direction-packet-v1", "cues": cues,
            "note": "intent draft only: write the real MSC-nn; compile/audit never read this file"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    validate_parser = sub.add_parser("validate")
    validate_parser.add_argument("--map", dest="map_path", type=Path, required=True)
    validate_parser.add_argument("--board", type=Path)
    validate_parser.add_argument("--json", action="store_true")

    compile_parser = sub.add_parser("compile")
    compile_parser.add_argument("--map", dest="map_path", type=Path, required=True)
    compile_parser.add_argument("--board", type=Path)
    compile_parser.add_argument("--out", type=Path)
    compile_parser.add_argument("--json", action="store_true")

    draft_parser = sub.add_parser("draft-from-direction", help="write an intent draft from the direction packet (never consumed)")
    draft_parser.add_argument("--project", type=Path, required=True)

    audit_parser = sub.add_parser("audit")
    audit_parser.add_argument("--project", type=Path, required=True)
    audit_parser.add_argument("--json", action="store_true")

    args = parser.parse_args(argv)
    try:
        if args.cmd == "draft-from-direction":
            import direction_matrix as dm
            packet = json.loads((args.project / "04_board/direction/direction-packet-v1.json").read_text(encoding="utf-8"))
            out = args.project / DRAFT_PATH
            out.write_text(json.dumps(draft_from_direction(packet, dm.load_direction_indexes()["emotion"]), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(out)
            return 0
        if args.cmd == "audit":
            audit = audit_project(args.project)
            print(json.dumps(audit, ensure_ascii=False, indent=2) if args.json else f"score audit {audit['status']}: errors={audit['errors']} warnings={audit['warnings']} unverified={audit['unverified']}")
            if audit["status"] == "blocked":
                return 1
            return 3 if audit["unverified"] else 0

        score = load_score_map(args.map_path)
        rows = load_board_rows(args.board)
        findings = validate_score_map(score, rows)
        if args.cmd == "validate":
            _print_findings(findings, args.json)
            return _finding_exit_code(findings)

        compiled = compile_score_map(score, rows)
        if any(finding["severity"] == "error" for finding in findings):
            _print_findings(findings, args.json)
            return 1
        text = json.dumps(compiled, ensure_ascii=False, indent=2) + "\n"
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(text, encoding="utf-8")
        if args.json or not args.out:
            print(text, end="")
        return 3 if any(finding["severity"] == "unverified" for finding in findings) else 0
    except (OSError, json.JSONDecodeError, TypeError, ValueError) as error:
        parser.error(str(error))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
