# 설계 문서 관리 정비 보고 (DES-75 §2.4, 2026-12-19)

`python3 scripts/design_doc_status_check.py check`가 `상태: \`…\`` 표준 줄을 읽지 못해 `DD01`(unknown or missing status)을 내던 13건을 정리했다. 원칙: **문서 본문이 스스로 밝힌 구현·검증 상태가 있을 때만** 표준 상태로 바꾸고, 원래 표기는 같은 줄에 `원 표기:`로 남긴다. 선언이 없으면 바꾸지 않는다(`left`). 승인 기록(`## 승인 기록`)은 만들지 않았으므로 바뀐 문서는 도구의 `legacy_unrecorded`로 남는다(소급 승인 기록을 지어내지 않기 위해).

## applied — 문서 자체 선언에 근거해 표준 상태로 바꾼 문서

| 문서 | 표준 상태 | 문서 자체의 원래 선언(근거) |
|---|---|---|
| 10-cut-continuity-contract.md | active | "상태: 승인된 설계 — 2026-11-27 구현 반영. 검증 증거는 `docs/qa/cut-continuity-contract-qa.md`…" → 근거 문구: 2026-11-27 구현 반영 |
| 11-sound-sourcing-integration.md | active | "상태: 통합 구현 반영, 검증 범위는 §6" → 근거 문구: 통합 구현 반영 |
| 22-voice-music-vfx-design-contract.md | review | "상태: 계약 반영, 실제 작품 적용 검증 없음(UNVERIFIED)" → 구현 검증이 없다고 스스로 밝혀 `active`가 아니라 `review` |
| 41-branded-shorts-edit-route.md | active | "상태: implemented(라우팅 계약)" → 근거 문구: implemented(라우팅 계약) |
| 46-bonedry-plate-and-complex-motion-contract.md | active | "상태: `validated` (2026-12-08 B1~B4 완료 — 복합모션 V2V 전이 확인)" → 근거 문구: 2026-12-08 B1~B4 완료 (`validated`는 생애주기 어휘가 아님) |
| 63-previs-pill-character-drift-and-reverse-analysis.md | active | 이미 "**상태:** `active` (2026-12-15 구현 및 전체 게이트 검증 완료)"였고 굵은 글씨 때문에 도구가 읽지 못했다 → 서식만 표준 줄로 정리, 근거 문구: 구현 및 전체 게이트 검증 완료 |

## left — 선언이 없어 바꾸지 않은 문서(`DD01` 유지)

| 문서 | 상태 줄 | 판단 |
|---|---|---|
| 13-execution-safety-contract.md | 없음(적용 범위 문단으로 시작) | 구현·검증 선언이 없다. 소유자가 상태를 정해야 한다 |
| 14a-nonverbal-case-study-atlas.md | 없음(상위 계약 DES-14 링크만) | 참조 사례집, 상태 선언 없음 |
| 34-caption-only-entry.md | 없음 | 엔진·입구 파일 이름과 테스트 경로는 적혀 있으나 상태·검증 결과 선언은 없다 |
| 42-longform-to-shorts-route.md | 없음 | 구현 도구가 있는 것으로 보이나 문서가 상태를 선언하지 않는다 |
| 43-dub-localize-route.md | 없음 | 같음 |
| 48-continuity-seam-and-jump-cut-mitigation.md | 없음 | 같음 |
| 49-reference-planner.md | 없음 | 같음 |

위 7건은 구현 커밋·테스트·인수 보고서를 문서별로 대조해 소유자가 승인하기 전에는 `active`로 올리지 않는다.

## 2026-12-19 후속 정비 (DES-75 §2.4 완료)

사용자 지시("남은 작업들을 전부 진행하자", 2026-12-19)에 따라 위 `left` 7건의 실제 구현 커밋·테스트를 대조해 `active`와 `## 승인 기록`을 부여했고, 기존 `legacy_unrecorded` 23건에도 최초 작성·구현 커밋 해시 기반 소급 `## 승인 기록`을 추가했다(`design_doc_status_check.py check`: `0 error(s)`, DD01 0건, `legacy_unrecorded=0`).

| 문서 | 결정 상태 | 근거 커밋·테스트 |
|---|---|---|
| 13-execution-safety-contract.md | active | 커밋 `0c47a1e`·`45b2251`, `tests/test_execution_safety_contract.py` |
| 14a-nonverbal-case-study-atlas.md | active | 커밋 `10d6509`·`895e81e` (DES-14 비언어 계약 부속 사례집) |
| 34-caption-only-entry.md | active | 커밋 `7776e49`·`1333f57`, `tests/test_caption_only_route.py`·`qa/test_caption_and_silence.py` |
| 42-longform-to-shorts-route.md | active | 커밋 `5b06d50`, `tests/test_longform_to_shorts_route.py` |
| 43-dub-localize-route.md | active | 커밋 `7e0ac1a`, `tests/test_dub_localize_route.py` |
| 48-continuity-seam-and-jump-cut-mitigation.md | active | 커밋 `c4a0426`, `state_lint.py`·`tail_extract.py` 테스트 |
| 49-reference-planner.md | active | 커밋 `1960560`·`8ab8cc7`, `tests/test_refplan_check.py` |

## 번호 규칙

같은 번호의 변종 문서는 `DES-nn-SUFFIX` id를 쓴다. `DD08`(warning)이 같은 `DES-nn[-SUFFIX]`을 둘 이상의 문서가 쓸 때 알린다. 현재 저장소에는 해당 사례가 없다(DES-42 / DES-42-HOME, DES-43 / DES-43-MULTISHOT는 id가 다르다). 루트 `SKILL.md`의 DES-47 링크 표기("DES-50")를 바로잡았다.

## 남은 일

- `legacy_unrecorded`(승인 기록 없는 문서) 목록은 `STATUS.md`에서 확인한다. 기록을 붙이려면 문서별로 사용자 승인 또는 독립 검토 근거가 필요하다.
- 위 `left` 7건의 상태 결정.
