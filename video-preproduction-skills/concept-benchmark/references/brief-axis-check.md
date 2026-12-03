<!-- Ported from: contents-production-skills/concept-intake-design/references/combination-rules.md (blob 0b11e02ca343d58e17145963ea81c0ac419ea1f2), concept-rules.yaml (blob e36857d70342feb60b3b4a569347a3c35f7aad7d), concept-taxonomy.yaml (blob 6aca22a99287fb1670aa997423d06dd7f662850f) at HEAD fcb657ed602d1c2687640d6e9c2e77369219d4da -->
# 브리프 축·충돌 검사 (`concept_check.py`)

`concept-benchmark`가 P0에서 `BRF`(브리프)를 잠근 뒤 `BMK-nn` 벤치마킹과 `BOR`(차용 원장) 작성 전에 **선택 축의 누락·미등록 값·호환성 충돌**을 점검하고, 적용 가능한 **연출 규칙 팩(`direction_rules`)**을 추출하는 참고 문서다.

## 1. 언제·어떻게 실행하나

1. `BRF`에서 목적·대상·포맷·길이·화면비·제작 방식·서사·감정 곡선·연출 축과 고정 제약(`constraints`, 예: `no_speech`)을 정리한다.
2. `BMK-nn` 사례 조사와 `BOR` 구조 잠금에 들어가기 전에 `video-preproduction-skills` 루트에서 읽기 전용 검사를 실행한다.
   ```sh
   python3 scripts/concept_check.py brf-selection.json
   ```
   - **병합 분류(v2)로 검사하려면 `--v2`를 붙인다**: `python3 scripts/concept_check.py --v2 brf-selection.json`. 기본(내장 분류)은 `genre_profile.py`가 쓰는 확장 값(`subgenre.revenge_betrayal`, `hook.status_reversal_hook`, `content_kind`, `device` 등)을 `unknown_values`로 보고한다. 장르 판정 경로(S0)의 값을 검사하면 `--v2`를 쓴다.
   - 입력 JSON은 선택 객체 자체이거나 `{"brf_ref": "BRF@v1", "bor_ref": "BOR@v1", "selection": { ... }}` 형태를 받는다.
   - 종료 코드: `0` = 차단 오류(`blocking`) 없음, `1` = 차단 오류(`error`) 잔존, `2` = 입력 읽기/형식 오류.
3. **판정 처리:**
   - `missing_required`: P0에서 잠가야 할 필수 축 누락. 미정이면 `BRF`의 미정 항목으로 명시하거나 사용자 확인이 필요하면 감독에게 반환한다.
   - `blocking` (`severity: error`): `BMK`/`BOR` 진행을 차단한다. `override: true` 규칙만 사용자가 의도적 혼합으로 승인했을 때 `overrides`에 규칙 ID를 넣어 통과시킬 수 있으며, `BRF` 고정 제약에 사유를 남긴다. **`C003`·`C006`·`C100`은 override 불가**다.
   - `warn` / `info`: 진행은 가능하지만 `BRF` 고정 제약 또는 `BOR` 변주 메모에 주의 사항으로 남긴다.
   - `direction_rules`: `BOR`의 고유·변주 항목과 후속 부서(`WLD#forbidden`, `PRP`, `WRD`, `SCR`, `PLT`, `CNT`, `LOOK`, `SND`) 제약으로 전달한다.

**경계:** 이 검사는 축 분류표와 정적 호환성 규칙만 검증한다. 시장 수요·조회수·`BMK` 관측이나 `QA1` 시청자 반응 검수를 대신하지 않는다.

## 2. 브리프 선택 축 (`selection_order`)

필수 축(`●`)이 비어 있으면 `missing_required`에 보고된다(`duration`은 `duration_custom_s`로 대체 가능).

| 순서 | 축 ID | 이름 | 필수 | 선택/상한 | 주요 항목 ID 예시 |
|---|---|---|---|---|---|
| 1 | `format` | 콘텐츠 형식 | ● | 1개 | `short_drama`, `web_drama`, `short_film`, `sketch_comedy`, `short_doc`, `brand_film`, `music_video`, `anim_2d`, `vlog`, `interview`, `pov_video`, `meme` 등 12그룹 |
| 2 | `culture_style` | 문화권·드라마 스타일 | ○ | 1개 | `k_drama`, `kr_makjang`, `jp_pure_romance`, `cn_xianxia`, `us_sitcom`, `nordic_noir` 등 22종 |
| 3 | `era` | 시대·시대감 | ○ | 1개 | `joseon`, `three_kingdoms_kr`, `ancient_china`, `medieval_europe`, `c19`, `y1970s`, `y1980s`, `y1990s`, `y2k`, `present`, `near_future`, `y2010s`, `far_future` |
| 4 | `genre` | 핵심 장르 | ● | 최대 2개 | `romance`, `melodrama`, `horror`, `thriller`, `fantasy`, `sf`, `action`, `comedy`, `satire`, `drama`, `mystery` |
| 5 | `subgenre` | 하위 장르 | ○ | 최대 3개 | `first_love`, `zombie`, `survival`, `time_loop`, `black_comedy`, `romcom`, `social_satire` 등 |
| 6 | `romance_concept` | 로맨스 콘셉트 | ○ | 1개 | `classic_romance`, `timeslip_romance`, `contract_marriage`, `enemies_to_lovers` 등 24종 |
| 7 | `world` | 세계관 | ○ | 1개 | 기본(`reality`, `alt_history`, `magic`, `apocalypse`, `isekai_base`) + 판타지/세계관(`high_fantasy`, `urban_fantasy`, `murim_world`, `xianxia_world`, `system`, `cyberpunk_world` 등 24종) |
| 8 | `story_nature` | 이야기 성격 | ○ | 1개 | `makjang`, `cider`, `revenge`, `growth_drama`, `healing_drama`, `locked_room`, `fake_documentary`, `slice_of_life` 등 23종 |
| 9 | `setting` | 소재·배경 | ○ | 최대 3개 | `school`, `workplace`, `cafe`, `convenience_store`, `subway`, `apartment`, `courtroom`, `police_station` 등 |
| 10 | `relationship` | 인물 관계 | ○ | 최대 2개 | `first_love_rel`, `enemies`, `contract_marriage_rel`, `rival`, `family`, `ex_lovers`, `boss_subordinate` 등 |
| 11 | `narrative` | 서사 구조 | ● | 1개 | `ending_first`, `twist`, `mystery_payoff`, `time_loop_structure`, `countdown`, `escalation`, `emotional_reversal`, `foreshadow_payoff`, `parallel`, `open_ending`, `reverse_causality`, `repetition_variation` |
| 12 | `direction` | 연출 콘셉트 (8개 하위 축) | ● | 그룹별 1개 | 아래 표 참조 |
| 13 | `emotion_arc` | 감정 곡선 | ● | 1~3개 | `moved`, `tension`, `laughter`, `empathy`, `shock`, `flutter`, `catharsis`, `sadness`, `bitterness`, `lingering`, `curiosity`, `anxiety`, `fear`, `nostalgia`, `comfort`, `thrill` |
| 14 | `visual_aesthetic` | 시각적 미학 | ○ | 1개 | `retro_analog`, `cinematic_aes`, `noir_aes`, `dreamy`, `highteen`, `minimal`, `vintage_film`, `y2k_aes`, `cyber_neon`, `fairytale` |
| 15 | `production_method` | 제작 표현 방식 | ● | 1개 | `live_action_ai`, `two_d_anim`, `three_d_anim`, `stickman_method`, `live_animatic_method`, `stop_motion_method`, `motion_comic_method`, `stills_only` |
| 16 | `hook` | 후킹 전략 | ○ | 1개 | `cold_open_ending`, `shock_line`, `question_caption`, `visual_anomaly`, `countdown_caption`, `relatable_situation`, `twist_tease` |
| 17 | `duration` | 영상 길이 | ● | 1개 | `s15` (15s), `s30` (30s), `s60` (60s), `s90` (90s) 또는 `duration_custom_s` |
| 18 | `aspect` | 화면비 | ● | 1개 | `r9_16`, `r16_9`, `r1_1`, `r4_5` |

### `direction` 8개 하위 축

| 하위 축 (`direction.<group>`) | 항목 ID |
|---|---|
| `texture` (영상 질감) | `photoreal`, `cinematic`, `film_look`, `vhs`, `retro`, `documentary_style` |
| `viewpoint` (시점) | `pov`, `third_person`, `cctv`, `bodycam`, `drone` |
| `camera` (카메라) | `one_take`, `handheld`, `locked_off`, `long_take`, `fast_camera` |
| `expression` (화면 표현) | `live_action`, `two_d`, `three_d`, `stop_motion_expr`, `motion_comic_expr`, `live_animatic` |
| `edit_rhythm` (편집 리듬) | `hyper_montage`, `rhythmic_cut`, `match_cut`, `jump_cut`, `long_take_based` |
| `color_light` (색채·조명) | `noir`, `high_key`, `low_key`, `neon`, `pastel`, `black_white` |
| `reality` (현실성) | `hyperrealism`, `surrealism`, `magical_realism`, `dreamlike` |
| `sound` (사운드) | `silent`, `dialogue_driven`, `narration_driven`, `music_driven`, `asmr_sound` |

## 3. 호환성 충돌 규칙 (`compatibility`)

`when`의 모든 조건이 일치하면 규칙이 발동한다(목록 값은 그중 하나만 맞아도 일치).

| ID | 심각도 | override | 조건 | 설명 / 권장 조치 |
|---|---|---|---|---|
| `C001` | error | 가능 | `production_method=stickman_method` ∧ `direction.texture=photoreal` | 스틱맨과 포토리얼 질감 충돌. 질감을 레트로/필름룩으로 바꾸거나 제작 방식을 실사로 변경. |
| `C002` | warn | 가능 | `production_method∈[two_d_anim, three_d_anim, stop_motion_method, motion_comic_method]` ∧ `direction.reality=hyperrealism` | 애니메이션 계열에 극사실주의는 결과 편차가 큼. |
| `C003` | error | **불가** | `direction.viewpoint=cctv` ∧ `direction.camera∈[fast_camera, handheld]` | CCTV는 고정 화각 전제. `locked_off`로 변경 필요. |
| `C004` | warn | 가능 | `direction.viewpoint=pov` ∧ `direction.camera=locked_off` | 1인칭 POV에 고정 카메라는 체감이 약함(`handheld` 권장). |
| `C005` | error | 가능 | `direction.color_light=black_white` ∧ `visual_aesthetic=cyber_neon` | 흑백 조명과 사이버 네온 미학 충돌. |
| `C006` | error | **불가** | `format∈[interview, talk_show, podcast_video, street_interview, debate, counseling, lecture]` ∧ `direction.sound=silent` | 말이 핵심인 형식에 무성 사운드 불가. |
| `C007` | warn | 가능 | `format∈[short_doc, human_doc, observational_doc, nature_doc, history_doc, crime_doc]` ∧ `world∈[magic, high_fantasy, isekai, isekai_base, xianxia_world, murim_world, system]` | 다큐 형식에 판타지 세계관 — `fake_doc`/`mockumentary` 권장. |
| `C008` | warn | 가능 | `duration=s15` ∧ `narrative∈[parallel, time_loop_structure]` | 15초에 평행 서사/타임루프는 정보량 과다(30초 이상 권장). |
| `C009` | warn | 가능 | `duration∈[s15, s30]` ∧ `format∈[miniseries, omnibus, short_film, web_drama]` | 형식 대비 길이 짧음 — 회차 분할 또는 길이 확대 검토. |
| `C010` | warn | 가능 | `direction.sound=asmr_sound` ∧ `direction.edit_rhythm=hyper_montage` | ASMR 사운드와 초고속 몽타주 리듬 상충. |
| `C011` | info | 가능 | `genre=horror` ∧ `emotion_arc=laughter` | 호러 코미디 의도적 장르 혼합 기록. |
| `C012` | warn | 가능 | `era∈[joseon, three_kingdoms_kr, ancient_china, medieval_europe]` ∧ `world∈[cyberpunk_world, system, game_fantasy]` | 역사 시대 + 고기술/게임 세계관(퓨전 의도 시 `overrides` 기록). |
| `C013` | warn | 가능 | `direction.camera∈[one_take, long_take]` ∧ `production_method=live_action_ai` | AI 실사 원테이크/롱테이크는 클립 길이 제한으로 이어붙이기 설계 필요. |
| `C014` | warn | 가능 | `direction.sound=silent` ∧ `format∈[music_video, lyric_video, dance_film]` | 음악 형식에 무성 사운드 선택 경고. |
| `C015` | info | 가능 | `culture_style∈[kr_makjang, telenovela, turkish_melo]` ∧ `emotion_arc=laughter` | 격정 멜로 + 웃음 목표 — 패러디 톤 해석. |
| `C016` | warn | 가능 | `direction.edit_rhythm=long_take_based` ∧ `duration=s15` | 15초에 롱테이크 중심 편집은 컷 1~2개뿐이라 후킹 약화 우려. |
| `C100` | error | **불가** | `constraints`에 `no_speech` 포함 ∧ `direction.sound∈[dialogue_driven, narration_driven]` | 코드 규칙: 무대사 제약과 대사/내레이션 중심 사운드 충돌(`silent`/`music_driven`/`asmr_sound`로 변경). |

## 4. 연출 규칙 팩 (`direction_rules`) 및 v2 산출물 연결

일치하는 팩의 목록 규칙은 합집합으로 합치고, 단일 값(`emotion_intensity`)은 먼저 적용된 팩 값을 유지한다.

| 팩 ID | 조건 | 생성 규칙 키 | v2 주요 소비 아티팩트·게이트 |
|---|---|---|---|
| `D_kr_melo_1990s` | `era=y1990s` | `props_wardrobe`, `forbidden_props`, `acting_dialogue`, `color_texture`, `music_sfx`, `emotion_intensity`, `camera_edit`, `conflict_pattern` | `BOR`, `WLD#forbidden`, `PRP`, `WRD`, `SCR`, `CNT`, `LOOK`, `SND`, `QA5` |
| `D_joseon` | `era=joseon` | `props_wardrobe`, `forbidden_props`, `acting_dialogue`, `color_texture`, `music_sfx`, `emotion_intensity`, `camera_edit`, `conflict_pattern` | 상동 |
| `D_y2k` | `era=y2k` | `props_wardrobe`, `forbidden_props`, `color_texture`, `music_sfx`, `camera_edit` | `BOR`, `WLD#forbidden`, `PRP`, `WRD`, `LOOK`, `SND`, `CNT`, `QA5` |
| `D_near_future` | `era=near_future` | `props_wardrobe`, `color_texture`, `music_sfx` | `PRP`, `WRD`, `LOOK`, `SND` |
| `D_k_drama` | `culture_style=k_drama` | `acting_dialogue`, `camera_edit`, `conflict_pattern`, `emotion_intensity` | `BOR`, `PLT`, `SCR`, `CNT` |
| `D_kr_makjang` | `culture_style=kr_makjang` | `acting_dialogue`, `camera_edit`, `music_sfx`, `conflict_pattern`, `emotion_intensity` | `BOR`, `PLT`, `SCR`, `CNT`, `SND` |
| `D_jp_pure` | `culture_style=jp_pure_romance` | `acting_dialogue`, `color_texture`, `camera_edit`, `emotion_intensity` | `SCR`, `LOOK`, `CNT` |
| `D_nordic_noir` | `culture_style=nordic_noir` | `color_texture`, `music_sfx`, `camera_edit`, `conflict_pattern` | `BOR`, `PLT`, `LOOK`, `SND`, `CNT` |
| `D_cn_xianxia` | `culture_style=cn_xianxia` | `props_wardrobe`, `color_texture`, `music_sfx`, `camera_edit` | `PRP`, `WRD`, `LOOK`, `SND`, `CNT` |
| `D_us_sitcom` | `culture_style=us_sitcom` | `acting_dialogue`, `camera_edit`, `music_sfx` | `SCR`, `CNT`, `SND` |
| `D_stickman` | `production_method=stickman_method` | `props_wardrobe`, `acting_dialogue`, `camera_edit`, `music_sfx` | `PRP`, `SCR`, `CNT`, `SND` |
| `D_live_animatic` | `production_method=live_animatic_method` | `camera_edit`, `music_sfx` | `CNT`, `SND` |
| `D_comedy` | `genre=comedy` | `camera_edit`, `music_sfx` | `CNT`, `SND` |
| `D_horror` | `genre=horror` | `color_texture`, `camera_edit`, `music_sfx` | `LOOK`, `CNT`, `SND` |

특히 `forbidden_props`는 `BOR`의 배제 조건, `WLD#forbidden`, `PRP`/`SCR`/`STB` 및 `QA5`(금지 목록 위반) 검사의 입력으로 넘긴다.
