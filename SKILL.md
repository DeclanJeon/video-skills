---
name: video-skills
description: "Use when video preproduction, production, postproduction, still-only assembly, combined or nonstop final-video work is requested, including 영상 제작, 기획, 각본, 콘티, 영상 프롬프트, 생성, 스틸 영상, 편집, 후반작업, 자막·음향·색보정, 제작 재개, or 최종 영상까지. Also use for video-related equipment requests; not standalone images, websites, or social publishing."
---
# Video skills — 영상 제작 오케스트레이터

요구사항을 읽고 요청한 종료점까지 실제 단계 지침·검사·도구로 이어 진행하는 공용 진입점이다. 이 디렉터리의 현재 부서 스킬과 실행 계약이 정본이다. 전역 등록본에 별도 복사한 절차나 과거 QA 기록의 패키지 상태로 현재 단계를 판단하지 않는다.

## 프리 완결 게이트 (DES-36) — 5줄 체크리스트

1. **프로덕션은 프리프로덕션이 전부 끝나야 시작한다.** 판정은 `video-preproduction-skills/scripts/cp2/stage_gate.py`(가장 낮은 미충족 게이트)가 하며, 파일이 일부만 있어도 앞 단계가 비면 그 단계가 현재 단계다([설계](video-preproduction-skills/docs/design/36-preproduction-completeness-contract.md)).
2. 부족하면 `python3 scripts/stage_bridge.py --project <ROOT> --plan --json`(읽기 전용)으로 보충 계획을 받아, 요청 범위가 종합이면 **빠진 단계를 순서대로 보충**한다. 유효한 산출물은 재사용하고, 단계마다 "계속할까요?"는 묻지 않는다. 멈추는 경우는 소재 부재·권리/안전 차단·유료 승인뿐이다.
3. 단계 완료는 산출물 + 원장 등록 + QAR 판정(`pass`/`pass_with_residual`)이다. 명령 성공(`--advance`)이나 파일 존재만으로 통과시키지 않는다. 연재·세계 규칙 작품은 QA1 전에 `python3 video-preproduction-skills/scripts/story_logic.py check <ROOT> --stage lite`(QA-LOGIC, [DES-69](video-preproduction-skills/docs/design/69-story-logic-gate-contract.md))가 일관성 렌즈의 증거다. 프리 마감에는 **`ANIM`**(`06_animatic/vNN/` 가편집본 빌드 + 컷별 4축 검수 `story_flow`/`rhythm`/`emotion_fit`/`legibility`) → **`QA-A`**(`QAR-A`)가 있어 `python3 video-preproduction-skills/scripts/animatic_review.py verify --project <ROOT> --json`이 0이 아니면 `pre_complete`가 거짓이다([DES-64](video-preproduction-skills/docs/design/64-animatic-review-gate-contract.md)).
4. 등록·진입은 스크립트가 막는다: `ledger.py register`(앞 단계 미완이면 `blocked_by`로 거부), `project_pre_to_pro.py`(프리 미완결이면 `pre_incomplete`로 거부), `project_pro_to_post.py`(프로덕션→포스트 인계 투영). 브릿지를 호출하지 않아도 동일하다([하네스 어댑터](references/harness-adapters.md)).
5. 프리가 끝나면 생성 전에 `python3 scripts/credit_estimate.py report`로 **예상 크레딧을 사용자에게 알리고**, 사용자가 승인하면(`approve`, 원문 기록) 한도 없이 진행한다. 단가를 모르면 `unknown`과 사유를 알리고 2선택지(1컷 시험 후 확인 권장 / 미상 감수 전체 진행)를 제시해 `acknowledged_unknown`으로 기록한다. 고지는 보고서 `summary_lines`(크레딧 2줄+시간 추정 1줄, 시간은 `approval_basis` 해시 밖 별도 `time_estimate` 블록이며 승인 차단 조건이 아님)와 승인 식별자를 숫자 재계산·의역 없이 원문 인용하고, 잔액 4상태(sufficient/tight/exceeds/balance_unknown)를 함께 알린다. 잔액만 바뀌면 재승인 불필요(basis 해시 바인딩), known→unknown·잔액 악화 전환만 재고지한다. 권리·게시는 별도 게이트다.

## 접수와 라우팅

사용자가 "어떻게 요청해야 하나"를 물으면 [프롬프트 가이드](prompt-guides/README.md)의 결과 유형별 요청 카드를 안내한다(예시 문장은 `prompt-guides/verify.py`로 라우터와 대조된다).

새 환경이나 첫 실행 시에는 먼저 `python3 scripts/preflight.py --mode core --json` 및 [필수 소프트웨어 사전 점검](references/prerequisites.md)으로 `python3`, `ffmpeg`(`libx264` 포함)/`ffprobe`, `Pillow`, 한글 폰트 및 경로별 필수 도구(`flucto`, `openai-whisper`) 유무를 확인한다. 누락된 도구가 있으면 공식 링크·설치 안내를 제시해 설치를 권유한 뒤 진행한다.
YouTube 납품용 썸네일(쇼츠 `9:16` / 롱폼 `16:9`) 설계·해상도·안전영역·2MB 용량 규격과 장르별 아키타입·`168×94` 모바일 QA는 [YouTube 썸네일 제작 설계 규격](references/youtube-thumbnail-spec.md) 및 [DES-29](video-preproduction-skills/docs/design/29-thumbnail-corpus-and-archetype-contract.md)을 따른다.
정보·데이터 해설·다큐·에세이형 롱폼/쇼츠의 30fps 모션그래픽, 증거 B-roll 무가림 인셋, 반-메트로놈 리듬 곡선, 모션↔마이크로 SFX 결합 및 정본 자막 강제정렬 규칙은 [모션그래픽·B-roll 무가림·QA 규칙](references/motion-graphics-and-broll-qa.md) 및 [DES-30](video-preproduction-skills/docs/design/30-rhythm-dual-format-and-motion-sfx-contract.md)을 따른다.
내러티브 드라마·스토리 숏폼/롱폼의 컷 리듬(`ASL <= 3.2s`, `<2.5s >= 35%`), 샷 스케일(`WS <= 30%`, `CU/MCU/ECU >= 35%`), 1컷 1발화 SRS 및 컷 전환 오버랩 기준은 [DES-31](video-preproduction-skills/docs/design/31-narrative-drama-rhythm-contract.md)을 따른다.
AI 1인칭 숙련 POV(`O-POV-MASTERY`) 및 반-광고(`O-ANTI-AD`) 3.5~6.0초 마이크로 사이클·장갑/도구 우선·`pov_mastery` 리듬 린트·무음악 폴리·내부자 자막·반-보정 썸네일 계약은 [DES-32](video-preproduction-skills/docs/design/32-ai-pov-mastery-and-anti-ad-contract.md)를 따른다.
시대·역사·인물 수묵/그림동화 I2V 스토리텔링(`O-HIST-STORYBOOK`)의 90% 저채도+4색 포인트, 인카메라 심리스 전환, 지연 제목 공개, 5.0~6.2음절/초 완속 호흡, 고증·문자 가드는 [DES-33](video-preproduction-skills/docs/design/33-historical-storybook-i2v-contract.md)을 따른다.

**단계 브릿지(Stage Bridge) 의무 실행.** 모든 단계 진입·전환(`S0`→`P0`..`P7`→`QAF`) 직전에 `python3 scripts/stage_bridge.py --project <ROOT> --json`(신규 요청은 `--stage S0`)을 실행해 현재 단계, 필수 부서 `SKILL.md`·설계 문서(`mandatory_read_skills`), 필수 검사 명령(`mandatory_commands`), 종료 게이트(`exit_gates`) 및 금지 우회(`forbidden_shortcuts`)를 확인하고 그대로 브릿지한다. 임의로 단계 도구나 게이트를 건너뛰지 않는다. 출력의 `stage_gap`(지정 단계가 감지 단계보다 앞섬)은 종료 코드 0이어도 통과가 아니며, 빠진 산출물을 먼저 만들거나 원장에 기록된 사용자/감독 결정이 있어야 진행한다.

**S0 장르 판정(모든 제작 요청의 첫 단계).** 경로를 고르기 전에 요청에서 장르·매체·플랫폼·길이를 판정한다: `python3 video-preproduction-skills/scripts/genre_profile.py "<요청 문장>" --json`. 출력의 `route`가 아래 표의 어느 행으로 갈지 정한다. `question`이 있으면(매체·경로가 갈리거나 동화·신화·그림동화 계열에서 화풍·기법이 미지정인 경우 등) 프리프로덕션 진입 단계에서 그 선택지를 사용자에게 먼저 묻고, 선택이 확정되면 그 이후 프리→프로→포스트는 논스톱으로 진행한다. `question`이 없으면 `assumptions`를 한 줄로 알린 뒤 진행한다. `overlays`·`emphasis`는 감독 콜시트로 넘긴다. 출력의 `delivery`(`delivery_aspect`·`vertical_mode`)는 세로 납품 방식이며 [DES-18 §5.0](video-preproduction-skills/docs/design/18-genre-profile-and-routing.md)을 따른다. 드라마 쇼츠·숏폼의 `letterbox_16x9` 가정은 `assumptions`로 사용자에게 알린다. 단일 산출물 직행 요청은 판정만 하고 묻지 않는다. 설계 정본: [DES-18](video-preproduction-skills/docs/design/18-genre-profile-and-routing.md). 광고(`format=cf`)는 `genre_profile.py`가 `O-AD` 오버레이와 `ad_archetypes` 후보를 내고, 감독은 P1에서 `ad_blueprint.json`을 확정한다. 광고에는 드라마 리듬(DES-31)을 적용하지 않고 `ad_lint.py`를 쓴다: [DES-40](video-preproduction-skills/docs/design/40-ad-blueprint-contract.md).

**S0b 프리프로덕션 진입 전 집중 기획 인터뷰 및 선택지 제시(카탈로그 11대분류·139소분류·28화풍·24연출모듈 기반, [DES-63](video-preproduction-skills/docs/design/63-previs-pill-character-drift-and-reverse-analysis.md) §2.1).** 요청이 들어오면 S0 직후 `python3 video-preproduction-skills/scripts/suggest_cards.py "<요청 문장>" --json`과 필요 시 `python3 scripts/catalog_menu.py --match "<요청 문장>" --json`(정본: [genre-master-catalog.xlsx](references/genre-master-catalog.xlsx) → [genre-catalog.json](references/genre-catalog.json))을 실행한다. 프리프로덕션(P0/P1)에 들어가기 전에 대충 추측해서 시작하지 않고, 스킬이 사용자가 만들고 싶은 영상의 방향을 정확히 이해할 때까지 **7대 기획 질문 축**(① 목적·플랫폼·타깃 ② **참고할 레퍼런스 영상/링크/분위기 유무** — 있으면 카메라·리듬만 차용 / 세로 레이아웃·자막 틀까지 차용 / `[OBS]/[INF]/[CRE]` 역분석 리포트 먼저 확인 중 선택 ③ 포맷·장르·화풍 ④ 핵심 주체·스토리·메시지 ⑤ 길이·호흡·카메라 무드 ⑥ 사운드·대사·자막 크기 ⑦ 제약·금지사항·종료점)을 선택지 형태로 충분히 질문해 **감독 브리프 7줄 요약표(Direction Brief Lock)**로 확립한다(모호한 축이 남으면 방향이 선명해질 때까지 추가 확인 라운드 진행; 단 내부 기술 파라미터 `standin_mode`/`L31~L33`/`BN11`/`DRF`는 묻지 않고 상태 기반 자동 실행). **일단 방향이 확립되어 프리프로덕션에 진입한 이후(S0c → 프리 → 프로 → 포스트)에는 단계마다 묻지 않고 논스톱으로 진행**한다.
- `mode: noop` → 이미 소재·장르·화풍·연출이 모두 명확하거나 자막 단독(`R-CAPTION-ONLY`)·기존 작업 재개 경로다. `question`과 미확인 핵심 축이 없으면 묻지 않고 바로 S0c 이후를 논스톱 진행한다(소재만 있는 리믹스·브랜디드·코드모션 신규 요청은 참고 레퍼런스·레이아웃 방향을 7대 축으로 확인).
- `mode: device`(소재·대분류는 있으나 화풍·연출 구조가 없음) → `catalog_menu.py --category <대분류>` 및 `cards` 3장의 연출 방향(28종 화풍·24종 연출모듈 포함)과 미지정 화면비·길이·**자막 크기(`작게 64px / 보통 80px / 크게 96px / 특대 112px`, `build_ass.py --size-preset`)**를 **선택지로 사용자에게 제시해 고르게 한다**(사용자가 "알아서/임의로 해줘"라고 명시한 경우에만 `fallback` 1순위로 진행).
- `mode: suggest`(소재·장르 단서 없음) → `catalog_menu.py --categories`(11개 대분류) 또는 `suggest_cards.py`의 `cards` 후보(호스트 분류기가 설정돼 있으면 `jev_family_payload`→`jev_payload`→`decide` 활용)를 **선택지로 사용자에게 먼저 제시해 대분류 → 소분류·화풍 → 공통 옵션(화면비·길이·자막 크기·종료점)을 확정한 뒤** 제작을 시작한다(사용자가 "알아서/추천대로 바로 만들어줘"라고 명시한 경우에만 `fallback` 1순위로 진행).
- **기획 단계 리스크·점멸 안전(DES-74).** 요청의 장르·키워드로 `python3 video-preproduction-skills/scripts/brief_risk_check.py --project <ROOT> --prefill`가 미리 채운 범주(항상 `unknown`, 사용자 질문은 최대 2개)를 BRF `## risk` 원장에 옮기고, 설계 단계에서는 `python3 scripts/flash_safety_check.py --design --project <ROOT>`, 최종본은 `--video <MASTER_MP4>`로 번쩍임 후보를 점검한다. 점멸 기준값은 원문 확인 전까지 `unverified`라 경고만 내며 의학적 안전을 보장하지 않는다([DES-74](video-preproduction-skills/docs/design/74-flash-safety-and-early-risk-register.md)).
- **이야기 선택(DES-71).** ④ 핵심 주체·스토리·메시지가 미정·소재만·위임이면 `python3 scripts/story_pitch.py`로 피치 카드 2–3장을 보여 주고(대본을 받으면 `story_lint.py` 진단 카드), 선택을 `00_brief/story-pitches.json`과 브리프 ④에 기록한다(폴더 생성 전이면 `--file` 임시 파일로 고르고 S0c 직후 `persist`). 대본 확정 후에는 멈추지 않고 `story_pitch.py summary`로 이야기 요약만 보고한다(상세: [DES-71](video-preproduction-skills/docs/design/71-story-choices-and-orchestrator-bridge.md)).
- **브리프 산출물(`direction-brief.json`, DES-63 §2.1).** 방향 확정은 대화가 아니라 파일이 정본이다. S0c 직후 `<ROOT>/00_brief/direction-brief.json`에 7축을 `{value, source, confidence, evidence, structured}`로 기록한다(`python3 scripts/direction_brief.py init --project <ROOT> --request "<요청>" --genre-profile <genre_profile 출력 파일>`). `source`는 `explicit`(직접 말함)/`choice`(선택지에서 고름)/`delegated`("알아서" 명시 위임)/`assumed`(도구 기본값 — **확정 아님**)/`unset`(미정)이며, `genre_profile.py` axes의 `explicit`만 확정으로 복사하고 `default`/`derived`는 `assumed`로 남긴다. `suggest_cards.py`의 `fallback`/`cards`(`requires_confirmation: true`)는 제안일 뿐이므로 사용자가 고르면 `choice`, 위임하면 `delegated`로 기록하고, 아무 말 없이 채우면 `assumed`가 되어 게이트에 걸린다. 7줄 요약표 승인을 받으면 `approval`(승인 원문·보여준 요약표 전문)을 기록한다. 진입 전 `python3 scripts/direction_brief.py check --project <ROOT> --json`을 실행한다(기본 warning 모드 — 차단 사유는 경고로만 알리고 통과, 차단 승격은 `--strict` 플래그로만; 핵심 3축 ① 목적·플랫폼·타깃 ④ 핵심 주체·스토리·메시지 ⑦ 제약·종료점이 `assumed`/`unset`이면 경고 대상). 브리프 없는 구 프로젝트는 warning으로 통과하고 강제 소급하지 않으며, 방향 변경이 생기는 순간 생성을 요구한다.
- **연재 연속성(DES-17 §9, warning 모드).** 연재 여부는 수동 플래그가 아니라 `episode_structure`(`serial_episode`|`compilation`)에서 파생해 `00_brief/index.json`에 근거와 함께 핀한다(override는 사유 필수). 연재면 `series-bible.json`(CHR/LOC/PRP/WLD 엔티티, 5축 `state_delta`, `{entity, forbidden_state}` 금지 선언, EPQ·복선 원장)이 회차 간 기억의 정본이며, 없으면 경고만 하고 보드에서 초안을 만든다(`scripts/series_bible.py draft`). 근거 없는 상태 번복·최종화 미회수·지식 비대칭 후보는 경고/review 큐로만 드러내고 자동 차단하지 않는다.
- **숙련도 모드(`skill_mode`).** 첫 질문에서 고른다: `beginner`(길 안내 — 한 번에 3문항 이하 일상어 질문, 내부 어휘 노출 금지, 각 질문에 "모르겠음 = 추천으로" 상시 선택지 → 고르면 `delegated` 기록) / `guided`(빠진 축만 질문, 이미 말한 축은 재질문 금지) / `expert`(완성 브리프 파일 직접 편집으로 인터뷰 스킵 — `direction_brief.py template` 제공, 빠진 차단 축만 한 번 짚고 도구·기법 추천을 `tool_recommendations`에 기록). 이후 단계는 브리프를 읽기만 하고, 방향을 바꾸려면 브리프를 먼저 고쳐 `history`에 남긴 뒤 영향 단계만 재검수한다(`direction_brief.py diff`).
- 방향이 확정되면 선택한 소분류·화풍(`visual_aesthetic`)·연출모듈(`device`)을 요청에 반영해 `genre_profile.py`와 `genre_dir.py build`를 돌려 4-레이어 GDK(`genre-cards/*.yaml`)가 13개 부서 `DIR/<부서>.json`에 자동 주입되도록 고정한다(설계 정본: [2026-12-07-composable-genre-directing-system-design.md](docs/superpowers/specs/2026-12-07-composable-genre-directing-system-design.md)).

**S0c 프로젝트 홈(폴더) 확정 — 프로젝트 폴더를 만들기 전에 반드시.** S0 판정이 끝나면 `python3 scripts/project_home.py classify --request "<요청 문장>" --json`으로 버킷을 받고, `python3 scripts/project_home.py create --id <project_id> --request "<요청 문장>"`로 **`<Media_Studio>/<버킷>/<project_id>/`** 를 만든다. 프로젝트를 `Media_Studio` 바로 아래에 만들지 않는다(`_index/`·`_taxonomy/`는 예외).
- `action: new_bucket`(처음 나온 장르)이면 출력의 `proposal`을 그대로 `python3 scripts/project_home.py add-bucket --id <proposal.id> --label "<proposal.label>" --number <proposal.number>`로 등록한 뒤 `create`를 다시 부른다. 폴더를 손으로 만들지 않는다. 등록은 같은 루트의 `_taxonomy/folder-taxonomy.json`에 남아 다음 요청부터 그 장르가 같은 폴더로 간다.
- S0 판정이 기본 형식(`web_drama`·`short_drama`)만 내서 장르 이름을 못 붙였는데 요청에는 장르가 분명하면, 감독이 이름을 정해 `--genre <slug>`(예: `asmr_visual`)를 붙여 다시 분류한다. 그래야 그 장르가 새 버킷으로 등록되고 다음부터 같은 곳으로 간다.
- `action: no_project`(자막만 요청 등)이면 프로젝트를 만들지 않는다.
- 기존 프로젝트를 이어받았으면 `python3 scripts/project_home.py check --project <ROOT> --request "<요청 문장>"`으로 제자리에 있는지 확인한다. `misplaced`면 옮길 목적지를 보고하고, 사용자가 승인하면 옮긴 뒤 절대경로를 치환한다.
- 버킷 번호·규칙표는 [references/folder-taxonomy.json](references/folder-taxonomy.json)이 정본이고, 계약은 [DES-42-HOME](video-preproduction-skills/docs/design/42-project-home-and-genre-buckets.md)다. 버킷 이름을 바꾸거나 번호를 손으로 고치지 않는다.

**연출 컴파일·격차 진단 (DES-65/66/67).** S0b 방향 확정 후 프리프로덕션(P0/P1) 진입 전에 대본·비트가 있으면 `python3 video-preproduction-skills/scripts/directing_compiler.py plan`(장르 프로파일 선택·비트 추출·`qa_questions`)을 실행하고, `ready:false`이면 감독 질문 답을 받아 재실행한다. 계획은 `02_bible/DIRECTING_PLAN.json`(`DPLAN@v1`)으로 두고 `python3 video-preproduction-skills/scripts/directing_compiler.py check --plan 02_bible/DIRECTING_PLAN.json --json`(DC-01..09)으로 검증하며, 보드 작성 전 `python3 video-preproduction-skills/scripts/plan_check.py --project <ROOT> --plan 02_bible/DIRECTING_PLAN.json`로 원장 핀·`sha256`·헤더 핀·컷 수·런타임을 대조한다. 13개 부서는 `DIRECTING_PLAN.json`의 `dept_packets`와 DES-67 §2.4 판단 체크리스트를 소비한다([DES-66](video-preproduction-skills/docs/design/66-script-to-directing-compiler.md)).
- **측정 도구 위치와 용도:** 루트 공용 `scripts/reverse_analyze.py`(영상 프레임·리듬·색·모션·오디오·ASR 역분석 JSON `reverse-analysis-v1`, `review-check`는 L3 리뷰 커버리지·신뢰도 표기·§11 기준선 검증), `scripts/corpus_compare.py`(수상작 코퍼스 vs 자사 분포의 median·사분위·밴드 이탈 `gap-report-v1`/`GAP-REPORT.md`), `scripts/quality_gap.py`(프로파일 밴드 대비 `quality-gap-v1`·`DQP-01..09` findings·waiver 검사, `report`는 `GAP-REPORT.md` DQP 블록 병합). 수상작 역분석·리뷰는 `video-preproduction-skills/concept-benchmark/SKILL.md`와 `references/reverse-review-template.md`, 설계는 [DES-65](video-preproduction-skills/docs/design/65-awarded-corpus-frame-reverse-analysis.md)·[DES-67](video-preproduction-skills/docs/design/67-directing-quality-benchmark-and-gap-gate.md)를 따른다.
- **P3/ANIM/QA4 findings 처리:** P3와 보드 작성 전에는 `directing_compiler.py check`·`plan_check.py` 결과를 반영하고, P3/ANIM/QA4에서 `python3 scripts/quality_gap.py check`의 `DQP-*` findings를 검토한다(ANIM은 `quality_gap.py check --mode animatic`, 최종·프록시는 `reverse_analyze.py` 후 `quality_gap.py check`). 기본 `gate_strict=false`에서는 warning으로 기록하고, QA4에서 `production-qa`가 승격을 권고하면 감독이 `ledger.json` 최상위 `gate_strict: true`를 기록한다. `stage_bridge.py`의 `strict_gate_commands`는 `gate_strict=true`일 때만 실행된다. `gate_strict=true`에서는 소유 산출물 부재가 **fail-closed(차단)**다: P2는 `DPLAN` 부재 시 차단, P3(`DPLAN`)·ANIM(`animatic-analysis.json`·프로파일)·QA4(`DPLAN`·분석 디렉터리) strict 명령은 산출물이 없으면 `failed(artifact absent)`로 단계 완료를 막는다. 예외는 P1뿐이다(`DPLAN`은 P2 소유이므로 `skipped`). `gate_strict=false`/키 없음이면 모두 `skipped(gate_strict=false)`다.

| `route` | 아래 표의 행 |
|---|---|
| `R-REMIX-SHORTS` | 소재 없는 유튜브 짜집기 쇼츠 |
| `R-CAPTION-ONLY` | 완성 영상 + 자막만 (제작 아님) |
| `R-BRANDED-SHORTS-EDIT` | 사용자 소유 기존 클립의 브랜디드 쇼츠 재편집 (포스트 직행) |
| `R-LONG-TO-SHORTS` | 사용자 권리 확인된 기존 롱폼 → 하이라이트 쇼츠 클리핑 (`DES-42`) |
| `R-DUB-LOCALIZE` | 기존 영상의 번역·더빙·로컬라이제이션 (`DES-43`) |
| `R-CODE-MOTION` | 코드 기반 2D 모션그래픽 롱폼/쇼츠 (`Remotion`·프로시저럴 엔진 + 롱폼 인물 브리지) |
| `R-ANIMATIC` | 무성 애니매틱 / 스틸 애니매틱 |
| `R-HYBRID` | 하이브리드 AI 스토리·드라마 (Tier M) |
| `R-STILLS` · `R-WEBTOON-SHORTS` | 스틸 전용 영상 (웹툰 쇼츠는 선택형 `webtoon-shorts` 경계) |
| `R-LIVE` · `R-MV` · `R-NARRATION` | 프리/프로/포스트 요청 행 — 감독 표준 경로, 오버레이·강조 부서 적용 |
| `R-MOTION-COMIC` · `R-ANIM-2D` · `R-ANIM-3D` | 전용 계약 [DES-25](video-preproduction-skills/docs/design/25-motion-comic-contract.md)·[26](video-preproduction-skills/docs/design/26-anim-2d-contract.md)·[27](video-preproduction-skills/docs/design/27-anim-3d-contract.md)가 `draft`(실행 도구 없음): 감독 표준 경로로 진행하되 계약을 읽고 부서 지시에 반영하며, `medium_gap` 경고를 콜시트에 붙이고 사용자에게 알린다 |

기존 프로젝트·원장·입력과 사용자 종료점·승인 범위를 먼저 확인한다. 이미 답이 있는 질문과 단계별 “계속할까요?”는 반복하지 않는다. 단일 산출물은 필요한 부서만 읽고 요청하지 않은 프로젝트를 만들지 않는다.

| 요청 | 경로와 종료점 |
|---|---|
| 프리프로덕션만 | [감독](video-preproduction-skills/production-director/SKILL.md), 요청한 설계/프롬프트 종료점 |
| 각본·시놉·플롯만 | 감독 → [story-writer](video-preproduction-skills/story-writer/SKILL.md), **종료점 `script`**(브리프 ⑦ `script` 또는 `stage_bridge.py --endpoint script`): QA1에서 대본을 잠그고 멈춘다. 제작 파이프라인 밖의 가벼운 요청이어도 작가 계약·QA는 그대로 적용하고, 영상으로 이어가려면 ⑦을 바꿔 P2부터 재개한다 |
| 이미지 포함 프리프로덕션 | 감독의 실제 기준 이미지·패널·PNG 시트·QA 계약까지. 프롬프트만으로 완료 처리하지 않음 |
| 프로덕션만 | [총괄](video-production-skills/production-supervisor/SKILL.md), 실제 승인 입력 검증부터. 누락은 G0 차단으로 보고하고, `--plan`의 보충 계획과 함께 "보충 후 진행으로 범위를 넓힐까요?"를 한 번 묻는다(동의 전에는 프리를 만들지 않음) |
| 포스트프로덕션만 / 편집·후반 수정 | [포스트 진입점](video-postproduction-skills/SKILL.md) → 후반 총괄. 실제 production Handoff와 IntakeRequest 입력 검증부터, 누락은 정확한 수령 차단으로 보고. 생성이 끝난 뒤의 합성·믹스·자막도 이 경로다. 임시 스크립트로 처리한 산출물은 **비정식**이며 컷별 `native` 클립 영상은 `audio_seam_check.py`, `SND` 큐는 `audio_cue_coverage.py` 결과 없이 완료로 보고하지 않는다([후반 슬롯](references/postproduction-slot.md)) |
| **완성 영상 + 자막만** ("이 영상에 자막 넣어줘", "자막만 입혀줘") | [DES-34](video-preproduction-skills/docs/design/34-caption-only-entry.md) → `caption plan` → `caption render` → `caption check`(ffmpeg+libass, `whisper`는 `transcript_source: asr`일 때만) → 자막 전용 QA. 생산 Handoff·IntakeRequest를 요구하지 않고 `PostState`도 만들지 않는다. 톤 자동 선택 + `style_profile` 명시 지정(명시 우선, 62종 전부 도달) |
| **기존 클립의 브랜디드 쇼츠 재편집** ("이 인터뷰 파일을 브랜드 스타일 쇼츠로 재편집해줘") | `genre_profile.py` route `R-BRANDED-SHORTS-EDIT` → [브랜디드 쇼츠 재편집 계약](video-postproduction-skills/references/branded-shorts-edit.md) + [creator editing playbook](references/creator-editing-playbook.md) + 실행 CLI `python3 scripts/branded_shorts.py` (`analyze-clip` → `prepare-whisperx`[Colab T4 배치] → `extract-refs`[3~5개/12축] → `merge-observations` → `lock`[`style_lock.json`] → `init-pipeline` → `approve-pipeline`[roughcut/storyboard] → `render --mode proxy`[`540×960`] → `patch` → `approve-pipeline`[sound] + `hardware-report` → `render --mode master`[`1080×1920`] → `verify-style` → `export-pack`/`apply-pack --from-longform`). 가짜 production Handoff 금지. 자막만 요청은 `R-CAPTION-ONLY`다 |
| **롱폼 → 하이라이트 쇼츠 클리핑** ("긴 강의/인터뷰에서 하이라이트 쇼츠 여러 개 뽑아줘") | `genre_profile.py` route `R-LONG-TO-SHORTS` → [DES-42](video-preproduction-skills/docs/design/42-longform-to-shorts-route.md) + 실행 CLI `python3 scripts/longform_to_shorts.py` (`analyze` → 사람 승인 `clip_plan.approved.json` → `render` → `package`). 필요 시 `scripts/branded_shorts.py apply-pack --from-longform`으로 브랜드 스타일 쇼츠 재편집 연결 |
| **번역·더빙·로컬라이제이션** ("이 영상을 영어/일본어로 더빙·로컬라이즈해줘") | `genre_profile.py` route `R-DUB-LOCALIZE` → [DES-43](video-preproduction-skills/docs/design/43-dub-localize-route.md) + 실행 CLI `python3 scripts/dub_localize.py` (`validate` → `align` → `mix` → `qa`). `rights_confirmed` + `voice_consent_confirmed` 필수 |
| **소재 없는 유튜브 짜집기 쇼츠** ("핫한 주제로 쇼츠 만들어줘" 등) | [유튜브 짜집기 쇼츠 절차](references/remix-shorts-flucto.md) → `flucto` CLI 수집(기본 30초·사용자 타임라인 우선, 화면 내 출처 미표기) → 자막 크롭 → [자막·템플릿 3축 합성](video-postproduction-skills/caption-direction/SKILL.md) → 시각 QA |
| **코드 기반 2D 모션그래픽 롱폼/쇼츠** ("모션그래픽 롱폼", "리모션 스타일", "데이터 비교 영상" 등) | [코드 모션 파이프라인](references/code-motion-pipeline.md) → `flucto` CLI 리서치 → `STYLE_BIBLE.md` + 10초 스모크 + 5가지 화풍 차별화 → 30fps 렌더 & B-roll 무가림 인셋(+ 롱폼 요청 시 `Ludyte MCP` 캐릭터 SSOT 2~3컷 인물 브리지) → [모션·B-roll QA](references/motion-graphics-and-broll-qa.md) |
| **무성 애니매틱 / 스틸 애니매틱** ("무성 애니매틱", "곤 스타일 애니매틱" 등) | [감독](video-preproduction-skills/production-director/SKILL.md)(P1–P5 패널 이미지·`DES-15` 타이밍/AMB·SFX·QA3 → `ANIM` 가편집본 검수·`QA-A`) → P6 AI 영상 생성 생략 → [포스트 진입점](video-postproduction-skills/SKILL.md)(Pan/Zoom/Hold·음향 합성·QA·로컬 납품) |
| **하이브리드 AI 스토리·드라마 (Tier M)** (핵심 컷 I2V + 서사 컷 스틸 모션) | [DES-16](video-preproduction-skills/docs/design/16-hybrid-still-i2v-contract.md) (`production_tier: "hybrid_still_i2v"`) → 핵심 컷 I2V(총괄) + 서사 컷 `build_hybrid_clips.py` → [포스트 진입점](video-postproduction-skills/SKILL.md) 통합 |
| **성경·신앙 스토리 숏폼의 기획·패키징**(시장 결정, 비트시트, 제목·썸네일·설명) | 이 저장소 범위가 아니다. 정본은 `~/Documents/Projects/Products/04_Skills/Skills-and-Automation/SNS/01_youtube/skills/faith-story-shorts-playbook/SKILL.md`다. 승인된 비트시트·썸네일 시안만 받아 아래 프리프로덕션 감독으로 실행한다 |
| 스틸 전용 영상 (영상 생성 모델 없음) | [인계 계약](references/phase-contract.md) → [포스트 연결 계약](references/postproduction-slot.md) → [포스트 진입점](video-postproduction-skills/SKILL.md) ([스틸 조립 계약](video-postproduction-skills/references/still-only-assembly.md)). `video-production` 생성 단계 건너뜀, 승인 스틸+오디오로 로컬 MP4 조립·QA까지 |
| 프리+프로덕션 | 감독 → [인계 계약](references/phase-contract.md) → 총괄, 요청 범위 내 연속 실행 |
| 최종 영상까지/논스톱 | 프리 → 프로 → [포스트 진입점](video-postproduction-skills/SKILL.md), [포스트 연결 계약](references/postproduction-slot.md)에 따라 현재 QA·로컬 납품까지 |
| 기존 작업 재개/수정 | `stage_bridge.py --project <ROOT> --resume --json` 집계(현재 단계·진행도·다음 한 가지·결정 대기·위험: 제출 불명/손상 JSON/게시 stale/모델 사실 만료)부터. 집계일 뿐 정본이 아니며 판정은 각 게이트가 한다. 프로젝트를 모르면 `--resume --recent`. 승인된 현재 입력·산출물은 재사용하고 영향받는 단계만 재검수 |

종합 영상 제작이고 종료점이 따로 없으면 최종 영상 납품을 목표로 해석한다. 단, 재료 없이 "유튜브 핫한 주제/트렌드로 쇼츠 만들어줘"처럼 외부 영상 수집·짜집기 맥락이면 P1–P6 AI 생성 대신 위 **유튜브 짜집기 쇼츠** 경로를 바로 실행한다. “논스톱”만으로 텍스트 전용/프리만 같은 명시 종료점을 확장하지 않는다. 포스트만 요청한 경우 프리/프로를 처음부터 다시 수행하지 않는다. 현재 포스트가 요구하는 입력이 없으면 임의 Handoff나 승인 상태를 만들지 않고 누락 항목과 준비할 단계를 보고한다.

스틸 전용 영상(`still-only`) 경로는 `video-production` 영상 생성 모델을 건너뛰고 승인된 스틸+오디오만으로 로컬 MP4를 조립한다(외부 참조: `storytelling-with-still-images`). 9:16 정지 일러스트 사연 쇼츠 요청에는 선택형 `webtoon-shorts` 프로필 경계(`community-shorts-stills-pipeline`)를 적용하며, 승인 없는 외부 생성(TTS·이미지·LLM)과 자동 업로드·게시·외부 미러링은 금지한다.

**컷 단위 카메라 락 기법(`render_mode: previs_v2v`).** 새 route가 아니라 AI 영상 생성이 있는 경로의 개별 컷에 적용하는 기법이다. 3D 플레이트(BoneDry 기본, 미설치 시 Three.js 폴백) → V2V(Flow)로 카메라와 구도를 고정한다. 플레이트·카메라 확인용 웹 뷰어는 `python3 video-preproduction-skills/scripts/previs_v2v/viewer.py`, 규칙은 [DES-50](video-preproduction-skills/docs/design/50-threejs-plate-fallback-and-viewer.md). 규칙·가드·QA는 [DES-35](video-preproduction-skills/docs/design/35-previs-v2v-camera-lock-contract.md), 정적 이미지·프리비즈 영상·프롬프트를 한 번에 올리는 번들은 [DES-39](video-preproduction-skills/docs/design/39-previs-guided-motion-bundle.md), 실행은 `python3 video-preproduction-skills/scripts/previs_v2v/pipeline.py`, 사전 점검은 `python3 scripts/preflight.py --mode previs_v2v`.

## 단계 경계 — 배정할 때 함께 전달

실행 전 [단계·인계 계약](references/phase-contract.md)을 읽는다. 이 오케스트레이터의 배정 범위가 기존 부서의 넓은 라우팅 설명보다 우선한다.
- 감독: 프리프로덕션 설계·에셋·보드·프롬프트·QA4까지. 오디오는 **2단계 보이스 락(Voice-Lock)** 및 **음성·나레이션 라우팅 4원칙**을 따른다: ① `model_facts.voice_reference.custom_audio_clone=true` 또는 파일럿 `F0` 편차 `<= 25–30Hz` 검증 시 **`native` 우선**, ② 재등장 다중 컷 화자(`>= 2`컷)에서 커스텀 음성 복제 미지원/파일럿 실패 시 **`Voice-First Hybrid`(`separate` 고정 화자 음성 + 무대사 `sfx_native`) 또는 `separate` 기본 전환**(공급자 보이스 미결속 경고 무시 금지), ③ **BGM/OST(`MUS`)는 전 경로 영상·이미지 생성 금지 및 포스트프로덕션 전담**, ④ **음성 클론·나레이션·폴백 규칙**: (a) 영상 생성 시 참조할 레퍼런스 음성 클로닝은 **Fish Audio 1순위**로 **프리프로덕션 단계(`P5B_VOICE`, QA4 이전)에서 완료**해 영상 모델 `voice_references`에 결속한다, (b) 숏폼/롱폼에서 드라마·연기가 필요 없는 **나레이션**은 특별한 경우가 아니면 **Typecast 기본**(단, 원래 캐릭터 보이스를 그대로 살려야 하는 경우 **Fish Audio 보이스 클론**), 프리프로덕션에서 **나레이션 구간·목소리·출처를 전부 확정**하고 실제 나레이션 생성·합성 작업은 **포스트프로덕션**으로 넘긴다, (c) 원본 레퍼런스 음성 리소스를 별도 제공하지 않은 경우 **영상 모델 `native` 사운드**를 기본 사용하고, **음성에 대한 모든 fallback도 영상 모델 `native`**에서 처리한다(`scripts/backends/tts.py` `resolve_voice_backend()`).
- 프로 총괄: 실제 영상 생성·테이크/연속성 검수·프로덕션 상태·G5 인계. **생성 해상도·모드 기본 규칙:** 프로덕션 영상 생성은 가능하면 무조건 **`draft` 모드**, `draft` 미지원 모델이면 **`480p` 해상도**로 생성한다(`compile_for_model`이 `production_resolution_policy`를 자동 주입하고 `production.py prepare`의 `enforce_production_resolution`이 미승인 고해상도 제출을 차단한다; 둘 다 미지원 모델만 최저 지원 해상도로 폴백하며 사유를 기록한다).
- 후반 총괄: 실제 포스트 수령·업스케일·편집/모션/컬러/음향/자막·피니싱·현재 QA·로컬 납품. **포스트 업스케일·나레이션·사운드 규칙:** 프로덕션에서 `draft`/`480p` 등 1080p 미만으로 넘어온 클린 테이크를 업스케일할 때는 항상 **1080p**(`16:9` → `1920×1080`, `9:16` → `1080×1920`, `1:1` → `1080×1080`)를 목표로 진행하며(`postproduction.py finish` `op="upscale"` 또는 승인 시 원격 `scripts/remote/upscale.py` 기본 `1080p`), 자막·타이포그래피 burn-in 전에 클린 원본을 먼저 업스케일한다. 인계 파일(`post-intake-request-v1.json`)에 `upscale_plan`(클립별 src/target/method, 해상도 미상 클립은 `unknown_resolution_clips`+경고)을 핀하고, target은 단변이 아니라 delivery 캔버스 안쪽(시네마스코프 레터박스)으로 계산한다. method 고지: `lanczos`=단순 확대(화질 복구 아님), `ai_remote`=승인 필요·시간축 깜빡임 가능. scaffold는 brief/profile 초안(`status: draft_unapproved`)만 만들고 edit-authority는 만들지 않는다(자가 승인 금지, draft authority는 intake 거부). profile 비율·fps는 direction-brief에서 유도하고 불가 시 unknown으로 남긴다(1920×1080·24fps 무단 기본값 금지). 얼굴 클로즈업·화면 내 텍스트·히어로·제품 디테일 컷은 `resolution_exception` 기준표로 네이티브 해상도 예외를 기록한다. 여러 클립 연결 시 사운드 튐·끊김 보정(`room_tone_fill`/`crossfade_join`), **BGM/OST 사운드 디자인**, 그리고 프리에서 구간·목소리를 확정한 **나레이션 합성·믹싱(`Typecast` 기본 / 캐릭터 보이스 유지 시 `Fish Audio`)**은 모두 포스트프로덕션에서 처리한다.

기존 entry의 자동 호출 금지 플래그는 보존한다. 상위 요청에 배정된 파일을 부서 지침으로 명시적으로 읽고, 상대 경로는 **그 파일의 디렉터리**에서 해석한다. 파일을 읽는 것은 별도 에이전트 실행 권한이 아니다. 위임은 현재 하네스와 사용자 권한이 허용할 때만 하며, inline 검수를 독립 검수라 부르지 않는다.

`separate` 또는 `hybrid` fallback 경로로 전이된 경우의 QA4 전 필수 음성 생성은 인계 계약의 선행 오디오 작업으로 배정하고 실측 결과를 프리에 반환한다. 감독 문서의 자체 영상 생성/P7 경로를 자동으로 이어 쓰지 않는다. 각 단계의 안전·권리·승인·QA 규칙은 그대로 적용한다.

기존 공급자 장비는 현재 콜시트의 범위·핀·승인으로 수행하고 결과를 해당 단계 총괄에게 반환한다. 장비 내부의 `creative-production` 재호출 문구는 이 배정에서 사용하지 않는다. 음악 생성 장비(**gemflow 단독**, Suno 미사용, [DES-38](video-preproduction-skills/docs/design/38-music-prompt-and-gemflow-routing.md)) 호출은 **포스트프로덕션 단계에서 `AP-MUS` 사용자 승인 후에만** 배정하며 프리·프로 단계에서는 호출하지 않는다. 프로덕션은 프리 QA4가 동결한 입력만 쓴다([DES-37](video-preproduction-skills/docs/design/37-generation-manifest-and-reference-plan.md)). 프로덕션 진입 시 선택 모델의 공식 문서/TTL 동기화(`scripts/provider_doc_sync.py`, [공급자 문서 레지스트리](references/provider-doc-registry.yaml))와 모델 맞춤 프롬프트 컴파일(`scripts/model_prompt_adapter.py`, [DES-47](video-preproduction-skills/docs/design/47-provider-doc-sync-and-model-prompt-compiler.md))을 거친 뒤 실제 모델/schema 확인과 전송·비용·권리 게이트를 유지한다.

## 연속 진행·재개

**진행 보고(18회차).** 긴 생성·렌더 중에는 컷 완료 이벤트마다 고정 템플릿으로 보고한다: `{total}컷 중 {completed}컷 완료, {경과} 경과, 남은 시간 약 {eta}`. eta 근거(표본 10컷 이상 이력 또는 model-facts `typical_generation_s` 기준값)가 없으면 `남은 시간 미산출`로 고정하고 숫자를 지어내지 않는다. async 계약 선택 필드(`started_at`·`completed_cuts`·`total_cuts`·`last_reported_at`·`eta_s`)는 [async-job-session-contract.md](references/async-job-session-contract.md), 추정 로직은 `cp2/time_estimate.py`(큐 대기 포함 라벨, 크레딧 배수를 시간에 곱하지 않음).

요청 범위 안에서 유효한 인계가 되면 다음 단계로 진행한다. 실행 순서는 **요구사항/종료점 확인 → 현재 입력·핀 검증 → 해당 단계 실행 → 실제 QA/인계 확인 → 다음 요청 단계**다. 단계 지침을 읽었다는 사실을 실행 완료로 세지 않는다.

최초 실행부터 프리 원장과 프로 원장을 분리한다. combined 원장에 legacy writer를 쓰지 않는다. 포스트는 후반 총괄이 기존 프로젝트 JSON의 postproduction namespace만 단일 writer로 기록하고 production/foreign 데이터를 보존한다. 원장·불변 snapshot 경계는 포스트 연결 계약을 따른다. 원격/native unknown 작업은 실제 이력·프로세스·파일 대조 전 재제출하지 않는다.

논스톱은 승인된 실행의 연속이지 무제한 과금·전송·설치·게시 권한이 아니다. 이미 유효한 승인은 재사용한다. 미승인 외부 영향·신규 설치 또는 필수 도구/입력 부족에만 필요한 결정을 묻고, 차단 근거와 정확한 재개점을 남긴다. 포스트 프로그램은 기존 설치를 점검·재사용하고 신규 설치는 정확한 계획에 대한 실제 사용자 명시 동의 후에만 수행한다.


## 공용 계약 · 백엔드 · 실행 도구 인덱스

오케스트레이터와 부서 스킬이 공용으로 참조하는 단일 정본·스키마·보조 실행 CLI다.

- **정본 레지스트리 및 계약**: [route-registry.json](references/route-registry.json)(16개 route 단일 정본), [genre-crosswalk.yaml](references/genre-crosswalk.yaml)(장르→리듬·색보정·자막·모델 친화도 횡단 매핑), [camera-move-catalog.yaml](references/camera-move-catalog.yaml)(DES-63 6대 패밀리 36종 모델 중립 카메라 어휘), [vertical-layout-vocabulary.yaml](references/vertical-layout-vocabulary.yaml)(DES-63 세로 숏폼 16종 레이아웃 어휘 — 드라마 제외), [backend-registry.yaml](references/backend-registry.yaml)(`ffmpeg-silence` / `whisperx-colab` / `voxcpm2-colab` / `typecast` 실행 티어), [async-job-session-contract.md](references/async-job-session-contract.md)(비동기 원격 잡 계약), [music-gemflow.md](references/music-gemflow.md)(DES-38 음악 라우팅), [narrative-ad-production-contract.md](references/narrative-ad-production-contract.md)(내러티브 광고 QA), [motion-infographic-backlog-triage.md](references/motion-infographic-backlog-triage.md)(모션·인포그래픽 백로그).
- **브랜디드 쇼츠 스키마**: [branded-edit-request.schema.json](references/schemas/branded-edit-request.schema.json), [style-component.schema.json](references/schemas/style-component.schema.json), [style-lock.schema.json](references/schemas/style-lock.schema.json).
- **공용 실행·검수 CLI (`scripts/`)**:
  - 기획·SSOT·인제스트: `scripts/source_ingest.py`(장문→씬/에셋 인덱스), `scripts/director_bible.py`(감독 결정 SSOT 린트), `scripts/genre_crosswalk.py`(GPR→`genre_context` 전 단계 전파), `scripts/corpus_to_cards.py` · `scripts/evidence_cards.py`(코퍼스 근거 카드), `scripts/analyze_webtoon_corpus.py`(웹툰 코퍼스 분석), `scripts/video_contact_sheet.py`(DES-63 PTS 각인 레퍼런스 컨택트 시트 생성).
  - 음향·타이밍·예산: `scripts/sfx_indexer.py`(Sonniss/로컬 SFX 인덱싱·라이선스 가드), `scripts/audio_first.py` · `scripts/beatgrid.py`(소리 선행·비트 록), `scripts/credit_spend.py`(GEN 실소모 정산).
  - 품질·렌더·패키징: `scripts/face_gate.py`(v2: gallery 다중 앵커·expect 1:1 배정·3밴드·영상 샘플링, warning 모드 기본) · `scripts/gallery_check.py`(canon SHA·rejected 재투입·앵커 전달 영수증 검사) · `scripts/voice_gate.py` · `scripts/color_grade.py`(내러티브 광고 일관성·색보정 QA), `scripts/render_manifest.py`(`OUT.render.json` 기록), `scripts/publish_package.py`(납품 게시 패키지 SHA-256), `scripts/catalog_sync.py` · `scripts/check_source_registry.py`(카탈로그·소스 정합 점검).

## 유지보수 게이트 (기여자용)

스킬·계약·스크립트를 변경한 뒤에는 표준 검증을 실행한다: 작은 변경은 `python3 qa/run_gates.py --quick`, 경로·계약·렌더 경계를 건드리는 큰 변경은 `--full`. 게이트 정의는 `qa/gates.toml`이 정본이며 새 테스트 디렉터리는 `covers`에 등록한다. 게이트는 추적 파일을 재작성하는 명령을 포함하지 않는다. 강화 항목의 진행률 정본은 `docs/plans/enhancement-tracker.csv`다.

## 완료 계약

기존 작품 상태/원장에 요청 종료점, 실제 단계, 산출물/핀, 검수 근거, 차단 사유, 다음 실행을 기록한다. 병렬 원장을 새로 만들지 않는다.

- `sources_ready`: 소스 준비 상태, G5나 최종 영상 완료가 아님.
- `g5_blocked` / `handed_off`: 실제 수령·권리·전체 흐름 검수에 따른 프로덕션 인계 상태. post intake 수령 검증과는 구분.
- `master_delivered`: 포스트의 실제 출력·필수 전구간 시청/청취·현재 QA·필수 납품물과 로컬 bundle 검증이 충족된 오케스트레이터 완료 판정. 포스트 JSON에 이 이름의 상태를 임의로 추가하지 않음.
- **제작과정 계측 및 메이킹 쇼츠 (기본 자동 생성, [DES-44](video-preproduction-skills/docs/design/44-production-journal-and-makingof-contract.md))**: `scripts/stage_hook.py`가 단계마다 `scripts/production_journal.py`를 비차단 실행해 `production-journal.jsonl`과 `makingof-manifest.json`을 누적하고, `08_final/*.mp4`가 완성되면 `scripts/render_makingof.py`를 자동 백그라운드 실행해 `09_makingof/makingof-final.mp4`를 함께 생성한다(명령 수동 입력 불필요; 사용자가 제외를 요청한 경우에만 생략).

요청 종료점까지 증거가 충족된 경우에만 완료라 한다. 실제 entry/도구/입력/수령/QA가 부족하면 해당 단계의 차단으로 보고하고 최종 영상 목표를 유지한다. 포스트 파일이 존재한다는 사실만으로 G5·수령·렌더·납품을 통과시키지 않는다. 소스·러프 연결본·synthetic fixture를 실제 작품 최종 납품으로 대체하지 않는다.

**플랫폼 납품·첫 프레임(DES-62):** `references/platform-delivery-profiles.yaml`은 값마다 `{value, source, verified_at, confidence, status}`를 갖고 아직 전부 `unverified`(공식 문서 미열람, E1 대기)이며 확인 전 값은 위반 근거로 쓰지 않는다. `python3 video-preproduction-skills/scripts/cover_frame_check.py --frame <첫 프레임> [--board <index.csv> --cover <{mode,t_s}.json>]`는 `FF01`(첫 프레임 검정), `FF02`(확인된 UI 영역·그리드 크롭 침범), `FF03`(얼굴 — 검출기 없으면 unmeasured), `FF04`(커버 컷이 훅 첫 시각 컷과 다름)를 낸다. GPR `delivery.cover_frame`(`first_frame|picked_frame`, `t_s`)는 선택이며 선언이 있을 때만 `genre_context.cover_frame`에 전달된다. 믹스 프리셋은 `sound-editor-mixer`를 본다.
