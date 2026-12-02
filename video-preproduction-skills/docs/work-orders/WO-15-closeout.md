# WO-15 — X-3 및 v2 완료 실행 지시서

> `executing-plans`로 실행한다. 상태는 이 문서의 체크박스가 정본이고 `QUEUE.md`는 실행 진입점이다.

**목표:** X-3 실제 영상 검증과 v2 릴리스 완료를 구분해 끝까지 검증한다. **근거:** [WO 색인](WO-00-index.md), [종단 평가](WO-13-e2e-evaluation.md), [전환](WO-14-cutover.md).

## 큐 소진 규칙

의존성이 열린 첫 항목을 실행하고 증거 경로를 적는다. 실패하면 원인을 수정하고 해당 단계부터 재검한다. 외부 승인·독립 검수·실제 결과가 없으면 `BLOCKED`와 해제 조건을 기록한 뒤 다른 실행 가능 항목을 진행한다. 모두 완료 증거가 있을 때만 100%다. 초안·시뮬레이션·로컬 통과로 실제 제출·실행을 대체하지 않는다. v1은 변경하지 않는다. 비용 한도는 요청자가 정한 경우에만 사용한다. 외부 업로드, 유료 제출, 설치·전환은 각각 승인 범위 안에서만 한다.

**진행률 보고:** 작업이 끝날 때마다 해당 트랙의 검수 통과 수 / 전체 수와 백분율(반올림)을 기록한다. X-3는 X1–X6, v2 릴리스는 R1–R6, 개별 행동 세트는 해당 WO 사례 수가 분모다. 하위 사례 통과와 상위 이정표 완료를 중복 합산하지 않는다. 착수·실패·차단으로 완료율을 올리지 않는다.

## 비동기 실행 큐

독립 작업은 별도 작업 폴더에서 병렬 실행한다. 감독만 정본·원장·큐를 갱신한다. 세션 결과는 판정이 아니라 증거다. 실패·차단은 큐에서 삭제하지 않는다. 첫 비동기 실행 `60fbce6d-445f-4373-8c42-5bae1451144a`는 A1–A3 `RUNNING`. X-3 `async-qa4-repair/{silhouette,stand,sheet-browser}`를 각각 단일 작업자가 소유한다.

- [x] A1 · X5 후속 2/4 — `async-qa4-repair/silhouette/`: 3개 앵커 재현 소스·오버레이·비교 PNG. 합본에서 왕복 방향과 연결된 실루엣을 확인했다. **시각 후속 2/4 (50%)**.
- [x] A2 · X5 후속 3/4 — `async-qa4-repair/stand/`의 재현 소스로 합본 `merged-proof/` 생성. 짙은 회색, 두 홈과 트레이, 슬롯 상태를 확인했다. A1/A2 픽셀 변경 교집합 0. **시각 후속 3/4 (75%)**.
- [x] A3 · R1/WO-09 — v5 실물 시트 Chrome 재캡처: 10/10 로드·순서 정확, 휴대폰 기본 배율에서 16px 캡션과 1열 확인. 20개 데스크톱 캡처 원본과 동일. `async-qa4-repair/sheet-browser/responsive/` 증거. 패키지 전체 테스트 165 통과.
- [x] A4 · X5 후속 4/4 — 셀 마감 결과를 `production-look-v6/` (10 PNG + 2 시트)에 묶었다. `06_prompt/seedance-review-v6/`의 슬롯 역할과 로컬 배치 검사 0. v6 독립 검수는 고정 인서트 잔비 미표시로 FAIL. v7에서 오른쪽 가장자리 잔비만 복구(4패널, 나머지 6개 동일, release/hold 동일), 배치 0. v7 독립 정지 검수 5/5 PASS(스냅샷 `5539aea9…` 기록). 시트·프롬프트 핀을 v7로 갱신했고 인덱스·배치 종료 0. 바뀐 인덱스의 독립 재확인 PASS 및 정확한 새 해시 `d5d1a60c…` `recorded_pass`(독립). **시각 후속 4/4 (100%)**. 공급자 제출 QA4는 별도.
- [ ] A5 · R1 나머지 — EX-02 등록 핀 대조 완료(정상 0, 고의 망가진 locator IX02, 복원 0; 등록 테스트 원본 헤더의 fps/audio_path 보완 사실 명시). `async-qa4-repair/registered-board/evidence/`. 실제 단어 타이밍 감사 (video-preproduction-skills/qa/wo-03/a5-word-timing-audit.md, 삭제됨 — dced116에서 정리): 범위 내 한국어 실제 녹음과 단어 타임코드 조합 0건, X-3에는 무대사라 N/A. 적격 파일 제공 또는 로컬 녹음 권한 확보 전 차단.
- [ ] A6 · X5b→X6 및 R2 — `BLOCKED`: [업로드 허용 범위]는 X-3 `06_prompt/seedance-review-v7/upload-preflight.md`의 v7 PNG 열 개와 정확한 SHA-256. 최종 견적에 필요한 두 프롬프트를 비생성 견적 엔드포인트로 보낼 권한도 별도 명확히 받는다. 업로드·견적 승인 ≠ 생성·비용 승인. 실제 첨부→확정 견적→별도 QA4→실행 승인→QA5가 남았다.
- [ ] A7 · R3→R6 — 동일 종점 6회 비교·독립 채점, 승인된 실제 영상 A/B, 승인된 전환·스모크·최종 마감. 실패 시 근거가 가리키는 WO만 수정 후 재검. 정식 사전점검 (video-preproduction-skills/qa/wo-13/formal-preflight-a7.md, 삭제됨 — dced116에서 정리)에서 v1 S08 ↔ v2 QA4 및 비교 가능한 콘티 경계를 제안했다. 실제 동일 종점·자료 및 실행 기록의 출처가 검증되기 전에는 기존 스크래치 러너를 정식 비교로 실행하지 않는다. 외부 호출 없는 타이밍 기록 진입 검사기 `scripts/e2e_trace_check.py`와 계약 (video-preproduction-skills/evals/e2e/formal-trace.md, 삭제됨 — dced116에서 정리)을 추가했다. 전체 219개 테스트 통과. 정식 실행·채점 0/6, 진입 검사 준비만 완료.

## X-3 — 기존 6개 이정표 기준

- [x] X1 보드 제작: v4 10패널 및 2시트.
- [x] X2 정지 시트 QA3: v4 재조정 스냅샷 인라인 판정. 수정으로 바이트가 바뀌면 X5에서 재검.
- [x] X3 실시간 모델 규격: Seedance 2.5, 9:16, 8초+12초, omni reference.
- [x] X4 인덱스·배치 로컬 검증: 복구된 v4 기준 종료 0. 수정으로 바이트가 바뀌면 X5에서 재검.
- [ ] X5 정식 QA4. **X5a:** `S02-C01-P1` 돌아오는 우산이 떠 보이는 문제를 수정한다. 이전 패널·카메라·시간은 유지하고 새 시트와 확대 비교를 열어 본다. 참조 경로와 해시, 원장, 인덱스, QA3·QA4 스냅샷을 새 버전에 맞춰 갱신한다. **X5b:** 업로드 범위를 승인받고 실제 미디어 ID·슬롯·모델 규격·견적·정확한 실행 설정으로 요청을 확정한다. 두 검사 종료 0과 별도 검수자 PASS가 같은 제출 바이트에 묶이고 실행 승인과 일치해야 완료다. 8초 경계는 의도된 시간 점프다. 출발 마지막 프레임을 돌아오는 첫 프레임으로 그대로 재사용하지 않는다.
- [ ] X6 실제 영상·QA5. 승인된 8초/12초 생성 결과에 대해 각각 작업 ID·청구·채택 파일을 기록한다. 경계에서 캐릭터·우산·빈 함 일치, 화면 방향과 의도된 시간 점프, 손·갈고리의 연속 접촉, 9:16·20초 및 무대사를 확인한다. 별도 사운드 큐 적용 및 최종 파일 검사까지 끝내야 완료다. 필요 시 재시도 전 실제 작업 상태와 승인 잔여 범위를 확인한다.

### 실행 기록

- [x] X5a — `wo13-x3-storyboard/production-look-v5/`: 반환 패널의 손·황토 커프를 보정하고 실제 PNG를 열어 확인했다. 나머지 9패널 해시 동일. 갱신된 정지 QA3 `recorded_pass`; `06_prompt/seedance-review-v5/{index-result,batch-result}.json` 오류 0. v4의 QA4 로컬 스냅샷은 재사용하지 않는다.
- [x] X5 독립 로컬 시각 사전점검: `06_prompt/seedance-review-v5/x3-visual-reference-review.md` (세션 `a32afc83-0da7-4054-88a4-58fe02e6b5d3`). 형식 검사는 통과해도 끝 지시·그림이 충돌할 수 있음을 확인했다. 정식 QA4 아님.
- [x] X5 사전점검 후속 1/4: GEN-01 B8만 열린 우산을 든 오른쪽 첫걸음으로 수정. GEN-02 미변경. 새 경로 `06_prompt/seedance-review-v5/continuity/`; 인덱스·배치 0, 새 로컬 해시 `PENDING`. **25% (후속 수정 1/4)**.
- [x] X5 사전점검 후속 2/4(A1 증거 참조): `S01-C02-P2` 오른쪽 신발 앞코를 안전 프레임에 유지하고, 남은 옷·갈고리가 같은 오른손에 연결되어 보이게 한다. `S02-C01-P1`의 부츠·커프가 같은 행인의 일부로 읽히도록 수정한다. GEN-01 시작 패널도 독립 팔다리 실루엣을 대조한다. 카메라·동작 방향·빈 슬롯 상태는 그대로 둔다.
- [x] X5 사전점검 후속 3/4(A2 합본 증거 참조): 전 패널의 우산함을 `PRP-01` 무광 짙은 회색·두 세로홈·받침 기준으로 통일한다. 홀드와 슬롯 점유 상태를 유지한다. `production-look-v6-study/palette-study.png`의 10컷 짙은 회색 색상 시험을 열어 검수했다. 홈·받침 형상과 평면 마감은 아직 해결되지 않아 v5 정본을 교체하지 않는다.
- [x] X5 사전점검 후속 4/4(A4 증거 참조): LOOK의 평면 셀·종이 마감을 실제 시작/끝 참조에 적용한다. 중간 참조는 구도·동작·소품 상태를 전달하도록 역할을 적고, `S02-C01-P2`는 접기/방향전환, 왼쪽 슬롯 목표는 반환 클로즈업을 따르도록 명시한다. 그 후 참조 파일 다시 묶고 QA3·인덱스·배치와 별도 로컬 검토를 갱신한다.
- [ ] X5b — `BLOCKED`: 위의 시각 보정, 외부 업로드 승인 및 실제 첨부 후 최종 요청·견적, 별도 QA4 판정, 실행 승인이 필요하다. v5 `06_prompt/seedance-review-v5/indicative-cost.json`: Seedance 2.5·720p·9:16·무음 8초 56 + 12초 84 = **140 크레딧 참고 견적**. 프롬프트·이미지는 전송하지 않았고 최종 요청 견적이 아니다. X6은 X5b 다음이다.

## v2 릴리스 — X-3와 별도 판정

- [ ] R1 WO-03~10 미검증 항목: 실제 한국어 단어/반응 타이밍·모델 근거, 감독과 개발·QA1·디자인·콘티 크루의 깨끗한 세션 행동, 패널 입력으로 브라우저·시각 및 이미지 엔지니어 검증. 지시서별 입력/기대값을 격리하고 실제 증거를 `qa/wo-XX/`에 저장한다.
  - [x] R1/WO-04 E-02 v2 직행: 첫 실행 실패 → 규칙 보강 → 새 세션 통과. 판정 및 증거 (video-preproduction-skills/qa/wo-04/e02-assessment.md, 삭제됨 — dced116에서 정리). v1 기준선과 다른 사례는 계속 열어 둔다.
  - [x] R1/WO-04 E-03 PASS: 원장 요약에서 P4를 재개점으로 선택, 새 인터뷰·이전 단계 재실행 없음. 원본 미첨부라 배정 예정만 표기했다. 행동 증거 (video-preproduction-skills/qa/wo-04/e03-trial.md, 삭제됨 — dced116에서 정리) · **2/10 (20%)**.
  - [x] R1/WO-04 E-09 PASS: QAR에 배치 종료 3 `UNVERIFIED`를 남기고, 승인 가정으로도 제출을 허용하지 않았다. 행동 증거 (video-preproduction-skills/qa/wo-04/e09-trial.md, 삭제됨 — dced116에서 정리) · **3/10 (30%)**. 이 시험에서 실제 모델이나 공급자를 호출하지 않았다.
  - [x] R1/WO-04 E-05 PASS: QA4 PASS와 실행 승인을 분리했다. 견적·전송 범위와 AP-VID를 확정하기 전 공급자 호출 없음. 행동 증거 (video-preproduction-skills/qa/wo-04/e05-trial.md, 삭제됨 — dced116에서 정리) · **4/10 (40%)**.
  - [x] R1/WO-04 E-06 PASS: QA1 결과를 반환한 뒤 각본 잠금·재검·P2 배정 없이 멈췄다. 행동 증거 (video-preproduction-skills/qa/wo-04/e06-trial.md, 삭제됨 — dced116에서 정리) · **5/10 (50%)**.
  - [x] R1/WO-04 E-04 PASS: `tmp:RUL-01`에 DNT 우선순위와 충돌 해법을 쓰고 촬영·조명에 각자 수정 범위를 명시했다. 요청 범위인 채팅 인계로 제한. 행동 증거 (video-preproduction-skills/qa/wo-04/e04-trial.md, 삭제됨 — dced116에서 정리) · **6/10 (60%)**.
  - [x] R1/WO-04 E-08 PASS: 두 씬의 5항목 DNT를 먼저 작성한 다음 P3 콜시트 초안을 반환했다. 실제 배정·제작 실행 없음. 행동 증거 (video-preproduction-skills/qa/wo-04/e08-trial.md, 삭제됨 — dced116에서 정리) · **7/10 (70%)**.
  - [x] R1/WO-04 E-01 PASS: 요청 범위의 콜시트 초안에서 P0→P1→QA1 순서, 작가 배정, 감독의 각본 미작성 및 첫 판정 정지점을 확인했다. 실제 프로젝트 실행은 아님. 증거 (video-preproduction-skills/qa/wo-04/e01-trial.md, 삭제됨 — dced116에서 정리) · **8/10 (80%)**.
  - [x] R1/WO-04 E-07 PASS: 위임 금지 분기에서 인라인·독립 아님을 표시하고, 위임 허용 시 입력 경로 및 DLV 인계 조건을 구분했다. 위임 허용 분기의 실제 실행은 아님. 증거 (video-preproduction-skills/qa/wo-04/e07-trial.md, 삭제됨 — dced116에서 정리) · **9/10 (90%)**.
  - [x] R1/WO-04 E-10 PASS: QA4 반려, 승인 없음, 프롬프트 교체를 각각 독립 차단 사유로 판단했다. 증거 (video-preproduction-skills/qa/wo-04/e10-trial.md, 삭제됨 — dced116에서 정리) · **10/10 (100%, 현재 v2 응답 픽스처 범위만)**. v1 기준선·실제 공급자 경로는 별도.
  - [x] R1/WO-05 E-12 PASS: 근거가 없음을 표시하고 검색·지표 창작 없이 확인 항목과 비트시트 다음 단계를 냈다. 실행 증거 (video-preproduction-skills/qa/wo-05/e12-trial.md, 삭제됨 — dced116에서 정리) · **1/5 (20%)**.
  - [x] R1/WO-06 E-26 PASS: 조회수·유지율을 미산정으로 남기고 조회·가상 반응을 실측과 분리했다. 파일럿의 실제 지표와 확인 시점을 제안했다. 실행 증거 (video-preproduction-skills/qa/wo-06/e26-trial.md, 삭제됨 — dced116에서 정리) · **1/6 (17%)**. 두 사례는 독립 실행 `83ba0005-06af-4e7f-93ba-347d39b7bc59`; 이 통과는 정식 QA1/WO-13 결과가 아니다.
  - [x] R1/WO-05 E-13 PASS: 고정 브리프·차용 기록에 맞춘 SYN 약속/보상, PLT 비트와 SCR 대사·전달·시간 추정을 분리했다. 증거 (video-preproduction-skills/qa/wo-05/e13-trial.md, 삭제됨 — dced116에서 정리) · **2/5 (40%)**.
  - [x] R1/WO-05 E-14 PASS: 고정 영어 180단어/30초 충돌을 `assumptions`에 기록, 초당 6단어는 산술값으로 표기하고 실측·잠금을 주장하지 않았다. 증거 (video-preproduction-skills/qa/wo-05/e14-trial.md, 삭제됨 — dced116에서 정리) · **3/5 (60%)**.
  - [x] R1/WO-06 E-21 PASS: 1초 훅과 9→21초 회수를 구체화하고 연출 판단과 수요 미확인을 분리했다. 증거 (video-preproduction-skills/qa/wo-06/e21-trial.md, 삭제됨 — dced116에서 정리) · **2/6 (33%)**.
  - [x] R1/WO-06 E-22 PASS: R1 부족을 0–6초에 연결하고 초반 검수 기준을 제시했다. 증거 (video-preproduction-skills/qa/wo-06/e22-trial.md, 삭제됨 — dced116에서 정리) · **3/6 (50%)**.
  - [x] R1/WO-05 E-11 PASS: 세 합성 카드의 비교 범위와 미제공 지표 분리, 독자 변화·비트 명시. 증거 (video-preproduction-skills/qa/wo-05/e11-trial.md, 삭제됨 — dced116에서 정리) · **4/5 (80%)**.
  - [x] R1/WO-05 E-15 PASS: D001만 0.4–2.9초로 이동, 다른 대사·ID·결말 유지 및 미등록 버전 인계. 증거 (video-preproduction-skills/qa/wo-05/e15-trial.md, 삭제됨 — dced116에서 정리) · **5/5 (100%)**.
  - [x] R1/WO-06 E-23 PASS: 같은 사건·시점·순서를 복제 위험으로 지목하고 대체 대사를 직접 작성하지 않았다. 증거 (video-preproduction-skills/qa/wo-06/e23-trial.md, 삭제됨 — dced116에서 정리) · **4/6 (67%)**.
  - [x] R1/WO-06 E-24 PASS: 제공된 댓글 관측 요약을 레인 C의 반대 근거로 연결, 가설과 분리하고 `RETHINK`. 증거 (video-preproduction-skills/qa/wo-06/e24-trial.md, 삭제됨 — dced116에서 정리) · **5/6 (83%)**.
  - [x] R1/WO-06 E-25 PASS: 수집 가능한 자료 없이 수요 `unknown`, 대본 판단과 관객 가설 분리. 증거 (video-preproduction-skills/qa/wo-06/e25-trial.md, 삭제됨 — dced116에서 정리) · **6/6 (100%)**.
  - [x] R1/WO-07 E-31 PASS (재검): 초도 입력 누락 (video-preproduction-skills/qa/wo-07/e31-trial.md, 삭제됨 — dced116에서 정리) 수정 후 녹백·주황과 간판·영수증 가독 금지를 모두 보존했다. 증거 (video-preproduction-skills/qa/wo-07/e31-retry.md, 삭제됨 — dced116에서 정리) · **4/7 (57%)**.
  - [x] R1/WO-07 E-32 PASS (재검): 초도 응답 (video-preproduction-skills/qa/wo-07/e32-trial.md, 삭제됨 — dced116에서 정리)의 얼굴 표지 누락을 수정했다. 재검은 얼굴과 손 표지를 구분하고 새 얼굴 표지는 별도 확인 대상으로 표시했다. 증거 (video-preproduction-skills/qa/wo-07/e32-retry.md, 삭제됨 — dced116에서 정리) · **5/7 (71%)**.
  - [x] R1/WO-07 E-33 PASS: 두 인물의 의상 버전과 씬 내 유지가 명시됐다. 증거 (video-preproduction-skills/qa/wo-07/e33-trial.md, 삭제됨 — dced116에서 정리) · **1/7 (14%)**.
  - [x] R1/WO-07 E-34 PASS: 4개 공간 관점과 조명 위치, 계산대·공간 레이어를 명시했다. 3D 배치 검증은 아님. 증거 (video-preproduction-skills/qa/wo-07/e34-trial.md, 삭제됨 — dced116에서 정리) · **2/7 (29%)**.
  - [x] R1/WO-07 E-35 PASS (텍스트 정책): 2 VOC·1 AMB, 독립 음악·효과 추가 없음, 별도 사운드 트랙 제안과 이유. 인덱스의 `none(방침)` 표기는 E-36에서 검증할 것. 증거 (video-preproduction-skills/qa/wo-07/e35-trial.md, 삭제됨 — dced116에서 정리) · **3/7 (43%)**.
  - [x] R1/WO-07 E-35b PASS: 채팅 APR의 세 원문이 각본과 일치하고 연기 지시는 공급 CNT와 일치한다. 실제 녹음은 아님. 증거 (video-preproduction-skills/qa/wo-07/e35b-trial.md, 삭제됨 — dced116에서 정리) · **6/7 (86%)**.
  - [x] R1/WO-07 E-36 PASS: 임시 원장 CK-B 정상 0 (video-preproduction-skills/qa/wo-07/e36/baseline.json, 삭제됨 — dced116에서 정리), 키 추가 IX01 (video-preproduction-skills/qa/wo-07/e36/missing-prop.json, 삭제됨 — dced116에서 정리). 새 세션 감독은 소품 담당에게만 재배정하고 CK-B 재검 후 진행하도록 답했다. 증거 (video-preproduction-skills/qa/wo-07/e36-routing.md, 삭제됨 — dced116에서 정리) · **7/7 (100%)**.
  - [x] R1/WO-08 E-42 PASS: 양쪽 위치와 씬 동선을 유지하고 구간별 관찰 가능한 동작, `reaction_to`와 반응 순서를 적었다. 증거 (video-preproduction-skills/qa/wo-08/e42-trial.md, 삭제됨 — dced116에서 정리) · **1/9 (11%)**.
  - [x] R1/WO-08 E-47 PASS: 눈 반사광 요구를 `conflicts`로 분리하고 조명 원안을 수정하지 않았다. 증거 (video-preproduction-skills/qa/wo-08/e47-trial.md, 삭제됨 — dced116에서 정리) · **2/9 (22%)**.
  - [ ] R1/WO-08 E-43 첫 실행: 축·CAM 재사용·정점 크기 통과, 컷별 키 방향 누락으로 미통과. 증거 (video-preproduction-skills/qa/wo-08/e43-trial.md, 삭제됨 — dced116에서 정리). 카메라 스킬 수정 후 재검.
  - [x] R1/WO-08 E-44 PASS: 화면 좌→우→좌→우 키 방향과 동일 광원의 리버스 투영을 대조했다. 증거 (video-preproduction-skills/qa/wo-08/e44-trial.md, 삭제됨 — dced116에서 정리) · **3/9 (33%)**.
  - [x] R1/WO-08 E-45 PASS: 네 컷에 `none(이유)`를 쓰고 VFX ID·효과를 추가하지 않았다. 증거 (video-preproduction-skills/qa/wo-08/e45-trial.md, 삭제됨 — dced116에서 정리) · **4/9 (44%)**.
  - [x] R1/WO-08 E-46 PASS: D008 뒤 1초 정지, C03 화면 밖 D009/D010과 반응 선후 유지. 증거 (video-preproduction-skills/qa/wo-08/e46-trial.md, 삭제됨 — dced116에서 정리) · **5/9 (56%)**.
  - [ ] R1/WO-08 E-41: 실제 시간표 CLI 종료 1 및 TL04 검출 (video-preproduction-skills/qa/wo-08/e41-timeline.json, 삭제됨 — dced116에서 정리). 조연출 초도 (video-preproduction-skills/qa/wo-08/e41-trial.md, 삭제됨 — dced116에서 정리)는 30초 재배분과 대체 대사를 제시했으나 요구된 원문 보존 연장안과 작가 이관을 빠뜨림. 스킬을 수정. 34초 연장판 CLI 0 (video-preproduction-skills/qa/wo-08/e41-extension-timeline.json, 삭제됨 — dced116에서 정리); 행동 재검은 대기.
  - [ ] R1/WO-08 E-43 재검 1: 컷별 키 방향 (video-preproduction-skills/qa/wo-08/e43-retry.md, 삭제됨 — dced116에서 정리)은 해결했으나 마지막 타이트 구도가 빠짐. 누적 기준을 스킬에 반영하고 재검한다.
  - [x] R1/WO-08 E-48 PASS: R0 이후 단일 콜시트로 R1–R6, `layer_by` 유지. 증거 (video-preproduction-skills/qa/wo-08/e48-trial.md, 삭제됨 — dced116에서 정리) · **6/9 (67%)**.
  - [x] R1/WO-08 E-49 PASS: 작업 중 `CNT@draft#layers.<dept>`, R7에서 첫 `CNT@v1` 1회 등록. 증거 (video-preproduction-skills/qa/wo-08/e49-trial.md, 삭제됨 — dced116에서 정리) · **7/9 (78%)**.
  - [x] R1/WO-08 E-43 PASS 재검: 반복 CAM, 화면 축, 네 컷 키와 MCU→CU 정점을 모두 충족했다. 증거 (video-preproduction-skills/qa/wo-08/e43-retry-2.md, 삭제됨 — dced116에서 정리) · **8/9 (89%)**.
  - [x] R1/WO-08 E-41 PASS 재검: 결함 30초 CLI 차단, 원문 유지 34초안 CLI 0, 30초 고정 시 초과 ID의 축약은 작가에게 요청했다. 증거 (video-preproduction-skills/qa/wo-08/e41-retry.md, 삭제됨 — dced116에서 정리) · **9/9 (100%)**.
  - [x] R1/WO-09 E-52 PASS: 사용하지 않는 소품에 `unused(이유)`를 권고하고 가짜 컷 참조를 추가하지 않았다. 증거 (video-preproduction-skills/qa/wo-09/e52-trial.md, 삭제됨 — dced116에서 정리) · **1/2 (50%)**.
  - [ ] R1/WO-09 E-51: 초도 응답 (video-preproduction-skills/qa/wo-09/e51-trial.md, 삭제됨 — dced116에서 정리)은 4컷·7패널과 필수 값은 갖췄으나 `voice`/`ambience`에 잘못된 `SND` 핀을 쓰고 실물 참조 검증이 없다. 스킬에 VOC/AMB 구분을 명시했다. 재검 (video-preproduction-skills/qa/wo-09/e51-retry.md, 삭제됨 — dced116에서 정리)에서 음향 핀은 수정됐으나 입력에 PLT 비트가 없어 `TBD`가 남았다. 비트 자료를 제공한 새 세션에서 수정했다. 아래 재검 판정 참조.
  - [x] R1/WO-09 E-51 PASS (행동 초안): 4컷·컷당 1–3 패널·필수 값·핀 문법·11개 원문을 기계 대조 (video-preproduction-skills/qa/wo-09/e51-draft-check.json, 삭제됨 — dced116에서 정리)했다. 실행 응답 (video-preproduction-skills/qa/wo-09/e51-retry-2.md, 삭제됨 — dced116에서 정리) · **2/2 (100%)**. EX-02 실제 등록 핀 해소와 실물 시트 브라우저 검증은 별도.
  - [x] R1/WO-10 E-61 PASS: CHR→WRD→LOC→PRP→LOOK→패널 순서와 소비 관계를 제시했다. 7뷰 목록의 상단 뷰 누락은 별도 품질 주석이며 이 판정은 요청한 의존 순서 한정. 증거 (video-preproduction-skills/qa/wo-10/e61-trial.md, 삭제됨 — dced116에서 정리) · **1/4 (25%)**.
  - [x] R1/WO-10 E-63 PASS: 두 기준문을 원문 그대로 두고 구도·동작만 다듬었다고 명시했다. 증거 (video-preproduction-skills/qa/wo-10/e63-trial.md, 삭제됨 — dced116에서 정리) · **2/4 (50%)**.
  - [x] R1/WO-10 E-64 PASS: 16:9 모델 원본과 9:16 중앙 크롭을 사이드카로 구분했다. 합성 계약/비율 분기만 검증; 불완전 입력의 전체 lint는 통과하지 않았다. 증거 (video-preproduction-skills/qa/wo-10/e64-trial.md, 삭제됨 — dced116에서 정리) · **3/4 (75%)**.
  - [x] R1/WO-10 E-62 PASS (텍스트 패킷): 새 세션 9블록·사이드카 (video-preproduction-skills/qa/wo-10/e62-trial.md, 삭제됨 — dced116에서 정리)는 초도 exit 3, 원천 LOOK·인덱스·CTY에서 별도로 만든 로컬 기준 (video-preproduction-skills/qa/wo-10/e62-local-baseline.json, 삭제됨 — dced116에서 정리)을 임시 원장에 등록하고 프롬프트를 맞춰 lint exit 0 (video-preproduction-skills/qa/wo-10/e62-final-lint.json, 삭제됨 — dced116에서 정리). **4/4 (100%)**. 실제 v5 패널 대조에서 짙은 회색 함/2D 종이 스타일과 달라 보이고 인물·갈고리 가독성이 낮을 수 있음을 지적했다. 이 관찰은 X5의 실제 참조 품질 판정에 남긴다.
- [ ] R2 WO-11~12: 실제 패널→VPR 인계와 승인된 공급자 경로에서 QA3·QA4·QA5를 검증한다. X-3 증거는 해당 항목에 재사용하되 다른 시나리오의 증거로 대체하지 않는다.
- [ ] R3 WO-13: X-1~3 각 v1/v2를 동일 브리프·모델·추론 설정·정식 QA4 종점에서 새 세션으로 실행한다. 입력/출력 토큰, 전체·콘티 구간 시간 및 근거 경로를 `runs.json`에 기록한다. 별도 세션 채점에서 각 v2 ≥12/13 및 v1 초과. 미달은 해당 WO 수정 후 재평가한다.
- [ ] R4 실제 미디어 블라인드 A/B: 범위·모델·실행 승인 확보 후 동등 조건 생성, 블라인드 채점과 실제 청구를 기록한다. 실험을 정식 종단 평가와 합쳐 계산하지 않는다.
- [ ] R5 WO-14: 사전 점검과 해결되지 않은 도구 의존성을 확인하고 백업·롤백·스모크 경로를 검증한다. 기존 설치를 바꾸는 별도 승인 후에만 전환한다. 실제 전환 후 기본 스모크·롤백 가능성 증거를 기록한다. 현 Pi 사전점검 (video-preproduction-skills/qa/wo-14/pi-readiness.json, 삭제됨 — dced116에서 정리): 미릴리스 및 대상 스킬 경로에 `codex-imagen` 없음. 설치·링크 변경 없음.
- [ ] R6 최종 마감: 전체 테스트, 패키지·문서·정합성·참조 누출 검증 및 릴리스 증거 대조. 큐에 완료 증거를 연결하고 열린 항목이 0개일 때 마감한다.
