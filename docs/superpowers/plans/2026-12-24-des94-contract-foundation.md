# DES-94 Contract Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Protect the existing production contract while adding the first DES-94 bridge primitives: stale-artifact safety, secret scrubbing, previs mode metadata, per-unit model binding propagation, and duplicate PV guards.

**Architecture:** Keep the current DES-93 scene compiler and DES-60 previs path in place. This slice does **not** yet replace the legacy prompt assembler or implement the full production emitter. It hardens the seams those later tasks depend on, using small backward-compatible schema additions and regression tests.

**Tech Stack:** Python 3.12+, pytest, existing `video-preproduction-skills`, `video-production-skills`, `scripts/generation_manifest.py` contracts.

**Spec:** `video-preproduction-skills/docs/design/94-scene-prompt-previs-production-integration.md`

## Global Constraints

- Do not overwrite or revert unrelated dirty files in the main checkout: `references/jimuvi-qa-cycles-hope-2026-12-23.md`, `references/korean-movie-review-playbook.md`, `scripts/review_mode.py`, `scripts/review_phrase_cut.py`.
- No provider calls, uploads, credit spend, or external generation.
- Production byte contracts stay hash-pinned; no silent fallback when a previs plate cannot be attached.
- `previs_usage` values introduced here: `source_edit` for the current DES-60 edit-style path; `motion_reference` is reserved for later guided generation.
- New optional JSON fields must be backward-compatible with existing frozen manifests and clips.
- Follow TDD: write the failing test first, watch it fail, implement the minimal code, then watch it pass.

## Review Focus

- A legacy `VPR-01.refplan.json` must not be moved to `_stale` by a compiler that cannot replace it.
- Secret-like keys nested inside tuples must be redacted before adapter stdout/stderr is persisted.
- A previs clip must retain plate bytes as `camera_motion` while excluding proxy color/lighting/background/material/text.
- A batch packet with an explicit per-GEN `compiled_txt` must not be recompiled into a different byte sequence.
- A batch that already contains `PV-<cut>` plus the automatic `_previs_gens` path must fail rather than freeze duplicate GEN ids.

---

### Task 1: Preserve production refplans during scene-compiler stale sweeps

**Files:**
- Modify: `video-preproduction-skills/scripts/scene_prompt_compile.py`
- Test: `video-preproduction-skills/tests/test_scene_prompt_compile.py`

**Interfaces:**
- Consumes: existing `compile_project(root)` and `write_outputs(root, clips)`.
- Produces: no new public interface; behavioral contract only.

- [x] **Step 1: Write the failing test**

Add a test that creates `06_prompt/VPR-01.refplan.json` before `spc.compile_project(root)` and asserts the file is still present afterward with unchanged bytes.

- [x] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH=video-preproduction-skills/scripts pytest -q video-preproduction-skills/tests/test_scene_prompt_compile.py -k refplan`
Expected: FAIL because the refplan is moved to `06_prompt/_stale/`.

- [x] **Step 3: Implement the minimal stale-sweep guard in `scene_prompt_compile.py`**

Keep production-only artifacts the compiler cannot replace (at least `*.refplan.json` and `batch.json`) out of the stale sweep while continuing to move legacy payload artifacts as before.

- [x] **Step 4: Run tests to verify they pass**

Run: `PYTHONPATH=video-preproduction-skills/scripts pytest -q video-preproduction-skills/tests/test_scene_prompt_compile.py`
Expected: PASS.

- [x] **Step 5: Commit**

```bash
git add video-preproduction-skills/scripts/scene_prompt_compile.py video-preproduction-skills/tests/test_scene_prompt_compile.py
git commit -m "fix(des-94): preserve production refplans in scene compiler sweeps"
```

### Task 2: Redact secret-like values nested in tuples

**Files:**
- Modify: `video-preproduction-skills/scripts/previs_v2v/motion_transfer.py`
- Test: `video-preproduction-skills/tests/test_previs_adapter_contract.py`

**Interfaces:**
- Consumes: existing `scrub(value)` used by host adapters.
- Produces: same `scrub(value)` API, with tuple recursion.

- [x] **Step 1: Write the failing test**

Add a direct test: `scrub({'cmd': ({'token': 'LEAKED'},)})` must not contain `LEAKED` in its JSON serialization and must contain `[redacted]`.

- [x] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH=video-preproduction-skills/scripts pytest -q video-preproduction-skills/tests/test_previs_adapter_contract.py -k scrub`
Expected: FAIL because tuple values are returned unchanged.

- [x] **Step 3: Implement tuple recursion in `scrub`**

Treat tuples like lists while preserving tuple type where practical.

- [x] **Step 4: Run tests to verify they pass**

Run: `PYTHONPATH=video-preproduction-skills/scripts pytest -q video-preproduction-skills/tests/test_previs_adapter_contract.py`
Expected: PASS.

- [x] **Step 5: Commit**

```bash
git add video-preproduction-skills/scripts/previs_v2v/motion_transfer.py video-preproduction-skills/tests/test_previs_adapter_contract.py
git commit -m "fix(des-94): redact secrets nested in adapter tuples"
```

### Task 3: Expand previs plate exclusions and propagate previs usage metadata

**Files:**
- Modify: `video-preproduction-skills/scripts/previs_v2v/gen_sidecar.py`
- Modify: `scripts/generation_manifest.py`
- Test: `qa/test_previs_pv_gen.py`

**Interfaces:**
- Consumes: existing `gen_sidecar.build(project, cut)` and `compile_state(project)`.
- Produces: sidecar fields `previs_usage: "source_edit"`; provider params keys `previs_usage`, and when present `target_model`, `host`, `prompt_card`.

- [x] **Step 1: Write failing tests**

Extend `test_sidecar_describes_plate_as_camera_motion_reference` or add a focused test asserting:
- plate imports include `camera_motion`, `composition`, `pose`, `action`
- plate excludes include `identity`, `face`, `costume`, `color`, `lighting`, `background`, `material`, `text`
- sidecar `previs_usage == "source_edit"`
- compiled clip provider params include `generation_mode`, `previs_bundle`, and `previs_usage`

- [x] **Step 2: Run tests to verify they fail**

Run: `pytest -q qa/test_previs_pv_gen.py -k 'sidecar_describes or freeze_adds_pv_gen'`
Expected: FAIL on missing expanded excludes / `previs_usage`.

- [x] **Step 3: Implement metadata emission and propagation**

Update `gen_sidecar.py` plate import/exclude constants and sidecar field. Update `compile_state` so previs metadata is copied into `Clip.provider_params` without changing hash behavior for non-previs clips.

- [x] **Step 4: Run tests to verify they pass**

Run: `pytest -q qa/test_previs_pv_gen.py`
Expected: PASS.

- [x] **Step 5: Commit**

```bash
git add video-preproduction-skills/scripts/previs_v2v/gen_sidecar.py scripts/generation_manifest.py qa/test_previs_pv_gen.py
git commit -m "feat(des-94): carry previs usage through production clips"
```

### Task 4: Honor per-packet model/compiled inputs and reject duplicate PV GENs

**Files:**
- Modify: `scripts/generation_manifest.py`
- Modify: `video-production-skills/production/gmf.py`
- Test: `qa/test_generation_manifest.py`
- Test: `qa/test_previs_pv_gen.py`

**Interfaces:**
- Consumes: batch packet optional fields `compiled_txt`, `target_model`, `host`, `prompt_card`.
- Produces: optional `GmfGen.host` and `GmfGen.prompt_card`; `Clip.provider_params` model/host/card keys when frozen.

- [x] **Step 1: Write failing tests**

Add tests asserting:
- a packet with explicit `compiled_txt` freezes those exact bytes instead of recompiling them
- packet `target_model`, `host`, and `prompt_card` appear on the frozen GEN and compiled clip provider params
- if a batch packet is already `PV-<cut>` for a board previs cut, freeze raises a duplicate GEN error instead of writing two entries

- [x] **Step 2: Run tests to verify they fail**

Run: `pytest -q qa/test_generation_manifest.py qa/test_previs_pv_gen.py -k 'compiled or duplicate or freeze_adds_pv_gen'`
Expected: FAIL on current recompilation/missing fields/duplicate acceptance.

- [x] **Step 3: Implement backward-compatible fields and guards**

Add optional `host`/`prompt_card` to `GmfGen`; honor explicit packet fields; propagate frozen identity fields in `compile_state`; reject duplicate GEN ids after merging automatic previs GENs.

- [x] **Step 4: Run tests to verify they pass**

Run: `pytest -q qa/test_generation_manifest.py qa/test_previs_pv_gen.py`
Expected: PASS.

- [x] **Step 5: Commit**

```bash
git add scripts/generation_manifest.py video-production-skills/production/gmf.py qa/test_generation_manifest.py qa/test_previs_pv_gen.py
git commit -m "feat(des-94): freeze per-unit model bindings exactly"
```

### Task 5: Remove the production.py/package import shadowing failure

**Files:**
- Modify: `video-production-skills/scripts/production.py`
- Test: `qa/test_w14_repairs.py` or a new focused qa test file

**Interfaces:**
- Consumes: existing operator CLI path `video-production-skills/scripts/production.py`.
- Produces: same CLI behavior; importing `production` with `video-production-skills/scripts` on `PYTHONPATH` resolves the package, not the shim file.

- [x] **Step 1: Write the failing test**

Add a subprocess test with `PYTHONPATH=<repo>/video-production-skills/scripts` running `python -c "import production; import production.cli; print(production.__file__)"` and asserting success plus a path inside `video-production-skills/production/__init__.py`.

- [x] **Step 2: Run test to verify it fails**

Run: `pytest -q qa/test_w14_repairs.py -k production_import`
Expected: FAIL with `'production' is not a package`.

- [x] **Step 3: Implement the shim bootstrap**

In `scripts/production.py`, remove the shim's own directory from `sys.path` when it was imported as `production`, insert the package parent, clear the partially initialized shim module from `sys.modules`, then import `production.cli`.

- [x] **Step 4: Run tests to verify they pass**

Run: `pytest -q qa/test_w14_repairs.py -k production_import`
Expected: PASS. Also run `python3 video-production-skills/scripts/production.py --help` and expect the normal CLI help.

- [x] **Step 5: Commit**

```bash
git add video-production-skills/scripts/production.py qa/test_w14_repairs.py
git commit -m "fix(des-94): resolve production package over CLI shim shadowing"
```

### Task 6: Final verification slice

**Files:**
- Modify: only fixes required by failures found during verification.

- [x] **Step 1: Run focused regression suite**

Run:
```bash
PYTHONPATH=video-preproduction-skills/scripts pytest -q \
  video-preproduction-skills/tests/test_scene_prompt_compile.py \
  video-preproduction-skills/tests/test_previs_adapter_contract.py
pytest -q qa/test_generation_manifest.py qa/test_previs_pv_gen.py qa/test_w14_repairs.py
```
Expected: PASS.

- [x] **Step 2: Run design status check**

Run: `python3 scripts/design_doc_status_check.py check`
Expected: `OK: 0 error(s)`.

- [x] **Step 3: Run quick gate**

Run: `python3 qa/run_gates.py --quick`
Expected: PASS or report pre-existing failures by name.

- [x] **Step 4: Commit any verification fixes**

Use a focused commit message only if files changed.


## Verification record (2026-12-24)

- Focused scene/previs adapter regression: 28 passed.
- Focused manifest/previs/W14 regression: 34 passed.
- Broader touched-area regression: 68 passed.
- `python3 scripts/design_doc_status_check.py check`: OK, 0 errors, legacy_unrecorded=0.
- `python3 qa/run_gates.py --quick`: 14/17 passed. Failed gates: `pre-pytest`, `root-pytest`, `render-evidence`.
- The failure names match the pre-change baseline exactly. No new failure was introduced by this slice:
  - pre-pytest: four previs tests expect `ok`/`FAIL` but receive `BLOCKED` under the current credit/host gate environment.
  - root-pytest: orphan root scripts (`decision_backends.py`, `decision_classify.py`, `suggest_with_decisions.py`); expired Kling profile TTL; missing vendored `plateforge` binary.
  - render-evidence: `expired: effectcraft`.
- Passing gate evidence includes prod pytest 283 passed/1 skipped, basedpyright prod/post 0 errors, genre KB 46 passed, routing/caption/package/prompt-card/md-link/source-registry/catalog/gdk checks.
