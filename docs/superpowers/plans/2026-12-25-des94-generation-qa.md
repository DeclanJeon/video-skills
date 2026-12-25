# DES-94 Generation QA Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement DES-94 W20 so a previs-generated take cannot enter production acceptance without a bound post-generation QA checklist covering probe/duration, camera comparison, identity/reference review, blockout-leak review, and human visual evidence.

**Architecture:** Keep production as the enforcement boundary. Add an immutable `previs-generation-qa/1` report contract to production models, validate that report inside `accept_take`, and put media measurement/report construction in the repository-level bridge script `scripts/previs_generation_qa.py` because that bridge may use preproduction `camera_match` while the production package remains standalone. The builder is offline only: it probes local bytes, writes comparison evidence and JSON, and never submits or mutates production state.

**Tech Stack:** Python 3, Pydantic production contracts, pytest, ffmpeg/ffprobe, OpenCV through existing `previs_v2v.camera_match`.

**Spec:** `video-preproduction-skills/docs/design/94-scene-prompt-previs-production-integration.md` §13.3 and W20.
**Status:** completed

## Global Constraints

- No real provider submission, upload, credit spend, canvas write, or live host verification.
- Automatic camera metrics are auxiliary evidence, never a standalone semantic PASS.
- Human visual evidence is mandatory for previs acceptance in this implementation.
- Production must remain usable without importing `video-preproduction-skills`; cross-stack measurement lives in root `scripts/`.
- Existing legacy/non-previs production clips must keep the same acceptance behavior.
- Work only in this worktree/branch and commit task-sized validated units.

## Review Focus

- Fixture plate bytes are currently fake text in DES-94 tests; camera/probe QA must use real decodable video bytes.
- `Review` JSON can report PASS, so the report must be hash-bound to real files and exact prepared/take identity.
- Role-specific checks must follow actual prepared bindings rather than a fixed checklist.
- A report written for one take/attempt/plate must not validate another take/attempt/plate.
- `REVIEW` visual verdicts must not be accepted as final acceptance evidence.

---

### Task 1: Production previs QA report schema and validator

**Files:**
- Modify: `video-production-skills/production/models.py`
- Create: `video-production-skills/production/previs_qa.py`
- Test: `video-production-skills/tests/test_previs_qa.py`

**Interfaces:**
- Produces:
  - `PrevisQAReport` Pydantic model with format `previs-generation-qa/1`.
  - `Review.previs_qa: Pin | None = None`.
  - `required_visual_checks(bindings: tuple[Binding, ...]) -> frozenset[str]`.
  - `load_previs_qa_report(root: Path, pin: Pin) -> PrevisQAReport`.
  - `validate_previs_qa_report(root: Path, report: PrevisQAReport, *, clip: Clip, take: Take, review: Review, prepared: Prepared) -> None`.

- [x] **Step 1: Write failing schema/validator tests**

Pin these exact behaviors:
- report parses only with `format == "previs-generation-qa/1"`;
- required checks always include `camera_motion` and `no_blockout_leak`;
- `identity_ref`, `costume_ref`, `location_ref`/`set_ref`, and `prop_state` bindings add `identity`, `costume`, `location`, and `props` respectively;
- clip/take/attempt/prepared hash mismatches raise `ContractError("previs_qa", ...)`;
- missing/False required visual checks are rejected for accepted reviews;
- `visual_verdict == "REVIEW"` is rejected for final acceptance.

- [x] **Step 2: Run tests and verify they fail**

Run:
```bash
cd video-production-skills && python3 -m pytest -q tests/test_previs_qa.py
```
Expected: import/model/function missing failures.

- [x] **Step 3: Implement schema and validator**

In `models.py`, add `PrevisQAReport` with fields: `format`, `clip_id`, `take_id`, `prepared_request_hash`, `take_asset_sha256`, `plate_asset_sha256`, `duration_s`, `probe`, `camera`, `comparison`, `visual_verdict`, `visual_evidence`, `visual_checks`; add optional `Review.previs_qa`.

In `previs_qa.py`, implement exact identity binding, report pin/file verification through `verified_file`, probe equality with `probe_media`, comparison/visual evidence file verification, exact required-key validation, and verdict/check consistency.

- [x] **Step 4: Run tests and verify they pass**

Run the same pytest command. Expected: PASS.

- [x] **Step 5: Commit**

```bash
git add video-production-skills/production/models.py video-production-skills/production/previs_qa.py video-production-skills/tests/test_previs_qa.py
git commit -m "feat(des-94): add previs QA report contract"
```

### Task 2: Offline QA report builder

**Files:**
- Create: `scripts/previs_generation_qa.py`
- Modify: `qa/test_des94_scene_emitter_freeze.py` fixture plate creation
- Test: `qa/test_des94_previs_generation_qa.py`

**Interfaces:**
- Consumes: `Prepared`, `Take`, `required_visual_checks` from Task 1.
- Produces:
  - `build_previs_qa_report(root: Path, prepared: Prepared, take: Take, *, out_path: Path, comparison_path: Path, visual_verdict: str, visual_checks: dict[str, bool], visual_evidence: Pin | None = None, parallax: bool = False) -> Pin`
  - CLI JSON-file entry point for the same builder.

- [x] **Step 1: Write failing builder tests**

Use a small real ffmpeg plate and output video. Assert:
- output report pin is returned and report JSON parses as `PrevisQAReport`;
- camera section contains metrics and a status in `auto_pass|REVIEW|auto_na`;
- comparison PNG exists, is hash-bound, and can be reused as visual evidence;
- a non-video plate raises `ContractError`/report-builder failure instead of writing a report;
- missing role-based visual checks are rejected before writing.

- [x] **Step 2: Run tests and verify they fail**

Run with DES-94 PYTHONPATH. Expected: module missing.

- [x] **Step 3: Implement the builder**

Resolve exactly one `camera_motion` video binding from `prepared.bindings`; verify plate bytes through `verified_file`; probe the take; run `camera_match.compare/judge/side_by_side`; write deterministic JSON; default visual evidence to the comparison pin; add a small CLI that accepts `--prepared`, `--take`, `--out`, `--comparison`, `--visual-verdict`, repeated `--visual-check name=true|false`, optional `--visual-evidence`, and `--parallax`.

- [x] **Step 4: Make DES-94 fixture plate real video**

Replace the fake `b"plate bytes des94"` plate fixture with a tiny ffmpeg-generated decodable MP4 before ledger registration. Keep costume/panel fixtures unchanged.

- [x] **Step 5: Run tests and verify they pass**

Run the new QA test plus existing DES-94 freeze/routing/payload tests. Expected: PASS.

- [x] **Step 6: Commit**

```bash
git add scripts/previs_generation_qa.py qa/test_des94_previs_generation_qa.py qa/test_des94_scene_emitter_freeze.py
git commit -m "feat(des-94): build offline previs QA reports"
```

### Task 3: Enforce previs QA at production acceptance

**Files:**
- Modify: `video-production-skills/production/quality.py`
- Modify: `qa/test_des94_mixed_fake_host_e2e.py`
- Test: `video-production-skills/tests/test_previs_qa.py`, `qa/test_des94_previs_generation_qa.py`

**Interfaces:**
- Consumes: Task 1 validator and Task 2 builder.
- Produces: `accept_take` rejects previs clips without a valid `review.previs_qa` pin.

- [x] **Step 1: Write failing acceptance-enforcement tests**

Pin:
- a clip with `provider_params.previs_usage` and no `review.previs_qa` raises `ContractError("previs_qa", ...)`;
- a normal clip without previs provider params is unchanged;
- W19 fake-host E2E cannot accept the previs take until the report is built and pinned into the review.

- [x] **Step 2: Run tests and verify they fail**

Expected: current W19 still passes without QA, and the new missing-report test fails because acceptance is not enforced.

- [x] **Step 3: Implement enforcement**

In `quality._apply_review`, after the originating attempt is resolved and before selection replacement, detect previs clips from `clip.provider_params["previs_usage"]` or `["previs_bundle"]`; require `review.previs_qa`; load and validate the report against the exact clip/take/review/attempt.prepared.

- [x] **Step 4: Update W19 fake-host E2E**

After creating the previs take and before acceptance, build the report with all required checks true and `visual_verdict="PASS"`, pin it into `Review.previs_qa`, and assert the normal take remains report-free.

- [x] **Step 5: Run focused regression**

Run production tests, DES-94 QA tests, and W19. Expected: PASS.

- [x] **Step 6: Commit**

```bash
git add video-production-skills/production/quality.py video-production-skills/tests/test_previs_qa.py qa/test_des94_mixed_fake_host_e2e.py qa/test_des94_previs_generation_qa.py
git commit -m "feat(des-94): require previs QA evidence at acceptance"
```

### Task 4: Documentation, regression, and closeout

**Files:**
- Modify: `video-preproduction-skills/docs/design/94-scene-prompt-previs-production-integration.md`
- Modify: `docs/superpowers/plans/2026-12-25-des94-generation-qa.md`
- Create/update: `.superpowers/sdd/2026-12-25-des94-generation-qa/progress.md` (gitignored ledger)

- [x] **Step 1: Record the W20 contract**

Document report format ownership, builder usage, human-visual requirement, and the fact that automatic camera metrics remain auxiliary.

- [x] **Step 2: Run final validation**

Run production pytest, DES-94 focused QA tests, basedpyright production/postproduction, compileall, design-doc status check, and `git diff --check main...HEAD`.

- [x] **Step 3: Self-review and fix critical/important findings**

Focus on hash binding, accidental normal-path regression, stale evidence reuse, malformed report behavior, and whether REVIEW/FAIL semantics are consistent.

- [x] **Step 4: Commit docs/plan closure**

```bash
git add video-preproduction-skills/docs/design/94-scene-prompt-previs-production-integration.md docs/superpowers/plans/2026-12-25-des94-generation-qa.md
git commit -m "docs(des-94): close generation qa plan"
```
