#!/usr/bin/env python3
# Provenance: contents-production-skills@fcb657e concept-intake-design/scripts/concept_check.py (blob 2f7d8376414b0079f26060c928b73f9fe7100247)
# Adapted data: contents-production-skills@fcb657e concept-intake-design/references/concept-taxonomy.yaml (blob 6aca22a99287fb1670aa997423d06dd7f662850f)
# Adapted data: contents-production-skills@fcb657e concept-intake-design/references/concept-rules.yaml (blob e36857d70342feb60b3b4a569347a3c35f7aad7d)
"""Validate a BRF/BOR concept selection against the packaged taxonomy and rules.

Usage: python3 concept_check.py selection.json [--taxonomy PATH] [--rules PATH] | [--v2]

Prints one JSON report: unknown values, missing required axes, compatibility
issues (error/warn/info, override-aware), merged direction-rule packs, and
v2 BRF/BOR consumer routing.
Exit code 1 when a blocking error remains, 2 on unreadable input, else 0.
Read-only: never writes files or calls a network.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

NO_SPEECH_BLOCKED = ("dialogue_driven", "narration_driven")

V2_CONSUMER_MAP: dict[str, list[str]] = {
    "props_wardrobe": ["PRP", "WRD"],
    "forbidden_props": ["WLD#forbidden", "PRP", "SCR", "STB", "QA5"],
    "acting_dialogue": ["SCR", "CNT.layers.performance"],
    "color_texture": ["LOOK", "LGT"],
    "music_sfx": ["SND"],
    "emotion_intensity": ["PLT", "CNT.layers.performance"],
    "camera_edit": ["CNT.layers.camera", "CNT.layers.edit", "BOR"],
    "conflict_pattern": ["PLT", "BOR"],
}


def _items(*ids: str) -> list[dict[str, str]]:
    return [{"id": item_id} for item_id in ids]


def load_yaml(path: Path) -> dict[str, Any]:
    import yaml  # PyYAML; used for canonical taxonomy/rule references

    with path.open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected YAML mapping")
    return data


_CONCEPT_REF_DIR = Path(__file__).resolve().parent.parent / "concept-benchmark" / "references"
DEFAULT_TAXONOMY: dict[str, Any] = load_yaml(_CONCEPT_REF_DIR / "concept-taxonomy.yaml")
DEFAULT_RULES: dict[str, Any] = load_yaml(_CONCEPT_REF_DIR / "concept-rules.yaml")


def index(taxonomy: dict[str, Any]) -> dict[str, Any]:
    axes: dict[str, Any] = {}
    for axis in taxonomy["axes"]:
        groups = {g["id"]: {i["id"] for i in g["items"]} for g in axis["groups"]}
        axes[axis["id"]] = {"axis": axis, "groups": groups, "all": set().union(*groups.values())}
    return axes


def values(sel: dict[str, Any], key: str) -> list[str]:
    if key.startswith("direction."):
        value = (sel.get("direction") or {}).get(key.split(".", 1)[1])
    else:
        value = sel.get(key)
    if value in (None, "", [], {}):
        return []
    return list(value) if isinstance(value, list) else [value]


def matches(sel: dict[str, Any], when: dict[str, Any]) -> bool:
    for key, expected in when.items():
        wanted = expected if isinstance(expected, list) else [expected]
        if not set(values(sel, key)) & set(wanted):
            return False
    return True


def unknown_values(sel: dict[str, Any], axes: dict[str, Any]) -> list[str]:
    problems: list[str] = []
    for axis_id, meta in axes.items():
        if axis_id == "direction":
            direction = sel.get("direction") or {}
            if not isinstance(direction, dict):
                problems.append("direction: must be mapping")
                continue
            for group, item in direction.items():
                if group not in meta["groups"]:
                    problems.append(f"direction.{group}: unknown group")
                elif item not in meta["groups"][group]:
                    problems.append(f"direction.{group}: unknown value {item!r}")
            continue
        for item in values(sel, axis_id):
            if item not in meta["all"]:
                problems.append(f"{axis_id}: unknown value {item!r}")
        limit = meta["axis"].get("max")
        if limit and len(values(sel, axis_id)) > limit:
            problems.append(f"{axis_id}: more than {limit} values")
    return problems


def missing_required(sel: dict[str, Any], axes: dict[str, Any]) -> list[str]:
    missing = []
    for axis_id, meta in axes.items():
        axis = meta["axis"]
        if not axis.get("required"):
            continue
        if axis_id == "direction":
            if not sel.get("direction"):
                missing.append("direction")
        elif not values(sel, axis_id) and not (axis_id == "duration" and sel.get("duration_custom_s")):
            missing.append(axis_id)
    return missing


def compatibility(sel: dict[str, Any], rules: dict[str, Any]) -> list[dict[str, Any]]:
    overrides = set(sel.get("overrides") or [])
    issues = []
    for rule in rules["compatibility"]:
        if matches(sel, rule["when"]):
            overridden = bool(rule.get("override")) and rule["id"] in overrides
            issues.append(
                {
                    "rule": rule["id"],
                    "severity": "info" if overridden else rule["severity"],
                    "message": rule["msg"],
                    "fix": rule.get("fix"),
                    "overridden": overridden,
                }
            )
    if "no_speech" in (sel.get("constraints") or []) and (sel.get("direction") or {}).get("sound") in NO_SPEECH_BLOCKED:
        issues.append(
            {
                "rule": "C100",
                "severity": "error",
                "message": "no-speech constraint with a dialogue/narration sound axis",
                "fix": "choose silent, music-driven or ASMR sound",
                "overridden": False,
            }
        )
    return issues


def direction_rules(sel: dict[str, Any], rules: dict[str, Any]) -> dict[str, Any]:
    merged: dict[str, Any] = {"applied": []}
    for pack in rules["direction_rules"]:
        if not matches(sel, pack["when"]):
            continue
        merged["applied"].append(pack["id"])
        for key, value in pack["rules"].items():
            if isinstance(value, list):
                merged.setdefault(key, [])
                merged[key] += [v for v in value if v not in merged[key]]
            else:
                merged.setdefault(key, value)
    return merged


def _v2_consumers(merged_rules: dict[str, Any]) -> dict[str, list[str]]:
    return {key: V2_CONSUMER_MAP[key] for key in merged_rules if key in V2_CONSUMER_MAP}


def _extract_payload(payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, str | None]]:
    artifacts: dict[str, str | None] = {
        "brf": payload.get("brf_ref") or payload.get("artifact_id"),
        "bor": payload.get("bor_ref"),
    }
    if "selection" in payload and isinstance(payload["selection"], dict):
        return payload["selection"], artifacts
    if "brf" in payload and isinstance(payload["brf"], dict):
        return payload["brf"], artifacts
    return payload, artifacts


def check(
    sel: dict[str, Any],
    taxonomy: dict[str, Any] | None = None,
    rules: dict[str, Any] | None = None,
    *,
    artifacts: dict[str, str | None] | None = None,
) -> dict[str, Any]:
    if not isinstance(sel, dict):
        raise ValueError("selection must be a JSON object")
    active_taxonomy = DEFAULT_TAXONOMY if taxonomy is None else taxonomy
    active_rules = DEFAULT_RULES if rules is None else rules
    axes = index(active_taxonomy)
    issues = compatibility(sel, active_rules)
    blocking = [i["rule"] for i in issues if i["severity"] == "error"]
    unknown = unknown_values(sel, axes)
    merged_direction = direction_rules(sel, active_rules)
    report: dict[str, Any] = {
        "schema": "brief-axis-check-1.0",
        "artifacts": artifacts or {"brf": sel.get("brf_ref"), "bor": sel.get("bor_ref")},
        "unknown_values": unknown,
        "missing_required": missing_required(sel, axes),
        "compatibility": issues,
        "blocking": blocking,
        "direction_rules": merged_direction,
        "v2_consumers": _v2_consumers(merged_direction),
        "ok": not blocking and not unknown,
    }
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=((__doc__ or " ").splitlines() or [""])[0])
    parser.add_argument("selection")
    parser.add_argument("--taxonomy", default=None, help="Optional YAML taxonomy override")
    parser.add_argument("--rules", default=None, help="Optional YAML rules override")
    parser.add_argument("--v2", action="store_true", help="Use the merged v2 taxonomy+rules (same set genre_profile.py uses: content_kind, device, subgenre ext. …)")
    args = parser.parse_args(argv)
    try:
        raw = json.loads(Path(args.selection).read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError("input JSON must be an object")
        sel, artifacts = _extract_payload(raw)
        if args.v2 and (args.taxonomy or args.rules):
            raise ValueError("--v2 cannot be combined with --taxonomy/--rules")
        taxonomy = load_yaml(Path(args.taxonomy)) if args.taxonomy else None
        rules = load_yaml(Path(args.rules)) if args.rules else None
        if args.v2:
            import taxonomy_v2 as tv  # 지연 import: taxonomy_v2가 이 모듈을 import한다
            report = tv.check(sel, artifacts=artifacts)
        else:
            report = check(sel, taxonomy, rules, artifacts=artifacts)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False))
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not report["blocking"] else 1


if __name__ == "__main__":
    sys.exit(main())
