# 렌더 증거 영수증 · 게이트 범위 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (inline) to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax.

**Goal:** `test_catalogs` 실패를 실제 렌더 근거로 해소하고, 모든 테스트 폴더가 게이트에 포함됨을 기계적으로 보장하며, 포스트 pytest가 느린 이유를 조사한다.

**Architecture:** (1) `record_render_evidence.py`가 렌더 매트릭스를 실제로 돌려 모두 통과할 때만 `render-evidence.json`을 현재 지문으로 다시 쓴다. (2) `qa/gates.toml`이 게이트 목록과 각 게이트가 포함하는 테스트 폴더를 선언하고, `qa/run_gates.py`가 실행하며, `qa/test_gate_coverage.py`가 추적된 모든 테스트 폴더의 포함 여부를 단언한다. (3) 포스트 pytest `--durations` 조사 결과를 문서화한다.

**Tech Stack:** Python 3.14(`tomllib`), pytest(JUnit XML), 기존 `caption_design.motion_catalog` 모델.

**Spec:** `docs/superpowers/specs/2026-12-03-evidence-and-gate-coverage-design.md`

## Global Constraints

- 사용자 결정: A1(재기록 도구) · B1(`caption_design/` 전체 해시 유지) · C1(게이트 실행기) · D1(다른 세션의 미커밋 변경 `references/remix-shorts-flucto.md`, DES-30은 건드리지 않음) · E는 조사만.
- 카탈로그 JSON(`catalogs/motion-recipes-v1.json`)은 수정하지 않는다. 렌더 없이 영수증 해시만 갱신하지 않는다.
- 게이트 실행기는 추적 파일을 바꾸는 명령(`check_acceptance --snapshot`, 프로 `check_acceptance`)을 포함하지 않는다.
- 포스트 수락 스냅숏 범위에는 caption-direction 중 `SKILL.md`만 있다. `SKILL.md`나 포스트 `tests/`·`postproduction/`을 바꾸면 스냅숏 재기록이 필요하다(Task 5에서 확인).
- 작업은 worktree `~/orca/workspaces/video-skills/gates`(브랜치 `feat/gate-coverage-2026-12-03`)에서만 한다.

## Review Focus

- 렌더 테스트가 skip되거나 일부만 통과했을 때 영수증이 쓰이면 안 된다(부분 기록 금지).
- 영수증을 쓴 직후 `renderer_fingerprint`가 바뀌면 안 된다(도구 자신이 `caption_design/` 안의 `.py`를 만들면 지문이 바뀐다 → 도구는 `assets/` 직하에 둔다).
- 게이트 목록에 없는 새 테스트 폴더가 생기면 범위 테스트가 실패해야 하고, 사유 없는 제외는 거부돼야 한다.
- `run_gates.py`는 하나가 실패해도 나머지를 계속 돌려 전체 표를 보여 주되 종료 코드는 1이다.
- 표준 pytest가 수집하지 않는 단독 실행 스크립트(`test_orchestrator.py`, `test_paginator.py`)도 게이트에 들어간다.

---

### Task 1: 영수증 재기록 도구 (A1)

**Files:**
- Create: `video-postproduction-skills/caption-direction/assets/record_render_evidence.py`
- Create: `video-postproduction-skills/caption-direction/assets/tests/test_record_render_evidence.py`
- Modify: `video-postproduction-skills/caption-direction/assets/caption_design/render-evidence.json` (도구 실행 결과)
- Modify: `video-postproduction-skills/caption-direction/references/caption-motion-v2.1.md` (재기록 절차 한 줄)

**Interfaces:**
- Produces:
  - `matrix_results(junit_xml: Path) -> dict[str, dict[str, str]]` — `{"ass": {recipe: "passed"|"failed"|"skipped"}, "effectcraft": {...}}`. 테스트 id `test_actual_ass_motion_matrix[<recipe>]` / `test_actual_native_motion_matrix[<recipe>]`에서 파싱. 없는 레시피는 키 자체가 없다.
  - `verified_renderers(results) -> dict[str, tuple[str, ...]]` — `NEW_RECIPES` 8개가 모두 `passed`인 렌더러만 포함.
  - `build_receipt(verified: dict[str, tuple[str, ...]]) -> RenderReceipt` — 현재 `renderer_fingerprint`·`runtime_signature`와 evidence_refs로 구성.
  - `stale_renderers() -> list[str]` — 현재 영수증이 지문·환경과 맞지 않는 렌더러.
  - CLI: `record_render_evidence.py` (실행·기록, 종료 코드 0/1), `--check`(기록 없이 만료 목록 출력, 만료 있으면 1), `--junit PATH`(실행 없이 기존 JUnit 사용 — 테스트용).

- [ ] **Step 1: 실패 테스트 작성** (`test_record_render_evidence.py`). JUnit XML 문자열 fixture로 다음을 단언:
  - 16건 전부 passed → `verified_renderers`가 두 렌더러 모두 8개 레시피 반환.
  - `ass`의 `bounce` failed → `ass` 제외, `effectcraft` 유지.
  - `effectcraft`의 `shake` skipped → `effectcraft` 제외.
  - 레시피 하나 누락 → 해당 렌더러 제외.
  - CLI `main(["--junit", path, "--out", tmp])`: 전부 통과 → 0, `--out` 파일에 `RenderReceipt`가 유효한 JSON으로 기록. 한 렌더러라도 제외 → 1이고 파일 미생성.
  - `--check`: 실제 영수증 대신 `receipt_path`를 monkeypatch한 임시 파일로 만료/최신 두 경우.
- [ ] **Step 2:** `cd video-postproduction-skills/caption-direction/assets && python3 -m pytest tests/test_record_render_evidence.py -q -p no:cacheprovider` → FAIL(모듈 없음).
- [ ] **Step 3:** 도구 구현. 기본 동작은 `python3 -m pytest tests/test_motion_ass.py::test_actual_ass_motion_matrix tests/test_motion_native.py::test_actual_native_motion_matrix -q --junitxml=<임시>`를 `assets/` 기준으로 서브프로세스 실행하고 `matrix_results`로 파싱. 영수증 쓰기는 `RenderReceipt.model_dump_json(indent=2)`(기존 파일과 같은 키 순서·들여쓰기 2). 기록 경로 기본값은 `motion_catalog.receipt_path()`, `--out`으로 덮어쓰기 가능. 모든 렌더러가 통과하지 않으면 아무 것도 쓰지 않는다.
- [ ] **Step 4:** Step 2 재실행 → PASS.
- [ ] **Step 5: 실제 기록.** `python3 record_render_evidence.py`(약 40초) 실행 → 종료 코드 0. `git diff render-evidence.json`에서 `fingerprint`만 바뀌고 `runtime_signature`·`recipes`는 같음을 확인. 이어서 `python3 -m pytest tests/test_catalogs.py -q -p no:cacheprovider` → 3 passed, `python3 record_render_evidence.py --check` → 0.
- [ ] **Step 6:** `caption-motion-v2.1.md`에 한 줄 추가: "`caption_design/` 아래 `.py`를 수정하면 영수증이 만료된다. `python3 assets/record_render_evidence.py`로 렌더 매트릭스를 다시 통과시켜 기록하고, `--check`로 확인한다."
- [ ] **Step 7: Commit** — `git add -A && git commit -m "feat(caption-direction): render evidence recorder; refresh expired receipt"`

---

### Task 2: 게이트 목록과 범위 검사 (C1 데이터)

**Files:**
- Create: `qa/gates.toml`
- Create: `qa/gate_config.py`
- Create: `qa/test_gate_coverage.py`

**Interfaces:**
- `gates.toml` 형식:
  ```toml
  [[gate]]
  name = "pre-pytest"; tier = "quick"; cwd = "video-preproduction-skills"
  cmd = ["python3", "-m", "pytest", "-q", "--no-header", "-p", "no:cacheprovider"]
  covers = ["video-preproduction-skills/tests"]
  [[excluded]]
  path = "..."; reason = "..."
  ```
- Produces (`gate_config.py`): `load_gates(path: Path = DEFAULT) -> tuple[Gate, ...]` (`Gate` 불변 dataclass: `name, tier, cwd, cmd, covers`), `load_excluded(path) -> dict[str, str]`, `test_directories(root: Path) -> set[str]` — `git ls-files -z`로 추적된 `test_*.py`·`*_test.py`·`*.test.mjs`가 있는 디렉터리(루트 상대, 루트 파일은 `"."`), `uncovered(root, gates, excluded) -> list[str]`.
- 규칙: 디렉터리 `d`는 어떤 게이트의 `covers` 항목 `c`에 대해 `d == c` 또는 `d`가 `c/`로 시작하면 포함. `excluded`는 `reason`이 빈 문자열이면 로딩 시 `ValueError`.

- [ ] **Step 1: 실패 테스트 작성** (`test_gate_coverage.py`):
  - `test_directories`/`uncovered`를 임시 git 저장소로: 테스트 폴더 3개, 게이트 `covers` 1개, `excluded` 1개(사유 있음) → 나머지 1개만 `uncovered`.
  - `load_excluded`에 빈 `reason` → `ValueError`.
  - `test_every_tracked_test_directory_is_covered`: `uncovered(ROOT, load_gates(), load_excluded()) == []` (이 테스트는 Task 3 끝에서 통과).
  - `test_gate_cwds_exist_and_names_unique`.
  - `test_covers_paths_exist`: 모든 `covers` 경로가 실제 존재.
- [ ] **Step 2:** `python3 -m pytest qa/test_gate_coverage.py -q -p no:cacheprovider` → FAIL.
- [ ] **Step 3:** `gate_config.py` 구현.
- [ ] **Step 4:** `gates.toml` 작성. 게이트(이름 · tier · cwd · cmd · covers):

| name | tier | cwd | cmd | covers |
|---|---|---|---|---|
| pre-pytest | quick | video-preproduction-skills | pytest -q --no-header -p no:cacheprovider | video-preproduction-skills/tests |
| prod-pytest | quick | video-production-skills | 동일 | video-production-skills/tests |
| root-pytest | quick | . | pytest -q --no-header -p no:cacheprovider qa tests | qa, tests |
| genre-kb-pytest | quick | genre-kb | pytest tests -q --no-header -p no:cacheprovider | genre-kb/tests |
| routing-contract | quick | . | node --test qa/routing-contract.test.mjs | qa |
| caption-standalone | quick | video-postproduction-skills/caption-direction/assets | `sh -c "python3 test_orchestrator.py && python3 test_paginator.py"` | video-postproduction-skills/caption-direction/assets |
| check-skills | quick | video-preproduction-skills | python3 scripts/check_skills.py --json (exit≠0 또는 findings≠[]이면 실패 — Task 3에서 래퍼 `qa/gate_checks.py`로 처리) | — |
| check-package-prod / -post | quick | 각 패키지 | python3 scripts/check_package.py --json (래퍼) | — |
| md-links | quick | . | python3 qa/check_md_links.py | — |
| source-registry | quick | . | python3 scripts/check_source_registry.py | — |
| render-evidence | quick | video-postproduction-skills/caption-direction/assets | python3 record_render_evidence.py --check | — |
| caption-pytest | full | video-postproduction-skills/caption-direction/assets | pytest tests -q --no-header -p no:cacheprovider | video-postproduction-skills/caption-direction/assets/tests |
| post-pytest | full | video-postproduction-skills | pytest -q --no-header -p no:cacheprovider | video-postproduction-skills/tests |
| post-acceptance | full | video-postproduction-skills | python3 scripts/check_acceptance.py --json (래퍼: ok=true) | — |

  `excluded`: 초기에는 비움. Step 5에서 `uncovered` 결과로 판단.
- [ ] **Step 5:** `python3 -c "from qa.gate_config import *"`로 미포함 디렉터리 목록 출력. 예상: 없음(이미 모두 covers에 있음). 있으면 게이트에 추가하거나 `[[excluded]]`로 사유와 함께 기록한다.
- [ ] **Step 6:** Step 2 재실행 → PASS(일부 테스트가 `check-*` 래퍼를 참조하면 Task 3 이후 통과해도 됨).
- [ ] **Step 7: Commit** — `git commit -am "feat(qa): declarative gate list and test-directory coverage check"`

---

### Task 3: 게이트 실행기 (C1 실행부)

**Files:**
- Create: `qa/run_gates.py`
- Create: `qa/gate_checks.py`
- Create: `qa/test_run_gates.py`
- Modify: `.gitignore` (`qa/.gate-logs/`)

**Interfaces:**
- Consumes: Task 2의 `load_gates`, `Gate`.
- Produces:
  - `run_gate(gate: Gate, root: Path, log_dir: Path) -> GateResult` (`name, ok, seconds, log_path, summary`) — `subprocess.run(gate.cmd, cwd=root/gate.cwd, ...)`, 출력은 `log_dir/<name>.log`. `summary`는 로그 마지막 비어 있지 않은 줄(최대 120자).
  - `select(gates, tier: str, only: list[str] | None) -> list[Gate]` — `quick`은 `quick`만, `full`은 모두. `only`가 있으면 이름으로 필터(없는 이름은 `SystemExit`).
  - `main(argv) -> int` — `--quick|--full`(필수 택일), `--only NAME ...`, `--list`. 실패해도 나머지를 계속 실행하고 마지막에 표(이름·결과·시간·요약)를 출력, 하나라도 실패면 1.
  - `gate_checks.py`: `python3 qa/gate_checks.py findings|ok|valid <json 경로 키>` 대신 간단히 `gate_checks.py check-skills|check-package|check-acceptance`를 제공하고, 각각 해당 스크립트의 JSON 출력을 읽어 판정(`findings == []`, `issues == []`·`ok`, `ok is True`)해 종료 코드를 낸다.
- 위 `check-*` 게이트의 `cmd`는 `["python3", "qa/gate_checks.py", "<kind>", "<package-dir>"]`로 바꿔 `gates.toml`을 갱신한다(`cwd = "."`).

- [ ] **Step 1: 실패 테스트** (`test_run_gates.py`): 임시 디렉터리에서
  - 성공 게이트(`["python3","-c","print('ok')"]`) → `ok=True`, 로그 파일 생성, `summary == "ok"`.
  - 실패 게이트(`exit 3`) → `ok=False`.
  - `select`: quick/full/only 동작, 알 수 없는 이름 → `SystemExit`.
  - `main`: 게이트 2개(성공+실패)를 쓴 임시 `gates.toml`로 `--full` → 두 게이트 모두 실행되고(실패 뒤에도 계속) 종료 코드 1, 표에 두 이름 포함.
  - `gate_checks` 판정: 가짜 JSON을 내는 임시 스크립트로 `findings=[]` → 0, `findings=[x]` → 1.
  - 실제 `gates.toml`의 모든 `cmd[0]`이 실행 가능한 명령(`python3`, `node`, `sh`)임.
- [ ] **Step 2:** 실행 → FAIL.
- [ ] **Step 3:** 구현(+ `.gitignore`에 `qa/.gate-logs/`).
- [ ] **Step 4:** Step 2 재실행 → PASS. `python3 qa/test_gate_coverage.py`가 포함된 `python3 -m pytest qa/test_gate_coverage.py qa/test_run_gates.py -q -p no:cacheprovider` → 전부 PASS.
- [ ] **Step 5:** `python3 qa/run_gates.py --quick`을 실제로 실행 → 표 출력, 실패 0. 실패가 있으면 원인을 조사(§Task 2 Step 5의 규칙: 임의 수정 금지, 이번 조사로 알게 된 것은 기록).
- [ ] **Step 6: Commit** — `git add -A && git commit -m "feat(qa): run_gates quick/full runner with log capture and result table"`

---

### Task 4: 포스트 pytest 속도 조사 (E, 조사만)

**Files:**
- Create: `docs/research/2026-12-03-postproduction-test-duration.md`

- [ ] **Step 1:** `cd video-postproduction-skills && python3 -m pytest -q --no-header -p no:cacheprovider --durations=40 > /tmp/post-durations.log 2>&1` (약 25~43분, 백그라운드). 다른 작업과 병행.
- [ ] **Step 2:** 로그의 `slowest 40 durations`와 총 시간에서 ① 상위 40개가 전체 시간에서 차지하는 비율, ② 파일별 합계 상위 10, ③ 원인 분류(실제 ffmpeg 인코딩, Craft 네이티브 호출, 반복 fixture 생성, 기타)를 표로 정리한다. 원인은 상위 파일 2~3개의 코드를 읽어 근거를 적는다(추측 금지).
- [ ] **Step 3:** 문서에 "줄일 수 있는 후보"를 목록으로 적되 **구현은 하지 않는다**: 후보별 예상 절감, 위험(검증 약화 여부).
- [ ] **Step 4: Commit** — `git add -A && git commit -m "docs(research): postproduction test duration breakdown"`

---

### Task 5: 전체 게이트, 기록, 병합

**Files:**
- Modify: `qa/full-qa-2026-12-02.md` (후속 절 추가), `README.md` (검증 절에 `run_gates.py` 안내)

- [ ] **Step 1:** `python3 qa/run_gates.py --full` 실행(포스트 포함, 약 30~45분, 백그라운드). Task 4의 조사 실행과 겹치면 같은 결과를 공유하지 말고 각각 실행한다(`--durations` 로그와 게이트 로그는 서로 다른 목적).
- [ ] **Step 2:** 결과 표에서 실패 0을 확인. caption-pytest가 이제 통과(282/282)해야 한다.
- [ ] **Step 3:** 포스트 수락 스냅숏 영향 확인: `git diff --stat 8bab986..HEAD -- video-postproduction-skills`에서 `SKILL.md`·`tests/`·`postproduction/`·`schemas/` 변경이 없으면 `check_acceptance --json`(읽기 전용)이 ok=true 그대로임을 확인. 변경이 있으면 `--snapshot` → JUnit pytest 절차로 재기록한다.
- [ ] **Step 4:** `qa/full-qa-2026-12-02.md`에 "게이트 범위와 증거 영수증" 절 추가: 원인·조치·`run_gates.py` 사용법·새로 발견한 숨은 폴더(`genre-kb/tests`, caption-direction 단독 스크립트 2개)·`full` 결과 표. `README.md` 검증 절에 `python3 qa/run_gates.py --quick|--full` 한 줄. `python3 qa/check_md_links.py` → 0.
- [ ] **Step 5: Commit** — `git add -A && git commit -m "docs(qa): gate coverage and render evidence record"`
- [ ] **Step 6:** `main`에 `--no-ff` 병합(메시지 `merge: render evidence recorder and gate coverage (2026-12-03)`). 병합 전 `git status`로 다른 세션의 미커밋 2개 파일이 그대로인지 확인(병합과 겹치지 않아야 함). 병합 후 정본 경로에서 `python3 qa/run_gates.py --quick` → 실패 0, push는 사용자 요청 범위(이번 승인에 포함)에 따라 `origin main`.
- [ ] **Step 7:** worktree·브랜치 정리, second-brain 세션 기록.

---

## Self-Review

- **Spec coverage:** A1→Task 1, B1→변경 없음(Task 1 Review Focus에서 도구 위치로 지문 불변성 확인), C1→Task 2·3, D1→Global Constraints·Task 5 Step 6 확인, E→Task 4, 작업 순서·게이트→Task 5.
- **Spec과의 차이:** 설계 4.2는 `covers`와 `excluded`만 서술했으나 `check-*` 래퍼(`gate_checks.py`)가 필요해 추가했다. 설계 §4.2 표의 `post-acceptance`·`render-evidence`·`caption-standalone`을 Task 2 표에 반영했다. 설계에서 "미확인"이던 숨은 폴더는 사전 조사로 `genre-kb/tests`(29 passed)와 caption-direction 단독 스크립트 2개(9/9, 10/10)로 확인됐다.
- **타입 일관성:** `Gate`·`load_gates`·`load_excluded`·`uncovered`(Task 2)를 Task 3이 그대로 사용. `RenderReceipt`·`RendererReceipt`(기존 모델)를 Task 1이 사용.
- **비례:** 도구 3개·테스트 3개·문서 3개. 코드 본문은 시그니처와 단언만 적었다.
