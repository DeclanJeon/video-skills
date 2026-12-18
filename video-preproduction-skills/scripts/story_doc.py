#!/usr/bin/env python3
"""Shared reader for SYN / PLT / SCR story documents (DES-70).

Registries live in the repo-level ``references/`` directory so every script reads the same vocabulary.
Nothing here judges quality; ``story_lint.py`` and ``directing_compiler.py`` build on these readers.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

REFERENCES = Path(__file__).resolve().parents[2] / "references"
BEAT_REGISTRY = REFERENCES / "story-beat-functions.yaml"
STRUCTURE_PROFILES = REFERENCES / "story-structure-profiles.yaml"


def load_beat_registry(path: Path | None = None) -> dict[str, dict[str, Any]]:
    """Return ``{function id: entry}`` in file order."""
    data = yaml.safe_load((path or BEAT_REGISTRY).read_text(encoding="utf-8"))
    return {item["id"]: item for item in data["functions"]}


def load_structure_profiles(path: Path | None = None) -> dict[str, Any]:
    return yaml.safe_load((path or STRUCTURE_PROFILES).read_text(encoding="utf-8"))


def length_tier(duration_s: float | None, serial: bool = False) -> str | None:
    """Tier name for a runtime in seconds; ``None`` when the runtime is unknown. A boundary belongs to the shorter tier."""
    if serial:
        return "serial"
    if duration_s is None:
        return None
    tiers = load_structure_profiles()["tiers"]
    for name in ("micro", "short", "mid", "long"):
        if duration_s <= tiers[name]["max_s"]:
            return name
    return "long"
