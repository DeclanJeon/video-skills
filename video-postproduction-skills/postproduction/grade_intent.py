"""Whether the brief's colour intent may be applied (DES-61 §5, QA H5).

The main post path changes colour only inside the authority's `allowed_changes`. A brief that carries a `grade_intent` but
no colour permission is not an error: the intent is ignored and reported, never applied silently.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from postproduction.edit_models import Change, EditAuthority, EditBrief


@dataclass(frozen=True, slots=True)
class Applicability:
    applies: bool
    reason: str
    reported: bool = False
    targets: dict[str, str] = field(default_factory=dict)


def applicability(brief: EditBrief, authority: EditAuthority) -> Applicability:
    gi = brief.grade_intent
    if gi is None:
        return Applicability(False, "no grade_intent in the brief")
    if Change.COLOR not in authority.allowed_changes:
        return Applicability(False, "authority does not allow colour changes: grade_intent ignored", reported=True)
    targets: dict[str, str] = {}
    for name, value in (("color_temp", gi.color_temp), ("palette_role", gi.palette_role), ("contrast_ratio", gi.contrast_ratio), ("saturation", gi.saturation)):
        if value:
            targets[name] = value
    if not targets:
        return Applicability(False, "grade_intent has no targets", reported=True)
    return Applicability(True, "authority allows colour changes", targets=targets)
