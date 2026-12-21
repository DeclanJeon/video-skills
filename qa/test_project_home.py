"""DVD-42: 프로젝트 홈(폴더 분류) 계약 — 새 프로젝트가 장르 버킷으로 들어가고,
없는 장르는 새 번호 폴더를 만들어 등록한다."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "video-preproduction-skills" / "scripts")]

from project_home import (  # noqa: E402
    RegistryError, add_bucket, check_project, classify, create_project, load_registry,
)


# ── 라우팅 → 버킷 ────────────────────────────────────────────────────────────

@pytest.mark.parametrize(
    "text, bucket",
    [
        ("10부작 AI 드라마 시리즈 1화 제작해줘", "10_시리즈"),
        ("성인 태권도 도장 30초 광고 만들어줘", "30_광고-MV"),
        ("한서윤 크리스마스 뮤직비디오 만들어줘", "30_광고-MV"),
        ("옛날 옛적 바리공주 8분 롱폼 그림동화로 만들어줘", "25_그림동화"),
        ("코드로 만드는 2D 모션그래픽 롱폼 만들어줘", "40_모션-실험"),
        ("숏폼 쇼츠 하나 제작해줘", "20_단편"),
    ],
)
def test_route_lands_in_expected_bucket(text, bucket, tmp_path):
    out = classify(text=text, root=tmp_path)
    assert out["action"] == "create", out
    assert out["bucket"] == bucket, out
    assert out["target"] == str(tmp_path / bucket)


def test_scope_preprod_goes_to_planning_bucket(tmp_path):
    out = classify(text="숏폼 쇼츠 하나 기획서만 만들어줘", scope="pre", root=tmp_path)
    assert out["bucket"] == "50_기획-조사", out


def test_caption_only_makes_no_project(tmp_path):
    out = classify(text="clip.mp4 완성된 영상에 자막만 입혀줘", root=tmp_path)
    assert out["action"] == "no_project", out
    assert out["bucket"] is None


def test_series_episode_axis_beats_single_piece(tmp_path):
    gpr = {"route": "R-LIVE", "axes": {"episode_structure": {"values": ["serial_episode"], "source": "explicit"},
                                       "format": {"values": ["web_drama"], "source": "explicit"}}}
    out = classify(gpr=gpr, root=tmp_path)
    assert out["bucket"] == "10_시리즈", out


# ── 새 장르 → 새 번호 폴더 ───────────────────────────────────────────────────

def test_unknown_genre_proposes_new_bucket(tmp_path):
    gpr = {"route": "R-LIVE", "request": "ASMR 요리 영상 시리즈", "axes": {
        "format": {"values": ["asmr_visual"], "source": "explicit"},
        "subgenre": {"values": ["asmr"], "source": "explicit"}}}
    out = classify(gpr=gpr, root=tmp_path)
    assert out["action"] == "new_bucket", out
    assert 20 <= out["proposal"]["number"] <= 69, out
    assert out["proposal"]["id"].endswith("asmr_visual") or "asmr" in out["proposal"]["id"], out

    new = add_bucket(out["proposal"], root=tmp_path)
    assert new["id"] == out["proposal"]["id"]

    again = classify(gpr=gpr, root=tmp_path)
    assert again["action"] == "create" and again["bucket"] == new["id"], again


def test_new_bucket_number_is_next_free_and_unique(tmp_path):
    registry = load_registry()
    used = {b["number"] for b in registry["buckets"]}
    add_bucket({"number": 26, "id": "26_테스트", "label": "테스트"}, root=tmp_path, registry=registry)
    proposal = classify(gpr={"route": "R-LIVE", "axes": {"format": {"values": ["brand_new_format"]}}},
                        root=tmp_path, registry=registry)["proposal"]
    assert proposal["number"] not in used and proposal["number"] != 26, proposal


def test_registry_integrity():
    registry = load_registry()
    numbers = [b["number"] for b in registry["buckets"]]
    assert len(numbers) == len(set(numbers)), "버킷 번호 중복"
    ids = [b["id"] for b in registry["buckets"]]
    assert len(ids) == len(set(ids)), "버킷 id 중복"
    for b in registry["buckets"]:
        assert b["label"] and b["kind"] in {"inbox", "production", "planning", "material", "archive"}, b
        assert b["id"].startswith(f"{b['number']:02d}_"), b
    for rule in registry["rules"]:
        assert rule["bucket"] in ids or rule.get("create_on_demand"), rule
        assert rule["priority"] > 0, rule
    assert registry["root_default"]


def test_rule_priority_is_deterministic(tmp_path):
    """광고이면서 그림동화면 — 우선순위가 높은 규칙(광고)이 이긴다."""
    gpr = {"route": "R-LIVE", "axes": {"format": {"values": ["cf"], "source": "explicit"},
                                       "subgenre": {"values": ["fairy_tale"], "source": "explicit"}}}
    out = classify(gpr=gpr, root=tmp_path)
    assert out["bucket"] == "30_광고-MV", out


def test_genre_override_registers_and_routes(tmp_path):
    """S0가 이름을 못 붙인 장르를 감독이 --genre로 지정하면 새 버킷이 되고, 등록 뒤엔 그 버킷으로 간다."""
    first = classify(text="ASMR 빗소리 요리 30분", genre="asmr_visual", root=tmp_path)
    assert first["action"] == "new_bucket", first
    add_bucket({"number": first["proposal"]["number"], "id": first["proposal"]["id"],
                "label": "ASMR 비주얼"}, root=tmp_path)   # match 없는 CLI 경로
    again = classify(text="ASMR 빗소리 요리 30분", genre="asmr_visual", root=tmp_path)
    assert again["action"] == "create" and again["bucket"] == first["proposal"]["id"], again
    p = create_project("asmr-rain", text="ASMR 빗소리 요리 30분", genre="asmr_visual", root=tmp_path)
    assert p.parent.name == first["proposal"]["id"]
    assert check_project(p, root=tmp_path)["action"] == "ok"


# ── 프로젝트 생성·검사 ───────────────────────────────────────────────────────

def test_create_project_is_idempotent_and_bounded(tmp_path):
    p1 = create_project("2026-12-07-test-shorts", text="숏폼 쇼츠 하나 제작해줘", root=tmp_path)
    assert p1 == tmp_path / "20_단편" / "2026-12-07-test-shorts" and p1.is_dir()
    p2 = create_project("2026-12-07-test-shorts", text="숏폼 쇼츠 하나 제작해줘", root=tmp_path)
    assert p1 == p2
    with pytest.raises(RegistryError):
        create_project("../escape", text="숏폼 쇼츠 하나 제작해줘", root=tmp_path)
    with pytest.raises(RegistryError):
        create_project("", text="숏폼 쇼츠 하나 제작해줘", root=tmp_path)


def test_create_writes_project_home_record(tmp_path):
    p = create_project("demo", text="숏폼 쇼츠 하나 제작해줘", root=tmp_path)
    record = json.loads((p / "project_home.json").read_text(encoding="utf-8"))
    assert record["bucket"] == "20_단편" and record["rule"], record


def test_check_uses_project_home_record_when_request_missing(tmp_path):
    p = create_project("demo2", text="숏폼 쇼츠 하나 제작해줘", root=tmp_path)
    assert check_project(p, root=tmp_path)["action"] == "ok"
    moved = tmp_path / "80_소재" / "demo2"
    moved.parent.mkdir(parents=True, exist_ok=True)
    p.rename(moved)
    out = check_project(moved, root=tmp_path)
    assert out["action"] == "misplaced" and out["expected_bucket"] == "20_단편", out


def test_check_without_record_asks_for_request(tmp_path):
    (tmp_path / "20_단편" / "legacy").mkdir(parents=True)
    out = check_project(tmp_path / "20_단편" / "legacy", root=tmp_path)
    assert out["action"] == "unknown" and "project_home.json" in out["reason"], out


def test_check_project_reports_misplaced(tmp_path):
    (tmp_path / "20_단편" / "wrong").mkdir(parents=True)
    (tmp_path / "80_소재" / "right").mkdir(parents=True)
    assert check_project(tmp_path / "20_단편" / "wrong", text="숏폼 쇼츠 하나 제작해줘",
                         root=tmp_path)["action"] == "ok"
    bad = check_project(tmp_path / "80_소재" / "right", text="숏폼 쇼츠 하나 제작해줘", root=tmp_path)
    assert bad["action"] == "misplaced" and bad["expected_bucket"] == "20_단편", bad


# ── 시리즈/시즌/회차 자동 중첩 ───────────────────────────────────────────────

def test_series_auto_nesting_season_and_episode(tmp_path):
    req = "12부작 AI 드라마 시리즈 1화 제작해줘"
    p_bible = create_project("myeonggyeong-12seal-s1", text=req, root=tmp_path)
    assert p_bible == tmp_path / "10_시리즈" / "myeonggyeong-12seal" / "s1" / "00_season_bible"
    p_ep03 = create_project("myeonggyeong-12seal-s1-ep03", text=req, root=tmp_path)
    assert p_ep03 == tmp_path / "10_시리즈" / "myeonggyeong-12seal" / "s1" / "ep03"
    p_ep02 = create_project("signal-0017-ep2", text=req, root=tmp_path)
    assert p_ep02 == tmp_path / "10_시리즈" / "signal-0017" / "ep02"
    rec = json.loads((p_ep03 / "project_home.json").read_text(encoding="utf-8"))
    assert rec["series_id"] == "myeonggyeong-12seal" and rec["season"] == "s1" and rec["unit"] == "ep03"
    assert rec["rel_path"] == "myeonggyeong-12seal/s1/ep03"
    assert check_project(p_ep03, root=tmp_path)["action"] == "ok"


def test_series_explicit_flags_and_subpath_and_flat_opt_out(tmp_path):
    req = "12부작 AI 드라마 시리즈 제작해줘"
    p_flags = create_project(
        "ep04", text=req, root=tmp_path,
        series="myeonggyeong-12seal", season="1", episode="4",
    )
    assert p_flags == tmp_path / "10_시리즈" / "myeonggyeong-12seal" / "s1" / "ep04"
    p_rel = create_project("myeonggyeong-12seal/s1/ep05", text=req, root=tmp_path)
    assert p_rel == tmp_path / "10_시리즈" / "myeonggyeong-12seal" / "s1" / "ep05"
    p_flat = create_project("myeonggyeong-12seal-s1-ep06", text=req, root=tmp_path, flat=True)
    assert p_flat == tmp_path / "10_시리즈" / "myeonggyeong-12seal-s1-ep06"


def test_series_nesting_rejects_traversal_and_non_series_slashes(tmp_path):
    series_req = "12부작 AI 드라마 시리즈 제작해줘"
    for bad_id in ("../escape", "a/../b", "/abs", "a\\b", "a//b", "a/b/c/d", ".hidden"):
        with pytest.raises(RegistryError):
            create_project(bad_id, text=series_req, root=tmp_path)
    with pytest.raises(RegistryError):
        create_project("single/nested", text="숏폼 쇼츠 하나 제작해줘", root=tmp_path)
