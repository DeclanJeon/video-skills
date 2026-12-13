# Music Score Map Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add DES-59 music score maps so preproduction music intent can compile into native diegetic prompt clauses, post-deferred cues, MPR drafts, and an orchestrator-readable score audit.

**Architecture:** Keep music dramaturgy in a sound-designer-owned JSON artifact (`MSC`), keep non-diegetic music post-only, and compile deterministic downstream views instead of adding a passive monitoring skill. Integrate audit output into the existing `stage_bridge` inspection path.

**Tech Stack:** Python 3 stdlib, existing pytest suite, existing `music_prompt.py` deterministic renderer, existing CSV board/ledger contracts.

**Spec:** `video-preproduction-skills/docs/design/59-music-score-map-and-score-audit.md`

## Global Constraints

- Do not weaken `MUS`/`MPR` `post_only` or prompt lint `L21`.
- Do not call music/video generation providers.
- Do not modify the unrelated dirty provider/prompt-profile files already present in the worktree.
- Deterministic compile output: no timestamps or random values.
- New production code is written only after a failing test has been observed.
- Korean design docs follow existing DES document style; machine-facing enums remain snake_case ASCII.

## Review Focus

- Projects without any `MSC` file must remain unaffected.
- A `diegetic` native cue must produce text compatible with the existing `diegetic_music` L21 exemption shape.
- `texture_experiment` must never become a normal/native default path.
- Overlapping cues may be intentional crossfades, so overlap is warning-level rather than a hard error.
- A cue that enters and exits inside a no-music zone must not silently become a full-cut contradiction; the schema expects cue scope to exclude true no-music cuts.

---

### Task 1: Score-map validation core

**Files:**
- Create: `video-preproduction-skills/tests/test_score_map.py`
- Create: `video-preproduction-skills/scripts/score_map.py`
- Modify: `video-preproduction-skills/scripts/cp2/ids.py`
- Test: `video-preproduction-skills/tests/test_score_map.py`, `video-preproduction-skills/tests/test_ids.py`

**Interfaces:**
- Produces: `validate_score_map(score: dict, board_rows: list[dict] | None = None) -> list[dict]`
- Produces: `load_score_map(path: Path) -> dict`
- Produces: `load_board_rows(path: Path | None) -> list[dict]`

- [x] Write failing tests for `MSC-01@v1` parsing, a valid score map fixture, unknown/missing cuts, invalid enums, entry after exit, no-music overlap, missing diegetic source, missing texture approval, and missing ducking intent under dialogue.
- [x] Run targeted tests and observe failures because `score_map.py` and `MSC` parsing do not exist.
- [x] Implement `MSC` in `cp2/ids.py` and validation/loading in `score_map.py` with S0–S5 findings.
- [x] Run targeted tests until green.

### Task 2: Deterministic native/post/MPR compilation

**Files:**
- Modify: `video-preproduction-skills/tests/test_score_map.py`
- Modify: `video-preproduction-skills/scripts/score_map.py`
- Create: `video-preproduction-skills/sound-designer/assets/score-map-template.json`

**Interfaces:**
- Consumes: `validate_score_map`, `load_board_rows`
- Produces: `compile_score_map(score: dict, board_rows: list[dict] | None = None) -> dict`
- Compile output format: `music-score-compile/1` with `native_clauses`, `post_deferred_cues`, `mpr_briefs`, `warnings`.

- [x] Write failing tests for diegetic native clause text, no clause for `none`, no normal clause for `texture_experiment`, post-deferred cue shape, inferred dialogue overlap, deterministic repeated compile, and MPR draft compatibility with `lint_mpr` in pre mode.
- [x] Run tests and observe failures.
- [x] Implement compilation using `music_prompt.render_gemflow_prompt` for MPR drafts, with `target_duration_s.value=None` and `edit_plan` preserved.
- [x] Add the score-map template JSON matching the implemented schema.
- [x] Run targeted tests until green.

### Task 3: Project audit and orchestrator bridge

**Files:**
- Modify: `video-preproduction-skills/scripts/score_map.py`
- Modify: `scripts/stage_bridge.py`
- Modify: `qa/test_stage_bridge.py`

**Interfaces:**
- Produces: `audit_project(project: Path) -> dict` with `status=absent|pass|warn|blocked`.
- Consumed by `stage_bridge` as `inspection.score_audit`.

- [x] Write failing tests proving a project without MSC reports `absent`, a valid MSC reports `pass`, an invalid MSC reports `blocked`, and `stage_bridge` exposes `inspection.score_audit` without making strict fail in v1.
- [x] Run tests and observe failures.
- [x] Implement `audit_project` discovery (`02_bible/MSC-*.map.json`, `06_prompt/MSC-*.map.json`), board loading, CLI `validate/compile/audit`, and `stage_bridge` integration/warnings.
- [x] Run targeted tests until green.

### Task 4: Skill and contract integration

**Files:**
- Modify: `video-preproduction-skills/sound-designer/SKILL.md`
- Modify: `video-preproduction-skills/storyboard-artist/SKILL.md`
- Modify: `video-preproduction-skills/storyboard-artist/assets/index-template.csv`
- Modify: `video-preproduction-skills/video-prompt-engineer/SKILL.md`
- Modify: `video-postproduction-skills/sound-editor-mixer/SKILL.md`
- Modify: `video-preproduction-skills/docs/design/02-crew-roster.md`
- Modify: `video-preproduction-skills/docs/design/03-artifact-index.md`
- Modify: `scripts/stage_bridge.py` stage text

**Interfaces:**
- Board optional columns: `score_ref`, `native_music_mode`, `post_music_mode`.

- [x] Write failing documentation/template assertions in `test_score_map.py` or existing contract tests.
- [x] Update skills and templates so score-map ownership, native/post boundaries, and compile commands are explicit.
- [x] Add score-map commands/docs to relevant `stage_bridge` stage specs without breaking existing mandatory-command smoke tests.
- [x] Run targeted contract tests until green.

### Task 5: Regression, review, and commit

**Files:**
- Modify as needed from test failures.

- [x] Run targeted suite: `python3 -m pytest video-preproduction-skills/tests/test_score_map.py video-preproduction-skills/tests/test_ids.py video-preproduction-skills/tests/test_music_prompt.py qa/test_stage_bridge.py -q`.
- [x] Run root regression. Ruling: the unscoped `python3 -m pytest -q` collection collides across same-named test modules in this monorepo; the binding root regression is the declared root gate command `python3 -m pytest -q --no-header -p no:cacheprovider qa tests`.
- [x] Run repo quick gate or document any unavailable/failing pre-existing item with evidence. Final run: 17/17 gates passed (`pre-pytest` 1326 passed, `root-pytest` 492 passed).
- [x] Review the complete diff, ensure unrelated dirty provider files are not staged, and commit only DES-59 files.
