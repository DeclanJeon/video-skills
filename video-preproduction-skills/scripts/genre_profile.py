#!/usr/bin/env python3
"""요청 문장 → 장르 프로필(GPR) → 경로(route)·오버레이·강조 부서 (DES-18).

판정 순서: 정규화 → 별칭 최장일치 → 패턴(길이·화수·화면비·플랫폼·연대) → 충돌 정리 → 파생·기본값 → 검증(taxonomy_v2) → 경로 → 모호성 게이트.
 - 명시값이 파생·기본값보다 우선한다. 모델 판단은 이 도구에 없다(감독이 빈 축만 보완한다).
 - 질문은 경로가 갈릴 때만, 최대 1개.
 - 외부 호출 없음. 사용: genre_profile.py "요청 문장" [--json]
"""
from __future__ import annotations
import argparse, json, re, sys, unicodedata
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import concept_check as cc  # noqa: E402
import taxonomy_v2 as tv  # noqa: E402

REF = Path(__file__).resolve().parent.parent / "concept-benchmark" / "references"
NEG_AFTER = ("말고", "빼고", "제외", "아닌", "아니라", "말구", "없이는")
STYLE_AFTER = ("느낌", "풍", "스타일", "감성", "st", "룩", "look", "분위기", "같은")
CARD = {"genre": 2, "subgenre": 3, "platform": 2, "device": 2}   # 그 밖의 축은 1개. platform 2: 동시 업로드(쇼츠+틱톡)를 조용히 버리지 않는다
MEDIUM_TO_METHOD = {"live_action": "live_action_ai", "anim_2d": "two_d_anim", "anim_3d": "three_d_anim", "comic": "motion_comic_method",
                    "animatic": "live_animatic_method", "stills": "stills_only"}
ANIM_STYLE_MEDIUM = {"stylized_family_3d": "anim_3d", "cel_shaded_3d": "anim_3d", "anthropomorphic_3d": "anim_3d", "painterly_3d": "anim_3d",
                     "glossy_cgi_xianxia": "anim_3d", "noir_3d": "anim_3d", "korean_webtoon_digital": "anim_2d"}
AD_ROUTES = {"R-LIVE", "R-ANIM-2D", "R-ANIM-3D", "R-MOTION-COMIC", "R-HYBRID", "R-NARRATION", "R-MV", "R-STILLS", "R-WEBTOON-SHORTS", "R-ANIMATIC"}  # DES-40: 광고 청사진이 의미 있는 제작 경로
VERTICAL = {"youtube_shorts", "ig_reels", "tiktok"}
EMPHASIS = {"R-ANIM-2D": ["character-designer", "performance-director", "film-editor"], "R-ANIM-3D": ["cinematographer", "lighting-director", "vfx-supervisor"],
            "R-MOTION-COMIC": ["storyboard-artist", "image-prompt-engineer"], "R-MV": ["sound-designer", "film-editor"],
            "R-HYBRID": ["story-writer", "storyboard-artist", "film-editor"],
            "R-LIVE": ["performance-director", "cinematographer"], "R-NARRATION": ["story-writer", "sound-designer"],
            "R-CODE-MOTION": ["story-writer", "film-editor", "sound-designer"],
            "R-WEBTOON-SHORTS": ["storyboard-artist", "story-writer"], "R-ANIMATIC": ["storyboard-artist", "film-editor"], "R-STILLS": ["image-prompt-engineer", "film-editor"],
            "R-BRANDED-SHORTS-EDIT": ["film-editor", "sound-designer", "motion-compositor", "color-finisher"],
            "R-LONG-TO-SHORTS": ["film-editor", "sound-designer", "story-writer", "motion-compositor"],
            "R-DUB-LOCALIZE": ["sound-designer", "film-editor", "production-qa"],
            "R-REVIEW": ["story-writer", "film-editor", "sound-designer", "caption-editor"],
            "R-CAPTION-ONLY": ["caption-editor", "caption-direction"],
            "R-REMIX-SHORTS": ["film-editor", "sound-designer", "caption-editor"]}
GENRE_EMPHASIS = {"horror": ["lighting-director", "sound-designer"], "action": ["cinematographer", "film-editor"], "fantasy": ["production-designer", "vfx-supervisor"],
                  "comedy": ["film-editor", "performance-director"], "romance": ["performance-director", "cinematographer"], "historical": ["costume-designer", "production-designer"]}


# ───────────────────────── 사전 ─────────────────────────
def norm(text: str) -> str:
    return unicodedata.normalize("NFKC", text).lower()


def squash(text: str) -> str:
    return re.sub(r"\s+", "", text)


@lru_cache(maxsize=1)
def lexicon() -> dict:
    data = cc.load_yaml(REF / "genre-aliases.yaml")
    ascii_items, ko_items = [], []
    for axis, vals in data["aliases"].items():
        for vid, aliases in vals.items():
            for a in aliases:
                a = norm(a)
                (ascii_items if a.isascii() else ko_items).append((a, axis, vid))
    ascii_items.sort(key=lambda x: -len(x[0])); ko_items.sort(key=lambda x: -len(squash(x[0])))
    return {"ascii": ascii_items, "ko": ko_items, "implies": data["implies"]}


def find_hits(text: str) -> list[dict]:
    lex = lexicon(); s = norm(text); sp = squash(s)
    hits = []
    mask_sp = [False] * len(sp); mask_s = [False] * len(s)
    for alias, axis, vid in lex["ko"]:                       # 한글·혼합 별칭: 공백 제거 후 부분문자열
        a = squash(alias); start = 0
        while (i := sp.find(a, start)) != -1:
            j = i + len(a)
            if not any(mask_sp[i:j]):
                for k in range(i, j): mask_sp[k] = True
                hits.append({"axis": axis, "value": vid, "alias": alias, "pos": i, "end": j, "space": "sp", "ctx_after": sp[j:j + 6], "ctx_before": sp[max(0, i - 6):i]})
            start = i + 1
    for alias, axis, vid in lex["ascii"]:                    # 순수 영문 별칭: 단어 경계
        pat = r"(?<![a-z0-9])" + r"\s+".join(re.escape(w) for w in alias.split()) + r"(?![a-z0-9])"
        for m in re.finditer(pat, s):
            i, j = m.span()
            if not any(mask_s[i:j]):
                for k in range(i, j): mask_s[k] = True
                hits.append({"axis": axis, "value": vid, "alias": alias, "pos": i, "end": j, "space": "s", "ctx_after": squash(s[j:j + 8])[:6], "ctx_before": s[max(0, i - 8):i]})
    out = []
    for h in hits:
        if any(h["ctx_after"].startswith(n) for n in NEG_AFTER) or re.search(r"(?:^|\s)(?:no|not|without)\s*$", h["ctx_before"]):
            h["negated"] = True
        out.append(h)
    return sorted(out, key=lambda h: (h["space"], h["pos"]))


# ───────────────────────── 패턴 ─────────────────────────
def parse_duration(text: str) -> float | None:
    s = norm(text); total = 0.0; found = False
    if re.search(r"1\s*분\s*미만", s):
        return 59.0
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(시간|hours?|hrs?)", s):
        total += float(m.group(1)) * 3600; found = True
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(분|minutes?|mins?)(?!\s*(?:의|후))", s):
        total += float(m.group(1)) * 60; found = True
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(초|seconds?|secs?)\b", s):
        total += float(m.group(1)); found = True
    return total if found else None


def parse_episodes(text: str) -> int | None:
    s = norm(text)
    m = re.search(r"(\d+)\s*(?:~|-|부터)?\s*(\d+)?\s*(화|부작|ep|episodes?)\b", s)
    if m:
        return int(m.group(2) or m.group(1))
    return None


def _positive(pattern: str, s: str) -> bool:
    """패턴이 부정("말고"·"빼고" 등)이 뒤따르지 않는 곳에서 한 번이라도 맞으면 True."""
    return any(not squash(s[m.end():m.end() + 8]).startswith(NEG_AFTER) for m in re.finditer(pattern, s))


def parse_aspect(text: str) -> str | None:
    s = norm(text)
    # '가로챈'·'가로등' 같은 단어 안의 가로/세로는 화면비가 아니다. 부정("세로 말고")된 표현도 제외한다
    word = r"(?<![가-힣])(?:{})(?:형|로)?(?![가-힣])"
    v, h = _positive(r"9\s*:\s*16|" + word.format("세로"), s), _positive(r"16\s*:\s*9|" + word.format("가로"), s)
    if v and h: return None          # 둘 다 말했다 = 본편/납품이 다르다는 뜻일 수 있어 첫 일치로 정하지 않는다(dual 규칙이 판단)
    if v: return "r9_16"
    if h: return "r16_9"
    if _positive(r"1\s*:\s*1|정사각", s): return "r1_1"
    if re.search(r"4\s*:\s*5", s): return "r4_5"
    return None


def parse_era(text: str, hits: list[dict]) -> tuple[str, str, str, str] | None:
    """연대 표현 → ('style_era'|'era', 값, 근거, 신뢰). 제작 느낌이면 style_era, 이야기 배경이면 era."""
    s = norm(text)
    m = re.search(r"(?<!\d)(19)?(70|80|90)\s*(?:년대|s\b|년대의)|(?<!\d)(20)?(00|10)\s*년대|(?<!\d)(2000|2010)\s*s\b|y2k|와이투케이", s)
    if not m:
        return None
    raw = m.group(0)
    if "y2k" in raw or "와이투케이" in raw:
        decade = "y2k"
    else:
        d = re.search(r"(70|80|90|00|10)", raw).group(1)
        decade = {"70": "1970s", "80": "1980s", "90": "1990s", "00": "2000s", "10": "2010s"}[d]
    window = squash(s[max(0, m.start() - 6): m.end() + 14])
    setting_word = re.search(r"배경|시대극|때를|시절을|set in|속", window)
    style_word = re.search(r"느낌|스타일|감성|풍|룩|look|vibe|분위기", window)     # 명시적 스타일 표지
    weak_style = re.search(r"드라마|영화", window)                                # 약한 단서: 배경 표지가 없을 때만 쓴다
    kind = "era" if (setting_word and not style_word) else "style_era"
    conf = "1.0" if (setting_word or style_word or weak_style) else "0.6"
    country = None
    cultures = {h["value"] for h in hits if h["axis"] == "culture_style" and not h.get("negated")}
    if cultures & {"jp_drama", "jp_trendy", "jp_pure_romance", "jp_school", "jp_asadora"}: country = "jdrama"
    elif cultures & {"us_tv_drama", "us_sitcom", "us_highteen", "us_prestige"}: country = "us_tv"
    elif cultures & {"k_drama", "kr_makjang", "kr_daily", "kr_weekend", "kr_youth", "kr_web_drama"}: country = "kdrama"
    if kind == "style_era":
        if decade == "y2k": return ("style_era", "y2k_web_look", raw, conf)
        if decade in ("1970s", "1980s"): return ("style_era", f"y{decade}_look", raw, conf)
        if decade == "2010s": return ("style_era", "y2010s_kdrama_look", raw, conf)
        c = country or "kdrama"
        return ("style_era", f"y{decade}_{c}_look", raw, conf if country else "0.6")
    era_map = {"1970s": "y1970s", "1980s": "y1980s", "1990s": "y1990s", "2000s": "y2k", "2010s": "y2010s", "y2k": "y2k"}
    return ("era", era_map[decade], raw, conf)


# ───────────────────────── 조립 ─────────────────────────
def build(text: str) -> dict:
    hits = find_hits(text)
    live = [h for h in hits if not h.get("negated")]
    excluded = sorted({(h["axis"], h["value"]) for h in hits if h.get("negated")})
    axes: dict[str, dict] = {}
    notes: list[str] = []

    def put(axis, value, source, conf, evidence):
        slot = axes.setdefault(axis, {"values": [], "source": source, "confidence": conf, "evidence": [], "alternatives": []})
        if value in slot["values"]:
            return
        limit = CARD.get(axis, 1)
        if len(slot["values"]) < limit:
            slot["values"].append(value); slot["evidence"].append(evidence)
            if conf < slot["confidence"]: slot["confidence"] = conf
        else:
            slot["alternatives"].append(value)

    ex = set(excluded)
    # 0) 매체 별칭 뒤에 '느낌/스타일'이 붙은 것은 매체 확정이 아니라 스타일 참조다.
    #    다른 명시 매체(2D·3D·애니매틱 등)가 있으면 스타일로만 쓰고, 없으면 모호성 게이트가 질문한다.
    style_refs = [h for h in live if h["axis"] == "medium_family" and any(h["ctx_after"].startswith(w) for w in STYLE_AFTER)]
    explicit_media = {h["value"] for h in live if h["axis"] == "medium_family" and h not in style_refs}
    if style_refs and explicit_media:
        for h in style_refs:
            live.remove(h)
            if h["value"] == "comic":
                put("anim_style", "korean_webtoon_digital", "explicit", 1.0, f"{h['alias']} 스타일 참조")
        style_refs = []
    # 1) 별칭 적중: 길이(구체성) 우선, 그다음 문장 앞쪽
    for h in sorted([h for h in live if h not in style_refs], key=lambda h: (-len(squash(h["alias"])), h["space"], h["pos"])):
        if (h["axis"], h["value"]) in ex:
            continue
        put(h["axis"], h["value"], "explicit", 1.0, h["alias"])
    # direction.sound 같은 점 축은 direction 하위로 이동
    if "direction.sound" in axes:
        axes.setdefault("direction", {"values": [], "source": "explicit", "confidence": 1.0, "evidence": [], "alternatives": []})
        axes["direction"]["sound"] = axes.pop("direction.sound")["values"][0]
    # 2) 함의
    imp = lexicon()["implies"]
    for axis, slot in list(axes.items()):
        for v in list(slot["values"]):
            for tgt in imp.get(f"{axis}.{v}", []):
                a, i = tgt.split(".")
                if (a, i) in ex:
                    continue
                if a not in axes or (not axes[a]["values"]) or (len(axes[a]["values"]) < CARD.get(a, 1) and i not in axes[a]["values"]):
                    put(a, i, "explicit", 0.9, f"{axis}.{v} 함의")
    # 3) 패턴
    secs = parse_duration(text)
    if secs is not None:
        axes["duration_s"] = {"value": secs, "source": "explicit", "confidence": 1.0, "evidence": ["길이 표현"]}
    eps = parse_episodes(text)
    if eps and "episode_structure" not in axes:
        put("episode_structure", "serial_episode", "explicit", 1.0, f"{eps}화")
    asp = parse_aspect(text)
    if asp:
        put("aspect", asp, "explicit", 1.0, "화면비 표현")
    ko = bool(re.search(r"[가-힣]", text))
    era = parse_era(text, live)
    if era:
        put(era[0], era[1], "explicit" if era[3] == "1.0" else "inferred", float(era[3]), era[2])
    if re.search(r"짜집기|짜깁기|리믹스|핫한\s*주제|트렌드\s*(?:로|를)?\s*쇼츠|remix", norm(text)):
        notes.append("remix_shorts")
    if _positive(r"숏\s*폼|숏\s*드라마|short[\s-]*form", norm(text)):
        notes.append("vertical_hint")
    if re.search(r"하이브리드|hybrid", norm(text)):
        notes.append("hybrid")
    if re.search(r"모션\s*그래픽|리모션|remotion|코드\s*모션|데이터\s*비교\s*영상|인포그래픽\s*(?:롱폼|쇼츠|영상)", norm(text)):
        notes.append("code_motion")
    funnel_text = re.sub(r"(?:롱폼|쇼츠)\s*(?:말고|빼고|제외|말구|없이는?)", " ", norm(text))   # 부정된 쪽은 짝으로 세지 않는다
    if re.search(r"피더\s*쇼츠|관련\s*동영상\s*연결|유입\s*쇼츠|롱폼.{0,12}쇼츠|쇼츠.{0,12}롱폼", funnel_text):
        notes.append("funnel_pair")
    # 3a-1) 완성 영상 + 자막 요청은 제작이 아니라 자막 단독 경로다(PostIntake 없이 4단). 부정 표현은 세지 않는다
    caption_intent = _caption_intent(norm(text))
    if caption_intent in ("file", "strong"):
        notes.append("caption_only")
    elif caption_intent == "bare":
        notes.append("caption_only_probable")
    # 사용자 소유 기존 클립을 브랜드 문법의 쇼츠로 재편집하는 요청은 자막 단독보다 앞서는 별도 route다.
    reqn = norm(text)
    branded_clue = re.search(r"브랜딩|브랜디드|브랜드\s*(?:스타일|편집|쇼츠)|레퍼런스\s*스타일", reqn)
    shorts_clue = re.search(r"쇼츠|shorts|숏폼", reqn)
    edit_clue = re.search(r"재?편집|재가공|변환|만들어|제작|뽑|클리핑|clipping|edit|re-?edit|repurpose", reqn)
    source_clue = (
        VIDEO_FILE.search(reqn)
        or FINISHED_REF.search(reqn)
        or re.search(r"(?:기존|이|내|제)\s*(?:유튜브\s*)?(?:토킹헤드|인터뷰|강의|팟캐스트|롱폼)?\s*(?:영상|클립|파일|팟캐스트|강의)", reqn)
        or re.search(r"\d+\s*(?:시간|분)\s*(?:짜리\s*)?(?:팟캐스트|강의|인터뷰|롱폼)", reqn)
    )
    if source_clue and branded_clue and shorts_clue and edit_clue:
        notes.append("branded_shorts_edit")
    longform_clue = re.search(r"롱폼|원본|강의|인터뷰|팟캐스트|세미나|라이브|longform|podcast|lecture", reqn)
    clip_clue = re.search(r"하이라이트|여러|다중|복수|\d+\s*개|뽑|클리핑|클립\s*후보|다량\s*추출|핵심\s*자동\s*추출|highlight|clipping", reqn)
    if (
        (source_clue and shorts_clue and edit_clue and longform_clue and clip_clue and not branded_clue)
        or (re.search(r"롱투쇼츠|long[\s-]*to[\s-]*shorts", reqn) and not branded_clue)
    ):
        notes.append("longform_to_shorts")
    dubbing_clue = re.search(r"더빙|dub(?:bing)?|음성\s*(?:번역|로컬라이즈|현지화)|보이스\s*(?:번역|로컬)|로컬라이[즈징]|locali[sz]e", reqn)
    target_lang_clue = re.search(r"영어|일본어|중국어|스페인어|한국어|english|japanese|chinese|spanish|korean", reqn)
    if dubbing_clue and target_lang_clue and (source_clue or re.search(r"다국어\s*더빙|로컬라이징|ai\s*보이스\s*더빙", reqn)):
        notes.append("dub_localize")
    if re.search(r"키네틱\s*타이포|kinetic\s*typograph", reqn) and not re.search(r"뮤비|뮤직\s*비디오|리릭\s*비디오|\bmv\b", reqn) and "code_motion" not in notes:
        notes.append("code_motion")
    if re.search(r"스틸\s*이미지\s*(?:전용|로만)|승인된\s*스틸|스틸만으로|사진\s*(?:몇\s*장|만)으로|이미지만으로|정지\s*이미지로만|영상\s*생성\s*없이\s*(?:스틸|이미지|사진)", reqn):
        notes.append("stills_only_hint")
    if re.search(r"나레이션\s*(?:쇼츠|영상|중심|만|으로)|나레만|낭독\s*(?:쇼츠|영상)|목소리만\s*깔", reqn) and not re.search(r"대사|드라마", reqn):
        notes.append("narration_hint")
    if re.search(r"웹툰\s*(?:사연\s*)?쇼츠", reqn):
        notes.append("webtoon_shorts_hint")
    # DES-89: Movie / Anime Review Edit Mode (`R-REVIEW`). Keep `movie_recap` ("영화 요약") on R-NARRATION/R-LIVE cards.
    _ck_vals = set(axes.get("content_kind", {}).get("values", []))
    _ai_gen_override = bool(re.search(r"숏\s*드라마|웹\s*드라마|마이크로\s*드라마|광고|뮤직\s*비디오|뮤비|\bmv\b", reqn))
    _review_explicit = bool(_ck_vals & {"movie_review", "anime_review"}) or bool(
        re.search(
            r"(?:영화|애니|애니메이션|드라마|극장판|작품).{0,20}(?:리뷰|결말\s*해석|떡밥\s*(?:해석|분석)|복선\s*회수|비평)|리뷰\s*(?:모드|영상\s*편집|편집)|movie\s+review|anime\s+review|ending\s+explained",
            reqn,
        )
    )
    if _review_explicit and not _ai_gen_override and not re.search(r"리뷰\s*(?:말고|빼고|제외)", reqn):
        notes.append("review_edit")
        _critique_clue = bool(re.search(r"결말\s*해석|떡밥\s*(?:해석|분석)|복선\s*회수|비평|에세이|해석\s*리뷰|분석\s*리뷰|ending\s+explained", reqn))
        _promo_clue = bool(re.search(r"무스포|스포\s*없|결말\s*미포함|홍보형|유입형|클리프행어", reqn))
        _concept_clue = bool(re.search(r"쉽게\s*설명|배경\s*지식|개념|현실\s*비교|역사\s*배경", reqn))
        if bool(set(axes.get("platform", {}).get("values", [])) & VERTICAL) or "vertical_hint" in notes or (secs is not None and secs <= 95):
            notes.append("review_submode:review_shorts")
            notes.append("review_archetype:kr_shorts_hook_loop")
        elif _promo_clue:
            notes.append("review_submode:review_summary")
            notes.append("review_archetype:kr_promo_cliffhanger")
        elif _concept_clue:
            notes.append("review_submode:review_critique")
            notes.append("review_archetype:kr_concept_explainer")
        elif _critique_clue:
            notes.append("review_submode:review_critique")
            notes.append("review_archetype:kr_ending_thesis")
        else:
            notes.append("review_submode:review_summary")
            notes.append("review_archetype:kr_story_walkthrough")
    # 3a) 국가명과 문화권 별칭의 국가가 다르면 국가명을 따른다("일본 … 청춘 드라마"가 한국 청춘물로 가지 않게)
    country_of = lambda v: ("한국" if v.startswith(("kr_", "k_")) else "일본" if v.startswith("jp_") else "중국" if v.startswith("cn_") else
                            "미국" if v.startswith("us_") else "태국" if v.startswith(("th_", "thai")) else None)
    default_culture = {"한국": "k_drama", "일본": "jp_drama", "중국": "cn_drama", "미국": "us_tv_drama", "태국": "th_lakorn"}
    cur = axes.get("culture_style", {}).get("values", [])
    if cur:
        mention = [w for w in default_culture if w in norm(text)]
        if mention and country_of(cur[0]) and country_of(cur[0]) not in mention:
            axes["culture_style"] = {"values": [default_culture[mention[0]]], "source": "inferred", "confidence": 0.8,
                                     "evidence": [f"국가명 '{mention[0]}'이 별칭({cur[0]})보다 우선"], "alternatives": cur}
    # 3b) 국가명 단독 → 문화권 추정(설명·다큐·브이로그·광고 같은 비드라마 형식에는 적용하지 않는다)
    non_drama = {"explainer", "short_doc", "vlog", "cf", "brand_film", "interview"}
    if "culture_style" not in axes and not (set(axes.get("format", {}).get("values", [])) & non_drama):
        for word, cs in (("한국", "k_drama"), ("일본", "jp_drama"), ("중국", "cn_drama"), ("미국", "us_tv_drama"), ("태국", "th_lakorn"),
                         ("튀르키예", "turkish_melo"), ("터키", "turkish_melo"), ("인도", "bollywood")):
            if word in norm(text):
                put("culture_style", cs, "inferred", 0.7, f"국가명 '{word}'")
                break
    # 4) 플랫폼 보정: '유튜브' 단독 / 인스타 단독
    s = norm(text)
    if "platform" not in axes:
        if re.search(r"유튜브|youtube", s):
            put("platform", "youtube_longform", "inferred", 0.7, "유튜브(쇼츠 표기 없음)")
        elif re.search(r"인스타", s):
            put("platform", "ig_reels", "inferred", 0.6, "인스타")
    # 5) 매체: 모호성(느낌/풍·일반 '애니') 판정
    medium_style_ref = style_refs[0] if style_refs else None
    generic_anim = re.search(r"애니메이션|애니(?!매틱)|animation|anime", s) and "medium_family" not in axes and "anim_style" not in axes
    alts = []
    if medium_style_ref:
        h = medium_style_ref
        alts = ["comic", "anim_2d", "live_action"]
        axes["medium_family"] = {"values": [h["value"]], "source": "inferred", "confidence": 0.4, "evidence": [f"{h['alias']} + 느낌/스타일"], "alternatives": [a for a in alts if a != h["value"]]}
    elif generic_anim:
        if "review_edit" in notes:
            axes["medium_family"] = {"values": ["anim_2d"], "source": "derived", "confidence": 0.8, "evidence": ["리뷰 대상 매체: 애니메이션"], "alternatives": []}
        else:
            axes["medium_family"] = {"values": ["anim_2d"], "source": "inferred", "confidence": 0.5, "evidence": ["애니메이션(2D/3D 미지정)"], "alternatives": ["anim_3d"]}
    # 6) 파생·기본값
    for v in axes.get("anim_style", {}).get("values", []):
        if "medium_family" not in axes and v in ANIM_STYLE_MEDIUM:
            put("medium_family", ANIM_STYLE_MEDIUM[v], "derived", 0.9, f"anim_style={v}")
        elif "medium_family" not in axes:
            put("medium_family", "anim_2d", "derived", 0.8, f"anim_style={v}")
    if "medium_family" not in axes and "production_method" in axes:
        pm = axes["production_method"]["values"][0]
        if pm in tv.METHOD_TO_MEDIUM:
            put("medium_family", tv.METHOD_TO_MEDIUM[pm], "derived", 0.9, f"production_method={pm}")
    fmt_vals = axes.get("format", {}).get("values", [])
    fmt_medium = {"anime_episode": "anim_2d", "webtoon_video": "comic", "animatic": "animatic"}
    if "medium_family" not in axes:
        for f in fmt_vals:
            if f in fmt_medium: put("medium_family", fmt_medium[f], "derived", 0.8, f"format={f}")
    if "medium_family" not in axes:
        put("medium_family", "live_action", "default", 0.6, "매체 표기 없음 → 실사 기본")
    mf = axes["medium_family"]["values"][0]
    s_norm = norm(text)
    if (
        mf == "comic"
        and re.search(r"이미지|사진|\.(?:jpg|jpeg|png|webp)", s_norm)
        and re.search(r"만화|4컷|네컷|웹툰", s_norm)
        and not re.search(r"모션\s*코믹|정지\s*칸|말풍선\s*유지|패럴랙스|슬라이드", s_norm)
    ):
        if re.search(r"3d|애니|애니메이션|카툰|원테이크", s_norm):
            target_mf = "anim_3d" if re.search(r"3d", s_norm) else "anim_2d"
            axes["medium_family"] = {
                "values": [target_mf], "source": "derived", "confidence": 0.85,
                "evidence": ["만화 원작 이미지 + 애니메이션 각색 요청 → 정지 모션코믹 대신 애니메이션 경로"],
                "alternatives": ["comic"],
            }
            mf = target_mf
            notes.append("comic_source_animation_adaptation")
        else:
            notes.append("comic_source_ambiguous")
    if "production_method" not in axes:
        put("production_method", MEDIUM_TO_METHOD.get(mf, "live_action_ai"), "default", 0.6, f"medium_family={mf} 기본")
    # 웹툰 영상은 정의상 세로 패널 조립(DES-18 R-WEBTOON-SHORTS) → 화면비 미명시면 9:16. '웹툰 쇼츠' 별칭은 쇼츠 플랫폼도 함의한다
    if "webtoon_video" in axes.get("format", {}).get("values", []):
        if "aspect" not in axes:
            put("aspect", "r9_16", "derived", 0.9, "format=webtoon_video")
        if any(h["axis"] == "format" and h["value"] == "webtoon_video" and "쇼츠" in h["alias"] for h in live) and \
                (("platform" not in axes) or axes["platform"]["source"] == "inferred"):
            axes.pop("platform", None)                       # '유튜브' 단독 추정(longform)보다 '웹툰 쇼츠' 별칭이 구체적이다
            put("platform", "youtube_shorts", "inferred", 0.8, "웹툰 쇼츠 별칭")
    plat = axes.get("platform", {}).get("values", [None])[0]
    if "aspect" not in axes:
        put("aspect", "r9_16" if plat in VERTICAL else "r16_9", "default", 0.6, "플랫폼 기본")
    if secs is not None:
        axes["length_class"] = {"values": [tv.length_class(secs)], "source": "derived", "confidence": 1.0, "evidence": [f"{secs:g}초"]}
    if "platform" not in axes:
        put("platform", "none", "default", 0.6, "플랫폼 표기 없음")
    # 유튜브 단독 + 짧은 길이 → 쇼츠 후보(길이 충돌은 게이트가 처리)
    if "format" not in axes:
        lc = axes.get("length_class", {}).get("values", [None])[0]
        if "code_motion" in notes: put("format", "explainer", "inferred", 0.8, "모션그래픽/리모션 요청 → explainer")
        elif "competence_pov" in axes.get("subgenre", {}).get("values", []): put("format", "vlog", "inferred", 0.7, "competence_pov → 1인칭 기록형")
        elif lc == "feature": put("format", "feature_film", "default", 0.4, "형식 표기 없음 → 길이·플랫폼으로 추정")
        elif plat in VERTICAL or lc in ("micro_ep",) and axes["aspect"]["values"][0] == "r9_16": put("format", "micro_drama" if lc in ("micro_ep", "clip") else "short_drama", "default", 0.4, "형식 표기 없음 → 길이·플랫폼으로 추정")
        elif lc in ("short_ep", "mid_ep"): put("format", "web_drama", "default", 0.4, "형식 표기 없음 → 길이·플랫폼으로 추정")
        elif lc == "long_ep": put("format", "short_film", "default", 0.4, "형식 표기 없음 → 길이·플랫폼으로 추정")
        else: put("format", "short_drama", "default", 0.4, "형식 표기 없음 → 길이·플랫폼으로 추정")
    # 7) 검증
    sel = {k: (v["values"] if k in CARD else v["values"][0]) for k, v in axes.items()
           if isinstance(v, dict) and v.get("values") and k not in ("duration_s", "length_class")}
    if secs is not None:
        sel["duration_custom_s"] = secs
    if "direction" in axes and "sound" in axes["direction"]:
        sel["direction"] = {"sound": axes["direction"]["sound"]}
    report = tv.check(sel)
    issues = [i for i in report["compatibility"]]
    gpr = {"request": text, "axes": axes, "excluded": [list(x) for x in excluded], "notes": notes,
           "concept_check": {"blocking": report["blocking"], "issues": [{"rule": i["rule"], "severity": i["severity"]} for i in issues],
                             "unknown_values": report["unknown_values"]}}
    gpr.update(decide(gpr))
    apply_delivery(gpr)
    return gpr


# ───────────────────────── 세로 납품 (DES-18 §delivery) ─────────────────────────
LETTERBOX_ROUTES = {"R-LIVE", "R-HYBRID", "R-ANIM-2D", "R-ANIM-3D", "R-MV"}   # 16:9로 생성하는 경로. 세로 명시가 없으면 레터박스가 기본
NATIVE_VERTICAL_ROUTES = {
    "R-WEBTOON-SHORTS", "R-MOTION-COMIC", "R-ANIMATIC", "R-STILLS",
    "R-NARRATION", "R-CODE-MOTION", "R-REMIX-SHORTS",
    "R-BRANDED-SHORTS-EDIT", "R-LONG-TO-SHORTS", "R-DUB-LOCALIZE",
    "R-REVIEW", "R-CAPTION-ONLY",
}
LETTERBOX_NOTICE = "delivery: 16:9로 생성하고 9:16 캔버스에 레터박스로 납품합니다(세로 네이티브가 필요하면 말씀해 주세요)"


def _set_aspect(g: dict, value: str, why: str) -> None:
    """생성 화면비를 바꾸고, 바뀌기 전 값을 말하던 `aspect:` 가정 문구를 제거해 사용자에게 모순된 안내가 나가지 않게 한다."""
    g["axes"]["aspect"] = {"values": [value], "source": "derived", "confidence": 0.7, "evidence": [why], "alternatives": []}
    g["assumptions"] = [a for a in g["assumptions"] if not a.startswith("aspect:")]


def apply_delivery(g: dict) -> None:
    """GPR 최상위 `delivery` 블록을 채운다. `aspect`는 생성 화면비이며, 명시된 화면비는 절대 덮어쓰지 않는다."""
    axes = g["axes"]; asp = axes.get("aspect", {}); aspect = (asp.get("values") or [None])[0]
    explicit = asp.get("source") == "explicit"
    plats = set(axes.get("platform", {}).get("values", []))
    vertical_signal = bool(plats & VERTICAL) or "vertical_hint" in g["notes"]
    delivery: dict = {"delivery_aspect": None, "vertical_mode": None}
    if explicit and aspect == "r9_16":
        delivery = {"delivery_aspect": "r9_16", "vertical_mode": "native_9x16"}
    elif {"youtube_longform", "youtube_shorts"} <= plats or "funnel_pair" in g["notes"]:
        delivery = {"delivery_aspect": ["r16_9", "r9_16"], "vertical_mode": "dual"}
        if not explicit and aspect != "r16_9":
            _set_aspect(g, "r16_9", "dual: 본편 16:9 생성(피더 쇼츠는 9:16 독립 연출)")
    elif g["route"] in NATIVE_VERTICAL_ROUTES and (aspect == "r9_16" or (vertical_signal and not explicit)):
        delivery = {"delivery_aspect": "r9_16", "vertical_mode": "native_9x16"}
        if aspect != "r9_16":
            _set_aspect(g, "r9_16", "패널 조립형 경로 + 세로 단서 → 9:16 네이티브")
    elif g["route"] in LETTERBOX_ROUTES and vertical_signal and not explicit:
        delivery = {"delivery_aspect": "r9_16", "vertical_mode": "letterbox_16x9"}
        if aspect != "r16_9":
            _set_aspect(g, "r16_9", "letterbox_16x9: 생성 16:9, 납품 9:16")
        g["assumptions"].append(LETTERBOX_NOTICE)
    g["delivery"] = delivery


# ───────────────────────── 경로·게이트 ─────────────────────────
def val(g: dict, axis: str):
    v = g["axes"].get(axis, {}).get("values")
    return v[0] if v else None


VIDEO_FILE = re.compile(r"[\w./-]+\.(?:mp4|mov|mkv|webm)")
CAPTION_WORD = re.compile(r"자막|캡션|subtitle|caption|번인|burn[\s-]*in")
CAPTION_BAN = re.compile(r"자막\s*(?:은|는|만)?\s*(?:없|빼|제외|말고|지우|삭제)|no\s+subtitles?|without\s+(?:any\s+)?(?:subtitles?|captions?)")


def _finished_caption(normalized: str, without_funnel: str) -> bool:
    """실재 영상 경로 + 자막 요청. 부정 표현은 제외하고, 확장자 없는 경로는 영상으로 세지 않는다."""
    if not VIDEO_FILE.search(normalized):
        return False
    body = CAPTION_BAN.sub(" ", normalized)
    return bool(CAPTION_WORD.search(body)) and not CAPTION_BAN.search(normalized)


FINISHED_REF = re.compile(r"이\s*(?:영상|클립|파일)|완성\s*(?:된|본)|기존\s*(?:영상|클립)|(?:내|제)\s*영상")
CAPTION_ONLY_CLUE = re.compile(r"자막\s*만|caption[\s-]*only|subtitles?\s*only")
VIDEO_CREATE = re.compile(r"만들|제작|생성|촬영|찍어|creat|make|produc|generat")
POST_EDIT = re.compile(r"편집|재가공|믹싱|컬러|색\s*보정")
CAPTION_DIRECTED_VERB = re.compile(r"자막\s*(?:을|를|만)?\s*(?:만들|제작|생성|편집|보정|믹싱)")


def _caption_intent(normalized: str) -> str:
    """자막 요청의 의도를 단계로 나눈다.

    none   — 자막 언급이 없거나 부정이거나, 새 영상 제작/편집의 일부로만 보임.
    file   — 실재 영상 파일 경로가 명시됨(가장 강한 신호).
    strong — 파일은 없지만 완성 영상 참조("이 영상", "완성본")나 "자막만" 단서가 있음.
    bare   — 파일·참조 없이 자막 작업만 말함. 경로는 caption-only로 추정하되 한 번 묻는다.
    """
    if CAPTION_BAN.search(normalized) or not CAPTION_WORD.search(normalized):
        return "none"
    if VIDEO_FILE.search(normalized):
        return "file"
    body = CAPTION_DIRECTED_VERB.sub(" ", normalized)   # 자막 자체를 만드는 표현은 영상 제작 의도가 아니다
    if VIDEO_CREATE.search(body) or POST_EDIT.search(body):
        return "none"
    if FINISHED_REF.search(normalized) or CAPTION_ONLY_CLUE.search(normalized):
        return "strong"
    return "bare"


def route_of(g: dict, medium: str | None = None) -> str:
    notes = g["notes"]; mf = medium or val(g, "medium_family"); pm = val(g, "production_method"); fmt = val(g, "format")
    sound = g["axes"].get("direction", {}).get("sound")
    if "dub_localize" in notes: return "R-DUB-LOCALIZE"
    if "branded_shorts_edit" in notes: return "R-BRANDED-SHORTS-EDIT"   # 기존 클립 재편집은 caption-only보다 먼저다
    if "longform_to_shorts" in notes: return "R-LONG-TO-SHORTS"
    if "caption_only" in notes: return "R-CAPTION-ONLY"   # 명시적 완성 영상+자막은 다른 경로보다 먼저다
    if "review_edit" in notes: return "R-REVIEW"          # DES-89: 영화·애니 리뷰/해석 편집은 AI 생성보다 먼저다
    if "remix_shorts" in notes: return "R-REMIX-SHORTS"
    if "hybrid" in notes: return "R-HYBRID"
    if "code_motion" in notes: return "R-CODE-MOTION"
    if "caption_only_probable" in notes: return "R-CAPTION-ONLY"
    if "webtoon_shorts_hint" in notes: return "R-WEBTOON-SHORTS"
    if "stills_only_hint" in notes: return "R-STILLS"
    if mf == "animatic" or pm == "live_animatic_method": return "R-ANIMATIC"
    if pm == "stills_only" or mf == "stills": return "R-WEBTOON-SHORTS" if fmt == "webtoon_video" else "R-STILLS"
    if fmt == "webtoon_video": return "R-WEBTOON-SHORTS"
    if mf == "comic": return "R-MOTION-COMIC"
    if mf == "anim_2d": return "R-ANIM-2D"
    if mf == "anim_3d": return "R-ANIM-3D"
    if fmt == "music_video" or sound == "music_driven": return "R-MV"
    if fmt in ("explainer", "short_doc") or sound == "narration_driven" or "narration_hint" in notes: return "R-NARRATION"
    return "R-LIVE"


# 신규 경로의 전용 계약 문서와 상태. status가 implemented가 아니면 medium_gap=true 로 나간다.
ROUTE_REGISTRY = Path(__file__).resolve().parents[2] / "references" / "route-registry.json"
ROUTE_CONTRACT = {rid: (e["contract_doc"], e["status"]) for rid, e in json.loads(ROUTE_REGISTRY.read_text(encoding="utf-8"))["routes"].items() if e.get("contract_doc")}
EFFECT = {"live_action": "실사 AI 영상 — 촬영·조명·연기 중심", "anim_2d": "2D 애니 — 모델 시트·작화 타이밍 중심", "anim_3d": "3D 애니 — 프리비즈·룩데브 중심",
          "comic": "만화/모션코믹 — 칸 연출·말풍선 중심"}


def decide(g: dict) -> dict:
    route = route_of(g)
    overlays = []
    plat = val(g, "platform"); lc = val(g, "length_class")
    if plat and plat != "none": overlays.append(f"O-PLATFORM:{plat}")
    if lc: overlays.append(f"O-LENGTH:{lc}")
    pv_all = set(g["axes"].get("platform", {}).get("values", []))
    if "funnel_pair" in g["notes"] or {"youtube_longform", "youtube_shorts"}.issubset(pv_all):
        overlays.append("O-FUNNEL-PAIR")
    if val(g, "episode_structure") in ("serial_episode", "compilation"): overlays.append("O-SERIAL")
    if g["axes"].get("direction", {}).get("sound") == "silent": overlays.append("O-SILENT")
    genres = g["axes"].get("genre", {}).get("values", []); subs = g["axes"].get("subgenre", {}).get("values", [])
    if "action" in genres or {"murim", "superhero", "hero", "heist"} & set(subs): overlays.append("O-ACTION")
    se = val(g, "style_era")
    if se: overlays.append(f"O-STYLE-ERA:{se}")
    fmts = set(g["axes"].get("format", {}).get("values", []))
    req_norm = norm(g.get("request", ""))
    if "competence_pov" in subs or (
        ("pov_story" in subs or re.search(r"1인칭", req_norm))
        and re.search(r"고인물|알바|숙련|작업|타이쿤|반\s*-?\s*광고|안티\s*광고", req_norm)
    ):
        overlays.append("O-POV-MASTERY")
    if "anti_ad_pov" in subs or (
        bool(fmts & {"cf", "brand_film"})
        and ("competence_pov" in subs or re.search(r"반\s*-?\s*광고|안티\s*광고|광고\s*같지\s*않|날것|anti[\s-]*ad", req_norm))
    ):
        overlays.append("O-ANTI-AD")
    va = set(g["axes"].get("visual_aesthetic", {}).get("values", []))
    has_era = bool(g["axes"].get("era", {}).get("values"))
    if "historical_biography" in subs or (
        ("historical" in genres or has_era)
        and ("east_asian_ink_wash" in va or re.search(r"그림\s*동화|동화|수묵|담채|인물|위인|전기|스토리텔링", req_norm))
    ):
        overlays.append("O-HIST-STORYBOOK")
    is_ad = "cf" in fmts and route in AD_ROUTES
    if is_ad:
        overlays.append("O-AD")
    emphasis = list(EMPHASIS.get(route, []))
    for gn in genres:
        for d in GENRE_EMPHASIS.get(gn, []):
            if d not in emphasis: emphasis.append(d)
    if "O-POV-MASTERY" in overlays or "O-ANTI-AD" in overlays:
        for d in ("cinematographer", "production-designer", "sound-designer", "film-editor"):
            if d not in emphasis: emphasis.append(d)
    if "O-HIST-STORYBOOK" in overlays:
        for d in ("production-designer", "costume-designer", "cinematographer", "story-writer", "sound-designer", "film-editor"):
            if d not in emphasis: emphasis.append(d)
    if is_ad:
        for d in ("story-writer", "cinematographer", "film-editor"):
            if d not in emphasis: emphasis.append(d)
    # 모호성 게이트: 경로가 갈릴 때만, 질문은 1개
    question = None
    mslot = g["axes"].get("medium_family", {})
    if mslot.get("source") == "inferred" and mslot.get("confidence", 1) < 0.6:
        cands = [mslot["values"][0]] + mslot.get("alternatives", [])
        if len({route_of(g, c) for c in cands}) > 1:
            question = {"axis": "medium_family", "options": [{"value": c, "effect": EFFECT.get(c, c)} for c in cands], "recommended": mslot["values"][0]}
    if question is None and "comic_source_ambiguous" in g["notes"]:
        question = {"axis": "medium_family",
                    "options": [{"value": "anim_2d", "effect": "만화 원작을 풀프레임 애니메이션(15초 원테이크·네이티브 대사 우선)으로 각색한다"},
                                {"value": "anim_3d", "effect": "만화 원작을 3D 카툰 애니메이션(15초 원테이크·네이티브 대사 우선)으로 각색한다"},
                                {"value": "comic", "effect": "원본 컷 구도와 말풍선 여백을 유지하는 모션코믹(DES-25)으로 만든다"}],
                    "recommended": "anim_2d"}
    if question is None and "caption_only_probable" in g["notes"]:
        question = {"axis": "caption_scope",
                    "options": [{"value": "caption_only", "effect": "완성 영상에 자막만 입히는 자막 전용 경로(DES-34)로 진행한다"},
                                {"value": "production", "effect": "새 영상을 제작하고 자막은 납품 단계에서 입힌다"}],
                    "recommended": "caption_only"}
    if question is None and "C-PLAT-02" in g["concept_check"]["blocking"]:
        question = {"axis": "platform", "options": [{"value": "youtube_shorts", "effect": "길이를 3분 이내로 줄인다"},
                                                    {"value": "youtube_longform", "effect": "길이를 유지하고 롱폼 플랫폼으로 바꾼다"}], "recommended": "youtube_longform"}
    # 동화·신화·전래·그림동화 계열은 화풍/기법이 미지정일 때 진입 단계에서 선택지를 제시한다.
    is_storybook_topic = bool(set(subs) & {"fairy_tale", "folktale", "mythology", "historical_biography"}) or bool(
        re.search(r"그림\s*동화|전래\s*동화|동화|신화|설화|우화|옛이야기", req_norm)
    )
    has_explicit_style = bool(va) or mslot.get("source") == "explicit" or "O-HIST-STORYBOOK" in overlays or route != "R-LIVE"
    if question is None and is_storybook_topic and not has_explicit_style:
        question = {
            "axis": "storybook_style",
            "options": [
                {"value": "historical_storybook", "effect": "수묵담채 그림동화 I2V(O-HIST-STORYBOOK / DES-33: 90% 저채도 한지·먹 톤 + 4색 포인트, 인카메라 심리스 전환, 차분한 낭독, 9:16 네이티브)"},
                {"value": "anim_2d", "effect": "2D 애니메이션(R-ANIM-2D: 풀프레임 2D 애니메이션 스타일)"},
                {"value": "hybrid_still_i2v", "effect": "하이브리드 스틸+I2V(R-HYBRID / DES-16: 핵심 컷만 영상 생성 + 서사 컷 스틸 모션)"},
                {"value": "live_action", "effect": "실사 드라마(R-LIVE: 일반 실사 AI 영상)"},
            ],
            "recommended": "historical_storybook",
        }
    assumptions = [f"{k}: {v['values'][0]} ({v['source']}, {v['evidence'][0] if v.get('evidence') else ''})"
                   for k, v in g["axes"].items() if isinstance(v, dict) and v.get("values") and v["source"] in ("inferred", "default")]
    pv = g["axes"].get("platform", {}).get("values", [])
    if len(pv) > 1:
        assumptions.append(f"platform: {', '.join(pv)} 동시 언급 → 두 플랫폼의 지시를 모두 적용하고 길이·화면비는 첫 항목({pv[0]}) 기준으로 잡는다")
    doc, status = ROUTE_CONTRACT.get(route, (None, None))
    contract = {"doc": doc, "status": status} if doc else None
    out = {"route": route, "overlays": overlays, "emphasis": emphasis, "question": question, "assumptions": assumptions,
           "contract": contract, "medium_gap": bool(contract and contract["status"] != "implemented")}
    if is_ad:  # DES-40: 광고 아키타입 후보(결정적 규칙, 선택은 감독)
        import ad_archetype  # noqa: PLC0415
        ck = (g["axes"].get("content_kind", {}).get("values") or [None])[0]
        out["ad_archetypes"] = ad_archetype.recommend(ck, g["axes"].get("device", {}).get("values", []), g.get("request", ""))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=((__doc__ or " ").splitlines() or [""])[0])
    ap.add_argument("request"); ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    g = build(a.request)
    if a.json:
        print(json.dumps(g, ensure_ascii=False, indent=1))
    else:
        print(f"경로: {g['route']}  오버레이: {' '.join(g['overlays']) or '-'}")
        for k, v in g["axes"].items():
            if isinstance(v, dict) and v.get("values"):
                print(f"  {k:18} {','.join(v['values']):32} [{v['source']} {v['confidence']}]")
        if g.get("delivery", {}).get("vertical_mode"):
            print(f"  delivery           {g['delivery']['delivery_aspect']} / {g['delivery']['vertical_mode']}")
        if g.get("ad_archetypes"):
            print("  광고 아키타입 후보: " + ", ".join(f"{x['id']} {x['name']}" for x in g["ad_archetypes"]))
        if g["question"]:
            print("질문:", json.dumps(g["question"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
