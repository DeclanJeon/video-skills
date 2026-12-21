"""장르 지시 파이프라인(W1~W5): build·lint·검수·계약 상태 파생."""
import json
import shutil
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import gdk_build as gb  # noqa: E402
import gdk_query as gq  # noqa: E402
import gdk_review as gr  # noqa: E402
import genre_dir as gd  # noqa: E402
import genre_profile as gp  # noqa: E402

REQ = "90년대 한국 드라마 스타일 멜로 5분"


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("brief")
    idx = gd.build(gp.build(REQ), out)
    return out, idx


def dlv(idx, dept, followed=None, deviated=None, pin="auto"):
    info = idx["depts"][dept]
    return {"genre_pin": info["pin"] if pin == "auto" else pin,
            "genre_conformance": {"followed": info["hard_ids"] if followed is None else followed, "deviated": deviated or []}}


# ───── W1 build ─────
def test_build_writes_files_pins_and_call_fields(built):
    out, idx = built
    assert idx["ready"] and not idx["blockers"] and idx["route"] == "R-LIVE"
    assert (out / "GPR.json").exists() and (out / "index.json").exists()
    for dept, v in idx["depts"].items():
        assert (out / v["file"]).exists() and v["pin"].startswith(f"DIR-{dept}@gdk-")
        cf = idx["call_fields"][dept]
        assert cf["genre_profile"] == idx["gpr_pin"] and cf["craft_refs"] == [v["pin"]]
    assert "production-designer" in idx["depts"]          # style_era→era 연결로 이관 팩이 적용된다
    terms = {t for ts in idx["depts"]["production-designer"]["hard_terms"].values() for t in ts}
    assert {"스마트폰", "무선 이어폰"} <= terms


def test_build_is_byte_deterministic(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    gd.build(gp.build(REQ), a); gd.build(gp.build(REQ), b)
    for f in ["GPR.json", "index.json", "DIR/production-designer.json"]:
        assert (a / f).read_bytes() == (b / f).read_bytes()


def test_build_not_ready_when_question_pending(tmp_path):
    idx = gd.build(gp.build("웹툰 느낌 로판 영상"), tmp_path)
    assert not idx["ready"] and idx["blockers"][0] == {"type": "question", "axis": "medium_family"}


def test_build_not_ready_on_hard_conflict(tmp_path, monkeypatch):
    cards = [{"card_id": "GDC-genre.horror", "facet": {"axis": "genre", "value": "horror"}, "status": "curated", "directives": [
                {"id": "h", "dept": "cinematographer", "phase": "P3", "key": "camera.coverage", "strength": "must", "rule": "a", "confidence": "O", "evidence": ["t"], "value": "wide"}]},
             {"card_id": "GDC-genre.romance", "facet": {"axis": "genre", "value": "romance"}, "status": "curated", "directives": [
                {"id": "r", "dept": "cinematographer", "phase": "P3", "key": "camera.coverage", "strength": "must", "rule": "b", "confidence": "O", "evidence": ["t"], "value": "close"}]}]
    monkeypatch.setattr(gd.gb, "load_cards", lambda *a, **k: cards)
    idx = gd.build(gp.build("호러 로맨스 3분"), tmp_path)
    assert not idx["ready"] and idx["blockers"] == [{"type": "conflict", "n": 1}]


# ───── W2·W3 lint ─────
def test_lint_passes_when_followed_and_pin_matches(built):
    out, idx = built
    r = gd.lint(idx, out, "production-designer", dlv(idx, "production-designer"), [("CNT", "아침 식사 장면, 카세트 워크맨, 브라운관 TV")])
    assert r["ok"] and not r["errors"]


def test_lint_flags_each_defect(built):
    out, idx = built
    d = "production-designer"; ids = idx["depts"][d]["hard_ids"]
    codes = lambda r: {e["code"] for e in r["errors"]}
    assert "stale_pin" in codes(gd.lint(idx, out, d, dlv(idx, d, pin="DIR-production-designer@gdk-0000000")))
    assert "missing_conformance" in codes(gd.lint(idx, out, d, dlv(idx, d, followed=ids[1:])))
    assert "unknown_id" in codes(gd.lint(idx, out, d, dlv(idx, d, followed=ids + ["GDC-x.D99"])))
    assert "no_reason" in codes(gd.lint(idx, out, d, dlv(idx, d, followed=ids[1:], deviated=[{"id": ids[0], "reason": " "}])))
    r = gd.lint(idx, out, d, dlv(idx, d), [("SCR", "주인공이 스마트폰으로 문자를 보낸다")])
    assert "forbidden_term" in codes(r) and not r["ok"]


def test_forbidden_term_match_ignores_spacing_and_case(built):
    out, idx = built
    d = "production-designer"
    r = gd.lint(idx, out, d, dlv(idx, d), [("t", "무선이어폰을 낀 채")])
    assert any(e["code"] == "forbidden_term" and "무선 이어폰" in e["msg"] for e in r["errors"])


def test_deviation_with_reason_downgrades_forbidden_term_to_warning(built):
    out, idx = built
    d = "production-designer"; info = idx["depts"][d]
    sp = next(i for i, ts in info["hard_terms"].items() if "스마트폰" in ts)
    others = [i for i in info["hard_ids"] if i != sp]
    r = gd.lint(idx, out, d, dlv(idx, d, followed=others, deviated=[{"id": sp, "reason": "현대 회상 장면이라 의도적으로 사용"}]),
                [("SCR", "스마트폰 화면")])
    assert r["ok"] and {w["code"] for w in r["warnings"]} >= {"never_deviated", "forbidden_term"}


def test_lint_without_dir_for_dept_is_noop(built):
    out, idx = built
    assert gd.lint(idx, out, "vfx-supervisor", {}, [])["ok"]


def test_cli_exit_codes_and_end_to_end(tmp_path):
    out = tmp_path / "brief"
    assert gd.main(["build", "--request", REQ, "--out", str(out)]) == 0
    idx = json.loads((out / "index.json").read_text(encoding="utf-8"))
    good = tmp_path / "good.yaml"; good.write_text(yaml.safe_dump(dlv(idx, "production-designer"), allow_unicode=True), encoding="utf-8")
    bad = tmp_path / "bad.yaml"; bad.write_text(yaml.safe_dump(dlv(idx, "production-designer", followed=[]), allow_unicode=True), encoding="utf-8")
    scr = tmp_path / "scr.txt"; scr.write_text("조용한 거실", encoding="utf-8")
    assert gd.main(["lint", "--index", str(out / "index.json"), "--dept", "production-designer", "--dlv", str(good), "--text", str(scr)]) == 0
    assert gd.main(["lint", "--index", str(out / "index.json"), "--dept", "production-designer", "--dlv", str(bad)]) == 1
    assert gd.main(["build", "--request", "웹툰 느낌 로판 영상", "--out", str(tmp_path / "q")]) == 2        # 질문 대기


# ───── 연대 스타일 → 시대감 카드 ─────
def test_style_era_pulls_era_cards():
    fs = gq.facets_of(gp.build("90년대 한국 드라마 스타일 멜로 5분"))
    assert ("style_era", "y1990s_kdrama_look") in fs and ("era", "y1990s") in fs
    assert ("era", "y2k") in gq.facets_of(gp.build("00년대 일드 느낌 청춘 로맨스"))


# ───── W4 계약 상태 ─────
def test_medium_gap_derives_from_contract_status(monkeypatch):
    assert gp.build("2D 애니메이션 판타지 5분")["contract"]["doc"].endswith("26-anim-2d-contract.md")
    assert gp.build("만화 1분")["medium_gap"]
    assert not gp.build("2D 애니메이션 판타지 5분")["medium_gap"]   # DES-82: R-ANIM-2D promoted to implemented
    assert not gp.build("3D 애니메이션 3분")["medium_gap"]          # DES-81: R-ANIM-3D promoted to implemented
    assert not gp.build("틱톡 15초 로맨스")["medium_gap"]
    monkeypatch.setitem(gp.ROUTE_CONTRACT, "R-MOTION-COMIC", ("docs/design/25-motion-comic-contract.md", "implemented"))
    assert not gp.build("만화 1분")["medium_gap"]


def test_contract_documents_exist_for_every_gap_route():
    for route, (doc, _) in gp.ROUTE_CONTRACT.items():
        assert (ROOT / doc).exists(), (route, doc)


# ───── W5 검수 ─────
@pytest.fixture
def cards_copy(tmp_path):
    dst = tmp_path / "cards"; shutil.copytree(ROOT / "genre-cards", dst); return dst


def test_export_lists_every_directive(cards_copy):
    md = gr.export_md(gb.load_cards(cards_copy))
    ids = [d["id"] for c in gb.load_cards(cards_copy) for d in c["directives"]]
    assert all(f"`{i}`" in md for i in ids)
    hard = gr.export_md(gb.load_cards(cards_copy), only_hard=True)
    assert "should" not in hard.split("| id |")[1]


def test_apply_approve_promotes_must_and_card_status(cards_copy):
    # 관행 기반(I) 지시를 must로 올리려면 검수가 필요하다 → 검수 전에는 검증 실패, 후에는 통과
    p = cards_copy / "platform.tiktok.yaml"; c = yaml.safe_load(p.read_text(encoding="utf-8"))
    hook = next(d for d in c["directives"] if d["key"] == "hook.first_second"); hook["strength"] = "must"
    p.write_text(yaml.safe_dump(c, allow_unicode=True, sort_keys=False), encoding="utf-8")
    keys = yaml.safe_load((cards_copy / "keys.yaml").read_text(encoding="utf-8"))
    assert any("reviewed_by" in e for e in gb.validate(gb.load_cards(cards_copy), keys))
    all_ids = {d["id"]: {"decision": "approve"} for d in c["directives"]}
    res = gr.apply({"reviewer": "홍길동", "decisions": all_ids}, cards_copy, date="2026-12-02")
    assert res["validation_errors"] == [] and res["applied"]["approve"] == len(c["directives"])
    after = yaml.safe_load(p.read_text(encoding="utf-8"))
    assert after["status"] == "reviewed" and all(d["reviewed_by"] == "홍길동" for d in after["directives"])


def test_apply_reject_revise_and_validation(cards_copy):
    c = yaml.safe_load((cards_copy / "genre.horror.yaml").read_text(encoding="utf-8"))
    a, b = c["directives"][0]["id"], c["directives"][1]["id"]
    res = gr.apply({"reviewer": "검수자", "decisions": {a: {"decision": "reject"}, b: {"decision": "revise", "note": "수치 근거 필요"}}}, cards_copy)
    after = yaml.safe_load((cards_copy / "genre.horror.yaml").read_text(encoding="utf-8"))
    assert a not in {d["id"] for d in after["directives"]}
    assert next(d for d in after["directives"] if d["id"] == b)["review_note"] == "수치 근거 필요"
    assert after["status"] == "seed" and res["applied"] == {"approve": 0, "revise": 1, "reject": 1}


def test_apply_rejects_bad_input(cards_copy):
    with pytest.raises(ValueError, match="reviewer"):
        gr.apply({"decisions": {}}, cards_copy)
    with pytest.raises(ValueError, match="decision은"):
        gr.apply({"reviewer": "x", "decisions": {"GDC-genre.horror.D01": {"decision": "maybe"}}}, cards_copy)
    with pytest.raises(ValueError, match="카드에 없는 지시"):
        gr.apply({"reviewer": "x", "decisions": {"GDC-nope.D01": {"decision": "approve"}}}, cards_copy)


# ───── QA 보강: 깨진 납품·입력 파일에도 게이트가 죽지 않는다 ─────
@pytest.mark.parametrize("bad", [None, [], "ok", {"genre_pin": "x", "genre_conformance": "ok"},
                                 {"genre_conformance": {"followed": [1, None], "deviated": []}},
                                 {"genre_conformance": {"followed": "abc", "deviated": []}},
                                 {"genre_conformance": {"followed": [], "deviated": ["x"]}},
                                 {"genre_conformance": {"followed": [], "deviated": [{"id": "x", "reason": 5}]}}])
def test_lint_never_crashes_on_malformed_dlv(built, bad):
    out, idx = built
    r = gd.lint(idx, out, "production-designer", bad, [])
    assert r["ok"] is False and r["errors"]


def test_cli_input_problems_exit_2_not_traceback(built, tmp_path, capsys):
    out, _ = built
    broken = tmp_path / "b.yaml"; broken.write_text("a: b\n  c: [", encoding="utf-8")
    assert gd.main(["lint", "--index", str(out / "index.json"), "--dept", "production-designer", "--dlv", str(broken)]) == 2
    assert gd.main(["lint", "--index", str(tmp_path / "none.json"), "--dept", "x", "--dlv", str(broken)]) == 2
    assert "입력 오류" in capsys.readouterr().err


def test_lint_warns_when_cards_changed_since_build(built, monkeypatch):
    out, idx = built
    monkeypatch.setitem(idx, "kb_version", "gdk-0000000")
    r = gd.lint(idx, out, "production-designer", dlv(idx, "production-designer"), [])
    assert any(w["code"] == "kb_changed" for w in r["warnings"]) and r["ok"]


def test_hard_directives_survive_tiny_budget():
    g = gp.build("로맨스 판타지 쇼츠 1분 틱톡"); cards = gb.load_cards()
    hard = lambda b: {x["id"] for r in gq.query_all(g, cards=cards, budget=b).values() for x in r["selected"] if x["strength"] in ("must", "never")}
    assert hard(10**6) == hard(30) and hard(30)


def test_artifact_index_and_pipeline_register_genre_pins():
    assert "`GPR`" in (ROOT / "docs/design/03-artifact-index.md").read_text(encoding="utf-8")
    assert "genre_dir.py build" in (ROOT / "production-director/SKILL.md").read_text(encoding="utf-8")
    assert "장르 핀" in (ROOT / "docs/design/01-pipeline-and-gates.md").read_text(encoding="utf-8")


# ───── 커버리지·판정 보강 ─────
def test_multiple_platforms_are_kept_and_announced():
    g = gp.build("로맨스 판타지 쇼츠 1분 틱톡")
    assert g["axes"]["platform"]["values"] == ["youtube_shorts", "tiktok"]
    assert any(a.startswith("platform:") and "동시 언급" in a for a in g["assumptions"])
    facets = gq.facets_of(g)
    assert ("platform", "tiktok") in facets and ("platform", "youtube_shorts") in facets
    assert gp.build("틱톡 15초 로맨스")["axes"]["platform"]["values"] == ["tiktok"]


def test_mukbang_is_not_misread_as_drama():
    assert gp.build("먹방 쇼츠 40초")["axes"]["format"]["values"] == ["vlog"]


@pytest.mark.parametrize("req", ["범죄 수사 드라마 5분", "가족 감동 휴먼 드라마 8분", "교육 설명 영상 5분", "제품 광고 15초",
                                 "일상 브이로그 2분", "다큐 10분", "뮤직비디오 3분", "무협 액션 3분", "호러 단편 3분"])
def test_every_live_action_request_reaches_prompt_engineer_and_core_depts(req, tmp_path):
    idx = gd.build(gp.build(req), tmp_path)
    assert "video-prompt-engineer" in idx["depts"] and "story-writer" in idx["depts"]
    assert idx["ready"] and not idx["conflicts"]


# ───── 카드 핀(DES-18 §8-2a, T18-11) ─────
CARD_REQ = "괴담 1인칭 시점 쇼츠"
CARD_ID = "drama.drama-urban_legend.pov_first_person"


def test_card_pin_written_and_propagated(tmp_path):
    idx = gd.build(gp.build(CARD_REQ), tmp_path, card_id=CARD_ID)
    card = idx["card"]
    assert card["id"] == CARD_ID and card["pin"].startswith(f"CARD-{CARD_ID}@") and len(card["pin"].split("@")[1]) == 7
    assert card["note"] and (tmp_path / "CARD.json").exists()
    body = json.loads((tmp_path / "CARD.json").read_text(encoding="utf-8"))
    assert body["id"] == CARD_ID and body["structure"] == "pov_first_person" and body["content"] == "urban_legend"
    assert idx["call_fields"] and all(cf["card_ref"] == card["pin"] for cf in idx["call_fields"].values())


def test_card_pin_is_byte_deterministic(tmp_path):
    gd.build(gp.build(CARD_REQ), tmp_path / "a", card_id=CARD_ID); gd.build(gp.build(CARD_REQ), tmp_path / "b", card_id=CARD_ID)
    for f in ("index.json", "CARD.json"):
        assert (tmp_path / "a" / f).read_bytes() == (tmp_path / "b" / f).read_bytes()


def test_without_card_no_card_keys(built):
    out, idx = built
    assert "card" not in idx and not (out / "CARD.json").exists()
    assert all("card_ref" not in cf for cf in idx["call_fields"].values())


def test_unknown_card_id_fails(tmp_path, capsys):
    with pytest.raises(ValueError):
        gd.build(gp.build(CARD_REQ), tmp_path / "x", card_id="nope.nope-nope.nope")
    assert gd.main(["build", "--request", CARD_REQ, "--card", "nope.nope-nope.nope", "--out", str(tmp_path / "y")]) == 2
    assert gd.main(["build", "--request", CARD_REQ, "--card", CARD_ID, "--out", str(tmp_path / "z")]) == 0
