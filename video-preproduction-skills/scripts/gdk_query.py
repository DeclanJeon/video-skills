#!/usr/bin/env python3
"""장르 프로필(GPR) → 부서별 연출 지시 묶음(DIR). 결정적·오프라인·설명 가능 (DES-20 §4).

선택 순서: 패싯 확장 → 후보 조회(부서·단계·applies_when) → key별 충돌 해소(층 우선순위) → 예산 패킹(must/never 우선).
 - 층 우선순위(작을수록 강함): 플랫폼 2 · 매체 3 · 길이 4 · 문화권/연대 5 · 서브장르/컨셉 6 · 장르 7 · 형식 8
 - 같은 key가 서로 다른 층에서 오면 낮은 번호(강한 층)가 이긴다. 같은 층이면 장르 혼합으로 보고 둘 다 남긴다.
 - 같은 층에서 must/never가 서로 다른 `value`를 요구하면 **충돌**로 보고하고 감독 판정(RUL)에 올린다.
usage: gdk_query.py (--gpr FILE | --request "문장") [--dept D | --all-depts] [--budget 1200] [--no-seed legacy seedpack만 제외]
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import gdk_build as gb  # noqa: E402

LAYER = {"platform": 2, "aspect": 2, "medium_family": 3, "production_method": 3, "anim_style": 3, "visual_aesthetic": 3,
         "length_class": 4, "episode_structure": 4,
         "culture_style": 5, "style_era": 5, "era": 5, "device": 5, "reference_pattern": 5,
         "romance_concept": 6, "subgenre": 6, "content_kind": 6, "story_nature": 6, "target_orientation": 6, "world": 6,
         "genre": 7, "format": 8}
FACET_AXES = tuple(LAYER)
GAP_AXES = ("platform", "length_class", "medium_family", "style_era", "culture_style", "romance_concept", "subgenre", "genre", "target_orientation")
AREA_CAP = 4
TOKENS_PER_CHAR = 0.55            # 한국어 규칙 문장의 대략 토큰 추정(실측으로 조정 가능)


# 화면 연대 스타일(style_era)은 같은 시대의 시대감 카드(era: 소품·의상·금지 소품)도 함께 적용한다.
STYLE_ERA_TO_ERA = {"y1970s_look": "y1970s", "y1980s_look": "y1980s", "y1990s_kdrama_look": "y1990s", "y1990s_jdrama_look": "y1990s",
                    "y1990s_us_tv_look": "y1990s", "y2000s_kdrama_look": "y2k", "y2000s_jdrama_look": "y2k", "y2000s_us_tv_look": "y2k",
                    "y2k_web_look": "y2k", "y2010s_kdrama_look": "y2010s"}


def facets_of(gpr: dict) -> list[tuple[str, str]]:
    out = []
    for axis in FACET_AXES:
        slot = gpr["axes"].get(axis)
        if isinstance(slot, dict):
            for v in slot.get("values", []):
                out.append((axis, v))
    for axis, v in list(out):
        if axis == "style_era" and v in STYLE_ERA_TO_ERA and ("era", STYLE_ERA_TO_ERA[v]) not in out:
            out.append(("era", STYLE_ERA_TO_ERA[v]))
    return out


def applies(d: dict, gpr: dict) -> bool:
    for axis, banned in (d.get("except_when") or {}).items():  # 드라마 전용 지시를 광고(format cf) 등에서 제외한다(DES-40)
        slot = gpr["axes"].get(axis, {})
        have = slot.get("values") or ([slot["value"]] if "value" in slot else [])
        if set(have) & set(banned if isinstance(banned, list) else [banned]):
            return False
    for axis, allowed in (d.get("applies_when") or {}).items():
        slot = gpr["axes"].get(axis, {})
        have = slot.get("values") or ([slot["value"]] if "value" in slot else [])
        if not set(have) & set(allowed if isinstance(allowed, list) else [allowed]):
            return False
    return True


def tokens(d: dict) -> int:
    return int(len(d["rule"]) * TOKENS_PER_CHAR) + 12


def query(gpr: dict, dept: str, cards: list[dict] | None = None, budget: int = 1200, allow_seed: bool = True, phase: str | None = None) -> dict:
    cards = cards if cards is not None else gb.load_cards()
    fs = facets_of(gpr); fset = set(fs)
    emphasis = set(gpr.get("emphasis", []))
    eff_budget = int(budget * (1.5 if dept in emphasis else 1.0))
    cand, seed_used = [], False
    for c in cards:
        f = (c["facet"]["axis"], c["facet"]["value"])
        if f not in fset:
            continue
        is_seed = c.get("status") == "seed" and c["card_id"].startswith("GDC-seedpack")
        if is_seed and not allow_seed:
            continue
        for d in c["directives"]:
            if d["dept"] != dept or not applies(d, gpr):
                continue
            if phase and d["phase"] not in (phase, "any"):
                continue
            cand.append({**d, "layer": LAYER[f[0]], "facet": f"{f[0]}:{f[1]}", "card": c["card_id"], "_seed": is_seed, "_card_status": c.get("status")})
    # key별 해소
    by_key: dict[str, list[dict]] = {}
    for d in cand:
        by_key.setdefault(d["key"], []).append(d)
    selected, suppressed, conflicts = [], [], []
    HARD = ("must", "never")
    for key, ds in sorted(by_key.items()):
        ds.sort(key=lambda d: (d["layer"], gb.STRENGTH[d["strength"]], gb.CONF[d["confidence"]], d["id"]))
        hard = [d for d in ds if d["strength"] in HARD]
        soft = [d for d in ds if d["strength"] not in HARD]
        # 약한 지시(should/may/avoid): 같은 key는 가장 강한 층만 남긴다. 같은 층끼리는 장르 혼합으로 보고 모두 남기되,
        # 동일 패싯에 큐레이션 카드와 seedpack 이관 카드가 겹치면 큐레이션 카드를 우선해 중복 발행을 막는다.
        if soft:
            top = soft[0]["layer"]
            curated_facets = {d["facet"] for d in soft if d["layer"] == top and not d["card"].startswith("GDC-seedpack.")}
            for d in soft:
                if d["layer"] != top:
                    suppressed.append({"id": d["id"], "key": key, "reason": f"층 우선순위: {soft[0]['facet']}(층{top}) > {d['facet']}(층{d['layer']})"})
                elif d["card"].startswith("GDC-seedpack.") and d["facet"] in curated_facets:
                    suppressed.append({"id": d["id"], "key": key, "reason": f"동일 패싯 큐레이션 카드 우선: {d['facet']}"})
                else:
                    selected.append(d)
        # 강한 지시(must/never)는 억제하지 않는다. 서로 다른 value를 요구할 때만 해소한다:
        #   다른 층 → 강한 층이 이기고 약한 층은 억제 / 같은 층 → 충돌로 보고(감독 RUL)
        valued = [d for d in hard if d.get("value") is not None]
        top_valued_layer = min((d["layer"] for d in valued), default=None)
        top_vals = {d["value"] for d in valued if d["layer"] == top_valued_layer}
        for d in hard:
            if d.get("value") is not None and d["layer"] != top_valued_layer and d["value"] not in top_vals:
                suppressed.append({"id": d["id"], "key": key, "reason": f"강한 지시의 value 충돌: 층{top_valued_layer} 값 {sorted(map(str, top_vals))} 우선"})
            else:
                selected.append(d)
        if len(top_vals) > 1:
            conflicts.append({"key": key, "directives": [d["id"] for d in valued if d["layer"] == top_valued_layer], "values": sorted(map(str, top_vals))})
    # 같은 id 중복(여러 패싯에서 동일 카드 불가하지만 방어)
    uniq = {}
    for d in selected:
        uniq.setdefault(d["id"], d)
    selected = list(uniq.values())
    seed_used = any(d["_seed"] for d in selected)
    seed_cards = sorted({d["card"] for d in selected if d.get("_card_status") == "seed"})
    # 예산 패킹: must/never 먼저, 나머지는 (층, 강도, 근거) 순 + 영역 상한
    hard = [d for d in selected if d["strength"] in ("must", "never")]
    rest = sorted([d for d in selected if d["strength"] not in ("must", "never")],
                  key=lambda d: (d["layer"], gb.STRENGTH[d["strength"]], gb.CONF[d["confidence"]], d["_seed"], d["id"]))
    packed, used, area_n, truncated = list(hard), sum(tokens(d) for d in hard), {}, []
    for d in hard:
        a = d["key"].split(".")[0]; area_n[a] = area_n.get(a, 0) + 1
    for d in rest:
        a = d["key"].split(".")[0]
        if used + tokens(d) > eff_budget or area_n.get(a, 0) >= AREA_CAP:
            truncated.append(d["id"]); continue
        packed.append(d); used += tokens(d); area_n[a] = area_n.get(a, 0) + 1
    overflow = sum(tokens(d) for d in hard) > eff_budget
    have_cards = {(c["facet"]["axis"], c["facet"]["value"]) for c in cards}
    gaps = [f"{a}:{v}" for a, v in fs if a in GAP_AXES and (a, v) not in have_cards]
    def out(d):
        o = {k: d[k] for k in ("id", "key", "strength", "rule", "layer", "facet", "confidence", "evidence", "cliche_risk") if k in d}
        for k in ("variation_hint", "fallback", "value", "basis", "terms", "reviewed_by"):
            if k in d: o[k] = d[k]
        if d["_seed"]: o["seed"] = True
        if d.get("_card_status"): o["card_status"] = d["_card_status"]
        if d["facet"].startswith("reference_pattern:"): o["reference_pattern"] = True
        return o
    order = sorted(packed, key=lambda d: (gb.STRENGTH[d["strength"]], d["layer"], d["key"], d["id"]))
    return {"dir_id": f"DIR-{dept}", "dept": dept, "route": gpr.get("route"), "kb_version": gb.kb_version(cards),
            "selected": [out(d) for d in order], "suppressed": suppressed, "conflicts": conflicts, "truncated": truncated,
            "coverage_gaps": gaps, "seed_used": seed_used, "seed_card_used": bool(seed_cards), "seed_cards": seed_cards, "token_estimate": used, "budget": eff_budget, "must_overflow": overflow}


def query_all(gpr: dict, **kw) -> dict[str, dict]:
    cards = kw.pop("cards", None) or gb.load_cards()
    return {d: query(gpr, d, cards=cards, **kw) for d in sorted({x["dept"] for c in cards for x in c["directives"]})}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=((__doc__ or " ").splitlines() or [""])[0])
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--gpr"); src.add_argument("--request")
    ap.add_argument("--dept"); ap.add_argument("--all-depts", action="store_true")
    ap.add_argument("--budget", type=int, default=1200); ap.add_argument("--no-seed", action="store_true", help="legacy GDC-seedpack 카드만 제외한다(일반 status=seed 카드는 제외하지 않음)")
    a = ap.parse_args(argv)
    if a.request:
        import genre_profile as gp
        gpr = gp.build(a.request)
    else:
        gpr = json.loads(Path(a.gpr).read_text(encoding="utf-8"))
    kw = {"budget": a.budget, "allow_seed": not a.no_seed}
    res = query_all(gpr, **kw) if a.all_depts else query(gpr, a.dept or "cinematographer", **kw)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
