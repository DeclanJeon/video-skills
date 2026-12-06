"""Draft-ladder enforcement (DES-28 D8 / enhancement W3).

Policy lives in `<project>/draft-policy.json`:

```json
{
  "clips": ["S01-C01"],          // or "all": true
  "all": false,
  "max_final_attempts": 3         // optional cap on non-draft paid attempts per clip
}
```

For in-scope clips a draft review must exist at `drafts/<clip>.review.json` with
`status: "pass"` before any final reservation. `status: "draft_unsupported"` with a
`reason` is a recorded waiver for models without a draft tier — never a silent skip.
"""
from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any

from production.models import ContractError

_PRE_SCRIPTS = Path(__file__).resolve().parents[2] / "video-preproduction-skills" / "scripts"

POLICY_NAME = "draft-policy.json"


def load_policy(project: Path) -> dict[str, Any] | None:
    path = project / POLICY_NAME
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise ContractError("draft_ladder", f"{POLICY_NAME} is unreadable: {error}") from error
    if not isinstance(data, dict):
        raise ContractError("draft_ladder", f"{POLICY_NAME} must be a JSON object")
    return data


def in_scope(policy: dict, clip_id: str) -> bool:
    if policy.get("all") is True:
        return True
    clips = policy.get("clips")
    return isinstance(clips, list) and clip_id in clips


def review_path(project: Path, clip_id: str) -> Path:
    return project / "drafts" / f"{clip_id}.review.json"


def enforce_draft_ladder(project: Path, clip_id: str) -> dict:
    """Fail-closed check run at reservation time. Returns the review/waiver when passing."""
    project = project.resolve()
    policy = load_policy(project)
    if policy is None or not in_scope(policy, clip_id):
        return {"ok": True, "scope": "out"}
    path = review_path(project, clip_id)
    review: dict[str, Any] = {}
    if path.is_file():
        try:
            review = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            review = {}
    status = review.get("status")
    if status == "pass":
        ladder_pass = {"ok": True, "scope": "in", "draft": "pass"}
    elif status == "draft_unsupported" and str(review.get("reason") or "").strip():
        ladder_pass = {"ok": True, "scope": "in", "draft": "waived", "reason": review["reason"]}
    elif not path.is_file():
        raise ContractError(
            "draft_ladder",
            f"{clip_id}: no draft review at drafts/{clip_id}.review.json; run and review a cheap draft first, "
            "or record status=draft_unsupported with a reason for models without a draft tier")
    else:
        raise ContractError(
            "draft_ladder",
            f"{clip_id}: draft review status is {status!r}; fix blocking/identity/props in the draft tier "
            "before spending on final renders")
    cap = policy.get("max_final_attempts")
    if isinstance(cap, int) and cap >= 1:
        if str(_PRE_SCRIPTS) not in sys.path:
            sys.path.insert(0, str(_PRE_SCRIPTS))
        try:
            from cp2 import credit_spend  # noqa: PLC0415
        except ImportError as error:
            raise ContractError("draft_ladder", f"spend ledger unavailable ({error})") from error
        attempts = credit_spend.final_attempts_for(project, clip_id)
        if attempts >= cap:
            raise ContractError(
                "draft_ladder",
                f"{clip_id}: {attempts} final attempts already recorded (cap {cap}); "
                "escalate to the supervisor — change the reference sheet/keyframes, not another blind retry")
        ladder_pass["final_attempts"] = attempts
    return ladder_pass
