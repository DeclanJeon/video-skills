"""W8-1: music cue-sheet contract (ReelCue-derived, MIT).

`cue-sheet.json` per project. Reference music is profiled by its THREE defining
traits — tempo/groove, instrumentation, emotional arc — never copied. Sampling the
reference soundtrack is forbidden (`sampled_reference` must be absent or false).
"""
import argparse
import json
import sys
from pathlib import Path

TRAIT_KEYS = ("tempo_groove", "instrumentation", "emotional_arc")


def lint(path: Path) -> list[str]:
    if not path.is_file():
        return []
    errors: list[str] = []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        return [f"cue-sheet unreadable: {error}"]
    cues = data.get("cues")
    if not isinstance(cues, list) or not cues:
        return ["cue-sheet: cues must be a non-empty list"]
    for i, cue in enumerate(cues):
        tag = cue.get("id", f"cue[{i}]")
        if cue.get("sampled_reference"):
            errors.append(f"{tag}: sampling the reference soundtrack is forbidden — compose/record an original cue")
        ref = cue.get("reference_profile")
        if ref:
            missing = [k for k in TRAIT_KEYS if not ref.get(k)]
            if missing:
                errors.append(f"{tag}: reference_profile must define all three traits, missing {missing}")
        if cue.get("sync_point_s") is not None and not isinstance(cue["sync_point_s"], (int, float)):
            errors.append(f"{tag}: sync_point_s must be numeric seconds")
        if cue.get("perceptual_peak_s") is not None and not isinstance(cue["perceptual_peak_s"], (int, float)):
            errors.append(f"{tag}: perceptual_peak_s must be numeric seconds")
        if cue.get("duck_dialogue") is False and cue.get("under_dialogue"):
            errors.append(f"{tag}: cues under dialogue must preserve it (duck_dialogue != false)")
    return errors


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    args = parser.parse_args(argv)
    errors = lint(Path(args.project) / "cue-sheet.json")
    print(json.dumps({"errors": errors}, ensure_ascii=False, indent=2))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
