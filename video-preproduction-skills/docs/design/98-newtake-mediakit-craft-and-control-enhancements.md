# DES-98 — Newtake 미디어키트 역설계 기반 연기·조명·색감·전환·9그리드·리메이크 제어 강화

- **문서 ID:** `DES-98` · **버전:** `r1` · **작성일:** 2026-12-25
- 상태: `active`
- **근거 자료:** Google Drive Newtake 미디어키트(`14Bxv3cgV61-Jk2_ql5HAabvB3kVQH1Az`) 5개 폴더·대표 데모 영상 9편 프레임/오디오 병렬 분석(2026-12-25, 세컨드브레인 `20261225-109`)
- **상위/연계 계약:** [DES-57](57-emotion-direction-thread-and-previs-grammar-check.md) · [DES-62](62-shortform-planning-structure-and-delivery-gaps.md) · [DES-63](63-previs-pill-character-drift-and-reverse-analysis.md) · [DES-65](65-awarded-corpus-frame-reverse-analysis.md) · [DES-91](91-flf2v-bridge-compilation-and-frameatlas-archetypes.md) · [DES-96](96-consistency-loop-gate-contract.md) · [DES-97](97-story-craft-voice-cliche-and-lint-hardening.md)
- **적용 부서:** `performance-director`, `lighting-director`, `storyboard-artist`, `concept-benchmark`, `story-writer`, `production-qa`, `color-finisher`(참조)

## 1. 목적 및 배경

Newtake 공식 미디어키트 대표 데모 9편을 분석해 현재 `video-skills` 자산(`emotion-family-map.csv`, `light-color-matrix.csv`, `flf2v-transition-archetypes.yaml`, `newtake_canvas.yaml`, `reverse_analyze`)과 대조한 결과, **중복되지 않는 7가지 핵심 제어 패턴**과 **4가지 실전 QA 반례**를 도출했다. 모든 항목은 `confidence: I`(관찰/연출 관행 기반)로 기록하고 기존 스키마·테스트를 깨지 않는 추가형(additive) 확장으로 통합한다.

## 2. 7대 핵심 확장 설계

### 2.1 [Item 1] `performance-director` — 5×5 대인관계 감정 좌표·복합 미세연기·잔존 신호
- **근거 영상:** `인물 감정조절(배우지망생)` (14.37s, 5×5 매트릭스 + 3D 무채색 흉상 프리뷰)
- **신규 정본:** `video-preproduction-skills/performance-director/references/emotion-distance-matrix.yaml` (`schema: emotion-distance-matrix-v1`)
- **기존 자산과 차이:** `emotion-family-map.csv`는 3D PAD(`v/a/d`) 수치를 다루며, 대인관계 거리와 감독 오디션 지시어(`"상사가 왔어"`, `"울면서 웃어"`, `"더"`, `"폭발해"`)가 없다.
- **설계 명세:**
  - Y축(`arousal`: 1 `평온` ↔ 5 `흥분`), X축(`distance`: 1 `친밀` ↔ 5 `거리감`)
  - 9개 핵심 앵커 좌표(예: `(1,5)` 벅찬 친밀, `(2,4)` 경계 속 미소, `(2,2)`→`(2,4)` 울면서 웃음, `(5,1)`→`(5,3)` 웃음 끄고 눈물 잔존, `(5,5)` 최대 폭발)
  - `compound_blends`: 동시 표출 마이크로 큐(젖은 눈 + 억지 입꼬리 등)
  - `residual_carry`: 급격한 감정 전환 직전 물리 흔적(볼 위 눈물·붉은 눈시울·거친 숨)을 0.5–1.5s 남기는 규칙
  - `audition_cues` + `comedic_payoff_template`(10/10 열연 직후 탈진한 관찰자의 무표정 `"합격"` 반전)

### 2.2 [Item 2] `flf2v-transition-archetypes.yaml` — 전환 아키타입 5종 확장
- **근거 영상:** `Horror Documentary`(포즈 고정 조명 반전), `Director Studio 무한워프`(시대/의상 워프 전환)
- **확장 대상:** `references/flf2v-transition-archetypes.yaml` (기존 7종 무변경 유지, `version: 1` 및 `catalog_version` 유지)
- **신규 아키타입 5종:**
  1. `same_pose_relight` (`allow_multi_location: false`): 카메라·자세 100% 고정, 조명 색온도/광원만 교체해 장르 톤 반전(`cool cyan butterfly` → `warm amber candlelight`)
  2. `doorframe_wipe_warp` (`allow_multi_location: true`): 전경 수직 문틀·기둥을 차폐선으로 삼아 횡방향 보행 벡터를 유지하며 시대/공간 교체
  3. `momentum_match_cut` (`allow_multi_location: true`): 몸의 무게 이동·돌진 벡터만 일치시켜 전혀 다른 공간/시대로 컷 매칭
  4. `axial_center_snap` (`allow_multi_location: true`): 혼란스러운 연속 전환 직후 중앙 대칭 건축(1점 투시 복도/궁중 창호)으로 시선 리셋
  5. `pose_locked_outfit_snap` (`allow_multi_location: false`): 배경·카메라·표정·손 제스처를 고정하고 의상 레이어만 스냅 교체

### 2.3 [Item 3] `storyboard-artist` — 3-블록 멀티카메라 9그리드 프롬프트 규격 & 3단계 게이트
- **근거 영상:** `9분할 스토리보드(영화)` (23.03s), `Newtake Writer(자몽 젤리 광고)` (19.32s)
- **신규 정본:** `video-preproduction-skills/storyboard-artist/references/multicam-9grid-prompt.md`
- **설계 명세:**
  - **Block 1 — 참조 시트 누수 방지 매핑:** 각 `@이미지N`의 어떤 컷으로 얼굴/체형/의상을 정의하는지 명시하고 *"레이아웃·흰 배경·시트 테두리는 참고하지 않는다"* 고정.
  - **Block 2 — `【출력 형식】` 순수 프레임:** `3×3` 그리드·얇은 흰 여백·텍스트/숫자/패널번호/자막 0% 규칙.
  - **Block 3 — `【공통 설정·전 패널 엄수】`:** 미터 단위 무대 크기, 방위각(`북쪽 벽`, `서쪽 낮은 해 → 동쪽 긴 그림자`), **비매몰·비절단 잠금**(발바닥까지 지면 노출), **기계/관절 회전 축 잠금**(예: 머리만 회전·몸통 남쪽 고정).
  - **외삽 프리셋 개념:** `화면 추론 - 3초 후` / `화면 추론 - 5초 전`을 연결 컷 설계 옵션으로 기록.
  - **보드 컬럼·3단계 게이트:** `길이(s)` · `조명 분위기` · `효과음` 열 명시 및 `1/3 샷 확인 → 2/3 자산 준비 → 3/3 프롬프트 합성` 순서 준수.

### 2.4 [Item 4] `lighting-director` — 소품 상태 연동·고보 패턴·실용광 림라이트·컬러 온도 곡선
- **근거 영상:** `Lighting User Manual` (25.0s), `Horror Documentary` (25.06s), `크리스마스 단편` (12.29s)
- **신규 정본:** `video-preproduction-skills/lighting-director/references/lighting-prop-and-gobo-rules.yaml` (`schema: lighting-prop-gobo-v1`)
- **설계 명세:**
  - `prop_state_coupling`: 광원 전환에 따른 물리 소품 반응(블루 창광→촛불 약화, 골든 역광→촛불 소등+역광 흰 연기 상승, 시클리 그린→TV 노이즈)
  - `gobo_patterns`: `window_mullion_diagonal`, `hard_diagonal_slash`, `bars_haze_shaft`
  - `practical_motivated_rim`: 출처 없는 후광 금지 → 화면 안 손전등·창문·보름달·네온타워 등 물리 광원 앵커 명시
  - `specialty_setups`: `top_light_crimson_pool`(호러 클라이맥스 붉은 콘), `underlighting_chin_guard`(하방광 과노출·자막 배지 가드), `warm_cabin_vs_cold_snow`(2700K 웜 vs 블루 트와일라잇)
  - `twilight_continuity_curve`: `warm_dusk → magenta_sunset → cobalt_blue_hour` 3단계 시간 진행

### 2.5 [Item 5] `colorist` / `newtake_canvas.yaml` — 3요소 컬러 팔레트 스키마 & 시대 건축 잠금
- **근거 영상:** `Director Studio 색감` (10.37s, `18+ 컬러 팔레트`), `Director Studio 무한워프` (14.53s)
- **신규 정본:** `references/color-palette-cards.yaml` (`schema: color-palette-cards-v1`) + `references/host-recipes/newtake_canvas.yaml` 선택 블록 확장
- **설계 명세:**
  - 팔레트 카드 필수 필드: `id`, `label_ko`, `ref_still_archetype`, `swatches` (어두운→밝은 순서 5–6개 hex), `black_floor_behavior` (`crushed_navy`, `lifted_milky_violet`, `crushed_dark_emerald` 등), `color_temp_k`, `practical_light_state`, `wardrobe_shift_note`(고정 의상이 해당 그레이드에서 어떻게 변색되는지)
  - 초기 6종 시드: `warm_gold`, `cool_blue`, `pastel_dream`, `sickly_green`, `twilight_blue_hour`, `cabin_tungsten_snow`
  - `newtake_canvas.yaml` 추가 선택 블록: `color_palette_spec`, `set_architecture_lock: true`(**의상 시대 프리셋과 배경 건축 시대를 동시 잠금**), `qa_guards`

### 2.6 [Item 6] `concept-benchmark` / `reverse_analyze` — `Lock vs Localize` 전이 스키마
- **근거 영상:** `스마트 분석(라라랜드 한국)` (18.32s)
- **신규 정본:** `video-preproduction-skills/concept-benchmark/references/lock-vs-localize-schema.yaml` (`schema: lock-vs-localize-v1`)
- **설계 명세:**
  - `lock_axes`(불변 전이): `screen_direction`, `camera_distance_curve`, `blocking_beat_timestamps`, `sky_color_progression`, `practical_light_anchor_role`
  - `localize_axes`(문화/IP 치환): `landmark_swap`, `wardrobe_palette_swap`, `architecture_silhouette_swap`, `functional_light_anchor_swap`(예: *공원의 가로등 → 남산 서울타워*)

### 2.7 [Item 7] `story-writer` — 12초 무대사 SFX 리듬 광고 비트시트 & 10초 시각 개그 아크
- **근거 영상:** `Newtake Writer(오후과실 자몽 과즙 젤리 12.3s)`, `크리스마스 단편(10s)`
- **신규 정본:** `video-preproduction-skills/story-writer/references/sfx-ad-12s-template.md`
- **설계 명세:**
  - 6샷 12.3s 무대사 포털 광고 공식: `1.1s 훅(CU)` → `1.4s 촉각 매크로` → `4.2s 제품 세계 판타지(WS)` → `2.7s 절정 낙하(WS)` → `1.8s 현실 복귀(CU)` → `1.1s 팩샷` (SFX 주도: `바스락 → 탄성 → 스침 → 물보라 → 짧은 숨 → 잔향`)
  - 10s 무대사 물리 개그 아크: `문제(터지는 자루) → 분투(로프) → 승리 실루엣(달) → 탑다운 추락 반전`

## 3. 실전 반례 기반 QA 가드 4건 (`production-qa`)

Newtake 자체 데모에서 발견된 실제 결함 4건을 **역반례 QA 체크리스트**(`video-preproduction-skills/production-qa/references/mediakit-qa-guards.md`)로 고정한다.

| 코드 | 관측된 반례 | 차단/확인 규칙 |
|---|---|---|
| `MKQ-01` | 9그리드 텍스트 금지 지시에도 의상에 `"456"` 숫자 누수 | 패널/테이크 생성 후 의상·배경·소품 텍스트/숫자 OCR 육안 확인 |
| `MKQ-02` | `1930년대 할리우드` 의상이 현대 유리 펜트하우스에 생성 | 시대 의상 프리셋 사용 시 `set_architecture_lock`으로 건축 양식 동시 검증 |
| `MKQ-03` | 조명 배지 빈 텍스트(`+`만 노출), 아웃트로 오타(`DIRECT STUDIO`)·타 기능 안내문 복붙 | 오버레이·배지·엔드카드 텍스트 누락/오타/템플릿 잔재 검수 |
| `MKQ-04` | 샷 테이블(`턱을 짚고`) vs 실제 렌더 프레임(`뒤로 젖혀지며 낙하`) 드리프트 | DES-96 `action_in_board`/`panel_action` 대조로 의도 동작 일치 확인 |

## 4. 하위 호환 및 비목표

- 기존 `emotion-family-map.csv`, `light-color-matrix.csv`, `flf2v-transition-archetypes.yaml` 기존 7종 키, `newtake_canvas.yaml` 기존 `paradigm_map`/`ports`/`constraints`는 변경하지 않는다.
- 실행 코드 통합: `video-preproduction-skills/scripts/cp2/paradigm_router.py`(`FLF_TRANSITION_RULES`, `_ARCHETYPE_DETECT_PATTERNS`, `same_pose_relight`/`pose_locked_outfit_snap` 호환성 검사), `scripts/cp2/prompt_assemble.py`·`scripts/cp2/prompt_compile.py`(`emotion_coord`·`palette_id`·`gobo_id` 선택 자동 주입), `scripts/prompt_lint.py`(`MKQ-02` 시대 건축 충돌 자동 경고) 및 `scripts/des98_controls.py` CLI로 스키마가 실제 파이프라인과 검수에서 자동으로 동작한다.
- 3D 흉상 실시간 프리뷰 UI나 외부 생성 API 호출은 본 계약 범위 밖이다(프롬프트·매트릭스·QA 규격·로컬 CLI만 편입).

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-25 | (신규) → `draft` | user | 사용자 지시: "그것들 전부 설계문서에 넣고 기록해서 세부적으로 세밀하게 어떻게 구현해서 스킬에 녹일건지 설계해줘 문서에 기록하고 작업지시서를 작성한다음, 작업을 진행해" | 작업지시서 `docs/plans/2026-12-25-des98-newtake-mediakit-work-order.md` |
| 2026-12-25 | `draft` → `review` | agent(agy) | W1-W9 스키마·부서 SKILL 6종·paradigm_router·des98_controls.py 구현 및 pytest 235건(5+12+218) 통과, design_doc_status_check 0 error | 자체 검증 |
| 2026-12-25 | `review` → `approved` | user | 사용자 지시: "좋아 구현 작업을 진행하자." (DES-98 커밋·active 승격·STATUS.md 재생성 승인) | W10 마감 |
| 2026-12-25 | `approved` → `active` | agent(agy) | 구현 커밋 `a01abe8` 및 pytest 235건(5+12+218) 통과 확인 | 정본 활성 |
