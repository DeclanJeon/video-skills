# DES-92 Emotion-Action Weave Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement the four-module facial/emotion/action precision architecture in `video-skills`, then apply it to EP02 without paid generation.

**Architecture:** Extend the existing deterministic DES-58/61 direction compiler and DES-49 reference planner rather than inventing a parallel prompt path. Add a project-local scene-lock contract, a FACS/physiology map, an emotion-aware identity-reference chooser, a static emotion-action linter, and a sixth human QA3 axis. EP02 consumes those artifacts after the engine tests pass.

**Tech Stack:** Python 3, pytest, CSV/JSON artifacts, existing `cp2` compiler/planner modules.

**Spec:** `video-preproduction-skills/docs/design/92-emotion-action-weave-and-expression-anchor-contract.md`

## Global Constraints

- Do not touch unrelated uncommitted work in the canonical checkout; all engine work happens in `.worktrees/des92-emotion-action-weave`.
- No paid video/music generation (`AP-VID`/`AP-MUS`) without fresh user approval.
- Do not rewrite EP02's screenplay canon (`SCR.md`).
- `CP2_DIRECTION=off` must preserve byte-identical legacy compiler behavior.
- New strict behavior defaults to warning except where tests explicitly set `CP2_EMOTION_ACTION=on`.
- QA3 `emotional_truth` remains a human/recorded review axis, never an automated visual-truth claim.

## Review Focus

1. Rows with no exact `emotion_id` but vague tags like `박진감`/`절박`: expected high-confidence suggestion or strict-action failure, never silent omission.
2. Catalogs with only legacy calm identity refs: expected byte-compatible fallback, not a planner error.
3. A concealed protected partner: expected physical-protection evidence even when the partner is not visible.
4. Legacy physiology-less `end_state`: expected no invented ratchet failure.
5. Existing QA3 specs with only five review axes: expected `unverified`, not accidental pass.

---

### Task 1: FACS map and emotion query synonyms

**Files:**
- Create: `video-preproduction-skills/performance-director/references/emotion-facs-map.csv`
- Modify: `video-preproduction-skills/scripts/direction_matrix.py`
- Test: `video-preproduction-skills/tests/test_emotion_facs_map.py`

**Interfaces:**
- Consumes: existing `direction_matrix.load_matrices()`, `validate_matrices()`, `suggest_emotions(query)`
- Produces: `load_facs_map(root=None) -> dict[str, list[dict[str,str]]]` keyed by `emotion_id`; validation section `facs_map`; synonym-aware `suggest_emotions()`

- [x] **Step 1: Write failing tests**

`test_emotion_facs_map.py` asserts:
- CSV exists and validates with required headers: `emotion_id,intensity_min,intensity_max,facs_au,facial_microaction_ko,facial_microaction_en,gaze_rule,breath_rule,physiology_rule,negative_constraints,evidence_refs,confidence`
- Rows cover at least `EMO-04,EMO-05,EMO-09,EMO-11,EMO-18,EMO-25`
- `validate_matrices()` includes `counts['facs_map'] >= 6` and no unknown emotion ids
- `suggest_emotions('박진감 넘치는 추격')` returns `EMO-18` as top match
- `suggest_emotions('절박한 탈출')` returns `EMO-05` or `EMO-18` as top match

- [x] **Step 2: Run test to verify it fails**

Run: `cd video-preproduction-skills && python3 -m pytest -q tests/test_emotion_facs_map.py`
Expected: fail on missing CSV/function/synonyms.

- [x] **Step 3: Implement the map and validator extension**

Create the CSV with concrete microexpressions, gaze/breath/physiology and negatives for required emotions. Extend `MATRIX_SPECS` with `facs_map`; because the file has a different key shape, validate with a small dedicated branch rather than forcing it into the seven legacy matrix sections. Add a conservative static synonym expansion used only inside `_emotion_direct_score`/suggestion scoring.

- [x] **Step 4: Run tests to verify they pass**

Run: `cd video-preproduction-skills && python3 -m pytest -q tests/test_emotion_facs_map.py tests/test_direction_matrix.py`
Expected: PASS.

- [x] **Step 5: Commit**

`git add ... && git commit -m "feat(direction): add FACS emotion map and action-tag synonyms"`

---

### Task 2: Direction compiler consumes FACS and scene locks

**Files:**
- Create: `video-preproduction-skills/scripts/emotion_action_data.py`
- Modify: `video-preproduction-skills/scripts/direction_compile.py`
- Test: `video-preproduction-skills/tests/test_direction_compile_emotion_action.py`

**Interfaces:**
- Consumes: Task 1 FACS map; optional project `04_board/direction/scene-locks.json`
- Produces:
  - `load_scene_locks(project: Path) -> list[dict]`
  - `scene_lock_for_row(lock_rows, row) -> dict | None`
  - direction packet cut clauses `facs_expression`, `facs_expression_en`, `physical_lock`, `physical_lock_en`; merged `never`

- [x] **Step 1: Write failing tests**

Use a tmp project with a minimal board row (`cut=S02-C07`, `scene=SCR@v1.S02` or `scene` text containing `S02`, `emotion_id=EMO-05`) and `scene-locks.json` protected-partner lock. Assert compile output:
- `facs_expression_en` contains `upper eyelids` or the exact EMO-05 English microaction
- `physical_lock_en` contains `left hand` and `left pocket`
- `never` contains `no smile` and `direct camera gaze` prohibition or lock forbidden motion
- changing `scene-locks.json` changes `inputs_digest()`
- `CP2_DIRECTION=off` leaves compile entrypoint skipped as before

- [x] **Step 2: Run test to verify it fails**

Run: `cd video-preproduction-skills && python3 -m pytest -q tests/test_direction_compile_emotion_action.py`
Expected: missing module/clauses.

- [x] **Step 3: Implement `emotion_action_data.py` and compiler integration**

`emotion_action_data.py` parses scene locks without inventing defaults. `compile_cut()` applies FACS by exact emotion id and intensity range, then applies the first matching scene lock. `inputs_digest()` hashes both repo FACS CSV and project scene-lock file when present. Extend `PRIORITY` so facial/physical clauses survive budget pressure before makeup/extras.

- [x] **Step 4: Run tests to verify they pass**

Run: `cd video-preproduction-skills && python3 -m pytest -q tests/test_direction_compile_emotion_action.py tests/test_direction_compile_sonic.py`
Expected: PASS.

- [x] **Step 5: Commit**

`git commit -m "feat(direction): compile FACS and scene-lock clauses"`

---

### Task 3: Emotion-aware identity anchor selection in refplanner

**Files:**
- Modify: `video-preproduction-skills/scripts/cp2/refplanner.py`
- Test: `video-preproduction-skills/tests/test_refplanner_emotion_anchor.py`

**Interfaces:**
- Consumes: board rows with `emotion_id`, `emotion_tag`, optional `emotion_family`; catalog assets with optional `emotion_id`, `emotion_family`, `emotion_state`, `anchor_state`
- Produces: unchanged `plan_references(...) -> dict`, but chosen identity refs carry emotion metadata and `planner.notes` contains `emotion_anchor:<CHR>:<state>`

- [x] **Step 1: Write failing tests**

Assert:
- Given rows tagged `emotion_id=EMO-05` and two CHR-01 identity refs (`calm` default and `panic_fear` with `emotion_id=EMO-05`), the planner selects the panic asset as the only identity ref
- Selected element preserves `emotion_state`/`emotion_id`
- `planner.notes` has `emotion_anchor:CHR-01:panic_fear`
- A catalog with no emotion metadata picks the same first legacy identity asset as before
- Mixed exact emotions in one GEN still select the dominant/target emotion and add a split advisory note

- [x] **Step 2: Run test to verify it fails**

Run: `cd video-preproduction-skills && python3 -m pytest -q tests/test_refplanner_emotion_anchor.py`
Expected: calm first selection/no metadata.

- [x] **Step 3: Implement selection helpers in `refplanner.py`**

Add pure helpers `_row_emotion_target(rows)`, `_identity_score(asset, target)` and `_select_identity_asset(candidates, target)`. Use them only for `identity_ref`; costume/location selection unchanged. Extend `_element()` passthrough keys for emotion metadata. Add notes without changing slot counts.

- [x] **Step 4: Run tests to verify they pass**

Run: `cd video-preproduction-skills && python3 -m pytest -q tests/test_refplanner_emotion_anchor.py tests/test_des90_action_frame_pack.py -k 'refplanner or emotion'`
Expected: PASS.

- [x] **Step 5: Commit**

`git commit -m "feat(refplanner): select emotion-specific identity anchors"`

---

### Task 4: Emotion-action static linter

**Files:**
- Create: `video-preproduction-skills/scripts/emotion_action_lint.py`
- Test: `video-preproduction-skills/tests/test_emotion_action_lint.py`

**Interfaces:**
- Consumes: `04_board/index.csv`, optional `04_board/direction/scene-locks.json`, direction-matrix suggestions
- Produces: `evaluate(project: Path) -> dict` with `findings[{code,severity,cut,message}]`; CLI exit 1 only for severity `error` under `CP2_EMOTION_ACTION=on`

- [x] **Step 1: Write failing tests**

Build tmp boards for:
- `EAL01`: three `<1.5s` silent `continuous_action` action rows in one scene
- `EAL02`: action/crisis row with blank emotion or low-confidence vague tag under strict mode
- `EAL03`: lock `protected_partner=CHR-09`, `partner_visibility=required`, but CHR-09 absent from `characters_visible`
- `EAL04`: physiology `sweat_level` drops `3 -> 1` across a continuous chain without exception
- `EAL05`: lock has threat visibility but five continuous action rows lack threat/protection evidence tokens
- negative control: no findings for a calm dialogue scene; no `EAL04` when physiology keys absent

- [x] **Step 2: Run test to verify it fails**

Run: `cd video-preproduction-skills && python3 -m pytest -q tests/test_emotion_action_lint.py`
Expected: module missing.

- [x] **Step 3: Implement `emotion_action_lint.py`**

Use only declared fields, never infer hidden visual truth. Parse `end_state` JSON defensively. Treat `scene` values by extracting `S\d{2}`. For concealed partners accept explicit protection tokens in `end_state.hands`, `end_state.props`, `note`, or `scene_note` only when `partner_visibility=concealed_allowed`; otherwise require the partner in `characters_visible`.

- [x] **Step 4: Run tests to verify they pass**

Run: `cd video-preproduction-skills && python3 -m pytest -q tests/test_emotion_action_lint.py`
Expected: PASS.

- [x] **Step 5: Commit**

`git commit -m "feat(qa): add emotion-action continuity linter"`

---

### Task 5: QA3 `emotional_truth` axis

**Files:**
- Modify: `video-preproduction-skills/scripts/check_sheet_evidence.py`
- Modify: `video-preproduction-skills/production-qa/references/qa3-sheet.md`
- Test: `video-preproduction-skills/tests/test_sheet_evidence.py`

**Interfaces:**
- Consumes: existing QA3 spec `review.checks`
- Produces: `VISUAL_CHECKS` includes `emotional_truth`; `check()` cannot return `recorded_pass` without it

- [x] **Step 1: Write failing test**

Add a test that a review containing only the five legacy axes stays `unverified`, while adding `emotional_truth` PASS yields `recorded_pass`.

- [x] **Step 2: Run test to verify it fails**

Run: `cd video-preproduction-skills && python3 -m pytest -q tests/test_sheet_evidence.py`
Expected: new test fails because five axes currently pass.

- [x] **Step 3: Implement axis and documentation**

Add `emotional_truth` to `VISUAL_CHECKS` and document exact human observations from the spec. Update existing fixture loops automatically because they iterate `VISUAL_CHECKS`.

- [x] **Step 4: Run tests to verify they pass**

Run: `cd video-preproduction-skills && python3 -m pytest -q tests/test_sheet_evidence.py`
Expected: PASS.

- [x] **Step 5: Commit**

`git commit -m "feat(qa3): require emotional truth review evidence"`

---

### Task 6: Skill docs and stage bridge surfacing

**Files:**
- Modify: `video-preproduction-skills/image-prompt-engineer/SKILL.md`
- Modify: `video-preproduction-skills/performance-director/SKILL.md`
- Modify: `scripts/stage_bridge.py`
- Test: `tests/test_des92_stage_bridge_surface.py`

**Interfaces:**
- Consumes: Task 4 `emotion_action_lint.evaluate(project)`
- Produces: stage bridge JSON key `emotion_action` analogous to `direction_gate`; strict findings only in `CP2_EMOTION_ACTION=on`

- [x] **Step 1: Write failing tests**

Call `_emotion_action_gate(project)` or stage bridge on a tmp project with an `EAL02` strict fixture. Assert result has code/severity; with env `on`, strict finding appears; with default warning, only bridge warning appears.

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest -q tests/test_des92_stage_bridge_surface.py`
Expected: helper missing.

- [x] **Step 3: Implement docs and bridge integration**

Document IPR use of FACS/physical lock clauses and performance-director responsibilities. In `stage_bridge.py`, import defensively like `direction_gate`, add `_emotion_action_gate`, warnings/strict merging, and output key.

- [x] **Step 4: Run tests to verify they pass**

Run: `python3 -m pytest -q tests/test_des92_stage_bridge_surface.py`
Expected: PASS.

- [x] **Step 5: Commit**

`git commit -m "feat(stage): surface emotion-action gate and document IPR use"`

---

### Task 7: Engine regression and design activation evidence

**Files:**
- Modify: `video-preproduction-skills/docs/design/92-emotion-action-weave-and-expression-anchor-contract.md`
- Create: `docs/qa/2026-12-22-des92-emotion-action-acceptance-report.md` if verification warrants it

**Interfaces:**
- Consumes: Tasks 1-6 implementation
- Produces: verified engine state and evidence for EP02 application

- [x] **Step 1: Run targeted tests**

Run all new/affected tests plus `tests/test_direction_matrix.py`, `tests/test_sheet_evidence.py`, `tests/test_des90_action_frame_pack.py`.

- [x] **Step 2: Run quick gates**

Run: `python3 qa/run_gates.py --quick` from the worktree root. Record pre-existing versus introduced failures.

- [x] **Step 3: Update design status**

If quick gates pass, move DES-92 `draft -> review` (not active until EP02 pilot validates it). Add verification rows to the approval table.

- [x] **Step 4: Commit**

`git commit -m "test(des92): verify emotion-action weave engine"`

---

### Task 8: EP02 metadata pilot and rebuild preparation (no paid generation)

**Files:**
- Modify EP02 outside repo: `/home/declan/Documents/Media_Studio/10_시리즈/myeonggyeong-12seal/s1/ep02/04_board/index.csv`
- Create EP02: `04_board/direction/scene-locks.json`
- Create EP02 evidence/report under `qa/`

**Interfaces:**
- Consumes: engine scripts from the worktree (or merged canonical repo if integration is complete)
- Produces: machine-verifiable EP02 emotional metadata and a concrete list of panels/cuts requiring rebuild

- [x] **Step 1: Backup and inspect current board**

Copy `04_board/index.csv` to `04_board/index.pre-des92-backup.csv` (or project-local backup convention) before editing. Do not overwrite EP02 assets.

- [x] **Step 2: Assign exact emotion metadata**

For action/crisis/dialogue rows, fill exact `emotion_id` and connected `makeup_rule`/`sound_rule`/`light_color_rule` where absent. Use matrix defaults; do not let `박진감` remain unmapped.

- [x] **Step 3: Write scene locks**

Write `scene-locks.json` for `S02-S03` Seoyeon+Zero protection and `S04` reaction alternation, using the schema in the spec.

- [x] **Step 4: Compile and lint EP02**

Run:
`CP2_EMOTION_ACTION=on python3 <worktree>/video-preproduction-skills/scripts/emotion_action_lint.py --project <EP02> --json`
and `direction_compile.py compile --project <EP02>`.
Expected: `EAL02/EAL03` reduced to zero where metadata can fix them; remaining `EAL01` fragmentation becomes the explicit rebuild list.

- [x] **Step 5: Produce rebuild plan artifact**

Write `qa/des92-ep02-rebuild-plan.json` listing:
- exact microcut chains requiring consolidation
- minimum replacement panels (`S02-C10`, `S02-C13`, `S03-C04`, `S03-C14`, `S04-C22` plus any new start/end panels)
- required emotion anchors for CHR-01/CHR-09/CHR-15
- gates that must be rerun before any paid generation

- [x] **Step 6: Do not run image/video/music generation**

Stop before external generation and report the exact next approval needed. If the user explicitly approves free/consented image generation later, continue with the panel rebuild and QA3 re-review.

---

## Execution completion log (2026-12-22)

- Tasks 1-6 implemented and committed through `fb4c70a`; Task 7 verification/documentation committed as `3a232ca`.
- Task 7 quick-gate caveat: the first quick gate was invalidated by host-wide `Resource temporarily unavailable` from unrelated ffmpeg work. A quiet-host rerun reached 15/17; remaining failures are pre-existing previs/V2V/orphan-script/plateforge areas after the DES-92 direction-contract drift was corrected. DES-92 therefore remains `draft`; see `docs/qa/2026-12-22-des92-emotion-action-acceptance-report.md`.
- Task 8 EP02 metadata pilot completed without paid generation. EP02 backup: `04_board/index.pre-des92-backup.csv` sha256 `c157cbf69cbb17b3c6e6bc431f9dafc766f5bb36f0d7c87367c0f223b92342f7`. Final board sha256 `526bafffddd69f8cd491508ac05234db68ed6b9174f1dc77f6c1d0476f53a561`.
- EP02 outcomes: exact `emotion_id` 96/96; `sound_rule`, `light_color_rule`, `makeup_rule` 96/96; `facs_subject_scope` human 29/mixed 19/nonhuman 48; strict emotion-action lint exit 0 with six intentional `EAL01` microcut-consolidation warnings plus one intentional `EAL06` reaction-ratio warning at `S04-C12`; compiled direction packet has exact emotion 96/96, physical-lock clauses on 27 relevant character rows, makeup clauses on 48 human/mixed rows, and neutral board-camera clauses on 48 nonhuman rows.
- EP02 rebuild preparation artifact: `/home/declan/Documents/Media_Studio/10_시리즈/myeonggyeong-12seal/s1/ep02/qa/des92-ep02-rebuild-plan.json` sha256 `de40e1d4c2b9821633576d49e20bfce76a7b040f8e627c1c7f210567c4b2d3c4`.
- EP02-pilot hardening committed as `e038843`: nonhuman subject-scope filtering, recurring emotion-anchor coverage, and `EAL06` reaction-ratio lint. Direction packet sha256 `a974a75e01d822b5a36110b2b06a05cc1380068805b77105e34cddf9315478c1`.
- QA3 probe (`qa/des92-emotional-truth-probe.json` sha256 `5148bb3af27e74cbb1e4aa1646065b828a7470b001abecbc84e600934fbcf843`): `qa/QA3-spec.json` sha256 `d580d44a9da9666e3b2b1995e110b0bcd2cc28bcb38b4f200edeecd568b37f44` records `emotional_truth: FAIL` and status `blocked`; four of five probed panels contradict the declared emotion/protection lock, so replacement and independent/human re-review are required before production use.
- EP02 rebuild-timing validation (`qa/des92-rebuild-timing-validation.json` sha256 `7c5d6f641c95b4c73f926efece1052e208717e57ea175510a8920b2a4321bbe9`): PASS, 0 errors, runtime unchanged, all 20 dialogue IDs preserved.
- Post-pilot hardening `02ce1f6`: `EAL06` reaction markers now match ASCII tokens on word boundaries so `CU` cannot be satisfied by `MCU`/`circuit`/`continuous`; verified RED→GREEN with two new fixtures. EP02 strict lint and direction packet hashes are unchanged.
- Paid image/video/music generation remains stopped. The next approval must explicitly cover replacement panel generation scope, refreshed credits, and whether legacy EP02 reference assets may be migrated/generated.

## Self-review notes

- Spec coverage: all four modules are represented: anchors (Task 3 + EP02 Task 8), FACS/ratchet (Tasks 1/2/4), attachment lock (Tasks 2/4/8), weave/gates (Tasks 4/5/6/8).
- EP02 full visual rebuild is intentionally gated after metadata/rebuild planning because external generation and human QA cannot be honestly completed by engine edits alone.
- Type consistency: `evaluate(project: Path) -> dict`, `load_scene_locks(project: Path) -> list[dict]`, `scene_lock_for_row(lock_rows,row) -> dict|None` are the only new cross-task interfaces.
