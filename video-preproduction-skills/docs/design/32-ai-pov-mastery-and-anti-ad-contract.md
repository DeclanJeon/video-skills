# 32 — AI 1인칭 숙련 POV & 반-광고(Anti-Ad) 바이럴 계약 (`DES-32`)

- 문서 ID: `DES-32` · 상태: `draft-r1` · 작성일: 2026-12-03
- 적용 대상: `O-POV-MASTERY`, `O-ANTI-AD` 오버레이가 활성화된 `R-LIVE` · `R-HYBRID` · `R-ANIM-2D` · `R-ANIM-3D` 프로젝트
- 연동 검사기: `video-preproduction-skills/scripts/drama_rhythm_lint.py --profile pov_mastery` · `scripts/thumb_benchmark.py validate-cards`
- 근거 벤치마크: [BMK-POV-01](../../concept-benchmark/references/bmk-pov-mastery-isaac.yaml) (`usDNtljdgMI`, 795만 뷰 / 7.61일 / 댓글 9,287건 100% 전수 분석)

---

## 1. 근거 등급과 승격 절차 (`DES-28 §2` 준수)

1. 본 계약의 AI 생성·연출 규칙은 **실측 벤치마크 1건 + AI 생성 물리 제약 추론**에서 출발했다.
2. 따라서 초기 적용 등급은 **`warn`**이다. `blocking` 승격에는 자체 실험(`EXP-*`) 재현 3회 이상 또는 실제 제작 원장 결함 2회 이상이 필요하다.

---

## 2. AI-Native 2모드 분기 & 사칭 금지 (`Fake-UGC Ban`)

AI로 실존 매장·실존 일반인을 사칭해 진짜 알바/후기 영상인 척 위장하면 발각 즉시 브랜드 신뢰와 권리 게이트(`DES-01`, `DES-04 R8`)를 동시에 위반한다.

| 모드 | 조건 | 허용 소재 | 금지 |
|---|---|---|---|
| **모드 A: 세계관 고인물 POV** (`worldbuilt_pov`) | `O-POV-MASTERY` 단독 | 조선시대 주막, 중세 대장간, 우주정거장 라면가게 등 실사 불가능한 가상/판타지 작업장 | 실존 매장 간판·로고·일반인 무단 복제 |
| **모드 B: 반-광고 공정 POV** (`anti_ad_pov`) | `O-ANTI-AD` 활성 (`format ∈ {cf, brand_film}`) | 명시된 브랜드 제품/공정의 실제 작동·조립·조리를 무보정 1인칭 시점으로 시연 | 무동의 실존 직원 사칭, 초반 로고/찬양 도배 |

---

## 3. AI-POV 물리 제약 & Micro-Cycle Chaining

실사 GoPro 15분 원테이크를 AI 클립으로 그대로 흉내 내면 8초 이상에서 손가락 융합(`rlm_form_break`)과 모션 스미어가 급증한다.

1. **Micro-Cycle 체이닝 (`3.5~6.0s` / 컷):** 한 컷 안에 1개의 단일 축 물리 동작만 담고, 조작 소품은 **최대 2개**로 제한한다. 연속 숙련감은 도구 착지/스냅 매치컷 + `prev_tail`/`prev_ref` 체이닝으로 합성한다.
2. **장갑·도구 우선 규칙 (`AI-POV-H1`):** 맨손 5지 관절 노출을 최소화하고 위생장갑·작업장갑·집게·뒤집개·국자·핀셋 등 도구 끝단으로 상호작용을 설계한다(손 붕괴율 감소 + 위생·전문성 인상 동시 확보).
3. **45° 작업대 `REF-LOC` 락 (`DES-28 D2`):** 가슴/턱 높이 45° 하향 POV 카메라, 좌·중·우 3존 작업대 레이아웃, 고정 광원을 시트로 먼저 잠그고 전 컷에 결속한다.
4. **오디오·룩 고정문 (`sfx_native` + Anti-Commercial):**
   - 생성 오디오: `no speech, no voiceover, no background music, crisp close-mic diegetic foley only`
   - 금지 룩: `no studio rim light, no glossy commercial lighting, no slow-motion hero glamour shot, no smiling model`

---

## 4. `pov_mastery` 리듬 규격 (`drama_rhythm_lint.py --profile pov_mastery`)

얼굴 클로즈업이 없는 1인칭 손 중심 POV 보드를 `short_drama` 기준으로 검사하면 거짓 FAIL이 발생하므로 전용 프로필을 사용한다.

| 지표 | `pov_mastery` 기준 | 비고 |
|---|---|---|
| **평균 컷 길이 (`ASL`)** | **`3.5s ~ 6.0s`** | `<3.5s` 과도한 난도질(흐름 단절) / `>6.0s` AI 손 붕괴 위험 |
| **장컷 비율 (`>7.5s`)** | **`<= 15%`** (경고 `>10%`) | 단일 동작 한계 초과 방지 |
| **길이 변동계수 (`CV`)** | **`>= 0.25`** | 작업 사이클 간 완급 확보 |
| **샷 스케일** | **`POV_HAND / CU / ECU >= 60%`**, **`WS <= 15%`** | **인간 얼굴 CU/MCU 강제 면제** |
| **체이닝 우회 (`DR07`)** | **`<= 40%`** | `prev_tail` / `prev_ref` 우선 |

---

## 5. 각본 5대 필수 비트 (`story-writer` & `QA1`)

1. **0~3초 작업 진입 훅:** 인사·로고·배경 설명 0초. 주문/작업이 이미 밀린 한복판에서 양손 액션으로 시작.
2. **작업 사이클 3~5회 + 난이도 에스컬레이션:** 동일 공정 위에서 주문 조건·소품·밀도가 단계적으로 상승(타이쿤 리듬).
3. **Micro-Competence Easter Egg (`MCE`) ≥ 1개:** 자막으로 자랑하지 않고 화면 동작으로만 스치는 프로 디테일(예: 오염 방지 도구 파지, 1초 정리).
4. **인간적 리커버리 비트 1회:** `0.5~2.0s` 짧은 멈칫·도구 부딪힘 후 즉시 복구해 "기계/AI가 아닌 사람" 호감 확보.
5. **내부자 진실 자막 + 열린 결말:** 화려한 팝업 모션 없는 `insider-dry` 프로필로 솔직한 고충 1줄 + 진심 추천 1줄을 깔고, 마지막은 작업 지속·질문 여백으로 마무리.

---

## 6. 후반 패키징 계약 (썸네일·자막·음향)

- **썸네일 (`DES-29`):** `thumbnail-cards/thumb.raw_pov_meme.yaml` (1인칭 모션블러 + B급 밈/현장 대비 + 구어체 1줄, 5대 QA 게이트 준수).
- **자막 (`caption-direction`):** `longform-ko-insider-dry` / `shorts-ko-insider-dry` (무박스 `none`, 흰 글씨 `#FFFFFF` + 검정 외곽선, `fade_in_ms: 0`, 강조 `0`).
- **음향 (`sound-editor-mixer`):** `diegetic_asmr_only` (BGM 0%, 물리 폴리음 `-14 LUFS`, `0.3~0.5s` 룸톤 여백 보존).
