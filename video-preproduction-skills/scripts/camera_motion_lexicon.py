"""Validate and query camera-motion vocabulary cards.

The lexicon links movement language to narrative intent, provider prompt
variants, known failure modes, and validation tests. It does not override a
previs camera lock when one exists.
"""
from __future__ import annotations

import re
from typing import Any

MODELS = {"veo", "kling", "seedance"}
MOTION_LANGUAGE = re.compile(r"(push|dolly|orbit|crane|pan|tilt|track|advanc|circle|rise|drift|whip|follow)|카메라|전진|궤도|상승|팬|틸트", re.I)


def find_move(data: dict[str, Any], move_id: str) -> dict[str, Any] | None:
    return next((m for m in data.get("moves", []) if m.get("move_id") == move_id), None)


def validate(data: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    moves = data.get("moves")
    if not isinstance(moves, list) or not moves:
        return ["moves must be a non-empty list"]
    seen: set[str] = set()
    for move in moves:
        mid = str(move.get("move_id") or "?")
        if mid in seen:
            errors.append(f"{mid}: duplicate move_id")
        seen.add(mid)
        for field in ("intent", "movement", "framing", "emotional_effect"):
            if not isinstance(move.get(field), str) or not move.get(field):
                errors.append(f"{mid}: {field} is required")
        if not isinstance(move.get("genre_fit"), list) or not move.get("genre_fit"):
            errors.append(f"{mid}: genre_fit must be a non-empty list")
        variants = move.get("prompt_variants")
        if not isinstance(variants, dict) or not MODELS <= set(variants):
            errors.append(f"{mid}: prompt_variants must include {sorted(MODELS)}")
        else:
            for model in sorted(MODELS):
                text = variants.get(model)
                if not isinstance(text, str) or not MOTION_LANGUAGE.search(text):
                    errors.append(f"{mid}: {model} prompt lacks motion language")
        if not isinstance(move.get("failure_modes"), list) or not move.get("failure_modes"):
            errors.append(f"{mid}: failure_modes must be a non-empty list")
        validation = move.get("validation")
        if not isinstance(validation, dict) or not validation.get("required_tests"):
            errors.append(f"{mid}: validation.required_tests is required")
    return errors
