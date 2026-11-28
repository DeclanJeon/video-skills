#!/usr/bin/env python3
# Provenance: contents-production-skills@fcb657e concept-intake-design/scripts/concept_check.py (blob 2f7d8376414b0079f26060c928b73f9fe7100247)
# Adapted data: contents-production-skills@fcb657e concept-intake-design/references/concept-taxonomy.yaml (blob 6aca22a99287fb1670aa997423d06dd7f662850f)
# Adapted data: contents-production-skills@fcb657e concept-intake-design/references/concept-rules.yaml (blob e36857d70342feb60b3b4a569347a3c35f7aad7d)
"""Validate a BRF/BOR concept selection against the packaged taxonomy and rules.

Usage: python3 concept_check.py selection.json [--taxonomy PATH] [--rules PATH]

Prints one JSON report: unknown values, missing required axes, compatibility
issues (error/warn/info, override-aware), merged direction-rule packs, and
v2 BRF/BOR consumer routing.
Exit code 1 when a blocking error remains, 2 on unreadable input, else 0.
Read-only: never writes files or calls a network.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

NO_SPEECH_BLOCKED = ("dialogue_driven", "narration_driven")

V2_CONSUMER_MAP: dict[str, list[str]] = {
    "props_wardrobe": ["PRP", "WRD"],
    "forbidden_props": ["WLD#forbidden", "PRP", "SCR", "STB", "QA5"],
    "acting_dialogue": ["SCR", "CNT.layers.performance"],
    "color_texture": ["LOOK", "LGT"],
    "music_sfx": ["SND"],
    "emotion_intensity": ["PLT", "CNT.layers.performance"],
    "camera_edit": ["CNT.layers.camera", "CNT.layers.edit", "BOR"],
    "conflict_pattern": ["PLT", "BOR"],
}


def _items(*ids: str) -> list[dict[str, str]]:
    return [{"id": item_id} for item_id in ids]


DEFAULT_TAXONOMY: dict[str, Any] = {
    "version": "1.0.0",
    "selection_order": [
        "format",
        "culture_style",
        "era",
        "genre",
        "subgenre",
        "romance_concept",
        "world",
        "story_nature",
        "setting",
        "relationship",
        "narrative",
        "direction",
        "emotion_arc",
        "visual_aesthetic",
        "production_method",
        "hook",
        "duration",
        "aspect",
    ],
    "axes": [
        {
            "id": "format",
            "select": "one",
            "required": True,
            "groups": [
                {
                    "id": "drama_film",
                    "items": _items(
                        "short_drama",
                        "web_drama",
                        "micro_drama",
                        "short_film",
                        "sitcom",
                        "sketch_comedy",
                        "omnibus",
                        "miniseries",
                        "interactive_drama",
                    ),
                },
                {
                    "id": "cinematic",
                    "items": _items(
                        "cinematic_short",
                        "silent_film",
                        "experimental_film",
                        "visual_poem",
                        "concept_film",
                        "mood_film",
                        "trailer_film",
                    ),
                },
                {
                    "id": "documentary",
                    "items": _items(
                        "short_doc",
                        "human_doc",
                        "observational_doc",
                        "nature_doc",
                        "history_doc",
                        "crime_doc",
                        "fake_doc",
                        "mockumentary",
                    ),
                },
                {
                    "id": "entertainment",
                    "items": _items(
                        "reality_show",
                        "variety",
                        "hidden_camera",
                        "challenge",
                        "situation_play",
                        "parody",
                        "reaction",
                        "game_show",
                    ),
                },
                {
                    "id": "education",
                    "items": _items(
                        "explainer",
                        "infotainment",
                        "tutorial",
                        "lecture",
                        "knowledge_short",
                        "fact_check",
                        "experiment",
                        "comparison",
                    ),
                },
                {
                    "id": "advertising",
                    "items": _items(
                        "cf",
                        "brand_film",
                        "product_ad",
                        "ugc_ad",
                        "viral_ad",
                        "fashion_film",
                        "teaser",
                        "campaign_film",
                    ),
                },
                {
                    "id": "music",
                    "items": _items(
                        "music_video",
                        "lyric_video",
                        "dance_film",
                        "performance_video",
                        "live_session",
                        "visualizer",
                    ),
                },
                {
                    "id": "animation",
                    "items": _items(
                        "anim_2d",
                        "anim_3d",
                        "stop_motion",
                        "stickman",
                        "motion_comic",
                        "animatic",
                        "cutout_animation",
                    ),
                },
                {
                    "id": "lifestyle",
                    "items": _items(
                        "vlog",
                        "cinematic_vlog",
                        "travelogue",
                        "daily_record",
                        "routine",
                        "emotional_essay",
                        "growth_record",
                    ),
                },
                {
                    "id": "talk",
                    "items": _items(
                        "interview",
                        "talk_show",
                        "podcast_video",
                        "street_interview",
                        "debate",
                        "counseling",
                        "monologue",
                    ),
                },
                {
                    "id": "immersive",
                    "items": _items(
                        "pov_video",
                        "first_person",
                        "found_footage",
                        "screenlife",
                        "asmr",
                        "slow_cinema",
                        "surreal_video",
                    ),
                },
                {
                    "id": "social",
                    "items": _items(
                        "meme",
                        "shortform_challenge",
                        "comment_based",
                        "choice_story",
                        "duet",
                        "remix",
                        "interactive_video",
                    ),
                },
            ],
        },
        {
            "id": "culture_style",
            "select": "one",
            "required": False,
            "groups": [
                {
                    "id": "korea",
                    "items": _items(
                        "k_drama",
                        "kr_makjang",
                        "kr_daily",
                        "kr_weekend",
                        "kr_youth",
                    ),
                },
                {
                    "id": "japan",
                    "items": _items(
                        "jp_trendy",
                        "jp_pure_romance",
                        "jp_school",
                        "jp_tokusatsu",
                    ),
                },
                {
                    "id": "china_taiwan",
                    "items": _items(
                        "cn_costume",
                        "cn_xianxia",
                        "cn_wuxia",
                        "cn_modern_romance",
                        "tw_youth_romance",
                    ),
                },
                {
                    "id": "west",
                    "items": _items(
                        "us_highteen",
                        "us_sitcom",
                        "uk_crime",
                        "nordic_noir",
                    ),
                },
                {
                    "id": "world_other",
                    "items": _items(
                        "bollywood",
                        "turkish_melo",
                        "telenovela",
                        "thai_bl_gl",
                    ),
                },
            ],
        },
        {
            "id": "era",
            "select": "one",
            "required": False,
            "groups": [
                {"id": "historical", "items": _items("joseon")},
                {
                    "id": "historical_ext",
                    "items": _items(
                        "three_kingdoms_kr",
                        "ancient_china",
                        "medieval_europe",
                        "c19",
                        "y1970s",
                        "y1980s",
                    ),
                },
                {
                    "id": "modern",
                    "items": _items("y1990s", "y2k", "present", "near_future"),
                },
                {"id": "modern_ext", "items": _items("y2010s", "far_future")},
            ],
        },
        {
            "id": "genre",
            "select": "many",
            "max": 2,
            "required": True,
            "groups": [
                {"id": "romance", "items": _items("romance", "melodrama")},
                {"id": "horror_thriller", "items": _items("horror", "thriller")},
                {"id": "fantasy_sf_action", "items": _items("fantasy", "sf", "action")},
                {"id": "comedy_satire", "items": _items("comedy", "satire")},
                {"id": "drama_ext", "items": _items("drama", "mystery")},
            ],
        },
        {
            "id": "subgenre",
            "select": "many",
            "max": 3,
            "required": False,
            "groups": [
                {
                    "id": "romance",
                    "items": _items(
                        "first_love",
                        "reunion",
                        "crush",
                        "breakup",
                        "family_love",
                        "human_drama",
                        "coming_of_age",
                        "healing",
                    ),
                },
                {
                    "id": "horror_thriller",
                    "items": _items(
                        "zombie",
                        "psychological_horror",
                        "mystery",
                        "suspense",
                        "survival",
                        "disaster",
                        "crime",
                        "detective",
                    ),
                },
                {
                    "id": "fantasy_sf_action",
                    "items": _items(
                        "murim",
                        "xianxia",
                        "superpower",
                        "time_loop",
                        "parallel_world",
                        "dystopia",
                        "kaiju",
                        "cyberpunk",
                    ),
                },
                {
                    "id": "comedy_satire",
                    "items": _items(
                        "black_comedy",
                        "everyday_comedy",
                        "romcom",
                        "absurdist",
                        "social_satire",
                        "parody",
                        "slapstick",
                    ),
                },
            ],
        },
        {
            "id": "romance_concept",
            "select": "one",
            "required": False,
            "groups": [
                {
                    "id": "romance_concepts",
                    "items": _items(
                        "classic_romance",
                        "romantic_comedy",
                        "romance_fantasy",
                        "period_romance",
                        "palace_romance",
                        "chaebol_romance",
                        "office_romance",
                        "school_romance",
                        "youth_romance",
                        "timeslip_romance",
                        "regression_romance",
                        "reincarnation_romance",
                        "possession_romance",
                        "contract_marriage",
                        "enemies_to_lovers",
                        "salvation_romance",
                        "obsession_romance",
                        "forbidden_love",
                        "love_triangle",
                        "reunion_romance",
                        "amnesia_romance",
                        "zombie_romance",
                        "vampire_romance",
                        "ai_romance",
                    ),
                }
            ],
        },
        {
            "id": "world",
            "select": "one",
            "required": False,
            "groups": [
                {
                    "id": "base",
                    "items": _items("reality", "alt_history", "magic", "apocalypse", "isekai_base"),
                },
                {
                    "id": "fantasy_world",
                    "items": _items(
                        "high_fantasy",
                        "low_fantasy",
                        "urban_fantasy",
                        "dark_fantasy",
                        "romance_fantasy_world",
                        "oriental_fantasy",
                        "murim_world",
                        "xianxia_world",
                        "fusion_sageuk",
                        "isekai",
                        "regression",
                        "reincarnation",
                        "possession",
                        "hunter",
                        "academy",
                        "system",
                        "constellation",
                        "game_fantasy",
                        "steampunk",
                        "cyberpunk_world",
                        "dieselpunk",
                        "post_apocalypse",
                        "zombie_apocalypse",
                        "cosmic_horror",
                    ),
                },
            ],
        },
        {
            "id": "story_nature",
            "select": "one",
            "required": False,
            "groups": [
                {
                    "id": "story_nature",
                    "items": _items(
                        "makjang",
                        "cider",
                        "revenge",
                        "picaresque",
                        "antihero",
                        "growth_drama",
                        "healing_drama",
                        "family_drama",
                        "workplace_drama",
                        "legal_drama",
                        "medical_drama",
                        "political_drama",
                        "crime_investigation",
                        "psychological_thriller",
                        "death_game",
                        "disaster_drama",
                        "locked_room",
                        "ensemble",
                        "omnibus_story",
                        "fake_documentary",
                        "black_comedy_story",
                        "absurd_comedy",
                        "slice_of_life",
                    ),
                }
            ],
        },
        {
            "id": "setting",
            "select": "many",
            "max": 3,
            "required": False,
            "groups": [
                {
                    "id": "setting",
                    "items": _items("school", "workplace", "chaebol_house", "palace", "church", "hospital"),
                },
                {
                    "id": "setting_ext",
                    "items": _items(
                        "interview_room",
                        "cafe",
                        "convenience_store",
                        "subway",
                        "apartment",
                        "rooftop",
                        "alley",
                        "phone_booth",
                        "courtroom",
                        "police_station",
                        "countryside",
                        "seaside",
                        "library",
                        "broadcast_station",
                    ),
                },
            ],
        },
        {
            "id": "relationship",
            "select": "many",
            "max": 2,
            "required": False,
            "groups": [
                {
                    "id": "relationship",
                    "items": _items("first_love_rel", "enemies", "contract_marriage_rel", "rival", "family"),
                },
                {
                    "id": "relationship_ext",
                    "items": _items(
                        "ex_lovers",
                        "unrequited",
                        "boss_subordinate",
                        "friends",
                        "senior_junior",
                        "strangers",
                        "fated",
                    ),
                },
            ],
        },
        {
            "id": "narrative",
            "select": "one",
            "required": True,
            "groups": [
                {
                    "id": "narrative",
                    "items": _items(
                        "ending_first",
                        "twist",
                        "mystery_payoff",
                        "time_loop_structure",
                        "countdown",
                        "escalation",
                        "emotional_reversal",
                        "foreshadow_payoff",
                        "parallel",
                        "open_ending",
                        "reverse_causality",
                        "repetition_variation",
                    ),
                }
            ],
        },
        {
            "id": "direction",
            "select": "per_group",
            "required": True,
            "groups": [
                {
                    "id": "texture",
                    "items": _items("photoreal", "cinematic", "film_look", "vhs", "retro", "documentary_style"),
                },
                {
                    "id": "viewpoint",
                    "items": _items("pov", "third_person", "cctv", "bodycam", "drone"),
                },
                {
                    "id": "camera",
                    "items": _items("one_take", "handheld", "locked_off", "long_take", "fast_camera"),
                },
                {
                    "id": "expression",
                    "items": _items(
                        "live_action",
                        "two_d",
                        "three_d",
                        "stop_motion_expr",
                        "motion_comic_expr",
                        "live_animatic",
                    ),
                },
                {
                    "id": "edit_rhythm",
                    "items": _items("hyper_montage", "rhythmic_cut", "match_cut", "jump_cut", "long_take_based"),
                },
                {
                    "id": "color_light",
                    "items": _items("noir", "high_key", "low_key", "neon", "pastel", "black_white"),
                },
                {
                    "id": "reality",
                    "items": _items("hyperrealism", "surrealism", "magical_realism", "dreamlike"),
                },
                {
                    "id": "sound",
                    "items": _items("silent", "dialogue_driven", "narration_driven", "music_driven", "asmr_sound"),
                },
            ],
        },
        {
            "id": "emotion_arc",
            "select": "arc",
            "max": 3,
            "required": True,
            "groups": [
                {
                    "id": "emotion",
                    "items": _items(
                        "moved",
                        "tension",
                        "laughter",
                        "empathy",
                        "shock",
                        "flutter",
                        "catharsis",
                        "sadness",
                        "bitterness",
                        "lingering",
                        "curiosity",
                        "anxiety",
                    ),
                },
                {
                    "id": "emotion_ext",
                    "items": _items("fear", "nostalgia", "comfort", "thrill"),
                },
            ],
        },
        {
            "id": "visual_aesthetic",
            "select": "one",
            "required": False,
            "groups": [
                {
                    "id": "aesthetic",
                    "items": _items("retro_analog", "cinematic_aes", "noir_aes", "dreamy", "highteen"),
                },
                {
                    "id": "aesthetic_ext",
                    "items": _items("minimal", "vintage_film", "y2k_aes", "cyber_neon", "fairytale"),
                },
            ],
        },
        {
            "id": "production_method",
            "select": "one",
            "required": True,
            "groups": [
                {
                    "id": "method",
                    "items": _items(
                        "live_action_ai",
                        "two_d_anim",
                        "three_d_anim",
                        "stickman_method",
                        "live_animatic_method",
                    ),
                },
                {
                    "id": "method_ext",
                    "items": _items("stop_motion_method", "motion_comic_method", "stills_only"),
                },
            ],
        },
        {
            "id": "hook",
            "select": "one",
            "required": False,
            "groups": [
                {
                    "id": "hook",
                    "items": _items(
                        "cold_open_ending",
                        "shock_line",
                        "question_caption",
                        "visual_anomaly",
                        "countdown_caption",
                        "relatable_situation",
                        "twist_tease",
                    ),
                }
            ],
        },
        {
            "id": "duration",
            "select": "one",
            "required": True,
            "groups": [
                {
                    "id": "duration",
                    "items": [
                        {"id": "s15", "seconds": 15},
                        {"id": "s30", "seconds": 30},
                        {"id": "s60", "seconds": 60},
                        {"id": "s90", "seconds": 90},
                    ],
                }
            ],
        },
        {
            "id": "aspect",
            "select": "one",
            "required": True,
            "groups": [
                {
                    "id": "aspect",
                    "items": _items("r9_16", "r16_9", "r1_1", "r4_5"),
                }
            ],
        },
    ],
}


DEFAULT_RULES: dict[str, Any] = {
    "version": "1.0.0",
    "compatibility": [
        {
            "id": "C001",
            "severity": "error",
            "override": True,
            "when": {"production_method": "stickman_method", "direction.texture": ["photoreal"]},
            "msg": "스틱맨 제작 방식과 포토리얼 질감은 충돌합니다.",
            "fix": "질감을 레트로/필름룩으로 바꾸거나 제작 방식을 실사로 바꾸세요.",
        },
        {
            "id": "C002",
            "severity": "warn",
            "override": True,
            "when": {
                "production_method": ["two_d_anim", "three_d_anim", "stop_motion_method", "motion_comic_method"],
                "direction.reality": ["hyperrealism"],
            },
            "msg": "애니메이션 계열 제작 방식에 극사실주의는 결과 편차가 큽니다.",
        },
        {
            "id": "C003",
            "severity": "error",
            "override": False,
            "when": {"direction.viewpoint": "cctv", "direction.camera": ["fast_camera", "handheld"]},
            "msg": "CCTV 시점은 고정 화각이 전제라 빠른 카메라 워크/핸드헬드와 함께 쓸 수 없습니다.",
            "fix": "카메라를 고정 카메라로 바꾸세요.",
        },
        {
            "id": "C004",
            "severity": "warn",
            "override": True,
            "when": {"direction.viewpoint": "pov", "direction.camera": "locked_off"},
            "msg": "1인칭 POV에 고정 카메라는 체감이 약합니다. 핸드헬드를 권장합니다.",
        },
        {
            "id": "C005",
            "severity": "error",
            "override": True,
            "when": {"direction.color_light": "black_white", "visual_aesthetic": ["cyber_neon"]},
            "msg": "흑백 조명과 사이버 네온 미학은 충돌합니다.",
        },
        {
            "id": "C006",
            "severity": "error",
            "override": False,
            "when": {
                "format": [
                    "interview",
                    "talk_show",
                    "podcast_video",
                    "street_interview",
                    "debate",
                    "counseling",
                    "lecture",
                ],
                "direction.sound": "silent",
            },
            "msg": "말이 핵심인 형식에 무성 사운드는 성립하지 않습니다.",
            "fix": "사운드를 대사/내레이션 중심으로 바꾸거나 형식을 바꾸세요.",
        },
        {
            "id": "C007",
            "severity": "warn",
            "override": True,
            "when": {
                "format": ["short_doc", "human_doc", "observational_doc", "nature_doc", "history_doc", "crime_doc"],
                "world": ["magic", "high_fantasy", "isekai", "isekai_base", "xianxia_world", "murim_world", "system"],
            },
            "msg": "다큐멘터리 형식에 판타지 세계관이 들어갔습니다. 페이크 다큐/모큐멘터리로 바꾸는 것을 권합니다.",
        },
        {
            "id": "C008",
            "severity": "warn",
            "override": True,
            "when": {"duration": "s15", "narrative": ["parallel", "time_loop_structure"]},
            "msg": "15초에 평행 서사/타임루프는 정보량이 과합니다. 30초 이상을 권합니다.",
        },
        {
            "id": "C009",
            "severity": "warn",
            "override": True,
            "when": {"duration": ["s15", "s30"], "format": ["miniseries", "omnibus", "short_film", "web_drama"]},
            "msg": "선택한 형식은 보통 30초보다 깁니다. 회차 분할(시리즈) 또는 길이 확대를 고려하세요.",
        },
        {
            "id": "C010",
            "severity": "warn",
            "override": True,
            "when": {"direction.sound": "asmr_sound", "direction.edit_rhythm": "hyper_montage"},
            "msg": "ASMR 사운드와 초고속 몽타주는 리듬이 상충합니다.",
        },
        {
            "id": "C011",
            "severity": "info",
            "override": True,
            "when": {"genre": "horror", "emotion_arc": "laughter"},
            "msg": "공포+웃음 조합(호러 코미디)은 의도적 장르 혼합으로 기록됩니다.",
        },
        {
            "id": "C012",
            "severity": "warn",
            "override": True,
            "when": {
                "era": ["joseon", "three_kingdoms_kr", "ancient_china", "medieval_europe"],
                "world": ["cyberpunk_world", "system", "game_fantasy"],
            },
            "msg": "역사 시대에 고기술/게임 세계관 — 의도적 시대착오(퓨전)라면 override로 표시하세요.",
        },
        {
            "id": "C013",
            "severity": "warn",
            "override": True,
            "when": {"direction.camera": ["one_take", "long_take"], "production_method": ["live_action_ai"]},
            "msg": "AI 실사 생성에서 원테이크/롱테이크는 클립 길이 제한 때문에 이어붙이기 설계가 필요합니다(비용·난이도 상승).",
        },
        {
            "id": "C014",
            "severity": "warn",
            "override": True,
            "when": {"direction.sound": "silent", "format": ["music_video", "lyric_video", "dance_film"]},
            "msg": "음악 형식에 무성 사운드가 선택되었습니다.",
        },
        {
            "id": "C015",
            "severity": "info",
            "override": True,
            "when": {"culture_style": ["kr_makjang", "telenovela", "turkish_melo"], "emotion_arc": ["laughter"]},
            "msg": "격정 멜로 스타일에 웃음 목표 — 패러디 톤으로 해석합니다.",
        },
        {
            "id": "C016",
            "severity": "warn",
            "override": True,
            "when": {"direction.edit_rhythm": "long_take_based", "duration": "s15"},
            "msg": "15초에 롱테이크 중심 편집은 컷 1~2개뿐이라 후킹이 약할 수 있습니다.",
        },
    ],
    "direction_rules": [
        {
            "id": "D_kr_melo_1990s",
            "when": {"era": "y1990s"},
            "rules": {
                "props_wardrobe": [
                    "삐삐·공중전화·카세트 워크맨·필름 카메라",
                    "통 넓은 청바지, 니트 조끼, 헤어밴드",
                    "브라운관 TV, 다이얼 전화",
                ],
                "forbidden_props": ["스마트폰", "무선 이어폰", "LED 간판", "QR코드"],
                "acting_dialogue": ["존댓말·반말 전환이 감정의 신호", "직설적 고백보다 머뭇거림"],
                "color_texture": ["따뜻한 황색 톤, 약한 할레이션", "필름 그레인, 가벼운 VHS 노이즈"],
                "music_sfx": ["어쿠스틱 발라드/피아노 테마", "삐삐 수신음, 동전 떨어지는 소리, 빗소리"],
                "emotion_intensity": "중상 — 눈물은 참는 쪽",
                "camera_edit": ["줌 인/아웃을 감정 강조에 사용", "디졸브 전환, 느린 컷"],
                "conflict_pattern": ["엇갈림(연락이 닿지 않음)", "말하지 못한 진심"],
            },
        },
        {
            "id": "D_joseon",
            "when": {"era": "joseon"},
            "rules": {
                "props_wardrobe": ["한복(신분별 색·소재 구분), 갓, 비녀", "초롱, 서책, 붓", "한옥 마루·창호지"],
                "forbidden_props": ["유리창", "전기 조명", "현대 문자 간판"],
                "acting_dialogue": ["사극 어투(하오체·하게체)", "신분 차이에 따른 시선 처리"],
                "color_texture": ["자연광·촛불 톤", "채도 낮은 흙색·쪽빛"],
                "music_sfx": ["국악기(대금·가야금) 테마", "바람·풍경 소리"],
                "emotion_intensity": "중 — 절제",
                "camera_edit": ["정적인 와이드 구도", "느린 패닝"],
                "conflict_pattern": ["신분 차이", "궁중 음모"],
            },
        },
        {
            "id": "D_y2k",
            "when": {"era": "y2k"},
            "rules": {
                "props_wardrobe": ["폴더폰·MP3·디카", "로우라이즈, 형광 컬러, 큐빅 액세서리"],
                "forbidden_props": ["스마트폰", "SNS 피드 UI"],
                "color_texture": ["채도 높은 블루/실버, 플래시 하이라이트", "디지털 노이즈"],
                "music_sfx": ["팝 비트, 문자 수신음(폴더폰)"],
                "camera_edit": ["점프컷, 플래시 전환"],
            },
        },
        {
            "id": "D_near_future",
            "when": {"era": "near_future"},
            "rules": {
                "props_wardrobe": ["투명 디스플레이, 스마트 글래스", "기능성 미니멀 의상"],
                "color_texture": ["차가운 청록·화이트 톤", "깨끗한 디지털 질감"],
                "music_sfx": ["신스 패드, 인터페이스 효과음"],
            },
        },
        {
            "id": "D_k_drama",
            "when": {"culture_style": "k_drama"},
            "rules": {
                "acting_dialogue": ["감정이 고조되는 순간 클로즈업 + 정적", "핵심 대사 반복(회수)"],
                "camera_edit": ["리액션 컷을 길게 유지", "슬로 푸시인으로 감정 강조"],
                "conflict_pattern": ["관계의 비밀", "엔딩 직전 반전 훅"],
                "emotion_intensity": "상",
            },
        },
        {
            "id": "D_kr_makjang",
            "when": {"culture_style": "kr_makjang"},
            "rules": {
                "acting_dialogue": ["과장된 리액션(물 뿌리기·뺨)", "폭로형 대사"],
                "camera_edit": ["급격한 줌 인 + 효과음", "3단 리액션 컷"],
                "music_sfx": ["긴장 현악 스팅어"],
                "conflict_pattern": ["출생의 비밀", "재벌가 갈등", "복수"],
                "emotion_intensity": "최상",
            },
        },
        {
            "id": "D_jp_pure",
            "when": {"culture_style": "jp_pure_romance"},
            "rules": {
                "acting_dialogue": ["말수 적고 시선·손짓으로 감정 표현"],
                "color_texture": ["파스텔, 하이키, 역광"],
                "camera_edit": ["롱테이크, 여백 많은 구도"],
                "emotion_intensity": "하~중",
            },
        },
        {
            "id": "D_nordic_noir",
            "when": {"culture_style": "nordic_noir"},
            "rules": {
                "color_texture": ["저채도 청회색, 로우키"],
                "music_sfx": ["앰비언트 드론, 바람"],
                "camera_edit": ["고정 와이드, 느린 컷"],
                "conflict_pattern": ["숨겨진 과거", "공동체의 침묵"],
            },
        },
        {
            "id": "D_cn_xianxia",
            "when": {"culture_style": "cn_xianxia"},
            "rules": {
                "props_wardrobe": ["하늘하늘한 고풍 의상, 장검, 부채", "운무 가득한 산·천계 궁전"],
                "color_texture": ["백색·청색 계열, 소프트 블룸"],
                "music_sfx": ["고쟁·피리, 공명 효과"],
                "camera_edit": ["와이어 액션 슬로모션", "공중 부감"],
            },
        },
        {
            "id": "D_us_sitcom",
            "when": {"culture_style": "us_sitcom"},
            "rules": {
                "acting_dialogue": ["셋업-펀치라인 리듬", "타이밍 정적"],
                "camera_edit": ["멀티캠 느낌의 정면 미디엄샷", "빠른 리액션 컷"],
                "music_sfx": ["짧은 브릿지 음악, (선택) 웃음소리"],
            },
        },
        {
            "id": "D_stickman",
            "when": {"production_method": "stickman_method"},
            "rules": {
                "props_wardrobe": ["소품은 실루엣으로 구분 가능한 단순 아이콘"],
                "acting_dialogue": ["몸짓·자세로 감정 전달(얼굴 없음)"],
                "camera_edit": ["정면 2D 평면 구도, 컷 대신 팝 전환"],
                "music_sfx": ["코믹 효과음 중심"],
            },
        },
        {
            "id": "D_live_animatic",
            "when": {"production_method": "live_animatic_method"},
            "rules": {
                "camera_edit": ["실사 스틸 + 패럴랙스/줌 무빙", "컷당 1~3초"],
                "music_sfx": ["효과음으로 움직임 보강"],
            },
        },
        {
            "id": "D_comedy",
            "when": {"genre": "comedy"},
            "rules": {
                "camera_edit": ["질문-답변 빠른 리버스 컷", "민망한 순간은 의도적 홀드", "코미디 폭발 시 급격한 줌"],
                "music_sfx": ["레코드 스크래치, 코믹 임팩트, BGM 정지"],
            },
        },
        {
            "id": "D_horror",
            "when": {"genre": "horror"},
            "rules": {
                "color_texture": ["로우키, 차가운 그린/블루"],
                "camera_edit": ["느린 푸시인, 프레임 가장자리 여백(무언가 나타날 공간)"],
                "music_sfx": ["저역 드론, 정적 후 스팅어"],
            },
        },
    ],
}


def load_yaml(path: Path) -> dict[str, Any]:
    import yaml  # PyYAML; only needed when custom YAML paths are supplied

    with path.open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected YAML mapping")
    return data


def index(taxonomy: dict[str, Any]) -> dict[str, Any]:
    axes: dict[str, Any] = {}
    for axis in taxonomy["axes"]:
        groups = {g["id"]: {i["id"] for i in g["items"]} for g in axis["groups"]}
        axes[axis["id"]] = {"axis": axis, "groups": groups, "all": set().union(*groups.values())}
    return axes


def values(sel: dict[str, Any], key: str) -> list[str]:
    if key.startswith("direction."):
        value = (sel.get("direction") or {}).get(key.split(".", 1)[1])
    else:
        value = sel.get(key)
    if value in (None, "", [], {}):
        return []
    return list(value) if isinstance(value, list) else [value]


def matches(sel: dict[str, Any], when: dict[str, Any]) -> bool:
    for key, expected in when.items():
        wanted = expected if isinstance(expected, list) else [expected]
        if not set(values(sel, key)) & set(wanted):
            return False
    return True


def unknown_values(sel: dict[str, Any], axes: dict[str, Any]) -> list[str]:
    problems: list[str] = []
    for axis_id, meta in axes.items():
        if axis_id == "direction":
            direction = sel.get("direction") or {}
            if not isinstance(direction, dict):
                problems.append("direction: must be mapping")
                continue
            for group, item in direction.items():
                if group not in meta["groups"]:
                    problems.append(f"direction.{group}: unknown group")
                elif item not in meta["groups"][group]:
                    problems.append(f"direction.{group}: unknown value {item!r}")
            continue
        for item in values(sel, axis_id):
            if item not in meta["all"]:
                problems.append(f"{axis_id}: unknown value {item!r}")
        limit = meta["axis"].get("max")
        if limit and len(values(sel, axis_id)) > limit:
            problems.append(f"{axis_id}: more than {limit} values")
    return problems


def missing_required(sel: dict[str, Any], axes: dict[str, Any]) -> list[str]:
    missing = []
    for axis_id, meta in axes.items():
        axis = meta["axis"]
        if not axis.get("required"):
            continue
        if axis_id == "direction":
            if not sel.get("direction"):
                missing.append("direction")
        elif not values(sel, axis_id) and not (axis_id == "duration" and sel.get("duration_custom_s")):
            missing.append(axis_id)
    return missing


def compatibility(sel: dict[str, Any], rules: dict[str, Any]) -> list[dict[str, Any]]:
    overrides = set(sel.get("overrides") or [])
    issues = []
    for rule in rules["compatibility"]:
        if matches(sel, rule["when"]):
            overridden = bool(rule.get("override")) and rule["id"] in overrides
            issues.append(
                {
                    "rule": rule["id"],
                    "severity": "info" if overridden else rule["severity"],
                    "message": rule["msg"],
                    "fix": rule.get("fix"),
                    "overridden": overridden,
                }
            )
    if "no_speech" in (sel.get("constraints") or []) and (sel.get("direction") or {}).get("sound") in NO_SPEECH_BLOCKED:
        issues.append(
            {
                "rule": "C100",
                "severity": "error",
                "message": "no-speech constraint with a dialogue/narration sound axis",
                "fix": "choose silent, music-driven or ASMR sound",
                "overridden": False,
            }
        )
    return issues


def direction_rules(sel: dict[str, Any], rules: dict[str, Any]) -> dict[str, Any]:
    merged: dict[str, Any] = {"applied": []}
    for pack in rules["direction_rules"]:
        if not matches(sel, pack["when"]):
            continue
        merged["applied"].append(pack["id"])
        for key, value in pack["rules"].items():
            if isinstance(value, list):
                merged.setdefault(key, [])
                merged[key] += [v for v in value if v not in merged[key]]
            else:
                merged.setdefault(key, value)
    return merged


def _v2_consumers(merged_rules: dict[str, Any]) -> dict[str, list[str]]:
    return {key: V2_CONSUMER_MAP[key] for key in merged_rules if key in V2_CONSUMER_MAP}


def _extract_payload(payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, str | None]]:
    artifacts: dict[str, str | None] = {
        "brf": payload.get("brf_ref") or payload.get("artifact_id"),
        "bor": payload.get("bor_ref"),
    }
    if "selection" in payload and isinstance(payload["selection"], dict):
        return payload["selection"], artifacts
    if "brf" in payload and isinstance(payload["brf"], dict):
        return payload["brf"], artifacts
    return payload, artifacts


def check(
    sel: dict[str, Any],
    taxonomy: dict[str, Any] | None = None,
    rules: dict[str, Any] | None = None,
    *,
    artifacts: dict[str, str | None] | None = None,
) -> dict[str, Any]:
    if not isinstance(sel, dict):
        raise ValueError("selection must be a JSON object")
    active_taxonomy = DEFAULT_TAXONOMY if taxonomy is None else taxonomy
    active_rules = DEFAULT_RULES if rules is None else rules
    axes = index(active_taxonomy)
    issues = compatibility(sel, active_rules)
    blocking = [i["rule"] for i in issues if i["severity"] == "error"]
    unknown = unknown_values(sel, axes)
    merged_direction = direction_rules(sel, active_rules)
    report: dict[str, Any] = {
        "schema": "brief-axis-check-1.0",
        "artifacts": artifacts or {"brf": sel.get("brf_ref"), "bor": sel.get("bor_ref")},
        "unknown_values": unknown,
        "missing_required": missing_required(sel, axes),
        "compatibility": issues,
        "blocking": blocking,
        "direction_rules": merged_direction,
        "v2_consumers": _v2_consumers(merged_direction),
        "ok": not blocking and not unknown,
    }
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("selection")
    parser.add_argument("--taxonomy", default=None, help="Optional YAML taxonomy override")
    parser.add_argument("--rules", default=None, help="Optional YAML rules override")
    args = parser.parse_args(argv)
    try:
        raw = json.loads(Path(args.selection).read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError("input JSON must be an object")
        sel, artifacts = _extract_payload(raw)
        taxonomy = load_yaml(Path(args.taxonomy)) if args.taxonomy else None
        rules = load_yaml(Path(args.rules)) if args.rules else None
        report = check(sel, taxonomy, rules, artifacts=artifacts)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False))
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not report["blocking"] else 1


if __name__ == "__main__":
    sys.exit(main())
