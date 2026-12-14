#!/usr/bin/env python3
"""Pick a time-of-day lighting row (DES-62 §4.5, E-E) from the ENV state: sun elevation, weather and interior/exterior.

Order: overcast-type weather outdoors > sun elevation (exterior) > interior day/night. Without coordinates the sun is unknown, so the
caller must pass `tod_rule` explicitly (the tool never guesses a time of day). Physical state beats matrix defaults (DES-61).
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import envstate  # noqa: E402

CSV_PATH = Path(__file__).resolve().parents[1] / "lighting-director/references/time-of-day-light.csv"


def load_rows(path: Path = CSV_PATH) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _weather_ok(row: dict, weather: str) -> bool:
    allowed = row["weather"].split("|")
    return "*" in allowed or weather in allowed


def select(state: dict, interior: bool, rows: list[dict] | None = None, tod_rule: str | None = None) -> dict:
    rows = rows if rows is not None else load_rows()
    by_id = {r["tod_rule"]: r for r in rows}
    if tod_rule:
        if tod_rule not in by_id:
            raise KeyError(f"unknown tod_rule {tod_rule}")
        return {"row": by_id[tod_rule], "basis": "explicit", "reasons": [f"tod_rule {tod_rule} chosen by the author"]}
    weather = (state.get("weather") or {}).get("state", "clear")
    sun = envstate.sun(state)
    if sun is None:
        raise ValueError("ENV state has no latitude/longitude: the sun position is unknown; pass tod_rule explicitly")
    el = sun["elevation_deg"]
    if interior:
        want = "TOD-night-int" if el < -6 else "TOD-day-int"
        return {"row": by_id[want], "basis": "sun+interior", "sun": sun, "reasons": [f"interior, sun elevation {el} deg"]}
    if weather in ("overcast", "fog", "rain", "snow", "storm") and el >= -6:
        return {"row": by_id["TOD-overcast"], "basis": "weather", "sun": sun, "reasons": [f"weather {weather} outdoors in daylight"]}
    for r in rows:
        if r["interior"] == "false" and r["tod_rule"] != "TOD-overcast" and float(r["sun_elevation_min"]) <= el < float(r["sun_elevation_max"]) and _weather_ok(r, weather):
            return {"row": r, "basis": "sun", "sun": sun, "reasons": [f"sun elevation {el} deg"]}
    raise LookupError(f"no time-of-day row covers sun elevation {el} deg with weather {weather}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--state", type=Path, required=True, help="JSON file with the ENV state block")
    ap.add_argument("--interior", action="store_true")
    ap.add_argument("--tod-rule")
    a = ap.parse_args(argv)
    print(json.dumps(select(json.loads(a.state.read_text(encoding="utf-8")), a.interior, tod_rule=a.tod_rule), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
