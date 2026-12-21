---
name: video-caption-analysis
description: Use when inspecting footage for caption placement, local background contrast or motion, semantic annotations, or uncertainty in speech alignment.
disable-model-invocation: true
---

# Video-caption analysis — reference module

**Input:** AnalysisRequest: video path, timed events, optional ROI, sample_count, annotations, avoid regions, alignment. **Output:** AnalysisReport with source hash, rational FPS, half-open frame intervals, actual samples and evidence.

[v2 commands](../../references/caption-v2.md), [request schema](../../schemas/analysis-request-v2.schema.json), [shared schema](../../schemas/direction-v2.schema.json), [profile](../../catalogs/neutral-shortform-v1.json).

From project root: `PYTHONPATH=caption-direction/assets python3 -m caption_design.cli analyze --request analysis-request.json --out analysis.json`. The legacy `orchestrator.py analyze` is a different heuristic path.

| Field | Meaning and limit |
|---|---|
| sources | Actual file path and SHA256; changed files invalidate dependent execution. |
| samples | Decoded sample frame, ROI, linear mean luminance, horizontal edge density, difference from the preceding sampled frame and source reference. Not exhaustive cuts or optical flow. |
| evidence | property, value, origin, reference; optional confidence/interval. Non-null observations require provenance. |
| faces/products/game_ui/emotion | Null when no supported detector or supplied annotation exists; not “none detected.” |
| avoid | Referenced bounds and intervals supplied by a person/detector; no invented semantic region. |
| alignment | unknown/candidate/reviewed; ASR input alone is candidate, not a listening pass. |

**Complete:** source/annotation bounds and intervals parse, bounded FFprobe/FFmpeg sampling succeeds, measured values and unknown semantic fields remain distinct. **Blocked:** missing media, invalid interval/ROI or decode/tool failure. A stream's existence says nothing about genre/emotion. Measured brightness is not visual comprehension. This module supplies evidence, not a render approval or complete video/listening acceptance.
