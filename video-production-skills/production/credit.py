"""Fail-closed credit gate for GEN submission (DES-36 §8.3).

Reservation is the last step before any external paid call, so it requires the user's approval of an
estimated-credit report. The decision logic lives in cp2.credit_gate (one place); this module only
locates it. ``CP2_CREDIT_GATE=off`` disables the gate (tests, offline fixtures) with a warning.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys
from typing import TYPE_CHECKING, Any

from production.models import ContractError

if TYPE_CHECKING:
    from cp2.credit_gate import CreditCheckResult

_PRE_SCRIPTS = Path(__file__).resolve().parents[2] / "video-preproduction-skills" / "scripts"
DEFAULT_BUDGET_MULTIPLIER = 1.3
DEFAULT_MAX_RETRY_PER_CUT = 2
DEFAULT_MAX_CONSECUTIVE_RETRY_FAILURES = 2


def _read_json_safe(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _is_checkpoint_3(project_root: Path) -> bool:
    for rel in ("00_brief/index.json", "00_brief/direction-brief.json", "project_home.json"):
        doc = _read_json_safe(project_root / rel)
        val = str(doc.get("autonomy_mode") or "").strip().lower()
        if val in ("checkpoint_3", "legacy_stepwise"):
            return val == "checkpoint_3"
    return False


def check_budget_circuit_breaker(
    project_root: Path,
    *,
    max_multiplier: float = DEFAULT_BUDGET_MULTIPLIER,
    max_retry_per_cut: int = DEFAULT_MAX_RETRY_PER_CUT,
    max_consecutive_retry_failures: int = DEFAULT_MAX_CONSECUTIVE_RETRY_FAILURES,
) -> dict[str, Any]:
    """DES-103 §3.1: Hard-stop autonomous production if spend exceeds 1.3x approved estimate
    or if 2+ consecutive distinct clips exceed max_retry_per_cut failed/rejected attempts."""
    if str(_PRE_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_PRE_SCRIPTS))
    from cp2 import credit_spend  # noqa: PLC0415

    bundle = _read_json_safe(project_root / "credit-estimate-bundle-v1.json")
    est_val = bundle.get("total_known_estimate")
    if not isinstance(est_val, (int, float)) or est_val <= 0:
        vid_rep = _read_json_safe(project_root / "credit-estimate-v1.json")
        est_val = (vid_rep.get("estimate") or {}).get("value")

    spent = credit_spend.total_spent(project_root)
    if isinstance(est_val, (int, float)) and est_val > 0:
        ceiling = round(float(est_val) * max_multiplier, 4)
        if spent > ceiling:
            raise ContractError(
                "budget_circuit_breaker",
                f"autonomous spend {spent} exceeded {max_multiplier:g}x approved estimate ({est_val} -> ceiling {ceiling}); "
                "halting paid production for user review (DES-103 §3.1)",
            )

    # Check consecutive distinct GENs exceeding max_retry_per_cut failed/rejected attempts
    rows = credit_spend.read_rows(project_root)
    gen_order: list[str] = []
    fail_counts: dict[str, int] = {}
    accepted_gens: set[str] = set()
    for r in rows:
        gid = str(r.get("gen") or "").strip()
        if not gid:
            continue
        if gid not in gen_order:
            gen_order.append(gid)
        st = str(r.get("status") or "").strip().lower()
        if st in ("failed", "rejected"):
            fail_counts[gid] = fail_counts.get(gid, 0) + 1
        elif st == "accepted":
            accepted_gens.add(gid)

    consec = 0
    tripped_gens: list[str] = []
    for gid in gen_order:
        if gid not in accepted_gens and fail_counts.get(gid, 0) > max_retry_per_cut:
            consec += 1
            tripped_gens.append(gid)
            if consec >= max_consecutive_retry_failures:
                raise ContractError(
                    "budget_circuit_breaker",
                    f"{consec} consecutive clips exceeded max_retry={max_retry_per_cut} ({tripped_gens}); "
                    "halting autonomous retries for user escalation (DES-103 §3.1)",
                )
        else:
            consec = 0
            tripped_gens = []

    return {"ok": True, "spent": spent, "approved_estimate": est_val}


def require_credit_approval(project_root: Path, gate: str = "AP-VID", gen: str | None = None) -> CreditCheckResult:
    if os.environ.get("CP2_CREDIT_GATE", "on").strip().lower() == "off":
        print("warning: credit gate disabled (CP2_CREDIT_GATE=off)", file=sys.stderr)
        return {"ok": True, "disabled": True}
    if str(_PRE_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_PRE_SCRIPTS))
    try:
        from cp2 import credit_gate  # noqa: PLC0415
    except ImportError as error:  # fail closed: never submit without being able to check
        raise ContractError("credit", f"credit gate unavailable ({error}); refusing to reserve") from error
    result = credit_gate.check(project_root, gate=gate, gen=gen)
    if not result["ok"]:
        raise ContractError("credit", result.get("reason", "credit gate rejected"))
    if _is_checkpoint_3(project_root):
        check_budget_circuit_breaker(project_root)
    return result
