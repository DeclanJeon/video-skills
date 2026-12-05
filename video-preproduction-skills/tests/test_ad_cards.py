import json
from pathlib import Path

import ad_card_map as cm
import ad_archetype

ROOT = Path(__file__).resolve().parents[2]
KB = Path(__file__).resolve().parents[1] / "ad-kb"


def test_every_ad_card_is_mapped_and_valid():
    files = sorted((ROOT / "prompt-guides/cards/catalog/ad").glob("ad.ad-*.md"))
    data = json.loads((KB / "ad_card_archetypes.json").read_text(encoding="utf-8"))["cards"]
    assert len(files) == 79 and set(data) == {f.stem for f in files}
    valid = set(json.loads((KB / "ad_archetypes.json").read_text(encoding="utf-8"))["archetypes"])
    for cid, v in data.items():
        assert v["archetypes"] and set(v["archetypes"]) <= valid and v["techniques"], cid


def test_mapping_is_not_stale():
    assert cm.main(["--check"]) == 0


def test_anti_ad_cards_flagged():
    data = json.loads((KB / "ad_card_archetypes.json").read_text(encoding="utf-8"))["cards"]
    anti = [c for c, v in data.items() if v["anti_ad"]]
    assert len(anti) == 6 and all(".ad-anti_ad." in c for c in anti)


def test_cf_card_directives_registered_and_should_only():
    import gdk_build as gb
    assert gb.validate(gb.load_cards()) == []
    cf = next(c for c in gb.load_cards() if c["card_id"] == "GDC-format.cf")
    ad = [d for d in cf["directives"] if d["key"].startswith("ad.")]
    assert len(ad) == 9 and all(d["strength"] == "should" for d in ad)


def test_micro_ep_drama_directives_do_not_apply_to_ads():
    """DES-40: the serial cliffhanger `must` and 'one event' rule are drama conventions; a format=cf request must not receive them."""
    import genre_profile as gp
    import gdk_query as gq
    ad = gp.build("자동차 광고 30초 유튜브 쇼츠 만들어줘")
    ids = {x["id"] for x in gq.query(ad, "story-writer")["selected"]}
    assert "GDC-length_class.micro_ep.D02" not in ids and "GDC-length_class.micro_ep.D01" not in ids
    assert "GDC-length_class.micro_ep.D03" in ids and "GDC-format.cf.D05" in ids
    drama = gp.build("오피스 로맨스 숏드라마 60초 만들어줘")
    dids = {x["id"] for x in gq.query(drama, "story-writer")["selected"]}
    assert "GDC-length_class.micro_ep.D02" in dids
