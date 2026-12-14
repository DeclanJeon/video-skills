#!/usr/bin/env python3
"""ENV state (DES-61 §4.5): time, weather, wetness and practicals of an environment, checked across cuts of a scene.

  DE01  adjacent cuts of one scene differ in weather / wetness / practical lights / sun position with no time cut declared
  DE02  surface wetness contradicts `dry_after_min` and the time since the last rain
"""
from __future__ import annotations

import re
from datetime import datetime

from sun_position import local_to_utc, solar_position

WEATHER = ("clear", "partly_cloudy", "overcast", "rain", "snow", "fog", "storm")
SURFACE = ("dry", "damp", "wet")
HHMM = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
TIME_CUT_RELATIONS = ("time_elision", "cross_cut", "flashback", "intentional_discontinuity")
SUN_AZIMUTH_TOL, SUN_ELEVATION_TOL = 15.0, 10.0      # initial values (hypothesis), not measured


def validate(s: dict) -> list[str]:
    errs: list[str] = []
    try:
        datetime.strptime(str(s.get("date", "")), "%Y-%m-%d")
    except ValueError:
        errs.append("date must be YYYY-MM-DD")
    if not HHMM.match(str(s.get("local_time", ""))):
        errs.append("local_time must be HH:MM")
    for k, lo, hi in (("latitude", -90, 90), ("longitude", -180, 180)):
        if k in s and (not isinstance(s[k], (int, float)) or isinstance(s[k], bool) or not lo <= s[k] <= hi):
            errs.append(f"{k} must be a number in [{lo}, {hi}]")
    w = s.get("weather", {})
    if w.get("state") not in WEATHER:
        errs.append(f"weather.state must be one of {WEATHER}")
    if "since_local" in w and not HHMM.match(str(w["since_local"])):
        errs.append("weather.since_local must be HH:MM")
    wet = s.get("wetness", {})
    if wet.get("surface") not in SURFACE:
        errs.append(f"wetness.surface must be one of {SURFACE}")
    if "dry_after_min" in wet and (not isinstance(wet["dry_after_min"], int) or isinstance(wet["dry_after_min"], bool) or wet["dry_after_min"] < 0):
        errs.append("wetness.dry_after_min must be a non-negative integer")
    if wet.get("last_rain_local") not in (None, "") and not HHMM.match(str(wet.get("last_rain_local"))):
        errs.append("wetness.last_rain_local must be HH:MM or null")
    for i, p in enumerate(s.get("practicals", [])):
        if not p.get("id") or not isinstance(p.get("on"), bool):
            errs.append(f"practicals[{i}] needs id and boolean on")
    return errs


def sun(s: dict) -> dict | None:
    """Sun position for the state, or None when the state lacks the data (no invention)."""
    if "latitude" not in s or "longitude" not in s:
        return None
    return solar_position(local_to_utc(s["date"], s["local_time"], float(s.get("utc_offset_h", 0))), s["latitude"], s["longitude"])


def _minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def wetness_findings(s: dict) -> list[str]:
    wet = s.get("wetness", {})
    rain, after = wet.get("last_rain_local"), wet.get("dry_after_min")
    if not rain or after is None:
        return []
    elapsed = _minutes(s["local_time"]) - _minutes(rain)
    if elapsed < 0:
        return []
    if wet["surface"] == "dry" and elapsed < after:
        return [f"surface is dry only {elapsed} min after rain but dry_after_min is {after}"]
    if wet["surface"] == "wet" and elapsed > after:
        return [f"surface is still wet {elapsed} min after rain but dry_after_min is {after}"]
    return []


def _diff(a: dict, b: dict) -> list[str]:
    out = []
    if a["weather"]["state"] != b["weather"]["state"]:
        out.append(f"weather {a['weather']['state']} -> {b['weather']['state']}")
    if a["wetness"]["surface"] != b["wetness"]["surface"]:
        out.append(f"wetness {a['wetness']['surface']} -> {b['wetness']['surface']}")
    pa = {p["id"]: p["on"] for p in a.get("practicals", [])}
    for p in b.get("practicals", []):
        if p["id"] in pa and pa[p["id"]] != p["on"]:
            out.append(f"practical {p['id']} {'on' if pa[p['id']] else 'off'} -> {'on' if p['on'] else 'off'}")
    sa, sb = sun(a), sun(b)
    if sa and sb:
        daz = abs((sa["azimuth_deg"] - sb["azimuth_deg"] + 180) % 360 - 180)
        if daz > SUN_AZIMUTH_TOL or abs(sa["elevation_deg"] - sb["elevation_deg"]) > SUN_ELEVATION_TOL:
            out.append(f"sun moves {daz:.0f} deg in azimuth / {abs(sa['elevation_deg'] - sb['elevation_deg']):.0f} deg in elevation")
    return out


def check_cuts(cuts: list[dict], states: dict[str, dict]) -> list[dict]:
    """`cuts`: ordered board rows (scene, cut, location, join_relation); `states`: ENV id -> validated state block."""
    findings: list[dict] = []
    for env_id, s in states.items():
        for msg in wetness_findings(s):
            findings.append({"code": "DE02", "severity": "warning", "env": env_id, "message": msg})
    envs = []
    for c in cuts:
        ids = [t for t in re.findall(r"ENV-\d+", c.get("location", "")) if t in states]
        envs.append(ids[0] if ids else None)
    for i in range(1, len(cuts)):
        a, b = cuts[i - 1], cuts[i]
        if a.get("scene") != b.get("scene") or not envs[i - 1] or not envs[i] or envs[i - 1] == envs[i]:
            continue
        if (b.get("join_relation") or "") in TIME_CUT_RELATIONS or states[envs[i]].get("time_cut"):
            continue
        d = _diff(states[envs[i - 1]], states[envs[i]])
        if d:
            findings.append({"code": "DE01", "severity": "warning", "cut": b["cut"], "message": f"{a['cut']} -> {b['cut']}: {'; '.join(d)} without a declared time cut"})
    return findings
