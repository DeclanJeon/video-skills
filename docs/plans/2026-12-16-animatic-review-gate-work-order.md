# 작업지시서 — 2026-12-16 애니매틱(가편집본) 검수 게이트 ANIM / QA-A

- 설계 정본: `video-preproduction-skills/docs/design/64-animatic-review-gate-contract.md` (`DES-64`, `draft-r1`)
- 설계 문서: `docs/superpowers/specs/2026-12-16-animatic-review-gate-design.md`
- 구현 계획: `docs/superpowers/plans/2026-12-16-animatic-review-gate.md`
- 진행률 = 완료 항목 수 / 전체 항목 수.

## 항목

| ID | 배치 | 작업 | 산출물 | 검증 | 상태 |
|---|---|---|---|---|---|
| A-01 | B0 | DES-64 계약서·설계 문서 정립, STATUS.md 재생성 | `video-preproduction-skills/docs/design/64-animatic-review-gate-contract.md`, `STATUS.md` | `scripts/design_doc_status_check.py check` | [x] |
| A-10 | B1 | `cp2/ids.py` QAR 문법 `[1-5AF]` 확장 (`QAR-A`) | `video-preproduction-skills/scripts/cp2/ids.py` | `test_ids.py` + 신규 QAR-A 테스트 | [x] |
| A-20 | B1 | `cp2/animatic_gate.py` 순수 판정기 (`evaluate`, 해시·키 헬퍼) | `video-preproduction-skills/scripts/cp2/animatic_gate.py` | `tests/test_animatic_gate.py` | [x] |
| A-30 | B2 | `scripts/animatic_review.py` `build`/`pack` (버전 디렉터리·멱등·양자화·검수 시트·PTS 프레임) | `video-preproduction-skills/scripts/animatic_review.py` | `tests/test_animatic_review.py` | [x] |
| A-31 | B2 | `record`/`verify` + `review.json` 아카이브 + `qa/QAR-A-rN.md` | 위 파일 | 테스트 (0/1/3, 승계, 거부 케이스) | [x] |
| A-40 | B3 | `stage_gate.py`: `PRE_STAGES`/`GATE_STAGES`/`QAR_STAGE`/`ANIM` 분기 + `QA-A` 교차 검증 | `video-preproduction-skills/scripts/cp2/stage_gate.py` | `qa/test_stage_gate.py` | [x] |
| A-50 | B3 | `stage_bridge.py`: `STAGES`/spec 2개/`next_stage` 갱신/`inspect`/`plan` revise 정지 | `scripts/stage_bridge.py` | `qa/test_stage_bridge.py` | [x] |
| A-60 | B3 | `qa/pre_fixtures.py` ANIM/QA-A 합성 + 영향 테스트 갱신 | `qa/pre_fixtures.py` 등 | `qa/test_stage_*.py`, `test_entry_lock.py` | [x] |
| A-70 | B4 | 오케스트레이터·부서 스킬·계약 문서·README·CHANGELOG 갱신 | `SKILL.md`, `references/phase-contract.md`, 부서 SKILL, DES-15/36/01/03, README, CHANGELOG | `md-links`, `check-skills` | [x] |
| A-90 | B4 | 전체 게이트 검증 및 진행률 마감 | 이 파일 | `python3 qa/run_gates.py --quick` 통과 | [x] |

## 진행률

완료: 10 / 10 항목 (100%)

## 차단 기록

(없음)
