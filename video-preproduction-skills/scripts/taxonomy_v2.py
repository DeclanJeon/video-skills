#!/usr/bin/env python3
"""분류 v2 = 기존 분류(concept-taxonomy.yaml) + 확장 계층(*.ext.yaml) 병합과 파생값 계산.

기존 concept_check.DEFAULT_*는 건드리지 않는다(기존 동작·테스트 보존). v2는 genre_profile 등 새 도구가 쓴다.
 load()   : (taxonomy, rules) 병합본
 derive() : length_class·medium_family·platform 같은 파생/기본값을 sel에 채운다(원본 불변)
 check()  : derive 후 concept_check.check 실행
"""
from __future__ import annotations
import copy
import sys
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import concept_check as cc  # noqa: E402

REF = Path(__file__).resolve().parent.parent / "concept-benchmark" / "references"
# 제작 방식 → 매체 기본값(명시값이 없을 때만 사용)
METHOD_TO_MEDIUM = {"live_action_ai": "live_action", "two_d_anim": "anim_2d", "three_d_anim": "anim_3d",
                    "stickman_method": "anim_2d", "live_animatic_method": "animatic", "stop_motion_method": "anim_2d",
                    "motion_comic_method": "comic", "stills_only": "stills", "cutout_anim": "anim_2d", "rotoscope": "anim_2d",
                    "pixel_art_method": "anim_2d", "claymation_method": "anim_2d", "paper_cut_method": "anim_2d"}
PRESET_S = {"s15": 15, "s30": 30, "s60": 60, "s90": 90}


@lru_cache(maxsize=1)
def load() -> tuple[dict, dict]:
    """병합본. 캐시되므로 호출자는 읽기 전용으로만 쓴다(수정이 필요하면 copy.deepcopy)."""
    tax = copy.deepcopy(cc.load_yaml(REF / "concept-taxonomy.yaml"))
    ext = cc.load_yaml(REF / "concept-taxonomy.ext.yaml")
    axes = {a["id"]: a for a in tax["axes"]}
    for add in ext.get("add_items", []):
        axis = axes[add["axis"]]
        groups = {g["id"]: g for g in axis["groups"]}
        grp = groups.get(add["group"])
        if grp is None:
            grp = {"id": add["group"], "items": []}; axis["groups"].append(grp)
        grp["items"].extend(copy.deepcopy(add["items"]))
    for na in ext.get("new_axes", []):
        tax["axes"].append(copy.deepcopy(na))
    tax["selection_order"] = list(tax["selection_order"]) + list(ext.get("selection_order_append", []))
    tax["version"] = ext["version"]
    rules = copy.deepcopy(cc.load_yaml(REF / "concept-rules.yaml"))
    rext = cc.load_yaml(REF / "concept-rules.ext.yaml")
    rules["compatibility"] = rules["compatibility"] + rext["compatibility"]
    rules["version"] = rext["version"]
    return tax, rules


def length_class(seconds: float | None, tax: dict | None = None) -> str | None:
    if seconds is None:
        return None
    tax = tax or load()[0]
    axis = next(a for a in tax["axes"] if a["id"] == "length_class")
    for cls, bound in axis["bounds_s"].items():     # 삽입 순서 = 오름차순
        if bound is None or seconds <= bound:
            return cls
    return None


def derive(sel: dict, tax: dict | None = None) -> dict:
    out = copy.deepcopy(sel)
    tax = tax or load()[0]
    secs = out.get("duration_custom_s") or PRESET_S.get(out.get("duration"))
    if not out.get("length_class") and secs:
        out["length_class"] = length_class(secs, tax)
    if not out.get("medium_family") and out.get("production_method") in METHOD_TO_MEDIUM:
        out["medium_family"] = METHOD_TO_MEDIUM[out["production_method"]]
    out.setdefault("platform", "none")
    return out


def check(sel: dict, **kw) -> dict:
    tax, rules = load()
    return cc.check(derive(sel, tax), tax, rules, **kw)
