"""DES-62 E6: time-of-day table + selector, palette lock, costume/background contrast."""
import csv
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pytest

_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(_ROOT / "video-preproduction-skills" / "scripts")]

import palette_check as pc  # noqa: E402
import sun_position as sp  # noqa: E402
import tod_select as ts  # noqa: E402

ROWS = ts.load_rows()
COLS = ["tod_rule", "name", "sun_elevation_min", "sun_elevation_max", "weather", "interior", "color_temp_k", "shadow_hardness", "contrast_ratio",
        "key_direction", "mood_tags", "practicals", "avoid", "confidence", "evidence_refs"]
LAT, LON = 37.5, 127.0


def state(local_time, date="2026-06-21", weather="clear", with_coords=True):
    s = {"date": date, "local_time": local_time, "utc_offset_h": 9, "weather": {"state": weather}, "wetness": {"surface": "dry"}}
    if with_coords:
        s |= {"latitude": LAT, "longitude": LON}
    return s


def time_with_elevation(lo, hi, date="2026-06-21"):
    for m in range(0, 1440, 2):
        t = datetime.strptime(date, "%Y-%m-%d") + timedelta(minutes=m)
        el = sp.solar_position((t - timedelta(hours=9)).replace(tzinfo=timezone.utc), LAT, LON)["elevation_deg"]
        if lo <= el < hi:
            return t.strftime("%H:%M")
    raise AssertionError("no such time")


# ---------------------------------------------------------------- table
def test_table_shape_and_provenance():
    assert list(ROWS[0]) == COLS and len({r["tod_rule"] for r in ROWS}) == len(ROWS) == 8
    assert all(r["confidence"] == "I" and r["evidence_refs"] for r in ROWS)
    reg = {r["source_id"] for r in csv.DictReader((_ROOT / "references/knowledge-source-registry.csv").open(encoding="utf-8"))}
    assert all(ref in reg for r in ROWS for ref in r["evidence_refs"].split("|"))


def test_exterior_sun_rows_cover_every_elevation_without_gaps_or_overlaps():
    ext = sorted((r for r in ROWS if r["interior"] == "false" and r["tod_rule"] != "TOD-overcast"), key=lambda r: float(r["sun_elevation_min"]))
    assert float(ext[0]["sun_elevation_min"]) == -90 and float(ext[-1]["sun_elevation_max"]) == 90
    assert all(float(a["sun_elevation_max"]) == float(b["sun_elevation_min"]) for a, b in zip(ext, ext[1:]))


# ---------------------------------------------------------------- selector
@pytest.mark.parametrize("lo,hi,expected", [(40, 90, "TOD-midday"), (6, 40, "TOD-day"), (0, 6, "TOD-golden"), (-6, 0, "TOD-dawn-blue"), (-90, -6, "TOD-night-ext")])
def test_exterior_row_follows_the_computed_sun_elevation(lo, hi, expected):
    t = time_with_elevation(lo, hi)
    assert ts.select(state(t), interior=False, rows=ROWS)["row"]["tod_rule"] == expected


def test_overcast_weather_wins_outdoors_in_daylight_but_not_at_night():
    noon = state("12:30", weather="overcast")
    assert ts.select(noon, False, ROWS)["row"]["tod_rule"] == "TOD-overcast"
    assert ts.select(state("23:30", weather="rain"), False, ROWS)["row"]["tod_rule"] == "TOD-night-ext"


def test_interior_uses_day_or_night_by_the_sun():
    assert ts.select(state("12:30"), True, ROWS)["row"]["tod_rule"] == "TOD-day-int"
    assert ts.select(state("23:30"), True, ROWS)["row"]["tod_rule"] == "TOD-night-int"


def test_partly_cloudy_midday_is_covered_and_unknown_sun_is_never_guessed():
    assert ts.select(state("12:30", weather="partly_cloudy"), False, ROWS)["row"]["tod_rule"] == "TOD-midday"
    with pytest.raises(ValueError, match="sun position is unknown"):
        ts.select(state("12:30", with_coords=False), False, ROWS)
    assert ts.select(state("12:30", with_coords=False), False, ROWS, tod_rule="TOD-golden")["basis"] == "explicit"
    with pytest.raises(KeyError):
        ts.select(state("12:30"), False, ROWS, tod_rule="TOD-nope")


# ---------------------------------------------------------------- palette lock
def solid(h_deg, s=200, v=200, size=40):
    hsv = np.full((size, size, 3), (int(h_deg / 2), s, v), np.uint8)
    import cv2
    return cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)


def test_lock_validation():
    assert pc.validate_lock({"main": [10, 200], "accent": [50], "tolerance_deg": 20}) == []
    assert pc.validate_lock({"main": [], "accent": []}) and pc.validate_lock({"main": [10], "accent": [1, 2]}) and pc.validate_lock({"main": [400]})
    assert pc.validate_lock({"main": [10], "tolerance_deg": 0})


def test_frames_within_the_lock_pass_and_extra_or_stray_hues_warn():
    lock = {"main": [10, 210], "accent": [50], "tolerance_deg": 20}
    ok = [solid(10), solid(210), solid(50)]
    assert pc.check_frames(ok, lock) == []
    extra = ok + [solid(130)]                                               # a 4th dominant hue, outside the lock
    f = pc.check_frames(extra, lock)
    assert {x["code"] for x in f} == {"PA01"} and any("allows 3" in x["message"] for x in f) and any("outside the locked hues" in x["message"] for x in f)
    assert any("outside" in x["message"] for x in pc.check_frames([solid(130)], lock))


def test_gray_frames_are_unmeasured_not_a_pass_or_a_failure():
    gray = np.full((20, 20, 3), 128, np.uint8)
    f = pc.check_frames([gray], {"main": [10], "accent": []})
    assert f[0]["severity"] == "info" and "unmeasured" in f[0]["message"]
    assert pc.check_frames([solid(10)], {"main": []})[0]["message"].startswith("palette_lock invalid")


# ---------------------------------------------------------------- contrast
def test_ciede2000_matches_published_reference_pairs():
    # Sharma, Wu & Dalal (2005) test data, pairs 1-2
    assert pc.delta_e00((50.0, 2.6772, -79.7751), (50.0, 0.0, -82.7485)) == pytest.approx(2.0425, abs=1e-3)
    assert pc.delta_e00((50.0, 3.1571, -77.2803), (50.0, 0.0, -82.7485)) == pytest.approx(2.8615, abs=1e-3)
    assert pc.delta_e00((50, 10, 10), (50, 10, 10)) == 0.0


def test_cb01_warns_when_costume_and_background_have_similar_lightness():
    dark, light = np.full((30, 30, 3), 40, np.uint8), np.full((30, 30, 3), 220, np.uint8)
    close = pc.costume_background_contrast(dark, np.full((30, 30, 3), 55, np.uint8))
    far = pc.costume_background_contrast(dark, light)
    assert close["finding"]["code"] == "CB01" and far["finding"] is None and far["delta_l"] > 50 > close["delta_l"]


def test_regions_pick_the_part_of_the_sheet_to_compare():
    sheet = np.zeros((40, 40, 3), np.uint8)
    sheet[:, 20:] = 230                                                     # left half dark, right half light
    bg = np.full((40, 40, 3), 235, np.uint8)
    left = pc.costume_background_contrast(sheet, bg, costume_region=(0, 0, 0.5, 1))
    right = pc.costume_background_contrast(sheet, bg, costume_region=(0.5, 0, 1, 1))
    assert left["finding"] is None and right["finding"]["code"] == "CB01"
