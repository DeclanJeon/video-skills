# DES-94 W17-W19 verification and fake-host E2E implementation plan

Date: 2026-12-25
Branch: `des94-scene-previs-integration`
Status: in_progress
Spec: `video-preproduction-skills/docs/design/94-scene-prompt-previs-production-integration.md` §6.2, §7.4, §10–§12, W17-W19, AT09-AT10

## Goal

Turn host/model video-reference capability into explicit data, prove that previs reference payload order and hashes survive into production preparation/host envelopes, and prove a mixed normal+previs batch can travel through freeze, prepare, fake submit, take acceptance, handoff, and post intake without any real provider call.

## Scope decision and routing ruling

This slice remains offline. No provider submission, upload, canvas write, credit spend, external generation, or Newtake/Higgsfield MCP operation is in scope.

Ruling carried forward into implementation: `verified=false` must never unlock guided `motion_reference` routing or live execution claims. For `source_edit`, however, a host capability row whose `video_reference_semantics` is `edit_source` and whose evidence is a direct vendor/catalog schema may compile offline production artifacts; the row still carries `verified=false` and must be surfaced as evidence rather than rewritten as a verified claim. This reconciles §7.2 (Genjutsu/Kling motion-control are edit-source examples) with §7.4 (local pilot evidence is still missing). Unknown guided semantics remain `unsupported_unverified`.

## Global constraints

- Host-specific capability rows are authoritative for previs caps and execution semantics. Model cards remain prompt-grammar and fallback catalog evidence, not the final host cap.
- Missing `(host,target_model)` capability rows, mismatched `prompt_card` bindings, unknown video semantics, missing reference caps, or unsupported bindings fail closed.
- `verified=true` may appear only for local test-double rows or rows backed by actual local pilot evidence. No external host row is promoted in this slice.
- Prompt bytes, reference order, asset sha256, and modality-local slot indices must not be rewritten by freeze, prepare, or executor conversion.
- Fake submission means a deterministic local test double consumes unsubmitted envelopes and supplies receipts/output bytes. It must not claim provider authenticity.

## Tasks

### Task 1 — W17 host capability schema, loader, and initial rows

Files:

- Create `references/host-capabilities.yaml`
- Create `scripts/host_capabilities.py`
- Test `tests/test_host_capabilities.py`

Steps:

1. Write failing tests requiring unique `(host,target_model)` rows, exact prompt-card binding consistency, enum/type validation, no placeholder values, and rejection of `verified=true` without `local_verified` evidence.
2. Implement the loader and YAML rows for at least:
   - `higgsfield/hf_mult_motion_control`
   - `higgsfield/hf_mult_motion_control_flash`
   - `newtake/seedance_2_6_flash`
   - `newtake/seedance_2_6` when exact host data exists, otherwise omit rather than invent
   - a clearly marked fake/test-double row if needed by the E2E harness
3. Include refs, duration policy, aspect, resolution, audio, cost, prompt limit, ordering semantics, prompt-card binding, evidence level, and verification status for every row.
4. Run focused tests and commit.

### Task 2 — W17 compile/freeze capability integration

Files:

- Modify `video-preproduction-skills/scripts/scene_prompt_compile.py`
- Modify `video-preproduction-skills/scripts/previs_v2v/gen_sidecar.py`
- Modify `scripts/generation_manifest.py` only if evidence propagation requires it
- Tests in `video-preproduction-skills/tests/test_scene_prompt_compile.py` and `qa/test_des94_previs_routing_freeze.py`

Steps:

1. Write failing tests proving compile rejects a missing host-capability row even when the model card has video/image slots.
2. Write failing tests proving host capability caps override model-card caps (both lower cap rejection and higher card cap not widening the host cap).
3. Write failing tests proving capability evidence is emitted into the canonical PV sidecar/provider params and freeze rejects tampered or missing evidence.
4. Implement the smallest integration: resolve `(bound_host,binding.target_model)`, validate usage/mode/semantics/caps/duration/resolution/aspect when known, emit exact evidence, and revalidate at the freeze bridge.
5. Run focused compile/freeze regressions and commit.

### Task 3 — W18 previs reference payload acceptance

Files:

- Modify `video-production-skills/production/bindings.py` if ordering enforcement is missing
- Create `qa/test_des94_previs_reference_payload_acceptance.py`
- Modify `qa/test_des94_scene_emitter_freeze.py` fixture only if a costume reference is needed

Steps:

1. Write failing acceptance tests proving plate is video slot 1 and identity/costume/location image references appear in exact bundle order with matching asset sha256 in refplan uploads, production clip assets, Prepared bindings, and host envelope reference/media ids.
2. Write a failing test proving out-of-order previs bindings are rejected at prepare time rather than merely reordered or accepted silently.
3. Implement the narrow ordering guard for previs packets: design-asset binding order must exactly match the frozen clip asset order; do not infer host semantics.
4. Run W18 acceptance plus production bindings/executor tests and commit.

### Task 4 — W19 mixed normal+previs fake-host E2E

Files:

- Create `qa/test_des94_mixed_fake_host_e2e.py`
- Modify production/test helpers only when reuse of existing helpers is impossible

Steps:

1. Write a failing E2E test using the real DES-94 fixture: normal `GEN-01` covers two board cuts and `PV-S01-C03` is the standalone previs unit.
2. Drive the real path through QA4/freeze/compile-state, then prepare each clip with explicit per-unit capabilities and approvals.
3. Convert each Prepared packet with `prepare_host_call`; a deterministic fake host harness consumes the unsubmitted envelopes and returns matching request-hash receipts plus locally generated output bytes.
4. Reserve/observe attempts, accept real probed takes, pass join/flow review, build production handoff, and load post intake.
5. Assert clip order, attempt ids, output provenance, previs provider params, and post-intake source order. Assert no external command/provider adapter is invoked.
6. Implement only the missing production/test-seam behavior exposed by the failure; do not add real submit.
7. Run focused E2E and production regressions and commit.

### Task 5 — final validation, review, and records

- Run focused DES-94 tests, production pytest, pyright, compile checks, design-doc status check, and diff whitespace check.
- Record any plan rulings in the ledger/plan.
- Commit final validation/doc updates.
- Capture second-brain session and reusable lessons.

## Acceptance mapping

- AT09: host executor payload prompt sha256 and reference order exactly match Prepared packets.
- AT10: mixed fake-host E2E reaches attempt→take→selection→handoff→post intake.
- W17: host-specific capability table exists and is consumed by compile/freeze evidence validation.
- W18: plate-first reference payload acceptance is proven end-to-end through host envelope conversion.
