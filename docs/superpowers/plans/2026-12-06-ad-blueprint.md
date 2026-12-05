# 광고 청사진(Ad Blueprint) 보강 Implementation Plan (작업지시서)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (인라인) 또는 superpowers:subagent-driven-development. 단계는 체크박스(`- [ ]`)로 추적한다.

**Goal:** 광고 요청이 아키타입 선택 → `ad_blueprint.json`(P1) → 광고 전용 리듬 린트(P4) → 클로징·표기·텍스트 후합성 규칙으로 이어지게 한다. 드라마 계약은 변경하지 않는다.

**Architecture:** 데이터(`ad-kb/`)와 순수 함수 검증기(`ad_blueprint_check.py`, `ad_lint.py`, `ad_archetype.py`)를 만들고, 기존 라우터·브릿지·게이트에 광고 분기만 덧붙인다. 카드·부서 문서는 파일 추가 위주로 기존 파일 변경을 최소화한다.

**Tech Stack:** Python 3 표준 라이브러리 + PyYAML(이미 사용), pytest, `qa/run_gates.py`.

**Spec:** [2026-12-06-ad-blueprint-design](../specs/2026-12-06-ad-blueprint-design.md), [DES-40](../../../video-preproduction-skills/docs/design/40-ad-blueprint-contract.md).

## Global Constraints

- 새 스크립트: 외부 의존성 없음, 종료 코드 0/1/2, `--json` 지원, 결정적(네트워크 금지).
- 규칙 등급은 `warn` 기본. `error`는 DES-40 §4에 명시한 코드만.
- 기존 드라마 계약(DES-31)·`drama_rhythm_lint.py` 동작 불변. `format=cf`가 아닌 프로젝트의 게이트·브릿지 출력 불변.
- 스킬 SKILL.md는 헤딩 구조(SK02)와 description 예산 유지. 포인터는 기존 절 안의 한 문장.
- 광고 카드 파일은 수정하지 않는다(`generated-sha` 보존). 사람 승인(`must/never`) 생성 금지: 신규 지침은 모두 `should`.
- 커밋에서 제외: 사용자의 기존 미커밋 변경(`previs_v2v/bundle.py`, `tests/test_previs_bundle.py`). 이 계획은 그 파일을 만지지 않는다.
- 완료 조건: `qa/run_gates.py --quick` 통과, 신규 테스트 통과, 아래 Review Focus 점검.

## Review Focus

1. 광고가 아닌 요청의 `genre_profile` 출력·`stage_bridge` 출력·`stage_gate` 판정이 바뀌지 않는가.
2. `ad_blueprint_check` error 코드가 DES-40 §4와 정확히 일치하는가(AB01–AB05, AB11이 error).
3. 레퍼런스 48편 대장에서 만든 청사진이 error 0인가(교정 테스트가 순환 논증임을 문서에 명시).
4. 신규 문서의 수치가 `ad-kb/*.json`·대장과 일치하는가.

## 작업 목록

| # | 작업 | 산출 | 의존 |
|---|---|---|---|
| T1 | 설계·지시서 | 스펙, DES-40, 본 문서 | — (완료) |
| T2 | 지식 베이스 | `ad-kb/*` | T1 (완료) |
| T3 | 청사진 검증기 | `scripts/ad_blueprint_check.py` + 테스트 | T2 |
| T4 | 광고 리듬 린트 | `scripts/ad_lint.py` + 테스트 | T2, T3 |
| T5 | 아키타입 추천 | `scripts/ad_archetype.py` + 테스트 | T2 |
| T6 | 라우팅 | `genre_profile.py` 광고 분기 + 테스트 | T5 |
| T7 | 게이트·브릿지 | `stage_gate.py` P1, `stage_bridge.py` P4 + 테스트 | T3, T4, T6 |
| T8 | 카드 | `format.cf.yaml` 확장, `keys.yaml`, 카드→아키타입 매핑 + 테스트 | T5 |
| T9 | 부서 문서 | 참고 문서 6종 + SKILL.md 포인터 + 루트 SKILL.md | T3–T5 |
| T10 | 레퍼런스 분석 절차 문서 | `concept-benchmark/references/ad-reference-analysis.md` | — |
| T11 | 변경 기록·전체 검증 | CHANGELOG, run_gates | 전부 |

---

### T3 — 청사진 검증기
**Files:** `video-preproduction-skills/scripts/ad_blueprint_check.py`, `tests/test_ad_blueprint_check.py`

- [x] 1. 실패 테스트: 유효 청사진 통과, AB01(필수 누락), AB02(열거 위반), AB03(null 미선언), AB05(생성 텍스트 클로징), AB06(모드-시각 불일치), AB08(A8 beats 부족), AB11(anti-ad+overlay) 각각.
- [x] 2. 구현: 스키마 의존 없이 내장 검증(필수 필드·열거는 `ad_blueprint.schema.json`을 읽어 사용). 반환 `{verdict, errors[], warnings[]}`.
- [x] 3. CLI `--blueprint PATH [--anti-ad] [--json] [--strict]`.
- [x] 4. 교정 테스트: 대장 CSV 48행 → 청사진 합성 → error 0 (합성 규칙은 테스트 안에 명시).

### T4 — 광고 리듬 린트
**Files:** `scripts/ad_lint.py`, `tests/test_ad_lint.py`

- [x] 1. 실패 테스트: AL01(ASL 범위 밖), AL02(클로징 정지 부족), AL03(<1s 과다), AL04(시각 런타임 밖), AL06, AL07(A8 건너뜀), 드라마 규칙이 적용되지 않음(WS 60% 보드도 통과).
- [x] 2. 구현: `04_board/index.csv` 읽기(`t_start`,`t_end`,`shot_size`), 아키타입 범위는 `ad_archetypes.json`.
- [x] 3. CLI `--board --blueprint [--json] [--strict]`.

### T5 — 아키타입 추천
**Files:** `scripts/ad_archetype.py`, `tests/test_ad_archetype.py`

- [x] 1. 실패 테스트: `content_kind=auto` → A3 포함 상위 3개, `device=twist_end` 가중, 키워드 매칭, 결정적(같은 입력 같은 출력), 알 수 없는 입력 → 빈 목록 대신 기본 A1/A2/A5.
- [x] 2. 구현 `recommend(content_kind, devices, request_text, k=3)`.

### T6 — 라우팅
**Files:** `scripts/genre_profile.py`, `tests/test_genre_profile_ad.py`

- [x] 1. 실패 테스트: "자동차 광고 30초 …" → `O-AD`·`ad_archetypes`(A3 포함)·기존 키 불변; 드라마 요청에는 `O-AD` 없음; `O-ANTI-AD`와 병행 시 `ad_archetypes` 유지.
- [x] 2. 구현: `format∈{cf}`이면 오버레이 `O-AD` 추가, 결과 dict에 `ad_archetypes` 추가(광고일 때만).
- [x] 3. 기존 `test_genre_profile.py` 골든 전부 통과 확인.

### T7 — 게이트·브릿지
**Files:** `scripts/cp2/stage_gate.py`, `scripts/stage_bridge.py`, `qa/test_ad_gate.py`

- [x] 1. 실패 테스트: 광고 GPR(`format cf`) 프로젝트 P1 — 청사진 없으면 missing `ad_blueprint.json`, 있으나 error면 problems, 유효면 통과. 비광고 프로젝트 불변. `stage_bridge` P4에서 광고면 `ad_lint.py`, 드라마 린트 없음.
- [x] 2. 구현(광고 판정은 GPR `axes.format.values`에 `cf`, 없으면 영향 없음).
- [x] 3. 기존 `qa/test_stage_gate.py`, `qa/test_stage_bridge.py` 통과 확인.

### T8 — 카드
**Files:** `genre-cards/format.cf.yaml`, `genre-cards/keys.yaml`, `ad-kb/ad_card_archetypes.json`, `tests/test_ad_cards.py`

- [x] 1. `keys.yaml`에 `ad` 영역과 키 9개 등록 후 `gdk_build.py` 오류 0.
- [x] 2. `format.cf.yaml`: D01 문구 교체, D05–D13 추가(`should`).
- [x] 3. 광고 카드 79장 파일명 파싱 → 아키타입 후보 매핑 JSON 생성 스크립트(`scripts/ad_card_map.py`)와 테스트(79 전수, 값 유효).

### T9 — 부서 문서
**Files(신규):** `story-writer/references/ad-blueprint-procedure.md`, `cinematographer/references/ad-shot-dictionary.md`, `film-editor/references/ad-rhythm.md`, `video-prompt-engineer/references/ad-ai-avoidance.md`, `production-qa/references/ad-qa.md`, `video-postproduction-skills/motion-compositor/references/ad-typography.md`
**Files(수정):** 위 부서 SKILL.md(절차 절에 1문장), 루트 `SKILL.md`(S0에 1줄)

- [x] 1. 문서 작성(관측 근거·한계 명시, 규칙은 `should`).
- [x] 2. SKILL.md 포인터 추가, `check_skills.py` 오류 0, 링크 검사 통과.

### T10 — 분석 절차
- [x] `concept-benchmark/references/ad-reference-analysis.md`: Flucto 패딩 우회, 몽타주, 컴팩트 라벨, 광고 지표, 모핑 처리, 한계.

### T11 — 마감
- [x] CHANGELOG 항목과 한계 기록 완료. `python3 qa/run_gates.py --quick` 13/13 PASS(2026-12-06). 결과·미해결(세로 광고·사운드·성과 검증)은 CHANGELOG에 있음.


## 실행 대조 기록(2026-12-06, 리매디에이션 세션)

- T3–T6: `tests/test_ad_archetype.py tests/test_ad_blueprint_check.py tests/test_ad_cards.py tests/test_ad_kb.py tests/test_ad_lint.py tests/test_genre_profile_ad.py` — 41 passed.
- T7: `qa/test_ad_gate.py qa/test_speech_gate.py qa/test_stage_bridge.py` — 32 passed.
- T6 골든: `tests/test_genre_profile.py` — 47 passed.
- T8: `python3 scripts/gdk_build.py --check` — cards 62, directives 309, errors [].
- T9: `check-skills video-preproduction-skills` OK, `check_md_links.py` 0 broken.
- T11 quick gate는 병행 세션의 untracked branded-shorts 테스트가 working tree에 있어 전체 quick 결과와 분리해 기록한다.
