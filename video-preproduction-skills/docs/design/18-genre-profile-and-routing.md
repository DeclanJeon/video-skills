# 18 — 장르 프로필과 라우팅: 요청을 판정하고 부서를 조합한다

- 문서 ID: `DES-18` · 상태: `draft-r1` · 작성일: 2026-12-01
- 총괄: [장르 인식 오케스트레이션 설계](../../../docs/superpowers/specs/2026-12-01-genre-aware-orchestration-design.md)
- 정본 범위: `GPR` 양식, 판정 알고리즘, 모호성 게이트, 경로표(route), 오버레이, 우선순위·충돌, 감독·콜시트 연결. 축과 값 목록은 [DES-19](19-genre-taxonomy.md), 지시 검색은 [DES-20](20-genre-direction-rag.md).
- 표기: **[O]** 확인 · **[I]** 설계 제안

> **구현 현황(2026-12-01)**: §3 판정은 `scripts/genre_profile.py`, §5 경로·§4 게이트는 구현·시험(골든 65건, 홀드아웃 18/20=90%). §8 연결은 `scripts/genre_dir.py build`(GPR·DIR·콜시트 핀)와 `lint`(납품 준수), 감독·부서·QA 문서 연결로 구현. 신규 경로 3종은 계약 [DES-25](25-motion-comic-contract.md)·[DES-26](26-anim-2d-contract.md)·[DES-27](27-anim-3d-contract.md)가 `draft`이며 경로 출력의 `contract`/`medium_gap`이 그 상태에서 파생된다. 2026-12-06부터 `scripts/stage_bridge.py`는 이 3개 경로에서도 해당 draft 계약을 mandatory read에 강제로 포함하고 `medium_gap=true`를 브릿지 결과에 노출한다. 전용 칸/립싱크/렌더 검사 도구가 없으므로 이 경로들은 implemented가 아니라 수동 QA 계약 경로다. 미구현: `dir_lint`의 should 준수 검사(의도적으로 제외), 씬 단위 질의(§8-4).

> **구현 현황(2026-12-04)**: 새 축 `content_kind`·`device`([DES-19 §2.2](19-genre-taxonomy.md)) 별칭 추가. 모호한 요청의 카드 추천 §5.2는 `scripts/suggest_cards.py`(오프라인) + 호스트 분류기(선택), 채택 카드 핀 §8-1a는 `genre_dir.py build --card`. 카드 619장은 `prompt-guides/cards/catalog/`, 검증 `prompt-guides/verify.py`(게이트 `prompt-cards`). 미구현: 카드 `note`의 준수 검사(should 수준이라 lint 대상 아님), 실사용 요청 기반 분류기 재측정.

## 1. 원칙

1. **판정이 먼저, 배정은 나중.** 감독은 P0에서 `GPR`을 확정하기 전에 P1 이후 부서를 배정하지 않는다. 단일 산출물 직행(DES-01 §6)은 §7의 경량 프로필을 쓴다.
2. **결정적 판정이 우선, 모델 판단은 보완.** 사용자 문장에서 확정되는 값(명시)은 사전·정규식이 정하고, 모델은 빈 축만 채운다. 모델이 명시값을 뒤집지 않는다.
3. **질문은 경로를 바꿀 때만, 1개만.** 모호해도 경로가 같으면 추정으로 진행하고 `inferred + 이유`를 남긴다(DES-01 P0 관행 승계).
4. **경로는 표 하나.** 애니매틱·하이브리드·스틸·짜집기·연재 같은 개별 예외를 §5 경로표의 행으로 흡수한다.
5. **장르는 부서를 고르는 데 그치지 않고 지시를 바꾼다.** 경로표는 "누가"를, DIR은 "어떻게"를 정한다.

## 2. `GPR` 양식

```yaml
gpr_id: GPR
version: 1
request_excerpt: "로판 웹드라마 1화, 유튜브 롱폼 12분, 2000년대 한드 느낌으로"
axes:                     # 축 ID는 DES-19 §2. 값은 항목 ID 배열
  medium_family:   {values: [live_action], source: inferred, confidence: 0.7, reason: "웹드라마 → 실사 기본"}
  production_method: {values: [live_action_ai], source: default, confidence: 0.6, reason: "medium_family 기본값"}
  format:          {values: [web_drama], source: explicit, confidence: 1.0, evidence: "웹드라마"}
  genre:           {values: [romance, fantasy], weights: [0.6, 0.4], source: explicit, evidence: "로판"}
  subgenre:        {values: [romance_fantasy], source: explicit, evidence: "로판"}
  culture_style:   {values: [k_drama], source: explicit, evidence: "한드"}
  style_era:       {values: [y2000s_kdrama_look], source: explicit, evidence: "2000년대 한드 느낌"}
  era:             {values: [], source: unset}          # 배경 시대는 별도. 미정이면 world가 정함
  platform:        {values: [youtube_longform], source: explicit, evidence: "유튜브 롱폼"}
  length_class:    {values: [short_ep], source: derived, evidence: "12분"}
  duration_s:      {value: 720, source: explicit}
  episode_structure: {values: [serial_episode], source: explicit, evidence: "1화"}
  aspect:          {values: [r16_9], source: default, reason: "youtube_longform 기본"}
  # … 기존 축(narrative, emotion_arc, hook, direction.*)도 같은 형식
primary_key: "subgenre:romance_fantasy"
route_id: R-LIVE
overlays: [O-PLATFORM:youtube_longform, O-LENGTH:short_ep, O-SERIAL]
emphasis: [performance-director, cinematographer, costume-designer, production-designer, vfx-supervisor]
assumptions: ["실사 AI 생성으로 가정 — 애니메이션이면 경로가 R-ANIM-2D로 바뀜"]
open_questions: []
concept_check: {ok: true, blocking: [], warnings: [C009]}
kb_version: null          # DIR 생성 시 채움
```

**필드 규칙**
- `source`: `explicit`(사용자 문장) > `derived`(명시값에서 계산: 12분 → `long`) > `inferred`(모델 판단) > `default`(경로·플랫폼 기본값). 하위 출처가 상위를 덮지 않는다.
- `confidence`: 명시 1.0, 계산 1.0, 추정 0~1(모델이 자기 신뢰를 0.1 단위로 쓴다), 기본 0.6.
- `weights`: 장르가 2개면 합 1.0. 검색 예산 배분(DES-20 §4.6)에 쓴다. 사용자가 "로맨스 위주 + 약간 판타지"처럼 말하면 반영하고, 아니면 첫 값 0.6.
- `primary_key`: 가장 구체적인 축 값. 우선순위는 `romance_concept`/`subgenre` > `genre` > `format`.
- `emphasis`: §5 경로표 기본 강조 부서에 장르 카드의 `emphasis` 합집합을 더한다. DIR 예산을 더 받는다.

`BRF`는 축 값을 다시 쓰지 않고 `GPR@vN`을 핀으로 참조한다. 기존 `concept_check.py` 입력(selection JSON)은 `GPR.axes`에서 기계적으로 만든다(`genre_profile.py --emit-selection`).

## 3. 판정 알고리즘

```
입력: 요청 텍스트 T, 첨부/기존 프로젝트 정보 X
출력: GPR

1. 정규화      N = NFKC(T) → 소문자 → 전각/반각 통일 → 조사·어미 꼬리 제거 토큰열
2. 사전 일치    H_lex = 최장일치(N, ALIAS_INDEX)        # 다국어 별칭 → (축, 값)
3. 패턴 추출    H_pat = 정규식(N)                        # 길이·화수·화면비·플랫폼·연대
4. 충돌 정리    H = 정리(H_lex ∪ H_pat)                  # §3.3
5. 계산 축      D = 파생(H)                              # duration→length_class, platform→aspect 기본 등
6. 모델 보완    I = 감독이 빈 필수 축만 메뉴에서 선택      # §3.4, 명시·계산 값 고정
7. 기본값      F = 경로/플랫폼 기본값으로 남은 축 채움
8. 검증        R = concept_check(H ∪ D ∪ I ∪ F)        # 차단 오류 → 추정값 교체 시도 → 실패 시 질문
9. 경로 결정    route, overlays, emphasis = 경로표(GPR)  # §5
10. 모호성 게이트 §4 — 경로가 갈리면 질문 1개, 아니면 진행
```

### 3.1 별칭 사전 (`ALIAS_INDEX`)

- 원천: `genre-kb/taxonomy/*.yaml`의 각 항목 `aliases.{ko,en,ja,zh}`와 `negative_aliases`([DES-19 §5](19-genre-taxonomy.md#5-항목-양식)).
- 자료 구조: 정규화된 별칭 → `[(axis, value, specificity)]`. 토큰 단위 트라이(trie)로 **최장 일치**를 한다. 항목이 수천 개 수준이라 Aho–Corasick이 필요 없다. 단순 트라이와 좌→우 탐욕 최장 일치로 충분하다.
- 예: "로판" → `subgenre:romance_fantasy`(+ `genre:romance`, `genre:fantasy` 함의), "막장" → `culture_style:kr_makjang` + `story_nature:makjang`, "사이다" → `story_nature:cider`, "회귀" → `subgenre:regression`, "릴스" → `platform:ig_reels`, "애니매틱" → `medium_family:animatic`.
- **함의(implies)**: 하위 값은 상위 값을 함의한다(`romance_fantasy ⇒ romance, fantasy`). 함의된 값의 `source`는 원래 값과 같다.
- **부정 문맥**: "호러 말고", "~가 아닌", "without", "じゃなく" 패턴 뒤의 일치는 `exclude` 목록으로 보낸다. 제외 값은 모델 보완에서도 선택할 수 없다.
- **스타일 참조**: 감독·스튜디오 이름은 묘사형 ID로 매핑하고 `style_reference_note`를 남긴다(총괄 §11-8).

- **(2026-12-04)** 비드라마 소재 유형은 `content_kind`, 연출 구조는 `device`(최대 2)로 같은 사전에서 읽는다. `content_kind`의 형식 함의는 `implies`에 둔다(예: `content_kind.auto → format.cf`). `device`는 경로를 바꾸지 않는다.

### 3.2 패턴 추출

| 대상 | 패턴 예 | 결과 |
|---|---|---|
| 길이 | `(\d+)\s*(초|sec|s)`, `(\d+)\s*(분|min)`, `(\d+)시간`, "1분 미만" | `duration_s`, 범위면 상한 |
| 화수 | `(\d+)\s*(화|부|ep|episode)`, "시즌", "몰아보기", "합본" | `episode_structure`: `serial_episode` / `compilation` |
| 화면비 | "세로", "가로", "9:16", "16:9", "정사각" | `aspect` (생성·촬영 화면비). 납품 캔버스는 아래 §5.0 `delivery` |
| 플랫폼 | "쇼츠", "유튜브", "릴스", "틱톡", "네이버 클립", "넷플릭스식" | `platform`(넷플릭스식은 `style_reference`로) |
| 연대 | `(\d{2})년대`, `(19|20)\d0s`, "Y2K", "90s" | `style_era`(제작 느낌) 또는 `era`(배경) → §3.3 규칙 |
| 무성 | "대사 없이", "무성", "silent" | `direction.sound=silent`, `constraints: no_speech` |

### 3.3 충돌 정리 규칙

1. 같은 축에 상한보다 많은 값이 나오면 **문장 앞쪽·구체성 높은 값**을 남기고 나머지는 `alternatives`로 내린다.
2. 연대 표현의 배정 규칙:
   - "~느낌/스타일/감성/look/風" 또는 "~드라마/영화" 수식이면 `style_era`.
   - "~를 배경으로/시대/때/set in"이면 `era`.
   - 둘 다 아니면 `style_era`를 `inferred`(0.6)로 두고, 경로에 영향이 없으므로 질문하지 않는다.
3. 플랫폼과 화면비가 충돌하면(예: 틱톡 + 16:9) 명시 화면비를 따르고 `warn C-PLAT-01`을 남긴다(DES-19 §6).
4. 길이와 플랫폼이 충돌하면(예: 쇼츠 + 10분) **명시 길이**를 따르고 플랫폼을 `youtube_longform`으로 바꿀지 질문 대상에 올린다(경로 결정 축).

### 3.4 모델 보완 (감독 판단 단계)

- 감독은 `genre_profile.py --menu`가 출력한 **빈 필수 축의 항목 메뉴**(ID + 한 줄 정의)에서만 고른다. 메뉴 밖 값은 쓰지 않는다. 메뉴에 맞는 값이 없으면 `unknown` + 이유를 쓰고, 그 값을 분류 후보로 기록한다(`genre-kb/taxonomy/_proposals.yaml`).
- 출력은 `{axis, values, confidence, reason}` JSON이다. `genre_profile.py --merge`가 명시·계산 값과 병합하고, 명시값을 바꾸려는 항목은 거부하고 경고한다.
- 첨부(시나리오·레퍼런스 영상·이미지)가 있으면 그 내용을 근거로 쓴다. 레퍼런스 영상 URL이면 `flucto info`로 메타데이터만 읽는다. 분석은 하지 않는다.

## 4. 모호성 게이트 (질문 규칙)

**경로 결정 축**: `medium_family`, `production_method`, `length_class`, `episode_structure`, `platform`(화면비·길이를 바꿀 때만), `direction.sound=silent` 여부.

```
for 축 a in 경로결정축:
    if GPR[a].source in {inferred, default} and GPR[a].confidence < 0.6:
        경로_후보 = { 경로표(GPR with a=v) for v in 상위 2개 후보값 }
        if |경로_후보| > 1: 질문_후보.append((a, 경로_후보, 재작업_비용(a)))
if 질문_후보:
    질문 1개 = argmax(재작업_비용)        # medium_family > production_method > length_class > episode_structure > platform
    나머지는 assumptions에 기록
else: 진행
```

- 질문 형식: 선택지 2~3개와 각 선택이 바꾸는 것("실사면 A 경로로 촬영·조명 중심, 2D 애니면 캐릭터 모델 시트·작화 타이밍 중심"), 그리고 기본 추천을 함께 쓴다.
- 사용자가 "알아서"라고 하면 추천값으로 확정하고 `source: inferred`, `confirmed_by_user: delegated`로 둔다.
- 장르 자체(로맨스냐 멜로냐)는 **경로를 바꾸지 않으므로 질문하지 않는다.** 추정 후 BRF 리뷰 때 바로잡는다.

## 5. 경로표 (route) — 감독의 유일한 조합 표

경로 = 파이프라인 변형 + 편성 + 외부 장비. 단계·게이트 정의는 [DES-01](01-pipeline-and-gates.md)을 그대로 쓰고, 여기서는 **생략·추가·대체만** 적는다.

| route_id | 선택 조건 (GPR) | 파이프라인 변형 | 추가/강조 부서·장비 | 상태 |
|---|---|---|---|---|
| `R-LIVE` | `medium_family=live_action` ∧ `production_method=live_action_ai` | DES-01 표준 P0→QA-F | 장르 카드 `emphasis` | 기존 [O] |
| `R-HYBRID` | `production_tier=hybrid_still_i2v` 또는 예산·분량상 추천 | [DES-16](16-hybrid-still-i2v-contract.md) | `build_hybrid_clips.py` | 기존 [O] |
| `R-ANIMATIC` | `medium_family=animatic` 또는 `production_method=live_animatic_method` | [DES-15](15-silent-animatic-contract.md), P6 생략 | `nonverbal-communication`(무성일 때) | 기존 [O] |
| `R-STILLS` | `production_method=stills_only` | 스틸 전용 조립(still-only) | 포스트 스틸 조립 계약 | 기존 [O] |
| `R-WEBTOON-SHORTS` | `format=webtoon_video` ∧ `aspect=r9_16` ∧ 정지 일러스트 | 선택형 `webtoon-shorts` 경계 | `sns-serial-comic`(컷 서사 참조) | 기존 경계 [O] |
| `R-MOTION-COMIC` | `medium_family=comic` ∧ (`format=motion_comic` 또는 패널 연출 요청) | P4 패널을 **완성 컷**으로 설계(말풍선·효과선·칸 전환), P6은 패널 단위 I2V 또는 패럴랙스, 포스트 패널 전환 | `storyboard-artist`·`image-prompt-engineer` 강조, `caption-direction` 말풍선 프로필 | **신규 [I]** |
| `R-ANIM-2D` | `medium_family=anim_2d` | P2에 **캐릭터 모델 시트·턴어라운드·표정 시트** 필수, P3에 작화 타이밍(2s/3s 홀드, 스미어, 임팩트 프레임) 레이어, P6 스타일 잠금 | `character-designer`·`performance-director`(과장 연기)·`film-editor` 강조 | **신규 [I]** |
| `R-ANIM-3D` | `medium_family=anim_3d` | P3 뒤 **3D 프리비즈**(Blender MCP, `spatial-previs`) 기본, 룩데브(셰이딩·라이팅 리그) 바이블 추가 | `cinematographer`·`lighting-director`·`vfx-supervisor` 강조, `mcp__blender` | **신규 [I]** |
| `R-REMIX-SHORTS` | 재료 없는 트렌드 짜집기 쇼츠 | [짜집기 절차](../../../references/remix-shorts-flucto.md), P1–P6 생략 | flucto, caption-direction | 기존 [O] |
| `R-MV` | `format=music_video` ∨ `direction.sound=music_driven` ∧ 음악 선확정 | 포스트 초입 `MUS` 확정 + `beat_locked_edit=True`(QA-M21) | `sound-designer`·`film-editor` 강조 | 기존 규칙 연결 [O] |
| `R-NARRATION` | `format∈{short_doc, explainer}` ∨ `direction.sound=narration_driven` ∧ 설명형 | 내레이션 선녹음 → 시각 매핑 | 외부 `narration-first-viral-shorts` 장비 | 경계 정의 [I] |

**오버레이** (경로 위에 겹치는 규칙. 여러 개 동시 적용)

| overlay | 조건 | 바꾸는 것 |
|---|---|---|
| `O-PLATFORM:<id>` | `platform` | 훅 시간창·안전 영역·자막 프로필 후보·길이 상한·루프 설계. 값은 플랫폼 카드(DES-20)에서만 가져오고 여기서 숫자를 정하지 않는다 |
| `O-LENGTH:<class>` | `length_class` | 구조 단위(`clip`/`micro_ep` 1비트 압축·매회 클리프행어 ↔ `short_ep`/`mid_ep` 막 구조·챕터 ↔ `long_ep`/`feature` 3막·B플롯), 컷 밀도 밴드, 재훅 간격 |
| `O-SERIAL` | `episode_structure∈{serial_episode, compilation}` | [DES-17](17-episodic-serial-contract.md) 연재 계약 |
| `O-SILENT` | `direction.sound=silent` 또는 `no_speech` | [DES-14](14-nonverbal-visual-storytelling-contract.md) 무음 검수, `story-writer` 무성 서사 참조 |
| `O-ACTION` | `genre=action` 또는 장르 카드에 액션 시퀀스 | [DES-12](12-action-direction-contract.md) |
| `O-STYLE-ERA:<id>` | `style_era` | 화면비(4:3 등)·질감(VHS·필름)·줌 습관·자막 서체·OST 관습 |
| `O-POV-MASTERY` | `subgenre=competence_pov` 등 1인칭 숙련 단서 | [DES-32](32-ai-pov-mastery-and-anti-ad-contract.md) 3.5~6.0s 마이크로 사이클, 장갑/도구 우선, BGM 0% 폴리, `pov_mastery` 리듬 린트 |
| `O-ANTI-AD` | `subgenre=anti_ad_pov` 또는 `format∈{cf, brand_film}` + 반-광고 단서 | [DES-32](32-ai-pov-mastery-and-anti-ad-contract.md) 사칭 금지, 초반 로고/찬양 금지, 솔직한 고충+추천, 열린 댓글 여백 |
| `O-HIST-STORYBOOK` | `subgenre=historical_biography` 또는 `historical`/`era` + 그림동화·수묵 단서 | [DES-33](33-historical-storybook-i2v-contract.md) 90% 저채도+4색 포인트, 심리스 전환, 지연 제목, 5.5음절/초, 고증/문자 가드 |

### 5.0 세로 납품 `delivery` (2026-12-02)

`aspect`는 **생성·촬영 화면비**로 유지한다. 세로(쇼츠·릴스·틱톡·숏폼) 납품 여부는 GPR 최상위 `delivery`로 따로 적는다. 모든 필드는 선택이며 없으면 `aspect`와 같다.

| 필드 | 값 | 의미 |
|---|---|---|
| `delivery_aspect` | `r9_16` · `r16_9` · 둘의 리스트 | 납품 캔버스 |
| `vertical_mode` | `native_9x16` · `letterbox_16x9` · `dual` | 세로 납품 방식 |

판정 순서(첫 일치):

1. `aspect`가 명시된 `r9_16`(“세로”, “9:16”; “세로 말고 가로”처럼 부정된 표현과 “가로챈”·“가로등” 같은 단어 속 글자는 화면비로 보지 않는다) → `native_9x16`. 안내 없음.
2. `platform`에 `youtube_longform`+`youtube_shorts`가 함께 있거나 피더 쇼츠 표기 → `dual`(`O-FUNNEL-PAIR`와 연결). 명시되지 않았다면 `aspect=r16_9`(본편 생성)로 맞춘다.
3. 경로가 `R-WEBTOON-SHORTS`·`R-MOTION-COMIC`·`R-ANIMATIC`·`R-STILLS`(패널 조립형)이고 `aspect=r9_16`이거나, 화면비 명시 없이 세로 단서(쇼츠·릴스·틱톡·숏폼)가 있음 → `aspect=r9_16`, `native_9x16`.
4. 경로가 `R-LIVE`·`R-HYBRID`·`R-ANIM-2D`·`R-ANIM-3D`·`R-MV`(16:9로 생성하는 경로)이고 세로 단서(`youtube_shorts`·`ig_reels`·`tiktok` 또는 “숏폼”·“숏드라마”)가 있으며 화면비를 명시하지 않음(명시된 화면비는 `1:1`·`4:5`·`가로` 포함 절대 덮어쓰지 않는다; “숏폼 말고 롱폼”처럼 부정된 단서도 제외) → `aspect=r16_9`, `delivery_aspect=r9_16`, `letterbox_16x9`. 감독은 “16:9로 생성하고 9:16 캔버스에 레터박스로 납품합니다(세로 네이티브가 필요하면 말씀해 주세요)”를 알린다.
5. 그 밖 → 둘 다 비움.

롱폼+쇼츠 짝 판정에서 부정된 쪽(“롱폼 말고 쇼츠”)은 세지 않고, 본편 16:9와 쇼츠 9:16을 둘 다 말하면 첫 일치로 정하지 않고 `dual`로 본다. `숏폼`은 플랫폼으로 단정하지 않는다(`platform`은 `none` 유지). 웹툰 영상은 정의상 세로 패널 조립이므로 화면비 미명시면 `aspect=r9_16`이고, `웹툰 쇼츠` 별칭은 `platform=youtube_shorts`도 채운다.

레터박스는 그림이 9:16 캔버스의 약 32%(1080×608)만 차지한다. 컷 설계는 DES-31 샷 스케일 기준(CU/MCU/ECU ≥ 35%)을 유지하고 훅·자막은 위아래 여백에 둔다. `native_9x16`이면 DES-28 D3 세로 샷 설계를 따른다. 헤더 검증은 `index_lint` `IX15`.

**신규 경로 3개**(`R-MOTION-COMIC`, `R-ANIM-2D`, `R-ANIM-3D`)는 구현 시 각각 계약 문서(DES-25~27)를 따로 쓴다. 이 문서는 진입 조건과 변형 요약만 정한다. 계약이 생기기 전 요청이 오면 `R-LIVE` 또는 `R-HYBRID`로 처리하되 해당 부서 지시에 `medium_gap` 경고를 붙이고 사용자에게 알린다.

### 5.1 경로 결정 함수

```
def route(gpr):
    # 1) 명시 경로 신호가 최우선 (기존 요청표 의미 보존)
    if 재료없는_트렌드_짜집기(gpr): return R-REMIX-SHORTS
    if gpr.production_tier == hybrid_still_i2v: return R-HYBRID
    # 2) 매체
    m = gpr.medium_family
    if m == animatic or gpr.production_method == live_animatic_method: return R-ANIMATIC
    if gpr.production_method == stills_only:
        return R-WEBTOON-SHORTS if webtoon_조건(gpr) else R-STILLS
    if m == comic: return R-MOTION-COMIC
    if m == anim_2d: return R-ANIM-2D
    if m == anim_3d: return R-ANIM-3D
    # 3) 형식
    if music_video_조건(gpr): return R-MV
    if narration_explainer_조건(gpr): return R-NARRATION
    return R-LIVE
overlays = [O-PLATFORM, O-LENGTH] + 조건부(O-SERIAL, O-SILENT, O-ACTION, O-STYLE-ERA)
```

순서가 곧 우선순위다. 테스트는 기존 루트 요청표의 모든 행을 입력으로 넣어 **같은 경로**가 나오는지 확인한다(회귀 0).

### 5.2 카드 추천 (S0b, 2026-12-04)

판정(§3) 직후, **소재·연출이 비어 있는 요청**에 프롬프트 카드를 붙인다. 질문을 추가하지 않는다(§4의 "질문은 경로가 갈릴 때만" 유지). 결과는 `assumptions` 한 줄로 알린다.

| `mode` | 조건 | 동작 |
|---|---|---|
| `noop` | 경로가 `R-CAPTION-ONLY`·`R-REMIX-SHORTS`·`R-CODE-MOTION`, 또는 소재+`device`가 이미 명시 | 건너뜀 |
| `device` | 소재 축(`subgenre`·`genre`·`content_kind`·`era`·`story_nature`) 명시, `device` 없음 | 그 소재의 카드 3장(서로 다른 구조) 중 1순위 채택, 2장은 차선으로 언급 |
| `suggest` | 소재 단서 없음 | 규칙 1순위(`fallback`) 채택. 호스트 분류기가 설정돼 있으면 아래 2단계로 보정 |

- **형식**: `format` 명시값 → 키워드(드라마·광고·뮤비·다큐·크리에이터어) → 없으면 `drama` 가정(`assumptions`에 기록).
- **후보 범위**: 출력 형식 = 원 계열인 카드(교차 카드는 추천 폴백에서 제외). 플랫폼이 세로면 쇼츠 카드, 롱폼이면 가로 카드를 우선(맞는 카드가 없으면 전체).
- **분류기 2단계**(선택): ① 형식 불명이면 `jev_family_payload`(5지선다 + `none`) → `--family` ② `jev_payload`(소재 choice, 라벨 설명 = 소재명 + `content-hints.json` 일상어) → `decide`: `proceed`(p ≥ 0.6), `proceed_with_alternatives`(0.3 ≤ p < 0.6, 차선 2개를 가정에 기록), `fallback`(`none`·p < 0.3·형식 오류). 결과 소재는 `--content`로 다시 넣어 연출 카드 3장을 얻는다.
- **fallback은 제안이지 확정이 아니다 (2026-12-17):** 출력에 `requires_confirmation` 필드를 둔다(`mode`가 `suggest`/`device`면 `true`, `noop`이면 `false`). 호스트는 fallback 카드를 사용자가 골랐으면 `choice`, "알아서" 위임했으면 `delegated`로 `direction-brief.json`에 기록하고, 아무 말 없이 채우면 `assumed`가 되어 핵심 3축 게이트(DES-63 §2.1, `direction_brief.py check`)에 걸린다.
- **반복 회피**: 폴백은 결정적이라 같은 모호 요청에 같은 카드가 나온다. 호스트가 `--seed N`을 주면 후보(`cards`) 안에서 N번째를 1순위로 올린다(소재·형식 판단은 불변, 모듈로). seed는 판정 입력이 아니라 선택 다양화일 뿐이다.
- **분류기 호출 원칙**: 스크립트는 외부 호출을 하지 않는다. 호스트(pi)의 분류기 도구로만, 사용자가 그 제공자를 설정한 경우에만 호출한다(요청 원문이 전송됨). 없거나 실패하면 규칙 폴백 — 흐름이 멈추지 않는다.
- **선택형 fallback 체인(2026-12-22)**: 호스트가 루트 `scripts/suggest_with_decisions.py`를 쓰면 OpenRouter Jev → Gemini Decision 2(`gemini-decision-2`) → 규칙 폴백 순으로 시도한다. Gemini 키는 저장소가 아니라 `GEMINI_API_KEY` 또는 `~/.config/video-skills/gemini-api-key`에서 읽는다. 어느 제공자든 없거나 실패하면 다음 제공자로 넘어가고 모두 실패하면 규칙 폴백으로 계속한다. 이 체인은 `suggest_cards.py`의 오프라인 원칙을 바꾸지 않는다. 네트워크 호출은 별도 호스트 래퍼(`decision_backends.py`)에만 있다.
- **측정(소규모, 참고치)**: 홀드아웃 28건에서 규칙 상위 5 후보 적중 12/28, 분류기 1순위 22/28. 근거 `prompt-guides/_research/flucto-market/REPORT.md`.

## 6. 우선순위와 충돌

지시는 여러 카드에서 오므로 같은 `key`(예: `camera.movement_default`)에 서로 다른 값이 올 수 있다.

**층 우선순위 (높음 → 낮음)**

1. 사용자 명시 지시·고정 제약(`constraints`)
2. 납품 제약: `platform`, `aspect`, `duration`
3. 매체·경로: `medium_family`, `production_method`
4. 길이·구조: `length_class`, `episode_structure`
5. 문화권·시대 스타일: `culture_style`, `style_era`, `era`
6. 구체 장르: `romance_concept`, `subgenre`, `story_nature`
7. 핵심 장르: `genre`(가중치 높은 쪽 먼저)
8. 형식 기본: `format`
9. 부서 기본 지침(기존 SKILL.md·references)

**강도(strength)**: `never` > `must` > `avoid` > `should` > `may`.

**해소 규칙**

```
for key, 후보들 in group_by(directives, key):
    정렬 기준 = (층 우선순위, 구체성, 강도, 근거 신뢰도 O>I>U)
    승자 = 첫째
    if 승자와 다른 후보 모두 must/never 이고 값이 양립 불가:
        conflict 기록 → 감독 RUL 판정(DES-05 §2) 대상
    else: 나머지는 suppressed(사유: 하위층) 로 DIR에 기록
```

예: 로판(`genre:fantasy` → "넓은 설정 샷으로 세계 제시 should") vs TikTok(`platform` → "첫 1초 인물 얼굴 must") — 층 2가 이기고, 세계 제시는 첫 비트 뒤로 밀린다(카드가 대체 지시 `fallback`을 갖고 있으면 그걸 쓴다).

**의도적 혼합**: 호러 코미디처럼 사용자가 장르 충돌을 원하면 concept_check `override` 규칙을 그대로 쓰고, DIR에 `blend_intent`를 기록한다. 그러면 두 장르 지시 중 `never`만 강제하고 나머지는 섞어 쓸 수 있다.

## 7. 직행 요청과 경량 프로필

DES-01 §6 직행(예: "이 각본 대사만 다듬어줘", "이 컷 프롬프트만")은 다음만 판정한다.

- `genre`(+`subgenre`), `culture_style`, `platform`, `length_class` 중 **요청 산출물의 부서가 소비하는 축**.
- 질문 없음. 명시·추정만 쓰고 `tmp:GPR`로 표기한다(직행의 `tmp:` 규칙 승계).
- DIR은 해당 부서 하나만, 예산은 기본의 절반.

## 8. 감독·콜시트 연결

1. **P0 접수** — 감독이 `genre_profile.py`를 실행하고 §3.4 보완 → `GPR@v1` 확정 → `concept-benchmark`에 BRF·BMK 배정. BMK 검색어는 GPR에서 만든다(장르 별칭 + 플랫폼 + 길이).
2. **P0 종료** — `gdk_query.py --gpr GPR.yaml --all-depts`로 `DIR-<부서>@v1` 생성 → 감독이 `conflicts`를 RUL로 판정 → DIR 잠금.
2a. **카드 핀(선택)** — §5.2에서 카드를 채택했으면 `genre_dir.py build --request "<원문 + 카드 소재·구조>" --card <카드ID> --out 00_brief`로 만든다. `CARD.json`과 `index.card = {id, pin: "CARD-<id>@<sha7>", note}`가 생기고 모든 부서 `call_fields[*].card_ref`에 같은 핀이 들어간다. 카드 `note`는 **should** 수준 연출 지시다(`lint` 대상 아님). 같은 카드·같은 요청이면 핀이 같다.
3. **콜시트** — `CALL.genre_profile: GPR@v1`, `CALL.craft_refs`에 해당 부서 `DIR-<부서>@v1` 추가. 부서는 DIR의 `must/never`를 따르거나 DLV `genre_conformance.deviated`에 사유를 적는다.
4. **P3 씬 단위** — 조연출이 씬별 비트를 질의로 `gdk_query.py --scene` 호출 → 씬 레퍼런스 순간(근거 타임코드·구조 서술)을 `CNT` 씬 머리에 핀(선택).
5. **QA**
   - QA1: GPR의 장르 약속(첫 훅·감정 곡선·장르 마커)이 각본에 있는가.
   - QA2: CNT 부서 레이어가 DIR `must/never`를 인용하거나 이탈 사유가 있는가. 기계 검사 `dir_lint`(인용 ID 존재 여부, `never` 키워드 위반 탐지).
   - QA5: 테이크에 장르 시각 마커(카드 `checks.visual`)가 보이는가.
6. **재개·변경** — GPR이 바뀌면(`v2`) DIR을 다시 생성하고, 바뀐 지시 키에 걸린 산출물만 재검수한다. 지식베이스가 갱신되어도 잠긴 프로젝트의 DIR은 `kb_version` 핀 때문에 바뀌지 않는다.

## 9. 시험

| ID | 시험 | 기준 |
|---|---|---|
| T18-01 | 골든셋 60건(국·영·일, 롱폼/쇼츠/애니/만화/영화/드라마 고르게) 축별 정확도 | 경로 결정 축 ≥0.90, `genre` macro-F1 ≥0.80 |
| T18-02 | 기존 루트 요청표 행 → 경로 | 기존과 100% 일치 |
| T18-03 | 명시값 보호: 모델 보완이 명시값을 바꾸려는 입력 | 거부 + 경고 |
| T18-04 | 부정 문맥("호러 말고 스릴러") | `horror` 제외 |
| T18-05 | 모호성 게이트: "웹툰 느낌 로판 영상" | `medium_family` 질문 1개(comic vs anim_2d vs live_action) |
| T18-06 | 충돌 해소: 플랫폼 must vs 장르 should | 플랫폼 승, suppressed 기록 |
| T18-07 | 직행 경량 프로필 | 질문 0, `tmp:GPR` |
| T18-08 | 모호 요청("드라마 만들어줘") → 카드 추천 | `mode=suggest`, 고유 드라마 카드 폴백, 질문 0 (`tests/test_suggest_cards.py`) |
| T18-09 | 소재만 있는 요청("복수극 쇼츠") | `mode=device`, 같은 소재·서로 다른 구조 3장, 세로 카드. `--seed`는 후보 안에서만 순환(소재 불변) |
| T18-10 | 비카드 경로(자막 단독·리믹스) / 소재+구조 명시 | `mode=noop` |
| T18-11 | 카드 핀 | `CARD-<id>@<sha7>` 결정적, 모르는 ID는 종료 코드 2 (`tests/test_genre_dir.py`) |
| T18-12 | 카드 예시 문장 | 전 카드 `prompt-guides/verify.py` 통과(게이트 `prompt-cards`) |
