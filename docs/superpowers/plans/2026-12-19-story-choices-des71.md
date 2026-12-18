# Story Choices & Orchestrator Bridge (DES-71) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 기획 인터뷰(S0b)에서 이야기 선택지(피치 카드)를 보여 주고 기록하며, 대본이 확정되면 이야기 요약을 보고하고, "각본만" 요청을 종료점 `script`로 끝내도록 오케스트레이터를 확장한다.

**Architecture:** 결정적 도구 `scripts/story_pitch.py`(validate/render/select/persist/summary)가 카드 JSON(`story-pitches-v1`)의 검증·표시·기록과 요약을 맡고, 선택은 `direction_brief.py`의 ④축으로 반영된다. `story_mode`는 `genre_dir.py build`가 `00_brief/index.json`에 핀한다(`serial`과 같은 방식). `stage_bridge.py`는 `story_choice`·`story_summary` 블록을 내고 종료점 `script`(QA1까지)를 지원한다.

**Tech Stack:** Python 3.12+, pytest.

**Spec:** `video-preproduction-skills/docs/design/71-story-choices-and-orchestrator-bridge.md` (DES-71). 비트·SYN 필드는 DES-70, `story_lint` 요약은 Plan 1 산출물.

## Global Constraints

- 새 동작은 모두 경고·안내이며 어떤 단계도 새로 막지 않는다. 카드 선택이 없어도 기존 흐름이 진행된다(`stage_gap` 경고만).
- 기존 프로젝트(브리프·`story-pitches.json` 없음)는 출력이 바뀌지 않는다. 신규 payload 키는 `story_choice`(S0·P0·P1)와 `story_summary`(QA1)뿐이다.
- `story_pitch.py`는 외부 호출·네트워크 없음, 카드 본문은 에이전트가 쓰고 도구는 검증·표시·기록만 한다.
- 카드 수 2–3장, `central_conflict` 정규화(공백·구두점 제거, 소문자) 중복 금지.
- 선택 `source` ∈ {`choice`, `delegated`, `explicit`}. `assumed`로 기록하지 않는다.
- 새 린트 코드는 구현 전에 등록: `PC01`–`PC05`.
- 종료점 값: direction-brief ⑦ `constraints_endpoint.value`가 `script`(대소문자 무시)이거나 CLI `--endpoint script`.
- 유지보수 게이트: 마지막 작업에서 `pytest qa tests`와 `video-preproduction-skills` pytest, 베이스라인 실패 5건 외 신규 실패 0.

## Review Focus

1. **카드가 1장뿐이거나 4장** — 검증이 PC02를 내고 `render`는 크래시하지 않는다 → Task 2 `test_card_count_must_be_two_or_three`.
2. **선택이 존재하지 않는 카드 id·섞기 문법 오류** — `select`가 파일을 바꾸지 않고 종료 코드 1 → Task 3 `test_select_unknown_card_leaves_file_untouched`.
3. **브리프가 아직 없는 S0b 시점에 선택** — `--file`로 selection만 기록하고, `persist`가 폴더 생성 후 ④축을 채운다 → Task 3 `test_select_before_project_exists_then_persist`.
4. **SYN/PLT가 비었거나 계약 1 프로젝트에서 `summary`** — 크래시 없이 가능한 줄만 출력한다 → Task 4 `test_summary_on_empty_or_legacy_project`.
5. **`script` 종료점에서 P2 이후 단계가 계획에 남음** — `--plan`이 QA1 뒤 단계를 내지 않는다 → Task 5 `test_script_endpoint_stops_plan_at_qa1`.

---

### Task 1: `story_mode` 판정과 핀

**Files:**
- Modify: `video-preproduction-skills/scripts/story_doc.py` (add `story_mode_of`), `video-preproduction-skills/scripts/genre_dir.py` (`build`)
- Test: `video-preproduction-skills/tests/test_story_mode.py`

**Interfaces:**
- Produces: `story_mode_of(route: str | None, overlays: list[str], formats: list[str]) -> tuple[str, str]` → `(mode, rule)`; mode ∈ `drama|argument|ad|mv|none`. Priority: `ad` (overlay `O-AD` or format `cf`) > `none` (routes R-CAPTION-ONLY, R-BRANDED-SHORTS-EDIT, R-LONG-TO-SHORTS, R-DUB-LOCALIZE, R-REMIX-SHORTS) > `mv` (R-MV) > `argument` (R-NARRATION, R-CODE-MOTION, formats short_doc/explainer) > `drama`.
- `index.json` gains `story_mode` and `story_mode_basis {route, overlays, formats, rule}`; a recorded `story_mode_override {story_mode, reason}` with a non-empty reason survives rebuilds and wins (empty reason is ignored and listed in `story_mode_warnings`).

- [ ] **Step 1: Failing tests** — parametrized `story_mode_of` for every route in the Interfaces list plus `R-LIVE`, `R-HYBRID`, `R-ANIMATIC`, `R-STILLS`, `R-WEBTOON-SHORTS`, `R-MOTION-COMIC`, `R-ANIM-2D`, `R-ANIM-3D` (→ drama), `None` route (→ drama, rule `default`); overlay `O-AD` beats `R-LIVE`; `genre_dir.py build` on a GPR for a narration request writes `story_mode: argument`; an override with reason survives a rebuild, one without reason is ignored with a warning.
- [ ] **Step 2: Run** `cd video-preproduction-skills && python3 -m pytest tests/test_story_mode.py -q` → FAIL.
- [ ] **Step 3: Implement** both pieces; follow how `serial`/`serial_override` are written in `genre_dir.build`.
- [ ] **Step 4: Run** the new tests plus `tests/test_genre_dir.py` → PASS.
- [ ] **Step 5: Commit** — `feat(story): story_mode derived and pinned in index.json (DES-71 §2.7)`.

### Task 2: `story_pitch.py` validate / render

**Files:**
- Create: `scripts/story_pitch.py`; register `PC01`–`PC05` in `references/lint-code-registry.csv` (owner DES-71, tool `scripts/story_pitch.py`)
- Test: `qa/test_story_pitch.py`

**Interfaces:**
- Produces: `load_pitches(path: Path) -> dict`; `validate(data: dict) -> list[dict]` (finding `{code, severity, target, message}`); `render(data: dict, mode: str = "guided") -> str`; `pitches_path(project: Path) -> Path` = `00_brief/story-pitches.json`. CLI: `validate (--project ROOT | --file F) [--json]` (exit 1 when an `error` finding exists), `render (--project|--file) [--mode beginner|guided]`.
- Codes: PC01 schema/JSON invalid (error); PC02 card count not 2–3 (error); PC03 duplicate `central_conflict` (error); PC04 card field missing/empty — required `id, title, logline, first_3s, emotion_flow(list ≥2), ending.type ∈ {up,down,ironic,open}, ending.cost, key_scene, message, central_conflict` (error); PC05 selection invalid (unknown card, bad mix, bad source) (error).
- `render` output lines per card exactly in DES-71 §2.1 order: `[A] <title>`, `한 줄 이야기`, `첫 3초`, `감정 흐름` (arrow-joined), `결말 느낌`, `핵심 장면`, `하고 싶은 말`; `beginner` mode omits `핵심 장면` and `하고 싶은 말` and appends `모르겠음 = 추천으로` once.

- [ ] **Step 1: Failing tests** — `test_valid_pitches_pass`; `test_card_count_must_be_two_or_three` (1 and 4 cards → PC02, `render` still works); `test_duplicate_central_conflict_is_pc03` (case/whitespace/punctuation variants collide); `test_missing_or_empty_field_is_pc04` (each required field); `test_bad_json_is_pc01`; `test_render_guided_lists_all_seven_lines_in_order`; `test_render_beginner_trims_and_adds_default_choice`; `test_cli_validate_exit_codes`.
- [ ] **Step 2: Run** `python3 -m pytest qa/test_story_pitch.py -q` → FAIL.
- [ ] **Step 3: Register codes, implement** validate/render/CLI.
- [ ] **Step 4: Run** → PASS; `python3 scripts/lint_code_registry.py check` shows only the two baseline errors.
- [ ] **Step 5: Commit** — `feat(story): story_pitch validate/render (DES-71 §2.1)`.

### Task 3: `select` / `persist` and direction-brief ④

**Files:**
- Modify: `scripts/story_pitch.py`
- Test: `qa/test_story_pitch.py` (append)

**Interfaces:**
- Produces: `select(data: dict, card: str, *, mix: str | None, source: str, raw: str, rule: str | None = None) -> dict` (returns updated data; raises `ValueError` with the PC05 reason); `apply_to_brief(project: Path, data: dict) -> dict` updates `00_brief/direction-brief.json` axis `subject_message` → `{value: <card summary>, source, confidence, evidence: [raw], structured: {pitch_ref: "00_brief/story-pitches.json#<CARD>"}}`, sets `updated_at`, recomputes `open_axes` with `direction_brief.open_axes_of`, appends `{at, axis, from, to, source, note}` to `history`; returns `{"brief": "updated"|"absent"}`.
- CLI: `select (--project ROOT | --file F) --card ID [--mix "A:first_3s,C:ending"] --source choice|delegated|explicit --raw TEXT [--rule N]`; `persist --file F --project ROOT [--force]` copies to `00_brief/story-pitches.json` (refuses to overwrite an existing different file without `--force`) and applies the selection to the brief when one exists.
- `mix` grammar: comma-separated `CARD:field` with field ∈ {first_3s, emotion_flow, ending, key_scene, message, central_conflict, logline}; the base card is `--card`; summary uses the mixed fields.

- [ ] **Step 1: Failing tests** — `test_select_records_selection_fields`; `test_select_unknown_card_leaves_file_untouched`; `test_mix_overrides_named_fields_only`; `test_bad_mix_grammar_is_pc05`; `test_delegated_requires_rule` (source `delegated` without `--rule` → PC05); `test_assumed_source_is_rejected`; `test_select_before_project_exists_then_persist` (file in tmp → select → init project dir with `direction_brief.py init` → persist → axis ④ has `source`, `pitch_ref`, history entry, `open_axes` no longer contains `subject_message`); `test_persist_refuses_overwrite_without_force`; `test_select_with_project_but_no_brief_reports_absent`.
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement** reusing `direction_brief` helpers (`brief_path`, `open_axes_of`, `now_iso`) by importing it from `scripts/`. **Step 4: Run** → PASS. 
- [ ] **Step 5: Commit** — `feat(story): story_pitch select/persist and brief axis 4 (DES-71 §2.1, §2.3)`.

### Task 4: `summary` card

**Files:**
- Modify: `scripts/story_pitch.py`
- Test: `qa/test_story_pitch.py` (append)

**Interfaces:**
- Produces: `build_summary(project: Path) -> dict` `{title, duration_s, scene_count, flow: [{label, start, end}], turning_point, ending, structure_line, lines: [str]}` and CLI `summary --project ROOT [--json]` printing `lines`. Data sources: `story_doc.load_story`, `story_lint.lint(project)["summary_line"]`, selected card title when `story-pitches.json` has a selection, GPR duration else last PLT beat `t` end. `flow` label = PLT `emotion` if present else the Korean alias of the function from the beat registry; `turning_point` = first beat with function in `turn|reveal|crisis` (text = its `turn` field or summary); `ending` = `story_core.ending.type` with `value_shift` and `bookends.final_image`.
- Lines (in order, each omitted when its data is absent): title line, `흐름 :`, `전환점:`, `결말 :`, `구조 점검:`.

- [ ] **Step 1: Failing tests** — `test_summary_contains_flow_turning_point_ending_and_lint_line` (use the Plan 1 contract-2 fixture builder from `video-preproduction-skills/tests/test_story_lint.py`); `test_summary_prefers_selected_card_title`; `test_summary_on_empty_or_legacy_project` (no files → only a title-less note line, exit 0; legacy project → structure line only); `test_summary_json_matches_lines`.
- [ ] **Step 2–4:** Run FAIL → implement → PASS. **Step 5: Commit** — `feat(story): story_pitch summary card (DES-71 §2.4)`.

### Task 5: Bridge — `story_choice`, `story_summary`, endpoint `script`

**Files:**
- Modify: `scripts/stage_bridge.py`, `video-preproduction-skills/scripts/cp2/stage_gate.py`
- Test: `qa/test_stage_bridge.py` (append), `video-preproduction-skills/tests/test_stage_gate_script_endpoint.py`

**Interfaces:**
- `_story_choice(project: Path | None) -> dict | None` → `{needed: bool, mode: "pitch"|"diagnose"|"delegated"|"done"|"skip", reason: str, command: str | None}`. Rules: story_mode `none` → skip; selection present in `story-pitches.json` → done; ④ axis source `delegated` → delegated; PLT/SCR with beats and no selection → diagnose (command `story_lint.py --project ROOT --json`); otherwise pitch (command `story_pitch.py validate --project ROOT`). `skill_mode == expert` and `story_core` present → skip.
- Payload keys: `story_choice` for stages `S0`, `P0`, `P1` when a project exists; at `P1` a `needed: true` adds a bridge warning `story_choice: …` (never a stop). `story_summary: {command, stop}` at `QA1` where `stop` is true when the brief is `expert` or its text matches `QA1에서 보여줘|대본 확인`.
- `stage_gate.evaluate(..., endpoint="script")`: horizon ends at `QA1`, `pre_complete` false, `entry_blockers` has `"script endpoint: production entry not in scope"`. `stage_bridge`: `--endpoint` choices `full|text|script`; `_effective_endpoint(project, requested)` turns `full` into `script` when brief ⑦ value is `script`; QA1 payload at `script` endpoint has `next_stage: "DONE"` and `endpoint_reached: "script"`; `build_plan` lists no step after QA1 and no `entry`; `inspect_project` detects `QA1` as the final stage.

- [ ] **Step 1: Failing tests** — `story_choice` modes (pitch / done / delegated / diagnose / skip for `none` story_mode); `test_p1_warns_when_story_choice_pending`; `test_qa1_story_summary_stop_flag`; `test_script_endpoint_stops_plan_at_qa1`; `test_script_value_in_brief_selects_script_endpoint`; `test_script_endpoint_never_allows_production_entry`; stage_gate unit test for horizon and `pre_complete`; `test_story_choice_absent_for_projects_without_brief_or_files` (payload key still present with mode `pitch` only when a project exists; `None` project → key absent).
- [ ] **Step 2–4:** FAIL → implement → `python3 -m pytest qa/test_stage_bridge.py video-preproduction-skills/tests/test_stage_gate_script_endpoint.py -q` PASS (existing bridge tests unchanged).
- [ ] **Step 5: Commit** — `feat(story): bridge story_choice/story_summary and the script endpoint (DES-71 §2.4, §2.6)`.

### Task 6: Docs, routing row, prompt-guide card

**Files:**
- Modify: `SKILL.md` (S0b sentence + routing row), `video-preproduction-skills/story-writer/SKILL.md` (card input line), `video-preproduction-skills/CHANGELOG.md`, `prompt-guides/README.md` (catalog row/count)
- Create: `prompt-guides/cards/story-first.md`
- Test: `qa/test_story_pitch.py` (append doc assertions) and `python3 prompt-guides/verify.py`

- [ ] **Step 1: Failing tests** — root `SKILL.md` contains `story_pitch.py` and exactly one routing-table row beginning `각본·시놉·플롯만`; the story-first card has the three archetype sections and a `verify` block; `story-writer/SKILL.md` mentions `story-pitches.json`; `python3 prompt-guides/verify.py -q` exit 0 (run as a test).
- [ ] **Step 2: Run** → FAIL. **Step 3: Edit.** SKILL.md S0b sentence exactly as DES-71 §2.8 (with the repo-relative DES-71 path); routing row: `각본·시놉·플롯만 | 감독 → story-writer, 종료점 script(QA1 잠금 후 정지, DES-71 §2.6b). 제작 파이프라인 밖에서도 작가 계약·QA 적용`. Card examples: `이런 이야기로 쇼츠 만들고 싶어`, `대본 있어, 이걸로 영상 만들어줘`, `이야기는 알아서, 감동적으로`; each with a `verify` spec chosen so the existing router classification is asserted (use `route_bucket: non_route_modifier` + reason where the phrase has no route signal).
- [ ] **Step 4: Run** the tests and `python3 prompt-guides/verify.py -q`, `python3 qa/check_md_links.py` → PASS. **Step 5: Commit** — `docs(story): S0b story choice sentence, script routing row, story-first prompt card (DES-71 §2.8)`.

### Task 7: Verification and status

- [ ] **Step 1:** `cd video-preproduction-skills && python3 -m pytest -q -p no:cacheprovider` → all pass.
- [ ] **Step 2:** `python3 -m pytest -q --no-header -p no:cacheprovider qa tests` → only the 5 baseline failures.
- [ ] **Step 3:** `python3 scripts/lint_code_registry.py check` → only RP10, SD16; `python3 video-preproduction-skills/scripts/check_skills.py` findings `[]`; `python3 scripts/design_doc_status_check.py check` 0 error; `python3 qa/check_md_links.py` 0 broken.
- [ ] **Step 4: End-to-end surface check** in a temp project: `story_pitch.py validate/render/select --file`, `direction_brief.py init`, `story_pitch.py persist`, fill SYN/PLT/SCR, `stage_bridge.py --project ROOT --plan --endpoint script --json` (no step after QA1), `story_pitch.py summary` prints flow/turn/ending lines.
