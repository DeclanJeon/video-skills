# 애니매틱 검수 게이트 (ANIM / QA-A) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans (native). Steps use checkbox (`- [x]`).

**Goal:** 프리프로덕션 마지막에 가편집본을 조립·컷별 프레임 검수하고, 전 컷 PASS 확정 전에는 프로덕션 진입을 막는 `ANIM`/`QA-A` 단계를 DES-36 게이트 기계에 추가한다.

**Architecture:** 순수 판정기 `cp2/animatic_gate.py` 하나를 CLI `animatic_review.py`와 `stage_gate.py`가 공유한다. 산출물은 `06_animatic/vNN/`(불변 버전 디렉터리)와 `review.json`+`qa/QAR-A-rN.md`이며 모두 입력·렌더 해시에 핀된다. 기존 QAR 파서를 재사용하되 `QAR-A`는 `build_sha256`/`review_sha256` 교차 검증을 추가한다.

**Tech Stack:** Python 3.12 stdlib, `ffmpeg`/`ffprobe`, `Pillow`, pytest.

**Spec:** `docs/superpowers/specs/2026-12-16-animatic-review-gate-design.md` · 계약 `video-preproduction-skills/docs/design/64-animatic-review-gate-contract.md`

## Global Constraints

- 단계 순서 단일 정본은 `video-preproduction-skills/scripts/cp2/stage_gate.py`. 다른 모듈은 단계 표·QAR 파서를 재정의하지 않는다.
- `PRE_STAGES = (P0,P1,QA1,P2,DNT,P3,P4,QA2,P5,QA3,P5B_VOICE,ANIM,QA-A,P6,QA4)`, `GATE_STAGES["QA-A"]="QAR-A"`, `QAR_STAGE["A"]="QA-A"`, `TEXT_ONLY_LAST="QA2"`.
- 오디오는 항상 무음(`audio_mode: "silent"`). 유료 API 호출 없음. 기존 버전 디렉터리 덮어쓰기 금지.
- 기존 `build_animatic.py` CLI는 계속 동작.
- `qa/gates.toml`의 `--quick` 게이트가 통과해야 한다.

## Review Focus

1. 같은 입력으로 `build`를 반복 실행(예: `stage_bridge --advance`)해도 기록된 리뷰가 stale이 되지 않는다(`build_key` 멱등).
2. 컷 경계 양자화 드리프트: `round(t_start*fps)` 누적 계산, `24000/1001` 같은 유리수 fps.
3. 오래된 `QAR-A` PASS나 상위 빌드의 PASS가 현재 리뷰와 무관하게 `QA-A`를 통과하지 못한다.
4. `REVISE`+`round>=2`+`residual_risk`가 `pass_with_residual`로 오독되지 않는다.
5. 기존 프로젝트(ANIM 이전 산출물만 있음)가 요청 없이 통과하지 않고 waiver 경로를 안내받는다.

---

### Task 1: `QAR-A` ID 문법

**Files:** Modify `video-preproduction-skills/scripts/cp2/ids.py`; Test `video-preproduction-skills/tests/test_ids.py`

**Interfaces:**
- Produces: `parse_ref("QAR-A") == Ref(prefix="QAR", number=None, suffix="-A", ...)`; `stage_gate.stage_of_artifact("QAR-A") == "QA-A"`(Task 4).

- [x] Test in `tests/test_ids.py`: `parse_ref("QAR-A").suffix == "-A"`, `parse_ref("QAR-A@v1").version == 1`; `parse_ref("QAR-F").suffix == "-F"` 그대로; `parse_ref("QAR-5").number == "5"`.
- [x] `ids.py`: `re.fullmatch(r'[1-5AF]', tail)`, `suffix = f'-{tail}' if tail in ('F','A') else None`, `number = tail if tail not in ('F','A') else None`.
- [x] Run `pytest video-preproduction-skills/tests/test_ids.py -q` → PASS. Commit.

### Task 2: 순수 판정기 `cp2/animatic_gate.py`

**Files:** Create `video-preproduction-skills/scripts/cp2/animatic_gate.py`; Test `video-preproduction-skills/tests/test_animatic_gate.py`

**Interfaces (produced, used by CLI/Task 4/fixtures):**
- `sha256_file(path: Path) -> str`
- `canonical(obj) -> bytes` (`json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))`)
- `latest_build(project: Path) -> tuple[int, Path, dict] | None` (`06_animatic/vNN/build.json`, 번호 최대)
- `cut_input_sha(cut: dict) -> str` — 컷 레코드의 `input_fields` 해시(키: `row`, `panels`, `frame_in`, `frame_out`, `motion`)
- `evaluate(project: Path, *, route: str | None = None) -> dict` — returns `{status, exit_code, found, missing, problems, revise_cuts, pending_cuts, latest_version, build_sha256, review_sha256, build_path, review_path}`
  - checks 순서: latest build 존재 → 입력 해시(현재 파일 vs `build.inputs`) 일치 → mp4 존재/해시 → pack 산출물(`review-sheet.png`+`frames/<cut>.png`) 해시 vs `review-sheet.json` → `review.json` 존재 & `build_id` 일치 & cuts 전부 4축 pass & `input_sha256` 일치 → evidence(`watched_video is True`, `video_sha256`,`sheet_sha256`, `opened_frames` == 전 컷 set) → 무성 route/`production_tier=="silent_animatic"`면 `silent_narrative_watched is True`.
  - status: pass / revise(REVISE 컷) / stale(입력·해시·핀 불일치, pending 포함) / unverified(증거 미기록) / missing(빌드·리뷰 없음). exit_code: pass 0, unverified 3, 그 외 1.
  - `qar_matches(project: Path) -> tuple[bool, str]` — 최신 빌드 `build_sha256`·`review.json` sha가 `qa/QAR-A*.md` 머리 `build_sha256`/`review_sha256`과 일치하고 리뷰 판정이 PASS인지(최신 QAR 파일은 `stage_gate._qar_report`와 같은 규칙: `qa/QAR-A*.md` + ledger 등록 경로 후보 → 자연 번호 최대).
- [x] Tests: missing build → `status=="missing"`, exit 1; fixture 빌드/리뷰를 손으로 만든 헬퍼로 pass → exit 0; mp4/panel/index 해시 1바이트 변경 → stale; frame png 변경 → stale; `watched_video false` → unverified exit 3; QAR-A 다른 `build_sha256` → `qar_matches` False.
- [x] 구현 후 `pytest video-preproduction-skills/tests/test_animatic_gate.py -q` PASS. Commit.

### Task 3: CLI `scripts/animatic_review.py`

**Files:** Create `video-preproduction-skills/scripts/animatic_review.py`; Test `video-preproduction-skills/tests/test_animatic_review.py`

**Interfaces:**
- subcommands `build|pack|record|verify`, 공통 `--project <ROOT> --json`; 각 subcommand `--help`에 `--project`, `--json` 포함.
- `build --project P [--fps N] [--no-audio] [--json]` → `06_animatic/vNN/{animatic.mp4,build.json}`; blocking finding → exit 2, `06_animatic`에 흔적 없음(임시 디렉터리 삭제).
- `pack --project P [--version N] [--write-template PATH] [--json]` → `review-sheet.png`, `review-sheet.json`, `frames/<cut>.png`.
- `record --project P --review FILE [--json]` → `reviews/review-rN.json`, `review.json`, `qa/QAR-A-rN.md`; 검증 실패 exit 2.
- `verify --project P [--json]` → `animatic_gate.evaluate(project, route=_route)` 결과 출력; exit 0/1/3.
- 함수 `cli_build(project, fps=None, no_audio=True) -> dict` 등 테스트에서 직접 호출 가능한 순수 진입 함수.

**핵심 구현 결정:**
- fps: `Fraction(str(header.get("fps") or 24))`; `frame_in = round(Fraction(str(t_start)) * fps)`.
- timeline 검증: `timeline_check.check_timeline(rows, str(runtime))`의 error finding은 blocking, warning은 advisory.
- 패널 탐색: `05_panels`, `05_sheet/images/panels`, `05_sheets`, `SHT-*.cells.json` 순; `P1` 축약 → `{cut}-P1`.
- 모션 키워드: `build_animatic.make_motion_filter`가 인식하는 어휘(`crash zoom`,`shake`,`snap`,`blackout`,`tilt-up`,`low angle`,`pan right`,`pan left`,`pull-back`,`zoom`,`push`,`tight close-up`)을 괄호 수식어→`CAM` 문서(ledger `CAM-*` 경로)→static 순으로 해석. ffmpeg 필터는 `build_animatic.make_motion_filter`를 import해 재사용하되 `frames`와 `fps`를 명시적으로 전달(기존 시그니처가 24 고정이면 `fps` 인자 추가 하위호환).
- 렌더: 컷별 `-frames:v frames`로 정확히 `frames`장 보장; 각 클립 ffprobe 프레임 수 검증; blocking이면 실패.
- `build_key = sha256(canonical({inputs, fps, width, height, aspect, audio_mode}))`; 최신 빌드와 같으면 재사용 출력(`reused: true`) exit 0.
- `story_docs`: header의 `SYN`,`PLT`,`SCR`,`DNT` 핀을 `ledger.json`에서 해석(버전 일치) 후 파일 해시; 해석 불가면 advisory finding. `sheets`: 읽은 `SHT-*.cells.json` 해시.
- 검수 시트: Pillow, 한글 폰트는 `scripts/render_makingof.py`의 후보 목록과 같은 방식으로 존재하는 첫 폴백. 셀: 컷ID·시간·hold·hold_ms?·패널ID들·카메라/전환·emotion_id/arc_shape·beats·렌더 프레임 + 모든 패널 썸네일 + 판정란. 머리말에 SYN 로그라인(첫 2문장 또는 200자), PLT 비트 발췌, `무음(가편집본)`.
- `review.json` 스키마(`animatic-review-v1`): `{schema, build_id, round, reviewer_mode, verdict, carry_unchanged, silent_narrative_watched, evidence:{watched_video, video_sha256, sheet_sha256, opened_frames:[cut...]}, cuts:[{cut, input_sha256, verdict, issue_target, carried_from_round, checks:{story_flow:{verdict,note},rhythm:{...},emotion_fit:{...},legibility:{...}}}]}`.
- `QAR-A-r{N}.md` 머리(첫 60줄): `verdict:`, `round:`, `reviewer_mode:`, `build_sha256:`, `review_sha256:`, `residual_risk: none`.

- [x] 실패 테스트: 2컷 1초 픽스처(실제 PNG 2장, Pillow로 생성, ffmpeg 사용)에서 `build` → `pack` → 템플릿 채워 `record` → `verify` exit 0.
- [x] 실패 테스트: 패널 누락·타임라인 갭·프레임 0 컷 → build 실패 + `v01` 없음; 같은 입력 재빌드 → `v01`만 존재; 입력 변경 → `v02`.
- [x] 실패 테스트: `record` 거부 6종(미기입 축, revise에 issue_target 없음, PASS인데 revise 컷, 증거 해시 불일치, opened_frames 누락, placeholder note).
- [x] 실패 테스트: 입력 변경 후 `pack` 템플릿이 바뀐 컷만 pending으로 두고 나머지는 `carried_from_round` 승계; `record`가 승계 검증.
- [x] 실패 테스트: `verify` 1(stale/revise)/3(증거 미기록) 및 QAR-A 머리줄이 첫 60줄 안에 있음.
- [x] 구현 후 테스트 PASS. Commit.

### Task 4: `stage_gate.py` 연결

**Files:** Modify `video-preproduction-skills/scripts/cp2/stage_gate.py`; Test `qa/test_stage_gate.py`

**Interfaces:**
- `_stage_artifacts("ANIM")`이 `animatic_gate.evaluate(project, route=_route(project))`의 found/missing/problems를 반환(problem 문자열: `animatic build stale: ...`, `animatic review stale: ...`, `unreviewed cuts: ...`, `revise cuts: ...`, `unverified: ...`).
- `evaluate()`의 gate stage 루프에서 `stage == "QA-A"`이고 `info["status"] in ACCEPT`이면 `animatic_gate.qar_matches(project)` 확인, 실패 시 `problems.append("QAR-A stale: ...")`, `exit=False`.

- [x] 테스트: `PRE_STAGES` 순서, 빌드/리뷰 없는 프로젝트(current=="ANIM"), stale/revise/QA-A fail/QA-A stale, `pre_complete False`, waiver(ANIM 감독 가능 / QA-A user만), R-ANIMATIC 필수, text 종료점 무영향.
- [x] 구현 후 `pytest qa/test_stage_gate.py -q` PASS. Commit.

### Task 5: `stage_bridge.py` 연결

**Files:** Modify `scripts/stage_bridge.py`; Test `qa/test_stage_bridge.py`

- [x] `STAGES`에 `ANIM`,`QA-A`; `QA3.next_stage`·`P5B_VOICE.next_stage`를 `"ANIM"`으로; `ANIM`: mandatory `verify --json`, conditional `build`/`pack`, reads 4개, exit/forbidden; `QA-A`: mandatory `verify --json`, reads 2개, `next_stage "P6"`.
- [x] `inspect_project`: `qar_status["QAR-A"]`, `artifacts["animatic"]`/`artifacts["animatic_review"]`.
- [x] `--plan`: current=="ANIM"이고 revise 컷이 있으면 stop reason에 컷 목록 + `issue_target`별 대상(P4/P5/P5B 또는 P4).
- [x] 테스트: `test_all_stage_mandatory_skill_paths_exist`/`flags_exist_in_help` 통과, detected stage가 ANIM/QA-A를 반영, revise stop. Commit.

### Task 6: 픽스처·기존 테스트 갱신

**Files:** Modify `qa/pre_fixtures.py` (+ 영향 테스트)

- [x] `write_stage("ANIM")`: `06_animatic/v01/` 합성(더미 mp4/png 바이트, `build.json`, `review-sheet.json/png`, `frames/*.png`), `review.json`, `qa/QAR-A.md`(verdict 파라미터 반영, 머리에 build/review sha) — ffmpeg 없이 `animatic_gate.evaluate`가 pass 하도록 해시 일관.
- [x] `write_stage("QA-A")`: 현재 build/review 해시로 `qa/QAR-A.md` 작성(verdict=`qar`).
- [x] `qa/test_stage_*.py`, `test_entry_lock.py`, `test_credit_gate.py`, `test_stage_hook.py`, `test_stage_plan.py` 실행·실패 수정. Commit.

### Task 7: 문서 갱신

**Files:** `SKILL.md`, `references/phase-contract.md`, `video-preproduction-skills/{production-director,production-qa,film-editor,storyboard-artist}/SKILL.md`, `docs/design/{01-pipeline-and-gates,03-artifact-index,15-silent-animatic-contract,36-preproduction-completeness-contract}.md`, `video-preproduction-skills/README.md`, `video-preproduction-skills/CHANGELOG.md`, `docs/design/STATUS.md`

- [x] 각 문서에 ANIM/QA-A 단계·QAR-A·검수 규칙 반영; DES-64 상태 승격 + 승인 기록(구현 커밋 해시). `python3 scripts/design_doc_status_check.py index`. Commit.

### Task 8: 전체 검증

- [x] `python3 qa/run_gates.py --quick` → 17/17 PASS (또는 신규 18). 실패 시 수정.
- [x] 작업지시서 진행률 100% 갱신. Commit.
