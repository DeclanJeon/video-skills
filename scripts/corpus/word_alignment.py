#!/usr/bin/env python3
"""Utterance timing from word-level timestamps (DES-62 E5-6, E12-13). Complements caption_timing.py, which only had word STARTS.

Word start/end times come from Whisper's cross-attention word timestamps (openai-whisper, MIT; model weights live outside the repo). They are an estimate: Whisper times
speech it hears, it also hears sung or loud music as words, and it can be off by a few hundred ms. Nothing here is a ground truth of the audio.

  utterances(words)       merge words into utterances; a gap >= UTTERANCE_GAP_S between one word's end and the next word's start starts a new one
  pre_speech_gaps(utts)   silence-ish gap before each utterance (start - previous utterance end; the first utterance's gap is its start time)
  cut_leads(utts, cuts)   lead = utterance end - the first cut at or after the utterance start (the `cut_timing_check` convention: positive = the line's tail plays
                          over the next shot). Cuts outside any utterance window are not paired.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

UTTERANCE_GAP_S = 0.5     # starting value (hypothesis)
MAX_PAIR_S = 3.0          # a cut more than this after an utterance start is not "that line's cut"


def utterances(words: list[list], gap: float = UTTERANCE_GAP_S) -> list[tuple[float, float]]:
    out: list[list[float]] = []
    for _, s, e in sorted(words, key=lambda w: w[1]):
        if e < s:
            continue
        if out and s - out[-1][1] < gap:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return [(a, b) for a, b in out]


def pre_speech_gaps(utts: list[tuple[float, float]]) -> list[float]:
    prev = 0.0
    out = []
    for s, e in utts:
        out.append(round(max(0.0, s - prev), 3))
        prev = e
    return out


def cut_leads(utts: list[tuple[float, float]], cuts: list[float]) -> list[dict]:
    out = []
    for s, e in utts:
        c = next((x for x in sorted(cuts) if x >= s), None)
        if c is None or c - s > MAX_PAIR_S + (e - s):
            continue
        out.append({"start": s, "end": e, "cut": c, "lead": round(e - c, 3), "length": round(e - s, 3)})
    return out


def quant(v: list[float]) -> dict | None:
    return {"n": len(v), **{f"p{int(q * 100)}": round(float(np.quantile(v, q)), 3) for q in (0.1, 0.25, 0.5, 0.75, 0.9)}} if v else None


def summarize(per_video: dict[str, dict]) -> dict:
    ok = {k: v for k, v in per_video.items() if v["utterances"]}
    gaps = [g for v in ok.values() for g in v["pre_gaps"][1:]]                    # the first gap is just the start offset
    leads = [x["lead"] for v in ok.values() for x in v["leads"]]
    return {"videos": len(per_video), "videos_with_speech": len(ok), "utterances": sum(len(v["utterances"]) for v in ok.values()),
            "first_speech_s": quant([v["utterances"][0][0] for v in ok.values()]), "pre_speech_gap_s": quant(gaps), "lead_s": quant(leads),
            "share_cut_before_line_end": round(sum(1 for x in leads if x > 0) / len(leads), 3) if leads else None,
            "share_dead_air_over_0_5s": round(sum(1 for x in leads if x < -0.5) / len(leads), 3) if leads else None}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--align", type=Path, required=True)
    ap.add_argument("--measures", type=Path, nargs="+", required=True)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    cuts = {m["file"][:-4]: m.get("cuts") or [] for p in a.measures for m in json.loads(p.read_text(encoding="utf-8"))}
    asl = {m["file"][:-4]: m.get("asl_s") for p in a.measures for m in json.loads(p.read_text(encoding="utf-8"))}
    per = {}
    for vid, words in json.loads(a.align.read_text(encoding="utf-8")).items():
        if isinstance(words, dict):
            continue
        u = utterances(words)
        per[vid] = {"utterances": u, "pre_gaps": pre_speech_gaps(u), "leads": cut_leads(u, cuts.get(vid, [])), "asl": asl.get(vid)}
    res = {"all": summarize(per)}
    vals = sorted(v["asl"] for v in per.values() if v["asl"] is not None)
    if len(vals) >= 9:
        lo, hi = float(np.quantile(vals, 1 / 3)), float(np.quantile(vals, 2 / 3))
        res["asl_tertiles_s"] = [round(lo, 2), round(hi, 2)]
        res["by_asl_tertile"] = {"fast": summarize({k: v for k, v in per.items() if v["asl"] is not None and v["asl"] < lo}),
                                 "medium": summarize({k: v for k, v in per.items() if v["asl"] is not None and lo <= v["asl"] < hi}),
                                 "slow": summarize({k: v for k, v in per.items() if v["asl"] is not None and v["asl"] >= hi})}
    text = json.dumps(res, ensure_ascii=False, indent=1)
    a.out.write_text(text, encoding="utf-8") if a.out else print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
