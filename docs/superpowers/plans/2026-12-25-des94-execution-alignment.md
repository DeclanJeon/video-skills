# DES-94 W12-W16 execution alignment implementation plan

Date: 2026-12-25
Branch: `des94-scene-previs-integration`
Status: completed

## Goal

Close the execution-identity gap after the P1 routing slice: a compiled unit must keep the same `(prompt_card, host) -> target_model` binding through batch/freeze/production preparation, canvas planning, and host-call envelope creation. No provider submit, upload, credit spend, or external generation is in scope.

## Scope decision

This slice is intentionally offline and fail-closed.

- Normal-unit model identity is propagated per packet, but the strict binding table is first enforced for previs/edit units. The legacy writer remains the production writer until the broader normal-model naming migration is finished.
- Higgsfield support means an auditable submit envelope only. Live MCP/CLI submission remains blocked until media uploads are confirmed and the user explicitly approves credits.
- Newtake Switch is a decision task in this slice; no paid or write-capable Newtake call is made.

## Tasks

### Task 1 — W12 exact binding and prepare guards

- Add `references/model-bindings.yaml` as the explicit binding source.
- Validate schema: unique `(prompt_card, host)`, exact target model, transport, status, evidence.
- Emit binding evidence into previs production sidecars/provider params.
- In `production.bindings.prepare_request`, reject mismatches between:
  - `provider_params.target_model` and `Capability.model`
  - `provider_params.host` and `Capability.transport`
  - `provider_params.generation_mode` and `Capability.mode`
  - `provider_params.model_binding` and the actual packet identity
- Tests: mismatch fails closed; matching fixture prepares unchanged.

### Task 2 — W13 canvas per-unit mapping

- Preserve packet `target_model`, `host`, `prompt_card`, `previs_usage` on canvas video nodes.
- Use node-level model in transpilers instead of graph-level fallback where present.
- Map Newtake intent by `previs_usage`: `source_edit -> edit`, `motion_reference -> reference`; generic `video_edit` remains edit.
- Preserve plate-first reference ordering for previs edit calls.
- Fail closed when a packet declares a host incompatible with the requested canvas host.

### Task 3 — W14 production host-call envelope seam

- Add a pure production executor module converting `Prepared` to a host-specific unsubmitted call envelope.
- Never rewrite prompt bytes, reorder references, or infer a different model.
- Support fake/newtake/higgsfield envelopes sufficient for offline audit.
- Add an audit helper comparing a supplied envelope with the deterministic conversion of the same `Prepared` packet.
- Tests: prompt hash and reference order exactly match; tampering is rejected.

### Task 4 — W15 Higgsfield adapter decision and offline implementation

- Decision: implement Higgsfield as an MCP envelope profile because Genjutsu is exposed through `generate_video`; do not use the separate prepaid REST API silently.
- Require confirmed media/job IDs in production bindings; local project paths are not valid Higgsfield MCP media inputs.
- Legacy `previs_v2v` adapter, if registered, must truthfully block local-path execution until an upload-confirmation bridge exists.
- No live submit.

### Task 5 — W16 Newtake Switch decision

Record whether native Switch is required for Newtake motion transfer, based on the current tool contract. Implement only documentation/routing notes in this slice.

### Task 6 — final validation and records

- Focused DES-94, production bindings/canvas/executor, previs regression.
- `py_compile` and diff whitespace check.
- Commit each task separately.
- Second-brain session and reusable lesson notes.

## Acceptance mapping

- AT08: unit model survives provider params and canvas nodes.
- AT09: host executor envelope preserves prompt hash and reference order.
- AT10: fake-host E2E remains attempt→take→selection→handoff→post capable; no real provider submission is added here.

## Completion ledger

| Task | Commit | Result |
|---|---|---|
| W12 exact binding and prepare guards | `8df054f` | explicit `(prompt_card, host) -> target_model` table; packet/provider identity mismatches fail closed |
| W13 canvas per-unit mapping | `a526aa3` | unit model/host/prompt card and `previs_usage` survive canvas nodes; Newtake intent mapping is per unit; host mismatch fails closed |
| W14 executor seam | `c2d9e51` | deterministic unsubmitted `Prepared -> host envelope` conversion plus CLI inspection; prompt bytes and reference order are preserved |
| W15 Higgsfield Genjutsu boundary | `d294aa3` | confirmed media IDs only; local paths/URLs, unimplemented Higgsfield models, audio inputs, bad resolution, and model-card image-cap overflow fail closed |
| Executor audit hardening | `720bbd3` | ignored top-level envelope fields and unknown/wrongly typed host-profile keys fail closed |
| W16 Newtake Switch decision | `94071bf` | dedicated native Switch is required for Newtake `source_edit`; guided `motion_reference` remains generic `intent=reference` |

Final validation for this slice:

- `cd video-production-skills && python3 -m pytest -q`: **315 passed, 1 skipped**
- `python3 -m pytest tests/test_model_bindings.py qa/test_des94_previs_routing_freeze.py qa/test_des94_scene_emitter_freeze.py -q`: **18 passed**
- `cd video-production-skills && basedpyright production`: **0 errors, 0 warnings, 0 notes**
- `python3 -m py_compile production/executor.py production/canvas_graph.py production/cli.py`: PASS
- `python3 scripts/design_doc_status_check.py check`: `OK: 0 error(s)`
- `git diff --check main...HEAD`: PASS

No provider submission, upload, canvas write, credit spend, or external generation was performed. Newtake Switch contract evidence came from read-only tool schema inspection; no Newtake MCP operation was invoked.
