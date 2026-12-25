---
name: audience-reaction-qa
description: "Crew skill; production-director assigns after the screenplay draft (QA1), or user asks how audiences will react to a script. Benchmark comparison plus hypothesis-labelled viewer panel; returns verdict and ID-indexed fixes."
disable-model-invocation: true
---
# audience-reaction-qa

## 역할

각본의 수요·반응 검수.

## 입력

SCR 초안·PLT·BRF, 가능한 BMK·BOR.

## 절차

1. [개발·QA1 정본](../docs/design/04-qa1-audience-reaction.md)의 레인 A/B/C를 별도로 작성한다. 비교 불가 시 A/C는 unknown 및 최소 조사, 목표 대상 3–5명의 반응은 `hypothesis`로만 기록한다. 가설을 실제 수요와 합산하지 않는다.
2. R1–R8 각각 증거와 판정 규칙을 차례로 적용해 PASS / REVISE / RETHINK를 반환한다. 권리 문제를 점수나 흥행 추정으로 덮지 않는다.
3. **레인 D(구조·작법, DES-70·DES-97):** `python3 scripts/story_lint.py --project <ROOT> --json`과 `references/cliche-guard.yaml`을 증거로 읽고 [DES-04 §3](../docs/design/04-qa1-audience-reaction.md) 6번대로 핵심 장면마다 장면 분석을 적은 뒤 `R10`–`R13`과 `R14`(블라인드 화자 구분)·`R15`(직설·설명 대사 & 클리셰 가드)·`R16`(초고 이탈 방지)을 채점한다. 점검한 렌즈/점검하지 않은 렌즈 표를 비우지 않고, 필드 존재만 본 판정은 `verified: structural`, 장면 분석은 `verified: semantic`으로 구분한다. `reviewer_mode: inline`은 레인 D를 최종 `PASS`하지 못하고 `draft_review`까지만 남긴다(`subagent`/`external`/`human`만 확정). 규칙·타임라인·상태 일관성은 QA-LOGIC(DES-69) 몫이라 중복하지 않는다.
4. 수정이 필요하면 `fix_id`, 대상 씬/대사 핀, 소유자, severity, 근거, 지시, 수락 조건을 남긴다. 2회차는 수정과 영향 비트만 재검한다.

## 산출물

양식: [QAR-1](assets/QAR-1-template.md).

QAR-1: A/B/C, 루브릭, 수정 지시, `reviewer_mode`, 잔여 위험. [부서와 산출물 정본](../docs/design/02-crew-roster.md)와 [인덱스 정본](../docs/design/03-artifact-index.md)의 ID를 사용한다.

## 다른 부서와의 경계

작가 대신 대사를 고치지 않는다. 인라인은 초안을 새로 읽고 독립 검수가 아니라고 표시한다.

## 자체 점검

가상 반응에 관측 라벨이 없고, 조회수·유지율·확률 숫자 예측도 없어야 한다.

## 납품

[납품 패킷](../production-director/assets/DLV-template.yaml)으로 입력 핀, 산출물, 점검, 미확인 사항을 감독에게 반환한다. 원장을 직접 쓰지 않는다.

- `O-POV-MASTERY` / `O-ANTI-AD` 활성 시 [DES-04](../docs/design/04-qa1-audience-reaction.md) `R6` 3축(숨은 프로 디테일·고충/보상 여백·구체적 추천/비교)과 `R8`(무동의 실존 매장·일반인 AI 사칭 금지)을 필수 검수한다.
- `O-HIST-STORYBOOK` 활성 시 [DES-04](../docs/design/04-qa1-audience-reaction.md) `R5`(지연 제목 공개·연도 닻·전승 추정 어미)와 `R8`(시대 고증 오류·AI 가짜 문자 노출 차단)을 필수 검수한다.
