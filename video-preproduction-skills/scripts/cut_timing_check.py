#!/usr/bin/env python3
"""Cut timing against dialogue ends (DES-62 §4.15): `lead = line_end - cut_boundary`.

lead > 0  the cut comes before the line ends: the tail of the line plays over the next shot (an L-cut)
lead = 0  the cut falls exactly at the line's end
lead < 0  the line ended |lead| seconds before the cut (dead air before the cut)

  CT01  `fast` profile: dead air before the cut longer than the allowance
  CT02  lead above the upper bound of the J/L-cut budget (DES-31 §4: 0.8 s)
  CT03  `fast` profile: too few boundaries land in the target band
  CT04  the cut falls early in a long line (most of the line plays over the next shot)

Needs the speech-timing block (the same one timeline_check reads). A profile whose target is null is not checked.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
PROFILES = Path(__file__).resolve().parents[2] / "references" / "cut-timing-profiles.yaml"
DEAD_AIR_MAX_S = 0.5            # starting values (hypotheses)
BAND_SHARE_MIN = 0.5
EARLY_CUT_SHARE = 0.6


def load_profiles(path: Path = PROFILES) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def audio_lead_frames(lead_s: float, fps: int) -> int:
    """`audio_lead_frames` for finish_ops.crossfade_join: the whole frames by which audio runs ahead into the next shot."""
    if fps <= 0:
        raise ValueError("fps must be positive")
    return max(0, round(lead_s * fps))


def line_leads(rows: list[dict], speech: list[dict]) -> list[dict]:
    ends = {r["cut"]: (float(r["t_start"]), float(r["t_end"])) for r in rows}
    boundaries = sorted({e for _, e in ends.values()})
    out = []
    for cue in speech:
        start, end = float(cue["start"]), float(cue["end"])
        b = next((x for x in boundaries if x >= start), None)
        if b is None or b >= max(ends[c][1] for c in ends):          # the last boundary is the end of the video, not a cut
            continue
        out.append({"ids": cue["ids"], "start": start, "end": end, "boundary": b, "lead": round(end - b, 3), "length": round(end - start, 3)})
    return out


def check(rows: list[dict], speech: list[dict], header: dict, cfg: dict | None = None) -> list[dict]:
    cfg = cfg or load_profiles()
    name = (header.get("cut_timing") or "").strip()
    if not name:
        return []
    prof = cfg["profiles"].get(name)
    if prof is None:
        return [{"code": "CT01", "severity": "warning", "message": f"unknown cut_timing profile {name!r}; known: {sorted(cfg['profiles'])}"}]
    leads = line_leads(rows, speech)
    out: list[dict] = []
    target, tol = prof.get("lead_target_s"), prof.get("lead_tolerance_s")
    upper = cfg["bounds"]["lead_max_s"]
    for x in leads:
        if x["lead"] > upper:
            out.append({"code": "CT02", "severity": "warning", "ids": x["ids"], "message": f"{'+'.join(x['ids'])}: lead {x['lead']:g}s exceeds the J/L-cut budget {upper:g}s"})
        if x["length"] > 0 and x["lead"] > 0 and x["lead"] / x["length"] > EARLY_CUT_SHARE:
            out.append({"code": "CT04", "severity": "warning", "ids": x["ids"], "message": f"{'+'.join(x['ids'])}: the cut falls early; {x['lead']:g}s of a {x['length']:g}s line plays over the next shot"})
    if target is None:
        return out                                         # standard/slow are not measured yet: only the shared bounds apply
    for x in leads:
        if -x["lead"] > DEAD_AIR_MAX_S:
            out.append({"code": "CT01", "severity": "warning", "ids": x["ids"], "message": f"{'+'.join(x['ids'])}: {-x['lead']:g}s of dead air before the cut (> {DEAD_AIR_MAX_S:g}s) in profile {name}"})
    if leads:
        inside = sum(1 for x in leads if abs(x["lead"] - target) <= tol)
        if inside / len(leads) < BAND_SHARE_MIN:
            out.append({"code": "CT03", "severity": "warning", "message": f"only {inside}/{len(leads)} boundaries land within {target:g}+/-{tol:g}s of the line end (profile {name}, confidence {prof['confidence']})"})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--index", type=Path, required=True)
    ap.add_argument("--script", type=Path, required=True, help="screenplay with the speech-timing block")
    ap.add_argument("--header", type=Path, required=True)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    from timeline_check import read_speech
    with a.index.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    found = check(rows, read_speech(a.script), json.loads(a.header.read_text(encoding="utf-8")))
    print(json.dumps(found, ensure_ascii=False, indent=1) if a.json else "\n".join(f"{f['severity']} {f['code']} {f['message']}" for f in found) or "OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
