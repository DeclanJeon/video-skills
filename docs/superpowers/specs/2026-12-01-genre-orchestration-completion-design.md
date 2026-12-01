# 장르 인식 오케스트레이션 — 연결·계약·검수 완성 설계

- 문서 상태: `draft-r1` · 작성일: 2026-12-01 · 선행: [총괄 설계](2026-12-01-genre-aware-orchestration-design.md), DES-18~21, 구현 M0~M4(`genre_profile.py`, `gdk_*`)
- 범위: M0~M4가 **만들어 낸 것을 파이프라인에 연결**하고, 비어 있던 **계약·검수 경로**를 채운다. 새 크루 스킬은 만들지 않는다.

## 1. 남은 문제와 해결 (한눈에)

| # | 문제 | 해결 | 기계 검증 |
|---|---|---|---|
| W1 | 감독이 DIR을 만들어 콜시트에 붙이는 절차가 없다 | `scripts/genre_dir.py build`: GPR·DIR 파일과 콜시트 필드(핀)를 한 번에 생성 | 산출 파일·핀 형식·결정성 테스트 |
| W2 | 부서가 DIR을 읽고 지켰는지 알 수 없다 | 부서 스킬 `입력`/`자체 점검`에 1문장, 납품 양식에 `genre_conformance` | `genre_dir.py lint`: 미응답 must/never, 사유 없는 이탈, 낡은 핀, 금지어 |
| W3 | `never`(시대착오 소품 등)가 문장일 뿐 검사되지 않는다 | `never` 지시에 `terms`(금지어)를 붙이고 산출물 텍스트를 스캔 | 금지어 검출·이탈 면제 테스트 |
| W4 | 신규 경로 3종에 전용 계약이 없다 | DES-25(만화·모션코믹)·DES-26(2D)·DES-27(3D) 작성, 경로 출력에 `contract` 상태 포함 | `medium_gap`이 계약 상태에서 파생되는지 테스트 |
| W5 | 카드 `must`가 근거 없이 올라갈 길이 없다 | `gdk_review.py`: 사람 검수용 내보내기 + 결정 적용. 검수 통과 지시는 `must` 허용 | 승격·반려·미등록 id 거부 테스트 |
| W6 | 설계 문서가 구현과 어긋난다 | DES-18/20 구현 현황 갱신 | 링크 검사 |

## 2. 설계 결정

### 2.1 W1 — `genre_dir.py build`
입력은 요청 문장(또는 GPR 파일). 출력 디렉터리(예: 프로젝트 `00_brief/`)에:
```
GPR.json                 # 판정 결과 전체 + sha256
DIR/<부서>.json          # 지시가 1개 이상인 부서만. gdk_query 출력 그대로
index.json               # 핀·콜시트 필드·충돌·갭 요약
```
`index.json.call_fields[<부서>] = {genre_profile: "GPR@<sha7>", craft_refs: ["DIR-<부서>@<kb_version>"], medium_gap: bool}` — 감독은 이 값을 콜시트에 그대로 옮긴다. 같은 입력·같은 카드면 byte 동일(핀 안정). **충돌(`conflicts`)이 있으면 감독이 RUL로 판정하기 전까지 `index.json.ready=false`.** 질문(`question`)이 있으면 `ready=false`와 질문 내용을 담는다(사용자 답 전에는 DIR을 확정하지 않는다).

### 2.2 W2·W3 — 납품 준수와 `lint`
- 납품 양식에 `genre_pin`(받은 핀)과 `genre_conformance: {followed: [id…], deviated: [{id, reason}]}`를 추가한다.
- `lint --index index.json --dept D --dlv DLV.yaml [--text 산출물…]`
  1. **핀 일치**: DLV `genre_pin`이 index의 해당 부서 핀과 같아야 한다(다르면 `stale_pin`).
  2. **응답 완전성**: DIR의 `must`/`never` id가 모두 `followed` 또는 `deviated`에 있어야 한다. 모르는 id는 오류.
  3. **이탈 사유**: `deviated` 항목은 비어 있지 않은 `reason`이 필요하다. `never`를 이탈하면 경고(감독 승인 필요)로 표시한다.
  4. **금지어 스캔**: `terms`를 가진 `never` 지시는 `--text` 파일에서 금지어를 찾는다. 발견되면 오류. 해당 id가 `deviated`면 면제(경고).
- 종료 코드: 오류 있으면 1. `should/may`는 응답을 요구하지 않는다(기록 부담을 `must/never`에 집중).
- `production-qa`가 QA2에서 부서별로 호출한다. 자동 통과는 준수의 증명이 아니다(금지어는 문자열 검사일 뿐이다) — 문서에 명시한다.

### 2.3 W4 — 신규 경로 계약
경로 출력에 `contract: {doc, status}`를 넣고 `medium_gap = status != "implemented"`로 **파생**한다. 계약 문서는 `draft`이므로 3개 경로는 계속 `medium_gap=true`로 나가되, 감독은 계약 문서를 읽고 부서 지시에 반영한다. 계약 문서가 규정하는 것: 진입 조건, 단계별 변경(P2~P7), 사용하는 기존 산출물과 추가 필수 필드, 게이트, 정지 조건, 폴백. **실행 도구가 없는 항목은 "도구 미구현"으로 적고 가정하지 않는다.**

### 2.4 W5 — 카드 검수
`gdk_review.py export`가 카드·지시를 검수용 Markdown으로 낸다(근거 수준·강도·규칙·클리셰 위험). `apply decisions.yaml`은 `{id: {decision: approve|revise|reject, note}}`를 반영한다: approve → `reviewed_by`/`reviewed_at` 기록(카드의 모든 지시가 승인되면 카드 `status: reviewed`), revise → `review_note` 기록, reject → 지시 삭제. 검증기는 `reviewed_by`가 있는 지시에 한해 `confidence=I`의 `must/never`를 허용한다. 검수자는 사람이어야 하며 도구는 승인을 만들어 내지 않는다.

## 3. 비목표
- 부서 지시의 **효과** 검증(장르답다는 블라인드 비교). 사람 평가 없이는 불가.
- 새 연출 지식의 영상 분석 도출(파일럿 결과 미확정).
- 만화·2D·3D 경로의 실행 도구(프리비즈 연동, 모델 시트 린트 등).

## 4. 완료 기준
1. `genre_dir.py build/lint` 테스트 통과, 기존 테스트 회귀 0(기존 `leak_scan` 1건 제외).
2. 감독·18개 부서·`production-qa`·DLV·CALL 문서 변경이 추가 전용이며 `check_skills.py` 오류 0.
3. 요청 한 줄 → `build` → 가짜 납품 → `lint` 통과/실패까지 한 번에 도는 통합 테스트.
4. DES-25~27 존재, 링크 유효, `medium_gap`이 상태에서 파생.
