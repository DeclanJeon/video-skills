import json
from pathlib import Path

import ad_archetype as aa

KB = Path(__file__).resolve().parents[1] / "ad-kb"


def ids(r):
    return [x["id"] for x in r]


def test_auto_prefers_car_archetype():
    assert ids(aa.recommend("auto"))[0] == "A3"


def test_device_twist_pulls_reveal_archetype():
    assert "A5" in ids(aa.recommend("auto", ["twist_end"]))[:2]


def test_keywords_contribute():
    r = aa.recommend("food_bev", [], "버거 매크로 질감 슬로모션")
    assert ids(r)[0] == "A2"


def test_deterministic_and_k():
    a = aa.recommend("fashion", ["concept_world"], "네온 룩북", k=3)
    assert a == aa.recommend("fashion", ["concept_world"], "네온 룩북", k=3) and len(a) == 3


def test_unknown_falls_back_to_defaults():
    assert ids(aa.recommend("nonsense")) == ["A1", "A2", "A5"]


def test_every_content_kind_in_data_resolves():
    data = json.loads((KB / "ad_archetypes.json").read_text(encoding="utf-8"))["archetypes"]
    kinds = {k for a in data.values() for k in a["content_kinds"]}
    for k in kinds:
        assert aa.recommend(k)[0]["score"] > 0


def test_archetype_ranges_present():
    data = json.loads((KB / "ad_archetypes.json").read_text(encoding="utf-8"))["archetypes"]
    assert set(data) == {f"A{i}" for i in range(1, 11)}
    for a in data.values():
        assert a["ranges"]["asl_s"]["min"] is not None and a["beats"]
