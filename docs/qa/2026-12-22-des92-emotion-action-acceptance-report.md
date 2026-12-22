# DES-92 emotion-action weave — engine and EP02 metadata-pilot verification report (2026-12-22)

## Scope

This report verifies the repository-side DES-92 engine implementation (Tasks 1–7) and the EP02 metadata/rebuild-preparation pilot (Task 8). It does **not** validate replacement panels, a rebuilt animatic, final output media, or human QA3 `emotional_truth`; it does not authorize paid generation.

## Result

**Targeted DES-92 verification: PASS. Overall activation: NOT YET.** All DES-92-specific and directly affected tests pass after the EP02-pilot hardening commit `e038843`. A quiet-host quick-gate run reached **15/17**, with the remaining failures concentrated in pre-existing previs/V2V/orphan-script/plateforge areas rather than DES-92 code. DES-92 therefore remains `draft`, not `review` or `active`.

## Engine evidence

| Area | Command / evidence | Result |
|---|---|---|
| Combined affected preproduction tests | `cd video-preproduction-skills && python3 -m pytest -q tests/test_emotion_facs_map.py tests/test_direction_matrix.py tests/test_direction_compile_emotion_action.py tests/test_direction_compile_sonic.py tests/test_refplanner_emotion_anchor.py tests/test_refplanner.py tests/test_emotion_action_lint.py tests/test_sheet_evidence.py` | **91 passed** |
| Root/stage/gallery/direction affected tests | `python3 -m pytest -q tests/test_des92_stage_bridge_surface.py tests/test_gallery_face_gate.py qa/test_direction_compile.py qa/test_direction_pilot_e2e.py` | **44 passed** |
| Quiet-host quick gate | `python3 qa/run_gates.py --quick` (rerun after `02ce1f6`) | **15/17**; `prod-pytest`, basedpyright, package checks, prompt cards, md links, source registry, render evidence, catalog sync and gdk build passed |
| Remaining quick-gate failures | `pre-pytest`, `root-pytest` | `pre-pytest` retains the same four pre-existing previs/V2V plate failures. `root-pytest` had two pre-existing orphan-script/plateforge failures plus three DES-92 contract drift failures that were subsequently fixed and verified in the targeted bundle. |

## Interface and regression fixes found during verification

1. `emotion_action_lint.py` accepts explicit `--json` for orchestrator compatibility while retaining JSON output.
2. The linter treats EP02-style `dialogue=none(silent_action)` as silent and reads `join_relation` as a continuity column. Before this fix, real EP02 continuous-action microcuts were invisible to EAL01.
3. `emotion-facs-map.csv` no longer cites `SRC-EKMAN-FACS` as evidence because the source registry marks it bibliographic-only/not read. The rows use internal DES-61 plus read craft sources and retain confidence `I`; this is a design hypothesis layer, not empirical validation.
4. Commit `e038843` closes EP02-pilot gaps: `facs_subject_scope=nonhuman` suppresses human facial/makeup clauses and emotion-matrix camera fallback; neutral board camera data is used instead; recurring-character galleries require the four emotion states as warning/strict coverage; `EAL06` detects action windows without declared protagonist reaction evidence.
5. The legacy root direction-compile tests were updated because DES-92 intentionally adds `emotion.family/intensity/facs_rule` and FACS negative constraints. This was contract drift in tests, not a reason to remove the new engine metadata.
6. Commit `02ce1f6` fixes `EAL06` marker matching: ASCII markers (`CU`, `OTS`, ...) now match on token boundaries so `MCU`/`circuit`/`continuous` cannot satisfy the reaction requirement. Two regression fixtures cover the false positive and the exact-token pass.

## EP02 metadata pilot evidence

Project: `/home/declan/Documents/Media_Studio/10_시리즈/myeonggyeong-12seal/s1/ep02`

Baseline before metadata pilot:

- 60 `EAL02` errors (missing exact `emotion_id` on action/crisis rows)
- 6 `EAL01` warnings (continuous-action microcut chains in S02/S03/S04)

After metadata pilot:

- Backup preserved: `04_board/index.pre-des92-backup.csv` sha256 `c157cbf69cbb17b3c6e6bc431f9dafc766f5bb36f0d7c87367c0f223b92342f7`
- Final board sha256 `526bafffddd69f8cd491508ac05234db68ed6b9174f1dc77f6c1d0476f53a561`
- Scene locks sha256 `022f3963c0dbe0a3462d36c5c6b85c0d7bb2aa711a6ab4fc7f37811fa1b7a8dc`
- Direction packet sha256 `a974a75e01d822b5a36110b2b06a05cc1380068805b77105e34cddf9315478c1`
- Rebuild plan sha256 `de40e1d4c2b9821633576d49e20bfce76a7b040f8e627c1c7f210567c4b2d3c4`
- Exact `emotion_id`: 96/96 rows; `sound_rule`, `light_color_rule`, `makeup_rule`: 96/96 rows
- `facs_subject_scope`: human 29, mixed 19, nonhuman 48, blank/none 0
- Strict lint (`CP2_EMOTION_ACTION=on`): exit 0, errors 0, warnings 7 — six intentional `EAL01` microcut-consolidation warnings plus one intentional `EAL06` reaction-ratio warning at `S04-C12`
- Direction packet: exact emotion 96/96, physical-lock clauses on 27 relevant human/mixed rows, makeup clauses on 48 human/mixed rows, no human FACS/makeup on machine-only rows, neutral `board-camera` clauses on 48 nonhuman rows
- QA3 pilot probe: `qa/QA3-spec.json` sha256 `d580d44a9da9666e3b2b1995e110b0bcd2cc28bcb38b4f200edeecd568b37f44`, status `blocked`, `emotional_truth: FAIL`; probe artifact sha256 `5148bb3af27e74cbb1e4aa1646065b828a7470b001abecbc84e600934fbcf843` (fail panels `S02-C10-P1`, `S02-C13-P1`, `S03-C14-P1`, `S04-C22-P1`; `S03-C04-P1` pass)
- Rebuild timing validation sha256 `7c5d6f641c95b4c73f926efece1052e208717e57ea175510a8920b2a4321bbe9`: PASS, 0 errors, total runtime and all 20 dialogue IDs preserved

## Decision and remaining blockers

DES-92 is **not** promoted to `review` or `active` in this task. The engine may continue to guide EP02 rebuild preparation because targeted behavior passes and EP02 metadata now compiles deterministically, but the following completion gates remain open:

1. a clean quick-gate run (rerun after `02ce1f6` is still 15/17; the two failed gates are the pre-existing previs/V2V and orphan-script/plateforge failures);
2. actual emotion anchors generated/approved through the existing reference procedure (no paid/external generation without user approval);
3. EP02 microcut consolidation and panel replacement;
4. rebuilt animatic and human QA3 including `emotional_truth`;
5. refreshed GMF/credit estimate and explicit paid-generation approval.

Paid image/video/music generation remains stopped.
