# 19 — 장르 분류 체계: 축, 전수 목록, 수집·검증 절차

- 문서 ID: `DES-19` · 상태: `draft-r1` · 작성일: 2026-12-01
- 총괄: [장르 인식 오케스트레이션 설계](../../../docs/superpowers/specs/2026-12-01-genre-aware-orchestration-design.md)
- 정본 범위: 축 목록(기존 18축 + 신규), 장르·형식·트로프 시드 카탈로그, 수집원과 검증 규칙, 항목 양식, 신규 호환성 규칙. 판정 알고리즘은 [DES-18](18-genre-profile-and-routing.md), 연출 지시는 [DES-20](20-genre-direction-rag.md).
- 기존 정본: [브리프 축·충돌 검사](../../concept-benchmark/references/brief-axis-check.md) + `scripts/concept_check.py`(내장 분류 [O])
- 표기: 시드 항목은 전부 **[I] `status: seed`**. §3 수집에서 출처 2건 이상이 확인되면 `verified`로 올린다.

## 1. 설계 원칙

1. **장르는 한 줄 목록이 아니라 여러 축의 조합이다.** "90년대 한국 멜로 쇼츠 3D 애니"는 `style_era × culture_style × genre × platform × medium_family`의 조합이다. 축마다 연출에 주는 영향이 다르므로 섞지 않는다.
2. **별개 항목의 기준은 연출 차이다.** 두 이름이 같은 연출 지시를 낳으면 별칭으로 합친다(예: "로코" = `romcom`). 시청자가 기대하는 장면·리듬·화면이 다르면 별개로 둔다(예: `contract_marriage`와 `fake_dating`은 갈등 축이 달라 분리).
3. **정본은 하나.** `concept_check.py`의 내장 분류를 `genre-kb/taxonomy/*.yaml`로 추출하고, 스크립트는 `--taxonomy`로 그 파일을 읽는다. 내장 기본값은 YAML과 동치임을 테스트로 고정한다(총괄 M0).
4. **고유명사는 ID가 아니다.** 스튜디오·감독·작가 이름은 `aliases`에만 들어가고 항목 ID는 묘사형으로 짓는다.
5. **성인 등급 장르는 제외한다**(총괄 §12). `audience_rating`은 폭력·공포 강도 조절용이다.

## 2. 축 목록

### 2.1 기존 축 (유지, 값 확장)

| 축 | 변경 |
|---|---|
| `format` | 12그룹에 추가: `micro_drama`(세로 마이크로드라마), `ai_drama_series`, `feature_film`, `short_film`(기존), `anime_episode`, `motion_comic`, `webtoon_video`, `animatic`, `trailer_teaser`, `fan_film`, `sketch_comedy`(기존), `music_video`(기존), `explainer` |
| `culture_style` | 22종에 추가(§4.5): `tw_idol_drama`, `th_lakorn`, `tr_dizi`, `in_serial`, `latam_telenovela`, `uk_period`, `us_prestige`, `us_procedural`, `jp_asadora`, `jp_late_night`, `cn_palace`, `cn_ceo_microdrama`, `kr_web_drama`, `kr_weekend_family`, `kr_daily_drama` |
| `era` | **이야기 배경 시대 전용**으로 의미 고정. 제작 시대 느낌은 `style_era`로 이동 |
| `genre` | 11종에 추가: `crime`, `historical`, `war`, `sports`, `music_genre`, `family`, `coming_of_age`, `slice_of_life`, `disaster`, `western`, `martial_arts`, `medical`, `legal`, `political`, `adventure`, `supernatural`, `psychological`, `musical` |
| `subgenre` | §4.3·§4.4 트로프 카탈로그로 확장(약 80종) |
| `production_method` | 추가: `cutout_anim`, `rotoscope`, `pixel_art`, `claymation_look`, `paper_cut_look` |
| `duration` | 프리셋 `s15~s90` 유지 + `duration_s` 정수 필수화. 구간 판정은 `length_class` |
| `hook` | 추가: `in_media_res`, `pov_address`, `before_after`, `sound_hook`, `text_promise`, `face_first_emotion`, `cliffhanger_recall` |

### 2.2 신규 축

| 축 | 필수 | 상한 | 값 | 비고 |
|---|---|---|---|---|
| `medium_family` | ● | 1 | `live_action`, `anim_2d`, `anim_3d`, `comic`, `animatic`, `stills`, `mixed` | 경로 결정 축. `production_method`의 상위 |
| `platform` | ● | 1(주) + 1(부) | `youtube_longform`, `youtube_shorts`, `ig_reels`, `tiktok`, `naver_clip`, `x_video`, `ott_series_style`, `festival_short`, `none` | 부 플랫폼은 리컷 계획용 |
| `length_class` | 계산 | 1 | `clip`(≤20s), `micro_ep`(≤3m, 세로 마이크로드라마 회차·쇼츠), `short_ep`(≤15m, 숯폼 드라마·웹드라마), `mid_ep`(≤35m, 미드폼), `long_ep`(≤75m, 롱폼 회차), `feature`(>75m, 장편·몰아보기) | `duration_s`(회당)에서 파생. 구간은 나무위키 「숯폼 드라마」의 롱폼≈60분·미드폼≈20~30분·숯폼≈10분·마이크로 1~2분 용법에 맞춤 [O] |
| `target_orientation` | ○ | 1 | `male_oriented`, `female_oriented`, `mixed` | 웹소설 유래 장르의 연출 기대를 가른다(성취·먼치킨 vs 관계·로맨스를 통한 성취). 추정 기본값은 하위 장르 항목의 `default_orientation` |
| `episode_structure` | ○ | 1 | `single`, `serial_episode`, `compilation`, `anthology` | DES-17 연결 |
| `style_era` | ○ | 1 | `y1970s_look`, `y1980s_look`, `y1990s_kdrama_look`, `y1990s_jdrama_look`, `y1990s_us_tv_look`, `y2000s_kdrama_look`, `y2000s_jdrama_look`, `y2000s_us_tv_look`, `y2010s_kdrama_look`, `y2k_web_look`, `modern_ott_look`, `silent_film_look`, `technicolor_look` | 제작 시대 화면 관습 |
| `audience_rating` | ○ | 1 | `all`, `teen`, `mature` | 폭력·공포 표현 강도 |
| `locale` | ○ | 1 | `ko`, `en`, `ja`, `zh`, `es`, … | 대사·자막 언어 |
| `anim_style` | ○ | 1 | §4.6 | `medium_family∈{anim_2d, anim_3d, comic}`일 때만 |
| `content_kind` | ○ | 1 | `ad_type`: `perfume_beauty`, `auto`, `food_bev`, `tech_launch`, `fashion`, `comedic_bigspot`, `ugc_creator`, `app_service`, `local_business`, `public_campaign` · `mv_type`: `performance`, `live_session`, `kpop_concept`, `story_mv`, `ai_mv`, `lyric`, `indie_lofi`, `visualizer` · `doc_type`: `history`, `true_crime`, `science`, `nature`, `human`, `mystery`, `economy`, `investigative`, `culture_history` · `creator_type`: `movie_recap`, `storytime`, `video_essay`, `reaction`, `countdown`, `how_to`, `asmr`, `challenge`, `mukbang` | 비드라마 소재 유형(2026-12-04). 함의: `ad_type`→`format.cf`, `mv_type`→`format.music_video`, `doc_type`→`format.short_doc`, `video_essay`·`movie_recap`·`how_to`·`countdown`→`format.explainer`. 드라마 소재는 기존 `subgenre`/`genre`를 쓴다. 근거: `prompt-guides/_research/flucto-market/REPORT.md` |
| `device` | ○ | 2 | `cold_open`, `twist_end`, `pov_first_person`, `found_cctv`, `one_take`, `serial_cliff`, `split_screen`, `before_after`, `problem_solution`, `testimonial`, `macro_hero`, `sensory_asmr`, `comedic_escalate`, `mini_drama_wrap`, `performance_cut`, `choreo_wide`, `lyric_typo`, `concept_world`, `ai_morph`, `archival_recon`, `map_data_anim`, `interview_led`, `observational`, `timeline_invest`, `countdown_list`, `reaction_frame`, `cinematic_grade` | 연출 구조(2026-12-04). **경로를 바꾸지 않는다** — 프롬프트 카드 선택과 콜시트 연출 지시(DES-18 §5.2·§8)에만 쓴다. 매체·사운드로 표현되는 구조(2D/3D 애니, 모션코믹, 스틸 내레이션, 무성, 수묵)는 기존 `medium_family`·`direction.sound`·`visual_aesthetic`를 재사용한다 |

## 3. 수집원과 수집 절차 (장르 전수 파악)

### 3.1 수집원 (신뢰 순)

| ID | 수집원 | 얻는 것 | 방법 | 상태 |
|---|---|---|---|---|
| S1-a | Higgsfield Short Drama | **장르 분류 없음 [O]**. 장르는 룩 15종(실사 6·2D 4·3D 5) 추천에만 간접 사용 → `medium_family`·`anim_style`·`visual_aesthetic` 근거 | agbrowse Profile 2 로그인 화면 + Higgsfield MCP 워크플로 열람 | **완료** — [조사 노트](../../../docs/research/2026-12-01-higgsfield-short-drama-genre-survey.md) |
| S1-b | 마이크로드라마 앱 카테고리(ReelShort, DramaBox, ShortMax, FlexTV, GoodShort 등) | 세로 숏드라마 트로프·태그 | 공개 웹 카테고리 페이지(`web-ai`/Obscura) | 공개 페이지만. **S1-a에 분류가 없어 S2와 함께 주 수집원** |
| S1-c | OTT 장르 목록(Netflix, TVING, Wavve, Disney+, U-NEXT 등) | 롱폼 드라마·영화 장르 | 공개 장르 페이지 | 공개 페이지만 |
| S1-d | 작품 DB 태그(MyDramaList, AniList, MAL, IMDb 장르, 네이버·카카오 웹툰 장르) | 문화권별 하위장르·트로프 | 공개 목록 | 공개 페이지만 |
| S1-e | 나무위키(장르 분류 트리, 웹소설 장르 목록·태그, 숯폼 드라마) · 위키백과(영화·TV 장르) | 한국어 장르 어휘·분류 구조·길이 용어 | 본문 읽기(나무위키는 사용자 Chrome 세션) | **1차 완료** — [웹 조사 노트](../../../docs/research/2026-12-01-genre-web-survey.md) |
| S2 | YouTube 제목 코퍼스 | 실제 AI 드라마·숏드라마 제목에 쓰인 장르 어휘 | `flucto search/discover --json` 결과 제목 n-gram 빈도 | 실행 가능 [O] |
| S3 | 기존 분류(`concept_check`) | 시드 | 저장소 | [O] |
| S4 | 작법서·영화학 분류 | 장르 정의·관습 | 사용자 제공 발췌(`flucto craft build --book-extracts`) | 선택 |

### 3.2 절차

```
1. 수집     각 수집원 → raw_terms.csv (term, lang, source_id, url, captured_at, context)
2. 정규화   NFKC, 소문자, 복수형/조사 제거, 번역 대응표(ko↔en↔ja↔zh) 부착
3. 군집     같은 뜻 묶기: (a) 별칭 사전 일치 (b) 번역 일치 (c) 모델 판단(정의 비교) → 후보 묶음
4. 배정     묶음마다 축 결정: 매체/형식/장르/하위장르/트로프/문화권/시대 중 어디인가 (§1-2 기준)
5. 분리시험 같은 축 안 두 항목이 연출 차이가 있는지: 각 항목의 "구별 마커"(§5)가 2개 이상 다르면 분리
6. 검증     출처 2건 이상(서로 다른 수집원) → verified, 1건 → seed, 0건(내부 제안) → proposal
7. 게시     genre-kb/taxonomy/<axis>.yaml 갱신 + 변경 기록 + concept_check 동치 테스트
```

S2 제목 코퍼스는 "사람들이 실제로 무엇을 만드는가"의 빈도 근거로 쓴다. 웨이브 우선순위(총괄 §10)를 정할 때 빈도 상위 트로프를 앞에 둔다.

### 3.3 커버리지 리포트

`genre-kb/tools/taxonomy_report.py`가 축별 항목 수, `verified` 비율, 카드 보유 여부(DES-20), 코퍼스 표본 수(DES-21)를 한 표로 낸다. 이것이 사용자가 요청한 "적용된 것 / 안 된 것" 전수 대조표의 기계판이다.

## 4. 시드 카탈로그

표의 "구별 마커"는 그 항목을 화면에서 알아볼 수 있게 하는 관습이다. 실제 연출 지시는 DES-20 카드에서 근거와 함께 만든다.

### 4.1 매체·형식 (`medium_family`, `format`)

| ID | 한국어 | 구별 마커 |
|---|---|---|
| `live_action` | 실사 | 실제 인물·공간의 사진적 연속성 |
| `anim_2d` | 2D 애니메이션 | 선화·셀 채색, 작화 타이밍(홀드·스미어), 과장된 연기 |
| `anim_3d` | 3D 애니메이션 | 입체 셰이딩, 카메라 자유도, 스쿼시·스트레치 |
| `comic` / `motion_comic` | 만화·모션코믹 | 칸·말풍선·효과선, 패널 간 전환, 제한적 움직임 |
| `webtoon_video` | 웹툰 영상 | 세로 스크롤 리듬, 칸 사이 여백, 내레이션 박스 |
| `animatic` | 애니매틱 | 정지 패널 + 시간화(홀드·팬·줌), 러프 질감 허용 |
| `stills` | 스틸 전용 | 사진/일러스트 + 켄 번스 + 내레이션 |
| `micro_drama` | 세로 마이크로드라마 | 9:16, 1~3분 회차, 매 회차 끝 클리프행어, 빠른 폭로 |
| `ai_drama_series` | AI 드라마 연재 | 회차·몰아보기, 생성 영상 + 내레이션/자막 비중 높음 |
| `web_drama` | 웹드라마 | 5~20분 회차, 청춘·로맨스 비중 |
| `short_film` | 단편영화 | 단일 사건, 여운 엔딩 |
| `feature_film` | 장편(풀무비) | 3막, B플롯, 30분 초과 |
| `anime_episode` | 애니 에피소드 | 오프닝·아이캐치·다음화 예고 관습 |
| `trailer_teaser` | 예고편 | 몽타주, 텍스트 카드, 음악 히트 |
| `fan_film` | 팬무비 | 기존 IP 관습 재현(권리 주의) |
| `sketch_comedy` | 콩트 | 상황 설정 → 고조 → 펀치라인 |
| `music_video` | 뮤직비디오 | 음악 주도, 비트 편집 |
| `explainer` | 설명형 | 내레이션 주도, 그래픽 |

### 4.2 핵심 장르 (`genre`, 29종)

`romance`, `melodrama`, `comedy`, `drama`, `horror`, `thriller`, `mystery`, `crime`, `action`, `adventure`, `fantasy`, `sf`, `historical`, `war`, `sports`, `music_genre`, `family`, `coming_of_age`, `slice_of_life`, `disaster`, `western`, `martial_arts`, `medical`, `legal`, `political`, `supernatural`, `psychological`, `musical`, `satire`

### 4.3 AI 숏드라마·마이크로드라마 트로프 (`subgenre`/`story_nature`/`romance_concept`)

수집원 S1-a/S1-b/S2에서 검증할 시드다. 한국어 별칭은 YouTube AI 드라마 제목 어휘 기준이다.

| ID | 한국어 별칭 | 구별 마커 |
|---|---|---|
| `ceo_romance` | 재벌·CEO 로맨스, 대표님 | 계급 격차, 사무실/펜트하우스, 과시적 소품 |
| `hidden_identity` | 신분 숨김, 정체 공개 | 수모 → 정체 공개 → 응징의 3단 |
| `secret_heir` | 숨겨진 후계자, 재벌 3세 | 혈통 공개 장면, 가문 회의 |
| `son_in_law_revenge` | 데릴사위·무시당한 사위 사이다 | 가족 연회 모욕, 반전 전화 한 통 |
| `war_god_returns` | 전신 귀환, 용왕 | 귀환 첫 장면 위압, 부하 집단 경례 |
| `revenge_betrayal` | 배신 복수 | 배신 장면 → 몰락 → 역전 |
| `regression` | 회귀 | 죽음/실패 후 과거 깨어남, 미래 지식 활용 |
| `rebirth_revenge` | 환생 복수 | 전생 기억 플래시, 같은 사건 다르게 선택 |
| `transmigration` | 빙의 | 소설/게임 속 인물, 원작 결말 회피 |
| `villainess` | 악녀 | 악역 자각, 파멸 플래그 회피 |
| `contract_marriage` | 계약 결혼 | 계약서 장면, 동거 규칙 |
| `fake_dating` | 가짜 연애 | 공개 연기 vs 사적 진심 |
| `secret_baby` | 비밀 아이, 임신 도주 | 수년 후 재회, 닮은 아이 |
| `divorce_regret` | 후회물, 이혼 후회 | 떠난 뒤 가치 깨달음, 매달림 역전 |
| `cinderella` | 신데렐라 | 하층 → 상층 진입, 변신 장면 |
| `makeover_ugly_duckling` | 역변·외모 반전 | 변신 공개 시퀀스 |
| `sweet_pet_romance` | 달달물 | 저갈등, 소소한 설렘 |
| `age_gap` | 나이 차 로맨스 | — (verify) |
| `second_chance` | 재회 로맨스 | 과거 회상 교차 |
| `enemies_to_lovers` | 혐관 | 언쟁 리듬 → 균열 |
| `office_romance` | 사내 연애 | 비밀 유지 긴장 |
| `campus_romance` | 캠퍼스 | 청춘 톤 |
| `idol_romance` | 아이돌 | 무대/팬 시선 |
| `werewolf_alpha` | 늑대인간·알파 | 운명의 짝, 무리 서열 |
| `vampire_romance` | 뱀파이어 | 금기·밤 |
| `mafia_romance` | 마피아 로맨스 | 위험한 보호자 |
| `palace_intrigue` | 궁중 암투 | 후궁 서열, 독살·누명 |
| `xianxia_cultivation` | 선협·수련 | 경지 돌파, 비검 |
| `murim` | 무협·무림 | 문파, 비급 |
| `system_game` | 시스템·상태창 | 화면 UI 오버레이 |
| `apocalypse_survival` | 아포칼립스 생존 | 자원 쟁탈, 집단 규칙 |
| `zombie` | 좀비 | 감염 규칙 |
| `death_game` | 데스게임 | 규칙 공지, 탈락 |
| `time_loop` | 타임루프 | 같은 장면 반복 변주 |
| `time_slip` | 타임슬립 | 시대 충돌 |
| `body_swap` | 영혼 체인지 | 행동 불일치 코미디 |
| `school_bully_revenge` | 학폭 복수 | 가해자 몰락 |
| `family_makjang` | 출생의 비밀, 막장 | 폭로·뺨·물컵 |
| `inheritance_war` | 유산 싸움 | 유언장 공개 |
| `courtroom_reversal` | 법정 반전 | 결정적 증거 제출 |
| `medical_genius` | 천재 의사 | 수술실 역전 |
| `chef_cooking` | 요리 | 조리 클로즈업 몽타주 |
| `healing_slice` | 힐링 | 느린 리듬, 자연광 |
| `bl` / `gl` | BL·GL(팬덤 장르) | 관계 텐션 중심, 팬덤 관습 |
| `urban_legend_horror` | 괴담 | 금기 규칙, 점프 스케어 |
| `found_footage` | 파운드 푸티지 | 핸드헬드·바디캠·CCTV 시점 |
| `true_crime_style` | 실화 범죄 재연 | 재연 + 내레이션 + 자료 화면 |
| `heist` | 하이스트 | 팀 소개 몽타주, 계획/실행 교차 |
| `underdog_sports` | 언더독 스포츠 | 훈련 몽타주, 결승 |
| `what_if_history` | 만약 역사 | 대체 역사 내레이션 |
| `pov_story` | POV 상황극 | 1인칭 카메라, 시청자 호칭 |
| `competence_pov` | 1인칭 숙련 POV | 45° 작업대 POV, 장갑/도구, 마이크로 사이클, BGM 0% 폴리 |
| `anti_ad_pov` | 반-광고 현장 POV | 초반 로고·찬양 제거, 공정 시연, 솔직한 단점+추천, 열린 여백 |
| `historical_biography` | 역사·인물 그림동화 | 90% 저채도 수묵+4색 포인트, 심리스 전환, 지연 제목 공개, 고증/문자 가드 (`east_asian_ink_wash` 시각 미학 연계) |

### 4.4 시대·문화권 스타일 (`style_era` × `culture_style`) — 사용자가 직접 언급한 범위

| 조합 ID | 구별 마커 (검증 대상) |
|---|---|
| `y1990s_kdrama_look` | 4:3 또는 레터박스, 소프트 필터, 잦은 줌 인, 피아노/스트링 OST, 명조 자막 |
| `y2000s_kdrama_look` | 16:9 전환기, 고채도 피부, 슬로모션 회상, 발라드 OST 몽타주, 삼각관계·출생의 비밀 |
| `y1990s_jdrama_look` | 트렌디 드라마, 도시 야경, 주제가 엔딩 |
| `y2000s_jdrama_look` | 내레이션 독백, 정적 구도 |
| `y1990s_us_tv_look` | 멀티캠 시트콤, 웃음 트랙 |
| `modern_ott_look` | 저채도 LUT, 얕은 심도, 롱폼 리듬 |

`kr`/`jp`/`us` 드라마 일반 관습은 `culture_style` 카드(`k_drama`, `jp_*`, `us_*`)가 맡고, 시대 카드는 그 위에 겹친다.

### 4.5 문화권 (`culture_style` 추가분 요약)

한국: `k_drama`, `kr_makjang`, `kr_web_drama`, `kr_weekend_family`, `kr_daily_drama`, `sageuk` · 일본: `jp_pure_romance`, `jp_asadora`, `jp_late_night`, `jp_tokusatsu` · 미국/영국: `us_sitcom`, `us_prestige`, `us_procedural`, `uk_period` · 중화권: `cn_xianxia`, `cn_palace`, `cn_ceo_microdrama`, `tw_idol_drama` · 기타: `nordic_noir`, `th_lakorn`, `tr_dizi`, `in_serial`, `latam_telenovela`

### 4.6 애니메이션·만화 스타일 (`anim_style`)

| ID | 묘사 | 별칭 예(이름은 별칭만) |
|---|---|---|
| `shonen_action` | 굵은 선, 임팩트 프레임, 집중선 | 소년만화 |
| `shojo_romance` | 꽃·빛 효과, 큰 눈, 여백 | 순정만화 |
| `iyashikei_soft` | 파스텔, 느린 움직임 | 힐링 애니 |
| `hand_painted_pastoral` | 수채 배경, 자연, 바람 묘사 | "지브리 느낌" |
| `stylized_family_3d` | 둥근 형태, 큰 눈, 따뜻한 조명 | "픽사 느낌" |
| `cel_shaded_3d` | 툰 셰이딩 3D | 셀룩 |
| `chibi_sd` | 2~3등신 코믹 | SD |
| `noir_graphic` | 고대비 흑백 + 포인트 컬러 | 그래픽노블 |
| `korean_webtoon_digital` | 디지털 채색, 세로 칸 | 웹툰체 |
| `manga_screentone` | 흑백 톤, 칸 연출 | 일본 만화 |
| `claymation_look` / `paper_cut_look` / `pixel_art` | 재질 기반 | — |
| `painted_25d` | 회화풍 2.5D, 동화·잔잔한 판타지 | Higgsfield 룩 대응 |
| `classic_2d_feature` | 극장판 고전 2D, 가족·뮤지컬 | Higgsfield 룩 대응 |
| `anthropomorphic_3d` | 동물 의인화 3D | "퍼리" |
| `painterly_3d` | 회화풍 3D, 에픽 판타지·스팀펑크 | Higgsfield 룩 대응 |
| `glossy_cgi_xianxia` | 광택 CGI, 선협·궁중 | "중국 3D 애니" |
| `noir_3d` | 저조도 3D, 범죄·복수 | Higgsfield 룩 대응 |

실사 룩 중 `dark_academia`(고딕·미스터리·고택)는 `visual_aesthetic`에 추가한다. 룩 대응의 근거는 [Higgsfield 조사 노트](../../../docs/research/2026-12-01-higgsfield-short-drama-genre-survey.md) §2다.

### 4.7 웹소설 유래 하위 장르 (AI 드라마 어휘의 주원천)

출처: 나무위키 「웹소설/장르/목록」 112개 [O]. 웹드라마·AI 드라마·마이크로드라마 제목이 이 어휘를 그대로 쓴다 [I]. §4.3과 겹치는 항목은 별칭으로 합치고, 아래는 §4.3에 없던 것만 추가한다. `orient`는 `default_orientation`.

| ID | 한국어 | orient | 영상 구별 마커(검증 대상) |
|---|---|---|---|
| `hunter_raid` | 헌터물·레이드물 | male | 게이트·던전, 등급 판정 장면, 각성 연출 |
| `constellation` | 성좌물 | male | 시점 밖 관찰자 채팅·메시지 오버레이 |
| `kr_isekai` | 한국식 이세계물 | male | 상태창·시스템, 현실 지식 활용 |
| `mission` / `tower_climb` | 미션물·탑등반물 | male | 규칙 공지 화면, 층·단계 전환 |
| `game_possession` | 게임빙의물 | male | 게임 UI, 원작 지식 독백 |
| `book_possession` | 책빙의물 | mixed | 원작 결말 회피, 독백 자막 |
| `alt_history` | 대체역사물 | male | 역사 사건 갈림 설명 내레이션 |
| `noble_house` | 명가물 | male | 가문 문장·회의, 후계 서열 |
| `modern_fantasy_pro` | 현대 판타지·전문가물 | male | 직업 현장 사실감 + 능력 과시 |
| `corporate` | 기업물 | male | 회의실 반전, 지분·숫자 자막 |
| `entertainment_industry` | 연예계물·남돌물 | mixed | 무대·오디션·대기실 |
| `streamer` | 인방물 | male | 방송 화면 오버레이·채팅 |
| `sports_fantasy` | 스포츠 판타지 | male | 경기 중계 + 능력 시각화 |
| `returnee` | 귀환물 | male | 귀환 첫 장면 위압 |
| `heavenly_demon` | 천마물 | male | 무협 위압, 정파/마교 대비 |
| `delinquent_heir` | 망나니물 | male | 무시당하던 망나니의 반전 |
| `genius` | 천재물 | male | 능력 공개 순간 주변 반응 |
| `academy` | 아카데미물 | mixed | 입학·시험·서열 |
| `dungeon` / `dungeon_keeper` | 던전물·던전운영물 | male | 공간 설계 연출 |
| `oriental_fantasy` | 동양 판타지 | mixed | 동양 신화·요괴 |
| `fusion_martial` | 퓨전 무협·무협 로맨스 | mixed | 무협 + 현대/로맨스 |
| `female_lead_modern_fantasy` | 여주 현판·여주판 | female | 여성 주인공 능력 성장 |
| `villainess_possession` | 악녀 빙의물 | female | 파멸 플래그 회피 (§4.3 `villainess` 하위) |
| `omegaverse` | 오메가버스 | female | 계급 설정 (등급 `teen` 이상, 성적 묘사 제외) |
| `historical_romance` | 사극 로맨스 | female | 궁궐·한복·금혼 |
| `contemporary_romance` | 현대 로맨스 | female | 도시·직장 |
| `male_lead_centric` | 남주물 | female | 남주 시점·집착 서사(수위 조절) |
| `angst` | 피폐물 | female | 고통 지속, 저채도 |
| `regret` | 후회물 | mixed | §4.3 `divorce_regret` 상위 |
| `parenting` / `baby_lead` | 육아물·아기물 | female | 아기 시점, 악당 감화 |
| `gender_swap` | TS물·남녀역전물 | mixed | 정체성 혼란 코미디 |
| `occult` / `quarantine_fiction` / `cosmic_horror` | 오컬트·격리 픽션·코즈믹 호러 | mixed | 규칙형 괴담, 보고서 형식 |
| `picaresque` | 범죄물·피카레스크 | male | 악당 주인공 시점 |
| `espionage_mercenary` | 첩보물·현대 용병물 | male | 작전 브리핑·침투 |
| `hero` / `magical_girl` | 히어로물·마법소녀물 | mixed | 변신 시퀀스 |
| `cyberpunk` / `steampunk` / `space_opera` / `military_sf` | SF 하위 | male | 네온·기계·함대 |

과거 유행 장르(차원이동물·영지물·기갑물·드래곤물 등)는 `status: proposal`로만 둔다. 성인 웹소설은 제외한다.

### 4.8 세로 숯드라마 앱 태그 대응 (DramaBox 50개 [O])

| DramaBox 태그 | 대응 ID |
|---|---|
| CEO, Billionaire, Wealthy, Divine Tycoon | `ceo_romance`, `secret_heir`(+ 신규 `divine_tycoon`: 신급 재벌 과시) |
| Son-in-Law | `son_in_law_revenge` |
| Secret/Concealed Identity | `hidden_identity` |
| Revenge, Avenge, Betrayal, Counterattack, Comeback | `revenge_betrayal` (+ `story_nature:cider`) |
| Underdog Rise | 신규 `underdog_rise` |
| Rebirth, Time Travel | `rebirth_revenge`, `regression`, `time_slip` |
| Contract Marriage, Contract Lover, Marriage Before Love | `contract_marriage` (+ 신규 `marriage_first_love_later`) |
| Werewolf(-ves), Paranormal, Super Power | `werewolf_alpha`, `supernatural`, `hero` |
| Mafia | `mafia_romance` |
| Cinderella | `cinderella` |
| Second-chance Love | `second_chance` |
| Enemies to Lovers | `enemies_to_lovers` |
| Forbidden Love, Love Triangle, Toxic Love/Relationship, Turbulent/Bitter/Sweet/True Love, Soulmate, Destiny | `romance_concept` 값으로 매핑(기존 24종 + 신규 `toxic_love`, `fated_mates`) |
| Strong Female Lead | 신규 특성 태그 `strong_female_lead`(장르가 아닌 **인물 축**, `relationship`에 두지 않고 `character_trait`로) |
| Information Gaps, Misunderstanding | 서사 장치 → `narrative:dramatic_irony`(신규) |
| Suspense, Mystery, Twisted | `thriller`, `mystery`, `narrative:twist` |
| Comedy, Humor, Uplifting Series, Family, Urban, Marriage, Fantasy, Romance | 핵심 장르·설정 축 |

### 4.9 영화·TV 하위장르 보강 (위키백과 [O])

`noir_neo_noir`, `gangster_mafia`, `heist`(§4.3), `police_procedural`, `detective`, `vigilante`, `gothic`, `southern_gothic`, `dark_fantasy`, `urban_fantasy`, `high_fantasy`, `fairy_tale`, `magic_realism`, `science_fantasy`, `paranormal_romance`, `period_romance`, `romantic_thriller`, `soap_opera`, `mystery_box`, `social_thriller`, `political_thriller`, `psychological_thriller`, `techno_thriller`, `superhero`, `disaster`, `spy`, `wuxia`, `swashbuckler`, `black_comedy`, `dramedy`, `comedy_horror`, `zom_com`, `mockumentary`, `anthology`. 형식·양식 축(`style_era`/`visual_aesthetic`)에는 `silent_film_look`, `black_white`, `tokusatsu`를 둔다.

### 4.10 나무위키 분류 축과의 대응

| 나무위키 분류 | 이 문서의 축 |
|---|---|
| 주제별 장르(비극·희극·치유계·디스토피아·하드보일드·신파극 등) | `genre`, `story_nature`, `emotion_arc` |
| 소재별/배경(시대물·유니버스) | `era`, `world`, `setting` |
| 소재별/사건(복수·재난·전쟁·첩보·추방·착각·이혼) | `subgenre`, `story_nature` |
| 소재별/서사(군상극·메타픽션·피폐·착각) | `narrative`, `story_nature` |
| 소재별/연출(리미널 스페이스·스크린라이프·호러·에스테틱) | `direction.*`, `visual_aesthetic` (+ 신규 `format:screenlife`, `visual_aesthetic:liminal_space`) |
| 소재별/인물·관계 | `relationship`, `character_trait` |
| 소재별/문화(학원·스포츠·요리·인방·하이틴) | `setting`, `subgenre` |
| 소재별/학문(법정·정치·역사) | `genre`(`legal`, `political`, `historical`) |
| 문화별(Y2K·복고·뉴트로) | `style_era`, `visual_aesthetic` |
| 젠더별 | `target_orientation` |
| 장르별 클리셰 | DES-20 카드의 `cliche_risk`·`variation_hint` 입력 |

## 5. 항목 양식

```yaml
# genre-kb/taxonomy/subgenre.yaml 의 한 항목
- id: regression
  axis: subgenre
  parent: [fantasy]              # implies
  label: {ko: 회귀, en: Regression, ja: 回帰, zh: 重生}
  aliases:
    ko: [회귀, 회귀물, 회귀자, 과거로 돌아간]
    en: [regression, regressor, back in time to fix]
    ja: [やり直し, 逆行]
    zh: [重生, 回到过去]
  negative_aliases: [회귀분석]     # 오탐 방지
  definition: "주인공이 실패/죽음 뒤 과거 시점으로 돌아가 미래 지식으로 다시 산다."
  markers:                       # 화면에서 알아보는 관습 (검증 대상)
    - "죽음/몰락 장면 직후 같은 장소의 과거 깨어남"
    - "미래 사건 예고 독백"
  distinct_from: [time_loop, rebirth_revenge]
  status: seed                   # seed | verified | proposal | deprecated
  sources:
    - {id: S2, url: "…", note: "YouTube 제목 n-gram 빈도 상위"}
  added: 2026-12-01
```

검사(`taxonomy_lint`): ID 유일, `parent` 존재, 순환 없음, 별칭 충돌(같은 별칭이 서로 다른 값에 걸리면 `ambiguous_aliases`로 등록해 DES-18 모호성 처리), `status=verified`면 `sources` ≥2개 서로 다른 수집원.

## 6. 신규 호환성 규칙 (concept_check 추가)

| 규칙 | 심각도 | override | 조건 | 메시지 |
|---|---|---|---|---|
| `C-PLAT-01` | warn | 가능 | `platform∈{youtube_shorts, ig_reels, tiktok}` ∧ `aspect≠r9_16` | 세로 플랫폼에 가로 화면비 |
| `C-PLAT-02` | error | 불가 | `platform=youtube_shorts` ∧ `duration_s>180` | 쇼츠 길이 상한 초과 [I: 현행 상한은 수집 시 재확인] |
| `C-LEN-01` | warn | 가능 | `length_class∈{clip, micro_ep}` ∧ `format=feature_film` | 장편 형식 대비 길이 짧음 |
| `C-LEN-02` | warn | 가능 | `length_class≠micro_ep` ∧ `format=micro_drama` | 마이크로드라마 회차는 1~3분 권장(나무위키 용법) |
| `C-MED-01` | error | 불가 | `medium_family=anim_3d` ∧ `production_method∈{two_d_anim, stickman_method}` | 매체와 제작 방식 불일치 |
| `C-MED-02` | warn | 가능 | `medium_family=comic` ∧ `direction.camera=one_take` | 만화 매체에 원테이크 |
| `C-ERA-01` | info | 가능 | `style_era` 연대 ≠ `era` 연대 | 배경 시대와 화면 시대가 다름(의도 기록) |
| `C-RATE-01` | warn | 가능 | `audience_rating=all` ∧ `genre∈{horror}` ∧ `subgenre∈{zombie, death_game}` | 등급 대비 수위 확인 |

플랫폼 수치 규칙(`C-PLAT-02` 등)은 플랫폼 정책이 바뀌므로 플랫폼 카드의 `checked_at`과 함께 관리하고, 90일이 지나면 경고한다.
