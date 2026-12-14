#!/usr/bin/env python3
"""LOC acoustic profile (DES-61 §4.6): reverberation class, noise floor and an impulse-response candidate.

  DS01  adjacent cuts of one scene change acoustic profile (rt60 class or interior/exterior) without a transition_rule
  DS02  the impulse-response candidate is not in the media-source registry or its commercial use is not confirmed
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

RT60 = ("dry", "room", "hall")          # <0.3 s | 0.3-0.8 s | >1.2 s (DES-61 §4.6)
DISTANCE = {"ECU": "close", "CU": "close", "MCU": "close", "MS": "medium", "OTS": "medium", "MFS": "medium",
            "FS": "far", "WS": "far", "EWS": "far", "ELS": "far"}
CONFIRMED_USE = ("yes", "conditional", "per_item")


def validate(p: dict) -> list[str]:
    errs: list[str] = []
    if p.get("rt60_class") not in RT60:
        errs.append(f"rt60_class must be one of {RT60}")
    if not isinstance(p.get("interior"), bool):
        errs.append("interior must be true or false")
    nf = p.get("noise_floor_layer")
    if nf is not None and not re.fullmatch(r"AMB-\d+(?:@v\d+)?", str(nf)):
        errs.append("noise_floor_layer must be an AMB artifact id like AMB-01")
    ir = p.get("ir_candidate")
    if ir is not None and not (isinstance(ir, dict) and ir.get("source_id")):
        errs.append("ir_candidate must be {source_id: ...} or null")
    return errs


def mic_distance(shot_size: str | None) -> str | None:
    """Direct/reverb balance hint from shot size; unknown sizes stay unknown (no default)."""
    return DISTANCE.get((shot_size or "").strip().upper())


def ir_license_findings(p: dict, registry_path: Path) -> list[dict]:
    """DS02 findings for the impulse-response candidate (empty when there is no candidate)."""
    ir = p.get("ir_candidate")
    if not ir:
        return []

    def f(msg):
        return [{"code": "DS02", "severity": "warning", "message": msg}]

    if not registry_path.is_file():
        return f(f"media-source registry not found, cannot confirm {ir['source_id']}")
    with registry_path.open(newline="", encoding="utf-8") as fh:
        rows = {r["source_id"]: r for r in csv.DictReader(fh)}
    row = rows.get(ir["source_id"])
    if row is None:
        return f(f"{ir['source_id']} is not in the media-source registry")
    if row.get("commercial_use") not in CONFIRMED_USE:
        return f(f"{ir['source_id']} commercial_use is {row.get('commercial_use')!r}, not confirmed")
    return []


def check_cuts(cuts: list[dict], profiles: dict[str, dict]) -> list[dict]:
    findings: list[dict] = []
    locs = []
    for c in cuts:
        ids = [t for t in re.findall(r"LOC-\d+", c.get("location", "")) if t in profiles]
        locs.append(ids[0] if ids else None)
    for i in range(1, len(cuts)):
        a, b = cuts[i - 1], cuts[i]
        if a.get("scene") != b.get("scene") or not locs[i - 1] or not locs[i] or locs[i - 1] == locs[i]:
            continue
        pa, pb = profiles[locs[i - 1]], profiles[locs[i]]
        if (pa["rt60_class"], pa["interior"]) != (pb["rt60_class"], pb["interior"]) and not (b.get("transition_rule") or "").strip():
            findings.append({"code": "DS01", "severity": "warning", "cut": b["cut"],
                             "message": f"{a['cut']} -> {b['cut']}: acoustic profile changes ({pa['rt60_class']}/{'in' if pa['interior'] else 'out'} -> "
                                        f"{pb['rt60_class']}/{'in' if pb['interior'] else 'out'}) without a transition_rule"})
    return findings
