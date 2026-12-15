"""Platform UI zones for burned captions (DES-62 §4.3). Pure geometry, no I/O.

A zone set is only trusted when its status is `verified`; callers pass an empty tuple (the default) to skip the check.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class HardZones:
    top_pct: float
    bottom_pct: float
    right_pct: float
    left_pct: float = 0.0


def violating_boxes(boxes: list[tuple[int, int, int, int]], width: int, height: int, zones: HardZones) -> list[int]:
    """Indices of boxes that enter the top, bottom or right UI zone."""
    top = zones.top_pct / 100 * height
    bottom = height - zones.bottom_pct / 100 * height
    right = width - zones.right_pct / 100 * width
    left = zones.left_pct / 100 * width
    return [i for i, (x0, y0, x1, y1) in enumerate(boxes) if y0 < top or y1 > bottom or x1 > right or x0 < left]
