#!/usr/bin/env python3
"""Who holds the upper hand, cut by cut, and when it flips (DES-62 §4.16). Structure only, never a judgement of quality.

Each emotion row's `power_relation` is mapped (power-relation-map.csv) to a speaker/listener delta. For a pair (A, B) appearing together on
screen, the first listed on-screen character is the subject of the row, so s = subject_delta - other_delta, signed to A's point of view.

  RD01  a conflict scene shows no change of standing between a pair (flat)
  RD02  a flip arrives with no trigger (none of the 2 cuts before/after carries `beats`, `status_shift`, `new_info` or `stakes_ref`)
  RD03  more flips in a scene than the starting allowance (1 per 10 s)
  RD04  the target emotion implies a reversal (joy/pride) but the last scene has no flip

Values marked `unknown` or `false` in the map never take part: nothing is guessed about them.
"""
from __future__ import annotations

import argparse
import csv
import itertools
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
PRE = Path(__file__).resolve().parents[1]
MAP = PRE / "performance-director/references/power-relation-map.csv"
FLIPS_PER_SECOND = 1 / 10        # starting allowance (hypothesis): one flip per 10 s of scene
CHR = re.compile(r"CHR-\d+")
TRIGGER_FIELDS = ("beats", "status_shift", "new_info", "stakes_ref")
TRIGGER_WINDOW = 2
CHAR_FIELDS = ("characters", "speakers_onscreen")     # optional board columns; rows naming fewer than two characters are skipped


def load_map(path: Path = MAP) -> dict[str, dict]:
    with path.open(newline="", encoding="utf-8") as f:
        return {r["power_relation"]: r for r in csv.DictReader(f)}


def score(power: str, subject: str, a: str, pmap: dict[str, dict]) -> int | None:
    """Standing of `a` over the other party, or None when the relation is not interpersonal/known."""
    m = pmap.get(power)
    if not m or m["interpersonal"] != "true":
        return None
    s = int(m["speaker_delta"]) - int(m["listener_delta"])
    return s if subject == a else -s


def scene_of(r: dict) -> str:
    return (r.get("scene") or "").strip() or (re.match(r"^(S\d+)-", r.get("cut", "")) or [None, "?"])[1]


def curves(rows: list[dict], emotions: dict[str, dict], pmap: dict[str, dict]) -> dict[tuple[str, str, str], list[dict]]:
    out: dict[tuple[str, str, str], list[dict]] = {}
    for r in rows:
        e = emotions.get((r.get("emotion_id") or "").strip())
        chars = list(dict.fromkeys(CHR.findall(" ".join(r.get(k) or "" for k in CHAR_FIELDS))))
        if not e or len(chars) < 2:
            continue
        subject = chars[0]
        for a, b in itertools.combinations(sorted(chars), 2):
            if subject not in (a, b):
                continue
            s = score(e["power_relation"], subject, a, pmap)
            if s is not None:
                out.setdefault((scene_of(r), a, b), []).append({"cut": r["cut"], "s": s, "row": r, "category": e["category"]})
    return out


def flips(points: list[dict]) -> list[dict]:
    """Sign changes of s; a zero between two signs counts as one flip (neutral pass)."""
    out, last = [], None
    for p in points:
        sign = (p["s"] > 0) - (p["s"] < 0)
        if sign == 0:
            continue
        if last is not None and sign != last["sign"]:
            out.append({"cut": p["cut"], "from": last["cut"], "to_sign": sign, "neutral_pass": any(q["s"] == 0 for q in points if last["idx"] < q["idx"] < p["idx"])})
        last = {"sign": sign, "cut": p["cut"], "idx": p["idx"]}
    return out


def check_board(rows: list[dict], emotions: dict[str, dict], pmap: dict[str, dict] | None = None, target_family: str | None = None) -> dict:
    pmap = pmap or load_map()
    cv = curves(rows, emotions, pmap)
    findings: list[dict] = []
    status_curve: dict[str, list[int]] = {}
    scene_span: dict[str, list[float]] = {}
    for r in rows:
        try:
            sp = scene_span.setdefault(scene_of(r), [float(r["t_start"]), float(r["t_end"])])
            sp[0], sp[1] = min(sp[0], float(r["t_start"])), max(sp[1], float(r["t_end"]))
        except (KeyError, ValueError):
            pass
    flips_by_scene: dict[str, int] = {}
    for (scene, a, b), pts in cv.items():
        for i, p in enumerate(pts):
            p["idx"] = i
        status_curve[f"{scene}:{a}~{b}"] = [p["s"] for p in pts]
        fl = flips(pts)
        flips_by_scene[scene] = flips_by_scene.get(scene, 0) + len(fl)
        if len(pts) >= 3 and any(p["category"] == "dialogue_conflict" for p in pts) and len({p["s"] for p in pts}) == 1:
            findings.append({"code": "RD01", "severity": "warning", "scene": scene, "pair": [a, b], "message": f"{scene} {a}~{b}: standing never changes over {len(pts)} cuts (always {pts[0]['s']:+d})"})
        order = [r["cut"] for r in rows]
        for f in fl:
            i = order.index(f["cut"])
            near = rows[max(0, i - TRIGGER_WINDOW):i + TRIGGER_WINDOW + 1]
            if not any((x.get(k) or "").strip() for x in near for k in TRIGGER_FIELDS):
                findings.append({"code": "RD02", "severity": "warning", "scene": scene, "pair": [a, b], "cut": f["cut"], "message": f"{scene} {a}~{b}: standing flips at {f['cut']} with no beat, status_shift, new_info or stakes_ref within {TRIGGER_WINDOW} cuts"})
    for scene, n in flips_by_scene.items():
        span = scene_span.get(scene)
        if span and span[1] > span[0]:
            allowed = max(1, int((span[1] - span[0]) * FLIPS_PER_SECOND))
            if n > allowed:
                findings.append({"code": "RD03", "severity": "warning", "scene": scene, "message": f"{scene}: {n} standing flips in {span[1] - span[0]:g}s (> {allowed})"})
    if target_family in ("joy", "pride") and cv:
        last_scene = scene_of(rows[-1])
        if flips_by_scene.get(last_scene, 0) == 0 and any(k[0] == last_scene for k in cv):
            findings.append({"code": "RD04", "severity": "info", "scene": last_scene, "message": f"target family {target_family!r} implies a reversal but {last_scene} has no change of standing"})
    return {"status_curve": status_curve, "flips": flips_by_scene, "findings": findings}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--board", type=Path, required=True)
    ap.add_argument("--target-family")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    import direction_matrix as dm
    with a.board.open(newline="", encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f) if (r.get("cut") or "").strip()]
    res = check_board(rows, dm.load_direction_indexes()["emotion"], target_family=a.target_family)
    print(json.dumps(res, ensure_ascii=False, indent=1) if a.json else "\n".join(f"{f['severity']} {f['code']} {f['message']}" for f in res["findings"]) or "OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
