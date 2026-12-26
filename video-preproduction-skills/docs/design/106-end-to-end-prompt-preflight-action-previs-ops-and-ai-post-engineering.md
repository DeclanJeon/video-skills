# DES-106 — 결정론적 프롬프트 프리플라이트 · 6대 장르 AI 액션 · 프리비즈/프로덕션 오퍼레이션 · AI 포스트프로덕션 심화 엔지니어링 & 피드백 루프 설계

- **문서 ID:** `DES-106` · **버전:** `r1` · **작성일:** 2026-12-27
- 상태: `active`
- **상위/연계 계약:** [DES-26](26-anim-2d-contract.md) · [DES-27](27-anim-3d-contract.md) · [DES-35](35-previs-v2v-camera-lock-contract.md) · [DES-47](47-provider-doc-sync-and-model-prompt-compiler.md) · [DES-48](48-continuity-seam-and-jump-cut-mitigation.md) · [DES-51](51-music-video-beat-sync-contract.md) · [DES-63](63-previs-pill-character-drift-and-reverse-analysis.md) · [DES-74](74-flash-safety-and-early-risk-register.md) · [DES-76](76-native-audio-default-voice-extraction-and-non-silent-video-contract.md) · [DES-90](90-action-frame-pack-and-microcut-choreography.md) · [DES-95](95-craft-rules-ledger-and-promotion-contract.md) · [DES-103](103-three-checkpoint-autonomy-and-end-to-end-wiring.md) · [DES-105](105-cinematic-stacking-counterpoint-optical-grammar-and-murch-triage.md)
- **근거 자료:** `/home/declan/Downloads/프리프로덕션 단계 안내.pdf` (확장 51p 중 신규 추가된 pp. 23–51 전 영역: AI 포스트프로덕션 8단계+고급 5영역, 6대 장르 AI 액션 연출·타격감 후반 공학, 3D 프리비즈 6단계·멀티패스·프로덕션 오퍼레이션·특수 포맷, 결정론적 프롬프트 엔지니어링·방언 번역·페어 프롬프팅·프리플라이트 린터)
- **적용 패키지:** `video-preproduction-skills`, `video-production-skills`, `video-postproduction-skills`, 루트 `scripts/` & `references/`

---

## 1. 51페이지 전수 대조 감사 (누락 0% 보장)

기존 `DES-105`(pp. 1–22 100% 반영) 및 기존 후반·생성 모듈(`finish_ops.py`, `edit_ops.py`, `tail_extract.py`, `action_frame_pack.py`)을 제외한 **신규 확장본 pp. 23–51의 모든 항목을 단 하나도 빠짐없이 7개 설계 축(Axis A–G)** 으로 매핑한다.

| PDF 범위 | 핵심 내용 | 기존 `video-skills` 상태 | `DES-106` 반영 축 |
|---|---|---|---|
| **pp. 43–51** | 이미지 vs I2V 역할 분리, 8-블록 아키텍처, 4대 번역 규칙, 5대 함정(토큰 비대·동작 과부하·동시 폭주·AI 한계→후반·화질 스팸), 다중 인물 속성 번짐(공간 앵커링·대명사 금지·레퍼런스 텍스트 다이어트), 네이티브 오디오 4계층+5초 10–15단어 상한, 타임스탬프 `[Style & Scene Lock]`+`Hard cut to`, 정밀 물리/재질/시선각/패럴랙스 어휘 사전, 외과적 실패 디버깅 표, 통합 프롬프트 원장 JSON, 4계열 모델 방언 번역, 페어 프롬프팅(역방향 4축 반전·액션컷 0.5초 오버랩·매치컷·오클루전 와이프), I2V 토큰 예산(20/45/20/15%) & 7대 프리플라이트 린터 | 영문 강제·비OST·95% 재현율 QA는 존재하나 **I2V 텍스트 다이어트, 대명사 충돌 차단, 화질 스팸 제거, 4계열 방언 번역, 페어 프롬프팅(4축 반전·오클루전 와이프), 7대 프리플라이트 린터, 통합 프롬프트 원장** 부재 | **축 A · 축 B · 축 C** (`PF01`–`PF08`) |
| **pp. 31–35** | 6대 장르 액션 문법(마블·무협·존 윅·본 시리즈·사쿠가 애니·카체이스), 「원 비트 원 샷」 4컷 분할, 접촉 회피(OTS·프레임 밖 타격), 운동 에너지 스타트 프레임, 물리·입자 키워드, 전투 3막+공간 지리학, V2V+VFX 인터랙티브 라이트 분리, 다대일 순차 프레이밍·거대 괴수 부분 스케일, 3단계 데미지 누적(Clean→Dusty→Damaged) & 콤보·리셋 호흡 | `action_frame_pack.py`(8/16/32f)만 존재; **6대 장르 액션 DB, 접촉 회피·1vN·괴수 부분 스케일·3단계 데미지 누적·콤보 리셋·인터랙티브 라이트 분리 검증** 부재 | **축 D** (`AC01`–`AC05`) |
| **pp. 35–40** | 4단계 프리비즈(2D/2.5D/3D/Tech-vis) & 3D 6단계 멀티패스(Clay/Depth/Canny/OpenPose/Seg) → 경로 A(FLF2V)/경로 B(V2V) → 포스트비즈 교체, 턴어라운드/표정 매트릭스/4방향 로케이션/상태 원장, **클립 연장 상한(1–2회/10초)**, 무성 3초 훅 & Look-See-React, **컷 유형별 5종 모델 라우팅**, 마이크로 배치(5–10컷)+3연속 결함 서킷 브레이커+시드/파라미터 핀, **6축 테이크 검수 채점표(`PASS/CONDITIONAL/PICK-UP/REJECT`)**, **연쇄 체이닝 3회+ 앵커 재주입(Anchor Re-injection)**, 특수 포맷(2D 수묵 종이 텍스처 후반 Multiply+12/8fps 포스터라이즈, 커머셜/푸드 평면 로고 락, **BPM-Locked MV 컷 수학**) | `tail_extract.py`와 `credit.py` 일부만 존재; **3회+ 체이닝 앵커 재주입, 연장 상한, 5종 모델 라우팅, 6축 테이크 채점표, 시드 핀 원장, BPM-Locked MV 컷 계산기, 특수 포맷 3종 규칙** 부재 | **축 E** (`AR01`–`AR04`) |
| **pp. 23–31, 40–42** | AI 후반 8단계+고급 5영역: CFR/ProRes 정합, AI 스윗스팟 트림·110–135% 플로티 모션 교정, 오프라인 1/4 프록시↔4K 온라인 릴링크, 클린업/디플리커/얼굴 복원 60–80% 텍스처 혼합/그레인 전 업스케일 순서, 대기 레이어·라이트 랩·할레이션·색수차·비네팅·2.5D 패럴랙스·스마트 벡터·노멀맵 리라이팅·Z-Defocus, 8-bit→32-bit DWG·디밴딩·하이라이트 롤오프·7노드 트리, 보컬 5단 체인·월다이징 리버브·**3–5ms 마이크로 페이드**·숨소리/룸톤 봉합·사이드체인 덕킹·**모노 위상 호환성**·뮤직 스팅어, **타격감 후반 공학**(프레임 드랍·히트스톱 2–3f·임팩트 프레임 1–2f·방향성 셰이크 15–30px+2f 방사형 블러·4단계 3대역 타격음), 플랫폼 세이프존·어절 줄바꿈, **스트림 카피(`-c copy`) 금지**·Capped CRF·`+faststart`·`bt709`·2-Pass Linear Loudnorm·**0.3초 심리스 루프 크로스페이드**, **4종 멀티포맷 납품 매트릭스**(Archive ProRes Textless / YT 4K / Shorts 9:16 / 5-Stem+M&E 로컬라이징), 립싱크(픽처락 후·색보정 전+페더링/샤프닝 경계 숨김), Render-in-Place & 24f 핸들 아카이빙, 컴플라이언스(AI 고지·상업 플랜·음원·영상 폰트), **프레시 아이즈 감각 분리 3-Pass QC(무음/블라인드/모바일 모노)**, **포스트모텀→프리프로덕션 피드백 루프** | 기본 `conform`, `retime`, `deflicker`, `dialogue_chain`, `loudnorm`, `encode_delivery`는 존재; **액션 타격감 후반 4종 ops, 2D 포스터라이즈·종이 텍스처 Multiply, 디밴딩·할레이션·그레인·색수차·비네팅, 3–5ms 마이크로 페이드·0.3s 심리스 루프·모노 위상 검사, 오프라인 프록시 릴링크, 4종 납품+5-Stem/M&E+순서/컴플라이언스 검증기, 감각 분리 3-Pass QC, 포스트모텀 피드백 루프** 부재 | **축 F · 축 G** (`DV01`–`DV04`, `SQ01`–`SQ04`, `PM01`–`PM02`) |

---

## 2. 축 A & 축 B — 결정론적 프롬프트 분리 · 4계열 모델 방언 · 8대 프리플라이트 린터 (`PF01`–`PF08`)

### 2.1 이미지 vs I2V 역할 분리 & 8-블록·토큰 예산 규격
- **T2I / Start Frame 이미지 프롬프트 (`image_prompt_compiler.py`, 목표 80–120단어):** 8-블록 중 **정적 상태 전부**(Block 1 샷/앵글, Block 2 피사체/외형/의상 100%, Block 4 공간/전경/후경, Block 6 조명/색온도, Block 7 매체/필름 질감, 예비 동작 시작 포즈)를 잠근다.
- **I2V 비디오 모션 프롬프트 (`prompt_assemble.py` + `prompt_dialects.py`, 목표 40–75단어):**
  - 토큰 예산 배분: **카메라 무빙 & 광학 20%(10–15단어, 반드시 최전방 1–15토큰 배치)** · **주체 단일 비트 동작 & 미세 연기 45%(25–35단어, `Initially... Then... Finally...`)** · **환경 물리 & 대기 미세 움직임 20%(10–15단어)** · **오디오/다이제틱 마감 15%(8–12단어, 비OST 기본)**.
  - **레퍼런스 텍스트 다이어트:** Start Frame/캐릭터 시트가 첨부된 `i2v`/`flf2v` 컷에서는 외형·의상·고정 배경을 반복 묘사하지 않고 **`[1–2단어 식별자 + State Delta(변화값)]`** 만 남긴다.
- **4계열 모델 방언 컴파일러 (`prompt_dialects.py` 확장):**
  1. `dit_prose` (Veo / Sora): 완전한 영문 인과 산문 + 시간 접속사 + 네이티브 4계층 오디오 + 다중 컷 `[Style & Scene Lock]` + `Hard cut to` (쉼표 태그 뭉치 금지).
  2. `i2v_motion_compact` (Kling / Runway / Seedance I2V): 40–75단어 압축 모션 델타 전용 (중복 외형·배경 자동 스트립).
  3. `flf2v_trajectory` (First-Last Frame 보간): 시작/끝 프레임 사이의 중간 궤적·속도 곡선만 기술 (신규 사물·급격한 조명 변화 금지).
  4. `v2v_surface_80` (ControlNet / 3D Pre-vis V2V): 토큰 80%를 표면 재질·조명·화풍에 배분, 가이드 영상과 충돌하는 카메라 무빙 지시 금지.

### 2.2 생성 전 8대 프리플라이트 린터 (`video-preproduction-skills/scripts/prompt_preflight_linter.py`, `PF01`–`PF08`)
| 코드 | 심각도 | 검사 내용 및 자동 치환/수정 동작 |
|---|---|---|
| `PF01` | warning | **부정어 역효과 검사:** `positive_rewrite` 대상 모델의 시각 묘사에 `no`/`without`/`don't`/`never`/`not` 사용 시 긍정 상태 묘사로 자동 치환 권고 (단, 오디오 `no OST, no BGM` 가드 및 네거티브 전용 블록은 예외) |
| `PF02` | warning | **추상 감정 단독 사용:** `sad`/`angry`/`scared`/`epic`/`cool`/`beautiful` 등이 물리적 근육·시선·조명 묘사 없이 단독 사용됨 → 물리 어휘 사전 매핑 제안 |
| `PF03` | warning | **동작 과부하 (Action Overload):** `<= 5s` 클립 프롬프트에 독립 행동 동사/사건이 `>= 3`개 연속 요구됨 → 1–2비트 컷 분할 권고 |
| `PF04` | error | **다중 인물 대명사 충돌 (Attribute Bleeding):** `>= 2`명 등장 컷에 모호한 대명사(`he`/`she`/`they`/`his`/`her`) 사용 또는 좌/우 공간 앵커링(`On the left/right...`) 누락 |
| `PF05` | warning | **I2V 정적 묘사 중복 & 프롬프트 비대(Bloat):** `i2v`/`flf2v` 모션 프롬프트가 90단어를 초과하거나 이미 Start Frame에 고정된 외형/배경 묘사를 장황하게 반복함 |
| `PF06` | warning | **카메라 + 피사체 동시 복잡 폭주:** 격렬한 전신 액션(공중회전·난투)과 다축 카메라 이동(`orbit` + `dolly zoom` / `crane` + `whip pan`)을 동시에 요구함 |
| `PF07` | error | **구시대 화질 스팸 태그:** `8k`, `4k`, `masterpiece`, `best quality`, `ultra detailed`, `hyperrealistic`, `trending on artstation` 검출 시 제거 및 광학·필름 물리 어휘로 치환 |
| `PF08` | warning | **카메라 후순위 매몰 · 정지 슬라이드쇼 · 대사 과밀:** 카메라 지시가 25단어 이후에 매몰되었거나, 정적 컷에 미세 대기/호흡 물리(`Ambient Motion`)가 없거나, 5초 클립 인용 대사가 15단어(한국어 25음절)를 초과함 |

---

## 3. 축 C — 정밀 물리·재질 어휘 사전 · 페어 프롬프팅 컴파일러 · 통합 프롬프트 원장

### 3.1 정밀 광학·물리·재질 어휘 사전 (`video-preproduction-skills/cinematographer/references/cinematic-physics-vocab.yaml`)
- **카메라 물리 8종** (`locked_off_static`, `organic_handheld`, `aggressive_shaky`, `creeping_dolly_in`, `slow_dolly_out`, `smooth_rack_focus`, `fast_whip_pan`, `vertigo_dolly_zoom`)
- **미세 연기 6종** (`suppressed_anger`, `deception_anxiety`, `despair_dead_eyes`, `holding_tears`, `smirk_arrogance`, `awakening_resolve`)
- **조명·광학·아나모픽 6종** (`rembrandt`, `harsh_split`, `blinding_backlight`, `volumetric_god_rays`, `anamorphic_35mm_halation`, `shutter_90_vs_180`)
- **질량·관성·직물 물리** (`heavy_momentum`, `weightless_flutter`, `sheer_silk_rippling`, `waterlogged_heavy_wool`)
- **재질별 광학 반응(Shader)** (`skin_subsurface_scattering`, `wet_asphalt_specular`, `brushed_steel_anisotropic`, `oxidized_iron`, `condensation_glass_firelight`)
- **3D 스크린 좌표 · 시선각(렌즈 가장자리 기준) · 3계층 깊이 패럴랙스** 템플릿

### 3.2 페어 프롬프팅 컴파일러 (`video-preproduction-skills/scripts/pair_prompt_compiler.py`)
1. **`reverse-shot` (역방향 컷 4축 자동 거울 반전):** Shot A의 `(screen_position, eyeline_angle, key_light_direction, foreground_shoulder)`을 입력하면 Shot B용 4축 반전 문장을 결정론적으로 생성 (`left third ↔ right third`, `looking off-camera right ↔ left`, `front-left key ↔ back-right rim`, `right FG shoulder ↔ left FG shoulder`) + **씬 공통 앵커 블록(Scene Lock Block, 마지막 20%)** 자동 좌우 반전!
2. **`cut-on-action` (0.5초 동작 오버랩 페어):** Shot A(진입→중간 정점) + Shot B(`Mid-motion...` 중간부터 시작해 타격/착지 마감) 쌍 생성.
3. **`match-cut` (형태 매치 컷):** Shot A 끝 중앙 기하 형태 ↔ Shot B 시작 동일 좌표·크기 형태 페어 생성.
4. **`occlusion-wipe` (오클루전 와이프 — 원테이크 착시):** Shot A 끝 어두운 전경 기둥/물체 풀-렌즈 와이프 + Shot B 시작 좌/우 이탈 리빌 쌍 생성.
5. **`prompt-ledger` (`06_prompt/prompt-ledger-v1.json`):** `shot_id`, `duration_sec`, `generation_path`, `scene_lock_ref`, `character_refs`, `state_delta`, `image_prompt`, `video_prompt`, `audio_prompt`, `post_notes`를 컷 단위 단일 SSOT JSON으로 통합 출력한다.

---

## 4. 축 D — 6대 장르 AI 액션 안무 엔진 & 상태 전이 (`AC01`–`AC05`)

### 4.1 6대 장르 액션 문법 DB (`video-preproduction-skills/cinematographer/references/action-genre-grammar.yaml`)
- `marvel_superhero` · `wuxia_martial` · `john_wick_gunfu` · `bourne_realism` · `anime_sakuga` · `car_chase` 6종의 카메라 화각, 셔터 앵글, 물리 입자 영문 키워드, 편집 리듬, AI 회피 규칙, 후반 타격감 파라미터(프레임 드랍·히트스톱·임팩트 프레임 유형·방향성 셰이크·4단계 타격음 프리셋)를 정본화한다.

### 4.2 AI 액션 안무 검증기 (`video-preproduction-skills/scripts/action_choreography.py`, `AC01`–`AC05`)
| 코드 | 심각도 | 검사 및 자동 처방 |
|---|---|---|
| `AC01` | warning | **원 비트 원 샷 & 운동 에너지 스타트 프레임:** 단일 액션 컷에 2개 이상 공방 합이 몰렸거나 Start Frame이 정지 직립 포즈(`standing still`)로 시작 → 4컷 분할(`Anticipation`→`Solo Strike`→`Impact Insert`→`Reaction/Knockback`) 및 예비 동작 포즈 강제 권고 |
| `AC02` | warning | **접촉 회피 & 다대일(1 vs N) 붕괴 방지:** 직접 신체 접촉/멱살/난투 또는 `>= 3`명 동시 뒤엉킴 감지 → OTS 분리·프레임 밖 타격(Off-Screen Strike)·전경 실루엣 1vN 순차 프레이밍 권고 |
| `AC03` | warning | **거대 괴수/보스전 부분 스케일 대비:** 초반 설정 샷(EWS) 이후에도 거대 보스 전신+인간 풀샷이 반복됨 → 발톱·눈동자·이빨 부분 프레임 + 전경 인간 대비 구도 권고 |
| `AC04` | warning | **3단계 데미지 누적(Wear & Tear) · 콤보/리셋 호흡 · VFX 분리:** 20초 이상 전투에 `Clean → Dusty/Sweaty → Damaged/Torn` 상태 변형이 없거나, 5컷 이상 연속 고속 타격에 `1.5s` 리셋 호흡 컷이 없거나, 빔/검기/총구 화염 자체를 AI 생성에 맡김(AI는 `Interactive Light` 얼굴/의상 반사광만 생성, VFX 본체는 후반 합성으로 분리) |
| `AC05` | info | **전투 3막 서사 & 공간 지리학 선행 제시:** 액션 시퀀스에 초반 전장 변수(절벽·화기·출구) Establishing 컷 또는 Setup→Reversal→Climax 구조 누락 시 안내 |

---

## 5. 축 E — 프리비즈 멀티패스 · 프로덕션 오퍼레이션 · 특수 포맷 엔진 (`AR01`–`AR04`)

### 5.1 컷 유형별 5종 모델 라우팅 & 특수 포맷 정책 (`references/cut-type-routing.yaml` + `video-production-skills/production/ops_engineering.py`)
1. `emotional_cu`: 고화질 I2V + 저모션 + 시선 고정 + 후반 립싱크 옵션
2. `landscape_establishing`: 고해상도 스틸 + 2.5D/카메라 프로젝션 또는 초저모션 I2V (대기만 미세 이동)
3. `complex_action`: 4단계 프리비즈(`2D Animatic` / `2.5D` / `3D Blocking` / `Tech-vis`) + 5종 멀티패스(`Clay` / `Depth` / `Canny` / `OpenPose` / `Segmentation`) → 경로 A(`FLF2V`) 또는 경로 B(`V2V`) → 포스트비즈 1:1 교체
4. `product_food_macro`: 스튜디오 물리 I2V(액체·김·120fps 고속감) + **포스트 평면 트래킹 로고/라벨 잠금** (AI 패키지 텍스트 생성 금지)
5. `stylized_2d_ink`: `FLF2V` + **생성 시 움직이는 한지/수채화 텍스처 배제** → 포스트 최상단 고정 종이 텍스처 Multiply(`15–25%`) + 리미티드 애니 `12fps`(On Twos)/`8fps`(On Threes) 포스터라이즈 타임

### 5.2 프로덕션 연속성·배치·검수·MV 엔진
- **연쇄 체이닝 앵커 재주입(`AR01`) & 클립 연장 상한(`AR02`)** (`video-production-skills/production/tail_extract.py` 확장):
  - `prev_tail` 체이닝 깊이 `chain_depth >= 3` 도달 시 `require_anchor_reinjection: true`를 강제 활성화해 원본 고화질 마스터 캐릭터 시트·배경 플레이트를 멀티-레퍼런스로 재주입(또는 이미지 모델 얼굴 복원 후 스타트 프레임 투입)하도록 안내·기록한다.
  - 동일 클립 연속 `video_extend` 횟수를 `max_extends = 2`(약 10초 상한)로 강제 제한한다(`AR02`).
- **6축 테이크 검수 채점표 & 4등급 판정** (`ops_engineering.py`):
  - 6축(`identity`, `action_acting`, `camera_framing`, `physics_anatomy`, `temporal_stability`, `usable_range_with_handles`) 점수 입력 → 결정론적 판정 **`PASS` | `CONDITIONAL`(후반 `<=30분` 복구) | `PICK-UP`(스타트 프레임 유지·프롬프트/모션 조정) | `REJECT`(원인 태그 `drift`/`anatomy`/`camera_fail` 기록 후 폐기)** 산출.
- **마이크로 배치(5–10컷) · 시드/파라미터 핀 원장 · 3연속 결함 서킷 브레이커(`AR03`–`AR04`)**:
  - 컷 목록을 5–10컷 마이크로 배치로 분할하고, 승인 테이크의 `model_version`, `seed`, `motion_scale`, `cfg`, `ref_weight`를 `production-seed-pins-v1.json`에 고정한다. 동일 컷 3회 연속 치명 결함 시 4차 블라인드 재시도를 차단하고 스타트 프레임 수정/구도 우회로 강제 에스컬레이션한다.
- **BPM-Locked MV 컷 수학 계산기** (`video-preproduction-skills/scripts/bpm_timeline_planner.py`):
  - 입력: `bpm`, `time_signature`(기본 `4/4`), 섹션 배열(`Intro`/`Verse`/`Pre-Chorus`/`Chorus`/`Bridge`/`Outro` 마디 수) → 출력: 1박자(`60/bpm`), 1마디(`240/bpm`), 섹션별 컷 길이(Verse 2마디 / Pre-Chorus 1마디→반마디 가속 / Chorus 드롭 정박 컷) 및 타임라인 마커 JSON.
- **외과적 실패 디버깅 매트릭스 확장** (`references/retry-patch-rules.yaml`): PDF p.48의 5개 결함 처방 추가(`frozen_slideshow`, `camera_ignored`, `plastic_oversaturated`, `background_liquid_morph`, `negative_word_backfire`).

---

## 6. 축 F — AI 포스트프로덕션 심화 엔지니어링 Ops (`video-postproduction-skills/postproduction/cinematic_fx_ops.py`)

기존 `finish_ops.py`/`edit_ops.py`에 없는 실전 후반 FFmpeg 실행 연산 9종과 고급 VFX/DI 핸드오프 규격을 구현하고 `cli_finish.py`에 노출한다.

1. **`apply_hit_stop`**: 지정 타임스탬프에서 정확히 `2–3`프레임(`0.08–0.12s`) 프리즈 + 선택적 스윙 구간 `frame_drop`(2–3f 제거) + 타격 후 `70–80%` 반동 감속.
2. **`apply_impact_frame`**: 타격 찰나 `1–2`프레임 흑백 고대비/색반전(애니·무협) 또는 앰버/화이트 광학 플래시(`30–50%`, 실사·마블) 삽입 (`DES-74` 광과민 경고 연동).
3. **`apply_directional_shake`**: 사전 `105–110%` 스케일 업 후 타격 방향 벡터(예: 좌→우)로 `15–30px` 밀림 → `4–6`프레임 감쇠 복귀 + 선택적 `2f` 방사형/줌 블러.
4. **`apply_posterize_time`**: 2D/수묵/셀 클립을 `24fps` 컨테이너 안에서 `12fps`(On Twos) 또는 `8fps`(On Threes)로 계단화 리듬 변환.
5. **`apply_paper_texture_overlay`**: 고정 한지/수채화지 텍스처를 최상단 `multiply` 블렌딩(`opacity 0.15–0.25`)으로 합성해 종이 끓어오름(Boiling) 0% 달성.
6. **`apply_atmosphere_and_optics`**: **8-bit AI 디밴딩(`gradfun`) + 90–100 IRE 하이라이트 S-커브 롤오프** + 통합 필름 그레인(`10–20%`) + 미세 글로우/할레이션 + 가장자리 미세 색수차(`0.5–1px`) + 비네팅 (반드시 업스케일 이후, 최종 룩 마감에 배치).
7. **`build_layered_impact_sfx`**: 4단계 타격음 합성/믹싱(`0.15–0.25s Whoosh` → `0.03–0.08s Pre-impact Dip` → `Sub 40–100Hz + Mid 200Hz–2kHz + High 4kHz+` 3대역 레이어 → `0.5–1.0s Debris Tail`).
8. **`apply_micro_fades_and_seamless_loop`**: 모든 클립 오디오 경계 `3–5ms` 제로 크로싱 마이크로 페이드 적용 + 쇼츠/릴스용 **마지막 `0.3s` 오디오 잔향을 `0.0s` 시작으로 크로스페이드**하는 심리스 루프 생성 + FFmpeg `aphasemeter` 기반 **모노 위상 상쇄 호환성 검증**.
9. **`build_proxy_and_relink_manifest` & `retime_floaty_ai`**: 1/4 해상도(`960×540` 또는 `1280×720`) 오프라인 프록시 생성 + 온라인 4K 재연결 매니페스트(`proxy-relink-v1.json`) + 비대사 AI 클립 플로티 모션 교정(`110–135%` 배속 프리셋).
10. **고급 DI/합성/립싱크 표준 순서 계약서 (`video-postproduction-skills/finishing-operator/references/ai-post-mastering-playbook.md`):** 7단계 컬러 노드 트리(32-bit Float DWG/ACEScct), 얼굴 복원 60–80% 불투명도+그레인 재혼합, 립싱크(픽처 락 직후·색보정 전 + 페더링/샤프닝 경계 숨김), 스마트 벡터 패치, 노멀맵 후반 리라이팅, Z-Depth 디포커스/안개, 카메라 프로젝션, Render-in-Place Bake & 24f 핸들 미디어 콘솔리데이트, 무성 3초 훅·Look-See-React 실무 명세.

---

## 7. 축 G — 4종 멀티포맷 납품 매트릭스 · 감각 분리 3-Pass QC · 포스트모텀 피드백 루프 (`DV01`–`DV04`, `SQ01`–`SQ04`, `PM01`–`PM02`)

### 7.1 4종 멀티포맷 납품 매트릭스 & 공정 순서/컴플라이언스 검증 (`video-postproduction-skills/postproduction/delivery_matrix.py`, `DV01`–`DV04`)
- **4종 표준 출고 매니페스트 (`09_delivery/delivery-matrix-v1.json`):**
  1. `archive_master`: 16:9 4K ProRes 422 HQ + **Textless 클린 피드** + 24-bit 48kHz WAV (Full + M&E)
  2. `youtube_longform`: 16:9 4K/1080p H.264/H.265 Capped CRF + `+faststart` + `bt709` + `yuv420p` + 소프트 서브(SRT/VTT) + AAC 320kbps (`-14 LUFS`, `-1.0 dBTP`)
  3. `shorts_reels`: 9:16 1080×1920 H.264 + 세이프 존 번인 자막 + AAC 320kbps (`-14 LUFS`, 선택 심리스 루프)
  4. `localization_pack`: Textless 클린 피드 + **5분리 스템(`DX/VO`, `AMB`, `FOLEY`, `SFX`, `BGM`)** + **M&E WAV** + 타임코드 대본/SRT
- **린트/게이트 코드 (`DV01`–`DV04`):**
  - `DV01` (`error`): 이종 AI 클립 병합에 `ffmpeg -c copy` 스트림 카피가 사용됨 (키프레임/싱크 붕괴 금지 — Full Render 필수)
  - `DV02` (`error`): 공정 순서 위반 (`upscale`이 `grade`/`grain` 뒤에 실행되거나, `lipsync`가 `grade`/`grain` 뒤에 실행됨)
  - `DV03` (`warning`): 다국어/아카이브 요청 시 `textless` 클린 피드 또는 5분리 스템 + `M&E` 트랙 누락
  - `DV04` (`warning`): 컴플라이언스 체크리스트 누락 (`ai_disclosure_checked`, `commercial_model_plan`, `audio_clearance`, `video_broadcast_font_license`)

### 7.2 프레시 아이즈 감각 분리 3-Pass QC (`video-postproduction-skills/scripts/sensory_split_qc.py`, `SQ01`–`SQ04`)
1. **Pass 1 — Mute Pass (무음 시각 검수, `SQ01`):** FFmpeg `blackdetect` / `freezedetect` / 1프레임 플래시 급변 자동 스캔 + 무음 정주행 서명 기록.
2. **Pass 2 — Audio-Only Blind Pass (블라인드 청취 검수, `SQ02`):** 컷 경계 팝/클릭·무음 구간(`silencedetect`)·모노 위상 호환성(`aphasemeter`)·`-14 LUFS`/`-1.0 dBTP`·엔딩 잔향 페이드아웃 검증.
3. **Pass 3 — Cross-Device Mobile Mono Pass (`SQ03`):** 스마트폰 모노 스피커·저휘도 암부 뭉개짐 확인 서명 기록.
4. `SQ04` (`error`): 최종 납품(`CP-POST`) 전 3-Pass 중 자동 검사 실패 또는 서명 미완료 항목 존재.

### 7.3 포스트모텀 → 프리프로덕션 자동 피드백 루프 (`scripts/postmortem_feedback.py`, `PM01`–`PM02`)
- 프로젝트 완료 시 후반 병목 결함(예: `hand_inpainting_hours`, `color_shot_match_hours`, `shorts_ui_caption_overlap`)을 `09_delivery/postmortem-v1.json`에 기록하고, 재발 기준(예: 소요 시간 `>= 1.5h` 또는 2회 이상 발생)을 넘긴 항목을 **다음 프로젝트용 프리프로덕션 제약 규칙 후보(`next_project_constraints`)로 자동 변환**해 `references/craft-rules-ledger.yaml`(`DES-95`)에 승격 기록한다.
- `PM01` (`info`): 납품 완료 프로젝트에 포스트모텀 기록이 아직 없음.
- `PM02` (`info`): 반복 병목 결함이 감지되어 다음 프로젝트 프리프로덕션 제약 조건 승격이 권고됨.

---

## 8. `video-skills` 수정·변경 대상 총괄 (신규 9개 · 기존 수정 11개)

### 8.1 신규 파일 (9개)
1. `video-preproduction-skills/cinematographer/references/cinematic-physics-vocab.yaml` (물리·재질·시선각·패럴랙스·카메라/미세연기/광학 정밀 어휘 사전)
2. `video-preproduction-skills/cinematographer/references/action-genre-grammar.yaml` (6대 장르 AI 액션 문법 & 후반 타격감 프리셋)
3. `video-preproduction-skills/scripts/prompt_preflight_linter.py` (8대 프리플라이트 린터 `PF01`–`PF08` + 4계열 모델 방언 컴파일러 + 통합 프롬프트 원장)
4. `video-preproduction-skills/scripts/pair_prompt_compiler.py` (역방향 컷 4축 반전 · 액션컷 0.5s 오버랩 · 매치컷 · 오클루전 와이프)
5. `video-preproduction-skills/scripts/action_choreography.py` (6대 장르 액션 안무·접촉 회피·1vN/보스·3단계 데미지·콤보 리셋 검증기 `AC01`–`AC05`)
6. `video-preproduction-skills/scripts/bpm_timeline_planner.py` (BPM-Locked MV 컷 길이 수학 & 섹션 마커 생성기)
7. `references/cut-type-routing.yaml` & `video-production-skills/production/ops_engineering.py` (5종 모델 라우팅 · 6축 테이크 채점표 · 마이크로 배치 · 시드 핀 원장 · 3-Strike 서킷 브레이커)
8. `video-postproduction-skills/postproduction/cinematic_fx_ops.py` & `video-postproduction-skills/postproduction/delivery_matrix.py` & `video-postproduction-skills/scripts/sensory_split_qc.py` (후반 타격감/2D/디밴딩/마이크로페이드/심리스루프/프록시 ops + 4종 납품·5-Stem/M&E/순서/컴플라이언스 `DV01`–`DV04` + 감각 분리 3-Pass QC `SQ01`–`SQ04`)
9. `video-postproduction-skills/finishing-operator/references/ai-post-mastering-playbook.md` & `scripts/postmortem_feedback.py` (고급 DI/VFX/립싱크/무성 훅 정본 플레이북 + 포스트모텀 피드백 루프 `PM01`–`PM02`)

### 8.2 기존 파일 수정 (11개 — 100% 하위 호환)
- `video-preproduction-skills/scripts/cp2/prompt_dialects.py`: 4계열 방언(`dit_prose` / `i2v_motion_compact` / `flf2v_trajectory` / `v2v_surface_80`) + I2V 텍스트 다이어트 연동
- `video-preproduction-skills/scripts/cp2/prompt_assemble.py`: `prompt_preflight_linter` 사전 점검 메타 & `prompt-ledger-v1.json` 출력 훅 연동
- `video-preproduction-skills/scripts/prompt_fidelity_qa.py`: `PF04`(대명사 충돌)·`PF07`(화질 스팸)을 재현율 QA 감점 항목으로 연동
- `video-production-skills/production/tail_extract.py`: 연쇄 체이닝 깊이 `>= 3` **앵커 재주입(`AR01`)** + 단일 클립 연장 상한 `<= 2`(`AR02`) 강제
- `references/retry-patch-rules.yaml`: PDF p.48 외과적 실패 디버깅 5종(`frozen_slideshow`, `camera_ignored`, `plastic_oversaturated`, `background_liquid_morph`, `negative_word_backfire`) 추가
- `video-postproduction-skills/postproduction/cli_finish.py`: 신규 9종 `cinematic_fx_ops`를 `FinishSpec` 연산으로 등록
- `scripts/checkpoint_report.py`: `CP-PRE`(프리플라이트/액션), `CP-PRO`(앵커 재주입/시드 핀/6축 테이크), `CP-POST`(4종 납품/감각 분리 3-Pass QC/포스트모텀) 요약 연동
- `scripts/stage_bridge.py`: `P6`(프리플라이트+페어+원장), `GEN`(모델 라우팅+6축 테이크+앵커 재주입), `P7`/`QAF`(4종 납품+감각 분리 3-Pass QC+포스트모텀) 명령 직결
- `references/lint-code-registry.csv` (27개 코드 등록: `PF01`–`PF08`, `AC01`–`AC05`, `AR01`–`AR04`, `DV01`–`DV04`, `SQ01`–`SQ04`, `PM01`–`PM02`)
- `SKILL.md` & `video-postproduction-skills/SKILL.md`: `DES-106` 핵심 규격 요약 반영

---

## 9. 구현 작업지시서 (W1–W6)

- **W1 (DB & 린트 레지스트리):** `cinematic-physics-vocab.yaml`, `action-genre-grammar.yaml`, `cut-type-routing.yaml`, `ai-post-mastering-playbook.md`, `retry-patch-rules.yaml` 5종 추가, `lint-code-registry.csv` 27개 코드 등록.
- **W2 (프롬프트 엔지니어링 & 페어 컴파일러):** `prompt_preflight_linter.py`(`PF01`–`PF08`), `pair_prompt_compiler.py`(4축 반전·액션 오버랩·매치컷·오클루전 와이프·통합 프롬프트 원장) 구현 + `prompt_dialects.py`/`prompt_fidelity_qa.py` 연동.
- **W3 (6대 장르 액션 & BPM MV):** `action_choreography.py`(`AC01`–`AC05`) + `bpm_timeline_planner.py` 구현.
- **W4 (프로덕션 오퍼레이션 & 연속성 가드):** `production/ops_engineering.py`(5종 라우팅·6축 테이크·마이크로 배치·시드 핀·3-Strike) 구현 + `tail_extract.py` 앵커 재주입(`AR01`)·연장 상한(`AR02`) 확장.
- **W5 (AI 포스트 심화 Ops · 납품 매트릭스 · 감각 분리 QC · 포스트모텀):** `cinematic_fx_ops.py` + `delivery_matrix.py`(`DV01`–`DV04`) + `sensory_split_qc.py`(`SQ01`–`SQ04`) + `postmortem_feedback.py`(`PM01`–`PM02`) 구현 + `cli_finish.py` 연동.
- **W6 (오케스트레이터 통합 · 100% 반영 검증 테스트 · 활성화 & 푸시):** `checkpoint_report.py` · `stage_bridge.py` · `SKILL.md` 연동 + 종합 테스트(`test_des106_full_pipeline.py`) 작성 및 전 패키지 회귀·거버넌스 0 error 통과 후 커밋·푸시.

---

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-27 | `(신규)` → `draft` | user | 사용자 지시: 확장된 `프리프로덕션 단계 안내.pdf`(51p, 신규 pp. 23–51)의 모든 내용을 누락 0%로 `video-skills`에 반영하는 설계 작성 | `DES-106` 초안 (`PF01`–`PF08`, `AC01`–`AC05`, `AR01`–`AR04`, `DV01`–`DV04`, `SQ01`–`SQ04`, `PM01`–`PM02`) |
| 2026-12-27 | `draft` → `review` | agent(agy) | W1–W6 전 7대 축 구현 및 실제 FFmpeg 포함 E2E 테스트 준비 | 자체 검증 |
| 2026-12-27 | `review` → `approved` | user | 사용자 지시: "응 진행해" | W1–W6 구현 승인 |
| 2026-12-27 | `approved` → `active` | agent(agy) | 인수 보고서 `docs/qa/2026-12-27-des106-acceptance-report.md` 및 전 패키지 테스트(23+6+48=77/77)·거버넌스 0 error 통과 | 정본 활성 |
