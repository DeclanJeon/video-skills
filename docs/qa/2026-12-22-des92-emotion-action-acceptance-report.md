# DES-92 emotion-action weave — engine verification report (2026-12-22)

## Scope

This report verifies the repository-side DES-92 engine implementation (Tasks 1–7) before the EP02 metadata pilot. It does **not** validate EP02 output media and does not authorize paid generation.

## Result

**Engine targeted verification: PASS with caveats.** DES-92-specific and directly affected tests pass. The full quick-gate run is not a clean pass because it contains both pre-existing project failures and host resource exhaustion caused by unrelated ffmpeg workloads on the machine. DES-92 remains `draft`, not `review` or `active`.

## Evidence

| Area | Command / evidence | Result |
|---|---|---|
| FACS map + matrix validation | `cd video-preproduction-skills && python3 -m pytest -q tests/test_emotion_facs_map.py tests/test_direction_matrix.py` | previously 31 passed; final affected bundle included below |
| Direction compile FACS/scene locks | `tests/test_direction_compile_emotion_action.py tests/test_direction_compile_sonic.py` | pass within final affected bundle |
| Emotion-aware refplanner | `tests/test_refplanner_emotion_anchor.py tests/test_refplanner.py` | pass within final affected bundle |
| Static emotion-action linter | `tests/test_emotion_action_lint.py` | 10 passed after EP02 schema compatibility fix |
| QA3 emotional truth | `tests/test_sheet_evidence.py` | pass within final affected bundle |
| Stage bridge surface | `python3 -m pytest -q tests/test_des92_stage_bridge_surface.py` | 2 passed |
| Combined affected preproduction tests | `python3 -m pytest -q tests/test_emotion_facs_map.py tests/test_direction_matrix.py tests/test_direction_compile_emotion_action.py tests/test_direction_compile_sonic.py tests/test_refplanner_emotion_anchor.py tests/test_refplanner.py tests/test_emotion_action_lint.py tests/test_sheet_evidence.py` | **86 passed in 5.42s** |
| DES-90/DES-92 root tests | `python3 -m pytest -q tests/test_des90_action_frame_pack.py tests/test_des92_stage_bridge_surface.py` | 9 passed, 1 skipped, 1 ffmpeg infra failure (`pthread_create failed: Resource temporarily unavailable`) during high host load |

## Interface fixes found during verification

1. `emotion_action_lint.py` now accepts explicit `--json` for orchestrator command compatibility while retaining JSON output.
2. The linter now treats EP02-style `dialogue=none(silent_action)` as silent and reads `join_relation` as a continuity column. Before this fix, real EP02 continuous-action microcuts were invisible to EAL01.
3. `emotion-facs-map.csv` no longer cites `SRC-EKMAN-FACS` as evidence because the source registry marks it bibliographic-only/not read. The rows use internal DES-61 plus read craft sources and retain confidence `I`; this is a design hypothesis layer, not a claim of empirical validation.

## Quick-gate evidence and classification

Command: `python3 qa/run_gates.py --quick` (worktree root).

Final run result: **0/17 gates passed**, but this is not interpretable as a DES-92 regression because the host was under unrelated heavy ffmpeg load. After `pre-pytest`, many gates failed to start with `BlockingIOError: [Errno 11] Resource temporarily unavailable`.

Observed details:

- `pre-pytest`: 4 failed, 1878 passed, 16 skipped, 23 subtests passed. The same four `previs/V2V plate` failures were present in the pre-DES-92 baseline run; they return `BLOCKED` rather than expected `ok`/`FAIL` because the environment lacks usable plate/render dependencies.
- `prod-pytest`: 46 failed, 237 passed, 1 skipped; failures are dominated by subprocess spawn `Resource temporarily unavailable`, not assertion failures in DES-92 code.
- `root-pytest`, basedpyright, package checks, md-link checks and most small gates could not start (`could not run python3/node/sh`) for the same host resource reason.
- A separate root targeted run showed `tests/test_des90_action_frame_pack.py::test_multipanel_animatic_build_exact_frames` failing only because ffmpeg itself could not create threads under the same host pressure.

Baseline pre-existing failures recorded before DES-92 final verification:

- `pre-pytest`: the same four previs/V2V plate tests.
- `root-pytest`: orphan root scripts (`decision_backends.py`, `decision_classify.py`, `suggest_with_decisions.py`) and absent `plateforge` binary for the DES-82 live BVH test.

## Decision

Because `qa/run_gates.py --quick` did not produce a clean pass, DES-92 is **not** promoted to `review` in this task. The engine may be piloted against EP02 metadata because all DES-92 targeted behavior passes and the remaining failures are pre-existing or host-infrastructure failures; however, final activation still requires a clean quick-gate run on a quiet host plus EP02 pilot validation.

## EP02 baseline before metadata pilot

Read-only lint of `/home/declan/Documents/Media_Studio/10_시리즈/myeonggyeong-12seal/s1/ep02` after the compatibility fix:

- 60 `EAL02` errors (missing exact `emotion_id` on action/crisis rows)
- 6 `EAL01` warnings (continuous-action microcut chains in S02/S03/S04)

This baseline is the pilot target, not a regression caused by the engine.
