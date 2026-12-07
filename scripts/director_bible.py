"""Director Decision Pack SSOT (P1): one validated document unifying scattered directing decisions.

The video-skills knowledge already lives in department references (camera-motion-lexicon,
music-design, thumbnail archetypes, genre cards). The director bible does not replace them —
it is the per-project SSOT that *selects and pins* decisions, and the linter checks it for
completeness and internal contradiction before prompts are compiled from it.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

REQUIRED_SECTIONS = ("visual_style", "camera_language", "lighting_policy", "performance_policy",
                     "pacing_policy", "first_frame_policy", "forbidden_cliches")
KNOWN_CAMERA_MOVES = ("push-in", "pull-back", "orbit", "crane-up", "crane-down", "truck", "dolly-in",
                      "handheld", "static", "whip-pan", "tilt-up", "tilt-down")


def validate_bible(data: dict) -> list[str]:
    errors: list[str] = []
    if data.get("format") != "director-bible/1":
        errors.append("format must be director-bible/1")
    for section in REQUIRED_SECTIONS:
        if section not in data:
            errors.append(f"missing section: {section}")
    camera = data.get("camera_language") or {}
    moves = camera.get("allowed_moves") or []
    if not moves:
        errors.append("camera_language.allowed_moves must be a non-empty list")
    unknown = [m for m in moves if m not in KNOWN_CAMERA_MOVES]
    if unknown:
        errors.append(f"unknown camera moves (check camera-motion-lexicon.yaml first): {unknown}")
    pacing = data.get("pacing_policy") or {}
    for key in ("avg_cut_s", "max_static_s"):
        if key in pacing:
            try:
                if float(pacing[key]) <= 0:
                    errors.append(f"pacing_policy.{key} must be positive")
            except (TypeError, ValueError):
                errors.append(f"pacing_policy.{key} must be numeric")
    avg, static = pacing.get("avg_cut_s"), pacing.get("max_static_s")
    if isinstance(avg, (int, float)) and isinstance(static, (int, float)) and static < avg:
        errors.append(f"contradiction: max_static_s {static} < avg_cut_s {avg} — static shots can never reach average length")
    cliches = data.get("forbidden_cliches")
    if isinstance(cliches, list) and len(cliches) == 0:
        errors.append("forbidden_cliches is empty — a director who forbids nothing is not a decision system")
    first_frame = data.get("first_frame_policy") or {}
    if first_frame and not first_frame.get("rule"):
        errors.append("first_frame_policy.rule is required — what must the first frame establish")
    return errors


def scaffold(channel: str, out_path: Path) -> Path:
    data = {
        "format": "director-bible/1", "channel": channel,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "visual_style": {"rule": "", "references": []},
        "camera_language": {"allowed_moves": ["static", "push-in"], "banned_moves": [], "rule": ""},
        "lighting_policy": {"rule": ""},
        "performance_policy": {"rule": ""},
        "pacing_policy": {"avg_cut_s": 4.0, "max_static_s": 8.0, "rule": ""},
        "first_frame_policy": {"rule": ""},
        "forbidden_cliches": ["예시: 의미 없는 슬로우 줌인"],
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="director bible validator/scaffolder")
    sub = parser.add_subparsers(dest="command", required=True)
    v = sub.add_parser("validate")
    v.add_argument("bible", type=Path)
    s = sub.add_parser("scaffold")
    s.add_argument("channel")
    s.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "scaffold":
        scaffold(args.channel, args.out)
        print(json.dumps({"ok": True, "out": str(args.out)}))
        return 0
    data = json.loads(args.bible.read_text(encoding="utf-8"))
    errors = validate_bible(data)
    print(json.dumps({"ok": not errors, "errors": errors}, ensure_ascii=False, indent=2))
    return 0 if not errors else 2


if __name__ == "__main__":
    sys.exit(main())
