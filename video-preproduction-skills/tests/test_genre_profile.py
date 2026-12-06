"""장르 프로필 판정(M2): 골든셋 + 단위 시험. 골든 기대값은 도구 출력이 아니라 요청의 의도에서 먼저 적었다."""
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import concept_check as cc  # noqa: E402
import genre_profile as gp  # noqa: E402
import taxonomy_v2 as tv  # noqa: E402

# (요청, route, 축 기대{축:값 또는 [값…]}, 질문 축|None, 오버레이 포함)
GOLD = [
 ("로판 웹드라마 1화 유튜브 롱폼 12분 2000년대 한드 느낌으로", "R-LIVE", {"platform": "youtube_longform", "length_class": "short_ep", "romance_concept": "romance_fantasy", "style_era": "y2000s_kdrama_look", "episode_structure": "serial_episode", "format": "web_drama"}, None, ["O-SERIAL"]),
 # DES-18 D2: 드라마 쇼츠는 16:9 생성 + 9:16 레터박스 납품(2026-12-02 설계)
 ("틱톡용 15초 로맨스 쇼츠", "R-LIVE", {"platform": "tiktok", "length_class": "clip", "aspect": "r16_9", "genre": ["romance"]}, None, []),
 ("유튜브 쇼츠 60초 호러 숏드라마", "R-LIVE", {"platform": "youtube_shorts", "length_class": "micro_ep", "genre": ["horror"], "format": "short_drama"}, None, []),
 ("인스타 릴스 30초 코미디 콩트", "R-LIVE", {"platform": "ig_reels", "format": "sketch_comedy", "genre": ["comedy"]}, None, []),
 ("3D 애니메이션 3분 단편", "R-ANIM-3D", {"medium_family": "anim_3d", "format": "short_film", "length_class": "micro_ep"}, None, []),
 ("2D 애니메이션 판타지 5분", "R-ANIM-2D", {"medium_family": "anim_2d", "genre": ["fantasy"]}, None, []),
 ("웹툰 영상 9:16 사연 쇼츠", "R-WEBTOON-SHORTS", {"format": "webtoon_video", "aspect": "r9_16"}, None, []),
 ("모션코믹 로맨스 1분", "R-MOTION-COMIC", {"production_method": "motion_comic_method", "medium_family": "comic", "genre": ["romance"]}, None, []),
 ("만화 느낌 로판 영상", None, {"romance_concept": "romance_fantasy"}, "medium_family", []),
 ("무성 애니매틱 곤 스타일 애니메이션", "R-ANIMATIC", {"medium_family": "animatic"}, None, []),
 ("대사 없이 2분 감성 영상", "R-LIVE", {"length_class": "micro_ep"}, None, ["O-SILENT"]),
 ("시네마틱 영화 예고편 90초", "R-LIVE", {"format": "trailer_teaser", "length_class": "micro_ep"}, None, []),
 ("시네마틱 단편영화 15분 SF", "R-LIVE", {"format": "short_film", "genre": ["sf"], "length_class": "short_ep"}, None, []),
 ("90년대 한국 드라마 스타일 멜로 5분", "R-LIVE", {"style_era": "y1990s_kdrama_look", "genre": ["melodrama"], "culture_style": "k_drama"}, None, []),
 ("00년대 일드 느낌 청춘 로맨스", "R-LIVE", {"style_era": "y2000s_jdrama_look", "culture_style": "jp_drama", "genre": ["romance"]}, None, []),
 ("미드 시트콤 스타일 코미디 3분", "R-LIVE", {"culture_style": "us_sitcom", "genre": ["comedy"]}, None, []),
 ("재벌 로맨스 숏드라마 1~50화 세로", "R-LIVE", {"subgenre": ["ceo_romance"], "format": "short_drama", "episode_structure": "serial_episode", "aspect": "r9_16"}, None, ["O-SERIAL"]),
 ("회귀물 판타지 마이크로드라마 2분", "R-LIVE", {"subgenre": ["regression"], "format": "micro_drama", "length_class": "micro_ep"}, None, []),
 ("사내연애 숏드라마 릴스용 45초", "R-LIVE", {"subgenre": ["office_romance"], "platform": "ig_reels", "length_class": "micro_ep"}, None, []),
 ("악녀 빙의 로판 유튜브 몰아보기 30분", "R-LIVE", {"subgenre": ["villainess_possession"], "episode_structure": "compilation", "length_class": "mid_ep", "platform": "youtube_longform"}, None, ["O-SERIAL"]),
 ("복수극 사이다 숏드라마 쇼츠", "R-LIVE", {"subgenre": ["revenge_betrayal"], "story_nature": "cider", "platform": "youtube_shorts"}, None, []),
 ("미스터리 스릴러 단편 20분 영화제 출품", "R-LIVE", {"platform": "festival_short", "genre": ["mystery", "thriller"], "length_class": "mid_ep"}, None, []),
 ("뮤직비디오 3분 몽환적인 느낌", "R-MV", {"format": "music_video", "length_class": "micro_ep"}, None, []),
 ("설명 영상 5분 AI 역사", "R-NARRATION", {"format": "explainer", "length_class": "short_ep"}, None, []),
 ("다큐멘터리 20분", "R-NARRATION", {"format": "short_doc", "length_class": "mid_ep"}, None, []),
 ("브이로그 영상 10분 유튜브", "R-LIVE", {"format": "vlog", "platform": "youtube_longform"}, None, []),
 ("광고 영상 15초 릴스", "R-LIVE", {"format": "cf", "platform": "ig_reels", "length_class": "clip"}, None, []),
 ("스틸 사진으로 만든 사연 영상 3분", "R-STILLS", {"medium_family": "stills"}, None, []),
 ("짜집기 쇼츠 핫한 주제로 만들어줘", "R-REMIX-SHORTS", {}, None, []),
 ("하이브리드 AI 드라마 8분 핵심컷만 영상", "R-HYBRID", {}, None, []),
 ("넷플릭스식 8부작 미니시리즈 시즌1", "R-LIVE", {"platform": "ott_series_style", "format": "miniseries", "episode_structure": "serial_episode"}, None, ["O-SERIAL"]),
 ("소년만화풍 액션 2D 애니 2분", "R-ANIM-2D", {"anim_style": "shonen_action", "genre": ["action"], "medium_family": "anim_2d"}, None, ["O-ACTION"]),
 ("지브리 느낌 힐링 애니 4분", "R-ANIM-2D", {"anim_style": ("hand_painted_pastoral", "iyashikei_soft"), "medium_family": "anim_2d"}, None, []),
 ("픽사풍 3D 가족 모험 5분", "R-ANIM-3D", {"anim_style": "stylized_family_3d", "medium_family": "anim_3d", "genre": ["family", "adventure"]}, None, []),
 ("좀비 서바이벌 호러 10분", "R-LIVE", {"subgenre": ["zombie", "survival"], "genre": ["horror"]}, None, []),
 ("공포 괴담 쇼츠 60초 파운드 푸티지", "R-LIVE", {"subgenre": ["urban_legend_horror", "found_footage_horror"], "platform": "youtube_shorts"}, None, []),
 ("액션 무협 영화 같은 5분 영상", "R-LIVE", {"genre": ["action"], "subgenre": ["murim"]}, None, ["O-ACTION"]),
 ("법정 드라마 반전 10분", "R-LIVE", {"genre": ["legal"]}, None, []),
 ("의학 드라마 에피소드 20분 한국", "R-LIVE", {"genre": ["medical"], "culture_style": "k_drama", "length_class": "mid_ep"}, None, []),
 ("사극 로맨스 궁중암투 숏폼 90초", "R-LIVE", {"subgenre": ["historical_romance", "palace_intrigue"], "length_class": "micro_ep"}, None, []),
 ("여성향 현대 로맨스 틱톡 1분", "R-LIVE", {"target_orientation": "female_oriented", "subgenre": ["contemporary_romance"], "platform": "tiktok"}, None, []),
 ("남성향 헌터물 액션 숏드라마 쇼츠", "R-LIVE", {"target_orientation": "male_oriented", "subgenre": ["hunter_raid"], "platform": "youtube_shorts"}, None, []),
 ("호러 말고 스릴러로 쇼츠 40초", "R-LIVE", {"genre": ["thriller"]}, None, []),
 ("코믹한 로맨스 말고 진지한 멜로 3분", "R-LIVE", {"genre": ["melodrama"]}, None, []),
 ("로코 릴스 30초", "R-LIVE", {"subgenre": ["romcom"], "platform": "ig_reels"}, None, []),
 ("가족 드라마 주말드라마 느낌 20분", "R-LIVE", {"genre": ["family"], "culture_style": "kr_weekend"}, None, []),
 ("캠퍼스 로맨스 웹드라마 8분", "R-LIVE", {"subgenre": ["campus_romance"], "format": "web_drama", "length_class": "short_ep"}, None, []),
 ("장편 영화 판타지 90분", "R-LIVE", {"format": "feature_film", "genre": ["fantasy"], "length_class": "feature"}, None, []),
 ("예고편 30초 호러 영화", "R-LIVE", {"format": "trailer_teaser", "genre": ["horror"]}, None, []),
 ("AI 드라마 연재 매일 1화 2분 틱톡", "R-LIVE", {"format": "ai_drama_series", "episode_structure": "serial_episode", "platform": "tiktok", "length_class": "micro_ep"}, None, ["O-SERIAL"]),
 ("대표님 비서 로맨스 쇼츠 1분 세로", "R-LIVE", {"subgenre": ["ceo_romance"], "platform": "youtube_shorts", "aspect": "r9_16"}, None, []),
 ("중드 스타일 선협 드라마 6분", "R-LIVE", {"culture_style": ("cn_xianxia", "cn_drama")}, None, []),
 ("태국 라콘 스타일 복수극 5분", "R-LIVE", {"culture_style": "th_lakorn", "subgenre": ["revenge_betrayal"]}, None, []),
 ("튀르키예 드라마 느낌 막장 3분", "R-LIVE", {"culture_style": "turkish_melo"}, None, []),
 ("웹툰 스타일 2D 로맨스 애니메이션 4분", "R-ANIM-2D", {"anim_style": "korean_webtoon_digital", "medium_family": "anim_2d", "genre": ["romance"]}, None, []),
 ("만화 1분", "R-MOTION-COMIC", {"medium_family": "comic"}, None, []),
 ("3분 영상 만들어줘", "R-LIVE", {"length_class": "micro_ep", "medium_family": "live_action"}, None, []),
 ("스틱맨 콩트 2분", "R-ANIM-2D", {"production_method": "stickman_method", "format": "sketch_comedy"}, None, []),
 ("유튜브 쇼츠 10분짜리 드라마", None, {"platform": "youtube_shorts"}, "platform", []),
 ("애니메이션 3분 판타지", None, {"genre": ["fantasy"]}, "medium_family", []),
 ("웹툰 느낌 로판 영상", None, {}, "medium_family", []),
 ("1990년대를 배경으로 한 공포 영화 10분", "R-LIVE", {"era": "y1990s", "genre": ["horror"]}, None, []),
 ("일본 학원 청춘 드라마 느낌 로맨스 4분", "R-LIVE", {"culture_style": ("jp_drama", "jp_school"), "genre": ["romance"]}, None, []),      # 홀드아웃 실패 → 회귀 편입
 ("사진 여러 장으로 만드는 추모 영상 2분", "R-STILLS", {"medium_family": "stills"}, None, []),                                         # 홀드아웃 실패 → 회귀 편입
 ("영어 자막 없는 호러 클립 쇼츠", "R-LIVE", {"genre": ["horror"], "platform": "youtube_shorts"}, None, []),
]


def check_case(req, route, axes, question, overlays):
    g = gp.build(req)
    errs = []
    if route and g["route"] != route:
        errs.append(f"route {g['route']} != {route}")
    for axis, want in axes.items():
        slot = g["axes"].get(axis, {})
        got = slot.get("values")
        if isinstance(want, list):
            if not got or not set(want) <= set(got):
                errs.append(f"{axis} {got} ⊉ {want}")
        elif isinstance(want, tuple):                       # 허용 값 중 하나(더 구체적인 값도 정답)
            if not got or got[0] not in want:
                errs.append(f"{axis} {got} ∉ {want}")
        elif not got or got[0] != want:
            errs.append(f"{axis} {got} != {want}")
    got_q = g["question"]["axis"] if g["question"] else None
    if got_q != question:
        errs.append(f"question {got_q} != {question}")
    for o in overlays:
        if o not in g["overlays"]:
            errs.append(f"overlay {o} 없음")
    return g, errs


def test_golden_set_size():
    assert len(GOLD) >= 60


def test_golden_accuracy():
    fails = {}
    for case in GOLD:
        _, errs = check_case(*case)
        if errs:
            fails[case[0]] = errs
    ok = len(GOLD) - len(fails)
    msg = "\n".join(f"- {k}: {v}" for k, v in fails.items())
    assert ok / len(GOLD) >= 0.90, f"정확도 {ok}/{len(GOLD)}\n{msg}"
    assert not fails, f"실패 {len(fails)}건:\n{msg}"


def test_route_accuracy_on_route_deciding_cases():
    routed = [c for c in GOLD if c[1]]
    bad = [(c[0], gp.build(c[0])["route"], c[1]) for c in routed if gp.build(c[0])["route"] != c[1]]
    assert len(bad) / len(routed) <= 0.05, bad


# ───── 단위 ─────
def test_alias_dictionary_references_only_known_ids():
    tax, _ = tv.load(); ax = cc.index(tax)
    al = yaml.safe_load((ROOT / "concept-benchmark/references/genre-aliases.yaml").read_text(encoding="utf-8"))
    for axis, vals in al["aliases"].items():
        a, _, grp = axis.partition(".")
        for vid in vals:
            assert vid in (ax[a]["groups"][grp] if grp else ax[a]["all"]), (axis, vid)
    for k, v in al["implies"].items():
        for t in [k] + v:
            a, i = t.split(".")
            assert i in ax[a]["all"], t


def test_duration_parsing():
    cases = {"15초": 15, "12분": 720, "1분 30초": 90, "2시간": 7200, "1분 미만": 59, "90초 영상": 90, "5 min": 300}
    for text, secs in cases.items():
        assert gp.parse_duration(text) == secs, text
    assert gp.parse_duration("로판 만들어줘") is None


def test_negation_excludes_value():
    g = gp.build("호러 말고 스릴러 쇼츠")
    assert g["axes"]["genre"]["values"] == ["thriller"] and ["genre", "horror"] in g["excluded"]


def test_explicit_beats_default_and_decade_meaning():
    g = gp.build("1990년대 배경 시대극 멜로 5분")             # 배경 → era, style_era 아님
    assert g["axes"].get("era", {}).get("values") == ["y1990s"] and "style_era" not in g["axes"]
    g2 = gp.build("90년대 드라마 스타일 멜로")
    assert g2["axes"]["style_era"]["values"][0].startswith("y1990s") and "era" not in g2["axes"]


def test_at_most_one_question_and_never_for_same_route():
    for req, *_ in GOLD:
        g = gp.build(req)
        if g["question"]:
            cands = [g["axes"]["medium_family"]["values"][0]] + g["axes"]["medium_family"].get("alternatives", []) if g["question"]["axis"] == "medium_family" else []
            if cands:
                assert len({gp.route_of(g, c) for c in cands}) > 1, req      # 경로가 같으면 묻지 않는다


def test_known_legacy_routes_are_preserved():
    """기존 루트 요청표의 특수 경로 요청이 같은 경로로 간다."""
    assert gp.build("무성 애니매틱 만들어줘")["route"] == "R-ANIMATIC"
    assert gp.build("스틸 영상 사연 3분")["route"] == "R-STILLS"
    assert gp.build("유튜브 핫한 주제로 쇼츠 짜집기")["route"] == "R-REMIX-SHORTS"
    assert gp.build("하이브리드 스토리 드라마")["route"] == "R-HYBRID"
    assert gp.build("웹툰 쇼츠 9:16")["route"] == "R-WEBTOON-SHORTS"


def test_gpr_has_no_blocking_conflicts_for_normal_requests():
    for req, route, *_ in GOLD:
        if route and "10분짜리" not in req:
            assert not gp.build(req)["concept_check"]["blocking"], req


@pytest.mark.parametrize("req", ["회귀물 웹툰 쇼츠", "웹툰 쇼츠", "웹툰 영상 사연"])
def test_webtoon_video_is_vertical_by_definition(req):
    g = gp.build(req)
    assert g["route"] == "R-WEBTOON-SHORTS"
    assert g["axes"]["aspect"]["values"] == ["r9_16"]


def test_webtoon_shorts_alias_implies_shorts_platform():
    g = gp.build("회귀물 웹툰 쇼츠")
    assert g["axes"]["platform"]["values"] == ["youtube_shorts"]
    assert gp.build("웹툰 영상 사연")["axes"]["platform"]["values"] == ["none"]


DELIVERY = [
 ("로판 숏폼", "r16_9", "r9_16", "letterbox_16x9", True),
 ("숏폼 드라마", "r16_9", "r9_16", "letterbox_16x9", True),
 ("1분 숏폼 로맨스", "r16_9", "r9_16", "letterbox_16x9", True),
 ("회귀물 쇼츠", "r16_9", "r9_16", "letterbox_16x9", True),
 ("세로 드라마 숏폼", "r9_16", "r9_16", "native_9x16", False),
 ("9:16 숏폼 드라마", "r9_16", "r9_16", "native_9x16", False),
 ("웹툰 쇼츠", "r9_16", "r9_16", "native_9x16", False),
 ("유튜브 롱폼과 쇼츠 같이 올릴 시리즈", "r16_9", ["r16_9", "r9_16"], "dual", False),
 ("시네마틱 단편영화 15분 SF", "r16_9", None, None, False),
 ("가로 숏폼 드라마", "r16_9", None, None, False),
]


@pytest.mark.parametrize("req,aspect,delivery,mode,notice", DELIVERY)
def test_vertical_delivery(req, aspect, delivery, mode, notice):
    g = gp.build(req)
    assert g["axes"]["aspect"]["values"] == [aspect]
    assert g["delivery"] == {"delivery_aspect": delivery, "vertical_mode": mode}
    assert any("레터박스" in a for a in g["assumptions"]) is notice


def test_shorthand_platform_requests_do_not_mark_platform():
    assert gp.build("로판 숏폼")["axes"]["platform"]["values"] == ["none"]


# ── 독립 검수(2026-12-02) 반영 회귀 ──
def test_youtube_webtoon_shorts_platform_is_shorts():
    g = gp.build("유튜브 웹툰 쇼츠")
    assert g["axes"]["platform"]["values"] == ["youtube_shorts"]
    assert not g["concept_check"]["blocking"]


@pytest.mark.parametrize("req,aspect", [("1:1 쇼츠 드라마", "r1_1"), ("4:5 릴스 드라마", "r4_5")])
def test_explicit_non_16x9_aspect_is_never_overwritten(req, aspect):
    g = gp.build(req)
    assert g["axes"]["aspect"]["values"] == [aspect]
    assert g["delivery"]["vertical_mode"] is None
    assert not any("레터박스" in a for a in g["assumptions"])


@pytest.mark.parametrize("req", ["숏폼 말고 롱폼 드라마", "숏폼 빼고 롱폼 드라마"])
def test_negated_shortform_gives_no_vertical_delivery(req):
    g = gp.build(req)
    assert g["delivery"] == {"delivery_aspect": None, "vertical_mode": None}


def test_negated_aspect_does_not_win():
    g = gp.build("세로 말고 가로 숏폼 드라마")
    assert g["axes"]["aspect"]["values"] == ["r16_9"]
    assert g["delivery"]["vertical_mode"] is None


@pytest.mark.parametrize("req", ["약혼자를 가로챈 로판 쇼츠", "가로등 아래 로맨스 숏폼"])
def test_garo_inside_a_word_is_not_an_aspect(req):
    g = gp.build(req)
    assert g["axes"]["aspect"]["source"] != "explicit"
    assert g["delivery"]["vertical_mode"] == "letterbox_16x9"


def test_assumptions_do_not_contradict_final_aspect():
    g = gp.build("회귀물 쇼츠")
    assert g["axes"]["aspect"]["values"] == ["r16_9"]
    assert not any(a.startswith("aspect: r9_16") for a in g["assumptions"])


@pytest.mark.parametrize("req", ["쇼츠와 롱폼 같이 올릴 시리즈", "피더 쇼츠 만들어줘"])
def test_dual_normalises_generation_aspect_to_16x9(req):
    g = gp.build(req)
    assert g["delivery"]["vertical_mode"] == "dual"
    assert g["axes"]["aspect"]["values"] == ["r16_9"]


@pytest.mark.parametrize("req", ["모션코믹 숏폼", "무성 애니매틱 숏폼"])
def test_panel_assembly_routes_with_shortform_are_native_vertical(req):
    g = gp.build(req)
    assert g["axes"]["aspect"]["values"] == ["r9_16"]
    assert g["delivery"] == {"delivery_aspect": "r9_16", "vertical_mode": "native_9x16"}


# ── 후속(2026-12-03) ──
@pytest.mark.parametrize("req,route", [("3D 애니메이션 숏폼", "R-ANIM-3D"), ("2D 애니메이션 쇼츠", "R-ANIM-2D"), ("뮤직비디오 숏폼", "R-MV")])
def test_generated_media_routes_with_vertical_signal_letterbox_by_default(req, route):
    g = gp.build(req)
    assert g["route"] == route
    assert g["axes"]["aspect"]["values"] == ["r16_9"]
    assert g["delivery"] == {"delivery_aspect": "r9_16", "vertical_mode": "letterbox_16x9"}
    assert any("레터박스" in a for a in g["assumptions"])


def test_explicit_vertical_anim_stays_native():
    g = gp.build("세로 3D 애니메이션 숏폼")
    assert g["axes"]["aspect"]["values"] == ["r9_16"] and g["delivery"]["vertical_mode"] == "native_9x16"


@pytest.mark.parametrize("req", ["롱폼 말고 쇼츠", "쇼츠 말고 롱폼 로맨스"])
def test_negated_funnel_is_not_dual(req):
    g = gp.build(req)
    assert g["delivery"]["vertical_mode"] != "dual"
    assert "O-FUNNEL-PAIR" not in g["overlays"]


def test_both_ratios_stated_is_not_resolved_to_the_first_match():
    g = gp.build("유튜브 롱폼 16:9 본편과 9:16 쇼츠 같이")
    assert g["delivery"]["vertical_mode"] == "dual"
    assert g["axes"]["aspect"]["values"] == ["r16_9"]


def test_pov_mastery_and_anti_ad_overlays():
    g1 = gp.build("조선시대 주막 4년 차 고인물 1인칭 알바생 시점")
    assert "O-POV-MASTERY" in g1["overlays"]
    assert {"cinematographer", "production-designer", "sound-designer", "film-editor"} <= set(g1["emphasis"])

    g2 = gp.build("광고 같지 않은 커피머신 1인칭 반광고 쇼츠")
    assert "O-ANTI-AD" in g2["overlays"]
    assert "O-POV-MASTERY" in g2["overlays"]


def test_historical_storybook_overlay():
    g1 = gp.build("조선 허준 역사 인물 그림동화 스토리텔링 쇼츠 60초")
    assert "O-HIST-STORYBOOK" in g1["overlays"]
    assert g1["route"] == "R-LIVE"
    assert g1["concept_check"]["blocking"] == []
    assert {"production-designer", "costume-designer", "cinematographer"} <= set(g1["emphasis"])

    g2 = gp.build("수묵담채 이순신 위인전 유튜브 롱폼")
    assert "O-HIST-STORYBOOK" in g2["overlays"]
    assert "east_asian_ink_wash" in g2["axes"]["visual_aesthetic"]["values"]


# ───── caption-only 라우팅 회귀 (DES-34, 2026-12-06 QA) ─────

@pytest.mark.parametrize("req", [
    "이 영상에 자막 넣어줘",
    "이 영상에 자막만 입혀줘",
    "완성된 영상에 자막 넣어줘",
    "clip.mp4에 자막 입혀줘",
])
def test_finished_video_caption_routes_to_caption_only(req):
    g = gp.build(req)
    assert g["route"] == "R-CAPTION-ONLY", g["notes"]
    assert g["question"] is None, "완성 영상 참조가 있으면 묻지 않는다"


def test_bare_caption_request_routes_to_caption_only_with_question():
    g = gp.build("자막 넣어줘")
    assert g["route"] == "R-CAPTION-ONLY", g["notes"]
    assert g["question"] and g["question"]["axis"] == "caption_scope", "파일·완성 영상 참조가 없으면 한 번 묻는다"


@pytest.mark.parametrize("req", [
    "드라마 쇼츠 만들어줘 자막도 넣어줘",
    "자막 없이 드라마 만들어줘",
    "자막은 빼고 쇼츠 만들어줘",
    "완성된 영상에 자막 넣고 쇼츠로 재편집해줘",
    "이 영상에서 자막만 빼줘",
    "자막만 빼고 쇼츠 만들어줘",
])
def test_production_or_edit_with_caption_is_not_caption_only(req):
    assert gp.build(req)["route"] != "R-CAPTION-ONLY", req


def test_caption_creation_for_existing_video_is_caption_only():
    g = gp.build("이 영상 자막 만들어줘")
    assert g["route"] == "R-CAPTION-ONLY", g["notes"]


def test_comic_image_with_animation_intent_routes_to_anim_not_motion_comic():
    g3 = gp.build("4컷 만화 이미지로 3D 애니메이션 쇼츠 영상 만들어줘")
    assert g3["route"] == "R-ANIM-3D"
    assert g3["question"] is None

    g2 = gp.build("4컷 만화 이미지로 애니메이션 쇼츠 영상 만들어줘")
    assert g2["route"] == "R-ANIM-2D"
    assert g2["question"] is None


def test_comic_image_without_explicit_method_asks_one_question():
    g = gp.build("4컷 만화 이미지로 쇼츠 영상 만들어줘")
    assert g["question"] is not None
    assert g["question"]["axis"] == "medium_family"
    assert g["question"]["recommended"] == "anim_2d"


@pytest.mark.parametrize("req", [
    "별주부전 동화 쇼츠 만들어줘",
    "그리스 신화 이야기 60초 쇼츠 만들어줘",
    "그림동화 쇼츠 만들어줘",
])
def test_storybook_or_myth_without_style_asks_storybook_style(req):
    g = gp.build(req)
    assert "fairy_tale" in g["axes"].get("subgenre", {}).get("values", [])
    assert g["question"] is not None
    assert g["question"]["axis"] == "storybook_style"
    assert g["question"]["recommended"] == "historical_storybook"


def test_storybook_with_explicit_ink_wash_and_era_does_not_ask():
    g = gp.build("조선 시대 별주부전 이야기를 동양 수묵담채 그림동화로 60초 세로 쇼츠, 세로 네이티브 9:16")
    assert "O-HIST-STORYBOOK" in g["overlays"]
    assert g["question"] is None
