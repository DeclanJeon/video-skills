#!/usr/bin/env python3
"""Project-level target emotion (DES-62 §4.1): the one feeling the viewer should leave with.

  TE01  more than one target (a target is a single value)
  TE02  the last scene's emotion is far from the target (PAD distance, else family mismatch)
  TE03  a target is set but SYN has no "약속과 보상" content linking opening promise and ending payoff
  TE04  DNT scene notes: a scene states no feeling at all (info) or the last scene states a different family

All findings are warnings/info: the target is a planning statement, not a verdict about the finished video.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bible_blocks  # noqa: E402
import direction_matrix as dm  # noqa: E402

ALIASES = Path(__file__).resolve().parents[2] / "references" / "audience-label-aliases.yaml"
FAMILIES = dm.FAMILIES
D0 = 0.8          # initial PAD distance tolerance (hypothesis, not measured)


def load_aliases(path: Path = ALIASES) -> dict[str, dict]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))["labels"]


def parse_target(syn_text: str) -> dict | list | None:
    """The `## target_emotion` block of a SYN document; None when absent."""
    return bible_blocks.extract_any(syn_text, "target_emotion")


def normalize(target, emotions: dict[str, dict], aliases: dict[str, dict]) -> tuple[dict | None, list[dict]]:
    findings: list[dict] = []

    def f(code, msg, sev="warning"):
        findings.append({"code": code, "severity": sev, "message": msg})

    if target is None:
        return None, findings
    if isinstance(target, list):
        f("TE01", f"target_emotion lists {len(target)} values; a target is a single value")
        target = target[0] if target else None
        if not isinstance(target, dict):
            return None, findings
    if not isinstance(target, dict):
        f("TE01", "target_emotion must be an object")
        return None, findings
    keys = [k for k in ("id", "family", "audience_label") if target.get(k)]
    if len(keys) > 1 and not (keys == ["family", "audience_label"] or keys == ["id", "audience_label"]):
        f("TE01", f"target_emotion gives several targets at once ({keys}); choose one")
    family, eid = target.get("family"), target.get("id")
    if eid and eid not in emotions:
        f("TE01", f"unknown emotion id {eid}")
        eid = None
    if target.get("audience_label"):
        a = aliases.get(target["audience_label"])
        if a is None:
            f("TE01", f"unknown audience_label {target['audience_label']!r}; known: {sorted(aliases)}")
        elif not family and not eid:
            family = a["family"]
    if family and family not in FAMILIES:
        f("TE01", f"unknown family {family!r}")
        family = None
    inten = target.get("intensity")
    if inten is not None and (not isinstance(inten, int) or isinstance(inten, bool) or not 1 <= inten <= 5):
        f("TE01", "intensity must be an integer 1..5")
    return {"id": eid, "family": family, "intensity": inten}, findings


def _last_emotion(rows: list[dict]) -> tuple[str | None, str | None]:
    for r in reversed(rows):
        eid = (r.get("emotion_id") or "").strip()
        if eid:
            return eid, r["cut"]
    return None, None


def check_project(project: Path) -> list[dict]:
    project = Path(project)
    out: list[dict] = []
    indexes = dm.load_direction_indexes()
    emotions = indexes["emotion"]
    with (Path(dm.__file__).resolve().parents[1] / "performance-director/references/emotion-family-map.csv").open(newline="", encoding="utf-8") as fh:
        fam = {r["emotion_id"]: r for r in csv.DictReader(fh)}
    from cp2.ledger import Ledger  # noqa: PLC0415
    book = Ledger.load(project)

    def doc(artifact: str) -> str | None:
        vs = [v for v in (book.artifacts.get(artifact) or []) if v.get("status") == "current"]
        return (project / vs[-1]["path"]).read_text(encoding="utf-8") if vs and (project / vs[-1]["path"]).is_file() else None

    syn = doc("SYN")
    if syn is None:
        return out
    try:
        raw = parse_target(syn)
    except ValueError as exc:
        return [{"code": "TE01", "severity": "warning", "message": f"target_emotion block: {exc}"}]
    target, findings = normalize(raw, emotions, load_aliases())
    out += findings
    if target is None or not (target["id"] or target["family"]):
        return out
    want_family = target["family"] or fam[target["id"]]["family"]
    with (project / "04_board/index.csv").open(newline="", encoding="utf-8-sig") as fh:
        rows = [r for r in csv.DictReader(fh) if (r.get("cut") or "").strip()]
    last_id, last_cut = _last_emotion(rows)
    if last_id:
        if target["id"] and target["id"] in fam and last_id in fam:
            a = [float(fam[target["id"]][k]) for k in ("pad_v", "pad_a", "pad_d")]
            b = [float(fam[last_id][k]) for k in ("pad_v", "pad_a", "pad_d")]
            d = math.dist(a, b)
            if d > D0:
                out.append({"code": "TE02", "severity": "warning", "message": f"last emotion {last_id} ({last_cut}) is {d:.2f} from target {target['id']} in PAD space (> {D0})"})
        elif fam.get(last_id, {}).get("family") != want_family:
            out.append({"code": "TE02", "severity": "warning", "message": f"last emotion {last_id} ({last_cut}) is family {fam.get(last_id, {}).get('family')!r}, target family is {want_family!r} (PAD not used)"})
    if not re.search(r"^##\s+약속과 보상\s*\n+\s*\S", syn, re.M):
        out.append({"code": "TE03", "severity": "warning", "message": "target_emotion is set but SYN has no content under '약속과 보상'"})
    dnt = doc("DNT")
    if dnt:
        scenes = [
            sc for sc in re.split(r"^##\s+", dnt, flags=re.M)[1:]
            if sc.splitlines() and sc.splitlines()[0].strip().lower() != "visual_progression"
        ]
        labels = load_aliases()
        for i, sc in enumerate(scenes):
            sid = sc.splitlines()[0].strip()
            m = re.search(r"1\.\s*장면 목표와 관객이 느낄 것\s*:?\s*(.*)", sc)
            text = (m.group(1).strip() if m else "")
            if not text:
                out.append({"code": "TE04", "severity": "info", "message": f"DNT {sid}: no 'what the audience feels' note"})
            elif i == len(scenes) - 1:
                hit = next((labels[k]["family"] for k in labels if k in text), None)
                if hit and hit != want_family:
                    out.append({"code": "TE04", "severity": "warning", "message": f"DNT {sid} (last scene) names family {hit!r} but the target family is {want_family!r}"})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project", type=Path, required=True)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    found = check_project(a.project)
    print(json.dumps(found, ensure_ascii=False, indent=1) if a.json else "\n".join(f"{f['severity']} {f['code']} {f['message']}" for f in found) or "OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
