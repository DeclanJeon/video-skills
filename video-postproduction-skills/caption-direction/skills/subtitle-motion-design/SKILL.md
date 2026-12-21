---
name: subtitle-motion-design
description: Use when assigning caption fade, slide, wipe, bounce, shake, karaoke color, underline or blur focus, or explanatory comparison, arrow, step, counter and progress graphics.
disable-model-invocation: true
---

# Subtitle motion design — reference module

**Input:** timed TextEvent, semantic purpose, explicit recipe or auto, actual source samples, backend, typed graphic/reveal data. **Output:** supported recipe/intensity and reasons, peak bounds, native editable composition or explicit UnsupportedCapability.

For new text motion, typed options, cue batches, readable windows, group bounds or 2.0 recovery, **read [motion2.1 semantics](../../references/caption-motion-v2.1.md) before choosing/executing**. Then use [v2 reference](../../references/caption-v2.md), [schema](../../schemas/direction-v2.schema.json), [capability/evidence catalog](../../catalogs/motion-recipes-v1.json), and the reusable bundles in `../../motions/*.json` ([3축 라이브러리](../../references/템플릿_모션_라이브러리.md)). Catalog evidence_refs resolve relative to `caption-direction/`.

| Purpose | Recipe / prerequisites |
|---|---|
| Read/attention/follow speech | hold / phrase_pop / word_reveal (cumulative reveals required). |
| Emphasize | color_emphasis / marker; exact palette roles. |
| Compare/connect | comparison_panel with data.kind=comparison and left/right; connector_arrow with kind=arrow and supplied start/end points. |
| Accumulate | step_card with kind=steps and ordered labels; earlier cards persist. |
| Quantify | count_up with kind=counter, numeric start/end, unit and optional decimals; progress_bar with kind=progress, start/end fractions0–1. |

The original five text recipes and eight new text recipes target ASS and EffectCraft; use the current per-backend evidence, not a historical count, to report verification. All five explanatory graphics require EffectCraft's native Text/Shape layers. Three-dimensional/behind-subject/morph/odometer references are not implemented recipe IDs. No static ASS substitution.

Auto chooses hold for high sampled motion; otherwise reveal when supplied or a small phrase entrance. Missing samples mean unknown motion, not measured calmness. Explicit supported recipes remain explicit. Keep complete phrase shaping fixed.

**Complete:** payload/interval/peak bounds parse, current accepted hash and exact native font pass execution, actual project save/reopen/render succeeds. Counter precision is supplied/inferred (≤6 decimals), per-frame Hold keys ≤9000 frames; final visible frame reaches endpoint. **Blocked:** absent numbers/labels/endpoints/timing, unsupported backend, changed inputs or fit conflict. A catalog's prior render_verified evidence is not this video's rendered/played/listened acceptance.
