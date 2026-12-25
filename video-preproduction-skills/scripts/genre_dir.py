#!/usr/bin/env python3
"""감독용 장르 지시 파이프라인: build(GPR·DIR·콜시트 핀 생성) → lint(납품 준수 검사). 외부 호출 없음.

build : 요청(또는 GPR) → <out>/GPR.json, DIR/<부서>.json, index.json
        index.json.call_fields[<부서>] 를 콜시트에 그대로 옮긴다(genre_profile·craft_refs·medium_gap).
        --card <카드ID>: 채택한 프롬프트 카드(DES-18 §5.2)를 CARD.json 으로 고정하고 index.card·call_fields[*].card_ref 에 핀.
        질문이 남았거나 충돌이 있으면 ready=false — 사용자 답/감독 판정 전에는 DIR을 확정하지 않는다.
lint  : 납품(DLV)이 ① 같은 핀을 받았는지 ② must/never에 모두 응답했는지 ③ 이탈에 사유가 있는지
        ④ never 지시의 금지어(terms)가 산출물 텍스트에 없는지 검사한다.
        통과는 준수의 증명이 아니다 — 금지어는 문자열 검사일 뿐이고 should/may는 검사하지 않는다.
usage: genre_dir.py build (--request TEXT | --gpr FILE) --out DIR [--budget N] [--card ID]
       genre_dir.py lint --index DIR/index.json --dept D --dlv DLV.yaml [--text FILE ...]
"""
from __future__ import annotations
import argparse, hashlib, json, re, sys, unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import concept_check as cc  # noqa: E402
import gdk_build as gb  # noqa: E402
import gdk_query as gq  # noqa: E402
import genre_profile as gp  # noqa: E402
import serial_continuity as scont  # noqa: E402
import suggest_cards as sc  # noqa: E402


def _canon(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=1, sort_keys=True)


_KIT_BY_FORMAT = {
    "explainer": {"thumbnail_card": "thumbnail-cards/thumb.kr_ai_money_explainer.yaml", "motion_preset": "scripts/motion_kit/presets/ai_tech_explainer.yaml"},
    "short_doc": {"thumbnail_card": "thumbnail-cards/thumb.investigative_docu.yaml", "motion_preset": "scripts/motion_kit/presets/investigative_docu.yaml"},
    "emotional_essay": {"thumbnail_card": "thumbnail-cards/thumb.emotional_essay.yaml", "motion_preset": "scripts/motion_kit/presets/cultural_essay.yaml"},
    "cf": {"thumbnail_card": "thumbnail-cards/thumb.cf_product_hero.yaml", "motion_preset": "scripts/motion_kit/presets/shorts_viral.yaml"},
    "music_video": {"thumbnail_card": "thumbnail-cards/thumb.music_video_icon.yaml", "motion_preset": "scripts/motion_kit/presets/shorts_viral.yaml"},
}


_KIT_BY_SUBGENRE = {
    "counterfactual_life_sim": {"thumbnail_card": "thumbnail-cards/thumb.counterfactual_life_sim.yaml", "motion_preset": "scripts/motion_kit/presets/cultural_essay.yaml"},
    "science_why_mystery": {"thumbnail_card": "thumbnail-cards/thumb.science_why_mystery.yaml", "motion_preset": "scripts/motion_kit/presets/investigative_docu.yaml"},
    "animal_rescue_reunion": {"thumbnail_card": "thumbnail-cards/thumb.animal_rescue_reunion.yaml", "motion_preset": "scripts/motion_kit/presets/cultural_essay.yaml"},
    "finance_biz": {"motion_preset": "scripts/motion_kit/presets/finance_biz.yaml"},
    "news_explainer": {"motion_preset": "scripts/motion_kit/presets/news_explainer.yaml"},
    "science_history": {"thumbnail_card": "thumbnail-cards/thumb.science_why_mystery.yaml", "motion_preset": "scripts/motion_kit/presets/science_history.yaml"},
}


_KIT_BY_GENRE = {
    "horror": {"thumbnail_card": "thumbnail-cards/thumb.horror_dread.yaml"},
    "comedy": {"thumbnail_card": "thumbnail-cards/thumb.comedy_punchline.yaml"},
    "romance": {"thumbnail_card": "thumbnail-cards/thumb.drama_conflict.yaml"},
    "melodrama": {"thumbnail_card": "thumbnail-cards/thumb.drama_conflict.yaml"},
    "action": {"thumbnail_card": "thumbnail-cards/thumb.anime_action.yaml"},
}


def _recommended_kits(gpr: dict) -> dict | None:
    subgenre = (gpr.get("axes", {}).get("subgenre", {}).get("values") or [None])[0]
    if subgenre in _KIT_BY_SUBGENRE:
        return dict(_KIT_BY_SUBGENRE[subgenre])
    fmt = (gpr.get("axes", {}).get("format", {}).get("values") or [None])[0]
    if fmt in _KIT_BY_FORMAT:
        return dict(_KIT_BY_FORMAT[fmt])
    genre = (gpr.get("axes", {}).get("genre", {}).get("values") or [None])[0]
    if genre in _KIT_BY_GENRE:
        return dict(_KIT_BY_GENRE[genre])
    if gpr.get("route") == "R-CODE-MOTION":
        return dict(_KIT_BY_FORMAT["explainer"])
    return None


CARD_FIELDS = ("id", "title", "family", "content", "structure", "note", "phrase")


def _card(card_id: str) -> tuple[dict, str]:
    """카드 ID → (고정 본문, 핀). 모르는 ID는 ValueError."""
    hit = next((c for c in sc.load_cards() if c["id"] == card_id), None)
    if hit is None:
        raise ValueError(f"unknown card id: {card_id}")
    body = {k: hit[k] for k in CARD_FIELDS}
    return body, f"CARD-{card_id}@{hashlib.sha256(_canon(body).encode('utf-8')).hexdigest()[:7]}"


def build(gpr: dict, out: Path, budget: int = 1200, card_id: str | None = None) -> dict:
    card_body, card_pin = _card(card_id) if card_id else (None, None)      # 파일을 쓰기 전에 ID를 검증한다
    out = Path(out); (out / "DIR").mkdir(parents=True, exist_ok=True)
    gpr_sha = hashlib.sha256(_canon(gpr).encode("utf-8")).hexdigest()
    gpr_pin = f"GPR@{gpr_sha[:7]}"
    (out / "GPR.json").write_text(_canon(gpr), encoding="utf-8")
    cards = gb.load_cards()
    res = gq.query_all(gpr, cards=cards, budget=budget)
    depts, conflicts, gaps = {}, [], set()
    for dept, r in sorted(res.items()):
        gaps.update(r["coverage_gaps"])
        if not r["selected"]:
            continue
        f = out / "DIR" / f"{dept}.json"
        f.write_text(_canon(r), encoding="utf-8")
        hard = [x for x in r["selected"] if x["strength"] in ("must", "never")]
        soft = [x for x in r["selected"] if x["strength"] not in ("must", "never")]
        reference = [x for x in r["selected"] if x.get("reference_pattern")]
        pin = f"DIR-{dept}@{r['kb_version']}"
        depts[dept] = {"file": f"DIR/{dept}.json", "pin": pin, "n": len(r["selected"]), "hard_ids": [x["id"] for x in hard],
                       "hard_terms": {x["id"]: x["terms"] for x in hard if x.get("terms")}, "seed_used": r["seed_used"],
                       "seed_card_used": r.get("seed_card_used", False), "seed_cards": r.get("seed_cards", []),
                       "soft_ids": [x["id"] for x in soft], "reference_ids": [x["id"] for x in reference]}
        conflicts += [{"dept": dept, **c} for c in r["conflicts"]]
    blockers = []
    if gpr.get("question"):
        blockers.append({"type": "question", "axis": gpr["question"]["axis"]})
    if conflicts:
        blockers.append({"type": "conflict", "n": len(conflicts)})
    index = {"request": gpr.get("request"), "route": gpr["route"], "overlays": gpr["overlays"], "emphasis": gpr.get("emphasis", []),
             "question": gpr.get("question"), "contract": gpr.get("contract"), "medium_gap": gpr.get("medium_gap", False),
             "kb_version": gb.kb_version(cards), "gpr_pin": gpr_pin, "ready": not blockers, "blockers": blockers,
             "depts": depts, "conflicts": conflicts, "coverage_gaps": sorted(gaps),
             "reference_seed_used": any(v.get("reference_ids") for v in depts.values()),
             "recommended_kits": _recommended_kits(gpr),
             "call_fields": {d: {"genre_profile": gpr_pin, "craft_refs": [v["pin"]], "medium_gap": gpr.get("medium_gap", False)} for d, v in depts.items()}}
    # DES-17 round 12: serial verdict derived once from episode_structure and
    # pinned into index.json with its basis; a manual override recorded in a
    # previous index.json (with reason) survives the rebuild.
    prev_index = scont._read_json(out / "index.json")
    prev_index = prev_index if isinstance(prev_index, dict) else {}
    verdict = scont.derive_serial(prev_index, gpr)
    index["serial"] = verdict["serial"]
    if verdict["episode_structure"]:
        index["episode_structure"] = verdict["episode_structure"]
    index["serial_basis"] = {"source": verdict["source"], "basis": verdict["basis"],
                             "episode_structure": verdict["episode_structure"],
                             "derived_serial": verdict["derived_serial"]}
    if prev_index.get("serial_override") is not None:
        index["serial_override"] = prev_index["serial_override"]
    if verdict["warnings"]:
        index["serial_warnings"] = verdict["warnings"]
    # DES-71 §2.7: story_mode derived from the profile; a reasoned manual override survives rebuilds
    import story_doc as _sd  # noqa: PLC0415
    mode, rule = _sd.story_mode_of(gpr.get("route"), list(gpr.get("overlays") or []),
                                   list(((gpr.get("axes") or {}).get("format") or {}).get("values") or []))
    index["story_mode_basis"] = {"route": gpr.get("route"), "overlays": list(gpr.get("overlays") or []),
                                 "formats": list(((gpr.get("axes") or {}).get("format") or {}).get("values") or []), "rule": rule}
    override = prev_index.get("story_mode_override")
    if isinstance(override, dict) and override.get("story_mode") in _sd.STORY_MODES and str(override.get("reason") or "").strip():
        mode = override["story_mode"]
        index["story_mode_override"] = override
        index["story_mode_basis"]["rule"] = "override"
    elif override is not None:
        index["story_mode_warnings"] = ["story_mode_override ignored: it needs a valid story_mode and a non-empty reason"]
    index["story_mode"] = mode
    # DES-100: preserve or inherit preprod_mode on index.json rebuilds; default new AI video builds to frame_driven
    from cp2 import stage_gate as _sg  # noqa: PLC0415
    prev_pmode = str(prev_index.get("preprod_mode") or "").strip().lower()
    if prev_pmode in _sg.PREPROD_MODES:
        index["preprod_mode"] = prev_pmode
    else:
        inherited_pmode = None
        for cand in (out / "direction-brief.json", out.parent / "project_home.json"):
            cdata = scont._read_json(cand)
            if isinstance(cdata, dict) and str(cdata.get("preprod_mode") or "").strip().lower() in _sg.PREPROD_MODES:
                inherited_pmode = str(cdata["preprod_mode"]).strip().lower()
                break
        if inherited_pmode:
            index["preprod_mode"] = inherited_pmode
        else:
            pmode, _pm_reason = _sg.resolve_default_preprod_mode(
                request=gpr.get("request"), route=gpr.get("route")
            )
            index["preprod_mode"] = pmode
    if card_body:
        (out / "CARD.json").write_text(_canon(card_body), encoding="utf-8")
        index["card"] = {"id": card_body["id"], "pin": card_pin, "note": card_body["note"]}
        for cf in index["call_fields"].values():
            cf["card_ref"] = card_pin
    (out / "index.json").write_text(_canon(index), encoding="utf-8")
    return index


def _squash(s: str) -> str:
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", s).lower())


def lint(index: dict, base: Path, dept: str, dlv: dict, texts: list[tuple[str, str]] | None = None) -> dict:
    errors, warnings = [], []
    info = index["depts"].get(dept)
    if info is None:
        return {"ok": True, "errors": [], "warnings": [{"code": "no_dir", "msg": f"{dept}에 배정된 DIR 없음 — 검사할 지시가 없다"}]}
    if not isinstance(dlv, dict):
        return {"ok": False, "errors": [{"code": "malformed_dlv", "msg": f"DLV가 매핑이 아니다({type(dlv).__name__})"}], "warnings": []}
    if dlv.get("genre_pin") != info["pin"]:
        errors.append({"code": "stale_pin", "msg": f"DLV genre_pin={dlv.get('genre_pin')!r} ≠ 받은 핀 {info['pin']!r}"})
    try:
        cur = gb.kb_version(gb.load_cards())
        if cur != index.get("kb_version"):
            warnings.append({"code": "kb_changed", "msg": f"카드가 build 이후 바뀜({index.get('kb_version')} → {cur}) — 지시가 달라졌을 수 있다. 재빌드 권장"})
    except Exception:  # 카드 로드 실패는 준수 검사와 무관
        pass
    conf = dlv.get("genre_conformance")
    if conf is None:
        conf = {}
    def _bad(msg):
        errors.append({"code": "malformed_dlv", "msg": msg})
    if not isinstance(conf, dict):
        _bad(f"genre_conformance가 매핑이 아니다({type(conf).__name__})"); conf = {}
    fl, dv = conf.get("followed") or [], conf.get("deviated") or []
    if not isinstance(fl, list) or not all(isinstance(x, str) for x in fl):
        _bad("followed는 id 문자열 목록이어야 한다"); fl = []
    if not isinstance(dv, list) or not all(isinstance(x, dict) and isinstance(x.get("id"), str) for x in dv):
        _bad("deviated는 {id, reason} 목록이어야 한다"); dv = []
    followed = set(fl)
    deviated = {x["id"]: (x.get("reason") if isinstance(x.get("reason"), str) else "").strip() for x in dv}
    known = set(info["hard_ids"])
    for i in sorted((followed | set(deviated)) - known):
        errors.append({"code": "unknown_id", "msg": f"{i}: 이 부서 DIR의 must/never가 아니다"})
    for i in info["hard_ids"]:
        if i not in followed and i not in deviated:
            errors.append({"code": "missing_conformance", "msg": f"{i}: followed/deviated 어디에도 없음"})
    for i, reason in deviated.items():
        if not reason:
            errors.append({"code": "no_reason", "msg": f"{i}: 이탈 사유가 비어 있다"})
        elif i in known and i in info["hard_terms"]:
            warnings.append({"code": "never_deviated", "msg": f"{i}: never 지시 이탈 — 감독 승인 필요"})
    for i, terms in info["hard_terms"].items():
        for name, body in texts or []:
            sq = _squash(body)
            for t in terms:
                if _squash(t) in sq:
                    item = {"code": "forbidden_term", "msg": f"{i}: 금지어 {t!r} 발견({name})"}
                    (warnings if i in deviated else errors).append(item)
    # reference/soft 지시는 강제하지 않지만, 부서가 선택적으로 응답을 남길 수 있게 한다.
    # genre_soft_conformance가 있으면 id 형식만 검사하고, 없으면 reference 지시가 추적되지 않았다는 경고만 남긴다.
    soft_conf = dlv.get("genre_soft_conformance")
    soft_followed, soft_deviated = [], []
    if soft_conf is not None:
        if not isinstance(soft_conf, dict):
            errors.append({"code": "malformed_soft_conformance", "msg": "genre_soft_conformance가 매핑이 아니다"})
        else:
            soft_followed = soft_conf.get("followed") or []
            soft_deviated = soft_conf.get("deviated") or []
            if not isinstance(soft_followed, list) or not all(isinstance(x, str) for x in soft_followed):
                errors.append({"code": "malformed_soft_conformance", "msg": "soft followed는 id 문자열 목록이어야 한다"})
                soft_followed = []
            if not isinstance(soft_deviated, list) or not all(isinstance(x, dict) and isinstance(x.get("id"), str) for x in soft_deviated):
                errors.append({"code": "malformed_soft_conformance", "msg": "soft deviated는 {id, reason} 목록이어야 한다"})
                soft_deviated = []
    known_soft = set(info.get("soft_ids", []))
    soft_dev_ids = {x.get("id") for x in soft_deviated if isinstance(x, dict)}
    for i in sorted((set(soft_followed) | soft_dev_ids) - known_soft):
        errors.append({"code": "unknown_soft_id", "msg": f"{i}: 이 부서 DIR의 should/may/avoid 지시가 아니다"})
    ref_ids = set(info.get("reference_ids", []))
    if ref_ids and not (ref_ids & (set(soft_followed) | soft_dev_ids)):
        warnings.append({"code": "reference_soft_untracked", "msg": "reference_pattern should/may 지시에 대한 soft conformance 응답이 없다(선택 사항)"})
    return {"ok": not errors, "errors": errors, "warnings": warnings}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=((__doc__ or " ").splitlines() or [""])[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build"); g = b.add_mutually_exclusive_group(required=True)
    g.add_argument("--request"); g.add_argument("--gpr"); b.add_argument("--out", required=True); b.add_argument("--budget", type=int, default=1200)
    b.add_argument("--card", help="채택한 프롬프트 카드 ID(DES-18 §5.2)")
    l = sub.add_parser("lint"); l.add_argument("--index", required=True); l.add_argument("--dept", required=True)
    l.add_argument("--dlv", required=True); l.add_argument("--text", nargs="*", default=[])
    a = ap.parse_args(argv)
    if a.cmd == "build":
        gpr = gp.build(a.request) if a.request else json.loads(Path(a.gpr).read_text(encoding="utf-8"))
        try:
            idx = build(gpr, Path(a.out), a.budget, a.card)
        except ValueError as e:
            print(f"입력 오류: {e}", file=sys.stderr)
            return 2
        print(json.dumps({"ready": idx["ready"], "route": idx["route"], "gpr_pin": idx["gpr_pin"], "kb_version": idx["kb_version"],
                          "depts": {d: v["n"] for d, v in idx["depts"].items()}, "blockers": idx["blockers"], "medium_gap": idx["medium_gap"],
                          **({"card": idx["card"]["pin"]} if "card" in idx else {})}, ensure_ascii=False))
        return 0 if idx["ready"] else 2
    ip = Path(a.index)
    try:
        index = json.loads(ip.read_text(encoding="utf-8"))
        dlv_doc = cc.load_yaml(Path(a.dlv))
        texts = [(Path(t).name, Path(t).read_text(encoding="utf-8")) for t in a.text]
    except (OSError, ValueError, UnicodeDecodeError, Exception) as e:  # 입력 파일 문제 → 통과·실패와 구분되는 종료 코드 2
        print(f"입력 오류: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    res = lint(index, ip.parent, a.dept, dlv_doc, texts)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
