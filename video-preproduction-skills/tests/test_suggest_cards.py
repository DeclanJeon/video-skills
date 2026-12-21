"""suggest_cards: 모호한 요청 → 카드 추천(오프라인). 분류기 호출은 이 모듈에 없고 payload/판정만 테스트한다."""
import re, sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import suggest_cards as S  # noqa: E402


def test_no_network_imports():
    src = Path(S.__file__).read_text(encoding="utf-8")
    assert not re.search(r"^\s*(import|from)\s+(urllib|requests|http|socket|openai|httpx)", src, re.M)


def test_noop_for_non_card_routes():
    assert S.suggest("이 영상에 자막 넣어줘 a.mp4")["mode"] == "noop"
    assert S.suggest("핫한 주제로 쇼츠 만들어줘")["mode"] == "noop"


def test_vague_drama_suggests_native_drama_cards():
    r = S.suggest("드라마 만들어줘")
    assert r["mode"] == "suggest" and r["family"]["value"] == "drama"
    assert all(c["family"] == "drama" for c in r["cards"])
    fb = next(c for c in S.load_cards() if c["id"] == r["fallback"])
    assert fb["family"] == fb["src"] == "drama"          # 폴백은 교차 카드가 아니라 고유 카드
    assert "jev_family_payload" not in r


def test_specific_content_goes_to_device_mode():
    r = S.suggest("복수극 쇼츠 만들어줘")
    assert r["mode"] == "device" and {c["content"] for c in r["cards"]} == {"revenge_cider"}
    assert all("shorts" == next(x for x in S.load_cards() if x["id"] == c["id"])["length"] for c in r["cards"])


def test_content_and_device_already_given_is_noop():
    r = S.suggest("괴담 1인칭 시점 쇼츠")
    assert r["mode"] == "noop" and "이미 지정" in r["reason"]


def test_unknown_family_assumes_drama_and_offers_family_question():
    r = S.suggest("영상 만들어줘")
    assert r["mode"] == "suggest" and r["family"]["assumed"] == "drama"
    assert any("드라마 가정" in a for a in r["assumptions"]) and r["fallback"].startswith("drama.")
    crit = r["jev_family_payload"]["questions"]["family"]["criteria"]
    assert set(crit) == set(S.FAMILIES) | {S.NONE_LABEL}


def test_family_override_restricts_pool():
    r = S.suggest("스마트폰 새로 나왔다고 알리는 영상 만들어줘", family="ad")
    assert r["family"]["basis"] == "분류기 선택 형식" and set(r["jev_payload"]["questions"]["content"]["criteria"]) >= {"tech_launch", S.NONE_LABEL}
    assert all(k in {c["content"] for c in S.load_cards() if c["family"] == "ad"} | {S.NONE_LABEL}
               for k in r["jev_payload"]["questions"]["content"]["criteria"])


def test_classifier_selected_content_resolves_device_cards():
    r = S.suggest("무서운 드라마 만들어줘", content="urban_legend")
    assert r["mode"] == "device" and len(r["cards"]) == 3 and {c["content"] for c in r["cards"]} == {"urban_legend"}
    assert len({c["structure"] for c in r["cards"]}) == 3   # 서로 다른 연출 구조


def test_payload_labels_have_hints_and_none():
    crit = S.suggest("드라마 만들어줘")["jev_payload"]["questions"]["content"]["criteria"]
    assert S.NONE_LABEL in crit and len(crit) >= 30
    assert "무서운" in crit["urban_legend"]                  # 일상어 힌트가 라벨 설명에 들어간다


def test_decide_never_blocks():
    assert S.decide({"choice": "fantasy", "probabilities": {"fantasy": 0.9}})["action"] == "proceed"
    d = S.decide({"choice": "romcom", "probabilities": {"romcom": 0.4, "crush": 0.3, "first_love": 0.2, "none": 0.1}})
    assert d["action"] == "proceed_with_alternatives" and d["alternatives"] == ["crush", "first_love"]
    assert S.decide({"choice": "none", "probabilities": {"none": 0.9}})["action"] == "fallback"
    assert S.decide({"choice": "x", "probabilities": {"x": 0.1}})["action"] == "fallback"
    assert S.decide({"bad": 1})["action"] == "fallback"


def test_coverage_every_content_and_structure_has_cards():
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "prompt-guides" / "_research" / "flucto-market"))
    from library_defs import C, S as ST
    native = Counter(c["content"] for c in S.load_cards() if c["src"] == c["family"])
    assert not [k for k in C if native[k] < 3], [k for k in C if native[k] < 3]
    struct = Counter(c["structure"] for c in S.load_cards())
    assert not [k for k in ST if struct[k] < 4], [k for k in ST if struct[k] < 4]


def test_card_ids_unique_and_parseable():
    ids = [c["id"] for c in S.load_cards()]
    assert len(ids) == len(set(ids)) >= 500


def test_catalog_cards_carry_generated_sha_marker():
    """생성기가 사람이 고친 카드를 구별할 수 있도록 모든 카탈로그 카드 끝에 본문 해시 마커가 있다."""
    import hashlib
    pat = re.compile(r"\n<!-- generated-sha: ([0-9a-f]{12}) -->\n?$")
    bad = []
    for f in S.CARDS.glob("*/*.md"):
        t = f.read_text(encoding="utf-8"); m = pat.search(t)
        if not m:
            bad.append((f.name, "no marker")); continue
        if hashlib.sha256(t[:m.start()].rstrip("\n").encode("utf-8")).hexdigest()[:12] != m.group(1):
            bad.append((f.name, "edited (마커 불일치 — 의도한 수정이면 마커 줄을 지워 수동 카드로 표시)"))
    assert not bad, bad[:5]


def test_seed_rotates_fallback_within_shortlist_and_default_is_deterministic():
    base = S.suggest("드라마 만들어줘")
    assert S.suggest("드라마 만들어줘")["fallback"] == base["fallback"]          # 기본은 결정적
    ids = [c["id"] for c in base["cards"]]
    seen = {S.suggest("드라마 만들어줘", seed=i)["fallback"] for i in range(len(ids))}
    assert seen == set(ids)                                                    # seed 0..n-1 이 후보를 모두 돈다
    r = S.suggest("드라마 만들어줘", seed=2)
    assert r["cards"][0]["id"] == r["fallback"] == ids[2]                      # 선택된 카드가 맨 앞
    assert S.suggest("드라마 만들어줘", seed=len(ids))["fallback"] == ids[0]    # 모듈로
    d = S.suggest("복수극 쇼츠 만들어줘", seed=1)
    assert d["mode"] == "device" and d["fallback"] == d["cards"][0]["id"]
    assert {c["content"] for c in d["cards"]} == {"revenge_cider"}             # device 모드는 소재를 바꾸지 않는다


def test_medium_route_suggests_route_matching_cards_not_drama_fallback():
    for q, route in [("2D 애니메이션 단편 만들어줘", "R-ANIM-2D"), ("3D 애니 캐릭터 쇼츠", "R-ANIM-3D"),
                     ("뮤직비디오 만들어줘", "R-MV")]:
        r = S.suggest(q)
        assert r["route"] == route and r["fallback_used"] is False
        assert r["cards"] and all(c["route"] == route and c["match_scope"] == "full" for c in r["cards"])


def test_no_route_matching_card_is_transparent_fallback():
    r = S.suggest("모션코믹으로 웹툰 영상")
    assert r["fallback_used"] is True and r["unmatched_axes"] == ["medium"]
    assert all(c["match_scope"] == "structure_only" for c in r["cards"])


def test_brief_carries_guardrail_footer_and_score_meta():
    c_2d = S.suggest("2D 애니메이션 단편 만들어줘")["cards"][0]
    assert "승인" in c_2d["guardrail_footer"] and "초안 경로" not in c_2d["guardrail_footer"]
    assert c_2d["score_meta"]["verified_at"] == "2026-12" and c_2d["score_meta"]["status"] in ("verified", "unverified")
    footer_draft = S.guardrail_footer({"route": "R-MOTION-COMIC"})
    assert "승인" in footer_draft and "초안 경로" in footer_draft


def test_record_selection_is_non_identifying_with_rank(tmp_path):
    r = S.suggest("드라마 만들어줘")
    rec = S.record_selection(r, r["cards"][1]["id"], "choice", tmp_path / "sel.jsonl")
    assert rec["rank_shown"] == 1 and "request" not in rec
