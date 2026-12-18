# QA-LOGIC Integration (DES-69 ↔ DES-70) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 이미 병합된 QA-LOGIC 엔진(`story_logic.py`, 원장 `story-logic.json`)을 DES-70 스토리 코어와 연결한다: `story_lint`의 이중 보고 방지, 단계 브릿지 배선, 스킬 문서 연결, 계약 문서의 미구현 단계 정정.

**Architecture:** 새 엔진은 만들지 않는다. `story_lint.py`가 `story-logic.json`의 `threads`를 스레드 원장으로 인식해 SL06을 양보하고(`thr:` 연결 검증 포함), `stage_bridge.py`가 연재·원장 프로젝트에서 `story_logic.py`를 P1·QA1에 연결한다(`full`은 `gate_strict`에서만). 문서는 구현된 사실(단일 원장 `story-logic.json`)에 맞춰 정정한다.

**Tech Stack:** Python 3.12+, pytest.

**Spec:** `video-preproduction-skills/docs/design/69-story-logic-gate-contract.md` §7(도입 단계 2–4), `70-story-core-and-script-to-directing-handoff.md` §3.10·§7 항목 8·§9 순서표 4번.

## Global Constraints

- 새 검사·명령은 경고 모드. `story_logic.py check --stage full`은 `gate_strict=true`일 때만 `strict_gate_commands`로 실행된다.
- `story_logic.py`의 CLI·코드(`LG00`–`LG10`)·원장 스키마(`story-logic-v1`)는 바꾸지 않는다(다른 작업의 산출물).
- 원장 파일은 프로젝트 루트 `story-logic.json`. `story_lint`는 이 파일의 `threads[].id`만 읽는다.
- 기존 `story_lint`의 THR 감지(`02_bible/THR*.md`, `series-bible.json` `threads`)는 유지한다(하위 호환).
- 유지보수 게이트: 마지막 작업에서 `python3 -m pytest -q qa tests`와 `video-preproduction-skills` pytest, 기존 베이스라인 실패(5건: lint_code_registry RP10·SD16, longform_e2e, orphan_root_scripts, typecheck 2건) 외 신규 실패 0.

## Review Focus

1. **`story-logic.json` 손상 또는 `threads`가 목록이 아님** — `story_lint`가 크래시하지 않고 스레드 없음으로 본다 → Task 1 `test_corrupt_ledger_does_not_crash_lint`.
2. **연재인데 원장이 없는 프로젝트** — 브리지는 `story_logic.py`를 여전히 부르고 `LG00` 경고만 받는다(종료 코드 0) → Task 2 `test_serial_without_ledger_runs_story_logic_and_only_warns`.
3. **PLT `thr:` 가 원장에 없는 스레드를 가리킴** — SL06 info, 경고 아님 → Task 1 `test_thr_column_pointing_to_unknown_thread_is_info`.
4. **세계 규칙 작품이 연재가 아닐 때** — `story-logic.json`이 있으면 연재가 아니어도 연결된다 → Task 2 `test_ledger_file_enables_story_logic_without_serial`.
5. **QA-LOGIC과 QA1 레인 D의 중복 보고** — 같은 fixture에서 `story_lint`가 규칙·스레드 결함(LG 영역)을 SL 코드로 다시 내지 않는다 → Task 1 `test_story_lint_does_not_report_story_logic_defects`.

---

### Task 1: `story_lint`의 스레드 원장 인식과 렌즈 분리

**Files:**
- Modify: `video-preproduction-skills/scripts/story_lint.py` (`thr_present`, `_check_setups`)
- Test: `video-preproduction-skills/tests/test_story_lint.py` (append)

**Interfaces:**
- Produces: `thr_ids(project: Path) -> set[str] | None` — `story-logic.json`의 `threads[].id` 집합; 파일 없음·손상·`threads` 없음이면 `None`. `thr_present(project: Path) -> bool` — `thr_ids(...) is not None`이거나 기존 THR 감지가 참.

- [ ] **Step 1: Write the failing tests**
  - `test_story_logic_ledger_counts_as_thread_ledger` — 프로젝트에 `story-logic.json` `{"threads":[{"id":"T1"}]}`이 있고 PLT 복선 표에 회수 비트가 빠진 행이 있어도 SL06 warning이 없다(`thr` 열이 비어 있으면 info).
  - `test_thr_column_pointing_to_unknown_thread_is_info` — 표의 `thr`가 `T9`이고 원장에 `T1`만 있으면 `SL06` info, 메시지에 `T9`.
  - `test_thr_column_matching_ledger_has_no_finding` — `thr: T1`이면 SL06 없음.
  - `test_corrupt_ledger_does_not_crash_lint` — `story-logic.json`이 `{bad`이면 `lint()`가 예외 없이 끝나고 SL06은 기존 규칙으로 판정.
  - `test_story_lint_does_not_report_story_logic_defects` — `tests/fixtures/story_logic/defect/`를 복사하고 SYN(계약 2)·PLT·SCR을 얹어 `story_lint`를 돌려, finding 코드가 전부 `SL`로 시작하고 `LG`·규칙/타임라인 용어를 메시지에 포함하지 않으며, `lenses_not_checked`에 `QA-LOGIC`이 있다.
- [ ] **Step 2: Run** `cd video-preproduction-skills && python3 -m pytest tests/test_story_lint.py -q -k "ledger or thr_column or corrupt or story_logic_defects"` → FAIL.
- [ ] **Step 3: Implement** `thr_ids`/`thr_present` in `story_lint.py`; in `_check_setups`, when `thr_ids` is a set: rows with a `thr` value not in the set → `SL06` info `"<SP> 의 thr <id> 가 story-logic.json threads 에 없다"`. 손상 JSON은 `None`으로 처리한다.
- [ ] **Step 4: Run** the same command plus the whole `tests/test_story_lint.py` → PASS.
- [ ] **Step 5: Commit** — `feat(story): story_lint recognises the DES-69 thread ledger (story-logic.json)`.

### Task 2: 단계 브릿지에 QA-LOGIC 연결

**Files:**
- Modify: `scripts/stage_bridge.py` (`_stage_spec` P1·QA1, call sites)
- Test: `qa/test_stage_bridge.py` (append)

**Interfaces:**
- Consumes: `_is_serial(project)`. Produces: `_stage_spec(..., is_logic: bool = False)`; helper `_uses_story_logic(project: Path | None) -> bool` = `_is_serial(project)` or `(project / "story-logic.json").is_file()`.
- Commands: P1·QA1 `mandatory_commands` += `python3 {pre}/scripts/story_logic.py check {project_str} --stage lite --json`; QA1 `strict_gate_commands` = `[python3 {pre}/scripts/story_logic.py check {project_str} --stage full --json]`; `mandatory_read_skills` += `{pre}/docs/design/69-story-logic-gate-contract.md`, `{pre}/story-writer/references/story-logic-procedure.md`; QA1 `exit_gates` += `"QA-LOGIC lite has no error findings (DES-69); full runs under gate_strict"`.

- [ ] **Step 1: Write the failing tests**
  - `test_serial_without_ledger_runs_story_logic_and_only_warns` — serial 프로젝트(`00_brief/index.json` `{"serial": true, "serial_basis": {...}}`), 원장 없음: P1·QA1 명령에 `story_logic.py check`가 있고, 실제 실행(`run_gate_command`)의 종료 코드 0, 출력에 `LG00`.
  - `test_ledger_file_enables_story_logic_without_serial` — `story-logic.json`만 있는 비연재 프로젝트에서도 명령이 있다.
  - `test_plain_project_has_no_story_logic_commands` — 연재도 원장도 없으면 `story_logic.py` 명령·읽기 문서 없음.
  - `test_story_logic_full_is_strict_only` — QA1 `strict_gate_commands`에 `--stage full`이 있고 `gate_strict=false`면 `skipped(gate_strict=false)`.
  - `test_story_logic_read_docs_exist` — 추가된 `mandatory_read_skills` 경로가 실제 파일이다(기존 `test_all_stage_mandatory_skill_paths_exist`가 포괄하므로 연재 프로젝트 케이스를 추가).
- [ ] **Step 2: Run** `python3 -m pytest qa/test_stage_bridge.py -q -k "story_logic"` → FAIL.
- [ ] **Step 3: Implement** per Interfaces. `is_logic`은 `_uses_story_logic(project)`로 두 호출 지점(`build_bridge_payload`, 계획 루프)에서 계산한다.
- [ ] **Step 4: Run** `python3 -m pytest qa/test_stage_bridge.py -q` → PASS.
- [ ] **Step 5: Commit** — `feat(story): wire QA-LOGIC (story_logic.py) into P1/QA1 bridge for serial or ledger projects (DES-69 §7 step 3)`.

### Task 3: 스킬·계약 문서 정합

**Files:**
- Modify: `video-preproduction-skills/story-writer/SKILL.md`, `SKILL.md`(루트, 프리 완결 게이트 3번 항목), `video-preproduction-skills/CHANGELOG.md`
- Modify: `video-preproduction-skills/docs/design/69-story-logic-gate-contract.md` (§7 단계 3·4 상태), `70-story-core-and-script-to-directing-handoff.md` (§3.2 `setups` 정본 규칙, §3.10 표, §7 항목 8 fixture 경로)
- Test: `video-preproduction-skills/tests/test_qa1_lane_d.py` (append)

- [ ] **Step 1: Write the failing tests**
  - `test_story_writer_points_to_story_logic_for_serial_and_rule_works` — story-writer SKILL에 `story-logic-procedure.md`와 `story_logic.py`가 있다.
  - `test_root_skill_mentions_qa_logic_once` — 루트 `SKILL.md`에 `QA-LOGIC`가 정확히 1회 있고 `story_logic.py`가 있다.
  - `test_des70_uses_the_real_ledger_name` — DES-70 본문에 `story-logic.json`이 있고 `THR*.md`가 없으며 fixture 경로 `tests/fixtures/story_logic`이 있다.
  - `test_des69_contract_marks_steps_3_and_4_done_or_deferred` — 계약 §7 표에서 단계 3·4 행에 `미구현`이 없다(완료 또는 명시적 보류 사유로 바뀜).
- [ ] **Step 2: Run** `cd video-preproduction-skills && python3 -m pytest tests/test_qa1_lane_d.py -q` → FAIL.
- [ ] **Step 3: Edit docs.** story-writer SKILL "계약 2" 절에 연재·세계 규칙 작품의 한 문장(`story-logic-procedure.md`, 3화마다 lite·시즌 끝 full)을 추가. 루트 SKILL 프리 완결 게이트 3번에 `연재·세계 규칙 작품은 QA1 전에 story_logic.py(QA-LOGIC, DES-69) lite 결과가 증거다`를 한 문장으로. DES-70 §3.2의 `THR` 서술을 `story-logic.json`의 `threads`(스레드 id `Tn`)로 정정하고, §3.10 표 "복선·약속" 행에 같은 정정, §7 항목 8 fixture 경로를 `video-preproduction-skills/tests/fixtures/story_logic/{defect,fixed}`로 정정. DES-69 계약 §7 단계 3은 "브리지·스킬 문구 연결 완료(series_bible/serial_lint의 THR 읽기는 `story-logic.json`이 단일 원장이라 불필요 — 두 원장 병합 안 함)", 단계 4는 "story_lint SL06 양보·thr 열 검증 완료"로 수정하고 단계 2(stage_gate 강제)는 미구현 그대로 남긴다. CHANGELOG에 항목 추가.
- [ ] **Step 4: Run** `python3 -m pytest tests/test_qa1_lane_d.py tests/test_check_skills.py -q`, `python3 scripts/design_doc_status_check.py check`, `python3 qa/check_md_links.py` → PASS / 0 error / 0 broken.
- [ ] **Step 5: Commit** — `docs(story): align DES-69/70 with the single story-logic.json ledger; wire skills and changelog`.

### Task 4: 전체 검증

- [ ] **Step 1:** `cd video-preproduction-skills && python3 -m pytest -q` → 모두 통과.
- [ ] **Step 2:** `python3 -m pytest -q --no-header -p no:cacheprovider qa tests` → 실패가 베이스라인 5건과 동일(신규 0).
- [ ] **Step 3:** `python3 scripts/lint_code_registry.py check` 오류가 RP10·SD16 베이스라인뿐, `python3 video-preproduction-skills/scripts/check_skills.py` findings `[]`.
