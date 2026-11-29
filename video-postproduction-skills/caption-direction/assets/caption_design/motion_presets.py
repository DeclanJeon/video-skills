"""Reusable caption motion-graphics presets bridging caption_design recipes and quick ASS renderers."""
from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field

from .values import InputError, Model, RecipeId, Renderer

MOTIONS_DIR = Path(__file__).resolve().parents[2] / "motions"


class MotionPreset(Model):
    """Named, non-duplicate motion-graphics bundle mapped to real caption_design recipes."""

    id: str = Field(min_length=1)
    archetype: str = Field(min_length=1)
    primary_recipe: RecipeId
    emphasis_recipe: RecipeId
    graphics_recipes: tuple[RecipeId, ...] = ()
    supported_renderers: tuple[Renderer, ...]
    entrance_ms: int = Field(ge=0, le=1000)
    max_scale: float = Field(ge=1.0, le=1.25)
    max_bursts_per_video: int = Field(default=3, ge=0, le=20)
    pace_fit: tuple[Literal["slow", "even", "fast"], ...]
    supported_genres: tuple[str, ...]
    forbidden_genres: tuple[str, ...] = ()
    ass_entrance_override: str = ""
    description: str = Field(min_length=1)


def list_motion_presets(directory: Path | None = None) -> tuple[MotionPreset, ...]:
    root = directory or MOTIONS_DIR
    loaded = [
        MotionPreset.model_validate_json(path.read_text(encoding="utf-8"))
        for path in sorted(root.glob("*.json"))
    ]
    return tuple(sorted(loaded, key=lambda m: m.id))


def load_motion_preset(id_or_path: str | Path, directory: Path | None = None) -> MotionPreset:
    root = directory or MOTIONS_DIR
    candidate = Path(id_or_path)
    if candidate.is_file():
        return MotionPreset.model_validate_json(candidate.read_text(encoding="utf-8"))
    stem = candidate.stem if candidate.suffix == ".json" else str(id_or_path)
    resolved = root / f"{stem}.json"
    if resolved.is_file():
        return MotionPreset.model_validate_json(resolved.read_text(encoding="utf-8"))
    available = ", ".join(p.stem for p in sorted(root.glob("*.json")))
    raise InputError("motion_preset_not_found", f"{id_or_path} (available: {available})")
