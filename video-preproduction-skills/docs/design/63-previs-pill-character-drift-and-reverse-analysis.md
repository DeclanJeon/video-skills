# DES-63 — 범용 카메라 프리비즈(Pill Stand-in · 137 카메라 어휘), 캐릭터 드리프트 진단·복구 및 근거 기반 영상 역분석 계약

- **문서 ID:** `DES-63` · **상태:** `draft` (승인 대기) · **작성일:** 2026-12-15
- **대상 저장소:** `/home/declan/Documents/Projects/Products/04_Skills/Skills-and-Automation/video-skills`
- **상위/연계 계약:**
  - 프리비즈·모션 전이: [DES-35](35-previs-v2v-camera-lock-contract.md), [DES-39](39-previs-guided-motion-bundle.md), [DES-46](46-bonedry-plate-and-complex-motion-contract.md), [DES-50](50-threejs-plate-fallback-and-viewer.md), [DES-60](60-previs-first-class-clip-and-provider-neutral-motion-transfer.md)
  - 캐릭터·연속성·참조: [DES-37](37-generation-manifest-and-reference-plan.md), [DES-45](45-action-prompt-compilation-and-slot-dialects.md), [DES-48](48-continuity-seam-and-jump-cut-mitigation.md), [DES-49](49-reference-planner.md), [DES-61](61-direction-realization-loop.md)
  - 벤치마크·리서치: [DES-04](04-qa1-audience-reaction.md), [DES-62](62-shortform-planning-structure-and-delivery-gaps.md)
- **외부 근거 레퍼런스 (2026-12-15 열람 검증):**
  1. `sirioberati/ai-filmmaking-camera-control-seedance-2-5` (MIT, ★730) — Pill/Pin stand-in, Failure Ladder, Video vs Sketch-Sheet 트레이드오프, 137 카메라 무브먼트 어휘
  2. `Nagacash/character-continuity-skill` (MIT / CC BY 4.0) — 7대 드리프트 분류, Repair vs Regenerate 결정 트리, Canon→Turnaround→Detail Plates→Lighting Test 순서, `LOCKED`/`FREE` 정체성 블록
  3. `hechucaixuanzhi/character-anchor-skill` (MIT) — Golden Reference Gallery(승인 앵커 vs 실패·피드백 분리)
  4. `nigo-studio/ai-film-skills` (MIT) — Brief 확장 패턴 및 단독/3뷰 규격(혼합 시트 bleed 경계 포함)
  5. `dichenxiang/muse-video-prompt` / `masonmosen/muse-video-prompt-skill` (MIT, ★827) — 프레임번호+타임스탬프 컨택트 시트 역분석, 관찰/추측/창작 분리

---

## 1. 배경 및 해결하려는 3가지 범용 결함

현재 `video-skills`는 `DES-35/46/50/60`(BoneDry + Three.js 프리비즈 및 provider-neutral 모션 전이), `DES-48/49`(연속성 심 완화 및 참조 플래너), `DES-61/62`(연출 실현 루프 및 구조 측정)까지 고도화되어 있다. 그러나 특정 모델(`Seedance`, `Muse` 등)에 종속되지 않고 **모든 R2V/V2V·멀티샷 AI 영상 제작에 범용 적용할 때** 아래 3가지 실전 공백이 남아 있다.

| # | 공백 | 현재 상태 (코드/문서 근거) | 실전 문제 |
|---|---|---|---|
| **G1** | **프리비즈 stand-in의 동작 누수(body-motion leakage)** | `DES-50` `threejs/scene.js`는 팔다리가 있는 관절 마네킹(`buildMannequin`)만 지원한다. | 순수 카메라 워킹(orbit, dolly-zoom, whip-pan, FPV 등)만 잠그고 인물의 연기는 모델이 자연스럽게 생성하길 원할 때, 관절 마네킹을 넣으면 V2V/R2V 모델이 로봇 같은 뻣뻣한 마네킹 동작까지 복제한다. |
| **G2** | **캐릭터 드리프트의 체계적 진단·복구 분기 및 조명 스트레스 테스트 부재** | `character-designer`는 `#anchor` 1–3문장과 7뷰를 정의하고, `continuity-reviewer`는 `face_gate.py`/`voice_gate.py`로 판정한다. 그러나 드리프트 원인 분류(7대 원인), `LOCKED`/`FREE` 경계, 실조명 사전 테스트, 결함 발견 시 `Repair` vs `Regenerate` 판정 규칙이 분산·누락되어 있다. | 샷이 늘어날수록 캐릭터가 점진적으로 어려지거나(age regression)·흉터가 소실되거나·조명 변화로 타인처럼 변할 때, 원인 제거 없이 무조건 재생성하거나(크레딧 낭비) 잘못된 얼굴을 복원(더 선명한 다른 사람)하는 실수가 반복된다. |
| **G3** | **레퍼런스 영상 역분석 시 관찰·추측·창작 혼재** | `concept-benchmark`는 1fps 분해와 `flucto analyze prepare`를 안내하지만, 프레임 번호+타임스탬프 컨택트 시트 생성과 "관찰 사실 vs 추측 vs 창작 보완"의 명시적 분리 규칙이 표준화되어 있지 않다. | 레퍼런스 분석 문서나 BMK/BOR에 실제로 안 본 프레임의 렌즈 초점거리·조명 장비·미청취 대사가 사실처럼 기록되어 환각이 하류 프롬프트로 전파된다. |

### 1.1 명시적 제외 항목 (채택하지 않는 외부 리소스)

| 외부 리소스 | 제외 사유 (`video-skills` 기존 계약 충돌) |
|---|---|
| `MaxLiu22/Motion2MixamoRig` | `DES-50`(2026-12-11)에서 Blender 의존성을 코드까지 전면 삭제함. 또한 내부 인체·추론 가중치에 비상업적(non-commercial) 제한이 있어 상업/수익화 파이프라인에 부적합. |
| `debpalash/VoiceStudio` | `backend-registry.yaml`의 잠금 결정("노트북 로컬 중량 추론 금지", `typecast` API + `voxcpm2-colab` Apache-2.0) 및 **AGPL-3.0** 라이선스 리스크와 충돌. 단, `backend-registry.yaml`에 `status: candidate` 참고 주석만 허용. |
| 특정 호스트 종속(`Tein MCP`, `Muse4AI` 클라이언트) | `DES-47`·`DES-60`의 provider-neutral 원칙 위반. 프로바이더 종속 호출은 `MotionTransferAdapter` / 호스트 어댑터 경계 밖으로 격리한다. |

---

## 2. 설계 모듈 A — 범용 카메라 프리비즈 고도화 (`DES-50`·`DES-60` 확장)

특정 모델(Seedance 2.5)에 종속되지 않도록 **`DES-60`의 `MotionTransferAdapter` 및 `DES-50`의 `threejs` 엔진 위에 provider-neutral 개념**으로 통합한다.

### 2.1 `standin_mode` 추상화 (`pill` | `pin` | `mannequin` | `empty_set`)

기존 `threejs/scene.js`와 `frame_script.py`의 인물 표현을 4가지 모드로 추상화한다.

| `standin_mode` | 형상 | 모델에 전달되는 신호 | 모델에 자유를 주는 영역 | 기본 적용 기준 (플래너 자동 추천) |
|---|---|---|---|---|
| **`pin`** *(신규 권장 기본)* | 머리+슬림 몸통의 줄무늬 핀(팔다리 없음) + 눈높이 정면 흰 점(`FACING_MARKER`) | 위치, 신장 비율, 정면 방향, 카메라 궤적, 컷 타이밍 | 팔다리 동작, 자연스러운 보행·표정·연기 | **M1–M2 카메라 중심 컷** (orbit, crane, dolly-zoom, one-take, 대화·보행 등 동작 잠금이 불필요한 대다수 컷) |
| **`pill`** *(신규)* | 단순 줄무늬 캡슐(인물/제품 공용) + 눈높이 흰 점 | 점유 부피, 위치, 정면 방향, 카메라 궤적 | 전신 실루엣·동작 전체 | 제품 스핀(`OBJ`/`PRD`), 원거리 군중, 추상 블로킹 |
| **`mannequin`** *(기존)* | 관절형 스틱 마네킹(BoneDry / Three.js) | 정확한 사지 포즈, 소품 파지, 격투/안무 동선 | 외형·질감·얼굴 | **M3–M4 정밀 동작 컷** (손-소품 상호작용, 안무, 격투 동선 고정 필수 시) |
| **`empty_set`** *(신규)* | 인물 없음, 거친 공간 블록만 렌더 | 순수 카메라 이동·공간 원근만 | 인물 배치·동작 전체 | 풍경·건축·무인 인서트·카메라 패스 전용 |

**핵심 원리 (Failure Ladder 기반):**
- 레퍼런스 영상은 *카메라 경로*와 *인체 동작* 두 가지를 함께 운반한다. `M1–M2`(카메라만 고정하면 되는 컷)에 `mannequin`을 쓰면 경직된 로봇 움직임이 누수되므로, `previs_planner.py`가 모션 등급(`M0`–`M4`)에 따라 `standin_mode`를 자동 추천하도록 확장한다:
  - `M0`: 프리비즈 불필요 (`not_needed`)
  - `M1`/`M2` (카메라 워킹·프레이밍·멀티샷 타이밍이 핵심, 사지 안무 비필수): **`pin`** (제품은 **`pill`**)
  - `M3`/`M4` (특정 포즈·상호작용·복합 안무 필수): **`mannequin`** (M4는 기존 `DES-50`대로 BoneDry 필수, Three.js 폴백 금지 유지)

### 2.2 프리비즈 전달 경로 선택 (`delivery_mode`: `plate_video` vs `sketch_sheet`)

`DES-39`의 `previs_ref` 번들에 경량 대안 경로를 선택지로 추가한다.

| `delivery_mode` | 입력 형태 | 강점 | 한계 (실측 근거) | 권장 용도 |
|---|---|---|---|---|
| **`plate_video`** *(기본)* | 3D 플레이트 MP4 (`reference_video`) | 프레임 단위 정확한 컷 타이밍·카메라 속도 고정 (9/9 컷 적중) | 비디오 참조 지원 모델 필요, 비용 상대적 높음 | 컷 타이밍·원테이크·고속 카메라(whip pan, FPV, orbit) 고정 필수 컷 |
| **`sketch_sheet`** *(신규 옵션)* | 3D 플레이트에서 핵심 프레임을 추출·윤곽선화한 컨택트 시트 1장 (`reference_image`, 예: 3×3 그리드) | 이미지 참조만 지원하는 모델(비디오 참조 미지원 호스트)에서도 사용 가능, 비용 저렴, 자연스러운 동작 | 타임클럭 부재로 컷 시점이 **0.2~0.8초 드리프트** 가능 | 저비용 초안, 비디오 참조 미지원 모델 폴백, 카메라 해석 자유도를 허용하는 컷 |

- `previs_planner.py`는 선택 모델의 `model-facts`에서 `mode_reference_caps.video_edit`(비디오 참조 지원 여부)를 읽어, 지원 시 `plate_video`, 미지원 시 `sketch_sheet` 폴백을 제안하되 **타이밍 드리프트 경고(`PV-SKETCH-DRIFT`)**를 번들 메타에 명시 기록한다.

### 2.3 범용 카메라 무브먼트 어휘 카탈로그 (`references/camera-move-catalog.yaml` 신설)

`sirioberati`의 137종 템플릿 분류 체계를 특정 엔진 코드 복사가 아닌 **재사용 가능한 카메라 프리셋 메타데이터 카탈로그**로 추상화하여 `cinematographer`와 `previs_v2v/spec_draft.py`가 공통 참조한다.

- **카테고리 체계 (6대 패밀리):**
  1. `CAM` — 기본·복합 카메라 무브 (Dolly-In/Out, Dolly-Zoom/Vertigo, Orbit 180°/360°, Arc & Rise, Crane Up/Down, Whip Pan, Pan Reveal, FPV Dive, Barrel Roll, Dutch Push 등)
  2. `ONE` — 원테이크 복합 궤적 (Crane→Follow→Whip, Corridor Track→Door Reveal 등)
  3. `ACT` — 액션·동적 추적 (Bullet-Time Orbit, Over-the-Shoulder Chase, Impact Shake Push 등)
  4. `SC` — 공간 제약 씬 (Car Interior, Narrow Alley, Stairwell Spiral, Mirror/Window Reveal 등)
  5. `OBJ` / `PRD` — 제품·사물 연출 (Product 360° Spin, Glambot Slow-Mo Arc, Macro Slide Reveal 등)
  6. `FAM` — 시그니처 시네마틱 샷 문법 (360° Booth Spin, God's Eye Pull-Back, Kubrick One-Point Track 등)
- **각 항목 스키마:** `id`, `family`, `name_ko`, `name_en`, `default_standin_mode`, `duration_range_s`, `motion_class(M1–M4)`, `camera_spatial_preset`(시작/중간/끝 상대 좌표·FOV 파라미터), `prompt_motion_phrases`(모델 중립 카메라 서술).
- **프롬프트 역할 분리 강화 (`DES-45`·`DES-47` 연계):** `plate_video`를 사용하는 프리비즈 컷의 프롬프트 컴파일 시, `Reference Asset Roles` 블록에 아래 3대 실사화 가드를 자동 주입한다:
  1. 플레이트 영상은 **카메라 경로·프레이밍·타이밍·피사체 위치/방향**만 참조한다.
  2. 줄무늬 핀/캡슐(`pin`/`pill`)과 회색 기하 박스는 실사 인물/제품/실제 공간으로 **완전 치환**하며, 줄무늬·회색 점토 질감·마커 점을 최종 프레임에 남기지 않는다.
  3. 얼굴·의상·색감은 전용 `identity_ref`·`location_ref`와 텍스트 묘사에서만 가져온다.

---

## 3. 설계 모듈 B — 캐릭터 정체성 락, 7대 드리프트 진단 및 복구/재생성 게이트

`character-designer`(P2), `image-prompt-engineer`(P5), `take-reviewer`·`continuity-reviewer`(Production)에 걸쳐 범용 캐릭터 일관성 규율을 강화한다.

### 3.1 P2 캐스팅 & 에셋 잠금 순서 (`character-designer` 보강)

기존 `CHR` 7뷰 절차에 아래 4가지 실전 규율을 명문화한다:

1. **Canon Frame(정본 1장) 불변 원칙:** 정면·중립 표정·입 다문 상태·균일 소프트 중립광(강한 키라이트/색조 배제)·어깨 포함 여백(최소 1024px 단변)으로 1장을 승인한 뒤 **절대 재생성하지 않는다**. 모든 파생 뷰는 정본에서 생성한다.
2. **개별 파일 Turnaround 원칙 (Composite Sheet Bleed 방지):** 3패널/7뷰 합본 시트는 검토용 인덱스로만 쓰고, 영상/이미지 생성 모델 입력 시에는 **각도별 단일 파일(front, 3/4 L/R, profile L/R, back, full-body)**로 분리 공급한다(합본 시트 입력 시 패널 간 얼굴·의상 오염 방지 — `DES-49`의 패널 의상 오염 교훈과 일관).
3. **Detail Plates & `LOCKED` / `FREE` 경계 선언:**
   - 흉터·점·문신·안경·헤어라인·핵심 의상 디테일은 별도 클로즈업 Detail Plate로 등록한다.
   - `CHR`의 `## anchor` 블록에 **구체적 연령 범위(형용사 대신 숫자 범위 예: `38–42`)**, **골격·비율 구조 묘사**, **피부 질감**, 그리고 명시적 **`LOCKED` / `FREE` 선언**을 포함한다(모델이 자유롭게 변주해도 되는 축과 절대 고정할 축을 구분).
   - **원문 불변(Verbatim Paste) 규칙:** `## anchor`는 모든 하류 컷 프롬프트에 단 한 단어도 의역하지 않고 원문 그대로 복사한다(자동 린트 검증 대상).
4. **Lighting Stress Test (본 제작 전 1장 검증):** 중립광 Canon Frame이 완성되면 본격 샷 생성 전에 **실제 작품의 극단 조명·렌즈(예: 강한 측면 키라이트, 야간 네온, 85mm)** 환경에서 테스트 스틸 1장을 먼저 검증한다. 여기서 무너지면 앵커·특징점을 먼저 보강한다.

### 3.2 Golden Reference Gallery (`02_assets/characters/<CHR-ID>/gallery.json` 선택 표준)

`hechucaixuanzhi/character-anchor-skill`의 자산 분리 구조를 기존 원장(`production-ledger`)과 충돌하지 않는 경량 보조 인덱스로 녹인다.

- `canon`: 승인 정본 1건 (불변 SHA-256)
- `golden_anchors`: 각도별·조명별 검증 통과 레퍼런스 목록 (점수, 조명 태그, 승인일)
- `rejected_feedback`: 실패 사례 및 거절 사유(예: `age_regression`, `scar_missing`, `lighting_melt`) — 다음 생성 시 실수 반복 방지용 음성 근거로만 참조하며 생성 레퍼런스 슬롯에 넣지 않음.

### 3.3 7대 캐릭터 드리프트 진단 체크리스트 (`continuity-reviewer` & `take-reviewer`)

테이크/연속성 검수 시 얼굴·인물 불일치를 막연한 "얼굴이 다름"이 아니라 **7가지 원인 코드**로 분류해 정확한 수정 지시로 연결한다.

| 코드 | 드리프트 유형 | 발생 메커니즘 | 즉시 조치 (수정 대상) |
|---|---|---|---|
| `DRF-01` | **프롬프트 의역 (`prompt_rewording`)** | 컷마다 캐릭터 묘사를 다르게 써서 모델이 새 인물로 리샘플링 | `## anchor` 원문 verbatim 복원 (린트 검사) |
| `DRF-02` | **조명 급변 (`lighting_shift`)** | 키라이트 방향·경도·색온도 변화가 얼굴 윤곽·피부톤 왜곡 | 씬 조명 블록 고정; 새 조명 환경용 중간 레퍼런스 생성 |
| `DRF-03` | **극단 각도 (`angle_extreme`)** | 정면 앵커만으로 측면/후면 생성 시 턱선·귀·헤어 임의 발명 | 해당 각도의 개별 Turnaround 이미지 슬롯 추가 |
| `DRF-04` | **의상 드리프트 (`wardrobe_drift`)** | 모호한 의상 묘사("어두운 코트")로 컷마다 소재·디테일 변형 | 의상 불변 텍스트(소재·여밈·부속) + `DES-49` 충돌 패널 제외 |
| `DRF-05` | **연령 회귀 (`age_regression`)** | 나이 범위·피부 질감 미명시 시 모델 평균의 젊고 매끈한 얼굴로 회귀 | 연령 숫자 범위(`38–42`) 및 피부 질감/주름 앵커 명시 |
| `DRF-06` | **특징점 소실 (`mark_decay`)** | 풀샷·장시간 시퀀스에서 흉터·점·안경 등 미세 표지 증발 | 위치·크기 수치 명시 + 클로즈업 시 Detail Plate 슬롯 결합 |
| `DRF-07` | **다인 혼합 (`multi_actor_bleed`)** | 한 프레임 내 2인 이상 배치 시 얼굴 특징이 서로 섞임 | 단일 컷 인물 분리 또는 `DES-45` 슬롯 인덱스 명시(`@image1` vs `@image2`) + 좌/우 공간 분리 |

### 3.4 `Repair` vs `Regenerate` 결정 트리 (`take-reviewer` & `video-postproduction-skills` 경계)

결함 테이크를 만났을 때 불필요한 전면 재생성(크레딧 손실)이나 잘못된 얼굴 복원(품질 악화)을 막기 위한 표준 분기표다.

| 관찰 증상 | 판정 | 실행 경로 |
|---|---|---|
| 동일 인물 확실; 국소 블러·압축 열화·경미한 프레임 워핑만 존재 | **`REPAIR`** | 포스트/복원 단계: **원본 해상도에서 얼굴 영역만 페더 마스크로 보수적 복원 → 업스케일은 항상 마지막**(배경/얼굴 분리) |
| 시퀀스 중 소수 프레임(2~5프레임)만 깨짐 | **`LOCAL_REPAIR`** | 해당 윈도우만 국소 복원/보간 후 인접 프레임 블렌드 |
| 개별 프레임은 선명하나 재생 시 얼굴이 미세하게 떨림(플리커) | **`TEMPORAL_FIX`** | 단일 프레임 복원 금지(악화됨). Face ID 트래킹 + 프레임 간 설정 고정 + 시간축 안정화(`deflicker_clip`) |
| 다른 사람 얼굴로 변형, 골격 구조 붕괴, `DRF-07` 다인 혼합, 표지 완전 소실 | **`REGENERATE`** | 복원 금지(더 선명한 가짜 얼굴만 만듦). 7대 드리프트 원인 제거 후 잠긴 `canon`/`golden_anchors`에서 재생성 |

---

## 4. 설계 모듈 C — 근거 기반 레퍼런스 영상 역분석 계약 (`concept-benchmark` 보강)

`dichenxiang/muse-video-prompt`의 `video-reverse.md` 및 `analyze_video.py`의 핵심 방법론을 특정 도구(Muse)에서 분리하여 `video-skills`의 `concept-benchmark`(P0 BMK/BOR)에 범용 표준으로 통합한다.

### 4.1 3계층 진술 분리 규칙 (환각 차단)

레퍼런스 영상을 분석해 `BMK`/`BOR` 또는 역설계 프롬프트를 작성할 때 모든 항목을 아래 3계층으로 명시 태그한다:
- **`[OBS]` 관찰 사실 (Observed):** 실제 열람한 프레임 번호·타임스탬프(`#0042 @ 00:01.75`) 또는 실제 청취/전사한 오디오에서 직접 확인된 내용.
- **`[INF]` 추정 (Inferred):** 화면 구도·원근·그림자에서 유추했으나 메타데이터/원본 없이 확정 불가한 요소(예: 추정 렌즈 화각, 추정 광원 배치). 절대 사실처럼 단정하지 않는다.
- **`[CRE]` 창작 보완 (Creative):** 원본에 없거나 미확인이라 우리 작품 제작을 위해 새로 제안하는 연출/카메라 대안.

### 4.2 컨택트 시트 생성 및 열람 커버리지 계약

- 경량 공용 스크립트 `scripts/video_contact_sheet.py`(Python3 + `ffmpeg`/`ffprobe` + `Pillow`, 외부 유료 API 불필요)를 추가해, 주어진 영상에서 **프레임 번호 + 제시 타임스탬프(PTS)가 각인된 배치 컨택트 시트 PNG + `manifest.json`**을 새 빈 출력 디렉터리에 생성한다.
- **정직한 커버리지 보고:** 분석 문서 상단에 반드시 `분석 범위(전체 길이 / 확인 프레임 수 / 미확인 구간 / 오디오 청취 여부)`를 남긴다. 미청취 오디오·판독 불가 텍스트는 `unknown`으로 기록한다.
- **기존 도구와의 관계:** `flucto analyze prepare`나 `scripts/corpus/shorts_structure_measure.py`(DES-62)가 정량 구조 수치를 뽑고, `video_contact_sheet.py`는 시각 연출·카메라·전환의 정성 프레임 증거를 제공한다(상호 보완, 중복 없음).

---

## 5. 파일별 변경 계획 및 구현 로드맵

### 5.1 파일 변경 매트릭스

| 배치 | 대상 파일 | 유형 | 반영 내용 |
|---|---|---|---|
| **B1 (문서/카탈로그)** | `video-preproduction-skills/docs/design/63-previs-pill-character-drift-and-reverse-analysis.md` | **신규** | 이 설계 문서 (`DES-63`, 승인 후 `active` 승격 및 `STATUS.md` 갱신) |
| **B1** | `references/camera-move-catalog.yaml` | **신규** | 6대 패밀리 범용 카메라 무브먼트 카탈로그(초기 핵심 36종 → 확장 가능 스키마) |
| **B1** | `references/backend-registry.yaml` | **수정** | `voicestudio`를 `status: omitted_or_candidate`로 라이선스(AGPL-3.0)·로컬 추론 제약 사유와 함께 명시 기록 (추후 중복 검토 방지) |
| **B2 (프리비즈 코드)** | `video-preproduction-skills/scripts/previs_v2v/threejs/scene.js` + `frame_script.py` | **수정** | `standin_mode: pin | pill | mannequin | empty_set` 지원 (`buildPin`, `buildPill` + 눈높이 정면 흰 점 마커) |
| **B2** | `video-preproduction-skills/scripts/previs_v2v/planner.py` + `bundle.py` | **수정** | 모션 등급(`M1–M4`)별 `standin_mode` 자동 추천, 비디오 참조 미지원 모델 시 `sketch_sheet` 폴백 + `PV-SKETCH-DRIFT` 경고, 3대 실사화 가드 프롬프트 템플릿 연결 |
| **B3 (캐릭터/연속성)** | `video-preproduction-skills/character-designer/SKILL.md` + `assets/CHR-template.md` | **수정** | Canon 불변 원칙, 개별 Turnaround 원칙, Detail Plates, `LOCKED`/`FREE` 블록, 본 제작 전 Lighting Stress Test 단계 추가 |
| **B3** | `video-preproduction-skills/scripts/index_lint.py` (또는 `prompt_lint.py`) | **수정** | `## anchor` 원문 verbatim 일치 여부 선택 검사 경고(`L31` 등) |
| **B3** | `video-production-skills/take-reviewer/SKILL.md` + `continuity-reviewer/SKILL.md` | **수정** | `DRF-01`~`DRF-07` 7대 드리프트 분류표 및 `REPAIR`/`LOCAL_REPAIR`/`TEMPORAL_FIX`/`REGENERATE` 결정 트리 반영 |
| **B4 (역분석 도구)** | `scripts/video_contact_sheet.py` | **신규** | `ffmpeg`+`ffprobe`+`Pillow` 기반 프레임번호+PTS 컨택트 시트 + `manifest.json` 생성기 |
| **B4** | `video-preproduction-skills/concept-benchmark/SKILL.md` | **수정** | `[OBS]`/`[INF]`/`[CRE]` 3계층 분리 및 커버리지 보고 의무 연결 |
| **B5 (진입점/QA)** | `SKILL.md`, `video-preproduction-skills/docs/design/STATUS.md`, `qa/gates.toml` | **수정** | 오케스트레이터 인덱스 연결 및 단위 테스트(`tests/test_des63_*.py`) 추가 |

---

## 6. 테스트 및 검증 계획

1. **Three.js `standin_mode` 회귀 테스트 (`tests/test_previs_standin_modes.py`):**
   - `pin`, `pill`, `mannequin`, `empty_set` 4개 모드 모두 `frame_script.py` → `render.mjs` 정상 렌더 및 `spatial_spec.project` 대비 3% 오차 이내 투영 일치 확인.
   - `M1`/`M2` 컷에서 플래너가 `pin`을 추천하고 `M4`에서 `mannequin` + BoneDry 강제(`DES-50` 계약)가 깨지지 않음을 검증.
2. **카메라 카탈로그 스키마 검증 (`tests/test_camera_move_catalog.py`):**
   - `references/camera-move-catalog.yaml`의 모든 항목이 필수 필드(`id`, `family`, `default_standin_mode`, `motion_class`, `camera_spatial_preset`)를 만족하고 중복 ID가 없음을 확인.
3. **드리프트 코드 및 `Repair`/`Regenerate` 계약 테스트:**
   - `DRF-01`~`DRF-07` 코드 및 `REPAIR`/`REGENERATE` 판정이 리뷰 스키마와 일관됨을 검증.
4. **컨택트 시트 생성기 테스트 (`tests/test_video_contact_sheet.py`):**
   - FFmpeg로 생성한 2초 합성 MP4로 `scripts/video_contact_sheet.py`를 실행해 컨택트 시트 PNG, PTS 라벨, `manifest.json` 생성 및 기존 비어 있지 않은 디렉터리 덮어쓰기 차단 확인.
5. **표준 유지보수 게이트:**
   - `python3 qa/run_gates.py --quick` 및 경로/계약 변경 완료 후 `python3 qa/run_gates.py --full` 통과.

---

## 7. 위험 요소 및 완화

| 위험 | 완화 방안 |
|---|---|
| `pin`/`pill` 도입 시 기존 `DES-50` 마네킹 테스트(`scene.js` 픽셀 투영 검사)가 깨질 수 있음 | 기본 CLI 호환성에서 기존 테스트가 명시적으로 기대하는 기본값이 있다면 `standin_mode` 기본값을 플래너 레이어에서 주입하고 `scene.js`는 `mannequin` 하위 호환을 100% 유지한다. |
| `sketch_sheet`가 `plate_video` 대신 남용되어 컷 타이밍 정확도가 저하됨 | `sketch_sheet`는 모델이 비디오 참조를 미지원하거나 사용자가 명시 선택한 경우에만 발동하며, `PV-SKETCH-DRIFT`(0.2~0.8초 오차 가능) 경고를 번들에 강제 기록한다. |
| `CHR-template.md`에 `LOCKED`/`FREE`를 강제 필수로 넣으면 기존 프로젝트가 `index_lint`에서 실패 | 신규 섹션과 `gallery.json`은 모두 **선택(optional)** 필드로 도입해 기존 프로젝트와의 하위 호환성을 유지한다. |
| 외부 오픈소스 코드/문구 직접 복사로 인한 라이선스·종속성 오염 | MIT/CC-BY-4.0 원리와 아키텍처 개념만 `video-skills` 자체 스키마로 재설계하며, 외부 코드나 호스트 전용 설정(`Tein`, `Muse4AI`)은 가져오지 않는다. |
