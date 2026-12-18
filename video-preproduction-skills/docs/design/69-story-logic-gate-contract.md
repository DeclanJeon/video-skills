# DES-69 — 스토리 논리 게이트 `QA-LOGIC` 계약 (Story Logic Gate Contract)

- 문서 ID: `DES-69` · 상태: `active` · 작성일: 2026-12-18
- **설계 근거:** [`docs/superpowers/specs/2026-12-18-story-logic-gate-design.md`](../../../docs/superpowers/specs/2026-12-18-story-logic-gate-design.md) (원인 분석 RC0~RC8, 13건 사례)
- **상위/연계 계약:** [DES-17](17-episodic-serial-contract.md)(연재·§9 연속성 원장) · [DES-04](04-qa1-audience-reaction.md)(QA1) · [DES-01](01-pipeline-and-gates.md) · [DES-03](03-artifact-index.md)
- **적용 부서:** `story-writer`(작성·원장 관리), `audience-reaction-qa`(QA1은 반응 렌즈, 이 게이트와 별개), 독립 논리 리뷰어
- **구현:** `scripts/story_logic.py`, 테스트 `tests/test_story_logic.py`(회귀 fixture `tests/fixtures/story_logic/`), 절차 [story-logic-procedure.md](../../story-writer/references/story-logic-procedure.md)

## 1. 문제

QA1과 DES-17 연재 게이트는 훅·반응·구조·**선언된** 복선과 질문을 본다. 그러나 각본이 스스로 만든 **약속(스레드), 세계 규칙, 상태, 타임라인**을 지켰는지 묻는 단계가 없다. 형식 지표가 전부 통과해도 해임된 주인공이 설명 없이 복직하거나, 시간 이동의 선후가 모순되거나, 규칙이 생기기 전에 쓴 대사가 규칙과 충돌하는 구멍이 남는다.

원인(요약): 스킬 계약을 읽지 않고 쓴 것, 규칙 변경을 앞 대사로 역전파하지 않은 것, 즉흥 약속을 원장에 올리지 않은 것, 세기 쉬운 상태만 추적한 것, 형식 지표만으로 QA한 것, 비선형 시간 모델 부재, 작성자 자기 검수, 보고서에 점검하지 않은 렌즈를 적지 않은 것.

## 2. 범위

- **적용:** 연재(`episode_structure`가 연재) 또는 세계 규칙이 있는 이야기. 프로젝트 루트에 `story-logic.json`이 있으면 적용되고, 연재인데 없으면 `LG00` 경고.
- **비적용:** 단편 한 편. 원장도 없고 연재도 아니면 검사하지 않는다(통과).
- **QA1과의 관계:** 대체가 아니다. QA1 PASS는 "논리 통과"가 아니다.

## 3. 산출물

한 파일 `story-logic.json`(스키마 `story-logic-v1`, `scripts/story_logic.py` 머리말이 정본)에 설계안의 5개 원장을 둔다.

| 설계 ID | 원장 키 | 내용 |
|---|---|---|
| `WRL` | `world_rules`, `rule_reviews` | 규칙·키워드·금지 문구·대가·버전, 검토 기록(해시) |
| `TLN` | `timeline` | 인물별 출발/도착 순서, 비선형 선언과 근거 |
| `THR` | `threads` | 약속·질문·위협·부채, 종결 방식과 **종결 확인 낱말** |
| `STA` | `status`, `entities`, `resources` | 신분·건강·법적 상태와 해소 확인 낱말, 핵심 인물 도입, 수치 자원 |
| `MOT` | `motivations` | 최종 선택의 대가와 그것이 보인 장면 |
| `LGR-1` | `LGR-1.md` | 독립 논리 리뷰 보고 (템플릿 `story-writer/assets/LGR-1-template.md`) |

## 4. 검사

`check PROJECT --stage lite|full`. 모든 finding은 `code`, `severity`(`error|warning|review`), `kind`, `message`와 선택적 `ep`·`line`·`ref`·`rule`을 가진다. 출력은 결정적(같은 입력 → 같은 순서).

| 코드 | 내용 | 심각도 |
|---|---|---|
| LG00 | 원장 없음(연재만)/손상/대본 파일 없음 | warning / error / warning |
| LG01 | 금지 문구가 대본에 있음 / 규칙이 생기기 전에 쓴 대사가 규칙 키워드를 건드림 | warning / review |
| LG02 | 규칙이 바뀌었거나 검토되지 않음(영향 줄이 있을 때) | warning |
| LG03 | 열린 스레드, 이월·삭제 사유 없음, 종결 주장이 해당 화 대본에 없음 | lite warning · **full error** (사유 없음은 warning) |
| LG04 | 사건 낱말이 있는데 스레드·상태가 덮지 않은 줄 | review |
| LG05 | 해소되지 않은 상태, 해소 주장이 대본에 없음, 해소가 설정보다 앞섬 | lite warning · **full error** (앞섬은 error) |
| LG06 | 비선형 도착을 선언하지 않음/근거 없음, 도착 전에 등장 | error / error / warning |
| LG07 | 핵심 인물이 마지막 2개 화에서 복선 없이 도입 | warning |
| LG08 | 최종 선택의 대가가 끝 3개 화 이전에 보이지 않음 / 보인 화에 대가 낱말이 없음 | lite warning · **full error** / warning |
| LG09 | 수치 자원이 선언 없이 늘거나 음수 | error |
| LG10 | `LGR-1.md`가 없거나 미완(`reviewer_mode`/렌즈 섹션) | **full에서만 error** |

코드 접두사 `LG`는 기존 `L`(prompt_lint `L31~L33` 등)과 DES-70의 `SL`과의 충돌을 피해 정했고 `references/lint-code-registry.csv`에 `LG00`~`LG10`으로 등록했다. 도구의 `review` 심각도는 등록부 어휘의 `info`에 대응한다.

종결·해소 주장에 확인 낱말이 없으면 `closure_unverified`/`resolution_unverified`(review)로 남긴다. **선언만으로는 증거가 아니다.**

종료 코드: 0(error 없음), 1(error, 또는 `--strict`에서 warning), 2(사용법). `review`는 실패로 보지 않는다.

## 5. 규칙

1. 각본 작성 전에 원장을 만들고(`init`), 규칙이 생기거나 바뀌면 곧바로 `retrofit`으로 영향 줄을 확인해 `--ack`로 닫는다.
2. 3화마다 `lite`, 시즌 끝에 `full`.
3. 독립 논리 리뷰(LG10): 작성 컨텍스트와 분리한다. 불가능하면 `reviewer_mode: inline`과 한계를 적는다.
4. **보고서는 "점검한 렌즈"와 "점검하지 않은 렌즈"를 모두 적는다.** 개수·존재 확인은 `verified: structural`, 의미 점검은 `verified: semantic`. structural만 있으면 "논리 검수 미완료"로 보고한다.
5. 의도한 미해결은 `closure: carryover` + `carryover_note`로 선언하면 통과한다. 선언 없는 미해결은 통과하지 않는다.

## 6. 한계

- 후보를 띄울 뿐 이야기의 논리적 건전함을 판정하지 않는다. 인물 태도 변화의 계기, 감정선 정리, 대가의 설득력은 `LGR-1` 체크리스트 질문으로만 다룬다.
- 원장에 쓰지 않은 규칙·약속은 검사되지 않는다. `LG04`는 사건 낱말 기반 후보라 거칠다. 흔한 낱말(예: `쓰러`)은 낱말 목록에서 뺐고, 훅 라벨·`첫 컷 자막`·제목에 `점검`이 든 섹션은 건너뛴다.
- **검증의 한계(사후 확증):** 2026-12-18 실전 시험에서, 구멍을 안 뒤에 작성한 원장을 수정 전 각본에 돌리자 구멍 11건이 error로 잡혔고 수정본에서는 0건이었다. 그러나 이 원장은 **결과를 알고 쓴 것**이다. 실제 작성 중에는 작성자가 스레드·종결·해소와 확인 낱말을 선언해야 `LG03`/`LG05`가 작동하며, 선언하지 않은 약속은 `LG04` 후보와 독립 리뷰로만 드러난다. 같은 방식의 사전 시험(구멍을 모르는 작성자가 쓴 원장)은 아직 없다.
- 확인 낱말은 존재만 확인한다. 낱말이 있다고 장면이 충분하다는 뜻은 아니다.
- 연재 중 원장 유지 부담이 있다. 단편에는 요구하지 않는다.

## 7. 도입 단계와 이 문서의 상태

| 단계 | 상태 |
|---|---|
| 0. 절차·템플릿·계약 문서 | **이 변경에 포함** |
| 1. `story_logic.py`(`init`/`check`/`retrofit`/`report`), 회귀 fixture·테스트 | **이 변경에 포함** (기본 경고 모드, `--stage full`에서 error) |
| 2. 최종화·시즌 경계에서 LG03·LG05를 파이프라인 게이트로 강제(`stage_gate.py`) | 완료 (`stage_gate.py` QA1 최종화·시즌 경계 LG03·LG05 차단, `tests/test_story_logic.py`) |
| 3. 연동: `story-logic.json`을 단일 원장으로 쓰므로 `series_bible.py`/`serial_lint.py`가 `THR`를 따로 읽을 필요는 없다(두 원장을 병합하지 않는다). 단계 브릿지 P1·QA1(`lite`)·QA1 strict(`full`) 배선, story-writer·루트 `SKILL.md` 문구, `CHANGELOG.md` 등재 | 완료 (Plan 2, `qa/test_stage_bridge.py`·`tests/test_qa1_lane_d.py`) |
| 4. DES-70 §3.10 대응표 연동: PLT `## setups`의 `thr` 열 ↔ `story-logic.json` `threads[].id`, `story_lint`가 스레드 원장이 있으면 SL06 경고를 내지 않고 `thr` 불일치만 info로 알림(이중 보고 방지). fixture 경로는 `tests/fixtures/story_logic/{defect,fixed}`로 DES-70에서 정정 | 완료 (`tests/test_story_lint.py`) |

**경로:** 회귀 fixture는 `video-preproduction-skills/tests/fixtures/story_logic/{defect,fixed}/`이며 DES-70이 이 경로로 정정됐다. 또한 DES-70·71·72 본문이 인용하는 `L01~L10`은 이 계약에서 `LG01~LG10`으로 확정됐다(그 문서들의 갱신은 그 문서 소유자 몫).

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-18 | (신규) → `draft` | agent | 사용자 요청(스토리 구멍 원인 분석과 video-skills 업데이트 설계, 브랜치 분리 구현) | 설계안은 같은 날 사용자가 DES-70–75 묶음과 함께 승인했다(설계안 §13 통합 메모). 이 계약 문서는 구현과 함께 처음 작성된 초안이며 계약 문안 자체의 승인은 받지 않았다 |
| 2026-12-19 | `draft` → `review` | agent | 자체 QA: `design_doc_status_check` 0 error, DES-70–75 통합 정합 및 `stage_gate.py` §7-2 시즌 경계 연동 확인 | |
| 2026-12-19 | `review` → `approved` | user | 사용자 지시 "남은 작업들을 전부 진행하자"(2026-12-19) 및 2026-12-18 DES-69–75 설계안 승인 | |
| 2026-12-19 | `approved` → `active` | user | 구현 커밋 33f4f54·a3e1b05(`story_logic.py`) 및 `stage_gate.py` 시즌 경계 LG03/LG05 차단, `tests/test_story_logic.py`·`qa/test_stage_bridge.py` 통과 | |
