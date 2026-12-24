# DES-94 Production Emitter Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Make `scene_prompt_compile.py` emit production-compatible prompt packets for normal generation units without breaking DES-60 previs `PV-<cut>` packets or the QA4/GMF byte-pinning contract.

**Architecture:** Keep the scene-card compiled prompt as the host-facing submission bytes. Add a production bridge beside it: a compact QA VPR, production sidecar, reference plan, and batch packet entries that point at the exact compiled bytes. Previs rows are partitioned out of normal units and continue through the existing motion-bundle `_previs_gens` path until the long-term batch-only migration.

**Tech Stack:** Python 3.12+, pytest, `scene_prompt_compile.py`, `cp2.refplanner`/reference vocabulary, `prompt_lint`, `refplan_check`, `generation_manifest.py`.

**Spec:** `video-preproduction-skills/docs/design/94-scene-prompt-previs-production-integration.md`
**Completed prerequisite slice:** `docs/superpowers/plans/2026-12-24-des94-contract-foundation.md`

## Global Constraints

- No provider calls, uploads, credit spend, or external generation.
- Bare filesystem paths are not production references: every visual/voice reference emitted to production must resolve to a ledger-current `asset@vN` whose path and sha256 match the file bytes.
- The scene-card `.<model>.compiled.txt` bytes are the exact submission bytes. `generation_manifest` must freeze them unchanged through packet `compiled_txt`.
- `.md` in this bridge is the QA/audit VPR, not necessarily the final host dialect. This is required because production QA understands the B1-B8 sidecar contract.
- Do not falsely mark model facts as verified. If verified duration/aspect/mode caps are absent, the packet may be written for inspection but freeze must remain blocked as unverified.
- Do not silently drop a reference. Every omission needs a `dropped`, `model_native`, `text_anchor`, or `not_applicable` decision in refplan/panel plan.
- Do not list automatic `PV-<cut>` units in batch packets until `_previs_gens` synthesis is removed; the duplicate guard now hard-errors.

## Key Compatibility Findings

- `prompt_lint` is B-block based. A new scene-card prompt cannot be the QA VPR unless prompt lint gains a new profile. The lower-risk bridge is a compact B-block QA VPR plus the scene-card compiled submission bytes.
- `multishot_compact` reduces mandatory blocks to B1/B3/B5/B6/B7, but L1/L2/L5/L7/L8/L10/L25 still apply.
- L5 requires a registered project baseline (`fixed_block_baseline`) for independent evidence. The emitter can write `GEN-01.json`, but registration must remain the ledger-owning stage's explicit action.
- L8 forbids internal IDs in the QA prompt. Reference labels must be human-readable, unique, and must not contain IDs such as `CHR-01` or `D001`.
- L25 requires every structured sidecar reference sentence pair in B2. Use `cp2.references.render_reference_statements` rather than paraphrasing.
- RP7 requires canonical CHR/WRD sentences in the expected text block. Use exact pinned `## anchor` / `## prompt` text in B3.
- RP6 requires sidecar `references` and refplan reference elements to correspond exactly; generate both from one reference IR.
- `compile_state` converts only predecessor attachments (`prev_tail`, `prev_tail_video`, `prev_ref`) into `Clip.references`. Design assets remain frozen through refplan `elements` and `reference_assets`.

---

### Task 1: Generation-unit partition primitive

**Files:**
- Create: `video-preproduction-skills/scripts/scene_generation_units.py`
- Modify: `video-preproduction-skills/scripts/scene_prompt_compile.py`
- Test: `video-preproduction-skills/tests/test_scene_generation_units.py`
- Test: `video-preproduction-skills/tests/test_scene_prompt_compile.py`

**Interfaces:**
- `partition_units(rows) -> tuple[list[dict], list[str]]`
- Unit keys: `unit_id`, `kind` (`normal`/`previs`), `gen`, `cuts`, `previs_usage`

- [x] Write failing tests for: normal GEN grouping; `render_mode=previs_v2v` becoming one standalone `PV-<cut>` unit; every board cut exactly once; previs rows excluded from normal GEN prompts; missing/duplicate assignment errors.
- [x] Verify tests fail where the current compiler sends previs rows through normal prompt generation.
- [x] Implement `partition_units` and integrate it into `compile_project` without changing current boards that have no `render_mode`.
- [x] Run scene compiler tests.
- [x] Commit.

### Task 2: Ledger-backed reference IR

**Files:**
- Create: `video-preproduction-skills/scripts/scene_reference_ir.py`
- Modify: `video-preproduction-skills/scripts/scene_prompt_compile.py`
- Test: `video-preproduction-skills/tests/test_scene_reference_ir.py`

**Interfaces:**
- `build_reference_ir(root, clip, rows) -> tuple[list[dict], list[str], list[str]]` returning `(reference_ir, warnings, errors)`.
- Reference IR keys: `artifact`, `asset` (`artifact@vN`), `path`, `sha256`, `kind`, `role`, `label`, `imports`, `excludes`, `design`, `subject`, `slot_index`.

- [x] Write failing tests proving a bare `05_sheet/REF/*.png` file is not enough: missing ledger registration, superseded registration, path mismatch, and sha mismatch are compile errors.
- [x] Implement ledger-current resolution by registered path first and artifact id second, with ambiguity as an error.
- [x] Map CHR/WRD/LOC/PRP/panel references to controlled roles/imports/excludes.
- [x] Generate stable human-readable unique labels that never contain internal IDs.
- [x] Run focused tests.
- [x] Commit.

### Task 3: Compact QA VPR renderer

**Files:**
- Create: `video-preproduction-skills/scripts/scene_qa_vpr.py`
- Test: `video-preproduction-skills/tests/test_scene_qa_vpr.py`

**Interfaces:**
- `render_qa_vpr(clip, reference_ir, shots, dialogue) -> tuple[str, dict]` returning prompt text and B-block hash metadata.

- [x] Write failing golden tests for B1/B2/B3/B5/B6/B7/B8 structure.
- [x] B2 must contain exact `render_reference_statements` output for every visual reference.
- [x] B3 must contain exact pinned CHR `## anchor` and WRD `## prompt` text where those materials are references/text anchors.
- [x] B5 must quote exactly the screenplay-assigned dialogue once and must not contain internal IDs.
- [x] B7 must contain caption/text/watermark exclusions matching L7.
- [x] Implement the renderer using clip IR, never by reparsing the scene-card prompt.
- [x] Run focused tests.
- [x] Commit.

### Task 4: Production sidecar emitter

**Files:**
- Create: `video-preproduction-skills/scripts/scene_production_emit.py`
- Modify: `video-preproduction-skills/scripts/scene_prompt_compile.py`
- Test: `video-preproduction-skills/tests/test_scene_production_emit.py`

**Interfaces:**
- `build_sidecar(root, clip, reference_ir, qa_vpr, unit) -> dict`

- [x] Write failing tests for production keys: `block_markers`, `shots`, `references`, `voice_references`, `audio_path`, `generation_mode`, `target_model`, `target_host`, `prompt_card`, `duration_s`, `global_offset_s`, `fixed_block_hash`.
- [x] Sidecar shots/segments must cover `[0,duration_s]` exactly and carry dialogue IDs/speakers/onscreen booleans compatible with L1/L4.
- [x] Load real verified model facts from project model-facts when present; never fabricate verification.
- [x] Pin `screenplay` to ledger-current `SCR@vN` when dialogue exists; absence is a compile error for production emission.
- [x] Write baseline `GEN-01.json` content but do not register it in the ledger inside the compiler; report the required registration action.
- [x] Run focused tests.
- [x] Commit.

### Task 5: Refplan emitter from the same IR

**Files:**
- Modify: `video-preproduction-skills/scripts/scene_production_emit.py`
- Test: `video-preproduction-skills/tests/test_scene_production_emit.py`

**Interfaces:**
- `build_refplan(root, clip, reference_ir, rows, sidecar) -> dict`

- [x] Write failing tests for RP0 structural compliance: role vocabulary, nonempty imports/excludes, modality-specific slot indices, slot budget.
- [x] Every board material gets exactly one delivery decision: reference, text anchor, model native, or not applicable.
- [x] MUS rows are always `not_applicable` unless explicitly modeled as `music_rhythm_ref` with `bgm` excluded.
- [x] Panels get explicit `panel_plan` decisions; dropped panels carry reasons.
- [x] Sidecar references and refplan elements are generated from one IR and pass RP6 exactly.
- [x] Run `refplan_check.check_refplan` in the test with a real ledger fixture and require zero errors.
- [x] Commit.

### Task 6: Batch writer and stale replacement policy

**Files:**
- Modify: `video-preproduction-skills/scripts/scene_prompt_compile.py`
- Modify: `video-preproduction-skills/scripts/scene_production_emit.py`
- Test: `video-preproduction-skills/tests/test_scene_prompt_compile.py`
- Test: `video-preproduction-skills/tests/test_scene_production_emit.py`

- [x] Write failing tests for deterministic `06_prompt/batch.json` entries containing `gen`, `prompt`, `map`, `refplan`, `compiled_txt`, `payload_json` when present, `target_model`, `host`, and `prompt_card`.
- [x] Batch entries must use project-relative paths and exact scene-card compiled bytes.
- [x] Reject byte/hash mismatch before writing; never overwrite a compiled prompt after hashing.
- [x] Only after the complete replacement set is written may legacy same-unit artifacts be swept. `batch.json`, refplans, and foreign GEN artifacts remain protected.
- [x] Verify duplicate automatic previs GENs are not emitted into batch packets during the transitional `_previs_gens` phase.
- [x] Run focused tests.
- [x] Commit.

### Task 7: QA4/freeze acceptance fixture

**Files:**
- Test: `qa/test_des94_scene_emitter_freeze.py`

- [x] Build a real fixture project with ledger-current SCR/CHR/WRD/LOC/REF/model facts/baseline registration.
- [x] Run `scene_prompt_compile.compile_project`.
- [x] Run real `prompt_batch_check.check` and require no error/unverified findings that the emitter claims to own.
- [x] Run real `refplan_check.check_refplan` and require zero errors.
- [x] Run `generation_manifest.freeze_gmf` and `compile_state`; assert exact compiled sha, target model/host/card, reference assets, and clip order.
- [x] Include one normal GEN plus one previs cut and assert no duplicate PV packet.
- [x] Commit.

### Task 8: Migration decision gate

**Files:**
- Modify: `video-preproduction-skills/docs/design/94-scene-prompt-previs-production-integration.md`
- Modify: implementation plan checkboxes/status only after evidence exists.

- [x] Compare the acceptance fixture against existing `prompt_assemble` output for equivalent scenes.
- [x] Decide whether scene compiler becomes the default production writer for new projects or remains opt-in behind a scene-direction flag.
- [x] Record the decision and remaining migration work in DES-94.
- [x] Do not remove `prompt_assemble` in this slice.

## Explicit Non-Goals

- No Higgsfield live adapter implementation.
- No Newtake native Switch implementation.
- No direct consumer “put this trend video on my character” feature.
- No verified claim about video-reference semantics without host-specific evidence or pilot output.
- No removal of the legacy prompt assembler.


## Progress evidence

- Task 1: `205c7ff` — board previs rows become standalone `PV-<cut>` generation units.
- Task 2: `9de2d77` — references resolve only through ledger-current path/artifact/byte pins.
- Task 3: `eafb318` — compact QA VPR renderer emits auditable B1-B8 blocks.
- Task 4: `ddf7b81` — production sidecars preserve exact shot/segment/dialogue/model/baseline metadata.
- Task 5: `d9eddc5` — sidecar/refplan/voice-audio decisions come from one reference IR and satisfy the real RP checker.
- Task 6: `d36dd89` — deterministic batch writer writes replacement sets before sweeping stale same-unit artifacts.
- Task 7: `de909cc` — real QA4/freeze/compile-state acceptance fixture passes with `GEN-01` + `PV-S01-C03`.
- Task 7 hardening during migration comparison: `a7c3eb5` — visual reference selection cannot be shadowed by REF rights evidence, and QA VPR punctuation/space/end fields are regression-tested.
- Task 8 comparison evidence: `.superpowers/des94-task8-legacy-comparison.log`; reproducible gate: `qa/test_des94_migration_comparison.py`.
- Task 8 decision: scene compiler remains opt-in in this slice; `prompt_assemble` is not removed. Recorded in DES-94 §14.4.
