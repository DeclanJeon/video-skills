# DES-94 Previs Prompt/Model Routing Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make previs generation units compile deterministic, auditable prompt/reference contracts for `source_edit` and explicitly block unsupported or unverified guided routes instead of silently falling back.

**Architecture:** Keep routing data in DES-93 model-card families, keep prompt construction in a pure renderer, derive plate/reference facts from the QA4-clean motion bundle and ledger, then let `scene_prompt_compile` emit canonical `06_prompt/PV-<cut>` artifacts plus byte-identical DES-60 compatibility copies. `batch.json` continues to omit automatic `PV-<cut>` packets during the M1 compatibility phase while `generation_manifest` synthesizes them from the bundle path.

**Tech Stack:** Python 3.12+, pytest, YAML model-card families, `previs_v2v.bundle`, `scene_reference_ir`, `scene_production_emit`, `generation_manifest`.

**Spec:** `video-preproduction-skills/docs/design/94-scene-prompt-previs-production-integration.md` §7–§14.4, especially W06–W11 and M1 migration.

## Global Constraints

- No provider calls, uploads, credit spend, or external generation.
- Do not mark video-reference semantics as verified without host-specific evidence. `verified: false` data may guide explicit blocking but must not be treated as proof of support.
- Every production visual/video reference must resolve to ledger-current `asset@vN` bytes with matching sha256.
- A previs unit must have exactly one plate video reference with role `camera_motion` in video slot 1.
- Plate `imports` are exactly `['camera_motion', 'composition', 'pose', 'action']`; plate `excludes` are exactly `['identity', 'face', 'costume', 'color', 'lighting', 'background', 'material', 'text']`.
- `previs_usage` is exactly `source_edit` or `motion_reference`; normal units do not carry it.
- `batch.json` must not contain automatic `PV-<cut>` packets while `generation_manifest._previs_gens` synthesis remains active.
- Compatibility copies under `04_board/previs/<cut>/gen-map.json` and `gen-refplan.json` must be byte-identical to canonical `06_prompt/PV-<cut>.map.json` and `.refplan.json` when both exist.
- No silent degradation: if a selected model cannot accept video references or its guided video-reference semantics are unknown/unverified, compile/freeze must report unsupported instead of using camera text fallback.

## Review Focus

- Bundle inputs with no `colour_key`: existing projects must remain valid, but guided prompts must omit colour-key sentences rather than inventing mappings.
- Duplicate or unmappable `color_rgba` values: block the colour key instead of reusing ambiguous colour names.
- A bundle whose prompt was written before the new edit writer: scene compile must not rewrite the QA4-frozen bundle prompt; it may use it as evidence but emits its own canonical compiled bytes.
- Models with `video_references` capacity but unknown semantics: report `unsupported_unverified`, never `supported`.
- Previs cuts whose dialogue spans normal units: v1 keeps `cut_audio_path=separate` and does not instruct generation audio to speak the line.

---

### Task 1: Family previs/edit prompt profile data

**Files:**
- Modify: `references/model-cards/families.yaml`
- Modify: `scripts/model_cards.py`
- Test: `video-preproduction-skills/tests/test_scene_previs_profiles.py`

**Interfaces:**
- Produces: family keys `previs_profile` and `edit_prompt_profile` loaded by `mc.load_families()`.
- `previs_profile` keys: `video_tag`, `image_tag_style`, `camera_text_policy`, `needs_colour_key`, `forbidden_words`, `blockout_negative_required`, `video_reference_semantics`, `verified`.
- `edit_prompt_profile` keys: `video_tag`, `image_tag_style`, `short_form`, `source_semantics`, `verified`.

- [ ] Write failing tests that require `previs_profile` on `seedance25`, `magi`, `muse`, `happy_wan`, `wan3`, `kling3` and `kling4x`; require `edit_prompt_profile` on `edit`; reject unknown `camera_text_policy` values and any `verified: true` entries.
- [ ] Run the tests and verify they fail because the profile keys/schema validation are absent.
- [ ] Implement schema validation in `model_cards.load_families()` and add the YAML data. Use these policies: seedance25=`concise`, magi/muse=`omit_when_video_ref`, happy_wan/wan3=`concise`, kling3/kling4x=`concise`; all guided profiles use `video_reference_semantics: guided_reference` and `verified: false`; edit uses `source_semantics: edit_source`, `short_form: false`, `verified: false`.
- [ ] Run focused tests and existing model-card/scene compiler tests.
- [ ] Commit.

### Task 2: Pure guided/edit previs prompt renderer

**Files:**
- Create: `video-preproduction-skills/scripts/scene_previs_prompt.py`
- Test: `video-preproduction-skills/tests/test_scene_previs_prompt.py`

**Interfaces:**
- `colour_name(rgba: list[float] | tuple[float, ...]) -> str | None`
- `normalize_colour_key(raw: object) -> tuple[list[dict], list[str]]` returning entries `{subject, colour, shape, tag}` or errors.
- `render_guided_previs_block(profile: dict, *, video_tag: str, colour_key: list[dict]) -> str`
- `render_edit_prompt(profile: dict, *, video_tag: str, image_refs: list[dict], beats: list[str], setting: str = '', performance: str = '', short: bool = False) -> str`
- `image_refs` entries use `tag`, `label`, `role`, `imports`, `excludes`.

- [ ] Write failing golden tests for the full edit prompt: exact section order `TASK`, `ACTIVE REFERENCES`, `SOURCE VIDEO`, `BEAT GUIDE`, `SETTING`, `EXPRESSION / PERFORMANCE`, `AUDIO`; exact preservation of `<<<video_1>>>`; inclusion of single-role reference sentences; no new music/dialogue instruction.
- [ ] Write failing tests for the short edit form retaining the four required invariants: source-follow sentence, no blockout-copy sentence, image single-role assignments, no added people/objects.
- [ ] Write failing tests for guided block: camera position/movement/lens/timing/placement/facing/subject-motion sentence, `do not copy how it looks`, colour-key sentences when entries exist, blockout-leak negative when required.
- [ ] Write failing tests for colour mapping: red/blue/green/yellow/magenta/cyan/orange/white/black nearest-color mapping, duplicate colour rejection, unknown colour rejection, more than nine entries rejection.
- [ ] Run tests and verify module absence/colour failures.
- [ ] Implement the pure renderer with deterministic text and no filesystem/provider access.
- [ ] Run focused tests and scene test subset.
- [ ] Commit.

### Task 3: Colour-key persistence through bundle evidence

**Files:**
- Modify: `video-preproduction-skills/scripts/scene_previs_prompt.py` if needed
- Modify: `video-preproduction-skills/scripts/previs_v2v/bundle.py`
- Test: `video-preproduction-skills/tests/test_previs_bundle.py`
- Test: `video-preproduction-skills/tests/test_scene_previs_prompt.py`

**Interfaces:**
- `colour_key_from_spec(spec: dict) -> tuple[list[dict], list[str]]`
- Bundle key `colour_key`: list of `{subject, colour, shape, rgba}`; absent when the spec has no coloured subjects.

- [ ] Write failing tests proving `build_bundle` copies a spec subject `color_rgba` into `motion-bundle.json` as a named colour key and preserves subject ids such as `CHR-01`.
- [ ] Write failing tests proving duplicate/unmapped colours produce a bundle finding rather than silently reusing a colour.
- [ ] Write a failing test that `check_bundle` rejects a bundle whose persisted `colour_key` no longer matches the current spec colours.
- [ ] Implement spec extraction, palette assignment validation, bundle persistence and check validation. Keep old bundles without `colour_key` valid.
- [ ] Run focused previs bundle tests.
- [ ] Commit.

### Task 4: Previs plate/reference IR loader

**Files:**
- Modify: `video-preproduction-skills/scripts/scene_reference_ir.py`
- Test: `video-preproduction-skills/tests/test_scene_reference_ir.py`
- Test: `video-preproduction-skills/tests/test_scene_production_emit.py`

**Interfaces:**
- `PLATE_CONTRACT` with the exact imports/excludes in Global Constraints.
- `build_previs_reference_ir(root: Path, cut: str, rows: list[dict]) -> tuple[list[dict], list[str], list[str], dict]`
- Returns `(reference_ir, warnings, errors, evidence)` where evidence has `bundle_path`, `plate_meta`, `colour_key`, `duration_s`, `motion_class`, `previs_bundle`.

- [ ] Write failing tests proving a QA4-clean motion bundle yields video slot 1 plate plus image references in bundle order, with exact plate imports/excludes and ledger-current asset pins.
- [ ] Write failing tests for missing bundle, failed BN checks, plate sha mismatch, non-current visual reference and absent plate registration.
- [ ] Write failing tests proving reference slot indices are modality-local: plate video slot 1 and first image slot 1.
- [ ] Write failing tests proving `colour_key` survives into evidence and visual reference entries gain `colour_key_subject` only when their `subject` matches a key.
- [ ] Implement loader by reusing ledger/sha resolution logic; do not reimplement ledger parsing loosely.
- [ ] Run focused tests.
- [ ] Commit.

### Task 5: Scene compiler emits canonical PV artifacts

**Files:**
- Modify: `video-preproduction-skills/scripts/scene_prompt_compile.py`
- Modify: `video-preproduction-skills/scripts/scene_production_emit.py` only if sidecar needs explicit `previs_usage` preservation
- Modify: `video-preproduction-skills/scripts/previs_v2v/gen_sidecar.py` only for byte-compatibility reads, not for a second writer implementation
- Test: `video-preproduction-skills/tests/test_scene_prompt_compile.py`
- Test: `video-preproduction-skills/tests/test_scene_production_emit.py`

**Interfaces:**
- `compile_previs_unit(root, unit, direction, families, host) -> tuple[dict | None, list[str], list[str]]` returning `(clip, warnings, errors)`.
- PV clip keys mirror normal clips plus `previs_usage`, `previs_bundle`, `colour_key`, `duration_s` from plate evidence.

- [ ] Write failing tests proving a board `render_mode=previs_v2v` row with `previs_usage=source_edit`, model `hf_mult_motion_control`, and a QA4-clean fixture emits `06_prompt/PV-<cut>.md`, `.<model>.compiled.txt`, `.map.json`, `.refplan.json`.
- [ ] Write failing tests proving canonical map/refplan bytes are copied byte-identically to `04_board/previs/<cut>/gen-map.json` and `gen-refplan.json` for M1 compatibility.
- [ ] Write failing tests proving `batch.json` still contains no `PV-<cut>` packet while `_previs_gens` synthesis is active.
- [ ] Write failing tests proving sidecar has `generation_mode=video_edit`, `previs_usage=source_edit`, `previs_bundle=<project-relative bundle path>`, exact plate reference ordering, and `audio_path=separate`.
- [ ] Write failing golden tests proving `source_edit` uses the edit prompt, not the full hard-cut scene prompt, and includes `<<<video_1>>>` plus colour-key sentences when present.
- [ ] Implement compile path. Use the QA4 bundle as evidence; do not rewrite `v2v_prompt.txt` or mutate the bundle.
- [ ] Run focused tests plus existing DES-94 scene emitter tests.
- [ ] Commit.

### Task 6: Unsupported routing and QA4/freeze acceptance

**Files:**
- Modify: `video-preproduction-skills/scripts/scene_prompt_compile.py`
- Modify: `scripts/generation_manifest.py` only if freeze does not already surface incompatibility clearly
- Test: `video-preproduction-skills/tests/test_scene_prompt_compile.py`
- Test: `qa/test_des94_scene_emitter_freeze.py`
- Test: `qa/test_des94_previs_routing_freeze.py`

**Interfaces:**
- Compile errors use stable prefixes `unsupported_no_video` or `unsupported_unverified`.
- Acceptance result keeps `GEN-01` before `PV-<cut>` and exact compiled/model/host/prompt-card bindings.

- [ ] Write failing tests proving a previs unit assigned to a card with no `video_references` role fails with `unsupported_no_video` and writes no output files.
- [ ] Write failing tests proving `previs_usage=motion_reference` on a profile with `verified: false` fails with `unsupported_unverified` rather than silently compiling guided generation.
- [ ] Write failing tests proving `source_edit` on a non-edit family fails with a stable unsupported error even when video slots exist.
- [ ] Extend the real acceptance fixture to use a source-edit model for the previs row, compile canonical PV artifacts, run real bundle/RP/GMF freeze/compile-state, and assert `previs_usage` reaches provider params.
- [ ] Implement the smallest routing validation needed; do not add fallback generation.
- [ ] Run focused QA tests and broader scene/previs regressions.
- [ ] Commit.

## Explicit Non-Goals

- No live Higgsfield, Newtake, Dreamina or gflow submission.
- No verified host-specific capability claims.
- No removal of `generation_manifest._previs_gens` synthesis in this slice.
- No automatic reuse of completed previs output.
- No direct consumer trend-video motion-transfer route.
