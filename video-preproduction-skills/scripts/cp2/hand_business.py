"""Hand business in the sidecar (DES-62 §4.9): `segments[].hand_business = {hand, gesture, object?, hand_rule?, visibility, mitigation?, accepted_risk?}`.

`incidental`  the hand is on screen but not the story: one gesture phrase joins the intent block (the opposite-hand state stays with L30).
`primary`     the hand carries the emotion in a close-up. That is a high-risk shot (M3 `hand_closeup`), so it is never compiled silently:
              it needs a mitigation path (still_motion | single_hand_single_prop | crop_fingers) or a recorded `accepted_risk`.
              With `still_motion` the hand comes from an approved still, so no gesture phrase goes into the video prompt.
"""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

HANDS = ("left", "right", "both")
VISIBILITY = ("incidental", "primary")
MITIGATIONS = ("still_motion", "single_hand_single_prop", "crop_fingers")
MATRIX = Path(__file__).resolve().parents[2] / "performance-director/references/hand-business-matrix.csv"
_HAND_KO = {"left": "왼손", "right": "오른손", "both": "두 손"}


def load_matrix(path: Path = MATRIX) -> dict[str, dict]:
    with path.open(newline="", encoding="utf-8") as f:
        return {r["hand_rule"]: r for r in csv.DictReader(f)}


def entries(side: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    return [(shot.get("cut", "?"), seg["hand_business"]) for shot in side.get("shots", []) for seg in shot.get("segments", []) if seg.get("hand_business")]


def validate_one(hb: Any, matrix: dict[str, dict] | None = None) -> list[str]:
    if not isinstance(hb, dict):
        return ["hand_business must be an object"]
    errs = []
    if hb.get("hand") not in HANDS:
        errs.append(f"hand must be one of {HANDS}")
    if hb.get("visibility") not in VISIBILITY:
        errs.append(f"visibility must be one of {VISIBILITY}")
    if not (hb.get("gesture") or hb.get("hand_rule")):
        errs.append("needs gesture or hand_rule")
    if hb.get("hand_rule") and matrix is not None and hb["hand_rule"] not in matrix:
        errs.append(f"unknown hand_rule {hb['hand_rule']!r}")
    if "mitigation" in hb and hb["mitigation"] not in MITIGATIONS:
        errs.append(f"mitigation must be one of {MITIGATIONS}")
    if "accepted_risk" in hb and not str(hb["accepted_risk"]).strip():
        errs.append("accepted_risk needs a reason")
    return errs


def validate(side: dict[str, Any]) -> list[str]:
    m = load_matrix()
    return [f"{cut}: {e}" for cut, hb in entries(side) for e in validate_one(hb, m)]


def unmitigated_primary(side: dict[str, Any]) -> list[str]:
    return [cut for cut, hb in entries(side) if hb.get("visibility") == "primary" and not hb.get("mitigation") and not str(hb.get("accepted_risk") or "").strip()]


def clause(side: dict[str, Any]) -> str:
    """Gesture phrases for the video prompt. Raises ValueError for a `primary` hand with neither mitigation nor accepted_risk."""
    bad = unmitigated_primary(side)
    if bad:
        raise ValueError(f"hand_business is primary (a hand close-up is high risk) with no mitigation and no accepted_risk in {', '.join(bad)}: "
                         f"choose one of {MITIGATIONS} or record accepted_risk")
    matrix = load_matrix()
    parts = []
    for _, hb in entries(side):
        if validate_one(hb, matrix):
            continue
        if hb.get("mitigation") == "still_motion":
            continue                                           # the hand comes from an approved still; the video prompt does not describe it
        gesture = hb.get("gesture") or matrix[hb["hand_rule"]]["gesture"]
        text = f"{_HAND_KO[hb['hand']]}: {gesture}"
        if hb["hand"] != "both" and hb.get("object"):
            text += " 반대 손은 비어 있다"
        parts.append(text.rstrip(".") + ".")
    return " ".join(parts)
