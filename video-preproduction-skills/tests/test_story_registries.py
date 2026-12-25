"""DES-70 §3.4 / DES-72 §2.1-2.2: beat-function registry and length-tier profiles."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

PRE = Path(__file__).resolve().parents[1]
ROOT = PRE.parent
sys.path.insert(0, str(PRE / "scripts"))

import story_doc as sd  # noqa: E402


def test_beat_registry_ids_and_mappings():
    reg = sd.load_beat_registry()
    assert list(reg) == ["hook", "setup", "inciting", "escalation", "contact", "reveal", "turn", "crisis", "climax", "button", "breather"]
    windows = {"hook", "setup", "escalate", "turn", "ending"}
    dplan = {"hook", "escalation", "contact", "reveal", "turn", "button"}
    for item in reg.values():
        assert item["window"] in windows
        df = item["dplan_function"]
        assert (df if isinstance(df, str) else df["value"]) in dplan
    assert reg["setup"]["dplan_function"] == {"value": "escalation", "fallback": True}
    assert reg["crisis"]["window"] == "turn" and reg["climax"]["window"] == "ending"


def test_overlays_resolve_to_registry_ids():
    data = yaml.safe_load((ROOT / "references/story-beat-functions.yaml").read_text(encoding="utf-8"))
    ids = set(sd.load_beat_registry())
    for overlay in data["overlays"].values():
        assert set(overlay.values()) <= ids
    assert data["overlays"]["DES-17"] == {"C1": "hook", "C2": "escalation", "C3": "turn", "C4": "button"}


def test_argument_aliases_present():
    reg = sd.load_beat_registry()
    assert reg["hook"]["aliases"]["argument"] == ["question"]
    assert reg["escalation"]["aliases"]["argument"] == ["evidence"]
    assert reg["turn"]["aliases"]["argument"] == ["reframe"]
    assert reg["button"]["aliases"]["argument"] == ["takeaway"]


@pytest.mark.parametrize("dur,serial,tier", [
    (60, False, "micro"), (61, False, "short"), (180, False, "short"), (181, False, "mid"),
    (480, False, "mid"), (1200, False, "long"), (1500, False, "long"), (30, True, "serial"), (None, False, None),
])
def test_length_tier(dur, serial, tier):
    assert sd.length_tier(dur, serial) == tier


def test_structure_profile_positions_have_source_and_confidence():
    prof = sd.load_structure_profiles()
    assert set(prof["tiers"]) == {"micro", "short", "mid", "long", "serial"}
    assert prof["positions"]
    for pid, pos in prof["positions"].items():
        assert pid.startswith("POS-") and pos["source"] and pos["confidence"] == "I"
    assert prof["positions"]["POS-revenge-peak"]["pct"] == [60, 70]
    assert prof["precedence"] == ["route_contract", "subgenre_device_card", "genre_card", "gdp", "length_tier"]


def test_function_windows_cover_every_function_and_tier():
    prof = sd.load_structure_profiles()
    ids = set(sd.load_beat_registry())
    for tier in ("micro", "short", "mid", "long"):
        fw = prof["function_windows"][tier]
        assert set(fw) == ids
        for lo, hi in fw.values():
            assert 0 <= lo <= hi <= 100
