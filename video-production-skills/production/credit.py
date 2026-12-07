"""Fail-closed credit gate for GEN submission (DES-36 §8.3).

Reservation is the last step before any external paid call, so it requires the user's approval of an
estimated-credit report. The decision logic lives in cp2.credit_gate (one place); this module only
locates it. ``CP2_CREDIT_GATE=off`` disables the gate (tests, offline fixtures) with a warning.
"""
from __future__ import annotations

import os
from pathlib import Path
import sys
from typing import TYPE_CHECKING

from production.models import ContractError

if TYPE_CHECKING:
    from cp2.credit_gate import CreditCheckResult

_PRE_SCRIPTS = Path(__file__).resolve().parents[2] / "video-preproduction-skills" / "scripts"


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
    return result
