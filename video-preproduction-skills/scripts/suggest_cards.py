#!/usr/bin/env python3
"""모호한 요청 → 프롬프트 카드 추천(오프라인·결정적). 외부 호출 없음.

흐름: genre_profile 판정 → 소재 신호 유무로 mode 결정 → 카드 후보·질문 payload 출력.
 mode=noop     카드 대상 아님(자막 단독·리믹스·코드모션) 또는 이미 소재+연출이 있음
 mode=device   소재는 있고 연출 구조가 없음 → 그 소재의 연출 카드 후보 3개, 1순위로 진행
 mode=suggest  소재가 없음 → 소재 후보 목록. 1순위(수요 상위·다양성)로 진행하고 가정으로 알림
선택 분류기(Jev 등)는 이 스크립트가 부르지 않는다. 호스트(pi)가 `classifier` 도구로 `jev_payload`를 실행하고
`decide`로 결과를 판정한다. 분류기가 없거나 실패하면 `fallback`을 그대로 쓴다.

사용:
  suggest_cards.py "요청" [--json] [--family F] [--content KEY]  # --family: 분류기가 고른 형식(1단계), --content: 고른 소재(2단계), --seed N: 후보 안에서 순환(생략=결정적)
  suggest_cards.py decide '<answer-json>' [--threshold 0.6]  # 분류기 choice 답을 진행/차선 알림/폴백으로 판정(차단 없음)
"""
from __future__ import annotations
import argparse, json, re, sys
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import genre_profile as gp  # noqa: E402

CARDS = Path(__file__).resolve().parent.parent.parent / "prompt-guides" / "cards" / "catalog"
HINTS_FILE = CARDS / "content-hints.json"
PAT = re.compile(r"<!--\s*verify:\s*(\{.*?\})\s*-->", re.S)
FAMILIES = ["drama", "ad", "mv", "doc", "long"]
FAM_KO = {"drama": "드라마", "ad": "광고", "mv": "뮤직비디오", "doc": "다큐", "long": "롱폼·크리에이터"}
FORMAT_FAMILY = {"short_drama": "drama", "micro_drama": "drama", "web_drama": "drama", "short_film": "drama", "ai_drama_series": "drama",
                 "sitcom": "drama", "feature_film": "drama", "miniseries": "drama", "fan_film": "drama", "sketch_comedy": "drama",
                 "cf": "ad", "brand_film": "ad", "trailer_teaser": "ad", "music_video": "mv", "short_doc": "doc",
                 "explainer": "long", "vlog": "long", "interview": "long"}
HINTS = [("drama", r"드라마|극\b|시리즈|웹툰"), ("ad", r"광고|홍보|cf|commercial"), ("mv", r"뮤비|뮤직\s*비디오|mv\b"),
         ("doc", r"다큐"), ("long", r"먹방|브이로그|리액션|asmr|챌린지|사연|썰|요약|튜토리얼")]
CONTENT_AXES = ("subgenre", "genre", "content_kind", "era", "story_nature")
NOOP_ROUTES = {
    "R-CAPTION-ONLY", "R-REMIX-SHORTS", "R-CODE-MOTION",
    "R-BRANDED-SHORTS-EDIT", "R-LONG-TO-SHORTS", "R-DUB-LOCALIZE",
}
LEN_PREF = {"youtube_shorts": "shorts", "ig_reels": "shorts", "tiktok": "shorts", "youtube_longform": "long"}
# 매체가 확정된 route: 모순 축만 하드 제외하고 나머지는 슬롯 분리+라벨로 투명화한다(8회차 P0, Gemini 반박).
MEDIUM_ROUTES = {"R-ANIM-2D", "R-ANIM-3D", "R-MOTION-COMIC", "R-MV", "R-NARRATION", "R-STILLS", "R-WEBTOON-SHORTS", "R-ANIMATIC"}
ROUTE_FAMILY = {"R-MV": "mv", "R-NARRATION": "doc"}
DRAFT_ROUTES = {"R-ANIM-2D", "R-ANIM-3D", "R-MOTION-COMIC", "R-NARRATION", "R-STILLS", "R-WEBTOON-SHORTS", "R-REMIX-SHORTS"}
SCORE_META = {"source": "YouTube 검색 표본", "verified_at": "2026-12", "confidence": "상대 비교용", "status": "verified"}


def guardrail_footer(card: dict) -> str:
    """복붙 문장 뒤에 붙는 가드 1~2줄을 플래그로 자동 합성한다(카드 본문 대공사 회피, 8회차 P0).
    플래그는 카드 spec의 guardrails가 있으면 쓰고, 없으면 route에서 유도한다."""
    flags = card.get("guardrails") or {}
    route = card.get("route")
    uses_paid = flags.get("uses_paid_gen", route not in NOOP_ROUTES and route != "R-ANIMATIC")
    parts = []
    if uses_paid:
        parts.append("유료 생성은 예상 크레딧(unknown이면 사유 포함) 확인·승인 후 진행하고, 승인 뒤에는 추가 한도 질문 없이 간다.")
    if flags.get("has_recurring_cast"):
        parts.append("재등장 인물 얼굴 앵커와 화자 음성을 편 전체에서 고정한다.")
    if flags.get("rights_required") or route in NOOP_ROUTES:
        parts.append("본인 소유·권리 확인된 소재만 사용한다.")
    if route in DRAFT_ROUTES:
        parts.append("초안 경로(draft): 전용 도구 미구현 시 표준 경로로 fallback될 수 있다.")
    if route == "R-MV":
        parts.append("음악은 포스트 AP-MUS 승인 후 gemflow 전담이다.")
    return " ".join(parts)


def record_selection(result: dict, card_id: str, selection_type: str, path) -> dict:
    """선택 기록(비식별·프로젝트 로컬 전용). 요청 원문은 남기지 않고 rank_shown을 함께 남겨
    상위 노출 fallback의 자기강화 편향을 막는다. 자동 재순위는 하지 않는다(8회차 P2)."""
    ids = [c["id"] for c in result.get("cards", [])]
    rec = {"card_id": card_id, "route": result.get("route"), "mode": result.get("mode"),
           "rank_shown": ids.index(card_id) if card_id in ids else None,
           "selection_type": selection_type, "fallback_used": bool(result.get("fallback_used"))}
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec
NONE_LABEL = "none"


@lru_cache(maxsize=1)
def load_cards() -> tuple[dict, ...]:
    cards = []
    for f in sorted(CARDS.glob("*/*.md")):
        t = f.read_text(encoding="utf-8")
        m = PAT.search(t)
        if not m:
            raise ValueError(f"verify 블록 없는 카탈로그 카드: {f}")  # 조용히 제외하지 않는다(8회차)
        spec = json.loads(m.group(1)); cid = spec["id"]
        fam, mid, struct = cid.split(".")
        src, _, content = mid.partition("-")
        title = re.search(r"^# (.+)$", t, re.M).group(1)
        score = float(re.search(r"점수 ([\d.]+)", t).group(1))
        note = re.search(r"\*\*연출 포인트\*\*: (.+)", t).group(1)
        phrase = re.search(r"^> (.+)$", t, re.M).group(1)
        length = "shorts" if "쇼츠" in re.search(r"길이: ([^\n·]+)", t).group(1) else "long"
        cards.append({"id": cid, "family": fam, "src": src, "content": content, "structure": struct, "title": title, "score": score,
                      "note": note, "phrase": phrase, "length": length, "axes": spec.get("axes_include", {}), "route": spec.get("route"), "route_any": spec.get("route_any") or [], "guardrails": spec.get("guardrails"), "file": str(f)})
    return tuple(cards)


def _user_axes(g: dict) -> dict:
    out = {}
    for ax in CONTENT_AXES + ("device",):
        slot = g["axes"].get(ax, {})
        if slot.get("values") and slot.get("source") == "explicit":
            out[ax] = list(slot["values"])
    return out


def _family(text: str, g: dict) -> tuple[str | None, str]:
    fmt = g["axes"].get("format", {})
    v = (fmt.get("values") or [None])[0]
    if fmt.get("source") == "explicit" and v in FORMAT_FAMILY:
        return FORMAT_FAMILY[v], "형식 명시"
    low = gp.norm(text)
    for fam, pat in HINTS:
        if re.search(pat, low):
            return fam, "키워드"
    return None, "형식 미지정"


def _match(card: dict, ux: dict) -> bool:
    """카드가 사용자가 말한 소재 축 값 중 하나를 갖는가."""
    for ax in CONTENT_AXES:
        for v in ux.get(ax, []):
            if v in card["axes"].get(ax, []):
                return True
    return False


def _device_ok(card: dict, ux: dict) -> bool:
    return not ux.get("device") or any(v in card["axes"].get("device", []) for v in ux["device"])


def _diverse(cards: list[dict], k: int, per_content: int = 1, per_struct: int = 2) -> list[dict]:
    pick, cc, sc = [], {}, {}
    for c in sorted(cards, key=lambda c: -c["score"]):
        ck = (c["family"], c["content"])
        if cc.get(ck, 0) >= per_content or sc.get(c["structure"], 0) >= per_struct:
            continue
        pick.append(c); cc[ck] = cc.get(ck, 0) + 1; sc[c["structure"]] = sc.get(c["structure"], 0) + 1
        if len(pick) == k:
            break
    return pick


def _brief(c: dict, match_scope: str = "full", unmatched_axes: list | None = None) -> dict:
    b = {k: c[k] for k in ("id", "title", "family", "content", "structure", "score", "phrase", "note")}
    b["route"] = c.get("route")
    b["match_scope"] = match_scope
    b["unmatched_axes"] = unmatched_axes or []
    b["guardrail_footer"] = guardrail_footer(c)
    b["score_meta"] = {**SCORE_META, "value": c["score"]}
    return b


def _route_match(card: dict, route: str) -> bool:
    return card.get("route") == route or route in (card.get("route_any") or [])


def _slot_picks(sel: list[dict], route: str, k: int = 3) -> tuple[list[dict], bool]:
    """매체 확정 route면 정합 카드 우선 슬롯 + 구조 차용 슬롯 1개(라벨 표기).
    정합 카드가 없으면 fallback_used=True로 투명하게 알린다(조용한 드라마 fallback 금지)."""
    if route not in MEDIUM_ROUTES:
        return [_brief(c) for c in _diverse(sel, k, per_content=3, per_struct=1)], False
    match = [c for c in sel if _route_match(c, route)]
    other = [c for c in sel if not _route_match(c, route)]
    picks = [_brief(c) for c in _diverse(match, k - 1, per_content=3, per_struct=1)]
    rest = _diverse(other, k - len(picks), per_content=3, per_struct=1)
    picks += [_brief(c, "structure_only", ["medium"]) for c in rest]
    return picks, not match


@lru_cache(maxsize=1)
def _hints() -> dict:
    try:
        return json.loads(HINTS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def jev_payload(request: str, contents: list[dict]) -> dict:
    """호스트 분류기 도구에 그대로 넘길 payload. choice 라벨 = 소재 key. 라벨 설명 = 소재명 + 일상어 힌트."""
    h = _hints()
    crit = {c["content"]: f"{c['title'].split(' × ')[0]} — {h.get(c['content']) or c['note'].split('.')[0]}" for c in contents}
    crit[NONE_LABEL] = "요청에 장르·분위기·소재·대상에 대한 단서가 전혀 없고 형식 이름만 있음(예: '드라마 만들어줘')"
    return {"state": {"request": request},
            "questions": {"content": {"type": "choice", "criteria": crit,
                                      "instructions": "사용자의 영상 제작 요청이 어떤 소재·장르·분위기를 가리키는지 가장 가까운 것을 고른다. 분위기 단어(무서운, 웃긴, 설레는 등)나 대상 단어(차, 음료, 동물 등)가 있으면 그에 해당하는 소재를 고르고, 단서가 전혀 없을 때만 none."}}}


def family_payload(request: str) -> dict:
    """형식이 불명확할 때 1단계 분류기 질문(5지선다). 답은 `--family`로 되돌려 소재 단계로 넘어간다."""
    crit = {"drama": "드라마·영화·이야기·연극 같은 서사 영상", "ad": "광고·홍보·제품·브랜드·가게·서비스·캠페인 소개 영상",
            "mv": "노래·음악·뮤직비디오·공연·춤·밴드 영상", "doc": "다큐멘터리·사실 기반 정보·탐사 영상",
            "long": "크리에이터 형식: 요약·썰·ASMR·먹방·챌린지·리액션·튜토리얼·브이로그", NONE_LABEL: "형식 단서가 전혀 없음"}
    return {"state": {"request": request}, "questions": {"family": {"type": "choice", "criteria": crit,
            "instructions": "요청이 어떤 형식의 영상을 만들려는지 고른다. 제품·가게·서비스를 알리려는 영상은 ad, 노래·공연은 mv."}}}


def _rotate(result: dict, seed: int | None) -> dict:
    """seed가 주어지면 후보 목록 안에서 seed번째를 1순위로 올린다(소재·형식 판단은 그대로). 기본(None)은 결정적 1순위."""
    cards = result.get("cards") or []
    if seed is None or len(cards) < 2:
        return result
    k = seed % len(cards)
    result["cards"] = cards[k:] + cards[:k]
    result["fallback"] = result["cards"][0]["id"]
    return result


def suggest(text: str, content: str | None = None, family: str | None = None, k_content: int = 12, seed: int | None = None) -> dict:
    result = _rotate(_suggest(text, content, family, k_content), seed)
    # fallback/cards는 제안이지 확정이 아니다 (DES-18 §5.2, DES-63 §2.1).
    # 사용자가 고르면 choice, "알아서" 위임하면 delegated로 direction-brief에 기록한다.
    result["requires_confirmation"] = result.get("mode") in ("suggest", "device")
    return result


def _suggest(text: str, content: str | None = None, family: str | None = None, k_content: int = 12) -> dict:
    g = gp.build(text)
    base = {"request": text, "route": g["route"], "assumptions": g["assumptions"], "question": g["question"]}
    if g["route"] in NOOP_ROUTES:
        return {**base, "mode": "noop", "reason": f"{g['route']}는 카드 대상이 아님"}
    ux = _user_axes(g)
    fam, why = _family(text, g)
    if family in FAMILIES and fam is None:
        fam, why = family, "분류기 선택 형식"
    fam_eff = fam or "drama"                                    # 형식 미지정이면 라우터 기본(드라마)을 가정하고 알린다
    plat = g["axes"].get("platform", {}).get("values", [None])[0]
    pref = LEN_PREF.get(plat)
    allc = list(load_cards())
    native = [c for c in allc if c["src"] == c["family"]]
    pool = [c for c in native if c["family"] == fam] if fam else native          # 형식이 불명확하면 전 형식에서 찾는다
    if pref:                                                    # 길이는 약한 필터: 맞는 카드가 있으면 그것만
        pool = [c for c in pool if c["length"] == pref] or pool
    base["family"] = {"value": fam, "assumed": fam_eff if fam is None else None, "basis": why}
    if fam is None:
        base["assumptions"] = base["assumptions"] + [f"family: {fam_eff} (형식 단서 없음 → 드라마 가정)"]
    has_content = any(ux.get(a) for a in CONTENT_AXES)
    if content:                                                 # 분류기가 소재를 골랐다
        sel = [c for c in pool if c["content"] == content and _device_ok(c, ux)] or [c for c in allc if c["content"] == content and c["family"] == fam_eff] \
            or [c for c in allc if c["content"] == content]
        briefs, fb_used = _slot_picks(sel, g["route"])
        return {**base, "mode": "device", "basis": "분류기 선택 소재", "content": content, "cards": briefs,
                "fallback": briefs[0]["id"] if briefs else None, "fallback_used": fb_used,
                **({"unmatched_axes": ["medium"]} if fb_used else {})}
    if has_content:
        sel = [c for c in pool if _match(c, ux)] or [c for c in allc if _match(c, ux) and (fam is None or c["family"] == fam)]
        if ux.get("device"):
            both = [c for c in sel if _device_ok(c, ux)]
            if both:
                return {**base, "mode": "noop", "reason": "소재와 연출 구조가 이미 지정됨", "cards": [_brief(c) for c in _diverse(both, 1, 3, 3)]}
        briefs, fb_used = _slot_picks(sel, g["route"])
        if briefs:
            return {**base, "mode": "device", "basis": "요청에 소재 있음, 연출 구조 없음", "content": briefs[0]["content"],
                    "cards": briefs, "fallback": briefs[0]["id"], "fallback_used": fb_used,
                    **({"unmatched_axes": ["medium"]} if fb_used else {})}
        base["assumptions"] = base["assumptions"] + ["카드 소재 사전에 말한 장르 값이 없음 → 소재 후보를 새로 제안"]
    fb_used = False
    if g["route"] in MEDIUM_ROUTES:
        matched = [c for c in allc if _route_match(c, g["route"])]
        if matched:
            pool = matched
            if fam is None:
                fam = ROUTE_FAMILY.get(g["route"], fam)
        else:
            fb_used = True
            base["assumptions"] = base["assumptions"] + [f"route {g['route']} 정합 카드 없음 → 구조 차용 후보만 제안(fallback)"]
    reps: dict = {}
    for c in sorted(pool, key=lambda c: -c["score"]):
        reps.setdefault((c["family"], c["content"]), c)
    contents = list(reps.values())
    if fam is None and g["route"] in MEDIUM_ROUTES and not fb_used:
        top = _diverse(contents, 5, per_content=1, per_struct=2)
        if len(top) < 5:  # 구조 다양성 때문에 모자라면 점수순으로 채운다
            top += [c for c in sorted(contents, key=lambda c: -c["score"]) if c not in top][:5 - len(top)]
    elif fam is None:                                           # 형식 불명: 형식별 대표 1장씩 보여 주되 진행은 드라마 1순위
        by = {}
        for c in sorted(native, key=lambda c: -c["score"]):
            by.setdefault(c["family"], c)
        top = sorted(by.values(), key=lambda c: (c["family"] != fam_eff, -c["score"]))
    else:
        top = _diverse(contents, 5, per_content=1, per_struct=2)
    cand = sorted(contents, key=lambda c: -c["score"])[:80]
    scope = "structure_only" if fb_used else "full"
    return {**base, "mode": "suggest", "basis": "요청에 소재·장르 단서 없음",
            "cards": [_brief(c, scope, ["medium"] if fb_used else []) for c in top],
            "fallback": top[0]["id"] if top else None, "fallback_used": fb_used,
            **({"unmatched_axes": ["medium"]} if fb_used else {}),
            "jev_payload": jev_payload(text, cand), **({"jev_family_payload": family_payload(text)} if fam is None else {})}


def decide(answer: dict, threshold: float = 0.6, floor: float = 0.3) -> dict:
    """분류기 choice 답 → 행동. 어떤 경우에도 제작을 막지 않는다(SKILL: 계속할까요? 반복 금지).
    proceed: p>=threshold, 선택 소재로 진행 / proceed_with_alternatives: floor<=p<threshold, 진행하되 차선 2개를 가정과 함께 알림
    fallback: none·p<floor·형식 오류, 규칙 1순위(`fallback`)로 진행."""
    try:
        ch = answer["choice"]; pr = answer.get("probabilities", {}); p = float(pr.get(ch, answer.get("confidence", 0)))
    except (KeyError, TypeError, ValueError, AttributeError):
        return {"action": "fallback", "why": "분류기 답 형식 오류"}
    if ch == NONE_LABEL:
        return {"action": "fallback", "why": "요청에 소재 단서 없음", "p": p}
    if p >= threshold:
        return {"action": "proceed", "content": ch, "p": p}
    if p >= floor:
        alts = [k for k, _ in sorted(pr.items(), key=lambda x: -x[1]) if k not in (ch, NONE_LABEL)][:2]
        return {"action": "proceed_with_alternatives", "content": ch, "alternatives": alts, "p": p}
    return {"action": "fallback", "why": "확신 낮음", "p": p}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=((__doc__ or " ").splitlines() or [""])[0])
    ap.add_argument("request"); ap.add_argument("answer", nargs="?")
    ap.add_argument("--seed", type=int, help="후보 안에서 seed번째를 1순위로(호스트가 같은 답이 반복되지 않게 줄 때). 생략하면 결정적")
    ap.add_argument("--content"); ap.add_argument("--family", choices=FAMILIES); ap.add_argument("--threshold", type=float, default=0.6); ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.request == "decide":
        print(json.dumps(decide(json.loads(a.answer), a.threshold), ensure_ascii=False)); return 0
    r = suggest(a.request, a.content, a.family, seed=a.seed)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=1))
    else:
        print(f"mode={r['mode']} route={r['route']} family={r.get('family', {}).get('value')}")
        for c in r.get("cards", []):
            print(f"  - {c['id']}  {c['title']}")
        if r.get("fallback"):
            print("fallback:", r["fallback"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
