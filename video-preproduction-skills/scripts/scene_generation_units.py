"""Partition board rows into production generation units (DES-94).

Normal rows stay grouped by their board GEN. A row marked
``render_mode=previs_v2v`` is never folded into that normal prompt unit:
it becomes its own ``PV-<cut>`` unit so the plate/motion contract remains
separate and auditable.
"""
from __future__ import annotations

from typing import Any

VALID_PREVIS_USAGE = {"source_edit", "motion_reference"}


def _clean(value: Any) -> str:
    return str(value or "").strip()


def _base_gen(value: Any) -> str:
    return _clean(value).split("@", 1)[0]


def partition_units(rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[str]]:
    """Return ``(units, errors)`` with every valid board cut assigned once.

    Unit keys are stable and deliberately small: ``unit_id``, ``kind``,
    ``gen``, ``cuts`` and ``previs_usage``. Previs units also carry
    ``source_gen`` when the board row had one.
    """
    errors: list[str] = []
    seen: dict[str, int] = {}

    for idx, row in enumerate(rows):
        cut = _clean(row.get("cut"))
        if not cut:
            errors.append(f"row {idx + 1}: missing cut")
            continue
        if cut in seen:
            errors.append(f"{cut}: duplicate board row (first row {seen[cut] + 1})")
            continue
        seen[cut] = idx

        if _clean(row.get("render_mode")).lower() == "previs_v2v":
            usage = _clean(row.get("previs_usage")) or "source_edit"
            if usage not in VALID_PREVIS_USAGE:
                errors.append(f"{cut}: invalid previs_usage {usage!r}")
        elif not _base_gen(row.get("gen")):
            errors.append(f"{cut}: missing gen for normal generation unit")

    if errors:
        return [], errors

    units: list[dict[str, Any]] = []
    normal_by_gen: dict[str, dict[str, Any]] = {}
    for row in rows:
        cut = _clean(row.get("cut"))
        source_gen = _base_gen(row.get("gen"))
        if _clean(row.get("render_mode")).lower() == "previs_v2v":
            unit_id = f"PV-{cut}"
            unit: dict[str, Any] = {
                "unit_id": unit_id,
                "kind": "previs",
                "gen": unit_id,
                "cuts": [row],
                "previs_usage": _clean(row.get("previs_usage")) or "source_edit",
            }
            if source_gen:
                unit["source_gen"] = source_gen
            units.append(unit)
            continue

        normal_unit: dict[str, Any] | None = normal_by_gen.get(source_gen)
        if normal_unit is None:
            normal_unit = {
                "unit_id": source_gen,
                "kind": "normal",
                "gen": source_gen,
                "cuts": [],
                "previs_usage": None,
            }
            normal_by_gen[source_gen] = normal_unit
            units.append(normal_unit)
        normal_unit["cuts"].append(row)

    return units, []
