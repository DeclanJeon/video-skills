"""Deterministic Clip QA Failure -> Auto Retry-Patch Engine (DES-63 §4.1 + DES-103).

Maps concrete clip QA defect codes (`face_drift`, `hand_deform`, `lipsync_drift`,
`end_frame_collapse`, `overacting`, `text_leak`, `motion_blur_tail`, `unwanted_bgm`,
`prop_invariance`, `camera_instability`) to targeted English prompt patches and
provider parameter overrides while enforcing `max_retry = 2` (anti-gacha rule:
never re-roll blind seeds without changing a documented variable).
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
RULES_PATH = REPO_ROOT / "references" / "retry-patch-rules.yaml"


def load_rules(path: Path | None = None) -> dict[str, Any]:
    target = path or RULES_PATH
    data = yaml.safe_load(target.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("rules"), dict):
        raise ValueError(f"Invalid retry-patch-rules YAML: {target}")
    return data


def _append_unique_sentence(prompt: str, clause: str) -> str:
    clean = clause.strip()
    if not clean:
        return prompt
    if clean.lower() in prompt.lower():
        return prompt
    base = prompt.rstrip()
    if not base:
        return clean
    sep = "\n\n" if "\n\n" in base else " "
    return f"{base}{sep}{clean}"


def _append_unique_negatives(prompt: str, negatives: list[str]) -> tuple[str, list[str]]:
    added: list[str] = []
    low = prompt.lower()
    for neg in negatives:
        n = neg.strip()
        if n and n.lower() not in low:
            added.append(n)
            low += " " + n.lower()
    if not added:
        return prompt, []
    return _append_unique_sentence(prompt, ", ".join(added)), added


def plan_retry_patch(
    clip_id: str,
    defect_codes: list[str],
    *,
    attempt: int,
    current_prompt: str,
    current_params: dict[str, Any] | None = None,
    max_retry: int | None = None,
    rules_path: Path | None = None,
) -> dict[str, Any]:
    """Compute a deterministic English retry patch or stop-and-escalate verdict for a failed clip."""
    doc = load_rules(rules_path)
    rules: dict[str, Any] = doc["rules"]
    cap = int(max_retry if max_retry is not None else doc.get("max_retry", 2))
    normalized = [str(c).strip().lower() for c in defect_codes if str(c).strip()]
    if not normalized:
        raise ValueError("defect_codes must contain at least one QA failure code (anti-gacha: no blind retries)")

    unknown = [c for c in normalized if c not in rules]
    if unknown:
        raise ValueError(f"Unknown QA defect code(s): {unknown} (supported: {sorted(rules)})")

    escalation_options: list[str] = []
    for code in normalized:
        for opt in rules[code].get("escalation_options") or []:
            if opt not in escalation_options:
                escalation_options.append(opt)

    if attempt >= cap:
        return {
            "clip_id": clip_id,
            "attempt": attempt,
            "max_retry": cap,
            "action": "stop_and_escalate",
            "new_submission": False,
            "defect_codes": normalized,
            "reason": f"max_retry={cap} reached for {clip_id}; halt blind retries and escalate to user/root-layer fix",
            "escalation_options": escalation_options or ["split_clip", "simplify_motion", "switch_model", "return_to_pre"],
        }

    patched_prompt = current_prompt or ""
    patched_params = dict(current_params or {})
    changed_variables: list[str] = []
    added_clauses: list[str] = []
    added_negatives: list[str] = []
    root_layers: list[str] = []
    audio_fallback_triggered = False

    next_attempt = attempt + 1
    for code in normalized:
        rule = rules[code]
        rl = str(rule.get("root_layer") or "gen_prompt")
        if rl not in root_layers:
            root_layers.append(rl)
        var = str(rule.get("changed_variable") or code)
        if var not in changed_variables:
            changed_variables.append(var)

        clause = str(rule.get("prompt_append_en") or "").strip()
        if clause and clause.lower() not in patched_prompt.lower():
            patched_prompt = _append_unique_sentence(patched_prompt, clause)
            added_clauses.append(clause)

        negs = [str(x) for x in (rule.get("negative_append_en") or []) if str(x).strip()]
        patched_prompt, newly_added_negs = _append_unique_negatives(patched_prompt, negs)
        added_negatives.extend(newly_added_negs)

        overrides = rule.get("param_overrides") or {}
        if isinstance(overrides, dict):
            fb_at = overrides.get("audio_path_fallback_on_attempt")
            if isinstance(fb_at, int) and next_attempt >= fb_at and overrides.get("fallback_audio_path"):
                patched_params["audio_path"] = str(overrides["fallback_audio_path"])
                audio_fallback_triggered = True
            for k, v in overrides.items():
                if k in ("audio_path_fallback_on_attempt", "fallback_audio_path"):
                    continue
                patched_params[k] = v

    action = "patch_and_retry"
    if audio_fallback_triggered:
        action = "fallback_separate_audio_and_retry"
    elif "start_end_frame" in root_layers and next_attempt >= 2:
        action = "relock_frames_and_retry"

    return {
        "clip_id": clip_id,
        "attempt": attempt,
        "next_attempt": next_attempt,
        "max_retry": cap,
        "action": action,
        "new_submission": True,
        "defect_codes": normalized,
        "root_layers": root_layers,
        "changed_variables": changed_variables,
        "added_clauses": added_clauses,
        "added_negatives": added_negatives,
        "prompt_language": "en",
        "patched_prompt": patched_prompt.rstrip() + "\n" if patched_prompt.strip() else "",
        "patched_params": patched_params,
        "escalation_options": escalation_options,
    }
