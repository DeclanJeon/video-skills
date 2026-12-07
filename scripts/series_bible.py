"""W7-3 + W7-2: small validators for series continuity and reference-video plans.

series-bible.json (project root, optional):
  {"series": str, "episodes": [{"id": str, "events": [...], "state_changes": {...},
   "recap_required": bool, "cliffhanger": str}], "fixed_terms": {...}, "forbidden_changes": [...]}

reference-plan.json (project root, optional, OpenMontage-style grounded planning):
  {"reference_url": str, "analysis": {"pacing": str, "hook": str, "structure": str},
   "keep": [...], "change": [...], "estimated_cost": {...}, "sample_first": bool}

Both are optional; when present they must be well-formed. Lint, never block creation.
"""
import json
import sys
from pathlib import Path


def lint_series_bible(project: Path) -> list[str]:
    path = Path(project) / "series-bible.json"
    if not path.is_file():
        return []
    errors = []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        return [f"series-bible.json unreadable: {error}"]
    if not data.get("series"):
        errors.append("series-bible: missing series name")
    episodes = data.get("episodes")
    if not isinstance(episodes, list) or not episodes:
        errors.append("series-bible: episodes must be a non-empty list")
    else:
        ids = [e.get("id") for e in episodes]
        if len(ids) != len(set(ids)):
            errors.append("series-bible: duplicate episode ids")
        for ep in episodes:
            if not ep.get("id"):
                errors.append("series-bible: episode missing id")
    for i, ep in enumerate(episodes[1:], start=1):
        if ep.get("state_changes") and not episodes[i - 1].get("events") and not ep.get("events"):
            errors.append(f"series-bible: {ep.get('id')} changes state with no causal events")
    return errors


def lint_reference_plan(project: Path) -> list[str]:
    path = Path(project) / "reference-plan.json"
    if not path.is_file():
        return []
    errors = []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        return [f"reference-plan.json unreadable: {error}"]
    if not data.get("reference_url"):
        errors.append("reference-plan: missing reference_url")
    analysis = data.get("analysis") or {}
    for key in ("pacing", "hook", "structure"):
        if not analysis.get(key):
            errors.append(f"reference-plan: analysis.{key} required before planning from a reference")
    if not data.get("keep") and not data.get("change"):
        errors.append("reference-plan: must state what to keep or what to change")
    return errors


def main(argv=None) -> int:
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    args = parser.parse_args(argv)
    errors = lint_series_bible(args.project) + lint_reference_plan(args.project)
    print(json.dumps({"errors": errors}, ensure_ascii=False, indent=2))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
