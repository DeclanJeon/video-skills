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
import sys
from pathlib import Path
from typing import ClassVar, Literal, cast

from pydantic import BaseModel, ConfigDict, TypeAdapter, ValidationError

from production.models import ContractError

_PRE_SCRIPTS = Path(__file__).resolve().parents[2] / "video-preproduction-skills" / "scripts"

POLICY_NAME = "draft-policy.json"


def _read_json(path: Path) -> dict[str, object]:
    raw: object = json.loads(path.read_text(encoding="utf-8"))  # pyright: ignore[reportAny]
    if not isinstance(raw, dict):
        raise ContractError("draft_ladder", f"{path.name} is not a JSON object")
    return cast("dict[str, object]", raw)


class _Strict(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(extra="ignore")


class DraftPolicy(_Strict):
    clips: list[str] = []
    all: bool = False
    max_final_attempts: int | None = None


class DraftReview(_Strict):
    status: Literal["pass", "fail", "draft_unsupported", "blocking"] | str = ""
    reason: str = ""


def load_policy(project: Path) -> DraftPolicy | None:
    path = project / POLICY_NAME
    if not path.is_file():
        return None
    try:
        return TypeAdapter(DraftPolicy).validate_python(_read_json(path))
    except ValidationError as error:
        raise ContractError("draft_ladder", f"{POLICY_NAME} is invalid: {error}") from error


def in_scope(policy: DraftPolicy, clip_id: str) -> bool:
    return policy.all or clip_id in policy.clips


def review_path(project: Path, clip_id: str) -> Path:
    return project / "drafts" / f"{clip_id}.review.json"


def _load_review(path: Path) -> DraftReview:
    try:
        return TypeAdapter(DraftReview).validate_python(_read_json(path))
    except ValidationError:
        return DraftReview()


def enforce_draft_ladder(project: Path, clip_id: str) -> dict[str, object]:
    """Fail-closed check run at reservation time. Returns the review/waiver when passing."""
    project = project.resolve()
    policy = load_policy(project)
    if policy is None or not in_scope(policy, clip_id):
        return {"ok": True, "scope": "out"}
    path = review_path(project, clip_id)
    review = _load_review(path) if path.is_file() else DraftReview()
    if review.status == "pass":
        ladder_pass: dict[str, object] = {"ok": True, "scope": "in", "draft": "pass"}
    elif review.status == "draft_unsupported" and review.reason.strip():
        ladder_pass = {"ok": True, "scope": "in", "draft": "waived", "reason": review.reason}
    elif not path.is_file():
        raise ContractError(
            "draft_ladder",
            f"{clip_id}: no draft review at drafts/{clip_id}.review.json; run and review a cheap draft first, or record status=draft_unsupported with a reason for models without a draft tier")
    else:
        raise ContractError(
            "draft_ladder",
            f"{clip_id}: draft review status is {review.status!r}; fix blocking/identity/props in the draft tier before spending on final renders")
    cap = policy.max_final_attempts
    if cap is not None and cap >= 1:
        if str(_PRE_SCRIPTS) not in sys.path:
            sys.path.insert(0, str(_PRE_SCRIPTS))
        try:
            from cp2 import credit_spend  # type: ignore[import-not-found]  # noqa: PLC0415
        except ImportError as error:
            raise ContractError("draft_ladder", f"spend ledger unavailable ({error})") from error
        attempts: int = credit_spend.final_attempts_for(project, clip_id)
        if attempts >= cap:
            raise ContractError(
                "draft_ladder",
                f"{clip_id}: {attempts} final attempts already recorded (cap {cap}); escalate to the supervisor — change the reference sheet/keyframes, not another blind retry")
        ladder_pass["final_attempts"] = attempts
    return ladder_pass
