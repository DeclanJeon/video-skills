# DES-105 — 마스터 연출 조합(Stacking)·의도적 충돌(Counterpoint)·광학/시선 문법·오프스크린 치환·월터 머치 QA 트리아지 설계

- **문서 ID:** `DES-105` · **버전:** `r1` · **작성일:** 2026-12-26
- 상태: `active`
- **상위/연계 계약:** [DES-31](31-narrative-drama-rhythm-contract.md) · [DES-62](62-shortform-planning-structure-and-delivery-gaps.md) · [DES-66](66-script-to-directing-compiler.md) · [DES-73](73-visual-progression-transition-grammar-and-directing-preview.md) · [DES-99](99-preprod-95pct-mastery-metaphor-ensemble-floorplan-and-sheet-annotations.md) · [DES-101](101-cinematic-acting-subbeats-facs-and-vocal-dynamics.md) · [DES-102](102-acting-knowledge-dbs-auto-planner-and-model-fit-qa.md) · [DES-103](103-three-checkpoint-autonomy-and-end-to-end-wiring.md) · [DES-104](104-character-persona-portable-voice-episode-assets-and-serial-narrative-engine.md)
- **근거 자료:** `/home/declan/Downloads/프리프로덕션 단계 안내.pdf` (41p: 프리프로덕션 1–10단계 + 카메라/광학/프레이밍/조명/연기/편집 8영역 + 12대 마스터 연출 조합 + 5대 의도적 충돌 Counterpoint + 컬러 스크립트·시선 추적·오프스크린·쿨레쇼프·월터 머치 6원칙·형태 언어·거시 페이싱)
- **적용 부서:** `production-director`, `story-writer`, `character-designer`, `cinematographer`, `lighting-director`, `performance-director`, `storyboard-artist`, `film-editor`, `video-prompt-engineer`, `production-qa`, `production-supervisor`, `video-skills`(오케스트레이터)

---

## 1. 목적 및 기존 `video-skills` 대조 감사

41페이지 실무 가이드(`프리프로덕션 단계 안내.pdf`)의 전체 항목을 현재 `video-skills` 코드베이스(`c57dfc8`)와 1:1 대조한 결과, 파이프라인 골격과 개별 부서 룰은 대부분 이미 자동화되어 있으나 **부서 간 요소를 동시에 결합(Stacking)하거나 의도적으로 충돌(Counterpoint)시키는 상위 연출 엔진, AI 영상 특화 오프스크린 치환, 광학·시선 정밀 문법, 머치 6원칙 기반 QA 트리아지**에 7가지 고부가가치 공백이 확인되었다.

### 1.1 대조 감사 요약 (중복 구현 방지)

| PDF 영역 | 현재 `video-skills` 상태 | 판정 | `DES-105` 조치 |
|---|---|---|---|
| 프리프로덕션 1–9단계 골격(기획·대본·브레이크다운·일정·룩북·애니매틱·캐릭터/보이스·리딩WAV·파일럿 락) | `direction_brief.py`, `story_lint.py`, `scene_breakdown_sheet.py`, `production_schedule.py`, `preprod_lookbook_packager.py`, `animatic_review.py`, `table_read_preview.py` 등 코드 완비 | **완료** | 유지 + DOOD·리비전 컬러 페이지만 경량 확장 |
| 개별 샷 9종·앵글 7종·조명 11종·FACS 연기·J/L컷·4계층 사운드 | `shot-grammar-matrix.yaml`, `lighting-technique-matrix.csv`, `acting_planner.py`, `sonic_dramaturgy.py` 완비 | **부분 완료** | 누락 조명 4종·셔터 앵글·캐치라이트/Dead Eyes·숏사이딩 보강 |
| **12대 마스터 연출 조합(Stacking) + 5대 의도적 충돌(Counterpoint)** | 코드베이스 검색 `0건` (개별 부서 규칙만 분산 존재) | **미구현 (핵심 공백)** | **축 1** 신규 DB + 자동 조립 엔진 구축 |
| **30도 법칙(점프컷) · 시선 추적(Eye-Trace) 3×3 그리드 · 스크린 디렉션(L→R/R→L)** | `composition-craft.md` 산문 3줄만 존재, 실행 검증기 없음 | **산문 전용** | **축 2 · 축 3** 보드 스키마 + 자동 린터 구현 |
| **오프스크린 공간 치환(Off-Screen Space Economy)** | AI 군중·괴수·대규모 파괴 풀샷 Slop을 오프스크린+리액션 CU로 치환하는 자동 로직 없음 | **미구현 (AI 고효율)** | **축 4** 오프스크린 치환 권고/컴파일러 구현 |
| **형태 언어(Shape Language) & 픽사식 컬러 스크립트 바** | 캐릭터 조형 기하학 스키마 없음; `PREPROD-DECK.html`에 컬러 스크립트 시각화 없음 | **미구현** | **축 5** `persona-architecture` 확장 + 룩북 SVG/HTML 컬러 바 |
| **월터 머치 '편집 6원칙' 가중치 트리아지 & 쿨레쇼프 페어링** | `retry_patch.py`가 모든 결함을 동일 무게로 재시도(4% 소품 위치 때문에 51% 감정 명연기 폐기 위험) | **미구현 (비용/품질 직결)** | **축 6** `retry_patch.py` 6원칙 가중치 트리아지 도입 |
| **대본 잠금 컬러 리비전(White→Green) · DOOD 투입표 · Enter Late/Leave Early · 거시 긴장-이완 파동** | 리비전 diff→국소 롤백 연결 없음; DOOD 매트릭스 없음; 씬 진입/퇴장·연속 고긴장 피로 린트 없음 | **미구현** | **축 7** 리비전 락·DOOD·서사 밀도 린트 추가 |

---

## 2. 축 1 — 12대 마스터 연출 조합(Stacking) & 5대 의도적 충돌(Counterpoint) 엔진

> *"AI 영상 모델은 '무섭게', '슬프게' 같은 추상적 감정어보다 `24mm wide, 15-degree Dutch angle, harsh underlighting, dead eyes without catchlight, slow dolly in, cold cyan key` 같은 구체적 광학·연출 조합 공식에 훨씬 정확하게 반응한다."* (PDF p.34)

### 2.1 정본 레시피 DB (`video-preproduction-skills/cinematographer/references/directing-stack-recipes.yaml`)
- **12대 하모니 스태킹 레시피 (`STK-01`–`STK-12`)**:
  1. `STK-01` 압도적 위압감 & 강자의 등장 (`Low/Worm's-Eye` + `20-24mm` + `Symmetry/Tight Headroom` + `Backlight Silhouette + Volumetric` + `Unblinking minimal motion` + `Slow Dolly In` + `Long Take >=5s`)
  2. `STK-02` 고독·상실감 & 무력감 (`EWS/High Angle` + `28-35mm Deep Focus` + `>=70% Negative Space + Frame-in-Frame + Short-siding` + `5600-7000K Cool Soft/Low-Key` + `Dead Eyes` + `Static / Slow Dolly Out`)
  3. `STK-03` 극도의 불안·패닉 & 심리적 붕괴 (`CU/ECU + 15-25° Dutch Angle` + `18-24mm close distortion` + `Rough Handheld / Dolly Zoom` + `Split / Underlight + Flicker Practical` + `90° Shutter` + `Eye Dart` + `0.3-0.8s Fast Cut`)
  4. `STK-04` 일촉즉발 대치 & 긴장감 고조 (`MFS -> MS -> MCU -> CU -> ECU` 샷 축소 사다리 + `180° Axis Lock + Heavy OTS` + `Hard Light + Warm/Cool Contrast` + `Jaw clench / Grip insert` + `Cross-cutting 3s->2s->1s->0.5s`)
  5. `STK-05` 감정의 폭발 & 결정적 깨달음 (`MCU -> CU + Eye-Level` + `85-135mm f/1.8 Shallow DOF` + `Slow Dolly In / Orbit` + `Rembrandt + Vivid Catchlight` + `0.5s Pre-line inhale + Extended Listener Reaction` + `1-2s Audio Drop-out`)
  6. `STK-06` 친밀감·로맨스 & 심리적 유대 (`MCU Two-Shot + Eye-Level` + `Soft Foreground Depth Layer` + `Soft 2700-3200K Golden/Candle + Soft Rim` + `Duchenne smile + Gentle Rack Focus`)
  7. `STK-07` 액션의 타격감 & 속도감 (`FS <-> ECU` 교차 + `24-35mm + Tracking + Whip Pan + 90° Shutter` + `Anticipation -> Hit-stop 2-3f -> Follow-through` + `Cut on Action + 0.1s Pre-impact silence`)
  8. `STK-08` 서사적 반전 & 불길한 복선 (`WS/MS + Deep Focus f/8-f/11` or `Rack Focus FG->BG` + `Unexplained corner shadow in Negative Space` + `Match Cut + Low Dissonant Drone`)
  9. `STK-09` 공포 & 서스펜스의 점화 (`Back-tracking / Corridor POV` + `Short-sided subject + >50% dark Negative Space` + `Extreme Low-Key single practical flashlight/lighter` + `Slow Dolly In + False Calm delayed beat`)
  10. `STK-10` 영웅적 각성과 카타르시스 (`High Angle CU -> Eye-Level -> Low Angle MFS` + `Cool dark -> Warm Key/Rim temperature shift` + `Catchlight ignites` + `360° Orbit / Crane Up` + `Beat -> Insert -> WS release`)
  11. `STK-11` 코미디의 타이밍과 낙차 (`WS + Eye-Level + Static` + `High-Key even light` + `Epic CU build -> 0.1s Hard Cut to mundane WS` + `1s Deadpan Beat`)
  12. `STK-12` 몽환·기억·꿈 & 초현실 (`f/1.4 Shallow DOF + Mist Filter Halation + 270° Shutter + Slow-mo` + `Soft Backlight + Lens Flare + Pastel/Desaturated` + `Floating Gimbal + Dissolve`)

- **5대 의도적 충돌(Counterpoint) 레시피 (`CTP-01`–`CTP-05`)**:
  - `CTP-01` 화창한 하이키 조명 + 끔찍한 비극/폭력 (예: *Midsommar* 대낮 공포 — `LT-HIGHKEY` + `tragedy/violence` 결합 시 조명 린트가 오경고하지 않도록 `counterpoint_mode` 명시 면제!)
  - `CTP-02` 격렬한 감정/폭력 + 냉혹한 고정 와이드 샷 (`Static WS`로 감정적 도피처 차단)
  - `CTP-03` 평온한 일상 대사 + 눈치채지 못할 느린 달리 인 (`calm dialogue` + `imperceptible slow dolly in`으로 숨겨진 위협 암시)
  - `CTP-04` 잔혹/비극적 화면 + 경쾌·우아한 음악 대비 (포스트 `SND`/`MUS` 스코어 지시어로 전달; 영상 프롬프트 비BGM 원칙은 유지)
  - `CTP-05` 권력 역전·정체 각성 순간의 의도적 180도 축 넘기 (`intentional_axis_cross: true` + `axis_cross_reason` 자동 연결 → `FP01` 오경고 방지)

### 2.2 자동 조립 엔진 (`video-preproduction-skills/scripts/directing_stack_engine.py`)
- **역할:** `SCR` 씬/비트 감정 태그 + `DNT` 의도(`harmony` 기본 / `counterpoint` 명시)를 입력받아 `STK-01`–`STK-12` 또는 `CTP-01`–`CTP-05` 레시피를 자동 매칭하고, **영문 광학·구도·조명·셔터·캐치라이트·무빙 기술어 블록(`compiled_optical_en`)** 을 산출한다.
- **린트 코드 (`DK01`–`DK03`):**
  - `DK01` (`warning`): 레시피 ID가 `directing-stack-recipes.yaml`에 없는 미등록 값임.
  - `DK02` (`warning`): `harmony` 모드인데 씬의 조명·샷·렌즈 설정이 선택한 `STK-*` 레시피의 금지 충돌 규칙과 모순됨 (예: `STK-02 고독`인데 `High-Key + Tight CU` 충돌).
  - `DK03` (`info`): `CTP-*`(Counterpoint)가 선언되어 의도적 충돌 면제가 활성화된 컷에 서사적 이유(`counterpoint_rationale`)가 누락됨.

---

## 3. 축 2 & 축 3 — 광학·조명 정밀 확장 + 30도 법칙·시선 추적·스크린 디렉션 문법 린터

### 3.1 `lighting-technique-matrix.csv` 4종 확장 (11종 → 15종)
기존 11종에 실무 핵심 조명 4종을 추가하고 영문 AI 프롬프트 구문(`ai_phrase_en`)을 완비한다.
- `LT-UNDERLIGHT`: 하부 조명 (`low upward key from below chin, unnatural horror shadows rising across brow`)
- `LT-SHORT`: 숏 라이팅 (`short lighting: key illuminating far narrow side of turned face, near cheek sculpted in shadow`)
- `LT-BROAD`: 브로드 라이팅 (`broad lighting: key illuminating wider camera-facing side of face for open, unguarded look`)
- `LT-VOLUMETRIC`: 볼류메트릭 / 갓 레이 (`volumetric god rays slicing through haze and dust motes, deep atmospheric perspective`)

### 3.2 광학·프레이밍 정밀 속성 확장 (보드 & `prompt_assemble.py`)
`04_board/index.csv` 선택 열(미기재 시 자동 기본값 → 100% 하위 호환) 및 영문 프롬프트 컴파일러 연동:
- `shutter_angle`: `180deg` (기본 영화적 자연 모션블러) | `90deg` (날카로운 전투·패닉 스타카토 질감) | `270deg` (몽환·취기 잔상)
- `catchlight_policy`: `vivid` (생동감·희망·눈물 반사) | `muted` (피로·억제) | `dead_eyes` (절망·세뇌·광기 — 명시적으로 `zero catchlight in eyes, hollow lifeless gaze`)
- `lookroom_policy`: `normal` | `short_sided` (바라보는 쪽 벽에 가둬 답답함·등 뒤 위협 암시) | `negative_space_dominant` (화면 `>=60%` 여백)
- `focal_zone_start` / `focal_zone_end`: 3×3 시선 추적 그리드 (`TL`, `TC`, `TR`, `ML`, `MC`, `MR`, `BL`, `BC`, `BR`)
- `screen_direction`: `L2R` (순행·전진) | `R2L` (역행·저항·위협) | `toward_cam` | `away_cam` | `static`
- `blocking_geometry`: `linear` | `triangular_depth` (전경·중경·후경 3인 삼각 권력 구도) | `proxemics_step_in` | `proxemics_step_back`

### 3.3 시네마토그래피 문법 린터 (`video-preproduction-skills/scripts/cinematography_grammar_lint.py`, `CG01`–`CG04`)
| 코드 | 심각도 | 검사 로직 |
|---|---|---|
| `CG01` | warning | **30도 법칙 위반 / 점프컷 위험:** 같은 씬·같은 주 피사체의 연속 2컷이 동일한 샷 사이즈 + 동일한 카메라 앵글 + 카메라 이동 없음(`Static`→`Static`)인데 의도적 `jump_cut` 표시가 없음 |
| `CG02` | warning | **스크린 디렉션 무근거 반전:** 연속 추격/이동 컷에서 `screen_direction`이 `L2R` ↔ `R2L`로 급반전되었는데 중간 중립 컷(`toward_cam`/`away_cam`)이나 방향 전환 사유가 없음 |
| `CG03` | warning | **시선 추적(Eye-Trace) 급점프:** 빠른 컷(`<= 2.0s`) 연결에서 앞 컷 `focal_zone_end`와 다음 컷 `focal_zone_start`의 맨해튼 거리가 `>= 3`(예: `TL` → `BR`)인데 `intentional_jolt` 플래그가 없음 |
| `CG04` | warning | **광학·조명 모순:** `dead_eyes`와 `LT-HIGHKEY`/`LT-BUTTERFLY`가 `CTP-*` 없이 충돌하거나, `90deg` 스타카토 셔터가 `STK-12 몽환`/`STK-06 로맨스`에 오배치됨 |

---

## 4. 축 4 — 오프스크린 공간 치환기 (Off-Screen Space Economy, `OS01`–`OS02`)

AI 영상 생성의 최대 품질 함정은 **대규모 군중, 거대 괴수/파괴, 복잡한 다중 신체 상호작용을 풀 샷(WS/FS)으로 정면 생성하다가 형태 붕괴(Slop)가 나는 것**이다. PDF p.39의 원리를 자동 규칙으로 승격한다.

- **모듈:** `video-preproduction-skills/scripts/offscreen_economy.py`
- **자동 감지 트리거:** `02_bible/scene-breakdown-v1.json` + `04_board/index.csv`를 스캔해 다음 고위험 조합을 검출한다:
  1. 군중/엑스트라(`extras` 존재 또는 `crowd/army/soldiers/궁녀들/병사들`) + `WS`/`FS` 풀샷 직접 묘사
  2. 거대 괴수·대규모 건물 붕괴·폭발 전경 + `WS`/`EWS` 장기 컷(`>= 4s`)
  3. 다수 인물 동시 근접 난투/복잡한 손 상호작용
- **치환 레시피 자동 제안 (`offscreen_plan`):**
  - `reaction_plus_sound`: 오프스크린 대형 SFX(발소리·붕괴음·함성) + 전경 주연 **리액션 CU/MCU** + 얼굴에 스치는 그림자/광원 반사
  - `debris_shadow_insert`: 바닥에 떨어지는 파편·물컵 진동·거대한 그림자 **ECU/Insert** → 주연 시선 반응 컷
  - `foreground_occlusion`: 좁은 문틈·기둥 전경 가림(`Frame-in-Frame`)으로 화면의 50%를 가려 AI 생성 복잡도를 절반 이하로 절감
- **린트 코드:**
  - `OS01` (`warning`): AI Slop 고위험 대규모 군중/괴수/파괴 풀샷이 오프스크린 치환 검토 없이 배치됨 (치환 권고안 JSON 자동 첨부)
  - `OS02` (`info`): 오프스크린 치환이 적용된 컷의 프롬프트에 `offscreen sound source` + `reaction/shadow/debris visual cue`가 정상 결속되었는지 확인

---

## 5. 축 5 — 형태 언어(Shape Language) & 픽사식 컬러 스크립트 바 시각화

### 5.1 캐릭터·공간 조형 언어 (`CHR-nn.md` `## persona-architecture` 확장)
- 기존 `persona-architecture`에 선택 블록 `shape_language` 추가:
  ```json
  "shape_language": {
    "primary_shape": "circle",
    "hidden_accent_shape": "triangle",
    "arc_progression": "circle_to_angular_as_truth_emerges",
    "silhouette_hook": "wide celadon skirt with sharp angular hairpin and taut braided silhouette"
  }
  ```
- **자동 반영:** `image_prompt_compiler.py`가 캐릭터 시트/기준 이미지 영문 프롬프트를 생성할 때 `shape_language`를 **실루엣 가독성(`clear readable silhouette`) + 조형 키워드**로 자동 번역해 삽입한다 (`circle` → soft rounded contours, approachable posture; `square` → broad sturdy boxy shoulders, grounded stance; `triangle` → sharp angular jaw/collar/diagonal silhouettes, kinetic threat).

### 5.2 픽사식 컬러 스크립트 바 (`scripts/preprod_lookbook_packager.py` 확장)
- `02_bible/LOOK.md`, `03_conti/DNT*.md`(`visual_progression.color_script`), `02_bible/scene-breakdown-v1.json`, `light-color-matrix.csv`를 읽어 **씬별 색상 스와치 스트립(Primary Hue / Secondary / Accent / Color Temp K / Contrast Ratio / Palette Formula: Analogous · Complementary · Discordant Accent)** 을 계산한다.
- `06_prompt/PREPROD-DECK.html` 상단에 **가로 일렬 SVG/CSS Color Script Strip**을 자동 렌더링해, 사용자가 `CP-PRE`에서 작품 전체의 색채·명암 감정선을 픽사 스튜디오처럼 1초 만에 검수할 수 있게 만든다.

---

## 6. 축 6 — 월터 머치 '편집 6원칙' 가중치 QA 트리아지 & 쿨레쇼프 페어링

### 6.1 머치 6원칙 가중치 모델 (`references/retry-patch-rules.yaml` & `production/retry_patch.py`)
클립 QA(`QA5`) 불합격 시, 원인을 6개 축의 가중치로 분류해 **불필요한 재생성(크레딧 낭비 + 명연기 폐기)을 막고 결정적 결함만 정확히 재시도**한다.

| 우선순위 | 머치 축 | 가중치 | 대표 결함 유형 | 트리아지 판정 |
|---:|---|---:|---|---|
| 1 | **Emotion (감정)** | **51%** | 표정 붕괴, `dead_eyes` 오발, 과잉 연기(melodrama), 립싱크/감정 불일치 | **Tier 1 — Must-Retry (무조건 재생성)** |
| 2 | **Story (스토리)** | **23%** | 핵심 소품/행동 누락, 대사 누락, 서사 정보 미전달, 정체성(얼굴) 붕괴 | **Tier 1 — Must-Retry (무조건 재생성)** |
| 3 | **Rhythm (리듬)** | **10%** | 동작 템포 과속/지연, 끝부분 데드 에어 | **Tier 2 — Post-Trim 우선 (트림/속도 보정 불가 시만 재시도)** |
| 4 | **Eye-Trace (시선 추적)** | **7%** | 주목점 위치 이탈 | **Tier 2 — Post-Reframe 우선 (1080p 크롭 보정 불가 시만 재시도)** |
| 5 | **2D Plane (화면 평면)** | **5%** | 180도 축 오류, 좌우 시선 뒤바뀜 | **Tier 2 — 대화 씬이면 Retry, 단발 인서트면 조건부 수용** |
| 6 | **3D Continuity (물리 연속성)** | **4%** | 배경 컵 위치 미세 이동, 소매 주름 차이 | **Tier 3 — Accept-with-Residual (Emotion+Story가 `>=95%`면 재생성 금지, 채택 권고!)** |

### 6.2 쿨레쇼프 리액션 페어링 (`acting_planner.py` 확장)
- 감정 강도 `>= 4`인 충격·상실·각성 씬에서 `acting_planner.py`가 배우 얼굴에 모든 감정을 과장해 몰아넣지 않고, **`[무표정/절제 CU] + [단서/대상 Insert] + [미세 동요 Reaction CU]` 3컷 쿨레쇼프 페어링** 패턴을 기본 제안하도록 보강한다(과잉 연기 방지 + AI 표정 일관성 대폭 향상).

---

## 7. 축 7 — 대본 잠금 리비전 컬러 페이지 · DOOD 투입 매트릭스 · 서사 밀도 린트

### 7.1 대본 잠금 & 컬러 페이지 리비전 관리 (`video-preproduction-skills/scripts/script_revision_lock.py`, `RV01`–`RV02`)
- **동작:** `QA1` 대본 잠금(`lock`) 시 씬별 SHA-256 스냅샷을 `01_story/script-revisions-v1.json`에 **`White` (Rev 0)** 로 기록한다.
- 잠금 이후 `SCR.md`가 수정되면 `revise` 명령이 **할리우드 표준 컬러 시퀀스 (`White → Blue → Pink → Yellow → Green → Goldenrod`)** 로 리비전을 증가시키고, **실제로 바뀐 씬 ID 목록(`changed_scenes`)만 정확히 diff 추출**한다.
- 추출된 `changed_scenes`는 `scripts/checkpoint_report.py impact --phase pre`와 자동 연동되어, 수정되지 않은 씬의 보드·이미지·프롬프트는 보존하고 **영향받는 씬만 국소 재검수**한다.
- **린트 코드:**
  - `RV01` (`warning`): 대본 잠금(`script-revisions-v1.json`) 이후 `SCR.md`가 변경되었으나 새 컬러 리비전이 기록되지 않음(수정 이력 누락).
  - `RV02` (`warning`): 최신 컬러 리비전에서 변경된 씬(`changed_scenes`)의 하류 브레이크다운(`scene-breakdown-v1.json`) 또는 보드가 아직 갱신되지 않음.

### 7.2 스트립보드 & DOOD (Asset Out of Waves) 매트릭스 (`scripts/production_schedule.py` 확장)
- 기존 웨이브 일정표에 **DOOD(Day/Wave Out of Days) 매트릭스**를 추가한다:
  - 행: 모든 `CHR-*`, `LOC-*`, `PRP-*`(Hero Props)
  - 열: `WAVE-0`, `WAVE-1-1`, ..., `WAVE-1-N`
  - 셀 표기: `S`(Start 첫 등장) · `W`(Work 사용) · `H`(Hold 대기) · `F`(Finish 마지막 등장) · `SWF`(단일 웨이브 완료)
- **로케이션/룩 클러스터링(Stripboard 뷰):** 동일 `LOC-*` + 동일 `time_of_day` 컷을 묶어 보여주는 `stripboard_clusters` 블록을 추가해 일관된 조명·배경 참조 배치 실행을 지원한다.

### 7.3 서사 밀도 & 거시 페이싱 린트 (`video-preproduction-skills/scripts/story_lint.py` 확장, `SL21`–`SL22`)
- `SL21` (`warning` — **Enter Late, Leave Early**): 씬 도입 첫 2줄이 순수 진입·인사·착석("문을 두드린다/인사한다/자리에 앉아 물을 마신다")만으로 시작하거나, 핵심 전환 이후 불필요한 작별 인사가 길게 이어질 때 경고.
- `SL22` (`warning` — **Macro Tension-Release Wave**): 4씬 이상 연속으로 모든 씬의 긴장 강도가 최고치(`>= 4/5`)로만 유지되어 이완/브리더(Breather) 구간이 전무할 때 관객 피로도 경고.

---

## 8. `video-skills` 기존 파일별 수정·변경 설계 매트릭스

이 설계를 적용할 때 **새로 만들 파일(4개)** 과 **수정할 기존 파일(12개)** 은 아래와 같다. 기존 테스트 및 레거시 프로젝트에 대한 파괴적 변경은 0건(모든 신규 열/블록은 선택 입력 + 기본값 폴백)으로 설계한다.

### 8.1 신규 추가 파일 (4개)
| 파일 경로 | 역할 |
|---|---|
| `video-preproduction-skills/cinematographer/references/directing-stack-recipes.yaml` | 12대 마스터 하모니 조합(`STK-01`–`STK-12`) + 5대 의도적 충돌(`CTP-01`–`CTP-05`) 정본 DB (영문 AI 광학·조명·구도 구문 포함) |
| `video-preproduction-skills/scripts/directing_stack_engine.py` | 비트/씬 감정→`STK-*`/`CTP-*` 자동 매칭·영문 광학 구문 컴파일·모순 린트(`DK01`–`DK03`) |
| `video-preproduction-skills/scripts/cinematography_grammar_lint.py` | 30도 법칙(`CG01`) · 스크린 디렉션(`CG02`) · 시선 추적 3×3 그리드(`CG03`) · 광학/조명 모순(`CG04`) + 오프스크린 치환 권고(`OS01`–`OS02`) 통합 검증기 |
| `video-preproduction-skills/scripts/script_revision_lock.py` | 대본 잠금 & 할리우드 컬러 리비전(`White→Blue→Pink→Yellow→Green`) 씬별 diff 추적(`RV01`–`RV02`) |

### 8.2 기존 파일 수정 대상 (12개)
| 기존 파일 | 구체적 수정 내용 | 호환성 영향 |
|---|---|---|
| `video-preproduction-skills/lighting-director/references/lighting-technique-matrix.csv` | `LT-UNDERLIGHT`, `LT-SHORT`, `LT-BROAD`, `LT-VOLUMETRIC` 4행 추가 (11→15종) | 추가 전용 (무영향) |
| `video-preproduction-skills/scripts/lighting_technique_check.py` | `CTP-*` Counterpoint가 선언된 컷은 `tod_conflicts` / 감성 충돌 경고를 자동 면제(`counterpoint_exempt`) | 하위 호환 |
| `video-preproduction-skills/scripts/cp2/prompt_assemble.py` | `directing_stack_engine`의 `compiled_optical_en` + `shutter_angle` + `catchlight_policy`(`vivid/dead_eyes`) + `lookroom_policy`(`short_sided`) + `offscreen_plan` 영문 프롬프트 블록 자동 주입 | 선택 필드 기반 (무영향) |
| `video-preproduction-skills/scripts/acting_planner.py` | 고강도(`>=4`) 감정 씬에 쿨레쇼프 3컷 리액션 페어링 권고 메타 추가 + `STK-*`/`CTP-*` 레시피 연계 | 추가 필드 (무영향) |
| `video-preproduction-skills/scripts/image_prompt_compiler.py` | `CHR-nn.md`의 `shape_language`(`circle/square/triangle` + `silhouette_hook`)를 영문 캐릭터 시트 프롬프트에 자동 반영 | 선택 필드 기반 (무영향) |
| `video-preproduction-skills/scripts/story_lint.py` | `SL21`(Enter Late, Leave Early) 및 `SL22`(연속 고긴장 피로 경고) 2개 규칙 추가 | `warning` 수준 (무차단) |
| `scripts/production_schedule.py` | `dood_matrix`(Asset Out of Waves: `S/W/H/F`) 및 `stripboard_clusters`(로케이션·시간대 클러스터) 산출 및 `PRODUCTION-SCHEDULE.md` 표 렌더링 추가 | 추가 블록 (무영향) |
| `scripts/preprod_lookbook_packager.py` | 씬별 **픽사식 컬러 스크립트 스트립(SVG/CSS Color Script Bar)** + `STK-*`/`CTP-*` 배지 + DOOD 요약을 `PREPROD-DECK.html`에 자동 렌더링 | 시각 섹션 추가 (무영향) |
| `video-production-skills/production/retry_patch.py` & `references/retry-patch-rules.yaml` | **월터 머치 편집 6원칙 가중치 트리아지(`triage_failure`)** 추가 (Tier 1 Must-Retry 74% / Tier 2 Post-Fix 17% / Tier 3 Accept-with-Residual 9%) | 기존 `build_patch` 유지 + 신규 `triage` API |
| `scripts/checkpoint_report.py` | `CP-PRE` 카드에 `script_revision`(현재 컬러 페이지·변경 씬 수), `cinematography_grammar`(`CG`/`OS` 경고 수), `directing_stack` 적용률 요약 추가; `impact`에 `changed_scenes` 연동 | 추가 필드 (무영향) |
| `scripts/stage_bridge.py` | `P1`/`QA1`(리비전 잠금), `P4`(`cinematography_grammar_lint.py`), `P6`(`directing_stack_engine.py`) 명령 연결 | 명령 목록 확장 |
| `references/lint-code-registry.csv` & `SKILL.md` | 신규 코드 11종(`DK01`–`DK03`, `CG01`–`CG04`, `OS01`–`OS02`, `RV01`–`RV02`, `SL21`–`SL22` → 총 13종) 등록 및 오케스트레이터 요약 1단락 추가 | 거버넌스 0 error 유지 |

---

## 9. 반영 시 기대 효과 (Before → After)

| 개선 영역 | 현재 (`Before`) | `DES-105` 반영 후 (`After`) | 체감 효과 |
|---|---|---|---|
| **연출 밀도 & AI 프롬프트 재현력** | 샷·조명·연기 규칙이 부서별로 흩어져 있어, 추상적 감정어에 의존하거나 요소끼리 엇박자가 날 수 있음 | 12대 하모니(`STK`) + 5대 충돌(`CTP`) 레시피가 샷·렌즈·셔터·조명·캐치라이트·무빙을 **한 번에 영문 광학 기술어로 일관 조립** | "영화 같은 컷"이 우연이 아니라 재현 가능한 공식으로 고정됨 |
| **컷 연결 완성도 (시선·축·점프컷)** | 180도 법칙만 `floorplan_svg`에서 검사, 점프컷(30도)·시선 튐(Eye-Trace)·이동 방향 반전은 미검사 | `CG01`–`CG04`가 30도 점프컷·L→R/R→L 반전·빠른 컷 시선 급점프를 보드 단계에서 사전 차단 | 편집 시 "어딘가 어색하게 튀는" Amateur 컷 대폭 감소 |
| **AI Slop 방지 & 크레딧 절감** | 군중·괴수·대규모 파괴를 WS 풀샷으로 억지 생성해 뭉개지고 재시도 반복 | `OS01`이 생성 전에 고위험 풀샷을 **오프스크린 SFX + 리액션 CU + 그림자/파편**으로 자동 치환 | 생성 실패율·재시도 크레딧 절감 + 오히려 더 시네마틱한 공포/스케일 |
| **프로덕션 재시도 의사결정** | 감정 연기가 완벽한 클립도 사소한 소품 연속성(4%) 때문에 폐기하고 재생성 | 월터 머치 6원칙 가중 트리아지(`Emotion 51% > Story 23% ... > 3D Continuity 4%`)로 **명연기 보호 + 포스트 해결 가능 건 재시도 생략** | 불필요한 재생성 비용 절감 & 작품의 감정적 타격감 극대화 |
| **시각적 사전 검수(`CP-PRE`)** | 텍스트 중심의 `LOOK.md`와 JSON만으로 전체 색감 흐름 파악 | `PREPROD-DECK.html` 상단에 **픽사식 씬별 컬러 스크립트 바** + DOOD 투입표 자동 시각화 | 사람이 1초 만에 전체 톤·색온도 아크·에셋 집중 구간을 검수 |
| **수정 대응 속도 (국소 롤백)** | 대본 수정 시 어느 씬이 바뀌었는지 수동 파악 | 할리우드 컬러 리비전(`White→Blue→Pink`)이 **변경된 씬 ID만 자동 diff**해 `checkpoint_report impact`로 국소 재작업 | 대본 수정 시 전체 재작업 방지, 프리→프로 재개 속도 대폭 향상 |

---

## 10. 구현 작업지시서 (권장 실행 순서)

- **W1 (DB & 조명 확장):** `directing-stack-recipes.yaml` (12 `STK` + 5 `CTP`) 작성 + `lighting-technique-matrix.csv` 4종(`LT-UNDERLIGHT`, `LT-SHORT`, `LT-BROAD`, `LT-VOLUMETRIC`) 추가 + `lint-code-registry.csv` 13개 코드 등록.
- **W2 (연출 조합 & 광학/오프스크린 엔진):** `directing_stack_engine.py` (`DK01`–`DK03`) + `cinematography_grammar_lint.py` (`CG01`–`CG04`, `OS01`–`OS02`) 구현 + `prompt_assemble.py` · `lighting_technique_check.py` · `image_prompt_compiler.py` (`shape_language`) 연동.
- **W3 (머치 6원칙 QA 트리아지 & 쿨레쇼프):** `retry-patch-rules.yaml` · `production/retry_patch.py` 머치 가중치 `triage` 추가 + `acting_planner.py` 쿨레쇼프 리액션 페어링 추가.
- **W4 (리비전 락 · DOOD · 컬러 스크립트 · 서사 밀도):** `script_revision_lock.py` (`RV01`–`RV02`) 구현 + `production_schedule.py` DOOD/Stripboard 확장 + `preprod_lookbook_packager.py` 컬러 스크립트 바 렌더링 + `story_lint.py` `SL21`–`SL22` 추가.
- **W5 (오케스트레이터 통합 & 검증):** `checkpoint_report.py` · `stage_bridge.py` · `SKILL.md` 연동 + 종합 테스트 `video-preproduction-skills/tests/test_des105_cinematic_mastery.py` 작성 및 전체 회귀/거버넌스 0 error 통과 후 커밋·푸시.

---

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-26 | `(신규)` → `draft` | user | 사용자 지시: `프리프로덕션 단계 안내.pdf`(41p) 대조 감사 후 보완·개선 항목, `video-skills` 기존 파일 수정 범위, 기대 효과 설계 문서 작성 | `DES-105` 초안 (`DK01`–`DK03`, `CG01`–`CG04`, `OS01`–`OS02`, `RV01`–`RV02`, `SL21`–`SL22`) |
| 2026-12-26 | `draft` → `review` | agent(agy) | W1–W5 전 7대 축 구현 및 `test_des105_cinematic_mastery.py` 종합 검증 준비 | 자체 검증 |
| 2026-12-26 | `review` → `approved` | user | 사용자 지시: "응 진행해줘 그리고 반영률도 체크해줘 100% 다 되면 나한테 보고해" | W1–W5 구현 승인 |
| 2026-12-26 | `approved` → `active` | agent(agy) | 인수 보고서 `docs/qa/2026-12-26-des105-acceptance-report.md` 및 전체 테스트(115/115)·거버넌스 0 error 통과 | 정본 활성 |
