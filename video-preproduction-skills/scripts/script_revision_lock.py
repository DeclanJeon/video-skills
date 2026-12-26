#!/usr/bin/env python3
"""DES-105 Axis 7: Script Lock & Hollywood Color Page Revision Tracker (`RV01`-`RV02`).

Tracks `01_story/SCR*.md` after Script Lock using standard studio color revision pages:
  Rev 0: White  (initial locked shooting script)
  Rev 1: Blue
  Rev 2: Pink
  Rev 3: Yellow
  Rev 4: Green
  Rev 5: Goldenrod
  Rev 6+: Buff / Salmon / Cherry (cycling cleanly if needed)

Stores per-scene SHA-256 digests in `01_story/script-revisions-v1.json` so any post-lock
edit computes exact `changed_scenes`, enabling surgical downstream re-work via
`checkpoint_report.py impact --phase pre` without invalidating unchanged scenes.

Lint codes:
  RV01  warning  SCR.md modified after lock without recording a new color revision page
  RV02  warning  downstream breakdown or board stale relative to latest revision changed_scenes

Usage:
  python3 video-preproduction-skills/scripts/script_revision_lock.py lock --project <ROOT> [--note "..."] [--json]
  python3 video-preproduction-skills/scripts/script_revision_lock.py revise --project <ROOT> [--note "..."] [--json]
  python3 video-preproduction-skills/scripts/script_revision_lock.py check --project <ROOT> [--json]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REVISION_FILE_REL = "01_story/script-revisions-v1.json"
COLOR_SEQUENCE = ("White", "Blue", "Pink", "Yellow", "Green", "Goldenrod", "Buff", "Salmon", "Cherry")
_SCENE_HEAD_RE = re.compile(r"^##+\s*(S\d{2,})\b(.*)$", re.M)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _find_scr(project: Path) -> Path | None:
    for sub in ("01_story", "01_script"):
        d = project / sub
        if d.is_dir():
            cands = sorted(d.glob("SCR*.md"))
            if cands:
                return cands[0]
    return None


def _scene_hashes(scr_text: str) -> dict[str, str]:
    matches = list(_SCENE_HEAD_RE.finditer(scr_text))
    if not matches:
        return {"S01": _sha256_text(scr_text.strip())} if scr_text.strip() else {}
    out: dict[str, str] = {}
    for idx, m in enumerate(matches):
        sid = m.group(1).strip()
        start = m.start()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(scr_text)
        out[sid] = _sha256_text(scr_text[start:end].strip())
    return out


def _diff_scenes(old_map: dict[str, str], new_map: dict[str, str]) -> dict[str, list[str]]:
    added = sorted(k for k in new_map if k not in old_map)
    removed = sorted(k for k in old_map if k not in new_map)
    modified = sorted(k for k in new_map if k in old_map and old_map[k] != new_map[k])
    changed = sorted(set(added) | set(removed) | set(modified))
    return {"added": added, "removed": removed, "modified": modified, "changed_scenes": changed}


def _color_for_rev(rev_num: int) -> str:
    return COLOR_SEQUENCE[rev_num] if rev_num < len(COLOR_SEQUENCE) else f"{COLOR_SEQUENCE[rev_num % len(COLOR_SEQUENCE)]}-{rev_num}"


def _read_rev_doc(project: Path) -> dict[str, Any] | None:
    p = project / REVISION_FILE_REL
    if not p.is_file():
        return None
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
        return doc if isinstance(doc, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def lock_script(project: Path, *, note: str = "Initial locked shooting script") -> dict[str, Any]:
    """Create initial White (Rev 0) lock snapshot in 01_story/script-revisions-v1.json."""
    root = project.resolve()
    scr = _find_scr(root)
    if scr is None:
        raise FileNotFoundError(f"SCR*.md not found under {root}/01_story or 01_script")
    text = scr.read_text(encoding="utf-8", errors="ignore")
    sh = _scene_hashes(text)
    full_sha = _sha256_text(text)
    entry = {
        "rev": 0,
        "color": "White",
        "recorded_at": _now_iso(),
        "script_sha256": full_sha,
        "scene_hashes": sh,
        "changed_scenes": sorted(sh.keys()),
        "added_scenes": sorted(sh.keys()),
        "modified_scenes": [],
        "removed_scenes": [],
        "note": note,
    }
    doc = {
        "format": "script-revisions/1",
        "doc": "DES-105",
        "project": root.name,
        "script_path": scr.relative_to(root).as_posix(),
        "current_rev": 0,
        "current_color": "White",
        "current_script_sha256": full_sha,
        "revisions": [entry],
    }
    dest = root / REVISION_FILE_REL
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return doc


def record_revision(project: Path, *, note: str = "") -> dict[str, Any]:
    """Record a new color revision page (Blue/Pink/Yellow/Green...) with exact changed_scenes diff."""
    root = project.resolve()
    existing = _read_rev_doc(root)
    if existing is None:
        return lock_script(root, note=note or "Initial locked shooting script")

    scr = _find_scr(root)
    if scr is None:
        raise FileNotFoundError(f"SCR*.md not found under {root}/01_story or 01_script")
    text = scr.read_text(encoding="utf-8", errors="ignore")
    full_sha = _sha256_text(text)
    last = (existing.get("revisions") or [])[-1]
    if full_sha == last.get("script_sha256"):
        return {**existing, "unchanged": True}

    new_hashes = _scene_hashes(text)
    diff = _diff_scenes(last.get("scene_hashes") or {}, new_hashes)
    next_rev = int(last.get("rev", 0)) + 1
    color = _color_for_rev(next_rev)
    entry = {
        "rev": next_rev,
        "color": color,
        "recorded_at": _now_iso(),
        "script_sha256": full_sha,
        "scene_hashes": new_hashes,
        "changed_scenes": diff["changed_scenes"],
        "added_scenes": diff["added"],
        "modified_scenes": diff["modified"],
        "removed_scenes": diff["removed"],
        "note": note or f"{color} revision affecting {', '.join(diff['changed_scenes']) or 'header/meta'}",
    }
    existing.setdefault("revisions", []).append(entry)
    existing["current_rev"] = next_rev
    existing["current_color"] = color
    existing["current_script_sha256"] = full_sha
    dest = root / REVISION_FILE_REL
    dest.write_text(json.dumps(existing, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return existing


def check_revisions(project: Path) -> dict[str, Any]:
    """Check whether SCR.md drifted from lock (RV01) or downstream breakdown/board is stale (RV02)."""
    root = project.resolve()
    doc = _read_rev_doc(root)
    if doc is None:
        return {
            "format": "script-revision-check/1",
            "locked": False,
            "ok": True,
            "current_color": None,
            "current_rev": None,
            "unrecorded_changed_scenes": [],
            "latest_changed_scenes": [],
            "findings": [],
        }

    scr = _find_scr(root)
    findings: list[dict[str, Any]] = []
    revs = doc.get("revisions") or []
    last = revs[-1] if revs else {}
    latest_changed = list(last.get("changed_scenes") or [])
    unrecorded_changed: list[str] = []

    if scr is not None:
        text = scr.read_text(encoding="utf-8", errors="ignore")
        cur_sha = _sha256_text(text)
        if cur_sha != last.get("script_sha256"):
            diff = _diff_scenes(last.get("scene_hashes") or {}, _scene_hashes(text))
            unrecorded_changed = diff["changed_scenes"]
            next_color = _color_for_rev(int(last.get("rev", 0)) + 1)
            findings.append({
                "code": "RV01",
                "severity": "warning",
                "target": doc.get("script_path", "01_story/SCR.md"),
                "message": (
                    f"SCR.md modified after {last.get('color', 'White')} lock (affected scenes: "
                    f"{', '.join(unrecorded_changed) or 'meta'}); run script_revision_lock.py revise to issue {next_color} pages"
                ),
            })

    # RV02: if Rev >= 1 (post-lock revision) and breakdown/board mtime is older than revision file
    rev_path = root / REVISION_FILE_REL
    if int(doc.get("current_rev", 0)) >= 1 and latest_changed and rev_path.is_file():
        rev_mtime = rev_path.stat().st_mtime
        stale_targets: list[str] = []
        for rel in ("02_bible/scene-breakdown-v1.json", "04_board/index.csv"):
            p = root / rel
            if p.is_file() and p.stat().st_mtime + 0.001 < rev_mtime:
                stale_targets.append(rel)
        if stale_targets:
            findings.append({
                "code": "RV02",
                "severity": "warning",
                "target": ", ".join(stale_targets),
                "message": (
                    f"{doc.get('current_color')} revision changed scenes ({', '.join(latest_changed)}), "
                    f"but downstream artifact(s) are older than the revision: {', '.join(stale_targets)}"
                ),
            })

    return {
        "format": "script-revision-check/1",
        "locked": True,
        "ok": True,
        "current_rev": doc.get("current_rev"),
        "current_color": doc.get("current_color"),
        "revision_count": len(revs),
        "latest_changed_scenes": latest_changed,
        "unrecorded_changed_scenes": unrecorded_changed,
        "findings": findings,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("lock", "revise"):
        p = sub.add_parser(name)
        p.add_argument("--project", type=Path, required=True)
        p.add_argument("--note", default="")
        p.add_argument("--json", action="store_true", dest="as_json")
    pc = sub.add_parser("check")
    pc.add_argument("--project", type=Path, required=True)
    pc.add_argument("--json", action="store_true", dest="as_json")

    args = ap.parse_args(argv)
    if args.cmd == "lock":
        res = lock_script(args.project, note=args.note or "Initial locked shooting script")
    elif args.cmd == "revise":
        res = record_revision(args.project, note=args.note)
    else:
        res = check_revisions(args.project)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
