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
