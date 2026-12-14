#!/usr/bin/env python3
"""Silence beat before a line (DES-62 §4.4).

  suggest  a pause range suggested from a sound-matrix `silence_policy` text (a suggestion for the author, never applied)
  SB01     the measured silence before a line differs from the declared `pause_before_s` by more than the tolerance

Measuring needs the line's start time and the take's silence segments; without a line label the pause cannot be told apart
from background silence, so the check says "unmeasured" rather than guessing.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cp2 import silence  # noqa: E402

TOLERANCE_S = 0.15       # initial value (hypothesis)
RANGE = re.compile(r"(\d+(?:\.\d+)?)\s*[~\-]\s*(\d+(?:\.\d+)?)\s*초")
SINGLE = re.compile(r"(\d+(?:\.\d+)?)\s*초")


def suggest_pause(silence_policy: str) -> dict | None:
    """First duration in the text: a range gives (lo, hi), a single number gives (v, v). The text may describe a pause *after*
    an event, so the author decides whether it applies before a line."""
    m = RANGE.search(silence_policy or "")
    if m:
        lo, hi = float(m.group(1)), float(m.group(2))
    else:
        s = SINGLE.search(silence_policy or "")
        if not s:
            return None
        lo = hi = float(s.group(1))
    return {"lo_s": lo, "hi_s": hi, "basis": "emotion_rule", "note": "suggestion from a silence_policy text; confirm direction (before vs after the line)"}


def measure_pre_pause(line_start_s: float, silences: list[list[float]], edge_tol_s: float = 0.1) -> float | None:
    """Length of the silence that ends at the line's start (within `edge_tol_s`); 0.0 when sound runs right up to it."""
    if line_start_s < 0:
        raise ValueError("line_start_s must be >= 0")
    for a, b in silences:
        if abs(b - line_start_s) <= edge_tol_s:
            return round(b - a, 3)
    return 0.0


def check_segment(declared_s: float, line_start_s: float | None, silences: list[list[float]] | None, tol: float = TOLERANCE_S) -> dict | None:
    if line_start_s is None or silences is None:
        return {"code": "SB01", "severity": "info", "message": "line start or take silences missing: pre-line pause unmeasured"}
    got = measure_pre_pause(line_start_s, silences)
    if abs(got - declared_s) > tol:
        return {"code": "SB01", "severity": "warning", "message": f"declared pause {declared_s:g}s but {got:g}s measured before the line (tolerance {tol:g}s)", "measured_s": got}
    return None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sidecar", type=Path, required=True)
    a = ap.parse_args(argv)
    side = json.loads(a.sidecar.read_text(encoding="utf-8"))
    errs = silence.validate(side)
    print(json.dumps({"errors": errs, "clause": silence.clause(side)}, ensure_ascii=False, indent=1))
    return 1 if errs else 0


if __name__ == "__main__":
    raise SystemExit(main())
