"""DES-106 Axis E: Production Operations Engineering — Cut-Type Model Routing (5 Archetypes),
6-Axis Take Review Scorecard (`PASS`/`CONDITIONAL`/`PICK-UP`/`REJECT`), Micro-Batch Planner (5-10 cuts),
Seed & Parameter Pin Ledger (`AR03`), and 3-Strike Consecutive Defect Circuit Breaker (`AR04`).
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
ROUTING_PATH = REPO_ROOT / "references" / "cut-type-routing.yaml"
SEED_PINS_REL = "07_takes/production-seed-pins-v1.json"


def load_routing_config(path: Path | None = None) -> dict[str, Any]:
    target = path or ROUTING_PATH
    data = yaml.safe_load(target.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Invalid cut-type-routing YAML: {target}")
    return data


def route_cut(
    cut_row: dict[str, Any],
    *,
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Deterministically route a cut into one of the 5 studio cut archetypes."""
    cfg = config or load_routing_config()
    routes: dict[str, Any] = cfg.get("cut_routes") or {}
    explicit = str(cut_row.get("cut_archetype") or "").strip().lower()
    if explicit in routes:
        return {"cut": cut_row.get("cut", "?"), "archetype": explicit, **routes[explicit]}

    blob = " ".join(
        str(cut_row.get(k) or "")
        for k in ("shot_size", "panel_scale", "action", "note", "props", "vfx", "style", "render_mode")
    ).lower()

    best_key = "emotional_cu"
    best_score = -1
    for key, spec in routes.items():
        hits = sum(1 for kw in (spec.get("keywords") or []) if str(kw).lower() in blob)
        if hits > best_score:
            best_score = hits
            best_key = key
    if best_score <= 0:
        sz = str(cut_row.get("shot_size") or cut_row.get("panel_scale") or "").strip().upper()
        best_key = "landscape_establishing" if sz in ("EWS", "WS", "ELS", "LS") else "emotional_cu"
    return {"cut": cut_row.get("cut", "?"), "archetype": best_key, **routes[best_key]}


def plan_micro_batches(
    cut_ids: list[str],
    *,
    batch_size: int = 8,
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Partition cuts into 5-10 cut micro-batches (AR03 guard against runaway 100-cut blind queues)."""
    cfg = config or load_routing_config()
    guards = cfg.get("continuity_guards") or {}
    min_b = int(guards.get("micro_batch_min_cuts", 5))
    max_b = int(guards.get("micro_batch_max_cuts", 10))
    findings: list[dict[str, str]] = []
    eff_size = int(batch_size)
    if eff_size > max_b:
        findings.append({
            "code": "AR03",
            "severity": "warning",
            "target": "micro_batch",
            "message": f"Requested batch_size={eff_size} exceeds studio micro-batch cap ({max_b}); clamped to {max_b}",
        })
        eff_size = max_b
    elif eff_size < 1:
        eff_size = min_b

    batches = [
        {"batch_id": f"MB-{i // eff_size + 1:02d}", "cuts": cut_ids[i : i + eff_size]}
        for i in range(0, len(cut_ids), eff_size)
    ]
    return {
        "format": "micro-batch-plan/1",
        "doc": "DES-106",
        "total_cuts": len(cut_ids),
        "batch_size": eff_size,
        "batch_count": len(batches),
        "batches": batches,
        "findings": findings,
    }


def evaluate_take_six_axis(
    clip_id: str,
    scores: dict[str, float],
    *,
    defect_tags: list[str] | None = None,
    post_fix_minutes: float | None = None,
    start_frame_good: bool = True,
) -> dict[str, Any]:
    """6-Axis Studio Take Review Scorecard -> PASS | CONDITIONAL | PICK-UP | REJECT.

    Axes (0-100 each):
      1. identity            (critical)
      2. action_acting       (critical)
      3. camera_framing      (critical)
      4. physics_anatomy     (critical)
      5. temporal_stability
      6. usable_range        (sweet spot >= target_s + 0.5s handles)
    """
    required_axes = ("identity", "action_acting", "camera_framing", "physics_anatomy", "temporal_stability", "usable_range")
    normalized = {ax: float(scores.get(ax, 0.0)) for ax in required_axes}
    tags = [str(t).strip().lower() for t in (defect_tags or []) if str(t).strip()]

    min_crit = min(normalized[a] for a in ("identity", "action_acting", "camera_framing", "physics_anatomy"))
    avg_all = round(sum(normalized.values()) / len(required_axes), 2)

    if min_crit < 60.0 or any(t in ("drift", "anatomy", "camera_fail", "structural_collapse") for t in tags):
        verdict = "REJECT"
        reason = "Critical structural failure (<60 on critical axis or fatal tag); log root tag and discard."
    elif (
        normalized["identity"] >= 85.0
        and normalized["camera_framing"] >= 85.0
        and normalized["physics_anatomy"] >= 85.0
        and normalized["action_acting"] < 80.0
        and start_frame_good
    ):
        verdict = "PICK-UP"
        reason = "Framing and identity are solid, but target action/beat fell short; keep Start Frame and tweak prompt/motion scale."
    elif min(normalized.values()) >= 90.0:
        verdict = "PASS"
        reason = "All 6 studio take-review axes >=90; immediately ready for picture edit."
    elif min_crit >= 80.0 and (post_fix_minutes is None or float(post_fix_minutes) <= 30.0):
        verdict = "CONDITIONAL"
        reason = "Usable take with minor localized artifact resolvable in Post cleanup (<=30 min)."
    else:
        verdict = "PICK-UP" if start_frame_good else "REJECT"
        reason = "Below PASS/CONDITIONAL threshold; regenerate with adjusted prompt or redesigned start frame."

    return {
        "format": "take-review-scorecard/1",
        "doc": "DES-106",
        "clip_id": clip_id,
        "scores": normalized,
        "average_score": avg_all,
        "verdict": verdict,
        "defect_tags": tags,
        "post_fix_minutes": post_fix_minutes,
        "reason": reason,
    }


def check_three_strike_circuit_breaker(
    clip_id: str,
    recent_verdicts: list[str],
    *,
    strike_limit: int = 3,
) -> dict[str, Any]:
    """AR04: Halt blind 4th retries after 3 consecutive REJECT/fatal defects on the same clip."""
    tail = [str(v).strip().upper() for v in recent_verdicts][-strike_limit:]
    tripped = len(tail) >= strike_limit and all(v in ("REJECT", "FAIL") for v in tail)
    findings: list[dict[str, str]] = []
    if tripped:
        findings.append({
            "code": "AR04",
            "severity": "error",
            "target": clip_id,
            "message": (
                f"{clip_id}: 3-strike consecutive fatal defect circuit breaker tripped ({tail}); "
                "halt blind retries and redesign Start Frame or bypass framing (OTS/off-screen)."
            ),
        })
    return {
        "clip_id": clip_id,
        "consecutive_failures": len(tail) if tripped else 0,
        "strike_limit": strike_limit,
        "tripped": tripped,
        "action": "halt_and_redesign_start_frame" if tripped else "continue",
        "findings": findings,
    }


def pin_seed_parameters(
    project: Path,
    *,
    clip_id: str,
    model_version: str,
    seed: int | str,
    motion_scale: float,
    cfg: float,
    ref_weight: float = 1.0,
) -> dict[str, Any]:
    """Pin approved take's model_version, seed, motion_scale, CFG, and ref_weight to 07_takes/production-seed-pins-v1.json."""
    root = project.resolve()
    dest = root / SEED_PINS_REL
    doc: dict[str, Any] = {"format": "production-seed-pins/1", "doc": "DES-106", "pins": {}}
    if dest.is_file():
        try:
            loaded = json.loads(dest.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                doc = loaded
        except (OSError, json.JSONDecodeError):
            pass
    doc.setdefault("pins", {})[clip_id] = {
        "clip_id": clip_id,
        "model_version": model_version,
        "seed": seed,
        "motion_scale": float(motion_scale),
        "cfg": float(cfg),
        "ref_weight": float(ref_weight),
        "pinned_at": datetime.now(timezone.utc).isoformat(),
    }
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return doc
