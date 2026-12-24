"""DES-93 모델 카드: 제원 파싱, 방식 연결, 동기화 게이트, 변경 로그."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import model_cards as mc  # noqa: E402
import model_sync as ms  # noqa: E402


def item(mid="magi_2", lo=4, hi=30, images=10, roles=("start_image", "image_references"), extra=""):
    parts = {"start_image": "start_image — First frame. Cannot be combined with reference media.",
             "end_image": "end_image — Last frame. Requires start_image.",
             "image_references": f"image_references — Up to {images} reference images. (array, max {images})",
             "video_references": "video_references — Up to 5 videos. (array, max 5)"}
    params = [{"name": "duration", "type": "number", "min": lo, "max": hi},
              {"name": "resolution", "type": "string", "options": ["720p", "1080p"]},
              {"name": "generate_audio", "type": "bool"}]
    return {"id": mid, "name": mid.upper(), "provider_name": "P", "output_type": "video", "parameters": params,
            "aspect_ratios": ["16:9"], "medias": [{"name": "medias", "roles": list(roles),
            "description": "Media roles: " + " | ".join(parts[r] for r in roles) + extra}]}


def listing(n=30, **override):
    items = [item(f"m{i:02d}") for i in range(n)]
    return [override.get(x["id"], x) for x in items]


def run(tmp_path, items, ts="2026-12-24T09:00:00+09:00"):
    return ms.apply(items, cards_dir=tmp_path / "cards", changelog=tmp_path / "CHANGELOG.jsonl",
                    state_dir=tmp_path / "state", now=ts)


def log(tmp_path):
    p = tmp_path / "CHANGELOG.jsonl"
    return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []


def test_spec_reads_limits_roles_and_totals():
    spec = mc.parse_spec(item(images=10, roles=("start_image", "end_image", "image_references")))
    assert spec["duration"] == {"min": 4, "max": 30}
    assert spec["roles"]["image_references"]["max"] == 10
    assert spec["roles"]["start_image"]["max"] == 1
    total = mc.parse_spec(item(extra=" (max 9 across image_references + start_image + end_image)"))
    assert total["image_total"] == 9


def test_discrete_durations_and_family_match():
    veo = item("veo3_1", roles=("start_image",))
    veo["parameters"][0] = {"name": "duration", "type": "number", "options": [4, 6, 8]}
    assert mc.parse_spec(veo)["duration"] == {"min": 4, "max": 8, "options": [4, 6, 8]}
    fam = mc.load_families()
    assert mc.family_for("seedance_2_0_mini", fam) == "seedance20"
    assert mc.family_for("seedance_2_6_flash", fam) == "seedance25"
    assert mc.family_for("kling3_0_motion_control", fam) == "edit"
    assert mc.family_for("kling_video_edit", fam) == "edit"
    assert mc.family_for("topaz_video", fam) == "tool"
    assert mc.family_for("brand_new_model", fam) == "generic"


def test_creator_rules_cannot_block(tmp_path):
    bad = tmp_path / "f.yaml"
    bad.write_text("families:\n  x:\n    match: ['.*']\n    rules:\n      - {id: a, level: block, evidence: creator, check: max_chars}\n")
    with pytest.raises(ValueError, match="creator"):
        mc.load_families(bad)


def test_first_sync_writes_one_card_per_model_and_second_is_silent(tmp_path):
    assert run(tmp_path, listing())["exit"] == 0
    assert len(list((tmp_path / "cards").glob("*.json"))) == 30
    before = len(log(tmp_path))
    assert run(tmp_path, listing())["exit"] == 0
    assert len(log(tmp_path)) == before


def test_limit_change_is_applied_and_logged(tmp_path):
    run(tmp_path, listing())
    res = run(tmp_path, listing(m03=item("m03", hi=45)))
    assert res["exit"] == 0
    assert mc.load_card("m03", tmp_path / "cards")["spec"]["duration"]["max"] == 45
    entry = log(tmp_path)[-1]
    assert entry["change"] == "changed" and entry["status"] == "applied" and entry["fields"]["duration.max"] == [30, 45]
    assert set(entry) == {"v", "ts", "run", "model", "change", "status", "fields", "reason"}


def test_removed_model_is_marked_not_deleted(tmp_path):
    run(tmp_path, listing())
    run(tmp_path, listing()[:-1])
    assert mc.load_card("m29", tmp_path / "cards")["status"] == "removed"
    assert log(tmp_path)[-1]["change"] == "removed"


def test_losing_a_required_role_holds_the_card_once(tmp_path):
    run(tmp_path, [item()] + listing())
    broken = [item(roles=("start_image",))] + listing()
    res = run(tmp_path, broken)
    assert res["exit"] == 2
    card = mc.load_card("magi_2", tmp_path / "cards")
    assert "image_references" in card["spec"]["roles"] and card["held"]
    n = len(log(tmp_path))
    assert run(tmp_path, broken)["exit"] == 2
    assert len(log(tmp_path)) == n


def test_unreadable_limit_holds_the_card(tmp_path):
    run(tmp_path, listing())
    gone = item("m01")
    gone["parameters"] = gone["parameters"][1:]
    assert run(tmp_path, listing(m01=gone))["exit"] == 2
    assert mc.load_card("m01", tmp_path / "cards")["spec"]["duration"]["max"] == 30


def test_shrunken_listing_blocks_the_whole_run(tmp_path):
    run(tmp_path, listing())
    res = run(tmp_path, listing()[:20])
    assert res["exit"] == 2 and res["blocked_run"]
    assert mc.load_card("m29", tmp_path / "cards")["status"] == "active"
    assert log(tmp_path)[-1]["change"] == "blocked_run"


def test_alias_and_host_override(tmp_path):
    run(tmp_path, [item("seedance_2_6_flash", images=30), item("happy_wan")] + listing())
    card = mc.resolve("star-video2.6-flash", cards_dir=tmp_path / "cards", host="newtake")
    assert card["id"] == "seedance_2_6_flash" and card["spec"]["roles"]["image_references"]["max"] == 10
    assert mc.resolve("happywan", cards_dir=tmp_path / "cards")["id"] == "happy_wan"
    assert mc.resolve("seedance-2.6-flash", cards_dir=tmp_path / "cards")["id"] == "seedance_2_6_flash"
    with pytest.raises(KeyError):
        mc.resolve("nope", cards_dir=tmp_path / "cards")


def test_committed_cards_cover_every_family_requirement():
    cards = mc.load_cards()
    assert len(cards) >= 70
    families = mc.load_families()
    for card in cards.values():
        assert card["family"] in families
        if card["status"] == "active":
            assert not mc.conflicts(card["spec"], families[card["family"]]), card["id"]
