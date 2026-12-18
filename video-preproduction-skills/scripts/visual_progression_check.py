#!/usr/bin/env python3
"""Visual progression map check (DES-73 §3.1). The map lives in the DNT under `## visual_progression` (JSON, `visual_contract: 1`).
Warning mode; nothing here judges taste. It only says where the declared plan and the board/measurement disagree.

  VP01 contract declared but the block is missing/unreadable, or the axis count is 0, above 4 (above 2 for a micro story)
  VP02 axis / value / curve / contrast kind not in the vocabulary, `break` without `break_at`
  VP03 `follows`, `break_at`, `key_beats`, `contrast_affinity` point at a PLT beat or value axis that does not exist
  VP04 (board)  the board's trend of shot_scale or rhythm has the opposite sign to the declared rise/fall
  VP05 (board)  no cut of a key beat meets its declared shot_scale target
  VP06 (p3)     a color_script scene without a LOOK, or a warm/cool temp that contradicts the WLD palette_lock
  VP07 (anim)   info: a measured trend (analysis JSON thirds) opposes the declared curve

Projects without `visual_contract: 1` are not checked at all. Usage: visual_progression_check.py --project ROOT [--stage dnt|p3|board|anim|all] [--analysis JSON] [--json]
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path
from typing import Any

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

LADDERS: dict[str, list[str]] = {
    "shot_scale": ["EWS", "WS", "MS", "MCU", "CU", "ECU"], "lens": ["wide", "normal", "long"], "camera_height": ["high", "eye", "low"],
    "camera_motion": ["locked", "slow", "active", "handheld"], "color_temp": ["cool", "neutral", "warm"], "saturation": ["low", "mid", "high"],
    "contrast": ["low", "mid", "high"], "space": ["open", "partial", "closed"], "rhythm": ["slow", "standard", "fast"],
}
CURVES = {"rise", "fall", "arc", "hold", "break"}
KINDS = {"contrast", "affinity"}
SIZE_ALIASES = {"EWS": "EWS", "ELS": "EWS", "WS": "WS", "LS": "WS", "WIDE": "WS", "MWS": "MS", "MS": "MS", "MID": "MS", "MCU": "MCU", "MCS": "MCU",
                "CU": "CU", "CLOSE": "CU", "ECU": "ECU", "XCU": "ECU"}
MIN_RHO = 0.3
WARM_HUES, COOL_HUES = (lambda h: h <= 70 or h >= 320), (lambda h: 170 <= h <= 270)


def parse_block(text: str) -> tuple[dict | None, str | None]:
    head = re.search(r"^#{1,6}\s*visual_progression\b", text or "", re.M)
    if not head:
        return None, None
    nxt = re.search(r"^#{1,6}\s", text[head.end():], re.M)
    body = text[head.end(): head.end() + nxt.start()] if nxt else text[head.end():]
    fence = re.search(r"```json\s*\n(.*?)\n```", body, re.S)
    if not fence:
        return None, "visual_progression: no ```json block under the heading"
    try:
        data = json.loads(fence.group(1))
    except json.JSONDecodeError as exc:
        return None, f"visual_progression: invalid JSON ({exc.msg}, line {exc.lineno})"
    return (data, None) if isinstance(data, dict) else (None, "visual_progression: top level must be an object")


def _dnt_text(project: Path) -> str:
    for d in ("03_conti", "02_bible", "01_story", "00_brief"):
        base = Path(project) / d
        for f in sorted(base.glob("DNT*.md")) if base.is_dir() else []:
            return f.read_text(encoding="utf-8", errors="replace")
    return ""


def load_progression(project: Path) -> tuple[dict | None, str | None]:
    return parse_block(_dnt_text(project))


def _declared(text: str, data: dict | None) -> bool:
    if isinstance(data, dict) and data.get("visual_contract") == 1:
        return True
    return bool(re.search(r"^\s*visual_contract\s*:\s*1\b", text, re.M)) or bool(re.search(r'"visual_contract"\s*:\s*1\b', text))


def _rank(values: list[float]) -> list[float]:
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return ranks


def spearman(ys: list[float]) -> float | None:
    """Rank correlation of a sequence with its own order; None when it is constant or shorter than 3."""
    n = len(ys)
    if n < 3 or len(set(ys)) == 1:
        return None
    rx, ry = _rank([float(i) for i in range(n)]), _rank(ys)
    mx, my = sum(rx) / n, sum(ry) / n
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den if den else None


def _tier(project: Path) -> str | None:
    import story_doc as sd  # noqa: PLC0415
    import story_lint as sl  # noqa: PLC0415

    docs = sd.load_story(project)
    core = docs.story_core or {}
    if core.get("length_tier"):
        return str(core["length_tier"])
    index = sl._read_json(Path(project) / "00_brief" / "index.json")
    return sd.length_tier(sl._duration(Path(project), core), bool(isinstance(index, dict) and index.get("serial")))


def _board(project: Path) -> tuple[list[dict], list[str]]:
    path = Path(project) / "04_board" / "index.csv"
    if not path.is_file():
        return [], []
    with path.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        return list(reader), list(reader.fieldnames or [])


def _beat_of(row: dict) -> str | None:
    m = re.search(r"B\d{2}", row.get("beats") or "")
    return m.group(0) if m else None


def _size(row: dict) -> str | None:
    return SIZE_ALIASES.get(str(row.get("shot_size") or "").strip().upper())


def _beat_series(rows: list[dict], metric) -> list[tuple[str, float]]:
    by: dict[str, list[float]] = {}
    for r in rows:
        b = _beat_of(r)
        v = metric(r)
        if b and v is not None:
            by.setdefault(b, []).append(v)
    return [(b, sum(v) / len(v)) for b, v in sorted(by.items())]


def _asl(row: dict) -> float | None:
    try:
        d = float(row["t_end"]) - float(row["t_start"])
    except (KeyError, TypeError, ValueError):
        return None
    return d if d > 0 else None


def check(project: Path, stage: str = "all", analysis: Path | None = None) -> list[dict[str, str]]:
    import story_doc as sd  # noqa: PLC0415

    project = Path(project)
    text = _dnt_text(project)
    data, err = parse_block(text)
    out: list[dict[str, str]] = []

    def add(code: str, target: str, message: str, severity: str = "warning") -> None:
        out.append({"code": code, "severity": severity, "target": target, "message": message})

    if not _declared(text, data) and err is None:
        return out
    if err or data is None:
        if stage in ("dnt", "all"):
            add("VP01", "visual_progression", err or "visual_contract is declared but the DNT has no `## visual_progression` block")
        return out
    axes = [a for a in data.get("axes") or [] if isinstance(a, dict)]
    docs = sd.load_story(project)
    beat_ids = {b.id for b in docs.beats}
    value_axes = {b.value.axis for b in docs.beats if b.value}

    if stage in ("dnt", "all"):
        tier = _tier(project)
        limit = 2 if tier == "micro" else 4
        if not axes or len(axes) > limit:
            add("VP01", "axes", f"{len(axes)} axes declared; use 1-{limit} (tier {tier or 'unknown'})")
        for i, a in enumerate(axes):
            name, label = a.get("axis"), f"axes[{i}]"
            if name not in LADDERS:
                add("VP02", label, f"unknown axis {name!r}; expected one of {sorted(LADDERS)}")
                continue
            for end in ("start", "end"):
                if a.get(end) is not None and str(a[end]) not in LADDERS[name]:
                    add("VP02", label, f"{end} {a[end]!r} is not on the {name} ladder {LADDERS[name]}")
            if a.get("curve") not in CURVES:
                add("VP02", label, f"curve {a.get('curve')!r} must be one of {sorted(CURVES)}")
            if a.get("curve") == "break" and not str(a.get("break_at") or "").strip():
                add("VP02", label, "curve break needs break_at (a PLT beat id)")
            follows = str(a.get("follows") or "")
            if follows.startswith("value:") and value_axes and follows[6:] not in value_axes:
                add("VP03", label, f"follows {follows!r}: PLT has no value axis {follows[6:]!r} (has {sorted(value_axes)})")
            if beat_ids and a.get("break_at") and a["break_at"] not in beat_ids:
                add("VP03", label, f"break_at {a['break_at']!r} is not a PLT beat")
        for i, k in enumerate(data.get("key_beats") or []):
            label = f"key_beats[{i}]"
            if beat_ids and k.get("beat") not in beat_ids:
                add("VP03", label, f"beat {k.get('beat')!r} is not a PLT beat")
            for axis, value in (k.get("targets") or {}).items():
                if axis not in LADDERS or str(value) not in LADDERS[axis]:
                    add("VP02", label, f"target {axis}={value!r} is not in the vocabulary")
        for i, c in enumerate(data.get("contrast_affinity") or []):
            label = f"contrast_affinity[{i}]"
            if c.get("kind") not in KINDS:
                add("VP02", label, f"kind {c.get('kind')!r} must be one of {sorted(KINDS)}")
            for end in ("from", "to"):
                if beat_ids and c.get(end) not in beat_ids:
                    add("VP03", label, f"{end} {c.get(end)!r} is not a PLT beat")

    if stage in ("board", "all"):
        rows, _cols = _board(project)
        for a in axes:
            if a.get("curve") not in ("rise", "fall") or a.get("axis") not in ("shot_scale", "rhythm"):
                continue
            if a["axis"] == "shot_scale":
                series = _beat_series(rows, lambda r: float(LADDERS["shot_scale"].index(_size(r))) if _size(r) else None)
            else:
                series = _beat_series(rows, lambda r: -_asl(r) if _asl(r) else None)        # a faster rhythm = shorter cuts
            rho = spearman([v for _, v in series])
            want = 1 if a["curve"] == "rise" else -1
            if rho is not None and rho * want < 0 and abs(rho) >= MIN_RHO:
                add("VP04", a["axis"], f"declared {a['curve']} but the board trends the other way (rank correlation {rho:+.2f} over {len(series)} beats)")
        for k in data.get("key_beats") or []:
            target = (k.get("targets") or {}).get("shot_scale")
            sizes = [_size(r) for r in rows if _beat_of(r) == k.get("beat")]
            sizes = [s for s in sizes if s]
            if target and sizes and target not in sizes:
                add("VP05", str(k.get("beat")), f"no cut of {k.get('beat')} reaches shot_scale {target} (cuts are {sizes})")

    if stage in ("p3", "all"):
        lock = _palette_lock(project)
        for i, s in enumerate(data.get("color_script") or []):
            label = f"color_script[{i}]"
            if not str(s.get("look") or "").strip():
                add("VP06", label, "scene group has no LOOK-nn")
            temp = s.get("temp")
            hues = [h for h in (lock or {}).get("main", []) if isinstance(h, (int, float))]
            if hues and temp == "warm" and all(COOL_HUES(h) for h in hues):
                add("VP06", label, "temp warm contradicts the WLD palette_lock main hues (all cool)")
            if hues and temp == "cool" and all(WARM_HUES(h) for h in hues):
                add("VP06", label, "temp cool contradicts the WLD palette_lock main hues (all warm)")

    if stage in ("anim", "all") and analysis is not None:
        out.extend(_measured(data, analysis))
    return out


def _palette_lock(project: Path) -> dict | None:
    for d in ("02_bible", "02_assets"):
        base = Path(project) / d
        for f in sorted(base.glob("WLD*.md")) if base.is_dir() else []:
            m = re.search(r"palette_lock\s*[:=]\s*(\{[^}]*\})", f.read_text(encoding="utf-8", errors="replace"))
            if m:
                try:
                    got = yaml.safe_load(m.group(1))
                    return got if isinstance(got, dict) else None
                except yaml.YAMLError:
                    return None
    return None


def _thirds(node: Any) -> dict | None:
    if isinstance(node, dict):
        if {"t1", "t2", "t3"} <= set(node):
            return node
        for v in node.values():
            got = _thirds(v)
            if got:
                return got
    elif isinstance(node, list):
        for v in node:
            got = _thirds(v)
            if got:
                return got
    return None


def _measured(data: dict, analysis: Path) -> list[dict[str, str]]:
    try:
        thirds = _thirds(json.loads(Path(analysis).read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return []
    if not thirds:
        return []
    metric = {"color_temp": ("warm", 1), "shot_scale": ("cu_like", 1), "rhythm": ("asl", -1)}
    out = []
    for a in data.get("axes") or []:
        if a.get("axis") not in metric or a.get("curve") not in ("rise", "fall"):
            continue
        key, sign = metric[a["axis"]]
        try:
            delta = (float(thirds["t3"][key]) - float(thirds["t1"][key])) * sign
        except (KeyError, TypeError, ValueError):
            continue
        want = 1 if a["curve"] == "rise" else -1
        if abs(delta) > 1e-6 and delta * want < 0:
            out.append({"code": "VP07", "severity": "info", "target": a["axis"],
                        "message": f"declared {a['curve']} but the measured {key} moves the other way from the first to the last third (aesthetics: not judged)"})
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--project", required=True, type=Path)
    ap.add_argument("--stage", choices=("dnt", "p3", "board", "anim", "all"), default="all")
    ap.add_argument("--analysis", type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true", help="promote VP01 to error and exit 1 if any error")
    a = ap.parse_args(argv)
    if not a.project.is_dir():
        print(f"error: project directory not found: {a.project}", file=sys.stderr)
        return 2
    findings = check(a.project, a.stage, a.analysis)
    if a.strict:
        for f in findings:
            if f["code"] == "VP01" and f["severity"] == "warning":
                f["severity"] = "error"
    has_err = any(f["severity"] == "error" for f in findings)
    if a.json:
        print(json.dumps({"ok": not has_err, "stage": a.stage, "findings": findings}, ensure_ascii=False, indent=1))
    else:
        for f in findings:
            print(f"{f['severity']:7} {f['code']} {f['target']}: {f['message']}")
        print(f"visual progression: {len(findings)} finding(s)")
    return 1 if has_err else 0


if __name__ == "__main__":
    sys.exit(main())
