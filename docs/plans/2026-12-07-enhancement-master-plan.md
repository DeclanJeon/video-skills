# video-skills 강화 마스터플랜 — 설계 틀 + 진행률 추적 (2026-12-07)

- 상태: `active` · 작성일: 2026-12-07
- 추적표: [enhancement-tracker.csv](enhancement-tracker.csv) — **진행률의 정본은 CSV다.** 항목을 완료하면 그 행의 `progress_pct`와 `status`를 갱신하고, 이 문서의 요약 표도 같이 갱신한다.
- 근거: `DES-28` 미해결(D5/D6/D8) · `DES-45` 완료 후 잔여(인원수/소품 연속성) · 2026-12-07 오케스트레이터 감사 · 44개 SNS/GitHub 레퍼런스 조사

## 1. 목적과 진행률 계산

**목적:** 흩어진 보강 후보를 워크스트림(W0~W9)으로 묶고, 각 항목을 하나씩 구현하면서 %를 채워 전체를 완성한다.

**비목표:** 모델 A/B 벤치마크(DES-28에서 범위 밖으로 제외 — 별도 lab 성격), Topaz 업스케일 표준화(D7 — 권리·검증 조건 미충족으로 의도적 보류).

**진행률 규칙:**

1. 각 CSV 행은 독립 항목이며 `progress_pct` 0/25/50/75/100만 쓴다.
   - 0 = 미착수 / 25 = 설계 확정 / 50 = 구현 중(테스트 실패 상태 포함) / 75 = 구현+단위테스트 통과 / 100 = 게이트·회귀·문서 반영까지 완료
2. 워크스트림 % = 그룹 행들의 `progress_pct` 단순 평균. 전체 % = 전 행 평균.
3. `status`: `pending` / `in_progress` / `blocked` / `done` / `deferred`(사유 필수).
4. 구현 순서는 의존성(`depends_on`)을 따른다. W0(안정화)가 다른 모든 것보다 먼저다.
5. 한 번에 하나의 워크스트림만 `in_progress`로 둔다. 끼워넣기 금지.

## 2. 외부 레퍼런스에서 훔칠 것 (조사 완료분)

| 소스 | 링크 | 훔칠 핵심 | 반영 워크스트림 |
|---|---|---|---|
| **OpenMontage** | [github.com/OpenMontageInc/OpenMontage](https://github.com/OpenMontageInc/OpenMontage) · [X 원문](https://x.com/0xGky/status/2128666850024358206) | ① 참조 영상(YouTube/Shorts)을 넣으면 transcript·페이싱·키프레임·스타일을 분석해 "무엇을 유지/변경할지 + 비용 예상 + 샘플"을 먼저 주는 접지된 기획 ② 단계별 checkpoint JSON + 성공 기준 ③ publish = 로컬 export 폴더(업로드 아님) | W7, W1 |
| **ArcReel** | [github.com/ArcReel/ArcReel](https://github.com/ArcReel/ArcReel) · [X 원문](https://x.com/haoge6699/status/2129311346055381463) | ① 소설 전체를 스캔해 캐릭터/장면/소품 **자산 인덱스**를 먼저 만들고 전 컷에서 재사용 ② 중요 소품·장면 요소를 **"클루(clue)"로 표시해 장면 간 일관성 추적** ③ 생성 전 비용 예상 + 호출 후 실사용 기록(Usage Records) ④ 생성 이력 비교·롤백 ⑤ 편집 가능한 드래프트(剪映) export | W4, W1, W7 |
| **ReelCue** | [github.com/bmz404/ReelCue](https://github.com/bmz404/ReelCue) · [X 원문](https://x.com/cashinmyhouse/status/2128779105357488380) | ① 레퍼런스 영상의 음악을 템포·스윙·악기 역할·밀도·감정 곡선으로 프로파일링하고 "3가지 결정적 특징"만 추출 ② 큐시트에 시각적 의미·perceptual peak·sync point 기록 ③ 대사 구간 보존 믹스, 필요시 demucs 분리 ④ 레퍼런스 사운드트랙을 샘플링하지 않고 스타일만 참조(권리 안전) | W8-A |
| **HyperFrames / motion-reel** | [github.com/heygen-com/hyperframes](https://github.com/heygen-com/hyperframes) · [motion-reel](https://github.com/Sunwood-ai-labs/hyperframes-motion-reel-skill) · [X 원문](https://x.com/Yarad_ai/status/2126411485404332200) | ① **비트 록 타이밍**: 모든 컷·임팩트를 `b(n)` 비트 그리드(120BPM/60fps)로 표기 ② 2층 애니메이션: 일시정지 타임라인 안무 + 순수 `render(t)` 생성 레이어(seek-safe) ③ 모핑 전환(도형이 장면을 이어감, 크로스페이드 금지) ④ 결정적 시드 렌더 ⑤ 그림과 같은 비트 테이블로 코드가 킥·하이햇·라이저를 직접 합성 | W8-B |
| **charlie947/motion-graphics-skills** | [github.com/charlie947/motion-graphics-skills](https://github.com/charlie947/motion-graphics-skills) | ① brand-intake → `brand.md`/`MOTION.md` SSOT를 모든 스킬이 먼저 읽는 구조(우리 STYLE_BIBLE과 유사, 흡수할 것은 **거절된 초안에서 나온 규칙 모음**) ② 단계별 15개 좁은 스킬 분할 | W8-B |
| **RAEA** | [github.com/shinyobjectz/raea](https://github.com/shinyobjectz/raea) · [X 원문](https://x.com/SantiTorAI/status/2129294489584062744) | ① 렌더마다 `OUT.render.json` 매니페스트를 곁에 씀(우리 render evidence와 결합) ② 3D 씬 `--review`: 고정 카메라 6대 컬러+클레이 스틸 — **previs_v2v 검증에 직결** ③ 소리만 먼저 렌더해 라우드니스/트루피크를 영상보다 먼저 검사 | W8-C |
| **img2threejs** | [github.com/img2threejs/img2threejs](https://github.com/img2threejs/img2threejs) · [X 원문](https://x.com/CryY666666/status/2128700821261221915) | ① `next.py` 상태기계: 항상 "다음 명령 하나"만 알려주고 하드 스톱 — 우리 stage_bridge와 같은 철학, **참고할 것은 bounded correction-loop(자기수정 반복 상한)** ② **브라우저 렌더 전에 기하학 게이트**(대머리 패치·자기교차를 점 검사로 먼저) — 렌더/생성 전 저렴한 검사를 먼저 하는 원칙 ③ 참조 이미지 vs 스크린샷 비전 비교 루프 | W3, W8-C |
| **Sonniss GDC Bundle** | [X 원문](https://x.com/EianLu/status/2129048120025661778) | 영화·게임급 WAV SFX 무료 팩 — 사운드 소스 레지스트리(DES-11)의 CC0/로열티프리 소스로 등록 검토 | W8-A |
| **IndexTTS-2 / VoxCPM 로컬 TTS** | [X 원문1](https://x.com/aronhouyu/status/2126370041147080891) · [X 원문2](https://x.com/0xGky/status/2128788148725395484) | 로컬 무료 보이스 클론/스타일 지정 — Voice-Lock의 `custom_audio_clone` free path 후보. **미검증: 실제 품질·한국어 지원 조사 필요** | W8-D |
| **Real-ESRGAN / Faster-Whisper / Theatre.js / Manim** | [X 원문](https://x.com/goan999999/status/2129430645055353257) | Real-ESRGAN은 D7 업스케일(보류)과 연결. Theatre.js·Manim은 코드 모션 시퀀싱/수학 다이어그램 후보. 미검증 | W8-B, 보류 |
| **콘티 엔진(유료)** | [Threads 원문](https://www.threads.com/@kalsentic/post/DgjK3mIE0Lq) | 8개 영상 포맷별 콘티 템플릿 — 우리 장르 카드 138종이 이미 상위집합. 훔칠 것 없음, 차별점 확인용 | — |

## 3. 워크스트림

### W0 — 안정화 (선행, 전체의 게이트)

| ID | 항목 | 비고 |
|---|---|---|
| W0-1 | 현재 작업트리 128경로를 DES-43/45 · DES-44 · GDK · motion_kit 4개 커밋으로 분리 | 다른 세션 변경 섞지 않기 |
| W0-2 | `python3 qa/run_gates.py --quick` 통과, 오케스트레이터에 유지보수 게이트 절 추가 | gates.toml 이미 존재 |

### W1 — 크레딧 원장 v2 (`DES-28 D5`)

| ID | 항목 | 훔친 근거 |
|---|---|---|
| W1-1 | `credit-spend.jsonl`: GEN별 모델·해상도·길이·시도·성공/실패·실소모·채택초 기록 | ArcReel Usage Records |
| W1-2 | 에피소드 요약 `credits_spent`·`credits_per_accepted_second`·예측대비 편차 | — |
| W1-3 | 선택형 `budget_cap` + 컷당 유료 재시도 상한. 초과 시 재승인 요청(기본 무제한 유지할지는 사용자 결정 필요) | — |
| W1-4 | 생성 전 비용 예상 정확도 개선(해상도·초당 배수 반영) | ArcReel/OpenMontage 비용 예상 |

### W2 — model-facts 절차 + duration quanta

| ID | 항목 |
|---|---|
| W2-1 | 스키마에 `duration_quanta`·`pricing`(초당/해상도 배수) 필드 추가 |
| W2-2 | `model_facts.py check/init`: verified·만료·요청 길이/비율/슬롯 적합 검사, 프로젝트>사용자>저장소 override |
| W2-3 | 스토리보드(P4) 게이트에서 컷 길이 ↔ 모델 시간 단위 정합 검사 |

### W3 — 드래프트 래더 게이트 (`DES-28 D8`)

| ID | 항목 | 훔친 근거 |
|---|---|---|
| W3-1 | 저해상도/짧은 draft → 블로킹·인원수·정체성 검수 → 통과 시에만 최종 생성. 미지원 모델은 `draft_unsupported` 기록 | img2threejs "렌더 전 기하학 게이트" 원칙(생성 전 저렴한 검사) |
| W3-2 | 고해상도 재생성 상한 + 초과 시 총괄 보고 | img2threejs bounded correction-loop |

### W4 — 인원수·소품·공간 연속성 린트

| ID | 항목 | 훔친 근거 |
|---|---|---|
| W4-1 | 보드/사이드카에 `cast_count_expected`·`prop_state`·`position_state`·`landmark_required` 필드 | ArcReel 자산 인덱스·클루 추적 |
| W4-2 | `state_change_requires_action`: 소품 소실·이동에 원인 행동 요구 | THE FOREST GUARDIAN 반면교사 |
| W4-3 | 테이크 리뷰 코드 `rlm_actor_count_mismatch`·`rlm_prop_state_break`·`rlm_wardrobe_drift`·`rlm_landmark_miss`·`rlm_position_jump` | — |
| W4-4 | 생성 이력 비교·롤백(테이크 버전 간 차이 리포트) | ArcReel 생성 이력 |

### W5 — 코퍼스 근거 카드 등재 (`DES-28 D6`)

| ID | 항목 |
|---|---|
| W5-1 | 1,000건 수집 코퍼스를 주장 단위 카드(`evidence_id`·url·transcript hash·claim·applies_to·confidence)로 변환 |
| W5-2 | 규칙 ↔ 근거 연결표 + warn→blocking 승격 집계(EXP 3회/원장 2회) |

### W6 — route registry 단일 정본

| ID | 항목 |
|---|---|
| W6-1 | `route-registry.json` 작성, 오케스트레이터 표·`genre_profile`·`stage_gate`·`suggest_cards` 대조 테스트 |

### W7 — 납품 패키지 + 참조영상 기획

| ID | 항목 | 훔친 근거 |
|---|---|---|
| W7-1 | `publish-package.json`(영상/썸네일 해시·제목·설명·챕터·CueSheet·QA 근거, 업로드 아님) | OpenMontage "publish = 로컬 export" |
| W7-2 | 참조 영상 접지 기획: URL → 페이싱·구조·훅 분석 → 유지/변경 명시 + 비용 예상 + 샘플 | OpenMontage reference-video intake (flucto analyze와 결합) |
| W7-3 | `series-bible.json` 회차 간 연속성(시리즈물 한정) | — |

### W8 — 훔친 엔진 통합

| ID | 항목 | 훔친 근거 |
|---|---|---|
| W8-A | ReelCue식 스코어링: 레퍼런스 음악 3특징 프로파일 → 큐시트(perceptual peak·sync point) → 대사 보존 믹스. `sfx_engine`·`music_route`에 결합 + Sonniss 소스 등록 검토 | ReelCue |
| W8-B | 비트 록 타이밍 `b(n)` 표기 + 모핑 전환 + 비트 테이블 동기 코드 사운드를 `motion_kit`에 도입. brand SSOT의 거절-초안 규칙 수집 구조 | HyperFrames, charlie947 |
| W8-C | 렌더 매니페스트 `OUT.render.json` 패턴 + 3D 고정카메라 리뷰 스틸을 `previs_v2v`·motion_kit 렌더에 적용 + 소리 먼저 렌더 검사 | RAEA |
| W8-D | 로컬 TTS(IndexTTS-2/VoxCPM) 한국어 품질 조사 후 Voice-Lock free path 후보 등록 **(조사부터)** | — |

### W9 — route-aware preflight + 리소스 가드

| ID | 항목 |
|---|---|
| W9-1 | 경로별 리소스 검사(RAM·디스크·Node·Blender·flucto) + motion_kit 메모리 상한 계약 문서화 |

## 4. 현재 진행률 요약 (갱신일 2026-12-07)

| 워크스트림 | % | 상태 |
|---|---|---|
| W0 안정화 | 0 | pending — 최우선 |
| W1 크레딧 원장 | 0 | pending |
| W2 model-facts | 0 | pending |
| W3 드래프트 래더 | 0 | pending |
| W4 연속성 린트 | 0 | pending |
| W5 코퍼스 등재 | 0 | pending |
| W6 route registry | 0 | pending |
| W7 납품 패키지 | 0 | pending |
| W8 엔진 통합 | 0 | pending — 조사는 완료, 흡수 설계부터 |
| W9 preflight | 0 | pending |
| **전체** | **0** | |

## 5. 실행 규칙

1. 항상 CSV에서 다음 `pending` 항목 하나를 골라 설계(25%) → 구현(50%) → 단위테스트(75%) → 게이트·문서(100%) 순으로 채운다.
2. 외부 레퍼런스 흡수는 **아이디어와 계약만** 가져온다. 코드를 그대로 복사하지 않는다(라이선스: OpenMontage/ArcReel은 AGPL, ReelCue MIT, img2threejs Apache-2.0 — 코드 재사용 시 라이선스 의무 확인 필수).
3. 각 항목 완료 시 `docs/design/` 계약 문서가 필요하면 새 DES 번호를 부여하고, CSV에 링크를 남긴다.
4. %는 낙관적으로 채우지 않는다. 게이트 미통과 상태에서 100은 금지.
