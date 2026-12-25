"""DES-92 scene-lock loading and row matching.

Scene locks are project-authored facts. This module only parses and matches the
exact JSON payload; it never invents missing lock text, characters, or ranges.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

SCENE_LOCKS = "04_board/direction/scene-locks.json"


def load_scene_locks(project: Path) -> list[dict]:
    path = Path(project) / SCENE_LOCKS
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema") != "scene-lock-v1" or not isinstance(data.get("locks"), list):
        raise ValueError(f"invalid scene lock schema: {path}")
    return [lock for lock in data["locks"] if isinstance(lock, dict)]


def _tokens(text: str) -> list[str]:
    return re.findall(r"S\d+", text or "")


def _scene_matches(lock_scene: str, row: dict) -> bool:
    wanted = _tokens(lock_scene)
    if not wanted:
        return False
    haystack = " ".join(str(row.get(key) or "") for key in ("scene", "cut"))
    return any(re.search(rf"(?<![A-Z0-9]){re.escape(token)}(?![A-Z0-9])", haystack) for token in wanted)


def _characters_match(lock: dict, row: dict) -> bool:
    required = [str(c) for c in lock.get("characters") or [] if str(c).strip()]
    if not required:
        return True
    present = set(re.findall(r"CHR-\d+", " ".join(str(row.get(key) or "") for key in ("speakers_onscreen", "characters_visible"))))
    return any(c in present for c in required)


def _cut_key(cut: str) -> tuple[int, int, str] | None:
    m = re.fullmatch(r"S(\d+)-C(\d+)", (cut or "").strip())
    if not m:
        return None
    return (int(m.group(1)), int(m.group(2)), cut)


def _in_cut_range(cut: str, cut_range: str) -> bool:
    try:
        start_text, end_text = [part.strip() for part in str(cut_range).split("..", 1)]
    except ValueError:
        return False
    key, start, end = _cut_key(cut), _cut_key(start_text), _cut_key(end_text)
    if key is None or start is None or end is None:
        return False
    return start[:2] <= key[:2] <= end[:2]


def _applies_to_matches(lock: dict, row: dict) -> bool:
    applies = lock.get("applies_to") or {}
    if not isinstance(applies, dict):
        return True
    segments = [str(s).strip().lower() for s in applies.get("segments") or [] if str(s).strip()]
    if segments:
        row_segment = str(row.get("segment") or row.get("beat_type") or "").strip().lower()
        if row_segment not in segments:
            return False
    ranges = [str(r).strip() for r in applies.get("cut_ranges") or [] if str(r).strip()]
    if ranges:
        cut = str(row.get("cut") or "").strip()
        if not any(_in_cut_range(cut, cut_range) for cut_range in ranges):
            return False
    return True


def scene_lock_for_row(lock_rows: list[dict], row: dict) -> dict | None:
    """Return the first exact scene lock whose declared scene, characters, segment, and cut range all match."""
    for lock in lock_rows or []:
        if not _scene_matches(str(lock.get("scene") or ""), row):
            continue
        if not _characters_match(lock, row):
            continue
        if not _applies_to_matches(lock, row):
            continue
        return lock
    return None
