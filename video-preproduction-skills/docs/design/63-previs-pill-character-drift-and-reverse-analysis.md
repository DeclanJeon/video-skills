# DES-63 — 프리프로덕션 전 집중 기획 질문(방향·레퍼런스 확립), 범용 카메라 프리비즈(Pill/Pin · 137 어휘), 가챠 방지(防抽卡) · 캐릭터 드리프트 진단·통합 수리, 근거 기반 역분석 및 오케스트레이터 자동 연동 계약

- **문서 ID:** `DES-63` · **버전:** `v5` (2026-12-15 QA 통과 최종 정본 — 코드·테스트 대조 QA 결함 `QA-1`, `QA-6`, `QA-7` 전부 반영: 플레이트 무동작 검출 코드를 기존 `BN09`/`BN10`과 충돌 없는 **`BN11`**로 정정 및 `ffmpeg`+`Pillow` 의존성 고정, `stage_bridge.py` `S0` `exit_gates`에 `Direction Brief Lock` 명시 연동, `threejs/scene.js` `pin`/`pill` Z-up 정밀 기하 좌표 스펙 명문화)
- 상태: `active` (2026-12-15 구현 및 전체 게이트 검증 완료) · **작성일:** 2026-12-15
- **대상 저장소:** `/home/declan/Documents/Projects/Products/04_Skills/Skills-and-Automation/video-skills`
- **상위/연계 계약:**
  - 프리비즈·모션 전이: [DES-35](35-previs-v2v-camera-lock-contract.md), [DES-39](39-previs-guided-motion-bundle.md), [DES-46](46-bonedry-plate-and-complex-motion-contract.md), [DES-50](50-threejs-plate-fallback-and-viewer.md), [DES-60](60-previs-first-class-clip-and-provider-neutral-motion-transfer.md)
  - 캐릭터·연속성·참조·수리: [DES-37](37-generation-manifest-and-reference-plan.md), [DES-45](45-action-prompt-compilation-and-slot-dialects.md), [DES-48](48-continuity-seam-and-jump-cut-mitigation.md), [DES-49](49-reference-planner.md), [DES-61](61-direction-realization-loop.md), `video-postproduction-skills/references/take-repair.md`
  - 벤치마크·리서치·세로 납품·백로그: [DES-04](04-qa1-audience-reaction.md), [DES-18](18-genre-profile-and-routing.md), [DES-62](62-shortform-planning-structure-and-delivery-gaps.md), `references/motion-infographic-backlog-triage.md`
- **외부 근거 레퍼런스 (2026-12-15 열람 검증):**
  1. `sirioberati/ai-filmmaking-camera-control-seedance-2-5` (MIT, ★730) — Pill/Pin stand-in, Failure Ladder, 세트·소품·1패널 `location_ref` 규칙(`docs/rules.md`), `qa4.py` 기계 게이트(`Q0`/`Q4`/`Q8`), Video vs Sketch-Sheet 트레이드오프, 137 카메라 어휘
  2. `Nagacash/character-continuity-skill` (MIT / CC BY 4.0) — 7대 드리프트 분류(`drift.md`), `Repair` vs `Regenerate` 결정 트리(`repair.md`), Canon→개별 Turnaround→Detail Plates→Lighting Test 순서, `LOCKED`/`FREE` 정체성 블록(`prompt-blocks.md`)
  3. `hechucaixuanzhi/character-anchor-skill` (MIT) — Golden Reference Gallery(승인 앵커 vs 실패·피드백 분리)
  4. `nigo-studio/ai-film-skills` (MIT) — Brief 확장 패턴 및 3뷰/단독 규격
  5. `dichenxiang/muse-video-prompt` / `masonmosen/muse-video-prompt-skill` (MIT, ★827) — 프레임번호+PTS 컨택트 시트 역분석(`video-reverse.md`), 관찰/추측/창작 분리
  6. `08_Private/v.txt` (`@videoai_otaku`) — 세로 숏폼 화면 레이아웃 16종 어휘·세이프존 개념
  7. `[2026-12-11] X 레퍼런스 22선` #3 (`lonely-dance-lab/one-person-video-studio`) — 가챠 방지(防抽卡) 4대 규율(레이어 역추적, 동일 컷 최대 2회 재시도, AI 생성 vs 후반 처리 분리, 주체별 앵커 규격, `troubleshooting.md`)
  8. `[2026-12-11] X 레퍼런스 22선` #11 (`@leaf_sanren`) — 바이럴 리메이크 시 오디오 분리→편집 모드 생성→재합성 및 얼굴 차단 폴백·듀얼 룩 PK
  9. `[2026-12-11] X 레퍼런스 22선` #14 (`@kabumaru555`) — 단일 공간 이미지 → Depth/Normal Map → Three.js 3D 리라이팅 배경 재사용 패턴

---

## 1. 배경 및 해결하려는 6가지 범용 공백

현재 `video-skills`는 `DES-35/46/50/60`, `DES-48/49`, `DES-61/62`까지 고도화되어 있으나, 사용자가 **심플한 요청("신제품 30초 숏폼 만들어줘", "비 오는 편의점 재회 드라마 쇼츠 만들어줘", "이 영상 느낌으로 만들어줘")**을 던졌을 때 모델 중립적으로 안정 작동하기 위해 아래 6가지 공백을 채워야 한다.

| # | 공백 | 현재 상태 (코드/문서 근거) | 실전 문제 |
|---|---|---|---|
| **G1** | **프리비즈 stand-in 동작 누수 및 세트·무드 오염** | `DES-50` `threejs/scene.js`는 관절형 `buildMannequin`만 지원. 세트 무채색·인물별 색 페어·`location_ref` 1패널 규율 부재. | 순수 카메라 워킹(`M1`–`M2`)에 관절 마네킹을 쓰면 로봇 동작이 누수되고, 디테일 세트나 4패널 장소 사진은 게임 그래픽·인물 겹침으로 전이됨. |
| **G2** | **프롬프트·플레이트 사전 기계 게이트 사각지대** | `prompt_lint.py`(`L10`~`L30`)에 동상 금지어(`motionless`/`frozen`), `CU` 하체 동작 모순, `#anchor` 의역, 무동작 플레이트(`Q0`) 검출 부재. | 석고상 멈춤, 클로즈업 구도 붕괴, 카메라 고정 버그 플레이트의 무의미한 유료 제출 발생. |
| **G3** | **가챠 방지(防抽卡) 롤백·재시도 상한·주체별 앵커 규율 부족** | `take-reviewer`에 "원인 레이어(P2/P5)로 되돌아가기", "동일 컷 최대 2회 재시도 후 정지", "제품/무인 공간 앵커 규격", "AI 생성 vs 후반(UI·텍스트·변속) 역할 분리"가 분산·누락. | 키프레임/앵커가 잘못됐는데 영상만 4~5번 재추첨해 크레딧을 낭비하고, 제품 로고·변속을 AI에 맡겨 깨짐. |
| **G4** | **캐릭터 드리프트 7대 원인 분류 및 시각 수리(`take-repair.md`) 공백** | `take-repair.md`는 오디오 1단어 수리만 다루고 영상/얼굴 수리는 미정의. `continuity-reviewer`에 7대 드리프트 코드와 조명 스트레스 테스트 부재. | 국소 블러를 전면 재생성하거나, 타인으로 변한 얼굴을 복원해 더 선명한 가짜 얼굴을 만드는 실수 반복. |
| **G5** | **레퍼런스 역분석 시 관찰·추측·창작 혼재 및 리메이크 안전 폴백 부재** | `concept-benchmark`에 PTS 컨택트 시트 도구와 `[OBS]`/`[INF]`/`[CRE]` 분리 의무 부재. 리메이크 시 오디오 분리 재합성·얼굴 차단 폴백 미정리. | 안 본 프레임·추정 화각이 사실처럼 전파되고, 실존 인물 유사 이미지 차단 시 파이프라인이 막힘. |
| **G6** | **세로 숏폼(정보/광고/리믹스) 표준 레이아웃 어휘 부재** | `DES-62`는 첫 프레임·UI 크롭 침범(`FF02`)만 검사. 상하 분할·PiP·전후 비교·자동 리프레임 표준 어휘표 부재. | 정보/광고/편집형 숏폼에서 자료·얼굴 겹침 및 버튼 가림 반복. |

### 1.1 명시적 제외 항목 (기존 계약 충돌 차단)

| 외부 리소스 | 제외 사유 |
|---|---|
| `MaxLiu22/Motion2MixamoRig` | `DES-50`(2026-12-11)에서 Blender 의존성을 코드까지 삭제함 + 내부 인체/추론 가중치 비상업적(non-commercial) 제한. |
| `debpalash/VoiceStudio` | `backend-registry.yaml` 잠금 결정("노트북 로컬 중량 추론 금지") + **AGPL-3.0** 라이선스 리스크. `backend-registry.yaml`에 `status: omitted_or_candidate` 사유 메모만 기록해 중복 검토를 방지한다. |
| 호스트 종속 클라이언트 (`Tein MCP`, `Muse4AI`, `ChatCut` 앱 종속) | `DES-47`·`DES-60`의 provider-neutral 원칙 위반. 외부 호출은 `MotionTransferAdapter` / 호스트 어댑터 뒤에 격리한다. |
| `voice-clone-tts` (VoxCPM2) / `Colab CLI` / `gflow-cli` | 이미 `backend-registry.yaml` (`voxcpm2-colab`) 및 Pi MCP(`mcp__gflow`)에 검증 반영 완료 (중복 작업 없음). |
| `Monid API`, `Motion Skill`(유료 키트), `Live2D`, `RuView` | SNS 리서치·별도 버튜버 영역·유료 서드파티로 `video-skills` 정본 범위 밖. |

---

## 2. 오케스트레이터 연동 아키텍처 — "프리프로덕션 진입 전 집중 질문으로 방향·레퍼런스 완전 확립 + 확정 후 100% 자동 논스톱 실행"

### 2.1 앞단: 프리프로덕션 진입 전 집중 기획 인터뷰 (`S0b` Discovery Lock 확장)

**핵심 원칙:** 프리프로덕션 작업(P0 브리프·P1 대본·P2 캐릭터·P3/P4 콘티·에셋 생성)에 들어가기 전에 대충 추측해서 시작하지 않는다. **`S0` → `S0b` 단계에서 스킬이 사용자가 만들고 싶은 영상의 방향을 100% 이해할 때까지 충분한 질문과 선택지를 던져 기획 의도를 확립**한다. 단, **일단 방향이 확립되어 프리프로덕션에 진입한 이후(P0~P6 → 프로덕션 → 포스트프로덕션)**에는 단계마다 되묻지 않고 논스톱으로 진행한다(유료 크레딧 승인·권리/안전 차단 제외).

**프리프로덕션 진입 전 필수 확인 7대 기획 질문 축 (선택지 포함, 모호한 축이 남으면 방향이 선명해질 때까지 추가 확인 라운드 진행):**
1. **목적·플랫폼·타깃 시청자:** 어디에 올릴 영상인가(YouTube 쇼츠/롱폼, Instagram 릴스, 광고 등)? 시청자가 보고 어떤 감정·행동을 하길 원하는가?
2. **참고할 레퍼런스 유무 (필수 질문):** *"참고하고 싶은 영상 링크·파일·채널이나 '이런 분위기/연출'이 있나요?"*
   - **있음 (URL/파일 제공)** → 아래 3가지 차용 범위를 함께 확인:
     1. 카메라·리듬 구조만 차용해 새 소재로 제작 (기본 추천)
     2. 세로 화면 레이아웃·자막 틀까지 맞춤
     3. 프레임별 `[OBS]/[INF]/[CRE]` 역분석 리포트만 먼저 확인 후 제작 여부 결정
     *(확정 시 P0에서 `video_contact_sheet.py` + 3계층 역분석 자동 발동)*
   - **없음** → 아래 3번 포맷·화풍 선택지와 카탈로그(`suggest_cards.py`/`catalog_menu.py`)로 방향을 좁힌다.
3. **포맷·장르·화풍(비주얼 톤):** 실사 시네마틱 / 2D·그림동화 / 3D / 코드 모션그래픽 / 세로 16종 분할 레이아웃(정보·후기·광고형) / 스토리 드라마 중 어느 결인가?
4. **핵심 주체·스토리·메시지:** 주인공이 누구(인물 / 제품 / 공간)이며, 반드시 담아야 할 사건·핵심 메시지·훅/반전은 무엇인가?
5. **길이·호흡·카메라 무드:** 러닝타임(15s/30s/60s/롱폼), 화면비(`9:16`/`16:9`), 빠른 컷 전환 vs 시네마틱 롱테이크·특수 카메라 무빙(스핀/오비트/원테이크 등) 여부?
6. **사운드·대사·자막 방향:** 대사·내레이션 유무(언어·목소리 톤), BGM 분위기, 자막 유무 및 크기(`작게 64px / 보통 80px / 크게 96px / 특대 112px`)?
7. **제약·금지사항·종료점:** 절대 나오면 안 되는 요소, 실존 인물/브랜드 권리 사항, 어디까지 만들지(기획·프롬프트까지 vs 최종 MP4 납품까지)?

**프리프로덕션 착수 전 감독 브리프 요약 확인 (Direction Brief Lock & `stage_bridge.py` `S0` 게이트 연동):**
- 수집한 답변을 **감독 브리프 7줄 요약표**로 정리해 *"이 방향으로 프리프로덕션부터 최종 종료점까지 논스톱 진행하면 맞나요?"* 최종 확인을 받은 뒤 `S0c`(프로젝트 홈 생성) → `P0`로 진입한다.
- **`stage_bridge.py` `S0` `exit_gates` 연동:** `S0` 종료 게이트에 *"프리프로덕션 전 7대 기획 축 + 참고 레퍼런스 확인(Direction Brief Lock) 완료 또는 사용자 `알아서` 명시/완성 기획서 보유"* 항목을 추가하여 `suggest_cards.py`가 1순위 기본값으로 섣불리 넘어가기 전에 오케스트레이터가 방향을 확실히 잠그도록 강제한다.
- **생략 조건:** 사용자가 `"알아서 / 추천대로 바로 진행해줘"`라고 명시했거나, 이미 완성된 기획서·대본·레퍼런스를 전부 제공한 경우, 또는 자막 단독(`R-CAPTION-ONLY`)·기존 작업 재개 요청에서는 불필요한 질문을 생략한다.
- **`direction-brief.json` 산출물화 (2026-12-17, Declan 승인 — warning 모드 도입):** Direction Brief Lock의 정본은 대화가 아니라 `<ROOT>/00_brief/direction-brief.json`(`schema: direction-brief@v1`)이다. 최상위 필드: `project_id`/`created_at`/`updated_at`/`request_raw`/`route`/`skill_mode`(`beginner|guided|expert`)/`axes`/`reference`/`open_axes`/`approval`/`tool_recommendations`/`history`/`notes`. 7축 ID는 `purpose`(① 목적·플랫폼·타깃)·`reference`(② 레퍼런스)·`format_style`(③ 포맷·장르·화풍, 톤 포함)·`subject_message`(④ 핵심 주체·스토리·메시지)·`length_rhythm`(⑤ 길이·호흡·카메라 무드)·`sound_subtitle`(⑥ 사운드·대사·자막)·`constraints_endpoint`(⑦ 제약·종료점)이며 각 축은 `{value(자유 텍스트), source, confidence, evidence, structured(선택)}` 모양이다. `source` 의미: `explicit`(직접 말함)/`choice`(선택지에서 고름)/`delegated`("알아서" 명시 위임)는 통과, `assumed`(도구 기본값)/`unset`(미정)은 미확정이다. **차단은 핵심 3축(`purpose`·`subject_message`·`constraints_endpoint`)만**이며 나머지 축은 warning이다. 차단 축 목록은 `direction_brief.py check --blocking-axes`로 override할 수 있다(예: 톤을 올리려면 `format_style` 추가). 검증기 `scripts/direction_brief.py`(`init`/`check`/`template`/`diff`)가 스키마·필수 필드·enum·차단 3축·`approval`·`open_axes` 재계산을 검사하고, `stage_bridge.py` S0 `mandatory_commands`에 편입돼 문자열 게이트가 실행 가능한 게이트가 됐다. **도입 초기 기본은 warning 모드**(파일 없음=구 프로젝트 legacy warning, 차단 사유는 `would_block`으로만 보고하고 종료 코드 0)이며 차단 승격은 `--strict` 플래그로만 한다. 한 프로젝트 시범 후 승격 여부를 재판단한다. `approval`은 형식만 보장한다(승인 위조는 막지 못함 — `summary_shown`으로 대조 가능하게 남길 뿐). 이후 단계는 브리프를 읽기만 하고, 방향 변경은 `diff`로 영향 단계를 계산해 `history` 기록 후 그 단계만 재검수한다.
- **숙련도 모드별 질문 템플릿:** 첫 질문 "어떻게 시작할까요? ① 처음이라 길 안내해줘 ② 대충 정해졌어, 빠진 것만 물어봐 ③ 브리프 있어 / 전문가 모드". `beginner`: 한 번에 3문항 이하, 일상어, 예시 카드, 내부 어휘(139소분류·28화풍 이름) 노출 금지. 1라운드(차단 축 우선) "어디에 올릴 영상인가요? (릴스/쇼츠/유튜브/그냥 소장)" "누가·무엇이 주인공인가요?" "다 만들면 어떻게 쓸 건가요?" — 각 질문에 "모르겠음 = 추천으로" 상시 선택지(고르면 `delegated`). 2라운드에서 나머지 축과 레퍼런스 유무("비슷하게 만들고 싶은 영상이 있나요?"). `guided`: `genre_profile.py` axes의 `explicit`를 재사용해 빠진 축만 묻고, 카드 3장을 선택지로 제시한다. `expert`: 인터뷰 스킵, 파일 직접 편집(`direction_brief.py template`) 또는 완성 브리프 수령, 빠진 차단 축만 한 번 짚고 도구·기법(레퍼런스 있으면 `reverse_analyze.py`, 카메라 고정 필요하면 `previs_v2v`, 수상작 비교 `corpus_compare.py`)을 추천해 `tool_recommendations`에 기록한다. 전 모드 공통: "알아서 해줘" 명시 위임 시 미확정 축을 `delegated`로 기록하고 승인 원문을 남기면 검증 통과·논스톱 진행한다. 위임 없이 조용히 채우는 것만 게이트에 걸린다.
- **기술 구현 디테일 질문 금지:** 창작·기획 의도는 충분히 묻되, 내부 실행 파라미터(`standin_mode`, `sketch_sheet`, `L31~L33`, `BN11`, `DRF`, `max_retry`, `REPAIR/REGENERATE`)는 사용자에게 묻지 않고 아래 §2.2 상태 기반 트리거로 자동 실행한다.

### 2.2 뒷단: 단계별 상태 기반 자동 트리거 매트릭스 (`stage_bridge.py` 직결)

| 단계 | 자동 감지 상태 (사용자 지시 불필요) | 오케스트레이터·스크립트가 자동 실행하는 동작 | 오탐·충돌 가드 |
|---|---|---|---|
| **S0 → P0** | 요청에 레퍼런스 영상 파일 또는 URL 존재 | `stage_bridge.py`(P0) `mandatory_commands`에 `video_contact_sheet.py` 노출 → `concept-benchmark`가 `[OBS]`/`[INF]`/`[CRE]` 태그 + 커버리지 보고 + 리메이크 시 오디오 분리/재합성 계획 기록 | 비어 있지 않은 출력 폴더 덮어쓰기 금지 |
| **S0 → P3/P7** | `genre_profile.py`가 `delivery_aspect == "9:16"` **AND** route ∈ `{R-REMIX-SHORTS, R-BRANDED-SHORTS-EDIT, R-LONG-TO-SHORTS, R-CODE-MOTION}` 또는 `O-AD` | `genre_context.vertical_layout_vocab` 자동 활성화 (`references/vertical-layout-vocabulary.yaml`) | **`R-LIVE`·`R-HYBRID` 드라마 서사 경로(`DES-18` `letterbox_16x9`)에는 자동 주입 금지** |
| **P2 (주체 앵커)** | 대본(`SCR`)에 재등장 주체(인물 / 제품 / 공간) 존재 | 주체별 앵커 규칙 자동 적용: **인물**(Canon 불변 + 개별 Turnaround + Detail Plates + `LOCKED`/`FREE` + 조명 스트레스 테스트 + 필요 시 듀얼 모델 룩 PK) · **제품**(정/측/배 3뷰 + 재질/비율, 로고·텍스트는 후반) · **무인 공간**(씬별 공경 empty-plate 1장) | 기존 프로젝트 하위 호환을 위해 `LOCKED`/`FREE`·`gallery.json`은 선택(optional) 필드로 시작 |
| **P3/P4 (프리비즈)** | `previs_planner.py`가 보드 스캔 후 `M1`–`M4` 판정 | `M1`/`M2` → **`standin_mode: "pin"`**(제품은 `"pill"`) + `camera-move-catalog.yaml` 프리셋 + 인물별 고유 색 페어 자동 배정. 비디오 참조 미지원 모델 → `delivery_mode: "sketch_sheet"` + `PV-SKETCH-DRIFT` 경고 | **예외 가드:** `M2`라도 `extras`/`intent`에 `hand_prop`·`pose` 키가 있으면 **`mannequin`** 유지. `M4`는 BoneDry 강제 유지. `scene.js` 단독 호출 기본값은 `mannequin` 하위 호환 유지 |
| **P6 (QA4)** | 모든 GEN 프롬프트·프리비즈 번들 생성 직후 | `prompt_lint.py` 자동 실행: **`L31`(동상어)·`L32`(CU 하체 모순)·`L33`(anchor 의역)** + AI/후반 역할 분리 점검(텍스트·UI·변속은 후반). `bundle.py` 자동 실행: **`BN11`(플레이트 3프레임 무동작 차단)** + 3대 실사 치환 가드 주입 | `L31`~`L33`은 기본 **`warning`**으로 시작. `L32`는 `CU`/`ECU`의 `Subject`/`Action` 줄만, `L33`은 동일 언어 `#anchor`가 있을 때만 검사 |
| **GEN / QA5 → P7** | 생성 실패·안전 차단 또는 `face_gate.py`/육안 결함 발생 | ① `DRF-01`~`07` 원인 진단 + **원인 레이어 역추적(P5/P2 복귀 여부 판정)** ② **동일 컷 재시도 상한 2회(`max_retry=2`)** 초과 시 중단·대안 제시 ③ 얼굴 안전 차단 시 편집 모드/스타일 치환 폴백 ④ 통합 `take-repair.md` 트리로 `REPAIR`/`LOCAL_REPAIR`/`TEMPORAL_FIX`/`REGENERATE` 분기 | `REGENERATE` 판정 시 복원 금지; 시드만 바꾸는 무작정 재시도 금지; 기존 승인 산출물 무변경 보존 |

---

## 3. 설계 모듈 A — 범용 카메라 프리비즈 고도화 (`DES-50`·`DES-60` 확장)

### 3.1 `standin_mode` 4종 (`pin` | `pill` | `mannequin` | `empty_set`)

| `standin_mode` | 형상 | 전달 신호 | 모델 자유 영역 | 플래너 자동 선택 규칙 |
|---|---|---|---|---|
| **`pin`** *(M1–M2 인물 기본)* | 머리+슬림 몸통(어깨 폭 비율, 1.75m, 팔다리 없음) + 줄무늬 + 눈높이 정면 흰 점(`FACING_MARKER`) | 위치, 신장, 정면 방향, 카메라 궤적, 컷 타이밍 | 팔다리 동작, 자연스러운 보행·표정·연기 | `M1`–`M2` 인물 컷 (**단, `hand_prop`/`pose` 지정 시 `mannequin` 유지**) |
| **`pill`** *(제품/원거리)* | 단순 줄무늬 캡슐(제품 기본 0.24m) + 눈높이 흰 점 | 점유 부피, 위치, 정면 방향, 카메라 궤적 | 실루엣·질감 전체 | 제품 스핀(`OBJ`/`PRD`), 원거리 군중 |
| **`mannequin`** *(기존 유지)* | 관절형 스틱 마네킹(BoneDry / Three.js) | 정확한 사지 포즈, 소품 파지, 격투/안무 동선 | 외형·질감·얼굴 | `M3`–`M4` 정밀 동작 컷 및 `hand_prop`/`pose`가 있는 `M2` 컷 |
| **`empty_set`** | 인물 없음, 거친 무채색 공간 블록만 렌더 | 순수 카메라 이동·공간 원근 | 인물 배치·동작 전체 | 풍경·건축·무인 인서트 |

**Z-up 기하 좌표 스펙 (`threejs/scene.js` · `spatial_spec.project` 3% 투영 호환):**
- 세계 좌표계는 `DES-50` 정본과 동일(Z-up, 미터, 로컬 `-Y` 정면, `facing_deg`는 +Z 반시계).
- **`buildPin(height, colorPair)`:** 전체 높이 `height`(기본 `1.75m`) 기준, 슬림 몸통 실린더 반경 `0.18 * (height / 1.75)` · 높이 `0.78 * height`, 머리 구 반경 `0.11 * (height / 1.75)` · 중심 `z = 0.89 * height`, 눈높이 정면 흰 점(`FACING_MARKER`) 위치 `[0, -(0.11 * (height / 1.75) + 0.01), 0.88 * height]`. 수평 줄무늬는 `CanvasTexture` 또는 4단 교차 링으로 구성.
- **`buildPill(height, colorPair)`:** 제품 기본 높이 `0.24m`(인물용 지정 시 `height`), 반경 `0.25 * height`(최소 `0.06m`), 캡슐 원기둥+상하 반구, 눈높이 정면 흰 점 `[0, -(radius + 0.01), 0.78 * height]`.
- 발바닥 바닥 접지(`z = 0`)와 무게중심(`z = 0.5 * height`)은 기존 `buildMannequin`과 일치시켜 `spatial_spec.project` 3% 투영 오차 검증을 그대로 통과시킨다.

### 3.2 프리비즈 세트·소품·`location_ref` 3대 규율

1. **인물별 고유 색 페어 고정 & 소품 단색 라벨:** 각 인물은 고유 줄무늬 색 페어(`CHR-01` 빨강-흰색 등)를 작품 전체에서 고정. 상호작용 소품은 줄무늬 대신 단색 라벨 사용.
2. **세트 저디테일·무채색 회색 원칙:** 블록아웃 세트에 유채색 조명·체커보드 바닥·발자국 마커·세밀한 나무/벤치/램프 금지(게임 그래픽 누수 방지).
3. **장소 사진(`location_ref`) 1패널 제한:** 무드 참조용 장소 이미지는 단일 패널(1장)까지만 허용(4패널 합본 시 레이아웃 복사로 인물이 가구 안에 서는 오류 유발).

### 3.3 `delivery_mode` (`plate_video` vs `sketch_sheet`) & 3대 실사 치환 가드

- **`plate_video`(기본):** 프레임 단위 정확한 컷 타이밍·카메라 속도 고정(9/9 컷 적중).
- **`sketch_sheet`(폴백):** 비디오 참조 미지원 모델 또는 저비용 초안 시 3D 플레이트 핵심 프레임 컨택트 시트 1장(`reference_image`)으로 대체 + **0.2~0.8초 드리프트 경고(`PV-SKETCH-DRIFT`)** 필수 기록.
- **3대 실사 치환 가드 (`bundle.py` 자동 주입):** `pin`/`pill` 컷에 ① 플레이트는 카메라·프레이밍·타이밍·위치/방향 전용 ② 줄무늬 핀/캡슐·회색 박스를 실사 인물/제품/실제 공간으로 완전 치환(줄무늬·회색 점토·마커 점 잔류 금지) ③ 얼굴·의상·무드는 전용 `identity_ref`/`location_ref`·텍스트에서만 참조, 3문장 자동 삽입.

### 3.4 범용 카메라 무브먼트 카탈로그 (`references/camera-move-catalog.yaml` 신설)

6대 패밀리(`CAM` 기본/복합 · `ONE` 원테이크 · `ACT` 액션 추적 · `SC` 공간 제약 · `OBJ`/`PRD` 제품/사물 · `FAM` 시그니처 샷)로 구성된 모델 중립 카메라 프리셋 카탈로그(초기 핵심 36종 → 확장 스키마)를 `cinematographer`와 `previs_v2v/spec_draft.py`가 공용 참조한다.

### 3.5 프리비즈 플레이트 무동작 검출 (`BN11` — `bundle.py` · `gen_sidecar.py`)

기존 `bundle.py`에 `BN01`–`BN08`, `BN09`(`extras v2`), `BN10`(`M4 BONEDRY`)이 이미 등록되어 있으므로, 충돌을 피해 **`BN11`**으로 신설한다(`gen_sidecar.py` 검사 범위도 `BN01-BN11`로 동기화):
- **의존성 (추가 패키지 0):** `preflight --mode core` 필수 도구인 **`ffmpeg` + `Pillow`**만 사용해 `plate_<cut>.mp4`의 3시점(시작 `+0.3s`, 중간 `duration/2`, 종료 `duration-0.3s`; `duration < 1.0s`이면 10%·50%·90%) 프레임을 그레이스케일로 추출한다.
- 인접 쌍 `(f0, f1)`, `(f1, f2)`의 평균 픽셀 절대 차이(`max_mean_diff`)와 최대 픽셀 차이(`max_peak_diff`, 0–255 스케일)를 계산해, `camera_move != "static"`인데 `max_mean_diff < 1.5` 또는 `max_peak_diff < 12`(무채색 plain-floor `pin`/`pill` 씬의 실측 보정 임계치; 실제 고정 플레이트는 `0.0`)이면 카메라 고정 버그로 판정해 **`BN11` 차단**한다.

### 3.6 선택 확장 백로그 — 단일 공간 이미지 → 3D 리라이팅 배경 재사용 (`MG-14` × `DES-50`)

`[2026-12-11] #14(@kabumaru555)`의 기법(단일 광각 장소 사진 → 1:1 미터 깊이맵 + 표면 법선맵 추정 → 역투영 메시 → Three.js + GLSL 실시간 리라이팅: 낮→비 오는 네온 밤 전환)은 `references/motion-infographic-backlog-triage.md`에 **시리즈·드라마용 3D 배경 재사용 패턴(`MG-14b`)**으로 등록한다. 동일 골목/실내에서 시간대·날씨·다각도 카메라 무빙이 반복되는 시리즈 제작 시 선택적으로 적용한다(기본 파이프라인에 강제 투입하지 않음).

---

## 4. 설계 모듈 B — 가챠 방지(防抽卡) 4대 규율, 프롬프트 게이트(`L31`~`L33`), 캐릭터 드리프트 진단 및 통합 수리

### 4.1 가챠 방지(防抽卡) 4대 실전 규율 (`one-person-video-studio` 일반화)

1. **원인 레이어 역추적 원칙 (Root-Layer Rollback):**
   - 영상(GEN) 결함이 키프레임(P5)에서 이미 보이면 → **P5 키프레임만 수정** (영상만 반복 재추첨 금지).
   - 키프레임 결함이 앵커/삼면도(P2)에서 비롯됐으면 → **P2 앵커만 수정**.
   - 리듬·순서·길이 문제면 → **P1/P3 스크립트·콘티로 복귀**.
   - 이미 승인된 타 컷·산출물은 절대 건드리지 않으며, 역추적 전 영향 범위와 예상 크레딧을 고지한다.
2. **동일 컷 재시도 상한 2회 (`max_retry = 2`):**
   - 모든 재시도 전에 반드시 **원인 진단(`DRF-01`~`07` 또는 구조 결함)과 변경 변수 1가지**를 기록한다(시드만 바꿔 원안 그대로 재추첨 금지).
   - 방법을 바꿔 **최대 2회** 재시도해도 실패하면 즉시 멈추고 사용자에게 4가지 대안(① 컷 분할·단축 ② 동작/공간 전환 단순화 ③ 해상도/모델 변경 ④ 앞 단계 복귀)을 제시한다.
3. **AI 생성 vs 후반 처리 역할 분리 (Credit-Safe Boundary):**
   - **AI 영상 생성 담당:** 실사/애니메이션 화면·인물 연기·카메라 무빙·자연 환경음.
   - **후반 타임라인(Post) 전담:** 화면 내 텍스트/자막, UI 오버레이/로고(제품 로고 포함), 속도 변속(슬로모션/스피드램프 — `L20`과 정합), BGM/OST(`L21`과 정합). AI 영상은 정상 속도로 생성하고 변속·텍스트는 후반에서 입힌다.
4. **주체별 P2 앵커 규격 일반화:**
   - **인물/가상 캐릭터/동물:** Canon 정본 1장(불변) + 개별 파일 Turnaround + Detail Plates + `LOCKED`/`FREE` + Lighting Stress Test 1장 (선택적 듀얼 모델 룩 PK로 2안 비교 후 사실성/식별성 우위 채택).
   - **제품(광고/커머스):** 정면·측면·후면 3뷰 + 재질/비율 디테일 클로즈업 1장(패키지 미세 로고/카피는 후반 합성 원칙).
   - **무인 공간/분위기 컷:** 씬별 인물 없는 공경(empty-plate) 1장으로 색온도·광원·구조 고정.

### 4.2 `prompt_lint.py` 사전 기계 게이트 `L31`~`L33` (기본 `warning` + 오탐 가드)

| 코드 | 검사 대상 | 탐지 조건 | 오탐 방지 가드 |
|---|---|---|---|
| **`L31`** | 동상 금지어 (`statue_wording`) | 행동/연기 블록에 `"motionless"`, `"completely still"`, `"frozen in place"`, `"stands still"`, `"does not move"`, `"without moving"` 사용 | 짧은 충격 표현(`"freezes in shock for a split second"`) 등은 허용; 기본 `warning` |
| **`L32`** | 가시 신체 불일치 (`offframe_body_cue`) | 보드/사이드카 샷 크기가 **`CU` 또는 `ECU`**인데 주 피사체 `Subject`/`Action` 줄에 `feet`, `steps`, `knees`, `legs`, `walks across`, `발걸음`, `무릎`, `다리` 지시 포함 | 배경 인물 설명(`background pedestrians`) 및 `MS`/`WS`/`FS` 샷 제외; 기본 `warning` |
| **`L33`** | 정체성 앵커 의역 (`anchor_drift_text`) | `CHR` 문서의 동일 언어(`ko`/`en`) `## anchor` 원문이 존재하는 컷에서 B3 캐릭터 묘사가 원문 핵심 토큰과 임의 변형·누락됨 | 해당 언어 `#anchor` 미등록 또는 타 언어 번역본이면 `unverified` 생략; 기본 `warning` |

### 4.3 P2 캐스팅 & Golden Reference Gallery (`character-designer` 보강)

- **Canon Frame 불변 원칙:** 정면·중립 표정·입 다문 상태·균일 소프트 중립광·어깨 포함 여백(단변 ≥ 1024px) 정본 1장 승인 후 절대 재생성 금지.
- **개별 파일 Turnaround 원칙:** 3패널/7뷰 합본 시트는 검토 인덱스 전용이며 생성 모델 입력 시 각도별 단일 파일로 분리 공급(합본 시트 bleed 방지).
- **Detail Plates & `LOCKED`/`FREE`:** 흉터·점·안경·헤어라인은 Detail Plate로 분리하고 `## anchor`에 숫자 연령 범위(`38–42`)·골격·피부 질감·`LOCKED`/`FREE` 경계 명시.
- **Lighting Stress Test:** 본 제작 전 실제 작품의 극단 조명·렌즈로 테스트 스틸 1장 사전 검증.
- **`gallery.json` (`02_assets/characters/<CHR-ID>/gallery.json`, 반복 인물 필수·단발 선택):** `canon{path,sha256,approved_at,approved_by}` · `golden_anchors[{path,angle,lighting,sim_to_canon}]` · `rejected[{path,sha256,drf}]`(레퍼런스 슬롯 투입 금지) · `threshold_profile{pass,review}`. 검증기 `scripts/gallery_check.py check`가 canon SHA 불일치(몰래 재생성)와 rejected 해시의 refplan 재투입을 항상 error로 잡고, 그 외는 warning 모드 기본·`--strict`에서만 차단한다. gallery는 프로젝트 로컬에만 두고 git 커밋에서 제외하며, 임베딩은 저장하지 않고 검사 시 계산한다.
- **`face_gate.py` v2:** `--gallery` 모드에서 canon+golden_anchors 전체와 대조(최고값+앵커 보고), `--expect` 인물별 서로 다른 얼굴에 1:1 배정(DRF-07 탐지), 3밴드 판정(≥0.363 pass / 0.30–0.363 review 육안 큐 / <0.30 fail), 컷별 `face_visible: required|optional|absent`, `--video` 프레임 샘플링(시작·중간·끝+씬 컷, 최저·중앙값·드리프트 기울기). 결과는 프로젝트 `face-qa.json`에 누적하고 take-reviewer가 시청 전 점검표로 읽는다(기계 목록 → 사람 확정, 자동 결함 등록 금지). 비실사 화풍은 direction-brief 화풍 축으로 감지해 `unmeasured`로 끈다. warning 모드 기본, 차단 승격은 `--strict`·`gate_strict` 시범 후 재판단.
- **앵커 전달 영수증:** 생성 로그에 `anchor_delivered{chr,sha256,slot}` 또는 `anchor_failed{chr,reason,override?}`를 필수 기록한다. 반복 인물의 앵커 전달 실패는 중단·보고 분기(재업로드 재시도 / 사용자가 "앵커 없이 진행"을 명시 선택하면 override 기록 후 진행) — 무음 진행 금지. 검사는 `gallery_check.py receipts`.

### 4.4 7대 캐릭터 드리프트 진단 코드 (`DRF-01`~`DRF-07`)

| 코드 | 유형 | 메커니즘 | 즉시 교정 대상 |
|---|---|---|---|
| `DRF-01` | 프롬프트 의역 (`prompt_rewording`) | 컷마다 묘사 변형으로 리샘플링 | `## anchor` 원문 verbatim 복원 (`L33`) |
| `DRF-02` | 조명 급변 (`lighting_shift`) | 키라이트 방향·경도·색온도 변화로 얼굴 왜곡 | 씬 조명 블록 고정; 해당 조명용 중간 레퍼런스 생성 |
| `DRF-03` | 극단 각도 (`angle_extreme`) | 정면 앵커만으로 측면/후면 생성 시 턱선·귀 임의 발명 | 해당 각도의 개별 Turnaround 파일 추가 |
| `DRF-04` | 의상 드리프트 (`wardrobe_drift`) | 모호한 의상 묘사로 소재·여밈 변형 | 불변 의상 텍스트 + `DES-49` 충돌 패널 제외 |
| `DRF-05` | 연령 회귀 (`age_regression`) | 연령·피부 질감 미고정으로 젊고 매끈한 평균 얼굴 회귀 | 숫자 연령 범위 + 피부 질감/주름 앵커 명시 |
| `DRF-06` | 특징점 소실 (`mark_decay`) | 풀샷/장시간 시퀀스에서 흉터·점·안경 증발 | 위치·크기 수치 명시 + 클로즈업 Detail Plate 결합 |
| `DRF-07` | 다인 혼합 (`multi_actor_bleed`) | 단일 프레임 다인 배치 시 얼굴 특징 혼합 | 컷 분리 또는 `DES-45` 슬롯 분리(`@image1` vs `@image2`) + 좌/우 공간 분리 |

### 4.5 `take-repair.md` 통합 수리 계약 (오디오 + 시각 단일 정본)

기존 `video-postproduction-skills/references/take-repair.md`(오디오 1단어 수리)에 **§5 시각·얼굴 국소 수리 vs 시간축 안정화 vs 재생성 결정 트리**를 통합한다.

| 관찰 증상 | 판정 | 실행 경로 |
|---|---|---|
| 동일 인물 확실; 국소 블러·압축 열화·경미한 워핑만 존재 | **`REPAIR`** | **원본 해상도에서 얼굴 영역만 페더 마스크로 보수적 복원 → 업스케일은 항상 마지막**(배경/얼굴 분리) |
| 시퀀스 중 소수 프레임(2~5프레임)만 깨짐 | **`LOCAL_REPAIR`** | 해당 윈도우만 국소 복원/보간 후 인접 프레임 블렌드 |
| 각 프레임은 선명하나 재생 시 미세 떨림(플리커) | **`TEMPORAL_FIX`** | 단일 프레임 복원 금지(악화됨). Face ID 트래킹 + 프레임 간 설정 고정 + 시간축 안정화(`deflicker_clip`) |
| 다른 사람으로 변형, 골격 붕괴, `DRF-07` 다인 혼합, 특징점 완전 소실 | **`REGENERATE`** | 복원 금지. `DRF-01`~`07` 원인 진단 + 원인 레이어 역추적 후 잠긴 `canon`/`golden_anchors`에서 재생성(`max_retry=2` 준수) |

---

## 5. 설계 모듈 C — 근거 기반 역분석, 리메이크 폴백 & 세로 숏폼 16종 레이아웃 어휘

### 5.1 3계층 진술 분리 및 PTS 컨택트 시트 (`concept-benchmark` + `scripts/video_contact_sheet.py`)

- **3계층 태그 의무화:** 레퍼런스 영상 분해 시 모든 항목에 **`[OBS]`**(열람 프레임 번호·PTS `#0042 @ 00:01.75` 또는 청취 오디오 사실), **`[INF]`**(유추 화각/조명 추정), **`[CRE]`**(우리 작품을 위한 창작 대안)을 구분 표기한다.
- **`scripts/video_contact_sheet.py` 신설:** `ffmpeg` + `ffprobe` + `Pillow`로 입력 영상의 PTS·프레임 번호가 각인된 배치 컨택트 시트 PNG + `manifest.json`을 새 빈 출력 디렉터리에 생성(기존 파일 덮어쓰기 차단, 외부 유료 API 미사용).
- **정직한 커버리지 헤더:** `전체 길이 / 확인 프레임 수 / 미확인 구간 / 오디오 청취 여부` 명시, 미확인 항목은 `unknown` 표기.

### 5.2 레퍼런스 리메이크 오디오 분리 및 안전 차단 폴백 (`production-supervisor` 보강)

`[2026-12-11] #11(@leaf_sanren)`의 실전 우회 패턴을 모델 중립 규율로 정리한다:
- **오디오 분리→생성→재합성:** 기존 영상 기반 스타일 변환/리메이크 시 원본 오디오가 있으면 먼저 `ffmpeg`로 오디오 트랙을 분리하고, 무음 영상으로 스타일/비주얼 편집을 수행한 뒤 후반에서 오디오를 재합성한다(음성 변질·립싱크 붕괴 방지).
- **실존 인물 유사 차단(Provider Safety Block) 폴백:** 실존 인물과 유사하다는 이유로 I2V/R2V 생성이 거부될 경우, `max_retry`를 소진하지 말고 ① 호스트의 **편집 모드(video_edit) 스타일 치환**으로 우회하거나 ② 텍스트 캐스트 락 + 추상화/오리지널 캐릭터 재캐스팅으로 전환한다(타인 초상권·원작자 표기·권리 게이트 필수 준수).

### 5.3 세로 숏폼 16종 표준 레이아웃 어휘 (`references/vertical-layout-vocabulary.yaml` 신설)

정보·해설·광고·브랜디드·리믹스형 `9:16` 숏폼(`R-REMIX-SHORTS`, `R-BRANDED-SHORTS-EDIT`, `R-LONG-TO-SHORTS`, `R-CODE-MOTION`, `O-AD`) 전용 4대 그룹 × 16종 어휘 + `DES-62` 세이프존 매핑을 정의한다.

1. **분할형 (Split):** `split_top_bottom_50_50`, `split_top_bottom_65_35`, `split_left_right_before_after`, `split_top_bottom_before_after`
2. **오버레이·리액션형 (PiP/Reaction):** `pip_corner_face`, `green_screen_cutout`, `reaction_inset_card`, `floating_evidence_inset`
3. **리프레임·다중 소스형 (Reframe/Grid):** `auto_reframe_16x9_to_9x16`, `blurred_pillar_16x9`, `triple_stack_progression`, `quad_grid_montage`
4. **타이포·정보 강조형 (Typography/UI-Safe):** `headline_band_center_media`, `full_bleed_safe_caption`, `product_hero_spec_card`, `chapter_progress_bar`

- **드라마 충돌 방지 규칙:** `R-LIVE`·`R-HYBRID` 서사 드라마 경로(`DES-18` `letterbox_16x9`)에는 자동 주입하지 않는다.

---

## 6. 파일별 변경 계획 및 구현 로드맵

| 배치 | 대상 파일 | 유형 | 반영 내용 |
|---|---|---|---|
| **B1 (정본·카탈로그)** | `video-preproduction-skills/docs/design/63-previs-pill-character-drift-and-reverse-analysis.md` | **신규** | 이 설계 문서 (`DES-63`, 구현 완료 후 `active` 승격 및 `STATUS.md` 갱신) |
| **B1** | `references/camera-move-catalog.yaml` | **신규** | 6대 패밀리 모델 중립 카메라 무브먼트 카탈로그(초기 핵심 36종) |
| **B1** | `references/vertical-layout-vocabulary.yaml` | **신규** | 4대 그룹 16종 세로 숏폼 레이아웃 어휘 + `DES-62` 세이프존 매핑 |
| **B1** | `references/backend-registry.yaml` + `references/motion-infographic-backlog-triage.md` | **수정** | `voicestudio` 제외 사유(`AGPL-3.0`/로컬 제약) 기록 + `MG-14b`(단일 이미지→3D 리라이팅 배경 재사용) 백로그 등록 |
| **B2 (프리비즈 코드)** | `video-preproduction-skills/scripts/previs_v2v/threejs/scene.js` + `frame_script.py` | **수정** | `standin_mode: pin | pill | mannequin | empty_set`, 인물별 색 페어·단색 소품 라벨·무채색 세트 가드 (`mannequin` 단독 호출 하위 호환 유지) |
| **B2** | `video-preproduction-skills/scripts/previs_v2v/planner.py` + `bundle.py` + `gen_sidecar.py` | **수정** | `M1`–`M2`→`pin`/`pill` 자동 추천(`hand_prop`/`pose` 시 `mannequin` 예외 가드), 비디오 미지원 시 `sketch_sheet` + `PV-SKETCH-DRIFT`, **`BN11`**(기존 `BN09`/`BN10` 보존, `ffmpeg`+`Pillow` 3프레임 무동작 검출), 3대 실사 치환 가드 |
| **B3 (린트·캐릭터·방추카·수리)** | `video-preproduction-skills/scripts/prompt_lint.py` | **수정** | `L31`(동상어)·`L32`(CU/ECU 하체 모순)·`L33`(동일 언어 `#anchor` 의역) 추가 (기본 `warning` + 오탐 가드) |
| **B3** | `video-preproduction-skills/character-designer/SKILL.md`, `production-designer/SKILL.md`, `assets/CHR-template.md` | **수정** | 주체별 앵커(인물·제품·무인 공간), Canon 불변, 개별 Turnaround, Detail Plates, `LOCKED`/`FREE`, Lighting Stress Test, 선택 `gallery.json`·듀얼 룩 PK |
| **B3** | `video-production-skills/production-supervisor/SKILL.md`, `take-reviewer/SKILL.md`, `continuity-reviewer/SKILL.md`, `video-postproduction-skills/references/take-repair.md` | **수정** | 가챠 방지 4대 규율(레이어 역추적·`max_retry=2`·AI/후반 역할 분리), 리메이크 오디오 분리/안전 차단 폴백, `DRF-01`~`07` 진단표 + `take-repair.md` §5 시각 수리 통합 |
| **B4 (역분석·브릿지)** | `scripts/video_contact_sheet.py` | **신규** | `ffmpeg`+`ffprobe`+`Pillow` 기반 프레임번호+PTS 컨택트 시트 + `manifest.json` 생성기 |
| **B4** | `video-preproduction-skills/concept-benchmark/SKILL.md`, `scripts/stage_bridge.py`, `scripts/genre_crosswalk.py`, `SKILL.md` | **수정** | `[OBS]`/`[INF]`/`[CRE]` 분리, `stage_bridge.py` `S0` `exit_gates`(`Direction Brief Lock`) 및 P0 조건부 명령 노출, `genre_context.vertical_layout_vocab` 분기(드라마 제외), `S0b` 프리프로덕션 전 집중 기획 질문(7대 축 + 참고 레퍼런스 필수 확인) 및 오케스트레이터 인덱스 연결 |
| **B5 (테스트·QA)** | `tests/test_des63_auto_triggers.py`, `tests/test_video_contact_sheet.py`, `qa/gates.toml`, `STATUS.md` | **신규/수정** | 심플 시나리오 4종·`standin_mode`·`BN11`·`L31`~`L33` 오탐 테스트 + `qa/run_gates.py --full` |

---

## 7. 테스트 및 검증 계획

1. **Three.js `standin_mode` & `BN11` 테스트:**
   - `pin`, `pill`, `mannequin`, `empty_set` 4모드 렌더 및 `spatial_spec.project` 대비 3% 오차 이내 투영 일치 확인.
   - 정지 플레이트 MP4 → `BN11` 차단, 이동 플레이트 MP4 → `BN11` 통과, 기존 `BN09`(`extras v2`)·`BN10`(`M4 BONEDRY`) 무손상 확인.
2. **심플 시나리오 자동 트리거 4종 (`tests/test_des63_auto_triggers.py`):**
   - `M1` 궤도 카메라 컷 → 플래너가 `standin_mode="pin"` 자동 선택.
   - `M2` 컷 + `hand_prop="cup"` → 플래너가 `standin_mode="mannequin"` 유지(예외 가드 검증).
   - 비디오 참조 미지원 모델 → `delivery_mode="sketch_sheet"` + `PV-SKETCH-DRIFT` 경고 기록.
   - `9:16` 리믹스 쇼츠 → `vertical_layout_vocab` 활성화 / `9:16` 드라마 쇼츠(`R-LIVE`) → `vertical_layout_vocab` 미주입(충돌 방지 검증).
3. **`prompt_lint.py` `L31`~`L33` 정확도·오탐 테스트:**
   - `"completely still"` → `L31` warning / 짧은 서스펜스 표현 → 미탐지.
   - `CU` 샷 `Action`에 `"steps forward"` → `L32` warning / `WS` 샷 또는 배경 인물 → 미탐지.
   - 동일 언어 `#anchor` 변형 → `L33` warning / 미등록 언어 → `unverified` 생략.
4. **카탈로그 & 컨택트 시트 테스트:**
   - `camera-move-catalog.yaml`·`vertical-layout-vocabulary.yaml` 스키마·중복 ID 0건 검증.
   - `video_contact_sheet.py` 합성 2초 MP4 실행 → PNG·PTS 라벨·`manifest.json` 생성 및 비어 있지 않은 폴더 덮어쓰기 차단 확인.
5. **표준 게이트:** `python3 qa/run_gates.py --quick` 및 최종 `python3 qa/run_gates.py --full` 100% 통과.

---

## 8. 위험 요소 및 완화

| 위험 | 완화 방안 |
|---|---|
| 기존 `DES-50` 마네킹 투영 테스트 깨짐 | `scene.js` 단독 호출 기본값은 `mannequin` 유지, `pin`/`pill`은 `planner.py`가 명시 지정. |
| `L31`~`L33` 오탐으로 정상 컷 차단 | 3종 모두 `warning`으로 도입하고 스코프(`CU`/`ECU`, 동일 언어 `#anchor`)를 엄격히 제한. |
| 드라마 9:16 쇼츠에 정보형 분할 레이아웃이 섞임 | `vertical_layout_vocab` 활성 조건을 정보/광고/편집/리믹스 route로 화이트리스트 제한(`R-LIVE`/`R-HYBRID` 제외). |
| `max_retry=2`가 정상적인 탐색 작업까지 과도하게 끊음 | 동일 컷의 **실패 재시도**에만 적용하며, 사용자가 의도적으로 방향 변경(신규 크리에이티브 탐색)을 요청한 경우는 카운트를 리셋한다. |
| 프리프로덕션 전 집중 질문이 완성 기획서 보유·자막 단독·`"알아서"` 요청까지 막음 | 완성 기획서·대본이 이미 있거나 자막 단독(`R-CAPTION-ONLY`)·작업 재개·`"알아서"` 명시 시에는 질문을 생략/축소하며, 방향이 확립된 뒤(P0~QAF)에는 되묻지 않고 논스톱 진행한다. |
| 외부 오픈소스 코드 직복사 및 호스트 종속 오염 | MIT/CC-BY-4.0 개념과 아키텍처만 `video-skills` 자체 스키마로 재설계하며 외부 코드·호스트 클라이언트(`Tein`, `Muse4AI`, `ChatCut`)는 제외한다. |

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-15 | (신규) → `draft` | legacy(소급) | 최초 작성 커밋 2b4a8ac | DES-75 §2.4 소급 기록 |
| 2026-12-17 | `draft` → `review` | legacy(소급) | 설계·구현 정합 확인 | DES-75 §2.4 소급 기록 |
| 2026-12-19 | `review` → `approved` | user | 사용자 지시 "남은 작업들을 전부 진행하자"(2026-12-19, 기존 구현 문서 상태·승인 기록 소급 정비) | DES-75 §2.4 소급 |
| 2026-12-17 | `approved` → `active` | legacy(근거 커밋) | 구현 커밋 e14e4e1 및 회귀 테스트 확인 | DES-75 §2.4 소급 기록 |
