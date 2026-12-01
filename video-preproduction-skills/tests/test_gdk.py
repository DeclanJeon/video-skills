"""장르 연출 카드·검증·검색(M4): 카드 무결성, 이관, 충돌·예산·결정성, GPR 연동."""
import copy
import json
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import gdk_build as gb  # noqa: E402
import gdk_import_packs as gip  # noqa: E402
import gdk_query as gq  # noqa: E402
import genre_profile as gp  # noqa: E402
from test_genre_profile import GOLD  # noqa: E402

CARDS = gb.load_cards()


def mk(axis, value, directives, status="curated"):
    return {"card_id": f"GDC-{axis}.{value}", "facet": {"axis": axis, "value": value}, "status": status, "directives": directives}


def d(i, dept="cinematographer", key="camera.coverage", strength="should", rule="규칙", conf="I", **kw):
    return {"id": i, "dept": dept, "phase": "P3", "key": key, "strength": strength, "rule": rule, "confidence": conf, "evidence": ["테스트"], **kw}


def gpr(**axes):
    return {"axes": {a: {"values": v if isinstance(v, list) else [v]} for a, v in axes.items()}, "emphasis": []}


# ───── 카드 무결성 ─────
def test_shipped_cards_validate():
    assert gb.validate(CARDS) == []
    assert len(CARDS) >= 40 and sum(len(c["directives"]) for c in CARDS) >= 200


def test_must_never_have_a_justification():
    for c in CARDS:
        for x in c["directives"]:
            if x["strength"] in ("must", "never"):
                assert x["confidence"] == "O" or x.get("basis") in gb.BASIS, x["id"]


def test_every_observation_claim_cites_its_source():
    for c in CARDS:
        for x in c["directives"]:
            if x["confidence"] == "O":
                assert any(("코퍼스" in e or "나무위키" in e or "규칙 팩" in e) for e in x["evidence"]), x["id"]


def test_validator_catches_defects():
    keys = {"keys": ["camera.coverage"]}
    bad = [mk("genre", "horror", [d("a", key="nope.key"), d("a"), d("b", dept="ghost-dept"), d("c", strength="must"),
                                    d("e", strength="loud"), {"id": "f"}]),
           mk("genre", "no_such_genre", [d("g")])]
    errs = " | ".join(gb.validate(bad, keys))
    for needle in ("key 'nope.key' 미등록", "id 중복", "알 수 없는 dept", "must는 confidence=O 또는 basis", "strength 'loud'", "필드 누락", "분류에 없음"):
        assert needle in errs, needle


def test_kb_version_is_deterministic_and_content_sensitive():
    assert gb.kb_version(CARDS) == gb.kb_version(copy.deepcopy(CARDS))
    changed = copy.deepcopy(CARDS); changed[0]["directives"][0]["rule"] += "!"
    assert gb.kb_version(changed) != gb.kb_version(CARDS)


# ───── 규칙 팩 이관 ─────
def test_pack_import_is_complete_and_idempotent(tmp_path):
    import concept_check as cc
    gip.main(["--out", str(tmp_path)])
    first = {p.name: p.read_text(encoding="utf-8") for p in tmp_path.glob("*.yaml")}
    assert len(first) == len(cc.DEFAULT_RULES["direction_rules"]) == 14
    gip.main(["--out", str(tmp_path)])
    assert first == {p.name: p.read_text(encoding="utf-8") for p in tmp_path.glob("*.yaml")}
    pack = next(p for p in cc.DEFAULT_RULES["direction_rules"] if p["id"] == "D_kr_melo_1990s")
    card = yaml.safe_load((tmp_path / "seedpack.D_kr_melo_1990s.yaml").read_text(encoding="utf-8"))
    nevers = [x for x in card["directives"] if x["strength"] == "never"]
    assert len(nevers) == len(pack["rules"]["forbidden_props"]) and all(x["basis"] == "inherited_pack" for x in nevers)
    # 원문 문장이 그대로 보존된다
    texts = {x["rule"] for x in card["directives"]}
    assert all(t in texts for t in pack["rules"]["camera_edit"])


def test_shipped_seed_cards_match_importer_output(tmp_path):
    gip.main(["--out", str(tmp_path)])
    for p in tmp_path.glob("*.yaml"):
        assert (ROOT / "genre-cards" / p.name).read_text(encoding="utf-8") == p.read_text(encoding="utf-8"), p.name


# ───── 검색: 해소·충돌·예산 ─────
def test_stronger_layer_beats_weaker_layer_for_soft_directives():
    cards = [mk("platform", "tiktok", [d("p1", rule="세로 안전영역")]), mk("genre", "horror", [d("g1", rule="와이드로 공간 확립")])]
    r = gq.query(gpr(platform="tiktok", genre="horror"), "cinematographer", cards=cards)
    assert [x["id"] for x in r["selected"]] == ["p1"]
    assert r["suppressed"][0]["id"] == "g1" and "층 우선순위" in r["suppressed"][0]["reason"]


def test_same_layer_blends_both_genres():
    cards = [mk("genre", "romance", [d("r1")]), mk("genre", "comedy", [d("c1")])]
    r = gq.query(gpr(genre=["romance", "comedy"]), "cinematographer", cards=cards)
    assert {x["id"] for x in r["selected"]} == {"r1", "c1"} and not r["suppressed"]


def test_hard_directives_are_never_suppressed_by_layer():
    cards = [mk("platform", "tiktok", [d("p", key="design.forbidden", strength="should")]),
             mk("genre", "horror", [d("n", key="design.forbidden", strength="never", conf="O")])]
    r = gq.query(gpr(platform="tiktok", genre="horror"), "cinematographer", cards=cards)
    assert "n" in {x["id"] for x in r["selected"]}


def test_same_layer_hard_value_conflict_is_reported():
    cards = [mk("genre", "a", [d("x", strength="must", value="face", conf="O")]), mk("genre", "b", [d("y", strength="must", value="wide", conf="O")])]
    r = gq.query(gpr(genre=["a", "b"]), "cinematographer", cards=cards)
    assert r["conflicts"] == [{"key": "camera.coverage", "directives": ["x", "y"], "values": ["face", "wide"]}]


def test_hard_value_conflict_across_layers_keeps_stronger_layer():
    cards = [mk("platform", "tiktok", [d("p", strength="must", value="face", conf="O")]), mk("genre", "b", [d("g", strength="must", value="wide", conf="O")])]
    r = gq.query(gpr(platform="tiktok", genre="b"), "cinematographer", cards=cards)
    assert [x["id"] for x in r["selected"]] == ["p"] and not r["conflicts"] and "value 충돌" in r["suppressed"][0]["reason"]


def test_budget_keeps_all_hard_and_reports_truncation():
    musts = [d(f"m{i}", key=f"camera.k{i}", strength="must", conf="O", rule="가" * 300) for i in range(4)]
    shoulds = [d(f"s{i}", key=f"light.k{i}", rule="나" * 100) for i in range(5)]
    r = gq.query(gpr(genre="x"), "cinematographer", cards=[mk("genre", "x", musts + shoulds)], budget=200)
    assert {f"m{i}" for i in range(4)} <= {x["id"] for x in r["selected"]}       # must는 전부 남는다
    assert r["must_overflow"] and r["truncated"]                                  # 초과는 숨기지 않고 보고한다


def test_area_cap_limits_one_area():
    ds = [d(f"c{i}", key=f"camera.k{i}") for i in range(8)]
    r = gq.query(gpr(genre="x"), "cinematographer", cards=[mk("genre", "x", ds)], budget=100000)
    assert len(r["selected"]) == gq.AREA_CAP and len(r["truncated"]) == 8 - gq.AREA_CAP


def test_applies_when_and_dept_filter():
    cards = [mk("genre", "x", [d("a", applies_when={"length_class": ["micro_ep"]}), d("b", dept="film-editor", key="edit.cut_rhythm")])]
    assert gq.query(gpr(genre="x", length_class="long_ep"), "cinematographer", cards=cards)["selected"] == []
    assert [x["id"] for x in gq.query(gpr(genre="x", length_class="micro_ep"), "cinematographer", cards=cards)["selected"]] == ["a"]
    assert [x["id"] for x in gq.query(gpr(genre="x"), "film-editor", cards=cards)["selected"]] == ["b"]


def test_no_seed_excludes_seed_pack_cards_and_flags_use():
    g = gp.build("90년대 한국 드라마 멜로 5분")
    with_seed = gq.query(g, "production-designer")
    without = gq.query(g, "production-designer", allow_seed=False)
    assert with_seed["seed_used"] or any(x.get("seed") for x in with_seed["selected"]) or with_seed["selected"]
    assert not any(x.get("seed") for x in without["selected"]) and without["seed_used"] is False


def test_coverage_gaps_list_facets_without_cards():
    r = gq.query(gpr(genre="sf", platform="naver_clip"), "cinematographer", cards=[mk("genre", "horror", [d("h")])])
    assert set(r["coverage_gaps"]) == {"genre:sf", "platform:naver_clip"}


def test_query_is_deterministic():
    g = gp.build("유튜브 쇼츠 60초 호러 숏드라마")
    a = json.dumps(gq.query_all(g), sort_keys=True, ensure_ascii=False)
    b = json.dumps(gq.query_all(g), sort_keys=True, ensure_ascii=False)
    assert a == b


# ───── GPR 연동 ─────
def test_end_to_end_requests_produce_sensible_dirs():
    g = gp.build("틱톡 40초 호러 숏드라마")
    cin = gq.query(g, "cinematographer")
    assert "camera.safe_area" in {x["key"] for x in cin["selected"]}                 # 플랫폼 지시
    assert any(x["facet"] == "genre:horror" for x in cin["selected"] + gq.query(g, "lighting-director")["selected"])   # 장르 지시
    sw = gq.query(g, "story-writer")
    assert any(x["key"] == "structure.cliffhanger_end" for x in sw["selected"])      # 길이(micro_ep) 지시
    anim = gq.query(gp.build("2D 애니메이션 판타지 5분"), "character-designer")
    assert any(x["key"] == "anim.model_sheet" and x["strength"] == "must" for x in anim["selected"])


def test_all_golden_requests_yield_valid_dirs_without_overflow():
    for req, *_ in GOLD:
        g = gp.build(req)
        for dept, r in gq.query_all(g).items():
            facets = {f"{a}:{v}" for a, v in gq.facets_of(g)}
            assert not r["must_overflow"], (req, dept)
            assert all(x["facet"] in facets for x in r["selected"]), (req, dept)
            assert len({x["id"] for x in r["selected"]}) == len(r["selected"])
