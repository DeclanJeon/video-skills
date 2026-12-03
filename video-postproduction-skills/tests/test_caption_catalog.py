"""62종 자산 도달 보장: 자동 선택이 못 닿는 것도 명시 지정으로는 반드시 닿아야 한다."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CAPTION_ASSETS = ROOT / "caption-direction/assets"
for path in (CAPTION_ASSETS, ROOT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from caption_design.motion_presets import list_motion_presets  # noqa: E402
from caption_design.profiles import list_profiles  # noqa: E402
from caption_design.templates import list_templates  # noqa: E402
from postproduction.caption_only import (  # noqa: E402
    catalog_reachability, select_caption_profile,
)
from postproduction.errors import ContractError  # noqa: E402

DIRS = {"profiles": ROOT / "caption-direction/profiles",
        "motions": ROOT / "caption-direction/motions",
        "templates": ROOT / "caption-direction/templates"}


@pytest.mark.parametrize("kind, ids", [
    ("profiles", [p.name for p in list_profiles(DIRS["profiles"])]),
    ("motions", [p.id for p in list_motion_presets(DIRS["motions"])]),
    ("templates", [t.id for t in list_templates(DIRS["templates"])]),
])
def test_every_asset_can_be_selected_explicitly(kind, ids):
    report = catalog_reachability(**DIRS)
    assert set(ids) == set(report[kind]), f"{kind}: 로더가 읽은 id와 카탈로그가 다름"
    assert all(report["explicit"][kind].values()), f"{kind}: 명시 지정 불가 자산이 있음"


def test_catalog_totals_match_the_measured_table():
    report = catalog_reachability(**DIRS)
    totals = report["totals"]
    assert totals == {"profiles": 33, "motions": 17, "templates": 12, "all": 62}
    assert report["auto_counts"] == {"profiles": 25, "motions": 11, "templates": 11, "all": 47}


def test_unreachable_by_auto_is_named_not_hidden():
    report = catalog_reachability(**DIRS)
    assert "shorts-ko-pastel-glow" in report["unreachable_auto"]["profiles"]
    assert "longform-vox-chalkboard" in report["unreachable_auto"]["templates"]
    assert len(report["unreachable_auto"]["motions"]) == 6


def test_explicit_profile_beats_tone_mapping():
    assert select_caption_profile("shorts", "ko", "clean") == "shorts-ko-clean-bilingual"
    assert select_caption_profile("shorts", "ko", "clean",
                                  style_profile="shorts-ko-pastel-glow") == "shorts-ko-pastel-glow"


def test_explicit_motion_and_template_are_passed_through():
    report = catalog_reachability(**DIRS)
    assert report["explicit"]["motions"]["motion-whip-blur"] is True
    assert report["explicit"]["templates"]["longform-vox-chalkboard"] is True


def test_unknown_explicit_profile_is_rejected():
    with pytest.raises(ContractError) as error:
        select_caption_profile("shorts", "ko", "clean", style_profile="shorts-ko-nonexistent")
    assert error.value.stage == "caption_only"
