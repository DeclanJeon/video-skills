# DES-64 — 애니매틱(가편집본) 검수 게이트 계약 (ANIM / QA-A)

- **문서 ID:** `DES-64` · **버전:** `active-r1` · **작성일:** 2026-12-16
- 상태: `active`
- **상위/연계 계약:** [DES-36](36-preproduction-completeness-contract.md)(프리 완결·단계 게이트), [DES-15](15-silent-animatic-contract.md)(무성 애니매틱), [DES-14](14-nonverbal-visual-storytelling-contract.md) §4(무음 검수), [DES-58](58-direction-matching-layer.md)(감정·연출 ID), [DES-03](03-artifact-index.md)(아티팩트·인덱스)
- **설계 문서:** `docs/superpowers/specs/2026-12-16-animatic-review-gate-design.md`
- **적용 부서:** `production-director`(단계 소유), `production-qa`(검수), `film-editor`(애니매틱 조립·시간 배치), `storyboard-artist`(보드·시트)

## 1. 목적

프리프로덕션 마지막에 보드(`04_board/index.csv`)와 패널로 **가편집본을 실제로 조립**하고, 렌더된 프레임을 컷 단위로 하나씩 검수해(이야기 흐름·리듬·시놉/감정 포인트 적합성·가독성) 전 컷 PASS가 확정된 뒤에만 프로덕션으로 넘어간다. 검수는 `P5B_VOICE`(음성 실측으로 컷 길이 확정) 뒤, `P6`(프롬프트)·`QA4`(동결) 앞에서 끝나 수정이 동결 산출물을 무효화하지 않는다.

> **최종 납품 분리 원칙:** `06_animatic/`은 어디까지나 프리프로덕션 가편집·감사 산출물이다. `studio_full`(`R-LIVE`·`R-MV`·`R-ANIM-2D`·`R-ANIM-3D`) 프로덕션 완료·인계(`build_handoff`) 시 `06_animatic/` 자산의 최종 타임라인 혼입과 `still_motion` 컷 유입을 차단한다. 이미지 기반 스토리텔링/썰 최종 영상은 `R-STILLS`·`R-WEBTOON-SHORTS`·`R-NARRATION` 장르를 사용한다.

## 2. 단계 위치

`P5 → QA3 → P5B_VOICE → ANIM → QA-A → P6 → QA4`

- `PRE_STAGES`에 `ANIM`, `QA-A`를 `P5B_VOICE`와 `P6` 사이에 둔다. `GATE_STAGES["QA-A"] = "QAR-A"`, `QAR_STAGE["A"] = "QA-A"`, `cp2/ids.py` QAR 문법 `[1-5AF]`, DES-03 ID 목록에 `QAR-A` 추가.
- `stage_bridge._stage_spec`: `QA3.next_stage = "ANIM"`, `P5B_VOICE.next_stage = "ANIM"`, `ANIM.next_stage = "QA-A"`, `QA-A.next_stage = "P6"`.
- `TEXT_ONLY_LAST = "QA2"` 유지. `R-ANIMATIC`은 `P5B_VOICE`·`P6`·`QA4`를 건너뛰되 `ANIM`·`QA-A`는 필수. `R-STILLS`·`R-WEBTOON-SHORTS`도 `ANIM`·`QA-A` 필수. `PRE_STAGES` 전체 스킵 경로(`R-CAPTION-ONLY` 등)는 해당 없음.
- 면제: `ANIM`은 감독 `RUL` 가능, `QA-A`는 게이트이므로 `approved_by: user` RUL만.

## 3. 산출물 레이아웃

```
06_animatic/
  v01/
    animatic.mp4
    build.json
    review-sheet.png
    review-sheet.json
    frames/<cut>.png
  vNN/ ...
  reviews/review-r{N}.json        # 라운드 아카이브(불변)
  review.json                     # 최신 라운드 복사본
qa/QAR-A-r{N}.md
```

- 최신 빌드 = `06_animatic/v*/build.json` 중 번호 최대. `review.json.build_id`가 그 경로 + `build.json` sha256을 핀한다.
- 버전 디렉터리는 덮어쓰지 않는다. 빌드는 입력·파라미터의 `build_key`가 최신 빌드와 같으면 그 빌드를 재사용한다(멱등).

### `build.json` (`animatic-build-v1`)

- `version`, `created_at`(핀 해시 제외), `fps`, `width`, `height`, `aspect`, `duration_s`, `audio_mode: "silent"`, `build_key`, `video_sha256`, `build_sha256`(자기 필드·`created_at` 제외 정규화 JSON 해시)
- `inputs`: `index_csv_sha256`, `index_header_sha256`, `panels{panel:sha256}`(그 컷 행의 모든 패널), `cam_artifacts{ref:sha256}`, `story_docs{SYN|PLT|SCR|DNT|...:sha256}`(헤더 문서 핀을 원장/프로젝트에서 해석), `sheets{sidecar:sha256}`
- `cuts[]`: `cut`, `t_start_s`, `t_end_s`, `frames`, `frame_in`, `frame_out`, `panel_ids[]`, `multi_panel`, `scene`, `episode`, `camera`, `motion_source`(`modifier|artifact|static`), `transition_out`, `emotion_id`, `arc_shape`, `beat_ref`(행 `beats`), `rendered_start_s`, `rendered_end_s`, `boundary_delta_ms`, `input_sha256`(index 행 필드 + 그 컷 패널 해시 + 프레임 범위 + 모션 서명)
- `sheet_refs[]`(행 `sheet` ↔ `SHT-*.cells.json`), `findings[]`(`code`, `target`, `message`, `severity`). blocking finding이 있으면 빌드 실패(종료 2), 버전 디렉터리 없음.

### 규격

- fps: `index-header.json`의 `fps`(`24`, `24000/1001` 등)을 `Fraction`으로 파싱, 양자화와 ffmpeg `-r`에 동일 사용. 없으면 24.
- 프레임 경계: 누적 절대 `frame_in = round(t_start*fps)`, `frame_out = round(t_end*fps)`. 컷 프레임 수 = `frame_out - frame_in`(0이면 blocking).
- 해상도: `aspect` 세로(`9:16`/`r9_16`) → 1080×1920, 그 외 1920×1080(`force_original_aspect_ratio=increase,crop`).
- 오디오: 무음 트랙(`anullsrc`). `audio_mode: "silent"`를 기록하고 검수 시트에 `무음(가편집본)`을 표시. 프리 단계는 음성을 섞지 않는다.
- 카메라 모션: ① 셀의 괄호 표시 수식어(`CAM-01@v1(slow pan right)`) → ② 해석 가능한 `CAM` 문서 본문에서 기존 `make_motion_filter` 어휘 스캔 → ③ 정적. `motion_source` 기록, CAM 핀이 있는데 ③이면 advisory `camera_motion_unresolved`. 해석 불가는 blocking 아님.
- 패널: `P1`류 축약은 `{cut}-P1`로 확장. 탐색 순서 `05_panels/{id}.png` → `05_sheet/images/panels/{id}.png` → `05_sheets/{id}.png` → `SHT-*.cells.json` `cells[].image`. 첫 패널이 없으면 blocking. MP4는 첫 패널로 렌더(다중 패널 컷), 검수 시트 셀에는 모든 패널 썸네일 + 렌더 미드포인트 프레임. 입력 핀은 그 컷의 모든 패널.

## 4. CLI — `video-preproduction-skills/scripts/animatic_review.py`

공통: `--project <ROOT>`, `--json`.

1. `build [--fps N] [--no-audio] [--json]` — 검증·멱등 재사용 또는 새 `vNN` 렌더·해시 핀. blocking finding → 실패, 잔여물 없음.
2. `pack [--version N] [--write-template PATH] [--json]` — 같은 빌드에 대해 멱등. `frames/<cut>.png`(렌더 미드포인트, PTS 각인), `review-sheet.png`(컷당 1셀: 모든 패널+렌더 프레임+컷ID/시간/hold/카메라/emotion/arc/beats + 판정란, 머리말에 SYN 로그라인·PLT 비트 발췌·`무음(가편집본)`), `review-sheet.json`(이미지·프레임 sha256, 셀 기하, 컷 `input_sha256`). 검수 템플릿(`review.json` 스키마, 이전 라운드가 있으면 `input_sha256` 동일 컷만 승계). 기계 검사(timeline, 있으면 `drama_rhythm_lint`/`ad_lint`, `measure_cut_rhythm`)는 advisory로만 첨부하며 컷 판정을 자동 `pass`로 채우지 않는다.
3. `record --review <filled.json> [--json]` — 스키마·최신 빌드 핀·모든 컷 4축(`story_flow`,`rhythm`,`emotion_fit`,`legibility`) `pass|revise` + 비어있지 않은 `note`(플레이스홀더 금지)·`revise`는 `issue_target`(`STB|CNT|index|panel|camera|hold|timing`) 필수·`carry_unchanged` 시 이전 라운드와 `input_sha256` 동일 컷만 승계·증거 해시(`video_sha256`, `sheet_sha256`, `opened_frames` = 모든 컷 ID 정확히 1회)·무성/`R-ANIMATIC`이면 `silent_narrative_watched: true` 검증. `06_animatic/reviews/review-r{N}.json` + `06_animatic/review.json` + `qa/QAR-A-r{N}.md`를 원자적으로 기록. QAR 머리줄은 첫 60줄 안에: `verdict: PASS|REVISE`, `round: N`, `reviewer_mode: inline|subagent`, `build_sha256:`, `review_sha256:`, 선택 `residual_risk:`.
4. `verify [--json]` — 종료 0/1/3. 0 = 최신 빌드 존재·현재 입력 해시 일치·pack 산출물 해시 일치·`review.json` 핀·전 컷 4축 pass·증거 해시 일치·무성이면 무음 검수·최신 `QAR-A` pass이고 `build_sha256`/`review_sha256` 일치. 1 = revise/stale/fail/missing. 3 = 증거 미기록.

판정 로직은 `video-preproduction-skills/scripts/cp2/animatic_gate.py`의 `evaluate(project)` 하나를 CLI와 `stage_gate`가 함께 import한다.

## 5. 게이트 판정

- `stage_gate._stage_artifacts("ANIM")`: `animatic_gate.evaluate` 결과의 found/missing/problems. 문제 코드 예: `animatic build stale`, `animatic review stale`, `unreviewed cuts`, `revise cuts`, `unverified`.
- `QA-A`: 기존 QAR 파싱(`QAR-A`) + **교차 검증**: `QAR-A` 머리의 `build_sha256`/`review_sha256`이 현재 최신 빌드·`review.json`과 일치하고 리뷰 판정이 PASS(전 컷 pass)일 때만 통과. 불일치·REVISE는 `QAR-A stale`/fail problem. `round>=2` + `residual_risk` 일반 규칙으로 REVISE가 `pass_with_residual`로 읽히지 않게 한다.
- `pre_complete`·`project_pre_to_pro`의 `pre_incomplete`는 기존 경로로 자동 차단(current=`ANIM`|`QA-A`).
- waiver: 기존 규칙 그대로(`QA-A`는 `approved_by: user`만, blocked QAR 불가).

## 6. 수정 루프

```
REVISE 컷 → issue_target에 따라 업스트림 수정
  STB/index/hold → P4 보드 행·타임라인   CNT → P3   panel/camera → P5 패널·시트
  timing → P5B_VOICE가 필수인 프로젝트(_voice_required)면 P5B_VOICE AD 실측 보정,
           스킵되는 무성·스틸·R-ANIMATIC이면 P4 보드 row
→ build(새 vNN) → pack → record(round N+1, 바뀐 컷만 판정) → verify 0 → QAR-A PASS → P6
```

`stage_bridge --plan`은 현재 단계가 `ANIM`이고 미해결 `revise` 컷이 있으면 컷 목록과 `issue_target`별 수정 지점을 정지 사유로 낸다. `stage_bridge`의 `ANIM` `mandatory_commands`는 `verify --json`만 두고 `build`/`pack`은 `conditional_commands`(멱등·300초 타임아웃).

## 7. 수용 기준

1. `build`는 패널 누락·타임라인 갭/오버랩·런타임 불일치·프레임 0 컷에서 버전 디렉터리 없이 실패.
2. `build`는 새 `vNN`을 만들고 덮어쓰지 않으며 입력 해시가 실제 파일과 일치. 같은 입력이면 기존 빌드 재사용(새 버전 없음).
3. 렌더 컷 경계는 누적 `round(t*fps)` 양자화이고 실측(ffprobe) 프레임 수 불일치는 blocking.
4. `pack`은 컷당 1셀 시트·렌더 프레임·해시를 만들고 기계 검사로 컷 판정을 자동 pass로 채우지 않는다.
5. `record`는 미기입·플레이스홀더·모르는 컷·revise인데 `issue_target` 없음·`PASS`인데 revise 컷·증거 해시 불일치·`opened_frames` 누락을 거부.
6. `verify`는 0/1/3을 내고 pack 산출물 해시 변경 시 1.
7. `carry_unchanged`: 입력 해시가 같은 컷만 이전 라운드 판정 승계(`carried_from_round`). CAM 문서 변경은 해당 컷만 `pending`.
8. `stage_gate`: `ANIM`·`QA-A`가 `P5B_VOICE` 뒤 `P6` 앞, 빌드/리뷰 없음·stale·revise·증거 미충족·QAR-A REVISE가 미충족으로 나온다.
9. `pre_complete` 거짓 + `project_pre_to_pro` `pre_incomplete`(current=ANIM/QA-A).
10. `R-ANIMATIC`은 `P5B_VOICE`·`P6`·`QA4` 스킵 + `ANIM`/`QA-A` 필수. text 종료점·전체 스킵 경로 무영향.
11. waiver: `ANIM` 감독 가능, `QA-A`는 user만, blocked 불가.
12. `stage_bridge`가 `ANIM`/`QA-A` spec·명령·next_stage를 내고, revise 컷이 있으면 plan 정지 사유에 컷 목록·수정 지점.
13. `QA-A`는 `QAR-A` `build_sha256`/`review_sha256` 불일치 시 통과하지 않는다.
14. `parse_ref("QAR-A")` 성공, `stage_of_artifact("QAR-A") == "QA-A"`.
15. `qa/run_gates.py --quick` 통과.

## 승인 기록

| 날짜 | 상태 전이 | 승인자 | 증거 | 비고 |
|---|---|---|---|---|
| 2026-12-16 | `(신규)` → `draft` | 사용자 | 설계 문서 `docs/superpowers/specs/2026-12-16-animatic-review-gate-design.md` | 설계 승인 후 구현 |
| 2026-12-16 | `draft` → `review` | 사용자 | 독립 빌더 체크 반영 및 구현 완료 | `1910a6e` |
| 2026-12-16 | `review` → `approved` | user | 설계 문서 승인 + 구현 테스트·게이트 검증 | 사용자 승인 |
| 2026-12-16 | `approved` → `active` | user | `1910a6e` feat(pre): add ANIM/QA-A animatic review gate | 구현 완료 |
