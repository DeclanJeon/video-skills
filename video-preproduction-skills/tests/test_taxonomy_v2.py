"""분류 v2(기존 + 확장 계층): 병합 무결성, 기존 동작 보존, 새 호환성 규칙 (M1)."""
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import concept_check as cc  # noqa: E402
import taxonomy_v2 as tv  # noqa: E402
from test_concept_yaml_sync import SELECTIONS  # noqa: E402

TAX, RULES = tv.load()
AXES = cc.index(TAX)

BASE = {"format": "short_drama", "genre": ["romance"], "narrative": "twist", "emotion_arc": ["tension"],
        "production_method": "live_action_ai", "duration": "s60", "aspect": "r9_16"}


def ids(axis):
    return [i["id"] for g in next(a for a in TAX["axes"] if a["id"] == axis)["groups"] for i in g["items"]]


def rule_ids(rep):
    return {i["rule"] for i in rep["compatibility"]}


def test_merge_is_superset_and_ids_unique_per_axis():
    legacy = {a["id"]: {i["id"] for g in a["groups"] for i in g["items"]} for a in cc.DEFAULT_TAXONOMY["axes"]}
    for axis, old in legacy.items():
        assert old <= set(ids(axis)), axis                      # 기존 값은 전부 보존
    for a in TAX["axes"]:
        dup = [k for k, v in Counter(ids(a["id"])).items() if v > 1]
        assert not dup, (a["id"], dup)
    assert {"medium_family", "platform", "length_class", "style_era", "target_orientation", "anim_style"} <= set(AXES)
    assert len(TAX["axes"]) == 29 and set(TAX["selection_order"]) == {a["id"] for a in TAX["axes"]}


def test_ext_rules_reference_known_axes_and_items():
    for r in RULES["compatibility"]:
        for key, expected in r["when"].items():
            axis = key.split(".")[0]
            assert axis in AXES, (r["id"], key)
            if axis == "direction":
                grp = AXES["direction"]["groups"][key.split(".", 1)[1]]
                assert set(expected if isinstance(expected, list) else [expected]) <= grp, (r["id"], key)
            else:
                assert set(expected if isinstance(expected, list) else [expected]) <= AXES[axis]["all"], (r["id"], key)
    assert len({r["id"] for r in RULES["compatibility"]}) == len(RULES["compatibility"])


def test_legacy_selections_behave_the_same_under_v2():
    for sel in SELECTIONS:
        old = cc.check(sel)
        new = tv.check(sel)
        assert new["unknown_values"] == old["unknown_values"], sel
        assert new["direction_rules"] == old["direction_rules"], sel
        # 새 필수 축(medium_family)은 production_method로 추정해 채운다. 추정 근거가 없을 때만 누락으로 보고한다.
        added = set(new["missing_required"]) - set(old["missing_required"])
        assert set(old["missing_required"]) <= set(new["missing_required"]), sel
        assert added <= ({"medium_family"} if "production_method" not in sel else set()), sel
        legacy_ids = {r["id"] for r in cc.DEFAULT_RULES["compatibility"]}
        assert {i for i in rule_ids(new) if i in legacy_ids} == rule_ids(old), sel


def test_length_class_boundaries():
    cases = {15: "clip", 20: "clip", 21: "micro_ep", 90: "micro_ep", 180: "micro_ep", 181: "short_ep", 720: "short_ep",
             1800: "mid_ep", 3000: "long_ep", 7200: "feature"}
    for s, c in cases.items():
        assert tv.length_class(s, TAX) == c, s


def test_derive_fills_without_overriding_and_is_pure():
    sel = dict(BASE, duration_custom_s=720)
    out = tv.derive(sel, TAX)
    assert out["length_class"] == "short_ep" and out["medium_family"] == "live_action" and out["platform"] == "none"
    assert "length_class" not in sel                                    # 원본 불변
    keep = tv.derive(dict(sel, medium_family="mixed", length_class="feature"), TAX)
    assert keep["medium_family"] == "mixed" and keep["length_class"] == "feature"


def test_new_platform_rules():
    ok = tv.check(dict(BASE, platform="tiktok"))
    assert not rule_ids(ok) & {"C-PLAT-01", "C-PLAT-02"}
    wide = tv.check(dict(BASE, platform="tiktok", aspect="r16_9"))
    assert "C-PLAT-01" in rule_ids(wide) and not wide["blocking"]       # 경고, 차단 아님
    long_shorts = tv.check(dict(BASE, platform="youtube_shorts", duration="s90", duration_custom_s=600))
    assert "C-PLAT-02" in rule_ids(long_shorts) and "C-PLAT-02" in long_shorts["blocking"]
    longform_vertical = tv.check(dict(BASE, platform="youtube_longform"))
    assert "C-PLAT-03" in rule_ids(longform_vertical)


def test_new_medium_and_length_rules():
    assert "C-MED-01" in tv.check(dict(BASE, medium_family="anim_3d", production_method="two_d_anim"))["blocking"]
    assert "C-MED-02" in tv.check(dict(BASE, medium_family="anim_2d", production_method="three_d_anim"))["blocking"]
    assert "C-MED-03" in tv.check(dict(BASE, medium_family="live_action", production_method="two_d_anim"))["blocking"]
    assert "C-LEN-02" in rule_ids(tv.check(dict(BASE, format="micro_drama", duration_custom_s=720)))
    assert "C-EP-01" in rule_ids(tv.check(dict(BASE, episode_structure="compilation")))
    assert "C-RATE-01" in rule_ids(tv.check(dict(BASE, audience_rating="all", subgenre=["zombie"])))
    assert "C-ERA-01" in rule_ids(tv.check(dict(BASE, style_era="y1990s_kdrama_look", era="present")))


def test_new_axis_values_validate_and_unknown_is_rejected():
    good = tv.check(dict(BASE, platform="ig_reels", style_era="y2000s_kdrama_look", target_orientation="female_oriented",
                         subgenre=["regression", "ceo_romance"], anim_style="shojo_romance", medium_family="anim_2d",
                         production_method="two_d_anim"))
    assert good["unknown_values"] == []
    bad = tv.check(dict(BASE, platform="myspace", style_era="y3000s_look"))
    assert {"platform: unknown value 'myspace'", "style_era: unknown value 'y3000s_look'"} <= set(bad["unknown_values"])
