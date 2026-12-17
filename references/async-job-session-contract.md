# Async job-session contract v1

장시간 렌더·생성·검수 작업을 원격 터미널, 모바일 승인 화면, 큐 워커로 옮길 때 공통으로 쓰는 최소 상태 계약이다. 특정 앱(Rex/Happier/Orca 등)에 종속되지 않는다.

## 필수 필드

- `job_id`: 사람과 ledger가 참조하는 stable id
- `state`: `queued|running|input_needed|completed|failed|cancelled`
- `resume_token`: 재연결 시 세션을 다시 찾기 위한 opaque token
- `output_tail`: 최근 로그/산출 상태 요약
- `input_needed`: `input_needed` 상태에서 필수. `prompt`와 `payload_schema`를 가진다
- `approval`: 승인 envelope. 요청된 schema와 일치해야 하며 `approved_by`, `decision`이 필요하다

## 안전 규칙

1. 승인 payload는 승인 요청의 schema를 그대로 채운다. free-text 승인만으로 render을 진행하지 않는다.
2. terminal state에서는 추가 input을 요청하지 않는다.
3. remote adapter는 install/consent와 권한 범위를 별도로 게이트한다.
4. job session은 실행 증명이 아니라 재연결·승인 가능한 상태 봉투다. 최종 render은 기존 QA 게이트를 따른다.

## 진행 보고 필드 (선택, 18회차)

긴 생성·렌더 중 침묵과 숫자 날조를 막기 위한 선택 필드다. 없어도 계약 위반이 아니다.

- `started_at`: ISO-8601 시작 시각 (null = 미기록)
- `completed_cuts` / `total_cuts`: 완료/전체 컷 수 (completed ≤ total)
- `last_reported_at`: 마지막 진행 보고 시각 (중복 보고 억제용)
- `eta_s`: 남은 시간 추정(초). 근거(표본·기준값)가 없으면 비워 둔다

보고 트리거는 **컷 완료 이벤트** 하나로 단순화한다(비율+절대시간 이중 조건 금지).
보고 문구는 상태 필드에서 계산된 수치만 쓰는 고정 템플릿이다:
`{total}컷 중 {completed}컷 완료, {경과} 경과, 남은 시간 약 {eta}` —
`eta_s`가 비면 `남은 시간 미산출`로 고정해 임의 추측을 차단한다.
시간 추정은 승인 게이트의 차단 조건이 아니다.
