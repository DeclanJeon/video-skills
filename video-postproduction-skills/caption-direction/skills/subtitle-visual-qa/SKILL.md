---
name: subtitle-visual-qa
description: Use when checking caption plans, preview frames, animation peaks, native projects, acceptance hashes, or unfinished visual/audio/platform/rights verification.
disable-model-invocation: true
---

# Subtitle visual QA — reference module

**Input:** DirectionPlan, current accepted hash/source/font, actual compiled project, exercised preview frames and separate human attestations. **Output:** QAReport plus evidence paths and unresolved checks.

[v2 reference/commands](../../references/caption-v2.md), [shared schema](../../schemas/direction-v2.schema.json), [capability evidence](../../catalogs/motion-recipes-v1.json). From project root: `python3 caption-direction/assets/orchestrator.py check --plan direction.json`.

| State | Evidence required |
|---|---|
| structural | Text/event coverage, protected spans, half-open bounds, source tail, avoid regions, maximum animated extent and backend support. `check` performs this scope only. |
| rendered | Actual local preview files; compilation alone is NOT_RUN. Native graphics require save/reopen and real renders. |
| playback | Actual temporal review, including entrance, hold, peak and exit. A generated video is not a playback pass. |
| listening | Actual listening/sync review; ASR candidate timing or video-stream metadata is not a pass. |
| platform | Target platform crop/overlays and phone readability reviewed; profile coordinates alone do not establish it. |
| rights | Source/font/media rights verified separately; license_ref is only provenance. |

Each state is PASS/FAIL/NOT_RUN independently. `rendered=PASS` means successful exercised rendering, not full perceptual acceptance. Preserve every remaining NOT_RUN in the report.

Review actual frames for the longest phrase, negation, natural spaces, mixed script, bright transition, stroke/backing, UI collision and animation peak; all five graphics must show supplied labels/numbers/geometry. Compare cumulative reveal pixels to detect position changes. Check both bounds and content, not just nonempty files.

**Complete:** exercised checks have cited real evidence; every other check remains explicit. **Blocked:** structural errors, stale accepted plan hash, changed source/font or missing output. Regenerate/reapprove dependencies before compile/preview. Publication, package installation and paid generation are separate permissions, not QA repair steps.
