# video-skills 완성률 100% 리매디에이션 설계 스펙

- 작성일: 2026-12-06
- 상태: `active-progress` — 진행 중 갱신되는 작동 설계
- 작업지시서: [2026-12-06-completion-100.md](../plans/2026-12-06-completion-100.md)
- 진행률 정본: `qa/completion-progress.json`
- 진행률 보고 명령: `python3 qa/completion_report.py --format text`

## 1. 목적과 범위 판정

목적은 2026-12-06 QA에서 확인한 "테스트는 많지만 완성이라 부를 수 없는 이유"를 제거하고, 앞으로 완성률을 주장이 아니라 **작업 단위·증거·게이트로 계산되는 수치**로 유지하는 것이다.

이 스펙의 100%는 "video-skills가 앞으로 만들 수 있는 모든 영상 형식을 실사용 수준으로 완성했다"는 뜻이 아니다. 그 범위는 외부 유료 생성, 사람 시청·청취, 권리 발급, 플랫폼 게시, 공급자 정책 확인이 필요해 이 저장소 내부 작업만으로 닫을 수 없다. 따라서 이 스펙의 100%는 아래 세 가지를 뜻한다.

1. **저장소 내부에서 닫을 수 있는 QA 리매디에이션이 모두 끝난다.**
2. 외부 승인·사람 지각 검수가 필요한 항목은 숨기지 않고 `external_validation`으로 분류해 진입 조건과 증거 요구를 문서에 고정한다.
3. 완성률은 문서 구절이 아니라 `qa/completion-progress.json`의 작업 상태와 게이트 결과로 계산한다.

즉 이 마일스톤의 완료 조건은 **정직하게 닫을 수 있는 것은 닫고, 못 닫는 것은 계약상 미검증/외부 검증으로 차단되게 만드는 것**이다. 외부 검증을 했다고 거짓 주장하는 것은 실패다.

## 2. 기준선 측정(2026-12-06 QA)

측정 당시 결과:

- quick gates 13/13 통과.
- pre 1018 + prod 250 + root 272 + genre-kb 29 + caption standalone 10 통과.
- post pytest 599/599 통과, caption-direction pytest 290/290 통과.
- `post-acceptance` 실패: 테스트 실패가 아니라 source/spec/schema execution snapshot 불일치.
- `basedpyright`: prod 11 errors, post 458 errors. 타입검사는 `qa/gates.toml`에 없음.
- DES-40 광고 구현은 working tree에만 있는 50파일 +5397/-15 변경분이며 신규 파일은 intent-to-add 상태.
- ad trial은 텍스트 QA2와 P5 이미지 일부까지 갔지만 P5B_VOICE 승인/단가에서 정지, P6·포스트 미검증.
- DES-25~27은 계약만 있고 전용 강제 도구가 없음.
- DES-39 previs 번들은 작동하지만 `previs_i2v` fallback 실행 미구현, 카메라 이동량 재현 불안정.
- `GEN-01` JSON 기준선과 `GEN*.md` 파일 게이트가 실제로 충돌.

이 QA의 정성 판정은 **72/100**이었다. 이 숫자는 재현 가능한 계산이 아니라 초기 진단이다. 이후 보고는 그 정성 점수를 그대로 쓰지 않고 작업 완료율을 사용한다.

## 3. 완성률 계산 규칙

- 원장은 `qa/completion-progress.json`이다.
- 총 가중치는 정확히 100이다.
- 각 작업은 `pending | in_progress | done | blocked_external | obsolete` 중 하나다.
- 완성률은 `done` 작업 가중치의 합이다. `blocked_external`은 완료로 세지 않지만, 외부 검증 항목이 원래 scoring scope 밖으로 명시된 경우에만 총 가중치 100 계산에서 제외한다.
- `done`은 코드·문서 존재만으로 인정하지 않는다. 각 작업의 `done_when`에 적힌 명령 또는 산출물이 존재하고, 관련 게이트가 통과해야 한다.
- 진행률 보고 스크립트는 가중치 합계, 상태별 합계, 완료율, 다음 실행 작업을 출력한다. 사람이 수치를 손으로 고치는 것은 금지다.

## 4. 스코어링 작업 스트림

| 스트림 | 가중치 | 완료 의미 |
|---|---:|---|
| C1 진행률 거버넌스 | 8 | 스펙·지시서·원장·보고 스크립트·회귀 테스트가 저장소에 있다 |
| C2 DES-40 저장소 확정 | 12 | 광고 변경분이 CSV 위생까지 정리되어 커밋 가능한 인덱스/커밋 상태이고 quick gates가 통과한다 |
| C3 포스트 수락 증거 현재화 | 8 | 현재 post pytest JUnit과 source/spec/schema snapshot이 일치해 post-acceptance가 통과한다 |
| C4 타입검사 복구 | 14 | prod/post basedpyright가 0 error이고 full/quick 게이트에 타입검사가 등록된다 |
| C5 GEN-01 계약 충돌 해소 | 10 | 기준선 JSON과 단계 게이트 요구가 하나의 명확한 계약으로 통합되고 회귀 테스트가 있다 |
| C6 DES-25~27 지원 경계 확정 | 12 | 세 매체 경로가 "전용 검사 도구 있는 지원" 또는 "수동 계약 지원"으로 명확히 분리되고 라우터·브릿지가 그대로 강제한다 |
| C7 previs fallback 및 위험 게이트 | 12 | `previs_i2v` fallback 실행 경로가 구현되거나 계약상 제거되고, 카메라 불안정성이 자동 경고/차단된다 |
| C8 광고 파이프라인 로컬 잔여 결함 | 12 | consumes anchor, ledger bump, speech gate 잔여 권고, 카드/문서 형식 불일치 등 외부 승인 없이 가능한 결함이 닫힌다 |
| C9 최종 회귀와 문서 정확성 | 8 | quick/full 게이트, md-links, acceptance, typecheck가 현재 상태로 통과하고 README/CHANGELOG가 현재성 있게 갱신된다 |
| C10 세션·지식 기록 | 4 | 결정·교훈·미해결 외부 검증이 second-brain과 저장소 문서에 기록된다 |

## 5. 전체 작업 카탈로그

### C1 진행률 거버넌스 — 8점
- C1.1 본 스펙 작성 — 2
- C1.2 작업지시서 작성 — 2
- C1.3 `qa/completion-progress.json` 초기 원장 작성 — 1
- C1.4 `qa/completion_report.py`와 테스트 작성 — 2
- C1.5 진행률을 지시서에 반영하는 갱신 절차 고정 — 1

### C2 DES-40 저장소 확정 — 12점
- C2.1 50개 변경 파일의 소유·중복·의도를 확인하고 브랜치로 확정 — 2
- C2.2 두 CSV의 BOM/CRLF를 정리하고 파싱 회귀 추가 — 2
- C2.3 intent-to-add 상태 해소 및 커밋 가능한 인덱스 확정 — 2
- C2.4 DES-40 계획서 체크박스를 실제 구현·테스트와 대조해 정확히 갱신 — 2
- C2.5 빠진 DES-40 문서/테스트가 있으면 보완하고 quick gates 통과 — 3
- C2.6 광고 기능 커밋 — 1

### C3 포스트 수락 증거 현재화 — 8점
- C3.1 현재 post pytest JUnit을 `current-test-results.xml`로 반영 — 2
- C3.2 `current-test-scope.json`을 현재 source/spec/schema로 재생성 — 2
- C3.3 post-acceptance가 통과하는지 확인 — 2
- C3.4 왜 snapshot이 stale이었는지 CHANGELOG/운영 문서에 기록 — 2

### C4 타입검사 복구 — 14점
- C4.1 production의 `cp2` 동적 import 경로/타입 계약을 명시해 11 errors 제거 — 4
- C4.2 postproduction caption assets import가 타입검사에서 해석되게 정리 — 4
- C4.3 `repair.py`, `cli_caption.py` 등 남은 strict typing 오류 제거 — 4
- C4.4 basedpyright prod/post 게이트를 `qa/gates.toml`에 등록 — 2

### C5 GEN-01 계약 충돌 해소 — 10점
- C5.1 실제 호출부(`prompt_lint`, `stage_gate`, refplan/GMF) 기대를 조사해 단일 계약 선택 — 3
- C5.2 선택한 계약으로 게이트/린트/문서를 수정 — 4
- C5.3 두 형태의 GEN 입력에 대한 회귀 테스트 추가 — 3

### C6 DES-25~27 지원 경계 확정 — 12점
- C6.1 세 경로별 최소 필수 산출물과 검사 가능한 필드를 계약에서 추출 — 3
- C6.2 `stage_bridge`가 해당 route일 때 DES-25~27을 mandatory read로 강제 — 3
- C6.3 검사 가능한 최소 lint를 구현하거나, 구현하지 않는 항목을 명시적 manual gate로 강제 — 4
- C6.4 라우터 `contract.status`와 문서 상태를 실제 구현 상태에 맞게 갱신 — 2

### C7 previs fallback 및 위험 게이트 — 12점
- C7.1 `previs_i2v` fallback 실행 단계 구현 또는 계약에서 제거 — 5
- C7.2 카메라 이동량 재현 불안정성을 위험 필드/QA 게이트로 표면화 — 3
- C7.3 누수 자동 지표의 최소 보조 신호 구현 또는 manual-only 명시 — 2
- C7.4 DES-35/39 문서와 테스트를 현재 결과로 갱신 — 2

### C8 광고 파이프라인 로컬 잔여 결함 — 12점
- C8.1 consumes-level anchor(`SCR@v1#S01`) 설계·구현 여부 결정 및 구현 — 4
- C8.2 `ledger.py bump` 단계 순서 재등록 도구 구현 — 4
- C8.3 `panels` 필드 형식 문서 불일치 정리 — 1
- C8.4 광고 speech gate 잔여 권고(TL05/AL09 정합) 점검 및 보강 — 2
- C8.5 A2/A3 아키타입 최소 라우팅/린트 fixture 검증 — 1

### C9 최종 회귀와 문서 정확성 — 8점
- C9.1 quick gates 통과 — 2
- C9.2 full gates 통과(post pytest, caption pytest, post-acceptance, typecheck) — 3
- C9.3 README/CHANGELOG의 과거 성적표를 현재 결과로 갱신 — 2
- C9.4 완성률 100% 보고 및 남은 external validation 목록 발행 — 1

### C10 세션·지식 기록 — 4점
- C10.1 결정·교훈 second-brain capture — 2
- C10.2 작업 종료 시 agent run log와 다음 세션 재개점 기록 — 2

## 6. 외부 검증 백로그(점수 계산 밖)

아래는 저장소 내부에서 닫을 수 없으므로 완료율을 올리기 위해 거짓 완료 처리하지 않는다. 각 항목은 사용자 승인/외부 비용/사람 지각 검수가 있어야만 수행한다.

- 실제 유료 TTS·보이스 클론과 `AP-AUD` 승인 기반 광고 P5B_VOICE 이후 진행.
- 실제 영상 생성 `AP-VID`, 공급자 크레딧 소모, P6/P7/포스트 실사용 검증.
- 실제 작품 전구간 사람 시청·청취.
- gemflow/Gemini/Lyria 산출물 상업 이용 약관의 법적·정책적 확인.
- 각 영상 생성 모델의 native audio/voice reference/cap 실측.
- 플랫폼 업로드·게시·수익화 정책 확인.

## 7. 설계 결정과 근거

1. **점수는 제품 품질이 아니라 리매디에이션 진행률이다.** 실제 품질은 게이트와 외부 검증이 따로 증명한다. 이렇게 분리하지 않으면 100%가 과장 광고가 된다.
2. **외부 승인 항목은 점수 밖으로 둔다.** 사용자 승인 없이 유료 생성이나 게시를 하면 안전 계약 위반이다. 대신 진입 조건과 미검증 라벨을 강제하는 것이 저장소 내부 완료다.
3. **DES-25~27은 전면 구현과 정직한 수동 계약 사이에서 증거 기반으로 결정한다.** 자동 검사 가능한 최소 필드만 도구화하고, 나머지는 implemented인 것처럼 꾸미지 않는다.
4. **커밋은 작업 단위별로 나눈다.** DES-40 기존 WIP를 먼저 확정하지 않으면 이후 타입검사/게이트 변경과 섞여 리뷰 불가능해진다.
5. **진행률 원장은 추적 파일이다.** `.superpowers` scratch가 아니라 저장소 QA 자산으로 둬 다음 세션이 같은 기준으로 재개한다.

## 8. 위험과 완화

| 위험 | 완화 |
|---|---|
| 다른 세션이 만든 DES-40 WIP와 충돌 | 파일 내용을 바꾸기 전 현재 테스트와 문서를 대조하고, 별도 브랜치에서 커밋 단위를 나눈다 |
| 타입검사 458 errors가 대부분 import 연쇄 | 먼저 경로/설정 문제를 분리해 실제 strict typing 오류만 남긴다 |
| acceptance snapshot을 습관적으로 갱신해 증거 의미를 잃음 | 방금 통과한 JUnit과 현재 소스가 같은 시점임을 확인한 뒤에만 갱신하고 문서에 기록한다 |
| 매체별 린트가 허구의 필드를 강제 | 계약 문서에 실제로 있는 산출물만 검사하고, 해석이 필요한 항목은 manual gate로 남긴다 |
| 완성률 숫자를 억지로 올림 | `done`은 명령·테스트·게이트로만 인정하고 blocked/external은 점수 밖에 명시한다 |

## 9. 현재 진행률 기록

- 2026-12-06 초기: 리매디에이션 작업 0/100. 정성 QA 72/100은 참고값일 뿐 공식 진행률이 아니다.
