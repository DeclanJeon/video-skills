"""DES-40: ad overlay + archetype candidates in genre_profile; non-ad requests unchanged."""
import genre_profile as gp


def prof(text):
    return gp.build(text)


def test_car_ad_gets_overlay_and_archetypes():
    g = prof("자동차 광고 30초 유튜브 쇼츠 만들어줘")
    assert "O-AD" in g["overlays"]
    assert g["ad_archetypes"][0]["id"] == "A3" and len(g["ad_archetypes"]) == 3
    for d in ("story-writer", "cinematographer", "film-editor"):
        assert d in g["emphasis"]
    assert "O-PLATFORM:youtube_shorts" in g["overlays"]  # existing overlays kept


def test_food_ad_prefers_macro_archetype():
    g = prof("버거 광고 30초 만들어줘")
    assert "O-AD" in g["overlays"] and g["ad_archetypes"][0]["id"] == "A2"


def test_drama_request_has_no_ad_overlay():
    g = prof("오피스 로맨스 숏드라마 60초 만들어줘")
    assert "O-AD" not in g["overlays"] and "ad_archetypes" not in g


def test_anti_ad_keeps_both_overlays():
    g = prof("반광고 느낌으로 자동차 광고 30초 만들어줘")
    assert "O-ANTI-AD" in g["overlays"] and "O-AD" in g["overlays"]


def test_deterministic():
    a = prof("패션 광고 30초 만들어줘"); b = prof("패션 광고 30초 만들어줘")
    assert a["ad_archetypes"] == b["ad_archetypes"] and a["overlays"] == b["overlays"]
