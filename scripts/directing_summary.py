#!/usr/bin/env python3
"""Directing preview card (DES-73 §3.4): what the user is shown next to the credit notice, in plain language. A derived view only.

It reads the story summary, the DNT visual progression map, the board's transitions, the chosen look and the latest animatic, and counts the
remaining warnings of the story, visual-progression, transition and flash checks. It writes nothing but `directing-summary.md` (with `--write`)
and never touches the credit estimate or its approval basis.

Usage: directing_summary.py --project ROOT [--json] [--write]
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PRE_SCRIPTS = ROOT / "video-preproduction-skills" / "scripts"
sys.path[:0] = [str(Path(__file__).resolve().parent), str(PRE_SCRIPTS)]

AXIS_KO = {"shot_scale": "샷 크기", "lens": "렌즈", "camera_height": "카메라 높이", "camera_motion": "카메라 움직임", "color_temp": "색온도",
           "saturation": "채도", "contrast": "대비", "space": "공간", "rhythm": "리듬"}
KEY_PRIORITY = {"reveal": 0, "turn": 1, "climax": 2, "button": 3}
MAX_KEY_TRANSITIONS = 3


def _latest_animatic(project: Path) -> Path | None:
    base = project / "06_animatic"
    versions = sorted((p for p in base.glob("v[0-9][0-9]") if p.is_dir()), key=lambda p: p.name) if base.is_dir() else []
    return versions[-1] if versions else None


def _board(project: Path) -> list[dict]:
    path = project / "04_board" / "index.csv"
    if not path.is_file():
        return []
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def build(project: Path) -> dict[str, Any]:
    import flash_safety_check as fs  # noqa: PLC0415
    import story_doc as sd  # noqa: PLC0415
    import story_lint as sl  # noqa: PLC0415
    import story_pitch as sp  # noqa: PLC0415
    import transition_grammar_check as tg  # noqa: PLC0415
    import visual_progression_check as vp  # noqa: PLC0415

    project = Path(project)
    notes: list[str] = []
    story = sp.build_summary(project)
    out: dict[str, Any] = {"title": story["title"], "duration_s": story["duration_s"], "emotion_flow": [], "visual_change": [], "key_transitions": [],
                           "look": None, "animatic": None, "remaining": {}, "notes": notes, "lines": []}
    has_story = bool(story["flow"])
    for step in story["flow"]:
        if not out["emotion_flow"] or out["emotion_flow"][-1] != step["label"]:
            out["emotion_flow"].append(step["label"])

    progression, _err = vp.load_progression(project)
    if progression:
        for a in progression.get("axes") or []:
            label = AXIS_KO.get(a.get("axis"), str(a.get("axis")))
            bit = f"{label} {a.get('start', '?')}→{a.get('end', '?')}"
            if a.get("curve") == "break":
                bit += f" ({a.get('break_at')}에서 꺾임)"
            out["visual_change"].append(bit)
    else:
        notes.append("시각 진행 지도 없음")

    rows = _board(project)
    if rows:
        catalog = tg.load_catalog()
        functions = {b.id: (b.function or "") for b in sd.load_story(project).beats}
        cands = []
        for i, row in enumerate(rows):
            beat = re.search(r"B\d{2}", row.get("beats") or "")
            fn = functions.get(beat.group(0), "") if beat else ""
            if fn not in KEY_PRIORITY:
                continue
            ids = [t for col in ("transition_out", "transition_in") for p in tg.normalise(row.get(col) or "") if (t := tg.resolve(p, catalog)) and t != "cut"]
            if ids:
                cands.append((KEY_PRIORITY[fn], i, {"cut": row.get("cut") or "?", "t": row.get("t_end") or row.get("t_start"), "transition": ids[0],
                                                    "motive": (row.get("cut_motive") or "").strip() or "미기재", "function": fn}))
        picked = sorted(sorted(cands, key=lambda c: (c[0], c[1]))[:MAX_KEY_TRANSITIONS], key=lambda c: c[1])
        out["key_transitions"] = [c[2] for c in picked]
    else:
        notes.append("보드 없음")

    frames = project / "02_bible" / "look" / "look-frames.json"
    try:
        data = json.loads(frames.read_text(encoding="utf-8")) if frames.is_file() else None
    except ValueError:
        data = None
    if data and isinstance(data.get("selection"), dict):
        chosen = next((o for o in data.get("options", []) if o.get("id") == data["selection"].get("option")), None)
        if chosen:
            out["look"] = f"{chosen['id']} {chosen.get('label', '')}".strip()
    if out["look"] is None:
        notes.append("룩 미선택")

    anim = _latest_animatic(project)
    if anim and (anim / "animatic.mp4").is_file():
        out["animatic"] = f"06_animatic/{anim.name}/animatic.mp4"
    else:
        notes.append("애니매틱 미빌드")

    lint = sl.lint(project)
    flash = fs.check_design(project)
    out["remaining"] = {
        "structure": sum(1 for f in lint["findings"] if f["severity"] in ("warning", "error")),
        "visual": len([f for f in vp.check(project, "all") if f["severity"] != "info"]),
        "transition": len(tg.check_board(project)),
        "flash": len(flash),
    }

    if not has_story:
        out["lines"].append("연출 미리보기: 이야기 대본(SYN·PLT·SCR)을 찾지 못했다")
    else:
        dur = out["duration_s"]
        out["lines"].append(f"연출 미리보기 — {out['title']}" + (f" ({dur:g}초)" if dur is not None else ""))
    if out["animatic"]:
        out["lines"].append(f" 애니매틱  : {out['animatic']} (소리 없는 가편집)")
    if out["emotion_flow"]:
        out["lines"].append(" 감정 흐름 : " + " → ".join(out["emotion_flow"]))
    if out["visual_change"]:
        out["lines"].append(" 화면 변화 : " + " / ".join(out["visual_change"]))
    if out["key_transitions"]:
        out["lines"].append(" 핵심 전환 : " + " · ".join(f"{k['t']}초 {k['transition']}({k['motive']})" for k in out["key_transitions"]))
    if out["look"]:
        out["lines"].append(f" 룩        : {out['look']}")
    r = out["remaining"]
    tail = f"구조 {r['structure']} · 시각 진행 {r['visual']} · 전환 {r['transition']} · 점멸 {r['flash']}"
    out["lines"].append(" 남은 경고 : " + tail + (f" ({', '.join(notes)})" if notes else ""))
    return out


def write(project: Path, summary: dict[str, Any]) -> Path:
    project = Path(project)
    target_dir = _latest_animatic(project) or (project / "06_animatic")
    target_dir.mkdir(parents=True, exist_ok=True)
    path = target_dir / "directing-summary.md"
    path.write_text("\n".join(summary["lines"]) + "\n", encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--project", required=True, type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    if not a.project.is_dir():
        print(f"error: project directory not found: {a.project}", file=sys.stderr)
        return 2
    summary = build(a.project)
    if a.write:
        print(f"wrote {write(a.project, summary)}", file=sys.stderr)
    print(json.dumps(summary, ensure_ascii=False, indent=1) if a.json else "\n".join(summary["lines"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
