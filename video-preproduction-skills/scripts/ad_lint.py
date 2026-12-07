#!/usr/bin/env python3
"""Lint an ad storyboard board (04_board/index.csv) against its ad_blueprint.json (DES-40 §4.2).

Not a drama linter: DES-31 rules (WS<=30%, CU>=35%, ASL<=3.2s) are deliberately NOT applied to ads.
Ranges come from ad-kb/ad_archetypes.json (observed min-max of the reference corpus) and are warnings.

AL01 ASL outside archetype range      AL05 shot-scale mix report (info)
AL09 dialogue does not fit the cut at a speakable rate (with --script)
AL02 closing block cut up (>=4 cuts or mean <1s)   AL06 runtime differs from duration_s
AL03 <1s cut ratio above corpus p90   AL07 morph archetype: beats spacing report (info)
AL04 blueprint time outside runtime   AL08 no cut before the closing

Exit codes: 0 no errors (--strict: no warnings either), 1 findings, 2 invalid input.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
import statistics
import sys
from pathlib import Path as _Path
from typing import Any

sys.path.insert(0, str(_Path(__file__).resolve().parent))
from cp2.speech import count_units, rate_verdict  # noqa: E402

KB = Path(__file__).resolve().parents[1] / "ad-kb"
CLOSE = {"ECU", "BCU", "CU", "MCU", "MACRO"}
WIDE = {"EWS", "WS", "WIDE", "FULL", "FS"}
MAX_BEAT_GAP_S = 18.0
LT1_P90 = 0.57  # corpus p90 of the <1s cut ratio (ad-kb/ad_thresholds.json all.pct_lt1s.p90)


def _archetypes() -> dict[str, Any]:
    return json.loads((KB / "ad_archetypes.json").read_text(encoding="utf-8"))["archetypes"]


def _speech_findings(cuts: list[tuple[float, float, str]], rows: list[dict[str, str]], speech: list[dict]) -> list[dict[str, str]]:
    """AL09: a line must fit its cut at a speakable rate (same rule the P4 gate applies to SCR speech-timing)."""
    out: list[dict[str, str]] = []
    for cue in speech:
        ids = cue.get("ids") or []
        if not ids:
            continue
        left, right = float(cue["start"]), float(cue["end"])
        covered = [c for c, (a, b, _) in zip(rows, cuts) if a < right and left < b and any(i in (c.get("dialogue") or "") for i in ids)]
        if not covered:
            out.append(dict(code="AL09", target="+".join(ids), message="speech cue does not overlap a cut that carries the line"))
            continue
        for c in covered:
            a, b, _ = cuts[rows.index(c)]
            span = min(right, b) - max(left, a)
            units, trusted = count_units(cue.get("text", ""), cue.get("lang", "ko"))
            if rate_verdict(units, span, cue.get("lang", "ko"), cue.get("mode", "normal"), cue.get("pauses", 0), trusted and units > 0) == "block":
                out.append(dict(code="AL09", target="+".join(ids), message=f"line needs {units} units in {span:.2f}s of cut {c.get('cut')} (block)"))
    return out


def lint(rows: list[dict[str, str]], bp: dict[str, Any], speech: list[dict] | None = None) -> dict[str, Any]:
    if not rows:
        raise ValueError("board CSV has 0 rows")
    cuts: list[tuple[float, float, str]] = []
    for i, row in enumerate(rows):
        try:
            t0, t1 = float(row["t_start"]), float(row["t_end"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"row {i + 1}: invalid t_start/t_end ({exc})") from exc
        if not math.isfinite(t1 - t0) or t1 <= t0:
            raise ValueError(f"row {i + 1}: non-positive duration")
        cuts.append((t0, t1, (row.get("shot_size") or "").strip().upper()))
    cuts.sort()
    runtime = cuts[-1][1]
    durs = [b - a for a, b, _ in cuts]
    asl = statistics.fmean(durs)
    code = bp["archetype"]["primary"]
    arch = _archetypes().get(code, {})
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    info: list[dict[str, str]] = []

    def warn(c: str, t: str, m: str) -> None:
        warnings.append(dict(code=c, target=t, message=m))

    morph = bool(arch.get("morph"))
    rng = (arch.get("ranges") or {}).get("asl_s") or {}
    if morph:
        beats = sorted(float(b["t"]) for b in bp.get("beats", []))
        gaps = [b - a for a, b in zip(beats, beats[1:])]
        worst = max(gaps) if gaps else None
        info.append(dict(code="AL07", target="beats", message=f"morph archetype {code}: ASL check skipped; {len(beats)} beats, max gap {worst if worst is None else round(worst, 1)}s (limit {MAX_BEAT_GAP_S}s)"))
        if worst is not None and worst > MAX_BEAT_GAP_S:
            warn("AL07", "beats", f"beat gap {worst:.1f}s > {MAX_BEAT_GAP_S}s")
    elif rng.get("min") is not None and (asl < rng["min"] or asl > rng["max"]):
        warn("AL01", "board", f"ASL {asl:.2f}s outside {code} observed range {rng['min']}-{rng['max']}s")
    lt1 = sum(1 for d in durs if d < 1.0) / len(durs)
    if lt1 > LT1_P90:
        warn("AL03", "board", f"{lt1*100:.0f}% of cuts <1s exceeds corpus p90 {LT1_P90*100:.0f}%")
    closing = bp["closing"]
    plan = float(closing["duration_s"])
    region = [min(b, runtime) - max(a, closing["start_s"]) for a, b, _ in cuts if b > closing["start_s"] + 0.05]
    tail = sum(region)
    if len(region) >= 4 or (region and statistics.fmean(region) < 1.0):
        warn("AL02", "closing", f"closing block is not a hold: {len(region)} cuts, mean {statistics.fmean(region):.2f}s (expected few, longer cuts)")
    before = [c for c in cuts if c[1] <= closing["start_s"] + 0.05]
    if len(cuts) > 1 and not before:
        warn("AL08", "closing", "no cut precedes the closing block")
    dur = float(bp["duration_s"])
    if abs(runtime - dur) >= 1.0:
        warn("AL06", "board", f"board runtime {runtime:.2f}s differs from duration_s {dur}s")
    for field in ("product_first_s", "brand_first_s"):
        v = bp.get(field)
        if v is not None and not (0 <= v <= runtime + 0.05):
            warn("AL04", field, f"{field}={v}s outside board runtime {runtime:.2f}s")
    if closing["start_s"] > runtime + 0.05:
        warn("AL04", "closing.start_s", f"closing starts at {closing['start_s']}s after board runtime {runtime:.2f}s")
    if speech:
        hints = _speech_findings(cuts, rows, speech)
        warnings.extend(h for h in hints if h["code"] == "AL09")
    sizes = [s for _, _, s in cuts if s]
    if sizes:
        cl = sum(1 for s in sizes if s in CLOSE) / len(sizes)
        wd = sum(1 for s in sizes if s in WIDE) / len(sizes)
        r = (arch.get("ranges") or {})
        info.append(dict(code="AL05", target="board", message=f"close {cl*100:.0f}% / wide {wd*100:.0f}% (archetype median close {_pct(r.get('close_pct'))} / wide {_pct(r.get('wide_pct'))}; not judged)"))
    return {
        "verdict": "PASS" if not errors else "FAIL",
        "archetype": code,
        "metrics": {"cut_count": len(cuts), "runtime_s": round(runtime, 3), "asl_s": round(asl, 3), "lt1_ratio": round(lt1, 4), "closing_hold_s": round(tail, 3)},
        "errors": errors, "warnings": warnings, "info": info,
    }


def _pct(r: dict[str, Any] | None) -> str:
    return "n/a" if not r or r.get("med") is None else f"{r['med']*100:.0f}%"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--board", type=Path, required=True, help="04_board/index.csv")
    ap.add_argument("--blueprint", type=Path, required=True, help="01_story/ad_blueprint.json")
    ap.add_argument("--script", type=Path, help="01_story/SCR*.md with a speech-timing block (enables AL09)")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--json", action="store_true", dest="as_json")
    args = ap.parse_args(argv)
    try:
        with args.board.open(newline="", encoding="utf-8-sig") as fh:
            rows = list(csv.DictReader(fh))
        bp = json.loads(args.blueprint.read_text(encoding="utf-8"))
        speech = None
        if args.script:
            import timeline_check  # noqa: PLC0415
            speech = timeline_check.read_speech(args.script)
        rep = lint(rows, bp, speech)
    except (OSError, ValueError, KeyError, csv.Error) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    if args.as_json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    else:
        m = rep["metrics"]
        print(f"DES-40 Ad Lint ({rep['archetype']}): {rep['verdict']}  cuts={m['cut_count']} ASL={m['asl_s']}s runtime={m['runtime_s']}s closing_hold={m['closing_hold_s']}s")
        for k, tag in (("errors", "ERROR"), ("warnings", "WARN "), ("info", "INFO ")):
            for f in rep[k]:
                print(f"  {tag} [{f['code']}] {f['target']}: {f['message']}")
    return 1 if rep["errors"] or (args.strict and rep["warnings"]) else 0


if __name__ == "__main__":
    raise SystemExit(main())
