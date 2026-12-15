#!/usr/bin/env python3
"""Speech-onset timing from YouTube auto-caption VTT files (DES-62 E5-6, E12-13). Descriptive, and weaker than it looks.

The only timing an auto caption gives is the START of each word (inline `<hh:mm:ss.mmm>` tags; the first word of a cue starts at the cue start). Word ENDS are not
published, so nothing here knows when a line stops. Two honest consequences:
  - `onset_gaps_s` (next word start - this word start) are UPPER bounds of the silence between words; only gaps >= PAUSE_MIN_S are kept, a pause estimate, not a measured silence.
  - `cut_vs_speech` tells where a cut falls relative to word starts. It cannot give the `cut_lead` of cut_timing_check (line end - cut), so the `standard`/`slow` lead profiles stay null.
ASR timing also lags the audio and mis-hears music/singing; captions exist for only some videos.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import numpy as np

TS = re.compile(r"<(\d\d):(\d\d):(\d\d\.\d+)>")
CUE = re.compile(r"(\d\d):(\d\d):(\d\d\.\d+) --> ")
PAUSE_MIN_S = 0.8        # starting value: a word-onset gap this long is treated as a pause between utterances
IN_WORD_S = 0.25         # a cut within this long after a word start is "inside a word"


def _sec(h, m, s) -> float:
    return int(h) * 3600 + int(m) * 60 + float(s)


def word_onsets(vtt: str) -> list[float]:
    """Sorted unique word start times. The plain first-line echo of rolling captions carries no tags and is skipped."""
    onsets: list[float] = []
    lines = vtt.splitlines()
    for i, line in enumerate(lines):
        m = CUE.match(line)
        if not m:
            continue
        start = _sec(*m.groups())
        for body in lines[i + 1:i + 4]:
            if body == "" or CUE.match(body):
                break
            if TS.search(body):
                stamps = [_sec(*t) for t in TS.findall(body)]
                onsets += [start] + stamps
    return sorted({round(t, 3) for t in onsets})


def pauses(onsets: list[float]) -> list[float]:
    return [round(b - a, 3) for a, b in zip(onsets, onsets[1:]) if b - a >= PAUSE_MIN_S]


def cut_vs_speech(onsets: list[float], cut_times: list[float]) -> list[dict]:
    out = []
    for c in cut_times:
        before = [t for t in onsets if t <= c]
        after = [t for t in onsets if t > c]
        out.append({"cut": c, "since_last_onset_s": round(c - before[-1], 3) if before else None, "until_next_onset_s": round(after[0] - c, 3) if after else None})
    return out


def video_stats(vtt: str, cut_times: list[float]) -> dict:
    on = word_onsets(vtt)
    cv = cut_vs_speech(on, cut_times) if on else []
    return {"n_words": len(on), "first_onset_s": on[0] if on else None, "pauses_s": pauses(on),
            "cuts_inside_word": sum(1 for c in cv if c["since_last_onset_s"] is not None and c["since_last_onset_s"] <= IN_WORD_S), "n_cuts": len(cv),
            "cuts_in_pause": sum(1 for c in cv if c["since_last_onset_s"] is not None and c["until_next_onset_s"] is not None and c["until_next_onset_s"] + c["since_last_onset_s"] >= PAUSE_MIN_S)}


def quant(values: list[float]) -> dict | None:
    return {"n": len(values), **{f"p{int(q * 100)}": round(float(np.quantile(values, q)), 3) for q in (0.1, 0.25, 0.5, 0.75, 0.9)}} if values else None


def aggregate(per_video: dict[str, dict]) -> dict:
    with_words = {k: v for k, v in per_video.items() if v["n_words"] >= 5}
    pa = [p for v in with_words.values() for p in v["pauses_s"]]
    cuts = sum(v["n_cuts"] for v in with_words.values())
    return {"videos_with_captions": len(with_words), "videos_total": len(per_video), "first_onset_s": quant([v["first_onset_s"] for v in with_words.values()]),
            "pause_gap_s": quant(pa), "pauses_per_video": quant([float(len(v["pauses_s"])) for v in with_words.values()]),
            "cuts": cuts, "share_cuts_inside_word": round(sum(v["cuts_inside_word"] for v in with_words.values()) / cuts, 3) if cuts else None,
            "share_cuts_in_pause": round(sum(v["cuts_in_pause"] for v in with_words.values()) / cuts, 3) if cuts else None}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--vtt-dir", type=Path, required=True)
    ap.add_argument("--measures", type=Path, nargs="+", required=True)
    ap.add_argument("--ids", type=Path, required=True)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    cuts = {m["file"][:-4]: m.get("cuts") or [] for p in a.measures for m in json.loads(p.read_text(encoding="utf-8"))}
    per = {}
    for vid in a.ids.read_text(encoding="utf-8").split():
        f = a.vtt_dir / f"{vid}.ko-orig.vtt"
        if f.is_file():
            per[vid] = video_stats(f.read_text(encoding="utf-8"), cuts.get(vid, []))
    res = aggregate(per)
    text = json.dumps(res, ensure_ascii=False, indent=1)
    a.out.write_text(text, encoding="utf-8") if a.out else print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
