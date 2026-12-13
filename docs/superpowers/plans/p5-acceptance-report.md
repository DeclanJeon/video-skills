# DES-60 acceptance report (2026-12-13)

Goal: previs cuts are chosen automatically, reach the final timeline as ordinary clips, and no provider is hardcoded.

## Test evidence (run on this tree)

| Suite | Result |
|---|---|
| `video-preproduction-skills/tests` | 1399 passed |
| `qa/` | 502 passed |
| `video-production-skills/tests` | 259 passed, 1 skipped (run at P1; no production code changed afterwards) |
| `video-postproduction-skills/tests` | 618 passed (run at P2; only `tests/support.py` + new test changed afterwards: none) |

## Completion criteria (DES-60 §12)

| # | Criterion | Evidence |
|---|---|---|
| 1 | Unrequested request → planner judges and records, plate/bundle prepared | `qa/test_previs_e2e_vertical_slice.py::test_unrequested_previs_flows_from_plan_to_an_audited_prepared_request` (plan → apply → plate → real bundle lint → register → v2v via non-gflow host) |
| 2 | ready previs clip reaches handoff → post intake → ordering like any cut, dialogue kept | P1 `qa/test_previs_pv_gen.py` (coverage, PV GEN, Clip, `build_handoff` requires `PV-*`), P0/P1 `test_previs_p0_contract.py` (dialogue/coverage), P2 `video-postproduction-skills/tests/test_previs_intake.py` (sources/selections/handles/edit_order) |
| 3 | `gflow` only inside the adapter package; fake adapter end-to-end | `tests/test_previs_adapter_contract.py::test_only_the_host_package_mentions_gflow`, `::test_v2v_runs_end_to_end_through_a_non_gflow_adapter`, golden command test |
| 4 | Docs match code | DES-60 (active), DES-35 §1, DES-39 §8, phase-contract, prerequisites (Blender removed), SKILL.md (director, cinematographer), artifact index, CHANGELOG |

## Honest limits

- The slice proves planning → apply → plate → bundle → freeze → compile → GMF-guarded prepare → audited submit envelope. It does **not** run the production attempt/take/review/handoff chain *on the compiled PV clip end to end in one test*: that chain is verified in two halves (PV clip is mandatory in `build_handoff`; a PV-marked clip is admitted by post intake in `test_previs_intake.py`).
- No real provider call was made. P5-5 (one paid real cut through the gflow adapter) needs the user's AP-VID approval and is not done.
- model-facts has no verified `video_edit` caps in this repository; host endpoint defaults and `unverified` handling are used, and slot caps come from the host adapter.
- Planner weights/threshold are conservative initial values with no empirical basis yet.
- `previs_import.evaluate` checks the three evidences; feeding the result into `production reuse` remains an operator step.
