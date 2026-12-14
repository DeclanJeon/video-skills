#!/usr/bin/env python3
"""Deterministic solar position (NOAA/Meeus low-precision algorithm) for ENV light continuity (DES-61 §4.5).

Accuracy is about 0.01 degrees without atmospheric refraction, far inside what direction decisions need. Longitude is
east-positive. `solar_position` takes a timezone-aware or UTC-naive `datetime`; times are interpreted as UTC when naive.
"""
from __future__ import annotations

import argparse
import json
import math
from datetime import datetime, timedelta, timezone


def _julian_day(dt: datetime) -> float:
    dt = dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    y, m = dt.year, dt.month
    if m <= 2:
        y, m = y - 1, m + 12
    a = y // 100
    b = 2 - a + a // 4
    day = dt.day + (dt.hour + (dt.minute + dt.second / 60) / 60) / 24
    return int(365.25 * (y + 4716)) + int(30.6001 * (m + 1)) + day + b - 1524.5


def solar_position(dt: datetime, lat: float, lon: float) -> dict:
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("latitude must be in [-90, 90] and longitude in [-180, 180]")
    jd = _julian_day(dt)
    t = (jd - 2451545.0) / 36525.0
    l0 = (280.46646 + t * (36000.76983 + t * 0.0003032)) % 360
    m = 357.52911 + t * (35999.05029 - 0.0001537 * t)
    e = 0.016708634 - t * (0.000042037 + 0.0000001267 * t)
    mr = math.radians(m)
    c = (math.sin(mr) * (1.914602 - t * (0.004817 + 0.000014 * t)) + math.sin(2 * mr) * (0.019993 - 0.000101 * t)
         + math.sin(3 * mr) * 0.000289)
    true_long = l0 + c
    omega = 125.04 - 1934.136 * t
    lam = true_long - 0.00569 - 0.00478 * math.sin(math.radians(omega))
    eps0 = 23 + (26 + (21.448 - t * (46.815 + t * (0.00059 - t * 0.001813))) / 60) / 60
    eps = eps0 + 0.00256 * math.cos(math.radians(omega))
    decl = math.asin(math.sin(math.radians(eps)) * math.sin(math.radians(lam)))
    y = math.tan(math.radians(eps) / 2) ** 2
    l0r = math.radians(l0)
    eqtime = 4 * math.degrees(y * math.sin(2 * l0r) - 2 * e * math.sin(mr) + 4 * e * y * math.sin(mr) * math.cos(2 * l0r)
                              - 0.5 * y * y * math.sin(4 * l0r) - 1.25 * e * e * math.sin(2 * mr))
    u = dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    minutes = u.hour * 60 + u.minute + u.second / 60
    tst = (minutes + eqtime + 4 * lon) % 1440
    ha = tst / 4 - 180
    if ha < -180:
        ha += 360
    latr, har = math.radians(lat), math.radians(ha)
    cos_zen = max(-1.0, min(1.0, math.sin(latr) * math.sin(decl) + math.cos(latr) * math.cos(decl) * math.cos(har)))
    zen = math.acos(cos_zen)
    elevation = 90 - math.degrees(zen)
    denom = math.cos(latr) * math.sin(zen)
    if abs(denom) < 1e-9:
        azimuth = 180.0 if lat >= 0 else 0.0
    else:
        a = math.degrees(math.acos(max(-1.0, min(1.0, (math.sin(latr) * cos_zen - math.sin(decl)) / denom))))
        azimuth = (a + 180) % 360 if ha > 0 else (540 - a) % 360
    return {"elevation_deg": round(elevation, 3), "azimuth_deg": round(azimuth, 3), "declination_deg": round(math.degrees(decl), 3),
            "equation_of_time_min": round(eqtime, 3)}


def local_to_utc(date: str, local_time: str, utc_offset_h: float) -> datetime:
    d = datetime.strptime(f"{date} {local_time}", "%Y-%m-%d %H:%M")
    return (d - timedelta(hours=utc_offset_h)).replace(tzinfo=timezone.utc)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--date", required=True)
    ap.add_argument("--time", required=True, help="local HH:MM")
    ap.add_argument("--lat", type=float, required=True)
    ap.add_argument("--lon", type=float, required=True)
    ap.add_argument("--utc-offset", type=float, default=0.0)
    a = ap.parse_args(argv)
    print(json.dumps(solar_position(local_to_utc(a.date, a.time, a.utc_offset), a.lat, a.lon), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
