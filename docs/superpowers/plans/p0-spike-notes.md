# P0 spike notes (2026-12-13)

Baseline (before changes): preproduction `-k "previs or bundle or pipeline"` 264 passed; `qa/test_w16_pipeline_fixes.py` 7 passed; production tests 256 passed 1 skipped. Pre-existing uncommitted diffs = 0.2.0 version bump (README, manifests, pyproject, CHANGELOG, post test-scope) — not part of this work.

| Spike | Result |
|---|---|
| A bindings accept plate video (role camera_motion) as design asset | **Yes, no patch**. role/modality only checked against Capability. Locked by `video-production-skills/tests/test_previs_clip_binding.py` |
| B video_edit mode + mode_reference_caps (video 1 + images N) | Passes prepare; `videos=0` raises `slot_cap`. No generation_mode↔mode check exists (add in P1) |
| C verified video_edit caps in model-facts | repo `model-facts/` has only `_schema.md` → no verified facts shipped; planner/bundle must treat caps as `unverified` by default |
| D PBG02 / non_packet deps | PBG02 is GEN-packet rule, keep. 4 non_packet_cuts assertions in qa/test_w16_pipeline_fixes.py |
| E (new) real cause of D2 | project_pre_to_pro skips previs cuts (no shots/requirements) AND GMF has no previs GEN → compile_state makes no Clip. Fix design = DES-60 §4.2 (PV-<cut> standalone GEN with synthesized sidecar/refplan) |
| gflow inventory (py) | pipeline.py 30, gflow_runner.py 5, resolve_flow_image_model.py 3 (image model, out of scope), provider_doc_sync.py 3, scripts/preflight.py 3, bundle.py 2, plate.py 1 |
