# DES-97 — 서사 필력·말투 지문·클리셰 가드·실전 린트 강화 (Story Craft, Voice Fingerprint, Cliché Guard & Lint Hardening)

- **문서 ID:** `DES-97` · **버전:** `r1` · **작성일:** 2026-12-25
- 상태: `active`
- **상위/연계 계약:** [DES-04](04-qa1-audience-reaction.md)(QA1) · [DES-17](17-episodic-serial-contract.md)(연재) · [DES-69](69-story-logic-gate-contract.md)(QA-LOGIC) · [DES-70](70-story-core-and-script-to-directing-handoff.md)(story_core·SL00–SL12) · [DES-72](72-story-structure-profiles-and-craft-references.md)(길이 계층·작법 참조) · [DES-96](96-consistency-loop-gate-contract.md)(독립 검수 원칙)
- **적용 부서:** `story-writer`(소유), `audience-reaction-qa`(QA1 레인 D `R14`–`R16`), `character-designer`(말투 지문 승계)

## 1. 목적

기존 `story_lint`와 `DES-70`/`DES-72`/`DES-96`은 구조·연속성·일관성을 높은 수준으로 강제하지만, 실제 산출물 검수(`2026-12-19` 90초 단편 QA, `2026-12-21` 명경 36화 전면 리라이트)에서 드러난 **대사 클리셰 수렴·화자 구분 실패·인라인 QA1 자화자찬 편향·실전 타임라인/과밀 결함**을 막지 못한다. 본 문서는 12개 보완 항목을 하나의 하위 호환 계약으로 묶는다.

## 2. 12개 보완 항목

| # | 항목 | 위치 | 성격 |
|---|---|---|---|
| 1 | P1 캐릭터 말투 지문 (`voice_profiles`) | `SYN-template.md`, `dialogue-craft.md`, `CHR-template.md` | 선택 스키마 + `SL18` 금기어 경고 |
| 2 | 대사 폴리싱 전용 패스 (`4a`, 첫 뻔한 대사 3개 폐기) | `story-writer/SKILL.md`, `dialogue-craft.md` | 절차 |
| 3 | QA1 레인 D 작법 루브릭 `R14`·`R15`·`R16` | `DES-04`, `QAR-1-template.md`, `audience-reaction-qa/SKILL.md` | 평가·판정 (`3d`) |
| 4 | 클리셰 블랙리스트 (`cliche-guard.yaml`) | `references/cliche-guard.yaml` | 참조 + `SL18` info |
| 5 | `story_lint.py` 실전 결함 검사 `SL13`–`SL16` | `scripts/story_lint.py`, `scripts/story_doc.py` | 경고(warning) |
| 6 | QA1 `inline` 독립성 제한 | `DES-04`, `QAR-1-template.md`, `scripts/cp2/stage_gate.py` | 경고(레거시 호환) |
| 7 | 적대자 입체화 필드 (`self_justification`·`blind_spot`·`cost_if_loses`) | `SYN-template.md` (`story_core.opposition`) | 선택 필드 |
| 8 | 주제 낭독 독백 경고 (`SL17`) | `scripts/story_lint.py` | 안내(info) |
| 9 | 여백·호흡 비트 (`breather`, `mid`/`long`/`serial` 전용, ≤15%) | `references/story-beat-functions.yaml`, `story-structure-profiles.yaml`, `PLT-template.md`, `story_lint.py` | 레지스트리 확장 |
| 10 | 톤 카드 리듬 샘플 (`tone-cards/` 4종) + `story_core.tone_card` | `story-writer/references/tone-cards/`, `SYN-template.md` | 참조 |
| 11 | 중·장편/연재 서브플롯 직조표 (`## subplot_weave`) | `PLT-template.md`, `story_lint.py`(`SL17`) | 선택 테이블 + 공백 info |
| 12 | `QAR-1.cal` → `cliche-guard`/`tone-cards` 역류 루프 | `story-writer/references/calibration-loop.md`, `DES-04 §6` | 절차 |

## 3. 신규 `story_lint` 코드 (`SL13`–`SL18`)

기존 프로젝트와 `SL00`–`SL12` 테스트에 **오탐을 내지 않기 위해** 모든 신규 검사는 해당 신호·선택 필드가 문서에 있을 때만 발동한다.

- **`SL13` (`warning`) — 발화/컷 길이 대비 과밀 액션·대사:** `SCR` 컷 지문(`[행동 Xs] ...`, `[컷 N | a~bs | ...]`) 또는 `speech-timing` 구간이 `<= 0.8s`인데 행동 설명이 길거나(`>= 25`자) 대사가 과밀(`>= 12`자)한 경우.
- **`SL14` (`warning`) — 타임코드 역전·오류:** `PLT` 비트 `t:` 또는 `SCR` 컷 구간이 `end < start`이거나 직전 구간보다 시작 시각이 역전된 경우.
- **`SL15` (`warning`) — 미공개 정보 선취 후보:** `PLT`에 `knowledge: audience_only — <키워드>`로 선언된 용어가 `character_learns` 이전 씬 대사에 먼저 등장한 경우.
- **`SL16` (`warning`) — 단일 씬 과밀:** 한 씬에 배정된 비트가 `>= 4`개이면서 총 구간이 `<= 45s`이거나, 씬 내 서로 다른 장소 태그(`LOC-\d+`)가 `>= 4`개 등장하는 경우.
- **`SL17` (`info`) — 주제 낭독·호흡 예산·서브플롯 공백:**
  - `controlling_idea.value` 또는 `cause` 핵심 어구가 마지막 20% 독백/오프 대사에 그대로 등장하면 확인 안내.
  - `breather` 비트가 `micro`에 쓰이거나 전체 비트의 `15%`를 초과하면 안내(`mid`/`long`/`serial`에서 15% 이내는 `SL03`/`SL04` 면제).
  - `## subplot_weave` 표에서 특정 서브플롯이 연속 3행 이상 비어 있으면 공백 안내.
- **`SL18` (`warning` / `info`) — 말투 금기어·클리셰 가드:**
  - `SYN` `voice_profiles`에 선언된 화자의 `forbidden_words`가 해당 화자 대사에 등장하면 `warning`.
  - `references/cliche-guard.yaml` 패턴이 대사/독백에 일치하면 `info`.

## 4. QA1 레인 D 확장 및 `inline` 제한

- `R14` **블라인드 화자 구분:** 화자명을 가린 대사 표본만으로 인물이 구분되는가.
- `R15` **직설·설명 대사 & 클리셰 가드:** `cliche-guard.yaml` 패턴, 주제 직접 낭독 독백, 조력자 심리 해설, 납작한 상투구가 남아 있는가.
- `R16` **초고 이탈 방지:** 예상대로 흘러가는 1차원 대사·전개를 뒤튼 지점이 있는가.
- 판정 표 행 `3d`: `R14` 또는 `R15` ≤2이면 `REVISE` (`R16` ≤2는 비차단 메모).
- `reviewer_mode: inline`은 레인 D(`R10`–`R16`)를 최종 `PASS`할 수 없으며 `draft_review`/"구조 검수 미완료"로 표기한다(`stage_gate.py`는 레거시 호환을 유지하되 명시적 경고를 낸다).

## 5. 하위 호환 및 비목표

- `SL00`–`SL12` 및 `story_core` v2 필수 필드는 변경하지 않는다(모든 신규 SYN/PLT 필드는 선택).
- `story_lint.py --strict` 승격 대상(`SL01`, `SL03`, `SL09`)은 유지한다.
- 자동 대사 재작성기나 외부 LLM API 호출은 넣지 않는다.

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-25 | (신규) → `draft` | user | 사용자 지시: "어차피 다 해야되는거 아니냐? 순차적으로 작업을 진행하자." (보완 12항목 전체 구현) | DES-97 통합 |
| 2026-12-25 | `draft` → `review` | agent(agy) | pytest 297+3 passed, design_doc_status_check 0 error, 실작품 ai-replaced-contract-worker-90s 스모크 검증(SL13·SL18 4건 포착) | 자체 검증 |
| 2026-12-25 | `review` → `approved` | user | 사용자 지시: "1번 진행해" (커밋 및 DES-97 active 승격 승인) | STATUS.md 재생성 포함 |
| 2026-12-25 | `approved` → `active` | agent(agy) | 구현 커밋 `7e395ee` 및 pytest 297+3 passed 확인 | 정본 활성 |
