#!/usr/bin/env python3
"""Hand-business checks (DES-62 §4.9). Structure only: hands are never measured here (no detector on this host; unmeasured, a person judges).

  HB01  `primary` hand close-up with no mitigation path and no accepted_risk
  HB02  the shot is wider than the gesture's `min_shot_size` (the hand will not read)
  HB03  the cut is shorter than the gesture's `readable_duration_s`
  HB04  the cut's emotion_id is not one the gesture row lists (a manual `override_reason` turns it into info)
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cp2 import hand_business as hb  # noqa: E402

SIZE_ORDER = ["macro", "ecu", "cu", "mcu", "ms", "fs", "ws", "ews"]      # tight -> wide; topdown has no rank and is never judged


def size_rank(name: str) -> int | None:
    n = (name or "").strip().lower()
    return SIZE_ORDER.index(n) if n in SIZE_ORDER else None


def check_cut(cut: str, entry: dict, emotion_id: str, shot_size: str, duration_s: float | None, matrix: dict[str, dict]) -> list[dict]:
    out: list[dict] = []
    if entry.get("visibility") == "primary" and not entry.get("mitigation") and not str(entry.get("accepted_risk") or "").strip():
        out.append({"code": "HB01", "severity": "warning", "cut": cut, "message": f"{cut}: primary hand close-up has no mitigation (one of {hb.MITIGATIONS}) and no accepted_risk"})
    row = matrix.get(entry.get("hand_rule") or "")
    if row is None:
        if entry.get("hand_rule"):
            out.append({"code": "HB04", "severity": "info", "cut": cut, "message": f"{cut}: unknown hand_rule {entry['hand_rule']!r}"})
        return out
    need, have = size_rank(row["min_shot_size"]), size_rank(shot_size)
    if have is None:
        out.append({"code": "HB02", "severity": "info", "cut": cut, "message": f"{cut}: shot size {shot_size!r} has no rank: legibility unmeasured"})
    elif need is not None and have > need:
        out.append({"code": "HB02", "severity": "warning", "cut": cut, "message": f"{cut}: {row['gesture']} needs {row['min_shot_size']} or tighter, the shot is {shot_size}"})
    if duration_s is not None and duration_s < float(row["readable_duration_s"]):
        out.append({"code": "HB03", "severity": "warning", "cut": cut, "message": f"{cut}: {duration_s:g}s is shorter than the {row['readable_duration_s']}s the gesture needs to read"})
    if emotion_id and emotion_id not in row["emotion_id"].split("|"):
        reason = str(entry.get("override_reason") or "").strip()
        out.append({"code": "HB04", "severity": "info" if reason else "warning", "cut": cut,
                    "message": f"{cut}: {emotion_id} is not among {row['emotion_id']} for {entry['hand_rule']}" + (f" (override: {reason})" if reason else "")})
    return out


def check_project(rows: list[dict], side: dict, matrix: dict[str, dict] | None = None) -> list[dict]:
    matrix = matrix or hb.load_matrix()
    by_cut = {r["cut"]: r for r in rows}
    out: list[dict] = []
    for cut, entry in hb.entries(side):
        r = by_cut.get(cut, {})
        try:
            dur = float(r["t_end"]) - float(r["t_start"])
        except (KeyError, ValueError):
            dur = None
        out += check_cut(cut, entry, (r.get("emotion_id") or "").strip(), r.get("shot_size", ""), dur, matrix)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--board", type=Path, required=True)
    ap.add_argument("--sidecar", type=Path, required=True)
    a = ap.parse_args(argv)
    with a.board.open(newline="", encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f) if (r.get("cut") or "").strip()]
    found = check_project(rows, json.loads(a.sidecar.read_text(encoding="utf-8")))
    print("\n".join(f"{f['severity']} {f['code']} {f['message']}" for f in found) or "OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
