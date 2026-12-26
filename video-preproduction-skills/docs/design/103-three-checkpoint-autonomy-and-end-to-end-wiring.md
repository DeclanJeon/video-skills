# DES-103 — 3대 체크포인트 자율 제작 아키텍처 및 엔드투엔드 자동 연결 계약

- **문서 ID:** `DES-103` · **버전:** `r1` · **작성일:** 2026-12-26
- 상태: `active`
- **상위/연계 계약:** [DES-36](36-preproduction-completeness-contract.md) · [DES-63](63-previs-pill-character-drift-and-reverse-analysis.md) · [DES-71](71-story-choices-and-orchestrator-bridge.md) · [DES-73](73-visual-progression-transition-grammar-and-directing-preview.md) · [DES-96](96-consistency-loop-gate-contract.md) · [DES-100](100-frame-driven-rough-preprod-mode.md) · [DES-101](101-cinematic-acting-subbeats-facs-and-vocal-dynamics.md) · [DES-102](102-acting-knowledge-dbs-auto-planner-and-model-fit-qa.md)
- **적용 부서:** `video-skills`(오케스트레이터), `production-director`, `storyboard-artist`, `performance-director`, `production-supervisor`, `postproduction-supervisor`, `production-qa`

---

## 1. 핵심 원칙 (사용자 개입 경계)

`video-skills`의 기본 제작 경험을 **"초반 입력·선택 + 3대 단계 종료 체크포인트 검증만 사용자 개입, 단계 내부는 100% 스킬 자율 처리"**로 고정한다.

| 사용자 개입 지점 | 사용자가 하는 일 | 스킬이 하는 일 |
|---|---|---|
| **0. 초반 입력·선택 (`S0`–`S0b`)** | 주제·목적·장르·화풍·화면비·길이·프로바이더/모델·종료점·예산 허용치 선택 | 7대 축 브리프 잠금(`direction-brief.json`), 프로바이더 등록(`video_providers.py`), 프로젝트 홈 생성(`S0c`), `preprod_mode` 자동 판정(`frame_driven` 기본) |
| **1. 프리프로덕션 종료 검증 (`CP-PRE`)** | 시놉·대본 요약, `P2` 기준 시트 이미지, 10열 러프 보드, 통합 크레딧 견적 1회 확인 후 **승인 / 수정 지시** | `P0 → P1 → QA1 → P2 → P4` 전 과정 무중단 자율 수행 (`SCR`→러프 보드→`start_source`/`end_state`→`acting-plan-v1.json`→`consistency`→통합 견적 산출) |
| **2. 프로덕션 종료 검증 (`CP-PRO`)** | 러프 연결본(`render-review`) 재생 확인, 컷별 채택/재시도 결과, 실사용 크레딧 확인 후 **포스트 진행 / 특정 컷 재작업 지시** | 컷별 ① Start/End 프레임 생성·QA 잠금(`FD01`–`FD04`) → ② `frame_refinement_note` + `DES-101/102` 프롬프트 컴파일 → ③ `draft`/`480p` 생성 → ④ Wave 2 오디오(`VO`/`MX`/`FX`) → ⑤ QA5·음성/무음 검증·러프 연결본 빌드까지 무중단 자율 수행 |
| **3. 포스트프로덕션 종료 검증 (`CP-POST`)** | 최종 `1080p` 마스터 영상·자막·음량·콘택트 시트 최종 검수 후 **납품 확정 / 후반 수정 지시** | Probe/Conform → 편집 → 색매칭 → 선 1080p 업스케일 → 자막/모션 → 4스템 48kHz 믹스·LUFS 정규화 → 4계층 QA(`NSV`/`audio_seam`/`audio_cue_coverage`/`PG5`/`PG6`)까지 무중단 자율 수행 |

---

## 2. 현재 구조 감사 결과 — 해소해야 할 7대 공백

### 2.1 중간에 사용자를 멈추게 하는 수동 스톱 (A그룹)

1. **중간 선택 스톱 3종 분산** (`SKILL.md`, `scripts/stage_bridge.py`)
   - `P1` 직전 `story_pitch.py` (피치 카드 선택)
   - `P2` 종료 시 `look_frames.py select` (룩 프레임 2~3장 선택)
   - 프로덕션 진입 직전 `video_providers.py select` (영상 프로바이더 선택)
   - **해결:**
     - `story_pitch`·`video_providers`는 **초반(`S0b`)**에 한 번에 확정한다.
     - 화풍/룩이 `S0b`에서 이미 선택된 경우 `P2`의 `look_frames.py`는 자동 위임(`source="delegated"`, `rule="s0b_aesthetic_locked"`)으로 통과시키고, 최종 시각 확인은 **`CP-PRE` 프리 종료 체크포인트**에서 `P2` 기준 시트 썸네일과 함께 1회로 통합한다.
     - 사용자가 초반에 프로바이더 선택을 보류한 경우에만 `CP-PRE` 체크포인트 카드에 포함해 1회 확정한다(에이전트 임의 선택 금지 원칙 유지).
2. **크레딧 승인 4중 분리** (`video-preproduction-skills/scripts/cp2/credit_gate.py`)
   - 현재 `AP-IMG`, `AP-VID`, `AP-AUD`, `AP-MUS`가 단계별로 분리되어 최대 4회 승인 중단이 발생할 수 있다.
   - **해결:** 개별 게이트 파일/검증 계약(`DES-36 §8.3`)은 하위 호환으로 유지하되, **통합 견적 승인(`credit_estimate.py report --bundle` / `approve --bundle`)**을 도입해 `CP-PRE` 종료 시점(또는 유료 이미지가 필요한 경우 `S0b` 직후) **1장의 통합 예산 요약**으로 4개 게이트를 일괄 승인·기록한다.
3. **특수 편집 경로의 중간 승인 훅** (`R-LONG-TO-SHORTS`, `R-BRANDED-SHORTS-EDIT`, `R-REVIEW`)
   - `clip_plan.approved.json`, `approve-pipeline` 반복, 렌더 전 승인 등이 중간 정지를 유발한다.
   - **해결:** 특수 편집 경로에서도 `autonomy_mode: "checkpoint_3"`일 때는 `plan/roughcut` 단계의 중간 승인을 `CP-PRE`(편집안 확정) 1회로 수렴하고, 프록시/마스터 결과 검수는 `CP-POST`로 모은다(저작권/공정이용/초상권 차단만 예외 유지).

### 2.2 스킬이 자율 처리해야 하는데 비어 있는 자동 연결 (B그룹)

4. **`acting_planner.py` 자동 호출 연결 누락**
   - 현재 `scene_prompt_compile.py`는 `06_prompt/acting-plan-v1.json`이 **이미 존재할 때만** 로드한다.
   - **해결:** 드라마·대화 씬(발화 라인 `Dnnn >= 2` 또는 대사 포함 씬)에서 `acting-plan-v1.json`이 없거나 `SCR.md`보다 오래됐으면 `scene_prompt_compile.py` 및 `project_pre_to_pro.py`가 `acting_planner.py plan --all-scenes --write`를 자동 실행하도록 연결한다.
5. **`SCR.md` → 10열 러프 보드(`04_board/index.csv`) 자동 생성기 부재**
   - `rough_board_anchors.py`는 기존 보드의 빈 `start_source`/`end_state`를 채우지만, 대본(`SCR.md`)·플롯(`PLT.md`)·바이블(`bible-inventory.json`)에서 10열 러프 보드 초안 자체를 결정론적으로 생성하는 빌더가 없다.
   - **해결:** `rough_board_anchors.py build --project <ROOT> --write` 서브커맨드를 추가해 `SCR.md` 씬·대사·등장인물·장소·소품과 `acting_planner` 샷 구조를 바탕으로 10열 `04_board/index.csv` + `index-header.json` 초안을 자동 생성한다.
6. **`production/frame_lock.py` CLI 및 자동 QA 연결 부재**
   - `FD01`–`FD04` 차단 게이트와 `record_frame_qa()` 함수는 구현됐으나, 에이전트가 터미널에서 즉시 호출하는 CLI가 없다.
   - **해결:** `python3 video-production-skills/production/frame_lock.py lock|verify --project <ROOT> --clip <CLIP_ID> --frames ...` CLI를 추가하고, `frame_refinement_note` 미작성 시 경고/보완 안내를 함께 출력한다.
7. **3대 체크포인트 단일 검수 리포트 부재 (`checkpoint_report.py`)**
   - 현재 검증 결과가 `stage_gate`, `consistency`, `credit_gate`, `frame_lock`, `check_voice_consistency`, `non_silent_video_gate`, `audio_seam_check`, `audio_cue_coverage`에 흩어져 있다.
   - **해결:** `scripts/checkpoint_report.py --project <ROOT> --phase pre|pro|post [--json]`를 신설해 각 단계 종료 시 사용자에게 보여줄 **단일 검수 카드(Markdown + JSON)**를 자동 집계한다.

---

## 3. 3대 체크포인트 자율 전환 시 추가로 보완해야 하는 8대 안전·품질 과제

사용자 개입을 3회로 줄이면 **“중간에 사람이 눈으로 잡아주던 오류”를 코드·자동 QA가 대신 잡아야 한다.** 아래 8가지를 함께 설계·보완해야 품질 하락이나 크레딧 사고 없이 자율 주행이 성립한다.

### 3.1 크레딧 폭주·무한 재시도 방어 서킷 브레이커 (필수)
- **위험:** `CP-PRE`에서 통합 승인을 받아 프로덕션을 무중단 실행할 때, 특정 컷의 반복 재시도나 모델 단가 변동으로 승인 예산을 크게 넘길 수 있다.
- **보완 설계:**
  - `credit_spend.py` + `production/credit.py`에 **프로젝트 예산 상한 가드** 추가: 실사용 누적 크레딧이 승인 예상치의 `1.3x`(또는 사용자 지정 상한)를 초과하거나, 동일 프로젝트 내 `max_retry=2` 초과 컷이 **연속 2개 이상** 발생하면 즉시 일시정지하고 `budget_circuit_breaker` 사유로 사용자에게 보고한다.
  - 단가 미상(`unknown`) 모델은 기존 `DES-36 §8.3`대로 1컷 파일럿 확인 또는 `acknowledged_unknown` 명시 없이는 대량 배치를 돌리지 않는다.

### 3.2 `P2` 기준 시트 자동 품질 게이트 강화 (룩 선택 스킵 보완)
- **위험:** `P2` 끝에서 사용자 룩 선택을 생략하고 바로 `P4`로 넘어가면, 얼굴 붕괴·의상 불일치·화풍 이탈된 `CHR`/`LOC` 시트가 프리 전체를 오염시킬 수 있다.
- **보완 설계:**
  - `P2` 기준 시트 생성 직후 **자동 시각 검수(`face_gate.py` + `consistency_gate` `ref_matches` 독립 검수자)**를 필수로 통과시켜 결함 시트를 자체 재생성한다(최대 2회).
  - `CP-PRE` 체크포인트 카드에 `02_bible/refs/` 기준 시트 썸네일/파일 경로와 자동 검수 점수를 맨 앞에 노출한다.

### 3.3 체크포인트 반려(수정 지시) 시 국소 롤백·재실행 계약 (`Surgical Rollback`)
- **위험:** 사용자가 `CP-PRE`에서 "주인공 의상만 바꿔줘" 또는 `CP-PRO`에서 "3번 컷 연기만 다시 뽑아줘"라고 했을 때, 전체 단계를 처음부터 다시 돌리면 시간·크레딧이 낭비되고, 반대로 연관 산출물 무효화를 놓치면 구 에셋이 섞인다.
- **보완 설계:**
  - `checkpoint_report.py`에 영향 범위(Impact Map) 출력 추가:
    - `CP-PRE` 반려: `CHR`/`LOC` 수정 → 해당 에셋 참조 컷의 `frame-qa-locks.json`만 무효화, 나머지 대본·보드는 보존.
    - `CP-PRO` 반려: 특정 컷(`GEN-03`) 수정 → 해당 컷 + 체이닝 후속(`prev_tail` 의존) 컷만 재실행, 독립 씬·채택 컷·Wave 2 오디오 중 무관 스템은 재사용.
    - `CP-POST` 반려: 자막/색/음량만 수정 → 프로덕션 재실행 금지, `postproduction.py` 해당 연산만 재렌더.

### 3.4 프로덕션 `CP-PRO` 체크포인트용 러프 연결본(`render-review`) 자동 생성
- **위험:** 프로덕션이 끝나고 클립 파일 10개만 던져주면 사용자는 흐름·연결·음성을 제대로 검증할 수 없다.
- **보완 설계:**
  - `CP-PRO` 리포트 생성 전, 채택 테이크를 단일 패스 `render-review`로 이어 붙인 **프리뷰 MP4(`07_takes/review/rough-assembly.mp4`)** + `check_voice_consistency.py`(화자 F0 드리프트) + `non_silent_video_gate.py`(`NSV01`–`NSV04`) + 컷별 재시도·실사용 크레딧 표를 자동 첨부한다.

### 3.5 프레임 주도(`frame_driven`) 프로덕션의 `frame_refinement_note` 자동 초안 + 검증
- **위험:** `frame_lock.py`가 Start/End 프레임 파일과 SHA QA 잠금을 강제하더라도, 2단계에서 실제 고정된 프레임을 보고 프롬프트를 보완하는 `frame_refinement_note`가 비어 있으면 구도·조명 드리프트가 남는다.
- **보완 설계:**
  - `frame_lock.py`에 선택적 안내 플래그(경고 수준)를 두어, 확정 프레임이 잠긴 컷의 sidecar에 `frame_refinement_note` 또는 `"frame_refinement_skipped_reason"` 기록을 확인하고 `CP-PRO` 리포트에 반영한다.

### 3.6 자율 실행 중단·재개(Crash/Timeout Resume) 내결함성
- **위험:** 프리·프로·포스트 내부를 묻지 않고 길게 자동 실행하면 네트워크 오류·프로바이더 대기열 초과(`queue_full`)·세션 중단이 발생할 수 있다.
- **보완 설계:**
  - 모든 자율 루프는 매 컷/단계 완료마다 디스크 상태(`ledger.json`, `frame-qa-locks.json`, `credit-spend.jsonl`, `checkpoint-state.json`)를 원자적으로 갱신해, `stage_bridge.py --resume` 호출 시 이미 완료·잠금된 컷을 건너뛰고 실패 지점부터 즉시 재개한다.

### 3.7 절대 우회 불가 "중간 예외 중단(Hard-Stop Exception)" 4대 경계
3대 체크포인트 원칙이더라도 아래 4가지가 발생하면 **즉시 중단하고 사용자에게 보고**한다(자율 우회 금지):
1. **권리·초상권·안전/저작권 차단** (`rights_ledger` 미충족, 실존 인물 Safety Block, 저작권 위반 우려)
2. **예산 서킷 브레이커 / 단가 미상 유료 호출** (`DES-36 §8.3`, 승인 예상치 초과)
3. **자동 복구 한계 도달** (`consistency_gate` 동일 항목 3회 연속 실패 exit 3, 컷 재시도 `max_retry=2` 초과 연속 발생)
4. **외부 필수 도구 신규 설치 또는 사용자 원본 소재 부재** (파일/소스 자체가 없는 경우)

### 3.8 기존 계약·테스트 100% 하위 호환 (`autonomy_mode`)
- **위험:** `DES-36`, `DES-71`, `DES-73` 및 특수 경로(`R-REVIEW`, `R-BRANDED-SHORTS-EDIT`, `R-LONG-TO-SHORTS`)에 기존 수동 게이트를 검증하는 테스트가 다수 존재한다.
- **보완 설계:**
  - 프로젝트 브리프(`00_brief/direction-brief.json` · `00_brief/index.json`)에 `"autonomy_mode": "checkpoint_3"`(신규 기본) | `"legacy_stepwise"`(구 프로젝트 폴백)를 도입한다.
  - 기존 CLI(`look_frames.py`, `story_pitch.py`, `video_providers.py`, `credit_gate.py`)의 스키마와 단독 호출 테스트는 깨지 않고, 오케스트레이터(`stage_bridge.py` + `checkpoint_report.py`)가 `autonomy_mode`에 따라 중간 스톱을 통합/위임한다.

### 3.9 클립 간 순차 체이닝 자동화 완결 (`생성 → QA 채택 → 마지막 프레임 추출 → 다음 클립 첫 프레임`)
- **현황 점검:** 핵심 부품은 이미 구현되어 있다 — `production/contracts.py` `ready_clips()`(직전 클립 QA 채택 전까지 후속 클립 실행 차단), `production/tail_extract.py` `extract_clean_tail_frame()`(끝 8프레임 중 모션 블러 최소·선명도 최고 프레임 자동 추출 + SHA 계보), `production/bindings.py`(추출 PNG와 직전 채택 테이크 간 SHA/프레임 범위 일치 검증).
- **끊긴 연결 고리 3곳 (보완 필수):**
  1. **`accept_take()` ↔ `extract_clean_tail_frame()` 자동 연결 누락:** 현재 `review`(QA 채택)와 `extract-tail`(마지막 프레임 추출)이 별도 수동 명령으로 분리되어 있다. → QA 채택 직후 후속 클립이 `prev_tail` 참조를 필요로 하면 자동으로 가장 선명한 마지막 프레임을 추출·저장하고 다음 클립 입력으로 준비하도록 연결한다(`production/cli.py` · `production/tail_extract.py`).
  2. **`frame_driven` 모드 `prev_tail` 순차 의존성 자동 바인딩 누락:** `standard` 모드는 `generation_manifest.py`가 보드의 `join_relation` + `start_source="prev_tail"`로 `Clip.references`·`JoinPlan`을 묶지만, `frame_driven` 러프 보드에는 `join_relation` 열이 없어 `start_source="prev_tail"`이 실제 `Batch` 의존성(`ready_clips` 차단)으로 자동 연결되지 않는다. → `frame_driven` 인계·배치 생성 시 `start_source == "prev_tail"`인 컷에 직전 클립 `Reference(role="prev_tail", modality="image")`와 `JoinPlan(relation="continuous_action", start_source="prev_tail")`을 자동 생성해 앞 클립 QA 채택 전에는 다음 클립을 절대 열지 못하게 강제한다.
  3. **`extract_clean_tail_frame()` ↔ `frame_lock.py`(`FD04`) 자동 잠금 연동:** 추출된 마지막 프레임을 다음 클립 시작 프레임으로 쓸 때, 선명도 하한선(`min_sharpness`)을 통과한 추출 프레임은 자동으로 `frame-qa-locks.json`에 `derived_from_accepted_clip` SHA 잠금을 기록해 `FD01`/`FD03`/`FD04`와 끊김 없이 연동한다(블러 프레임만 남았을 때는 자동 거부 후 직전 클립 재검토).

---

## 4. 3대 체크포인트 리포트 규격 (`checkpoint_report.py`)

| 체크포인트 | 실행 명령 | 카드에 반드시 포함할 실측 항목 | 사용자 선택지 |
|---|---|---|---|
| **`CP-PRE`** | `checkpoint_report.py --project <ROOT> --phase pre` | ① `stage_gate` 통과 여부 ② `consistency` 점수(`frame_driven`/`images`) ③ 대본 3줄 요약 + 컷 수/총 길이 ④ `P2` 기준 시트 이미지 목록(`02_bible/refs/*`) ⑤ `acting-plan`·`start_source`/`end_state` 자동 산출 요약 ⑥ **통합 예상 크레딧(`AP-IMG/VID/AUD/MUS`) + 선택 프로바이더** | `승인(프로덕션 진행)` / `특정 항목 수정` |
| **`CP-PRO`** | `checkpoint_report.py --project <ROOT> --phase pro` | ① 러프 연결본 영상 경로(`rough-assembly.mp4`) ② 컷별 채택률·`FD01~FD04` 프레임 잠금 현황·재시도 횟수 ③ `non_silent_video_gate`(`NSV01~04`) + `check_voice_consistency` 결과 ④ Wave 2 오디오 스템(`VO`/`MX`/`FX`) 검증 결과 ⑤ **실사용 크레딧 vs 승인 예산** | `승인(포스트 진행)` / `특정 컷만 재작업` |
| **`CP-POST`** | `checkpoint_report.py --project <ROOT> --phase post` | ① 최종 `1080p` 마스터 경로 + 콘택트 시트 ② 음량/무음 실측(`LUFS`, `dBTP`, `NSV01~04`) ③ `audio_seam_check` + `audio_cue_coverage` 결과 ④ 자막 가독성/겹침 + 업스케일 순서(`선 1080p → 후 자막`) 확인 ⑤ `PG5`/`PG6` 판정 및 출처/권리 원장(`attribution`) | `최종 납품 확정` / `후반 항목 수정` |

---

## 5. 단계별 구현 로드맵 (작업지시서 분할 기준)

| 단계 | 범위 | 주요 파일 |
|---|---|---|
| **W1. 자율 실행 빈칸 해소 + 순차 체이닝 자동화** | `acting_planner` 자동 호출 연결, `SCR → 10열 러프 보드` 자동 생성기(`rough_board_anchors.py build`), `frame_lock.py` CLI(`lock`/`verify`), **`accept_take → extract_clean_tail_frame → frame_lock` 자동 체이닝 및 `frame_driven` `prev_tail` 의존성 자동 바인딩(§3.9)** | `scene_prompt_compile.py`, `project_pre_to_pro.py`, `rough_board_anchors.py`, `production/frame_lock.py`, `production/tail_extract.py`, `production/cli.py`, `scripts/generation_manifest.py` |
| **W2. 3대 체크포인트 리포트 + 국소 롤백** | `checkpoint_report.py`(`pre`/`pro`/`post`) + Impact Map + `rough-assembly.mp4` 연결 | `scripts/checkpoint_report.py`, `scripts/stage_bridge.py` |
| **W3. 중간 스톱 통합 + 통합 크레딧 승인 + 서킷 브레이커** | `autonomy_mode: "checkpoint_3"`, `S0b` 프로바이더/피치 통합, `look_frames` 자동 위임, `credit_gate` `--bundle` 일괄 승인, 예산 `1.3x` / 연속 2컷 실패 서킷 브레이커 | `scripts/direction_brief.py`, `scripts/stage_bridge.py`, `scripts/credit_estimate.py`, `cp2/credit_gate.py`, `production/credit.py`, `SKILL.md` |
| **W4. 테스트·거버넌스·문서 동기화** | `test_des103_three_checkpoint_autonomy.py` + 기존 전체 테스트 회귀 0건 확인 + `STATUS.md` 갱신 | `tests/test_des103_three_checkpoint_autonomy.py`, `SKILL.md`, `DES-103` (`draft → active`) |

---

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-26 | `(신규)` → `draft` | user | 사용자 지시: "사용자의 개입은 초반 요구사항 입력 및 선택, 프리/프로/포스트 단계가 끝났을 때의 검증이다. 나머지는 video-skills에서 알아서해야된다. 설계문서에 기록해둬 그리고 또 보완해야되는게 어떤게 있는지 체크해보자." | 3대 체크포인트 자율 아키텍처 + 7대 공백 + 8대 추가 보완 과제 초안 |
| 2026-12-26 | `draft` → `review` | agent(agy) | §3.9 클립 간 순차 체이닝 자동화 보강 및 W1–W4 구현·테스트 통과 | 자체 검증 |
| 2026-12-26 | `review` → `approved` | user | 사용자 지시: "응 진행하자." | W1–W4 구현 승인 |
| 2026-12-26 | `approved` → `active` | agent(agy) | 인수 보고서 `docs/qa/2026-12-26-des103-acceptance-report.md` 및 전체 테스트·거버넌스 0 error 통과 | 정본 활성 |
