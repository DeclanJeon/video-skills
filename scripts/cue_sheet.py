"""Unified music cue-sheet linter (W8-1 + post-cuesheet/1 + DES-77 draft, DES-79).

Checks canonical paths in precedence order:
  1. 09_delivery/cue-sheet.json
  2. 08_post/cue-sheet.json
  3. 09_delivery/cue-sheet.draft.json
  4. <project>/cue-sheet.json (legacy W8-1)

Reference music is profiled by its THREE defining traits — tempo/groove,
instrumentation, emotional arc — never copied. Sampling the reference soundtrack
is forbidden (`sampled_reference` must be absent or false).
"""
from __future__ import annotations

import argparse
import math
import re
import json
import sys
from pathlib import Path

TRAIT_KEYS = ("tempo_groove", "instrumentation", "emotional_arc")
CANONICAL_REL_PATHS = (
    "09_delivery/cue-sheet.json",
    "08_post/cue-sheet.json",
    "09_delivery/cue-sheet.draft.json",
    "cue-sheet.json",
)


def resolve_cue_sheet(project: Path) -> Path | None:
    for rel in CANONICAL_REL_PATHS:
        cand = project / rel
        if cand.is_file():
            return cand
    return None


def _lint_creative_traits(cue: dict, tag: str, errors: list[str]) -> None:
    if cue.get("sampled_reference"):
        errors.append(f"{tag}: sampling the reference soundtrack is forbidden — compose/record an original cue")
    ref = cue.get("reference_profile")
    if isinstance(ref, dict):
        missing = [k for k in TRAIT_KEYS if not ref.get(k)]
        if missing:
            errors.append(f"{tag}: reference_profile must define all three traits, missing {missing}")
    if cue.get("sync_point_s") is not None and (
        isinstance(cue["sync_point_s"], bool)
        or not isinstance(cue["sync_point_s"], (int, float))
        or not math.isfinite(float(cue["sync_point_s"]))
    ):
        errors.append(f"{tag}: sync_point_s must be finite numeric seconds")
    if cue.get("perceptual_peak_s") is not None and (
        isinstance(cue["perceptual_peak_s"], bool)
        or not isinstance(cue["perceptual_peak_s"], (int, float))
        or not math.isfinite(float(cue["perceptual_peak_s"]))
    ):
        errors.append(f"{tag}: perceptual_peak_s must be finite numeric seconds")
    if cue.get("duck_dialogue") is False and cue.get("under_dialogue"):
        errors.append(f"{tag}: cues under dialogue must preserve it (duck_dialogue != false)")


def lint(path: Path) -> list[str]:
    if not path.is_file():
        return []
    errors: list[str] = []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        return [f"cue-sheet unreadable: {error}"]
    if not isinstance(data, dict):
        return ["cue-sheet: root must be a JSON object"]
    fmt = str(data.get("format") or "")
    cues = data.get("cues")
    if not isinstance(cues, list) or not cues:
        return ["cue-sheet: cues must be a non-empty list"]

    if fmt == "post-cuesheet/1":
        for req in ("project_id", "timeline_id", "timeline_digest"):
            if not str(data.get(req) or "").strip():
                errors.append(f"post-cuesheet/1: missing required {req}")
        seen_ids: set[str] = set()
        for i, cue in enumerate(cues):
            if not isinstance(cue, dict):
                errors.append(f"cue[{i}]: must be an object")
                continue
            tag = str(cue.get("cue_id") or cue.get("id") or f"cue[{i}]")
            if tag in seen_ids:
                errors.append(f"{tag}: duplicate cue_id")
            seen_ids.add(tag)
            for req in ("cue_id", "title", "credit_text", "source", "license_type", "license_evidence"):
                if not cue.get(req):
                    errors.append(f"{tag}: missing required {req}")
            _lint_creative_traits(cue, tag, errors)
        return errors

    if fmt == "cue-sheet-draft/1":
        seen_stems: set[str] = set()
        for i, cue in enumerate(cues):
            if not isinstance(cue, dict):
                errors.append(f"cue[{i}]: must be an object")
                continue
            tag = str(cue.get("cue_id") or cue.get("stem_id") or f"cue[{i}]")
            stem_id = str(cue.get("stem_id") or "").strip()
            if not stem_id or not cue.get("path"):
                errors.append(f"{tag}: draft cue requires stem_id and path")
            elif stem_id in seen_stems:
                errors.append(f"{tag}: duplicate stem_id {stem_id!r}")
            else:
                seen_stems.add(stem_id)
            _lint_creative_traits(cue, tag, errors)
        return errors

    if fmt and fmt not in ("post-cuesheet/1", "cue-sheet-draft/1"):
        return [f"cue-sheet: unsupported format {fmt!r}"]

    # Legacy W8-1 cue-sheet.json
    for i, cue in enumerate(cues):
        if not isinstance(cue, dict):
            errors.append(f"cue[{i}]: must be an object")
            continue
        tag = str(cue.get("id") or cue.get("cue_id") or f"cue[{i}]")
        _lint_creative_traits(cue, tag, errors)
    return errors


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    args = parser.parse_args(argv)
    target = resolve_cue_sheet(Path(args.project))
    errors = lint(target) if target is not None else []
    payload = {
        "path": str(target) if target is not None else None,
        "errors": errors,
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
