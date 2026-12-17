"""Per-generation credit spend ledger (DES-28 D5 / enhancement W1).

`credit-estimate-v1.json` records what the user approved *before* generation.
This module records what generation *actually spent*: one JSON line per attempt
in `<project>/credit-spend.jsonl`, plus a summary that derives
`credits_spent`, `credits_per_accepted_second` and the estimate deviation.

Nothing here calls a provider. Records are written by the production operator
after observing real submissions/receipts.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

SPEND_NAME = "credit-spend.jsonl"
ESTIMATE_NAME = "credit-estimate-v1.json"
STATUSES = ("submitted", "succeeded", "failed", "rejected", "accepted", "discarded")
CREDITS_SOURCES = ("receipt_exact", "derived", "manual", "refunded", "unknown")
KINDS = ("spend", "refund", "adjustment")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def spend_path(project: Path | str) -> Path:
    return Path(project).resolve() / SPEND_NAME


def record(project: Path | str, *, gen: str, credits: float | None, status: str,
           model: str | None = None, mode: str | None = None,
           duration_s: float | None = None, resolution: str | None = None,
           attempt: int | None = None, accepted_s: float = 0.0,
           job_id: str | None = None, note: str | None = None,
           ladder: str | None = None, credits_source: str = "manual",
           kind: str = "spend", idempotency_key: str | None = None) -> dict:
    """Append one spend record. `status` describes the outcome of this attempt."""
    if not gen or not str(gen).strip():
        raise ValueError("gen is required")
    if status not in STATUSES:
        raise ValueError(f"status must be one of {STATUSES}")
    if credits_source not in CREDITS_SOURCES:
        raise ValueError(f"credits_source must be one of {CREDITS_SOURCES}")
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {KINDS}")
    if credits is None:
        if credits_source != "unknown":
            raise ValueError("credits=None requires credits_source='unknown' (0 and null are different)")
    elif not isinstance(credits, (int, float)) or credits < 0:
        raise ValueError("credits must be a non-negative number")
    if ladder is not None and ladder not in ("draft", "final"):
        raise ValueError("ladder must be 'draft' or 'final'")
    project = Path(project).resolve(strict=True)
    path = spend_path(project)
    if attempt is None:
        attempt = 1 + sum(1 for row in read_rows(project) if row.get("gen") == gen)
    row: dict[str, Any] = {
        "schema": "credit-spend-v1",
        "ts": _now(),
        "gen": gen,
        "model": model,
        "mode": mode,
        "duration_s": duration_s,
        "resolution": resolution,
        "attempt": attempt,
        "status": status,
        "credits": float(credits) if credits is not None else None,
        "credits_source": credits_source,
        "kind": kind,
        "idempotency_key": idempotency_key or job_id,
        "accepted_s": float(accepted_s or 0.0),
        "job_id": job_id,
        "note": note,
        "ladder": ladder,
    }
    key = row["idempotency_key"]
    if key:  # P2: idempotent upsert — observing the same attempt twice records once
        existing = read_rows(project)
        if any(r.get("idempotency_key") == key for r in existing):
            kept = [r for r in existing if r.get("idempotency_key") != key]
            row["attempt"] = next((r.get("attempt") for r in existing if r.get("idempotency_key") == key), attempt)
            path.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in kept + [row]), encoding="utf-8")
            return row
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    return row


def read_rows(project: Path | str) -> list[dict]:
    path = spend_path(project)
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except ValueError:
            continue
    return rows


def summary(project: Path | str) -> dict:
    """Aggregate the spend ledger next to the approved estimate."""
    project = Path(project).resolve()
    rows = read_rows(project)
    def _signed(r: dict) -> float:
        v = float(r.get("credits") or 0.0)
        return -v if r.get("kind") == "refund" else v
    spent = round(sum(_signed(r) for r in rows), 4)
    accepted_seconds = round(sum(float(r.get("accepted_s") or 0.0) for r in rows), 3)
    per_gen: dict[str, dict] = {}
    for row in rows:
        gen = row.get("gen") or "?"
        agg = per_gen.setdefault(gen, {"attempts": 0, "credits": 0.0, "accepted_s": 0.0,
                                       "statuses": []})
        agg["attempts"] += 1
        agg["credits"] = round(agg["credits"] + _signed(row), 4)
        agg["accepted_s"] = round(agg["accepted_s"] + float(row.get("accepted_s") or 0.0), 3)
        agg["statuses"].append(row.get("status"))
    est = _safe_json(project / ESTIMATE_NAME)
    estimate = (est.get("estimate") or {}).get("value") if est else None
    out: dict[str, Any] = {
        "schema": "credit-spend-summary-v1",
        "records": len(rows),
        "credits_spent": spent,
        "accepted_seconds": accepted_seconds,
        "credits_per_accepted_second": round(spent / accepted_seconds, 4) if accepted_seconds > 0 else None,
        "per_gen": per_gen,
        "estimate": estimate,
        "unit": est.get("unit") or "credits",
    }
    if isinstance(estimate, (int, float)) and estimate:
        out["estimated_vs_actual_ratio"] = round((spent - estimate) / estimate, 4)
    else:
        out["estimated_vs_actual_ratio"] = None
    # P2 coverage + apples-to-apples deviation (recorded cuts only)
    targets = (est.get("targets") or {}) if est else {}
    expected = targets.get("billed_clip_count")
    recorded_gens = {r.get("gen") for r in rows if r.get("credits") is not None}
    out["coverage"] = {
        "recorded_gens": len(recorded_gens),
        "expected_gens": expected,
        "ratio": round(len(recorded_gens) / expected, 4) if isinstance(expected, int) and expected else None,
        "unrecorded_gens": max(expected - len(recorded_gens), 0) if isinstance(expected, int) else None,
        "unknown_credit_records": sum(1 for r in rows if r.get("credits") is None),
    }
    per_clip = (est.get("per_clip") or {}).get("value") if est else None
    if isinstance(per_clip, (int, float)) and per_clip and recorded_gens:
        recorded_estimate = per_clip * len(recorded_gens)
        out["deviation_recorded_only_ratio"] = round((spent - recorded_estimate) / recorded_estimate, 4)
    else:
        out["deviation_recorded_only_ratio"] = None
    if out["coverage"]["unrecorded_gens"]:
        out["cap_note"] = f"미기록 {out['coverage']['unrecorded_gens']}건 — 실제는 상한 초과 가능 (cap default OFF)"
    return out


def _safe_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def attempts_for(project: Path | str, gen: str) -> int:
    """Paid attempts already recorded for one GEN (retry-cap enforcement input)."""
    return sum(1 for r in read_rows(project) if r.get("gen") == gen)


def total_spent(project: Path | str) -> float:
    return round(sum((-float(r.get("credits") or 0.0) if r.get("kind") == "refund" else float(r.get("credits") or 0.0)) for r in read_rows(project)), 4)


def final_attempts_for(project: Path | str, gen: str) -> int:
    """Paid non-draft attempts for one GEN (draft-ladder final-attempt cap input)."""
    return sum(1 for r in read_rows(project) if r.get("gen") == gen and r.get("ladder") != "draft")
