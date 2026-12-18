# 36 — 프리프로덕션 완결성·단계 판정·이행 계약

- 문서 ID: `DES-36` · 상태: `active-r5` (2026-12-05, 구현됨, §14). r2: r1 QA 결과(§10) 반영. r3: 하네스 무관 강제 구조(§8.1)·등록 잠금(B5)·하네스 어댑터(B6)·비용 승인 = 예상 크레딧 고지 후 사용자 승인(§8.3, 한도·만료 없음) 추가. r4: 부족한 프리 단계를 보충한 뒤 프로덕션으로 이어 가는 절차(§8.4) 추가.
- 근거 표기: **[재현]** 임시 프로젝트로 실행 확인, **[코드]** 소스 확인, **[문서]** 설계 문서 확인, **[grep]** 전수 검색에서 근거 미발견(부재 추정).
- 상위/연계: [DES-01 파이프라인·게이트](01-pipeline-and-gates.md) · [DES-03 아티팩트·인덱스](03-artifact-index.md) · [DES-13 실행 안전](13-execution-safety-contract.md) · [DES-17 연재](17-episodic-serial-contract.md) · [원장 계약](../../production-ledger/references/ledger-schema.md) · [단계·인계 계약](../../../references/phase-contract.md) · 코드 `scripts/stage_bridge.py` · 테스트 `qa/test_stage_bridge.py`

---

## 1. 목적과 범위

영상 제작 요청이 들어오면 **요청 종료점까지 필요한 프리프로덕션 단계를 하나도 빠뜨리지 않고 순서대로** 수행했는지 기계적으로 판정하고, 프리가 완결된 경우에만 프로덕션에 진입하게 한다.

- 범위: S0–QA4(프리), 그리고 프리→프로 진입 조건. GEN 이후 단계 판정은 기존 동작을 유지한다(§9 비범위).
- 원칙: **새 원장을 만들지 않는다.** 판정 근거는 기존 `ledger.json`(버전·해시·consumes·stale), `qa/QAR-*.md`, `04_board/index-header.json`, 기존 lint 결과다(오케스트레이터 "병렬 원장을 새로 만들지 않는다", DES-01 §4 단일 기록자).
- `stage_bridge.py`는 계속 **읽기 전용**이다. 원장 쓰기는 감독만 `ledger.py`로 한다.
- **하네스 무관.** 강제는 하네스 훅이 아니라 모든 에이전트(Pi·Claude Code·Codex·OpenCode 등)가 공통으로 실행하는 Python 스크립트 안에 둔다. 하네스 훅은 같은 명령을 부르는 선택적 어댑터일 뿐 판정 로직을 갖지 않는다(§8.1).

## 2. 현황 판정

| 질문 | 답 | 근거 |
|---|---|---|
| 단계가 설계돼 있나 | 예. S0→P0→P1→QA1→P2→(CK-B)→DNT→P3→P4→QA2→P5→QA3→(P5B_VOICE)→P6→QA4 | [문서] DES-01 §1·§2, `STAGES` |
| 빠짐없이 밟는 것이 **구현으로 보장**되나 | 아니오. 판정이 "디렉터리에 파일 1개" 기준이고 선행 조건을 보지 않는다 | [코드] `inspect_project` |
| 프리 완결 후에만 프로로 가나 | 문서상 예, 구현상 아니오. 진입 코드(`project_pre_to_pro.py`)는 board lint·timeline만 확인하고 QAR을 전혀 참조하지 않는다 | [코드] `QAR` grep 0건 |
| 최적 알고리즘인가 | 아니오. 역순 캐스케이드(가장 나중 산출물 우선)라 누락을 가린다 | §8 |

## 3. 재현·확인된 결함

| ID | 결함 | 근거 |
|---|---|---|
| F1 | `00_brief/BRF.md`+`01_story/SYN.md`만으로 `detected_stage=QA1`(PLT·SCR 없음) | [재현] |
| F2 | `03_conti/CNT.md` **하나만** 있는 빈 프로젝트가 `detected_stage=P4`, `stage_gap=[]`(브리프·각본·에셋 없음) | [재현] |
| F3 | DNT가 `STAGES`와 판정 어디에도 없음 | [코드] 26–27행 |
| F4 | 원장은 `is not None`만 보고 내용(버전·stale)을 쓰지 않음. DES-01 §7 "파일 존재만으로 추론 금지"와 반대 | [코드]·[문서] |
| F5 | `_qar_status`가 파일명을 사전순으로 정렬해 "최신"을 고름: `QAR-1-r2.md`(PASS)와 `QAR-1-r10.md`(REVISE)가 있으면 **PASS로 판정** | [재현] |
| F6 | `_qar_status`가 상단 40줄 어디든 `PASS` 단어가 있으면 통과: 본문 `PASS 기준: …`, `verdict: pending`이 **PASS로 판정** | [재현] |
| F7 | `stage_gap`이 있어도 종료 코드 0. 현 테스트 `test_stage_gap_keeps_exit_code_zero`가 이를 고정 | [코드]·[테스트] |
| F8 | 이미 있는 검사 도구가 브릿지에 연결돼 있지 않음: `concept_check.py`(P0 BRF/BOR 축 충돌), `serial_lint.py`(연재 DES-17), `action_lint.py`(액션 QA2 전), `ledger.py status`(stale) | [코드] grep 0건 |
| F9 | P1(시놉·플롯·각본) 내용을 검사하는 도구가 없음. `index_lint` 단계는 `bible/board/sheet/prompt`뿐 | [코드] `index_lint.STAGES` |
| F10 | `mandatory_commands`에 미해결 자리표시자(`<RUNTIME_S>`, `<SPEC_JSON>`, `<DEPT>`, `<VPR_MD>` 등)가 있어 그대로는 실행 불가 | [코드] |
| F11 | `qa/test_stage_bridge.py` 14개 테스트에 부분 산출물·선행 누락 시나리오 없음 | [코드] |
| F12 | 경량 모드·직행·경로별 생략(예: `R-ANIMATIC`의 P6 생략)이 판정에 반영되지 않고, 생략 근거 기록 규약도 없음 | [문서] DES-01 §6·§7 |
| F13 | `project_pre_to_pro.py`가 QA1–QA4 통과를 확인하지 않아, 브릿지를 거치지 않고 호출하면 QA 미통과 상태로 프로 입력이 생성됨 | [코드] |

## 4. 단계별 종료 조건 (판정의 정본)

`exit(s)`가 참이어야 다음 단계로 간다. "핀"은 `ledger.json`의 `current` 버전이고 `stale`이 아님을 뜻한다.

| 단계 | 필수 산출물(원장 `current`) | 기계 검사 | 판단 게이트 | 비고 |
|---|---|---|---|---|
| S0 | `00_brief/GPR.json` | `genre_profile.py` | `question` 답 또는 없음 | |
| P0 | `BRF`, `BMK-nn`≥3 또는 `bmk_unknown_reason`, `BOR`, `00_brief/index.json` `ready=true` | `concept_check.py --v2` blocking 0, `genre_dir.py build` | — | F8 |
| P1 | `SYN`(로그라인 포함), `PLT`(비트), `SCR`(`- Dnnn:` ≥1 또는 무대사 근거) | **신규** `index_lint --stage script`(§6.2) | — | 연재면 `STK`·`EPQ-nn`·`HK-nn` + `serial_lint` |
| QA1 | `QAR-1` | — | 판정 규칙 §5 | |
| P2 | `bible-inventory.json`의 모든 항목 `ref`≠null, `WLD`·`CHR-nn`·`SND` 등 | `index_lint --stage bible` | — | 오디오 경로(`audio_path`) 제안, `MUS`=`post_only` |
| DNT | `DNT`(씬마다 5항목) | **신규** DNT 항목 검사(§6.2) | — | F3. P3 첫 콜시트 전 |
| P3 | `CNT`, `CTY` | (P4에서 timeline 검사) | — | 드라마면 DES-31 계획 |
| P4 | `STB`, `04_board/index.csv`, `index-header.json` | `index_lint --stage board`, `timeline_check`, 드라마면 `drama_rhythm_lint`, 액션이면 `action_lint` | — | |
| QA2 | `QAR-2` | `genre_dir.py lint` | §5 | |
| P5 | `REF-*`, `IMG-*`, `SHT-nn` | `index_lint --stage sheet`, `check_sheet_evidence.py` | — | 텍스트 전용 요청이면 종료점(§7) |
| QA3 | `QAR-3` | — | §5 | |
| P5B_VOICE | (조건부) `separate`/`hybrid` 또는 재등장 화자 미복제일 때 음성 파일·실측 보정 | `check_voice_consistency`, `timeline_check` | `AP-AUD` 승인 | 조건 불충족이면 자동 면제 |
| ANIM | `06_animatic/vNN/build.json`(입력 해시 핀)·`review-sheet.png/json`·`frames/*.png`·`review.json`(전 컷 4축 pass) | `animatic_review.py verify`(해시·stale·증거) | — | 가편집본 빌드 멱등, 컷별 사람 검수, DES-64 |
| QA-A | `QAR-A-rN.md` | `animatic_review.py verify`, `build_sha256`/`review_sha256` 교차 검증 | §5 | 통과 후 P6 |
| P6 | `GEN` 계획(`GEN*.md` 또는 유효한 루트 `batch.json`), `VPR-nn`, 사이드카 | `index_lint --stage prompt`, `prompt_lint`, `prompt_batch_check` | — | `previs_v2v` 컷은 DES-35; `GEN-01` 고정블록 기준선 JSON은 계획 증거가 아님 |
| QA4 | `QAR-4` | `project_pre_to_pro.py` | §5 | 통과 = 프리 완결 |

승인 게이트는 단계와 별개로 확인한다: `AP-IMG`(유료 이미지, P5 전), `AP-AUD`(유료 TTS, P5B 전), `AP-VID`(GEN 전). 승인은 게이트 PASS를 대신하지 않는다(DES-01 §5).

## 5. 게이트 판정 규칙 (DES-01 §3.2 정합)

r1은 "QAR이 PASS여야 통과"로만 적어 DES-01의 회차 상한과 충돌했다. 정본 규칙:

- `pass`: 최신 QAR의 **판정 필드**(`verdict:` / `판정:`)가 `PASS`.
- `pass_with_residual`: 2회차 종료 후 `residual_risk`가 기록되고 차단 예외가 없음. 다음 단계 진행 허용.
- `blocked`: 권리·초상·음성 동의·안전 위반, `prompt_lint` 차단 규칙, 사용하는 사운드의 필수 파일·청취·권리 미충족. 회차와 무관하게 진행 불가.
- QA1 2회 연속 `RETHINK`: 최고 점수 변형으로 진행하고 보고(`pass_with_residual`과 같게 취급). 사용자가 "QA1에서 보여줘"라고 했으면 대기.
- "최신"은 원장의 QAR 버전 번호(없으면 파일 수정 시각이 아니라 파일명 숫자 자연 정렬)로 정한다(F5).
- 판정은 판정 필드에서만 읽는다. 본문의 `PASS` 단어는 무시한다(F6).
- QAR 머리에 `reviewer_mode`를 읽어 `inline`이면 "독립 검수 아님" 경고를 낸다. 차단은 `--strict`에서만(B3).

## 6. 목표 알고리즘: 최저 미충족 게이트 (Lowest Unsatisfied Gate)

### 6.1 정의

```
required(route, endpoint, mode) = §4 단계 목록 − 경로·종료점·모드 면제(§7)
exit(s) = required_artifacts(s) 모두 원장 current (stale 아님)
          ∧ 파일 sha256 = 원장 기록 (바이트 변조 감지)
          ∧ 기계 검사 PASS (실행 결과 또는 기록된 결과)
          ∧ 게이트 단계면 §5 판정이 pass | pass_with_residual
          ∧ 필요한 승인 존재
current  = required 순서상 exit(s)가 거짓인 첫 단계
orphaned = current보다 뒤 단계의 산출물(보고만, 삭제 안 함)
pre_complete = required ∩ [S0..QA4] 전부 exit 참   # 프로 진입의 유일한 조건
```

- **단조성**: 앞 단계가 거짓이면 뒤 산출물이 있어도 `current`는 앞 단계다(F1·F2 해결).
- **stale 전파**: 원장 `consumes`와 `status: stale`을 그대로 쓴다(DES-03 §5). SCR이 v4로 오르면 SCR@v3을 소비한 CNT·STB는 stale이 되어 `current`가 후퇴한다. `@draft` 변경은 전파하지 않는다(DES-03 §5).
- **원장 없음**: 원장이 없거나 등록되지 않은 산출물은 `unregistered`로 보고 `exit` 거짓. 단, 직행(§7) 요청은 `tmp:` 산출물로 판정 대상이 아니다.
- **복잡도**: 단계 ≤17 × 산출물 수십 개의 해시·문자열 비교. 기계 검사 실행만 비용이 있으며 `--advance`에서만 실행한다.

### 6.1a 공용 판정 모듈

판정 함수(`exit`, `current`, `pre_complete`, §5 QAR 파서, §7 면제)는 한 곳에만 둔다.

- 위치: `video-preproduction-skills/scripts/cp2/stage_gate.py`(원장 클래스 `cp2.ledger`와 같은 패키지).
- 사용처: `scripts/stage_bridge.py`(판정·보고), `scripts/ledger.py register`(등록 잠금 B5), `scripts/project_pre_to_pro.py`(진입 잠금 B4), 하네스 어댑터(B6, CLI 경유).
- 같은 규칙을 여러 스크립트에 복사하지 않는다. 규칙이 갈라지면 한쪽만 통과하는 우회로가 생긴다.

### 6.2 필요한 신규 검사 (최소)

| 검사 | 내용 | 위치 |
|---|---|---|
| `index_lint --stage script` | SYN에 로그라인 필드, PLT 비트 `Bnn` ≥1이고 모든 비트가 SCR 씬에 배정, SCR `- Dnnn:` 형식·중복 없음, 무대사면 근거 | 기존 `index_lint.py` 확장 |
| DNT 검사 | SCR의 모든 `Snn`에 대해 DNT `#Snn` 5항목 존재 | `index_lint --stage script` 또는 `--stage dnt` |

### 6.3 최적이라고 보는 이유

- 역순 캐스케이드는 누락을 가리고, 최저 미충족 게이트는 누락을 먼저 드러낸다. "하나도 놓치지 않기"와 같은 방향이다.
- 이미 있는 원장(버전·해시·consumes·stale)을 그대로 읽으므로 새 원장이 필요 없다. r1의 `PRE-MANIFEST` 신설안은 "병렬 원장 금지"와 충돌해 철회했다(§10 Q1).
- 결정적이고 재현 가능하다. 판정이 문서 준수가 아니라 파일·해시·기록에 의존한다.
- 대안 비교:
  - 상태 머신 전면 재작성: DES-01의 REVISE/RETHINK 되돌림과 중복되고 위험이 크다.
  - 원장만으로 판정(파일 무시): 원장과 파일 불일치(삭제·덮어쓰기)를 못 잡는다. 원장 기록과 sha256 대조를 함께 해야 한다.

## 7. 면제(waiver)·종료점·경로

필수 단계 집합은 세 입력으로 줄어든다. 줄어든 단계는 모두 근거를 남긴다.

| 입력 | 예 | 처리 |
|---|---|---|
| 종료점(`--goal`) | `pre`(QA4까지), 텍스트 전용(P4/QA2까지, 이미지 생성 없음) | 종료점 뒤 단계는 required에서 제외. 텍스트 전용이면 P5를 "요청 범위 밖"으로 표시하고 프로 진입 불가 |
| 경로(`GPR.route`) | `R-ANIMATIC`: `P5B_VOICE`·`P6`·`QA4` 생략(단 `ANIM`·`QA-A` 필수, DES-64), `R-STILLS`: `P5B_VOICE`·`P6`·`QA4` 생략(`ANIM`·`QA-A` 필수), `R-CAPTION-ONLY`·`R-REMIX-SHORTS`·`R-CODE-MOTION`: 프리 파이프라인 대상 아님 | 경로별 생략 표를 코드 상수로 둔다 |
| 모드 | 경량(60초 이하이면서 씬 3개 이하): P3 합본, 부서 "해당 없음" | 생략·합본은 원장에 `RUL-nn`(판정 기록)으로 남긴다. 새 ID를 만들지 않는다 |
| 직행 | "시놉시스 써줘" | 파이프라인 판정 대상 아님. `tmp:` ID 규칙(DES-01 §6) |
| 연재 | DES-17 | P1 required에 `STK`·`EPQ`·`HK`와 `serial_lint` 추가. `SYN-lite` 통과 전 패널 생성 금지 |

면제는 `RUL-nn`에 `waived_stage`, `reason`, `approved_by`(사용자/감독)를 적는다. 근거 없는 생략은 `pre_complete`를 거짓으로 만든다.

## 8. 실행·이행

### 8.1 하네스 무관 강제 구조 (3층)

| 층 | 강제 지점 | 호환 | 막는 것 |
|---|---|---|---|
| 1 | **등록 잠금(B5)**: `ledger.py register` | 모든 에이전트 | 선행 단계 미완 상태에서 뒤 단계 산출물 등록. 모델이 브릿지 호출을 빼먹어도 동작 |
| 2 | **진입 잠금(B4)**: `project_pre_to_pro.py` | 모든 에이전트 | 프리 미완결 상태의 프로덕션 입력 생성 |
| 3 | **하네스 어댑터(B6)**, 선택 | 하네스별 | 위반을 더 일찍 알림. 없어도 1·2층이 막음 |

정본은 1·2층이다. 3층이 없는 하네스에서도 단계 누락으로 프로덕션에 도달할 수 없어야 한다.

### 8.2 항목

| ID | 내용 | 안전 조건 |
|---|---|---|
| B1 `--advance` | 현재 단계의 기계 검사를 실행하고 결과를 보고. 전부 통과하면 다음 단계 안내. QA4에서 `pre_complete`가 참이면 `project_pre_to_pro.py` 실행 | 자리표시자는 원장·헤더(`runtime_s` 등)에서 해소하고, 해소 못 하면 실행하지 않고 보고(F10). 셸 문자열이 아니라 인자 배열로 실행. 원장에 쓰지 않음 |
| B2 `--strict` | `stage_gap`·게이트 실패·`unregistered`·근거 없는 면제가 있으면 종료 코드 3 | 기본 동작은 유지해 기존 테스트(F7)를 깨지 않음 |
| B3 | 독립 검수 필요 게이트의 `reviewer_mode: inline` 경고, `--strict`에서 차단 | 서브에이전트가 없는 환경에서는 사용자 승인으로 면제(`RUL`) |
| B4 | `project_pre_to_pro.py`가 공용 모듈로 `pre_complete`를 직접 확인(이중 잠금) | 브릿지를 거치지 않은 직접 호출도 차단 |
| B5 | `ledger.py register`가 등록 대상의 단계를 판별하고, 그 단계보다 앞선 required 단계가 모두 `exit` 참일 때만 등록 | 아래 B5 규칙 |
| B6 | 하네스 어댑터: 판정 로직 없이 `stage_bridge.py --project <ROOT> --strict --json`을 호출해 결과를 에이전트에 보여 줌 | 어댑터마다 같은 CLI만 호출. 하네스 기능이 없으면 생략 |

**B5 등록 잠금 규칙**

- 단계 판별은 아티팩트 ID 접두사 표로 한다: `BRF`·`BMK`·`BOR`→P0, `SYN`·`PLT`·`SCR`·`STK`·`EPQ`·`HK`→P1, `QAR-1`→QA1, `WLD`·`CHR`·`WRD`·`LOC`·`SET`·`ENV`·`PRP`·`SND`·`VOC`·`AMB`·`SFX`·`MUS`→P2, `DNT`→DNT, `CNT`·`CTY`→P3, `STB`→P4, `QAR-2`→QA2, `IMG`·`SHT`→P5, `QAR-3`→QA3, `GEN`·`VPR`·`APR`→P6, `QAR-4`→QA4.
- `REF-*`는 꼬리로 판별한다: `REF-CHR-*-voice`·`-speech-video`·`REF-NAR-voice`·`REF-*-rights`·`REF-*-review`는 P2(사운드·권리 증빙), 그 외 기준 이미지 `REF-*`는 P5. 표에 없는 ID는 차단하지 않고 경고만 낸다(새 ID 도입 시 표 갱신).
- **되돌아가는 등록은 항상 허용한다.** 앞 단계 산출물의 새 버전(SCR v4 등)은 등록하고 기존 stale 전파를 그대로 실행한다. 잠금은 앞으로 가는 등록만 막는다.
- 같은 단계 안의 재작업(같은 단계 산출물의 버전 증가)과 `@draft`는 허용한다(DES-03 §5).
- 면제(`RUL-nn`의 `waived_stage`)가 있는 단계는 충족으로 본다.
- 차단 시 종료 코드 1과 함께 `blocked_by`(미충족 단계), `missing`(빠진 산출물), `next_action`(할 일)을 JSON으로 출력한다.
- 원장 클래스 `cp2.ledger.Ledger.register` 자체에 넣는다. CLI만 막으면 같은 클래스를 직접 쓰는 다른 스크립트가 우회로가 된다. 테스트·마이그레이션용 우회는 명시 인자(`enforce_stage=False`)로만 허용하고 사용 시 경고를 출력한다.

**B6 하네스 어댑터 지침**

| 하네스 | 연결 방법 | 확인 상태 |
|---|---|---|
| Claude Code | settings 훅(도구 실행 후·응답 종료 시) | 확인 필요 |
| OpenCode | 플러그인 이벤트(도구 실행 후) | 확인 필요 |
| Pi | extension 이벤트 | 구현 전 Pi extension 문서 확인 필요 |
| Codex | 훅 지원 범위 미확인 | 확인 필요. 없으면 생략(1·2층으로 충분) |

어댑터는 영상 프로젝트 루트(원장 `ledger.json`이 있는 디렉터리)에서만 동작하고, 실패해도 에이전트 작업을 멈추지 않고 결과만 보여 준다. 차단은 1·2층의 몫이다.

**한계**

- 원장에 등록하지 않고 파일만 만들고 진행하는 것은 1층이 막지 못한다. 그 산출물은 `unregistered`로 판정되어 2층에서 프로덕션 진입이 막힌다.
- `ledger.json`을 직접 편집하는 위조는 막지 못한다. 단일 기록자 규칙 위반으로 `forbidden_shortcuts`에 명시하고, `exit` 판정의 sha256 대조와 QAR 파일 존재 확인으로 일부 탐지한다.

### 8.3 프로덕션 진입 전 예상 크레딧 고지와 승인 (결정됨)

사용자 결정(2026-12-05): 모델·크레딧 한도·만료·재시도 횟수 같은 **제한은 두지 않는다.** 대신 **프로덕션 작업(유료 생성)에 들어가기 전에 예상 소모 크레딧을 사용자에게 알리고, 사용자가 승인하면 진행**한다. 사전 승인 범위(한도·만료) 방식은 채택하지 않는다.

흐름:

1. 프리 완결(`pre_complete` 참, QA4 통과) 후 `project_pre_to_pro.py`까지 자동 진행한다.
2. 실제 생성 직전에 **예상 소모 크레딧 보고서**를 사용자에게 보인다. 보고서에는 다음을 적는다.
   - 대상: 생성할 GEN 수와 컷 수, 사용할 모델(공급자), 단위(크레딧 또는 통화).
   - 예상값: 컷당 예상 소모 × 컷 수. 재시도는 별도 줄로 "재시도 1회당 추가분"만 적고 횟수는 가정하지 않는다.
   - **근거와 신뢰도**: 단가의 출처(공급자 도구가 반환한 값 / 이전 실제 소모 기록 / 추정). 근거가 없으면 숫자를 지어내지 않고 `unknown`과 "알 수 없는 이유"를 적는다.
   - 현재 잔액(공급자 도구로 조회 가능한 경우).
3. 사용자가 승인하면 진행한다. 승인 내용(보고서 해시, 승인 문구 원문, 시각)을 원장 `RUL-nn`으로 기록한다. 이것이 `AP-VID`다.
4. 승인 후에는 한도 없이 진행한다. 재생성(QA5 → P6 되돌림)도 같은 승인으로 계속한다. 기존 DES-01 §5의 "예산을 넘으면 대기"는 사용자가 한도를 설정한 경우에만 적용되며 이번 결정에서는 설정하지 않은 상태다.
5. 진행 중에는 소모를 차단하지 않고 **보고만** 한다. 누적 실제 소모를 단계 보고에 붙이고, 승인 시 예상값과 크게 다르면 그 사실을 알린다(대기하지 않음).

적용 범위:

| 게이트 | 고지·승인 | 비고 |
|---|---|---|
| `AP-IMG`(유료 이미지, P5 전) | 예상 크레딧 고지 후 승인 | 무료 경로(`codex-imagen` 기본)는 해당 없음, 그 근거를 기록 |
| `AP-AUD`(유료 TTS·음성 클론, P5B 전) | 예상 크레딧 고지 후 승인 | `REF-*-rights` 동의 핀은 별도로 필수 |
| `AP-VID`(영상 생성, GEN 전) | 예상 크레딧 고지 후 승인 | `native` `pilot_required`이면 파일럿 PASS 선행 |

- 권리·초상·음성 동의, 외부 게시·업로드는 이 승인과 무관하게 각자의 게이트를 유지한다.
- 승인 질문 외에 "계속할까요?" 같은 단계별 확인은 하지 않는다(오케스트레이터 규칙 유지).
- **구현 선결 조건:** 단가 데이터가 없다(§9 M3, `model-facts/`는 스키마만 있음). 그래서 예상 보고서는 공급자 도구(예: 잔액·모델별 크레딧 조회)에서 값을 얻거나, 없으면 `unknown`으로 고지하는 두 경로를 모두 지원해야 한다. 값을 모르는 채 "승인하시겠습니까"만 묻는 것은 이 결정의 취지(예상 소모 고지)를 채우지 못하므로, `unknown`일 때는 모르는 사실과 확인 방법을 함께 알린다.

**4회차 보완 (2026-12-17, Declan 승인)**: 보고서는 `approval_basis`(GMF 해시·`line_items[]`{stage draft/final, model, unit, unit_price, qty, known}·재시도 단가·선택형 한도)와 `snapshot_context`(잔액·기준일·범위·요약)로 분리하고 RUL 바인딩은 basis 해시에만 건다 — 잔액 숫자만 바뀌면 재승인 불필요. 단, known→unknown 전환·잔액 sufficient/tight→exceeds 악화는 승계 제외하고 재고지한다. 잔액은 4상태(sufficient/tight/exceeds/balance_unknown)로 대조하고 null을 충분으로 묵인하지 않는다. 고지는 구조화 요약 2줄(보통 예상·참고 범위, 범위=제한 아님 명시)과 승인 식별자(`AP-VID · 300cr · #a1b2`)를 원문 인용한다. unknown이면 2선택지(`trial_first` 권장/`full_proceed`)를 `acknowledged_unknown`으로 기록하고, 시험 실측 단가는 `user_observed`+기준일로 로컬 캐시(`credit-price-cache.json`)한다. 실소모는 Receipt `credits`+`credits_source`를 observe 시 멱등키 upsert로 자동 기록하고(환불 kind 분리, 0≠null), deviation은 기록된 컷끼리만 계산하며 coverage·미기록 건수를 병기한다. 선택형 캡은 기본 OFF 옵트인 유지. 범위 변경은 델타 고지(`+40cr (+2 billed clips)`)를 붙인다. `stage_bridge --plan`에 AP-IMG/AP-AUD/AP-VID 배지(승인됨/미승인/무료경로/비용 미확인)를 표시하고 애매한 경로는 무료가 아니라 확인 필요로 분류한다.

### 8.4 보충 후 진행 (Backfill-then-Proceed)

**문제.** 영상 제작 요청이 들어왔을 때 프리프로덕션이 일부만 되어 있으면(예: 각본만 있음, 콘티는 있는데 DNT·바이블이 없음) 빠진 부분을 메우고 프로덕션으로 이어 가야 한다. 현재는 오케스트레이터 `SKILL.md`의 "기존 작업 재개/수정"(원장의 마지막 유효 판정부터)과 `stage_gap` 경고(빠진 산출물을 먼저 만들 것)라는 **문서 규칙만** 있다. 빠진 단계를 찾아 순서대로 계획·실행하고 프로덕션까지 잇는 절차는 코드에도 설계에도 없었다. 게다가 판정이 부정확해 "마지막 유효 단계"를 잘못 잡는다(F1·F2).

**절차.**

1. **진단**: 공용 모듈(§6.1a)로 `current`, `missing`, `stale`, `orphaned`, `unregistered`를 구한다.
2. **보충 계획**: `stage_bridge.py --plan`이 진단 결과를 보충 계획으로 바꾼다.
   - 대상: `required(route, endpoint, mode)`(§7) 가운데 `exit`가 거짓인 단계를 DES-01 순서대로 나열한다.
   - 재사용: 원장 `current`이고 stale이 아니며 sha256이 맞는 산출물은 다시 만들지 않는다.
   - 단계마다 담당 부서, 필수 읽기 문서, 검사 명령, 종료 게이트를 함께 적는다(기존 `_stage_spec` 재사용).
   - `orphaned` 산출물(앞 단계 없이 만들어진 뒤 단계 산출물)은 버리지 않는다. 앞 단계를 보충한 뒤 해당 단계에서 **재검증 대상**으로 표시하고, 새 상위 핀과 맞지 않으면 그 단계에서 갱신한다.
   - `unregistered` 파일은 내용 확인 후 원장 등록 후보로 표시한다. 등록은 해당 단계 순서가 왔을 때 B5 잠금을 통과하며 한다.
3. **알림**: 계획을 사용자에게 한 줄로 알린다(예: "각본까지 있음. 바이블→연출 노트→콘티→보드→시트→영상 프롬프트를 보충한 뒤 예상 크레딧을 알려 드립니다"). 확인 질문이 아니라 알림이다. 단계별 "계속할까요?"는 하지 않는다.
4. **실행 루프**: 계획의 첫 단계부터 하나씩 수행한다.
   - 담당 부서 `SKILL.md`를 읽고 산출물을 만든 뒤, 감독이 원장에 등록한다(B5 잠금 통과).
   - 그 단계의 기계 검사와 게이트를 통과시킨다. REVISE/RETHINK·회차 상한은 §5와 DES-01 §3.2 그대로다.
   - 각 단계가 끝날 때마다 진단(1)을 다시 돌려 `current`를 갱신한다. 보충 중 상위 산출물이 바뀌면 stale 전파로 계획이 자동으로 다시 짜인다.
5. **멈춤 조건(예외만)**: 사용자 결정 없이는 진행할 수 없는 경우에만 멈추고, 필요한 사실과 재개점을 남긴다.
   - 소재·목적이 아예 없어 S0/P0을 채울 수 없음(S0b 카드 추천으로도 해결 안 됨).
   - 권리·초상·음성 동의, 안전 차단 결함(§5 `blocked`).
   - 유료 이미지·음성 생성의 예상 크레딧 승인(§8.3 `AP-IMG`, `AP-AUD`).
   - 장르 판정 질문(S0 `question`)이나 `genre_dir ready=false`.
6. **진입**: `pre_complete`가 참이 되면 예상 크레딧 보고서를 보이고(§8.3), 승인 후 프로덕션으로 이어 간다.
7. **중단과 재개**: 어느 단계에서 끊겨도 원장이 상태를 가지므로, 다음 실행의 진단(1)이 곧 재개점이다. 별도 진행 파일을 만들지 않는다.

**요청 범위와의 관계.**

| 요청 | 프리가 부족할 때 |
|---|---|
| 종합("영상 만들어줘", "최종 영상까지", 종료점 없음) | 종료점이 최종 영상이므로 **자동 보충** 후 진행 |
| "프리프로덕션만" | 요청 종료점(§7)까지만 보충 |
| "프로덕션만" | 기존 규칙 유지: 임의로 프리를 만들지 않고 누락을 G0 차단으로 보고한다. 보고에 보충 계획(2)을 함께 보이고, "보충 후 진행"으로 범위를 넓힐지 사용자에게 한 번 묻는다. 동의하면 이 절차로 진행 |
| "포스트만" | 기존 규칙 유지(프리·프로를 다시 수행하지 않음, 누락 보고) |
| 기존 작업 재개·수정 | 이 절차와 동일. 승인된 현재 산출물은 재사용 |
| 직행(단일 산출물) | 해당 없음 |

**역할 분담.** 진단과 계획은 스크립트(공용 모듈·`--plan`)가 결정적으로 하고 모든 에이전트에서 똑같이 동작한다. 산출물 작성(각본·콘티 등)은 모델이 한다. 스크립트는 창작물을 대신 만들지 않는다.

**`--plan` 출력 형식(요지).**

```json
{
  "current": "P2",
  "reuse": ["BRF@v1", "BMK-01@v1", "BOR@v1", "SYN@v1", "PLT@v1", "SCR@v2", "QAR-1@v1"],
  "orphaned": ["CNT@v1"],
  "unregistered": ["03_conti/CTY.md"],
  "plan": [
    {"stage": "P2", "owner": "world-designer → character-designer → …", "read": ["…/SKILL.md"], "commands": ["index_lint --stage bible"], "exit_gates": ["…"]},
    {"stage": "DNT", "…": "…"},
    {"stage": "P3", "revalidate": ["CNT@v1"], "register_candidates": ["03_conti/CTY.md"]}
  ],
  "stops": [{"stage": "P5", "reason": "AP-IMG 예상 크레딧 승인"}],
  "entry": "pre_complete 후 §8.3 고지·승인 → 프로덕션"
}
```

오케스트레이터 `SKILL.md` 상단에 이 흐름의 5줄 요약(체크리스트)을 둔다(C2). 요약에 보충 후 진행을 포함한다.

## 9. 누락 요소 (산출물 정의)

| ID | 요소 | 현재 | 판정 | 제안 |
|---|---|---|---|---|
| M1 | 프로젝트 단위 룩 락(키 스타일 프레임·장면별 색 곡선) | `WLD#palette`, CNT의 컷 단위 `LOOK-nn`, 모션그래픽용 `STYLE_BIBLE`, DES-13 §1 `visual_style` 잠금 | 부분 존재. 키 스타일 프레임·장면별 색 곡선은 [grep] 없음 | 새 ID 대신 `WLD#look`(앵커)로 확장하고 P5 전 필수로 둔다 |
| M2 | 권리·안전 리스크 점검 | QA2 2.10(실존 인물·브랜드·음악 동의), DES-01 §3.2 차단 예외, `REF-*-rights` | QA2 시점에만 확인. P0–P1 조기 점검 없음 | BRF에 `risk` 절(실존 인물·종교 인용·아동·의료·음악) 추가, QA1에서 1차 확인 |
| M3 | 비용·크레딧 추정 | `AP-VID` 승인만 있고 추정 고지 절차 없음(`budget_descriptions.py`는 스킬 설명문 토큰 추정 도구라 무관) | 추정 산출물 없음. `model-facts/`에 단가 없음 | §8.3 예상 크레딧 보고서를 QA4 직후·GEN 전 단계에 둔다. 단가 필드는 `model-facts` 스키마에 선택 필드로 추가하고, 없으면 공급자 도구 조회, 그래도 없으면 `unknown` 고지 |
| M4 | 시청 안전(점멸·광과민), 자막 안전영역, 대비 | [grep] 점멸·광과민 설계 없음 | 누락 | QA4·QA-F 체크리스트 항목으로 추가(새 산출물 없이) |
| M5 | 로그라인 | SYN 안 서술. DES-17 `SYN-lite`에만 명시 | 약함 | `index_lint --stage script`에서 SYN 로그라인 필드 필수화 |
| — | 대본 낭독 청취 | story-writer 3a 선택 게이트 | 선택 | 내레이션 경로에서만 필수화 여부를 별도 결정 |

r1의 `PRE-MANIFEST`, `LOOKLOCK`, `RSK`, `EST`, `SAFE-CHECK` 신규 ID는 철회한다. 기존 ID의 앵커·절·체크리스트 항목으로 흡수해 원장·인덱스 부담을 늘리지 않는다.

## 10. 설계 QA 결과 (r1 → r2)

| ID | r1 문제 | 조치 |
|---|---|---|
| Q1 | `PRE-MANIFEST` 신설이 "병렬 원장 금지"와 충돌. `ledger.json`이 이미 버전·sha256·consumes·stale을 가짐 | 철회. 원장 기반 판정(§6) |
| Q2 | `exit = QAR PASS`가 DES-01 §3.2 회차 상한(2회 후 residual 진행)·QA1 RETHINK 예외와 충돌 | §5 판정 규칙 추가 |
| Q3 | `P5B_VOICE`, 승인 게이트(`AP-IMG`/`AP-AUD`/`AP-VID`) 누락 | §4 표에 반영 |
| Q4 | 종료점·직행·텍스트 전용·경로별 생략을 고려하지 않아 "모든 단계 필수"가 오탐 | §7 |
| Q5 | 연재(DES-17) 필수 산출물 누락 | §4 P1, §7 |
| Q6 | QAR 판정 파서 결함 2건 미발견 | F5·F6 재현, §5 |
| Q7 | 기존 검사 도구 미연결 미발견 | F8, §4 |
| Q8 | P1 내용 검사 도구 부재 미발견 | F9, §6.2 |
| Q9 | `--advance` 자리표시자 미해결·셸 실행 위험 | F10, §8 B1 |
| Q10 | `--strict` 기본화 시 기존 테스트 파손 | §8 B2 옵트인 |
| Q11 | 프로 진입 스크립트 자체 잠금 부재 | 확인됨(F13). §8 B4 |
| Q12 | 신규 ID 5개가 DES-03 인덱스 부담 증가 | 기존 앵커로 흡수(§9) |
| Q13 | "`main()` 항상 0"은 부정확(인자 오류 시 2) | §3 F7로 정정 |
| Q14 | 판정이 바이트 변조(원장 기록 후 파일 수정)를 못 잡음 | §6.1 sha256 대조 |

## 11. 남은 확인 사항

- `validate_project.py --profile preproduction`(구 v1 계획 JSON용)이 현 파이프라인에서 쓰이는지. 쓰이지 않으면 브릿지에 연결하지 않고 그대로 둔다.
- DES-23·24 결번 사유와 `manifest.json` 상태(`scaffold`, `0.1.0`) 정정(C3).
- §8.3 예상 크레딧 조회 수단: 공급자별(gflow·Higgsfield·Typecast·Fish Audio 등) 잔액·단가 조회 도구가 실제로 있는지 확인하고, 없는 공급자는 `unknown` 고지로 처리.
- B6 하네스별 훅 지원 범위(Claude Code·OpenCode·Pi·Codex).
- B5 도입 시 원장을 쓰는 기존 스크립트(`cp2.ledger` 사용처)와 테스트가 잠금에 걸리는지 전수 확인.
- §8.4 `orphaned` 재검증 기준: 앞 단계 보충 후 기존 뒤 단계 산출물을 언제 그대로 쓰고 언제 갱신하는지(상위 핀 불일치 외 내용 기준이 필요한지).
- 원장 미사용 기존 프로젝트의 이전 경로: 원장이 없으면 `unregistered`로 판정되므로, 기존 프로젝트에 `ledger.py register` 일괄 등록 절차가 필요한지.

## 12. 수용 기준 (테스트로 고정)

1. BRF+SYN만 → `current=P1`, `missing=[PLT, SCR]`.
2. CNT만 있는 프로젝트 → `current=S0` 또는 `P0`, CNT는 `orphaned`.
3. bible-inventory에 `ref:null` 항목 → P2 유지.
4. DNT가 없거나 씬 하나의 5항목이 빠짐 → `current=DNT`.
5. 컷 합계 ≠ 러닝타임 → P4 유지.
6. QAR 파일 `r2`=PASS, `r10`=REVISE → `fail`.
7. 본문에만 `PASS` 단어, 판정 필드 `pending` → `missing`.
8. 2회차 REVISE + `residual_risk` 기록, 차단 예외 없음 → `pass_with_residual`로 진행.
9. 권리 차단 결함 → 회차와 무관하게 `blocked`.
10. SCR v4 등록 후 SCR@v3을 소비한 CNT → stale, `current` 후퇴.
11. 원장 sha256 ≠ 파일 → `exit` 거짓.
12. `R-ANIMATIC` 경로 → P6 없이 `pre_complete` 가능. 근거 없는 P6 생략(경로 불일치) → 거짓.
13. `--strict`에서 위 실패가 있으면 종료 코드 3. 기본 모드는 기존 테스트 전부 통과.
14. `--advance`: 자리표시자를 해소하지 못하면 실행하지 않고 보고. QA4 `pre_complete` 거짓이면 `project_pre_to_pro.py`를 호출하지 않는다.
15. `project_pre_to_pro.py` 직접 호출도 `pre_complete` 거짓이면 차단.
16. **브릿지를 한 번도 호출하지 않은 시나리오**: QAR-1 없이 `WLD` 등록 → 차단(`blocked_by=QA1`). DNT 없이 `CNT` 등록 → 차단.
17. SCR v4 등록(되돌아가는 등록)은 허용되고, SCR@v3을 소비한 하류가 stale이 된다.
18. 같은 단계 재작업(CNT v2)과 `@draft`는 허용.
19. 면제 `RUL`이 있는 단계는 충족으로 보고 다음 단계 등록 허용.
20. `REF-CHR-01-voice`는 P2, `REF-CHR-01-front`는 P5로 판별된다.
21. `stage_bridge.py`·`ledger.py`·`project_pre_to_pro.py`가 같은 입력에 같은 판정을 낸다(공용 모듈 일치).
22. 예상 크레딧 보고서 없이는 GEN 제출이 차단된다. 보고서는 대상 수·모델·단위·근거·잔액을 포함한다.
23. 단가를 알 수 없으면 숫자를 만들지 않고 `unknown`과 사유를 표시한다.
24. 사용자 승인 전에는 유료 생성을 호출하지 않고, 승인 후에는 한도 없이 진행하며 재생성에 재승인을 요구하지 않는다. 승인은 보고서 해시·원문·시각과 함께 `RUL`에 기록된다.
25. 진행 중 누적 실제 소모가 보고되고, 예상과 크게 다르면 알림만 하고 중단하지 않는다.
26. 각본까지 완료(QA1 통과)된 프로젝트에 영상 요청 → `--plan`이 P2→DNT→P3→P4→QA2→P5→QA3→P6→QA4 순서를 내고, 기존 BRF~QAR-1은 `reuse`에 들어간다.
27. CNT만 있고 앞 단계가 빈 프로젝트 → 계획이 S0/P0부터 시작하고 CNT는 `orphaned`로 P3 `revalidate`에 들어간다. CNT를 삭제하지 않는다.
28. 보충 중 SCR이 v3으로 바뀌면 다음 진단에서 SCR@v2를 소비한 산출물이 stale이 되고 계획에 다시 들어간다.
29. 보충 루프는 §8.4 멈춤 조건과 §8.3 승인 외에는 멈추지 않는다(단계별 확인 질문 없음).
30. "프로덕션만" 요청 + 프리 부족 → 프리를 만들지 않고 G0 차단 보고 + 보충 계획 + 범위 확장 질문 1회.
31. 보충 도중 중단 후 재실행하면 진단 결과가 마지막 완료 단계 다음을 가리킨다(별도 진행 파일 없음).
32. `--plan`은 읽기 전용이다(원장·파일 무변경).

## 13. 구현 순서

1. 테스트 1–9 작성(TDD) → 공용 모듈 `cp2/stage_gate.py` 신설(§6.1a) → `_qar_status` 수정(F5·F6) → 판정 함수 교체(F1–F4) + `--strict`(B2) + B4 진입 잠금(테스트 15).
2. `index_lint --stage script`·DNT 검사(F9, §6.2), 기존 도구 연결(F8).
3. 원장 기반 stale·해시(테스트 10–11), 면제·경로(테스트 12).
4. B5 등록 잠금(테스트 16–21). 기존 `cp2.ledger` 사용처 전수 확인 후.
5. `--plan` 보충 계획(테스트 26–28, 30–32)과 오케스트레이터 `SKILL.md`의 보충 루프 지침(테스트 29).
6. `--advance`(테스트 14), B6 어댑터(하네스별 확인 후), §8.3 예상 크레딧 고지·승인(테스트 22–25).
7. M1–M5 문서 반영, C2(SKILL 요약), C3(manifest·결번).

## 14. 구현 기록 (r5, 2026-12-05)

### 14.1 파일

| 설계 | 구현 |
|---|---|
| §6.1a 공용 판정 모듈 | `video-preproduction-skills/scripts/cp2/stage_gate.py` (단계 표·QAR 파서·면제·경로 생략·등록 단계 매핑·`evaluate`·`check_registration`) |
| §5, F5·F6 QAR 파서 | `stage_gate.qar_report` (판정 필드만, 숫자 자연 정렬, `pass_with_residual`·`blocked`) |
| §6.2, F9 신규 검사 | `index_lint.py --stage script|dnt` → `stage_gate.check_script`/`check_dnt` |
| §8 B1/B2/B3, §8.4 | `scripts/stage_bridge.py` `--advance`·`--strict`(종료 코드 3)·`--plan`·`--endpoint` |
| §8 B4 진입 잠금 | `scripts/project_pre_to_pro.py` (`pre_incomplete` 차단) |
| §8 B5 등록 잠금 | `cp2/ledger.py` `StageLockError`, `ledger.py` CLI(JSON·종료 코드 1) |
| §8 B6 어댑터 | `scripts/stage_hook.py`, `references/harness-adapters.md` |
| §8.3 크레딧 | `cp2/credit_gate.py`, `scripts/credit_estimate.py`, `video-production-skills/production/credit.py`(`reserve`가 호출) |
| 테스트 | `qa/test_stage_gate.py`, `test_stage_plan.py`, `test_entry_lock.py`, `test_credit_gate.py`, `test_stage_hook.py`, 갱신 `test_stage_bridge.py`, 픽스처 `qa/pre_fixtures.py` |

### 14.2 설계와 달라진(또는 구체화한) 결정

1. **S0는 판정 단계에서 제외**했다. 경로 판정은 대화에서 이뤄지고 산출물은 `GPR.json`/`index.json`이며, 이 존재를 P0 종료 조건에 넣었다(빈 프로젝트의 현재 단계는 P0).
2. **원장이 아직 없는 프로젝트**는 파일 존재로 단계를 판정하고 `no_ledger` 경고를 낸다. 원장이 생기면 등록·stale·sha256을 엄격히 본다. 단 `pre_complete`(프로덕션 진입)는 원장이 있어야 참이다(§1 원칙: 미등록 산출물로는 진입 불가).
3. **파일 위치 규약**(DES-03에 없어서 정함): `DNT.md`는 `03_conti/`(없으면 `02_bible/`·`01_story/`·`00_brief/`도 허용), `bible-inventory.json`은 `02_bible/`, P5B 음성 매니페스트는 `04_board/voice-manifest.json`(또는 `05_voice/`·`06_prompt/`·`05_sheet/`), 시트는 `05_sheet/` 이하 아무 파일.
4. **유효한 `ledger.json`이 있을 때 원장 교차 검사는 `.md` 산출물에만** 적용한다(이미지 시트는 시트 명세로 등록되므로 제외, `index_lint --stage sheet`의 몫).
5. **P5B_VOICE는 조건부 필수**: `audio_path`가 `hybrid`/`separate`이거나, `native`인데 `custom_audio_clone=false`이고 재등장 화자(≥2컷)가 있을 때만 필수다. 아니면 `skipped: voice-lock:not-required`.
6. **경로 생략표**(`ROUTE_SKIPS`): `R-ANIMATIC`·`R-STILLS`·`R-WEBTOON-SHORTS`는 P5B·P6·QA4 생략, `R-CAPTION-ONLY`·`R-REMIX-SHORTS`·`R-CODE-MOTION`은 프리 파이프라인 대상 아님(`pipeline_exempt`).
7. **크레딧 승인 기록**은 새 상태 파일 대신 `RUL-nn`(원장 등록)으로 남기고 `credit-estimate-v1.json`의 sha256에 묶는다. 보고서를 다시 만들면 이전 승인은 무효다(새 예상을 보여 주고 새로 승인). 보고서 파일 자체는 증빙 산출물이며 상태 원장이 아니다.
8. **`--strict` 위반 목록**: stage_gap, orphaned, stale, unregistered, sha256 불일치, blocked QAR, goal 경고(프로/포스트 요청인데 상류 미완), `reviewer_mode=inline`. 아직 끝나지 않은 단계(예: P1 진행 중)는 위반이 아니다.
9. **테스트 우회**: 기존 픽스처는 단계 순서 밖에서 등록하므로 `CP2_STAGE_LOCK=off`·`CP2_CREDIT_GATE=off`를 자동 설정하는 conftest를 `qa/`, `video-preproduction-skills/tests/`, `video-production-skills/tests/`에 두었다. `@pytest.mark.stage_lock`/`credit_gate` 테스트는 잠금을 켠 채 실행한다. 기존 `qa/test_stage_bridge.py` 2개 테스트는 부분 산출물 픽스처가 DES-36과 충돌해(F1·F2가 바로 그 결함) 완전한 P0–P4 프로젝트 픽스처로 바꿨다.
10. **하네스 훅**: 이 저장소는 어댑터 CLI와 연결 지침까지 제공한다. 하네스 설정 파일 변경·전역 등록은 하지 않았다. Pi 이벤트 이름은 설치본 문서로 확인했고 다른 하네스는 미확인으로 표기했다.

### 14.3 수용 기준 ↔ 테스트 (§12 번호 기준)

| §12 기준 | 테스트 |
|---|---|
| 1, 3, 4, 5 (SYN만·bible·DNT·타임라인) | `qa/test_stage_gate.py`: `test_brf_and_syn_only_stays_in_p1`, `test_bible_partial_or_unassigned_stays_in_p2`, `test_missing_or_incomplete_dnt_blocks_p3`, `test_board_cut_sum_must_match_runtime` |
| 2 (CNT만) | `test_later_artifacts_without_earlier_stages_are_orphaned` |
| 6–9 (QAR) | `test_qar_*`, `test_inline_reviewer_warns`, `test_verdict_markup_and_unfilled_template`, `test_newer_unregistered_revise_beats_older_registered_pass` |
| 10, 11 (stale·sha256) | `test_stale_downstream_pulls_current_back`(현재 단계가 정확히 P3), `test_sha_mismatch_breaks_exit`, `test_unregistered_artifact_when_ledger_exists` |
| 12 (경로·면제) | `test_route_skip_*`, `test_waiver_*`, `test_blocked_qar_cannot_be_waived`, `test_qa_gate_waiver_needs_the_user_not_the_agent` |
| 13 (`--strict`) | `qa/test_stage_plan.py::test_strict_*` |
| 14 (`--advance`) | `qa/test_stage_plan.py::test_advance_*` |
| 15, 21 | `qa/test_entry_lock.py` |
| 16–20 | `qa/test_stage_gate.py` 등록 잠금·`test_artifact_stage_mapping`·`test_cli_blocks_with_json_and_exit_1`. 기준 18의 `@draft`: `register()`가 `@` 핀 ID를 거부하므로(`bare artifact ID` 규칙) 등록 허용 문구는 해당 없음, 같은 단계 재작업만 테스트 |
| 22–25 | `qa/test_credit_gate.py` (기준 22의 "GEN 제출 차단"은 `require_credit_approval` 단위 테스트와 `cli.py` 호출 순서 검사. `reserve` CLI 전체 실행 테스트는 없음) |
| 26–28, 30–32 | `qa/test_stage_plan.py` (기준 28은 `consumes`를 직접 편집해 stale 조건을 만들며 현재 단계는 `P1`–`P3` 범위로 단언) |
| 29 | 절차 규정. `--plan`의 `stops`가 멈춤 사유를 명시 |

### 14.4 남은 한계

- 아래 §14.5의 D3(허위 `approved_by: user`)·D4(환경 변수 해제)·D6·D10·D11·D16도 한계다.
- 원장에 등록하지 않고 파일만 만들거나 `ledger.json`을 직접 편집하는 것은 막지 못한다(전자는 `unregistered`로 진입이 막히고, 후자는 sha256 대조로 일부만 탐지).
- 기준 29는 모델이 §8.4를 따르는지에 달려 있다.
- 하네스 훅(B6)은 Pi 외 하네스에서 지원 여부 미확인이며 실제 등록은 하지 않았다.
- 공급자별 크레딧 조회 도구(gflow·Higgsfield·Typecast·Fish Audio 등)는 연결하지 않았다. 단가를 모르면 `unknown`으로 알린다(§8.3).

### 14.5 외부 감사 결과와 조치 (정적 감사: 실행 없이 코드·테스트를 읽은 결과)

2026-12-05 독립 감사 에이전트가 읽기만으로 점검했다(도구 제약으로 테스트·재현 실행 없음). 지적 중 실제 결함은 코드로 재현·수정했다.

| ID | 지적 | 처리 |
|---|---|---|
| D1 (높음) | `index-header.json`의 `QAR` 목록만으로 게이트 통과(재현 확인: `QAR-2`가 헤더만으로 `pass`) | **수정**: 헤더 목록은 증거가 아니다. QAR 보고서 파일(또는 원장 등록 파일)이 필요. `test_header_qar_list_is_not_evidence` |
| D2 (높음) | 면제가 `blocked` QAR을 덮어씀 | **수정**: 권리·안전 차단은 면제 불가. `test_blocked_qar_cannot_be_waived` |
| D3 | 에이전트가 `RUL`을 직접 써서 QA 게이트를 면제 | **부분 수정**: QA1–QA4 면제는 `approved_by: user`만 인정한다. 비게이트 단계는 감독 면제(사유 필수)를 허용한다. 에이전트가 `approved_by: user`라고 허위 기재하는 것은 코드로 막지 못한다 → 한계 |
| D5 | `--free-path`로 AP-VID 승인 우회 | **수정**: 무료 경로는 `AP-IMG`에서만 유효. `test_free_path_is_only_valid_for_images` |
| D7 | 원장에 등록된 낡은 PASS가 새 미등록 REVISE를 가림 | **수정**: 등록 파일과 `qa/` 파일이 회차 번호로 경쟁해 가장 새 것을 쓴다 |
| D8 | 미기입 양식값 `PASS \| REVISE`가 PASS로 읽힘 | **수정**: `\|`·`/`·`<>`·TBD가 있으면 `missing` |
| D9 | QAR-1 양식에 `verdict:` 줄이 없어 합법적 보고서가 통과 불능, `**Verdict:** PASS`도 불인식 | **수정**: 양식에 기계 판독 줄 안내 추가, 마크다운 강조 제거 후 파싱 |
| 테스트 | 기준 10·17 단언이 약함, §14.3 번호 매핑 오류 | **수정**: 기준 10은 `current == P3`, 기준 17은 버전·superseded 단언, §14.3을 §12 번호로 재작성 |
| D4 | `CP2_STAGE_LOCK=off`/`CP2_CREDIT_GATE=off`는 런타임에서 누구나 끌 수 있음 | **한계로 기록**: 경고만 출력한다. 테스트·마이그레이션용이며 제작 세션에서 설정하지 않는다. 하네스가 환경 변수를 통제하지 않으면 막을 수 없다 |
| D6 | 종료 조건에 §6.1이 말한 기계 검사 전부가 들어 있지 않음. `evaluate()`가 직접 확인하는 것은 script·DNT·inventory·timeline뿐이고 `prompt_lint`·`check_sheet_evidence`·`genre_dir lint` 등은 `--advance`로만 실행되며 결과가 기록되지 않음. 3바이트 PNG나 `# GEN`만 있는 파일도 P5·P6 산출물 조건을 충족 | **한계로 기록**: 해당 단계의 내용 품질은 QAR 판정(사람/검수자)과 `--advance`로 확인한다. QA4 진입 시 `project_pre_to_pro.py`가 `index_lint --stage board`를 실행한다. 단계별 lint 결과를 기록하는 장치는 후속 과제 |
| D10 | `production init`·`reserve`는 프리 완결을 확인하지 않음. 손으로 만든 `production-input-v1.json`은 프로덕션에 들어갈 수 있음 | **한계로 기록**: "프로덕션만" 요청은 승인된 외부 입력으로 시작하는 합법 경로(오케스트레이터 라우팅)라서 프로덕션 쪽에서 프리 원장을 요구하지 않는다. 투영 스크립트 경로만 잠긴다 |
| D11 | `AP-IMG`·`AP-AUD`는 보고서·승인 명령은 있지만 강제 지점(호출부)이 없음. 강제는 `AP-VID`(`reserve`)뿐 | **한계로 기록**: 이미지·음성 실행은 이 저장소 밖의 도구(`codex-imagen`, Typecast 등)가 하므로 호출부가 없다. `--plan`의 `stops`와 SKILL 체크리스트로 안내만 한다 |
| D12 | `--strict`가 무효 면제와 현재 단계의 QAR 실패를 보고하지 않음 | **한계로 기록**(현재 단계의 QAR 미통과는 위반이 아니라 진행 중 상태, §14.2-8) |
| D13 | 기준 18의 `@draft` 허용 문구는 공허 | §14.3에 명시 |
| D14 | `PREFIX_STAGE`에 설계 표에 없는 `CAM`·`LGT`·`LOOK`·`VFX`→P3 매핑 | 의도된 확장(콘티 부서 레이어 ID). 설계 §8.2 표에 반영 |
| D15 | `stage_bridge.STAGES`가 단계 순서 튜플을 중복 정의 | 기존 상수(판정 규칙 아님). 판정 규칙은 `stage_gate`에만 있음(기준 21 테스트는 규칙 3종만 grep) |
| D16 | 승인이 보고서 해시에만 묶여, 승인 후 보드·GEN 수가 바뀌어도 무효화되지 않음 | **한계로 기록**: 보고서는 `build_report`가 만든 대상 수를 담으므로 사용자가 대상이 바뀌었다고 판단하면 `report`를 다시 만든다(새 승인 필요) |

감사 에이전트의 판정은 "정적 검토만으로는 인증 불가(not certified)"였다. R14 독립 검증은 실행 가능한 검증자로 다시 받아야 한다.

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-05 | (신규) → `draft` | legacy(소급) | 최초 작성 커밋 6d79626 | DES-75 §2.4 소급 기록 |
| 2026-12-17 | `draft` → `review` | legacy(소급) | 설계·구현 정합 확인 | DES-75 §2.4 소급 기록 |
| 2026-12-19 | `review` → `approved` | user | 사용자 지시 "남은 작업들을 전부 진행하자"(2026-12-19, 기존 구현 문서 상태·승인 기록 소급 정비) | DES-75 §2.4 소급 |
| 2026-12-17 | `approved` → `active` | legacy(근거 커밋) | 구현 커밋 cd05372 및 회귀 테스트 확인 | DES-75 §2.4 소급 기록 |
