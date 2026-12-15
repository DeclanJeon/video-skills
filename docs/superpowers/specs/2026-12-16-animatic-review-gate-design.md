# 애니매틱(가편집본) 검수 게이트 설계 — ANIM / QA-A

- **날짜:** 2026-12-16
- **대상 저장소:** `video-skills` (오케스트레이터 + `video-preproduction-skills`)
- **선행 계약:** DES-36(프리 완결 계약), DES-15(무성 애니매틱), DES-14 §4(무음 검수), DES-58(감정·연출 ID), DES-03(아티팩트)
- **새 계약 번호:** DES-64 (구현 시 `video-preproduction-skills/docs/design/64-animatic-review-gate-contract.md`)

## 1. 의도와 이유

프리프로덕션은 지금 정지 시트 검수(QA3, `check_sheet_evidence.py`)까지만 있고, **컷을 시간축에 놓고 실제 재생물로 흐름·리듬·감정 포인트를 확인하는 단계가 없다.** `build_animatic.py`는 도구로 존재하지만 `film-editor`의 "선택" 절차이고, `stage_bridge`/`stage_gate`의 어느 단계도 이를 요구하지 않는다.

목표: **프리프로덕션의 마지막에, 스토리보드 보드(`04_board/index.csv`·패널·시트)로 가편집본을 실제로 조립하고, 렌더된 프레임을 컷 단위로 하나씩 검수해(이야기 흐름·리듬·시놉/감정 포인트 적합성·가독성) 전 컷 PASS가 확정된 뒤에만 프로덕션으로 넘어가게 한다.** 검수 결과가 프롬프트 동결(QA4)보다 앞에서 확정되게 하여, 수정이 QA4 산출물을 무효화하지 않게 한다.

## 2. 목표 / 비목표 / 안티골

**목표**
- 프리 단계 `ANIM`(가편집본 빌드+컷별 검수 기록)과 게이트 단계 `QA-A`(QAR-A)를 DES-36 단계 기계에 넣는다.
- 가편집본·검수 기록을 입력 해시(보드·패널·헤더)와 렌더 결과에 핀한다. 입력이 바뀌면 자동으로 stale.
- 컷별 4축 판정 + 수정 지시(어느 업스트림을 고칠지)를 구조화 JSON으로 남기고, 수정 후에는 **바뀐 컷만** 재검수(나머지는 해시 일치 시 승계).
- 결정론적 도구 CLI 하나(`animatic_review.py`)로 build → pack → record → verify.

**비목표**
- 포스트프로덕션 수령·편집 계약 변경.
- 유료 생성/API 호출 추가. 도구는 `python3`+`ffmpeg`/`ffprobe`+`Pillow`만 쓴다.
- 정지 시트 검수(QA3) 대체. QA3는 그대로 패널 정체성·연속성·가독성을 본다.
- 감정·이야기 판정의 자동화. 기계 검사는 advisory이며 사람 축 판정을 대체하지 않는다.

**안티골**
- 파일 존재만으로 통과하는 게이트.
- 실제 렌더 프레임/재생 없이 "리듬 PASS".
- 선택 절차로 남아 일반 경로에서 건너뛰어지는 것.

## 3. 제약

- DES-36 게이트 판정의 단일 정본은 `video-preproduction-skills/scripts/cp2/stage_gate.py`. 다른 모듈이 단계 표·QAR 파서를 재정의하지 않는다.
- 기존 `build_animatic.py` CLI(위치 인자 `project_dir`, `05_panels/`, `06_animatic/silent_animatic.mp4` 기본)는 계속 동작해야 한다(하위호환).
- 기존 출력 덮어쓰기 금지(버전 디렉터리). HTML 미리보기는 증거로 인정하지 않는다(QA3 규칙과 동일).
- 진행 중인 기존 프로젝트는 `RUL-nn` waiver로 통과 가능(게이트 단계 QA-A는 `approved_by: user`만).
- `qa/gates.toml`의 기존 게이트(`--quick`)가 계속 통과해야 한다. 테스트 픽스처(`qa/pre_fixtures.py` 등)가 `PRE_STAGES` 변경 영향을 받는다.

## 4. 검토한 접근

| 접근 | 내용 | 판정 |
|---|---|---|
| **A (선택)** | 독립 프리 단계 `ANIM` + 게이트 `QA-A`를 `P5B_VOICE`와 `P6` 사이에 추가 | 최종 확정이 구조적으로 강제되고, 타이밍이 음성 실측으로 확정된 뒤이며, QA4 프롬프트 동결 이전이라 수정 비용이 최소. 단계 표·픽스처 갱신 범위가 큼 |
| B | QA3에 재생 검수를 확장 | QA3는 P5B_VOICE·P6 이전이라 컷 길이가 추정치. "프리 전부 끝난 뒤 최종 검수" 요구와 시점 불일치 |
| C | 인계 게이트(`pre_complete`)에만 검수 계약 추가 | 변경은 작지만 "가장 낮은 미충족 게이트"에 독립 단계로 보이지 않고 `pre_incomplete`에 섞임 |

## 5. 설계

### 5.1 파이프라인 위치

```
P5 → QA3 → P5B_VOICE → ANIM → QA-A → P6 → QA4 → (프로덕션 진입)
```

- `PRE_STAGES = ("P0","P1","QA1","P2","DNT","P3","P4","QA2","P5","QA3","P5B_VOICE","ANIM","QA-A","P6","QA4")`
- `GATE_STAGES`에 `"QA-A": "QAR-A"`, `QAR_STAGE`에 `"A": "QA-A"` 추가. QAR 파서(`qar_report`)는 그대로 `QAR-A*.md`를 읽는다.
- `TEXT_ONLY_LAST = "QA2"` 유지 → 텍스트 전용 종료점은 영향 없음.
- 경로별:
  - `R-ANIMATIC`: 기존처럼 `P5B_VOICE`·`P6`·`QA4`를 건너뛰되 **`ANIM`·`QA-A`는 필수**(가편집본이 곧 제작물이며 검수 후 포스트로).
  - `R-STILLS`·`R-WEBTOON-SHORTS`: `ANIM`·`QA-A` 필수(스틸 조립 전 타이밍/리듬 확인).
  - 기존 `PRE_STAGES` 전체 스킵 경로(`R-CAPTION-ONLY` 등): 변경 없음.
- 무성/비언어 판정: `production_tier == "silent_animatic"` 또는 route `R-ANIMATIC`이면 검수 기록에 `silent_narrative_watched`(DES-14 §4 3문항 확인) 불리언 필수.
- 기존 프로젝트: waiver만. `RUL-nn`에 `waived_stage: ANIM`(감독 가능), `waived_stage: QA-A`(`approved_by: user`만).

### 5.2 산출물 레이아웃 (버전 디렉터리, 덮어쓰기 금지)

```
06_animatic/
  v01/
    animatic.mp4          # 렌더된 가편집본 (fps/res/aspect는 헤더·인자 기준)
    build.json            # animatic-build-v1 (해시 핀·컷 타임라인·기계 검사)
    review-sheet.png      # 컷별 검수 시트 (렌더 프레임 미드포인트 + PTS + 메타)
    review-sheet.json     # 시트 셀 ↔ 컷 ↔ 패널/시트셀 ↔ 프레임 파일 매핑(해시 포함)
    frames/<cut>.png      # 컷 미드포인트 렌더 프레임 (PTS 각인)
  v02/ ...
  review.json             # animatic-review-v1 (최신 라운드 검수 기록)
qa/QAR-A-r{N}.md          # 게이트 QAR (record가 review.json에서 생성)
```

- 최신 빌드 = `06_animatic/v*/build.json` 중 번호 최대. `review.json`은 `build_id`(버전 디렉터리 경로 + `build.json` sha256)로 특정 빌드를 핀한다.
- **빌드 멱등성(중요):** 빌드는 입력·파라미터로 키를 잡는다. `build_key = sha256(inputs 해시 + fps/aspect/no_audio 파라미터)`. 최신 빌드의 `build_key`가 현재와 같으면 새 버전 디렉터리를 만들지 않고 그 빌드를 재사용하고 종료 0을 낸다. 입력이 바뀐 경우에만 `vNN+1`을 만든다. (`stage_bridge --advance`가 반복 호출해도 기록된 리뷰를 stale로 만들지 않는다.)
- `build.json` 필드(확정):
  - `schema: "animatic-build-v1"`, `version: N`, `created_at`(핀 해시에서 제외), `fps`, `width`, `height`, `aspect`, `duration_s`, `build_key`, `video_sha256`, `audio_mode`(**항상 `"silent"`** — 프리 단계는 음성을 섞지 않는다. 아래 규격 참조)
  - `inputs`: `index_csv_sha256`, `index_header_sha256`, `panels: {panel_id: sha256}` (**그 컷 행에 나열된 모든 패널**, 확장 후), `cam_artifacts: {ref: sha256}`(모션 해석에 실제로 읽은 CAM 문서만; 없으면 빈 객체), **`story_docs: {SYN|PLT|SCR|DNT|CTY: sha256}`**(`index-header.json`의 문서 핀을 원장/프로젝트에서 해석한 실제 파일 해시 — 서사·연출 문서가 바뀌면 가편집본 검수가 stale), **`sheets: {sidecar: sha256}`**(`SHT-*.cells.json`을 읽었을 때)
  - 컷별 `input_sha256`에는 index 행 필드·그 컷 모든 패널 해시·`frame_in/frame_out`에 더해 **해석된 모션 서명**(`motion_source` + 일치 키워드 또는 CAM 문서 해시)을 포함한다. CAM 문서 내용이 바뀌면 해당 컷만 재검수 대상이 된다.
  - `cuts[]`: `cut`, `t_start_s`, `t_end_s`, `frames`(정수), `frame_in`, `frame_out`, `panel_ids[]`, `multi_panel`(bool, 첫 패널로 렌더), `scene`, `episode`, `camera`, `motion_source`(`modifier|artifact|static`), `transition_out`, `emotion_id`(있으면), `arc_shape`(있으면), `beat_ref`(행 `beats` 열 값), `rendered_start_s`, `rendered_end_s`, `boundary_delta_ms`
  - `sheet_refs`: 행 `sheet` 열(`SHT-01#cell-05` 형식)과 `05_sheet/SHT-*.cells.json`을 대조해 컷↔시트셀 매핑을 기록한다(해석 불가는 advisory finding `sheet_ref_unresolved`; 시트는 P5 필수지만 cells 사이드카가 없는 경우 빈 셀 매핑)
  - `findings[]`: `{code, target, message}` — 기계 검사 결과(timeline 갭/오버랩, 패널 누락, `camera_motion_unresolved` 등). blocking 항목이 있으면 build 자체가 실패(종료 2).
  - `build_sha256`: `build.json`에서 `created_at`을 뺀 정규화 JSON의 해시(자기 필드는 제외).
- **프레임 양자화:** 컷 경계는 `frame_in = round(t_start * fps)`, `frame_out = round(t_end * fps)`로 **누적 절대 타임라인**에서 계산한다(컷 길이를 따로 반올림해 드리프트를 쌓지 않는다). 컷 프레임 수 = `frame_out - frame_in`(최소 1프레임; 0이면 blocking finding). `boundary_delta_ms = |frame_in/fps - t_start| * 1000`은 정상 보드에서 항상 1프레임 미만이며, 렌더 결과(ffprobe 프레임 수)와 이 값이 다른 경우만 finding으로 기록한다.
- **카메라 무브 해석:** `camera` 셀이 `CAM-nn@vN` 핀일 수 있으므로(인덱스 린트 필수 열), 모션 키워드 해석 우선순위는 ① 셀의 괄호 표시 수식어(`CAM-01@v1(slow pan right)`), ② `CAM` 문서 본문(원장/프로젝트에서 해석 가능할 때)에서 기존 `make_motion_filter` 어휘 스캔, ③ 정적(scale/crop만). 해석 결과를 `motion_source`에 남기고, 핀이 있는데 ③이면 advisory finding `camera_motion_unresolved`. 읽은 CAM 문서는 `inputs.cam_artifacts`에 핀한다. 해석 불가는 blocking이 아니다.
- **패널 해석과 다중 패널:** 패널 ID는 `P1`류 축약을 `{cut}-P1`로 확장한다(기존 `project_pre_to_pro` 확장 규칙 동일). 파일 탐색 순서: `05_panels/{id}.png` → `05_sheet/images/panels/{id}.png` → `05_sheets/{id}.png` → `SHT-*.cells.json`의 `cells[].image`. 첫 패널이 없으면 blocking finding. **다중 패널 컷의 MP4 렌더는 첫 패널(기존 동작 그대로)만 쓴다.** 검수 시트 셀에는 그 컷의 모든 패널 썸네일과 렌더 미드포인트 프레임을 함께 싣는다(시작/정점/끝 패널을 검수자가 한 셀에서 본다). 입력 핀은 그 컷의 모든 패널 파일이다.
- MP4 규격: fps는 `index-header.json`의 `fps`를 쓴다(`24`, `24000/1001` 같은 정수/유리수 문자열 모두 `Fraction`으로 파싱하고 ffmpeg `-r`에 같은 값을 넘긴다). 프레임 양자화도 그 `Fraction`으로 계산한다. `aspect`가 세로(`9:16`/`r9_16`)면 1080×1920, 그 외는 1920×1080 캔버스에 `force_original_aspect_ratio=increase,crop`(기존 동작). **오디오는 기존 `build_animatic.py`와 같이 무음 트랙(`anullsrc`)이다** — P5B 음성 파일·AMB/SFX의 컷별 파일 규약이 프리 단계에 없고, 리듬·흐름·감정 프레임 검수는 무성 시청(DES-14 §4)으로 충분하다. `audio_mode: "silent"`를 기록하고 검수 시트에 `무음(가편집본)`을 표시한다. 소리 있는 프리뷰가 필요하면 포스트 단계(`render_sequence.py`, `quality: unverified`)가 담당하며 이 게이트가 아니다.

### 5.3 CLI `video-preproduction-skills/scripts/animatic_review.py`

단일 진입점, 서브커맨드 4개, 모든 출력 `--json` 지원, 종료 코드 `verify`만 0/1/3(0=통과, 1=실패·stale, 3=미검증)이고 나머지는 0/2.

1. **`build --project <ROOT> [--fps N] [--no-audio] [--json]`**
   - 입력 검증: `04_board/index.csv`·`index-header.json` 존재, 각 행의 패널 PNG 존재, `t_start/t_end` 인접 무갭·무오버랩(`timeline_check.py` 규칙 재사용), 런타임 합 일치, 양자화 후 컷 프레임 ≥ 1.
   - 멱등: 현재 `build_key`와 최신 빌드의 `build_key`가 같으면 기존 버전을 재사용하고 종료 0. 아니면 `06_animatic/vNN/` 새 번호 생성(기존 번호 덮어쓰기 금지). 컷별 클립 렌더 후 concat. ffprobe로 실제 컷 경계(프레임 수)와 `frame_in/frame_out`을 대조해 `rendered_start_s`/`boundary_delta_ms` 기록.
   - blocking finding이 있으면 버전 디렉터리를 남기지 않고 실패.
   - `build_animatic.py`의 순수 함수(모션 필터·오디오 필터·조립)를 import해 재사용하거나 `animatic_review.py`로 이관하고 `build_animatic.py`는 얇은 래퍼로 유지. 빌드 자체의 카메라·패널 해석은 위 §5.2 규칙을 따른다.
2. **`pack --project <ROOT> [--version N] [--json]`**
   - 지정(기본 최신) 빌드에서 `frames/<cut>.png`(렌더 MP4의 각 컷 미드포인트 프레임, PTS 텍스트 각인) 추출. 같은 빌드에 대해 이미 pack 산출물이 있으면 재사용(덮어쓰기 금지).
   - `review-sheet.png`: 컷당 한 셀(그 컷의 모든 패널 썸네일 + 렌더 미드포인트 프레임 + 컷 ID + `t_start–t_end` + 실측 hold + 패널 ID + 카메라/전환 + `emotion_id`/`arc_shape` + 행 `beats` 비트 값 + 판정란). 컷 순서 그대로, `scene`/`episode`로 구분 표시. **머리말에 시놉 로그라인(SYN)과 PLT 비트 발췌, `무음(가편집본)` 표시**를 실어 검수자가 다른 문서를 뒤지지 않고 4축을 판정하게 한다.
   - `review-sheet.json`: 셀 기하, 시트셀·프레임 경로, **`review-sheet.png`·각 `frames/<cut>.png`·`animatic.mp4`의 sha256**, 컷별 `input_sha256 = sha256(index 행의 컷 관련 필드 정규화 + 그 행의 모든 패널 파일 sha256 + 빌드의 frame_in/frame_out)`.
   - `review.json` 템플릿(모든 판정 `pending`)을 stdout 또는 `--write-template <path>`로 제공(기존 review.json은 덮어쓰지 않음).
   - 기계 검사(advisory) 첨부: `timeline_check`, 있으면 프로파일별 `drama_rhythm_lint`/`ad_lint`, `measure_cut_rhythm` 결과 요약. **어떤 기계 검사도 컷 판정을 자동 `pass`로 채우지 않는다.**
3. **`record --project <ROOT> --review <filled.json> [--json]`**
   - 검증: 스키마, 최신 빌드와 `build_id` 일치, 모든 현재 컷에 대해 4축(`story_flow`, `rhythm`, `emotion_fit`, `legibility`) 각각 `pass|revise` + `note`(비어있지 않음, 플레이스홀더 금지), `revise` 컷은 `issue_target`(`STB|CNT|index|panel|camera|hold|timing`) 필수, 무성/비동작이면 `silent_narrative_watched: true` 필수.
   - **증거 해시 결속:** `evidence`는 `watched_video: true`와 `video_sha256`(빌드 MP4 해시와 일치), `opened_frames: [cut...]`(**모든 컷 ID가 정확히 1회**, 빈 정수 카운트 불허), `sheet_sha256`(pack의 `review-sheet.png` 해시와 일치). `verify`는 이 값들이 pack 산출물·빌드와 일치하는지 확인한다(리뷰어가 숫자만 적어 통과 불가).
   - **승계 규칙**: 직전 라운드 `review.json`이 있고 이전 빌드가 존재하면, 컷 `input_sha256`이 동일한 컷은 이전 판정을 승계(`carried_from_round` 기록)할 수 있다. 템플릿은 승계 컷을 미리 채우고 바뀐 컷만 `pending`으로 둔다. 승계를 쓰려면 `"carry_unchanged": true`를 명시.
   - 라운드: `--review`의 `round`(정수, 필수, 이전 라운드+1)와 `verdict`(`PASS`는 전 컷 pass일 때만, 아니면 `REVISE`). `reviewer_mode: inline|subagent`.
   - 원자적 기록: `06_animatic/reviews/review-r{N}.json`(라운드 아카이브, 불변) + `06_animatic/review.json`(최신 복사본) + `qa/QAR-A-r{N}.md`를 함께 쓴다. **QAR 머리줄은 파일 첫 60줄 안**에 `verdict: ...`, `round: N`, `reviewer_mode: ...`, `build_sha256: ...`, `review_sha256: ...`, 선택 `residual_risk:`를 둔다(`stage_gate.qar_report`가 머리 60줄만 읽고 첫 `verdict/판정` 줄을 쓰기 때문).
4. **`verify --project <ROOT> [--json]`**
   - 0: 최신 빌드 존재 · `build.json` 입력 해시가 현재 `index.csv`/헤더/패널/CAM 문서와 일치 · `pack` 산출물(`review-sheet.png`, `frames/*.png`) 존재 및 해시 일치 · `review.json`이 그 빌드/현재 입력에 핀되고 증거 해시가 pack·빌드와 일치 · 전 컷 4축 `pass` · `opened_frames` 전 컷 포함 · 무성이면 `silent_narrative_watched` · 최신 `QAR-A*.md`가 `pass`/`pass_with_residual`이고 `build_sha256` 일치.
   - 1: `revise` 컷 존재, stale(빌드/리뷰/증거 해시), QAR-A fail/missing, 미검수 컷.
   - 3: 증거 플래그 미충족(재생/프레임 열람 미기록) — 구조는 있으나 미검증.

### 5.4 게이트 판정 (`cp2/stage_gate.py`)

- `_stage_artifacts`에 `ANIM` 분기 추가:
  - found: 최신 `06_animatic/v*/build.json`, `06_animatic/review.json`.
  - missing: 빌드 없음, 검수 기록 없음.
  - problems: `animatic build stale: <path>`(입력 해시 불일치), `animatic review stale: <이유>`, `unreviewed cuts: <목록>`(pending/누락 축), `revise cuts: <목록>`, `unverified: ...`(증거 플래그 미충족).
  - exit = missing·problems 모두 없음.
- `QA-A`는 자동으로 기존 `GATE_STAGES` 경로(QAR 파서)를 탄다. waiver 규칙도 기존 그대로.
- **QA-A 교차 검증 필수(중요):** 기존 `qar_report`는 판정 단어만 파싱하므로, 오래된 `QAR-A` PASS가 현재 리뷰/빌드와 무관하게 통과할 수 있고, 또 일반 규칙(`round>=2` + `residual_risk`)이 `REVISE`를 `pass_with_residual`로 읽을 수 있다. 따라서 `stage_gate.evaluate`의 `QA-A` 분기(또는 전 단계용 guard)에서 `QAR-A` 머리의 `build_sha256`/`review_sha256`이 현재 최신 빌드·`review.json`와 일치하고 리뷰 판정이 PASS(전 컷 pass)일 때만 gate를 통과시킨다. 일치하지 않으면 `QAR-A stale` problem. `ANIM` 단계의 `_stage_artifacts` 판정은 `animatic_review.py`의 `evaluate(project)`를 import해 단일 함수로 쓴다.
- **`QAR-A` 문법:** `cp2/ids.py`의 `parse_ref`가 현재 `QAR-[1-5F]`만 받으므로 `[1-5AF]`로 확장한다(`suffix` 처리 포함). `QAR_STAGE["A"] = "QA-A"`, `stage_of_artifact("QAR-A")` → `"QA-A"`. Ledger 등록 가능(QAR-1..4와 동일하게 검증 스냅샷에서 등록은 선택이지만 문법상 허용). DES-03 아티팩트 ID 목록에 `QAR-A`를 추가한다.
- `verify`와 `stage_gate`의 판정 중복을 피하기 위해, stage_gate의 ANIM 판정 로직은 `animatic_review.py`의 `evaluate(project)` 함수를 import해 쓴다(CLI와 게이트가 같은 판정 함수 하나).
- `project_pre_to_pro.py`: 기존 `stage_gate.evaluate` → `pre_complete` 검사로 자동 차단(`pre_incomplete`, `current: "ANIM"|"QA-A"`). 별도 코드 추가 없이 블로커 `missing`/`problems`에 컷 목록이 실린다.
- `credit_estimate`/동결 순서: QA-A 통과 → P6 → QA4 순서라 크레딧 보고·동결 로직 변경 없음.

### 5.5 stage_bridge

- `STAGES`에 `"ANIM"`, `"QA-A"`를 `"P5B_VOICE"`와 `"P6"` 사이에 추가.
- **`next_stage` 갱신:** `QA3.next_stage`와 `P5B_VOICE.next_stage`는 현재 `"P6"` → `"ANIM"`로 바꾼다(둘 다 P5B는 조건부라 QA3도 실제 다음은 ANIM). `ANIM.next_stage = "QA-A"`, `QA-A.next_stage = "P6"`.
- `_stage_spec`:
  - `ANIM`: owner `production-director`. 필독: `production-qa/SKILL.md`, `film-editor/SKILL.md`, `film-editor/references/animatic-direction.md`, DES-64. `mandatory_commands`: `verify --json`만. `conditional_commands`: `build --json`, `pack --json`(멱등 — 입력이 바뀐 경우에만 새 빌드. `--advance`는 필수 명령만 자동 실행하며 300초 타임아웃이 걸리므로 긴 ffmpeg 렌더를 유발하는 build를 필수 명령에 넣지 않는다; 검수 루프에서 직접 실행). exit_gates: 최신 빌드가 현재 입력에 핀됨, 전 컷 4축 pass, 증거 해시 기록. forbidden_shortcuts: 정지 시트만으로 재생 PASS 주장, stale 리뷰 재사용, 기계 린트를 사람 축 대체.
  - `QA-A`: owner `production-director`. 필독: `production-qa/SKILL.md`, DES-64. 명령: `verify --json`. exit_gates: `QAR-A` PASS 기록.
- `inspect_project`: `qar_status`에 `"QAR-A"`, `artifacts`에 `animatic`(최신 빌드 여부)·`animatic_review` 추가. `detected_stage`는 gate의 `current`를 따르므로 자동.
- `--plan`: 현재 단계가 `ANIM`이고 미해결 `revise cuts`가 있으면 정지 사유로 컷 목록과 `issue_target`별 수정 지점을 낸다(P5B_VOICE 특수 처리와 같은 자리).
- `--advance`: 기존처럼 `mandatory_commands`를 실행하고 verify 실패 시 게이트 미통과.

### 5.6 문서 갱신

- 새 계약 `video-preproduction-skills/docs/design/64-animatic-review-gate-contract.md`(이 설계의 정본화).
- `SKILL.md`(프리 완결 체크리스트에 한 줄), `references/phase-contract.md`(프리→프로 진입 조건), `production-director/SKILL.md`, `production-qa/SKILL.md`, `film-editor/SKILL.md`("선택" → 프리 마감 검수 단계로 변경), `storyboard-artist/SKILL.md`(시트↔검수 시트 참조), DES-15 §5(무성 애니매틱 검수를 `QA-A`로 연결), DES-36 §7(단계 목록·스킵표),
- `docs/design/01-pipeline-and-gates.md`(Mermaid 흐름도에 `ANIM → QA-A` 삽입, 게이트 표에 `ANIM`·`QA-A` 행과 담당 `production-qa`), `docs/design/03-artifact-index.md`(P5/QA 단계 산출물에 `06_animatic/`·`ANM` 검수 기록 추가, `QAR-x` 목록에 `QAR-A`), `docs/design/36-preproduction-completeness-contract.md`(단계 목록·수용 기준 번호).
- `video-preproduction-skills/README.md` 도구 목록, `CHANGELOG.md`.
- `cp2/ids.py` QAR 문법 확장(`[1-5AF]`) 및 DES-03 아티팩트 ID 목록에 `QAR-A` 추가.
- 기존 `06_animatic/silent_animatic.mp4`(legacy `build_animatic.py` 산출)는 삭제하지 않고 병존한다. 게이트는 `v*/build.json`만 읽는다. `scripts/production_journal.py`는 `qa/QAR-*.md` 글롭에 `QAR-A-rN.md`가 포함되는지, `06_animatic/`이 저널 산출물로 잡히는지 확인한다.
- 우선 갱신이 필요한 테스트: `qa/pre_fixtures.py`, `qa/test_stage_gate.py`, `qa/test_stage_bridge.py`(P5B_VOICE/QA4 순서 가정), 전체 체인 픽스처.

## 6. 검수 4축의 정의 (컷별)

| 축 | 무엇을 보는가 | 참조 입력 |
|---|---|---|
| `story_flow` | 이 컷이 앞뒤 컷과 인과·정보 공개 순서로 읽히는가, 컷의 서사 기능이 시놉/비트와 맞는가 | SYN/PLT, 인덱스 `beat`/`dnt`/`conti` 핀, 시트 |
| `rhythm` | 실측 hold와 렌더 프레임 경계가 의도한 이완/압축/홀드 리듬과 맞는가 | `t_start/t_end`, `frames`, `boundary_delta_ms`, 카메라/전환 |
| `emotion_fit` | `emotion_id`/`arc_shape`·샷 스케일·표정/자세가 시놉의 감정 포인트와 맞는가 | SYN logline, DES-58 ID, 렌더 프레임 |
| `legibility` | 렌더된 실제 프레임에서 주체·정보·시선 유도가 읽히는가(크롭·무브·해상도로 인한 가림/뭉갬 포함) | `frames/<cut>.png`, 패널 원본 |

검수자는 `review-sheet.png`와 `frames/*.png`, MP4를 실제로 열어(재생) 판정한다. 판정은 `inline|subagent` 기록, `inline`은 "독립 검수 아님" 경고(DES-36 B3).

## 7. 수정 루프

```
REVISE 컷 → issue_target에 따라 업스트림 수정
  STB/index/hold → P4 보드 행·타임라인   CNT → P3   panel/camera → P5 패널·시트
  timing → P5B_VOICE가 필수인 프로젝트(_voice_required)면 P5B_VOICE AD 실측 보정,
           P5B_VOICE가 스킵되는 무성·스틸·R-ANIMATIC 프로젝트면 P4 보드 row
→ build(새 vNN) → pack → record(round N+1, 바뀐 컷만 판정) → verify 0 → QA-A QAR PASS → P6
```

stale 빌드/리뷰는 게이트가 거부하며, `stage_bridge --plan`이 수정 지점을 안내한다.

## 8. 수용 기준 (테스트로 고정)

1. `build`는 패널 누락·타임라인 갭/오버랩·런타임 불일치·프레임 0 컷에서 버전 디렉터리를 남기지 않고 실패한다.
2. `build`는 `06_animatic/vNN/` 새 번호를 만들고 기존 번호를 덮어쓰지 않는다. `build.json`의 입력 해시가 실제 파일 해시와 일치한다.
3. 컷 경계는 누적 `frame_in=round(t_start*fps)`/`frame_out=round(t_end*fps)`로 양자화되어 정상 보드에서 `boundary_delta_ms`가 항상 1프레임 미만이고, ffprobe 실측 프레임 수가 기록과 다르면 blocking finding이 된다.
3b. 같은 입력으로 `build`를 다시 실행하면 새 버전을 만들지 않고 기존 빌드를 재사용한다(기록된 리뷰를 stale로 만들지 않는다). 패널·타임라인·CAM 문서 중 하나가 바뀌면 새 버전이 생긴다.
4. `pack`은 컷당 1셀 검수 시트(`review-sheet.png`+`.json`)와 렌더 미드포인트 `frames/<cut>.png`를 만들고, 시트셀 매핑이 있으면 컷↔시트셀을 기록한다. 기계 검사는 컷 판정을 자동 pass로 채우지 않는다.
5. `record`는 미기입 축·플레이스홀더·모르는 컷·revise인데 `issue_target` 없음·`PASS`인데 revise 컷 존재·증거 해시 불일치·`opened_frames`에 컷 누락을 거부한다. 성공 시 `review.json`과 `qa/QAR-A-r{N}.md`를 함께 기록하고 `build_sha256`/`review_sha256`을 머리에 남긴다.
6. `verify`는 통과 0, revise/stale/fail 1, 증거 미기록 3을 낸다. `review-sheet.png`·`frames/*.png` 해시가 pack 기록과 다르면 1이다.
7. 입력 해시가 바뀐 컷만 `pending`이 되고, 바뀌지 않은 컷은 `carry_unchanged`로 직전 판정이 승계된다(승계 출처 라운드 기록).
8. `stage_gate.evaluate`에서 `ANIM`·`QA-A`가 `P5B_VOICE` 뒤 `P6` 앞에 있으며, 빌드/리뷰 없음·stale·revise 컷·증거 미충족·QAR-A REVISE가 각각 현재 단계 미충족으로 나온다.
9. `pre_complete`는 ANIM/QA-A 통과 전에는 거짓이고 `project_pre_to_pro`가 `pre_incomplete`(current=ANIM 또는 QA-A)로 차단한다.
10. `R-ANIMATIC`은 `P5B_VOICE`·`P6`·`QA4`를 건너뛰며 `ANIM`·`QA-A`는 필수다. `TEXT_ONLY_LAST="QA2"` 종료점과 `PRE_STAGES` 전체 스킵 경로는 영향이 없다.
11. waiver: `ANIM`은 감독 RUL로, `QA-A`는 `approved_by: user` RUL로만 면제되고, blocked QAR는 면제되지 않는다.
12. `stage_bridge`가 `ANIM`/`QA-A` spec과 명령을 내고, detected/current가 반영되며, revise 컷이 있으면 plan 정지 사유에 컷 목록과 수정 지점을 낸다.
13. `cp2/ids.py`의 `parse_ref("QAR-A")`가 성공하고 `stage_of_artifact("QAR-A")=="QA-A"`다.
14. `ANIM`의 `mandatory_commands`에는 `verify`만 있고 `build`/`pack`은 `conditional_commands`다.
15. `build.json`은 `audio_mode: "silent"`를 기록하고, `inputs.story_docs`에 해석된 SYN/PLT/SCR/DNT/CTY 파일 해시가 들어가며, 서사 문서 내용이 바뀌면 `verify`가 1을 낸다.
16. `QA-A` 게이트는 `QAR-A`의 `build_sha256`/`review_sha256`이 현재 빌드·`review.json`과 일치하지 않으면 통과하지 않는다(`round>=2`+`residual_risk`의 REVISE도 통과로 읽지 않는다).
17. `review-r{N}.json` 아카이브가 보존되고, CAM 문서 변경 시 해당 컷만 `pending`이 된다.
18. 기존 픽스처·테스트 갱신 후 `python3 qa/run_gates.py --quick`이 통과한다.

## 9. 설계 QA(빌더 체크) 반영 결정 — 2026-12-16

독립 빌더 체크에서 나온 질문을 다음처럼 확정했다(모두 설계자 결정, 사용자 답이 필요한 항목 없음):

| 질문 | 결정 |
|---|---|
| 빌드가 `--advance` 재실행으로 리뷰를 stale로 만드는가 | 빌드 멱등(`build_key` 일치 시 재사용). `build`/`pack`은 `conditional_commands`로, `verify`만 필수 명령 |
| 컷별 반올림 드리프트 | 누적 절대 프레임 양자화(`round(t*fps)`), 0프레임 컷은 blocking. ffprobe 실측과의 불일치만 finding |
| CAM 핀만 있는 `camera` 셀의 모션 | 수식어 → CAM 문서 어휘 스캔 → 정적. `motion_source` 기록, 미해석은 advisory. CAM 문서 해시 핀 |
| 패널 경로·다중 패널 | 탐색 순서 명시(`05_panels`→cells.json 등), 축약 확장. MP4는 첫 패널, 검수 셀은 모든 패널+렌더 프레임, 핀은 모든 패널 |
| P5B 스킵 시 timing 수정 대상 | `_voice_required` 여부로 P5B_VOICE 또는 P4 매핑 |
| 증거 증명 | `video_sha256`·`sheet_sha256`·`frames` 해시, `opened_frames`를 컷 ID 배열로 강제. `verify`가 대조 |
| `QAR-A` ID 문법 | `cp2/ids.py`를 `[1-5AF]`로 확장, DES-03에 `QAR-A` 추가, ledger 등록 가능 |
| (설계자 재점검에서 추가) 가편집본 오디오 | `build_animatic.py`의 `make_audio_filter`는 실제로 `anullsrc` 무음이다. 프리에 컷별 음성/AMB·SFX 파일 규약이 없으므로 **무음 가편집본으로 확정**(`audio_mode: "silent"`, 시트에 `무음` 표시). 소리 프리뷰는 포스트 `render_sequence.py` 소관 |
| (재점검) 서사 문서 staleness | `index-header.json`의 SYN/PLT/SCR/DNT/CTY 핀을 해석해 `inputs.story_docs`에 해시로 핀. 시트 머리말에 SYN 로그라인·PLT 비트 발췌를 실어 검수자가 시놉을 화면에서 바로 본다 |
| (재점검) `beats`/`sheet`/`scene` 열 | 인덱스에 실제 존재하는 열을 직접 사용: `beat_ref=row.beats`, `sheet_refs=row.sheet`+`SHT-*.cells.json`, `scene`/`episode` 그룹 표시 |
| (재점검) 문서·테스트 누락 | `01-pipeline-and-gates.md`, `03-artifact-index.md`, DES-36 단계표, `production_journal` QAR 글롭, `qa/test_stage_bridge.py` 추가 갱신 |
| (2차 재점검) `next_stage` 갱신 누락 | `QA3`·`P5B_VOICE`의 `next_stage`가 아직 `"P6"`다. `"ANIM"`으로 바꾸고 `ANIM→QA-A`, `QA-A→P6` |
| (2차 재점검) QA-A 교차 검증 | `qar_report` 단독으로는 오래된 QAR-A PASS나 `REVISE`+`round>=2`+`residual_risk`가 통과될 수 있다. `build_sha256`/`review_sha256` 일치 + 리뷰 전 컷 PASS를 gate에서 교차 확인 |
| (2차 재점검) 리뷰 라운드 아카이브 | `review.json` 덮어쓰기로 이전 라운드가 사라지지 않게 `reviews/review-r{N}.json` 불변 아카이브 + 최신 복사본 |
| (2차 재점검) 컷 input 해시에 모션 서명 포함 | CAM 문서 변경이 컷 input 해시에는 안 들어가 전역 `build_key`만 바뀌는 구멍을 막는다 |
| (2차 재점검) fps 유리수 | `fps`가 `"24"`/`"24000/1001"` 문자열일 수 있으므로 `Fraction` 파싱 후 양자화·ffmpeg `-r`에 동일하게 사용 |

## 10. 구현자에게 남기는 것

- 정확한 JSON 필드명 소소한 조정(위 스키마의 의미를 유지하는 선에서).
- `review-sheet.png` 셀 레이아웃(가독 폭·폰트 경로는 preflight의 한글 폰트 해석 재사용).
- ffmpeg 버전 차이 대응(프레임 추출 명령).
- `frames/<cut>.png` PTS 텍스트 렌더 방식(Pillow 오버레이 권장, drawtext 폰트 의존 회피).
- 테스트 픽스처(`qa/pre_fixtures.py` 등)에서 ANIM/QA-A 기본 산출물을 어떻게 합성할지.
