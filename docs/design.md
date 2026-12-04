# Video skills orchestration design

## Current approved intent (2026-11-28)
Use the current video-skills directory as the canonical source for every registered agent. A single automatically discoverable `video-skills` entry owns requested scope and resumes. It explicitly reads the existing preproduction, production and postproduction phase instructions; their runtime files and disabled flags remain unchanged. Replace obsolete connection instructions and shared cached availability claims, not department implementations. No installation, external generation, upload or publishing is authorized by this documentation sync.

## Approaches
- Register all departments automatically: rejected; exposes disabled/unreleased departments and conflicting finished-video routing.
- Reuse creative-production: rejected; user explicitly replaces it.
- Chosen: one public orchestrator, direct file reads of existing phase entry points and their relative resources. Preserve phase gates and authoritative ledgers. Register the orchestrator across existing agent skill roots.

## Request contract
- Preproduction only: production-director through requested design/prompt endpoint; no paid production.
- Production only: production-supervisor using validated preproduction inputs; missing inputs are blockers or receive only expressly authorized preparation, not an invented completed preproduction.
- Both: preproduction then production without routine phase approval prompts.
- Postproduction only/editing: read video-postproduction-skills/SKILL.md and validate actual Handoff plus IntakeRequest inputs; do not rerun upstream phases or invent missing approvals.
- Final video/nonstop: preproduction → production → current post entry, following references/postproduction-slot.md through actual intake, work, current QA and local delivery. Production handoff is not a final master. Missing inputs/tools/authority/QA retain the requested target with the exact blocker and restart point.
- Single artifacts and existing work: route to relevant department or resume actual ledger; do not restart a completed phase or create unwanted project scaffolding.
- Nonstop means continued execution within actual authority. Spend, transfer, rights, publishing and unavailable tools remain explicit gates. Already approved scope is reused, not repeatedly requested.

## Registration and legacy policy
Back up settings, workflow instructions and original symlink targets before mutation. Retire old planning/router registrations that resolve into contents-production-skills; retain provider/equipment skills needed by new packages and unrelated standalone image/web skills. Remove links only (never legacy source). Shared ~/.agents and existing Pi, Codex, Claude, Gemini and OpenCode skill roots receive one video-skills symlink. Remove stale Pi positive legacy entries and exclusions for newly installed entry; use existing discovery and check collision diagnostics. Update shared workflow pointer. Preserve original disabled flags in department sources; orchestrator reads explicit file entry points as delegated phase instructions, not automatically invoked commands.

## Completion evidence
Validate current routing references, local resource paths and byte identity across existing registration roots; compare protected phase package bytes before/after. No external generation or installation of runtime dependencies is authorized. Static routing checks and synthetic boundary tests do not demonstrate agent compliance, actual full-pipeline video production or human audiovisual QA.

## QA focus
Nonstop vs explicit endpoint/authority; production-only missing inputs; post-only actual intake; final-video current post route and truthful blockers; canonical registration identity; disabled department routing; relocated sibling paths and legacy equipment references.

## Historical design QA resolutions (2026-11-26)
These record the original migration when post was unconfigured. Current routing/status follows the current intent above and the linked phase/connection contracts; the historical placeholder is not an execution instruction.
The independent review is qa/design-review.md; its six P1 findings are accepted.
1. The orchestrator's assigned phase boundary overrides imported director P6 generation/P7 routing and legacy equipment callbacks. Director owns preproduction only; supervisor owns actual generation and take QA; no legacy P7 fallback. Safety requirements remain binding. Missing capability is a truthful blocker.
2. The handoff is an explicit agent-authored, verified production Project projection from actual board CSV/header, script, current ledger and mandatory dependency closure. references/phase-contract.md specifies source locators, unchanged IDs/pins, read-only validators, immutable origin and exported coverage. Never pass the artifact ledger directly as a Project. Unmapped requirements block G0. A synthetic actual-Ledger+CSV boundary test validates projection using the existing derive/export functions; it is not an automatic general CSV converter or creative QA.
3. Use separate mutable preproduction ledger.json and production-ledger.json from first initialization. If historical files already combine namespaces, block legacy writes; resume production read-only/status and request a preservation/migration seam before preproduction revision. Serial writes alone are not safe.
4. Keep equipment/history closure; retire old planners. Retain compatibility auditor scripts at the historical video-production-assets registration path as a resource-only directory with no SKILL.md. Canonical legacy root is ../../contents-production-skills from each relocated phase package (../contents-production-skills from this orchestrator root).
5. Equipment consumes the new coordinator's call sheet and returns without calling creative-production; retain model/schema/authority gates. Shared workflow pointer applies this overlay to video-related equipment requests as well.
6. Distinguish sources_ready, g5_blocked/handed_off and master_delivered. Post unconfigured can block G5 receipt; never fabricate receipt for the placeholder or downgrade final target to source delivery. An actual authorized external receiver may satisfy G5.

## Acceptance QA corrections
- Cross-cut canonical dialogue repeats cannot use Project's globally keyed speech IDs. For this case use the existing CoverageEnvelope branch with cut-scoped requirement keys, original dialogue IDs/ranges in locators and immutable provenance sidecar, all original cut/panel/beat/cue/asset obligations retained. The original Project duplicate failure was reproduced; a two-cut envelope/export boundary case exercises the supported route. This is an agent-authored mapping contract, not a general converter.
- Separate/hybrid prerequisite audio is an explicit pre-QA4 prerequisite owned by this orchestrator when `audio_path` falls back from `native` priority to `separate` or `hybrid`: sound-designer APR → authorized voice/SFX equipment (never BGM/OST or gemflow music generation) → real duration/playback → assistant-director retiming/index validation → VPR → QA4 → video-production supervisor. `MUS` (BGM/OST) cues remain `post_only` (`post_deferred_cues`) through production handoff and are executed solely in postproduction. No premature full batch initialization, silent fallback or post implementation.
- All operations/handoff locators include the video-production-skills prefix.
