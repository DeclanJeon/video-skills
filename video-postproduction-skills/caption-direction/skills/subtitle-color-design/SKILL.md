---
name: subtitle-color-design
description: Use when choosing caption palette roles, responding to changing background contrast, inheriting channel colors, or reviewing explicit color overrides.
disable-model-invocation: true
---

# Subtitle color design — reference module

**Input:** channel Palette, actual timed ROI samples and source-pixel text/graphic region; DesignRequest may provide explicit accent. **Output:** per-event palette/backing decision with reasons and whether ROI coverage was measured.

[v2 reference](../../references/caption-v2.md), [request schema](../../schemas/design-request-v2.schema.json), [profile](../../catalogs/neutral-shortform-v1.json), and measured style palettes in `../../profiles/*.json` ([실측 스타일 카탈로그](../../references/스타일_실측카탈로그.md)). Roles: base, accent, backing, outline, configurable contrast_min; neutral defaults are a profile, not universal white/yellow requirements.

| Case | Decision |
|---|---|
| Explicit accent vs channel accent | Exact request wins; retain the caller's color in the resulting plan. |
| Measured ROI covers the whole reserved region | Screen base/accent against every sample's linear mean luminance; include later bright frames. Edge density also affects backing. |
| Missing/partial ROI | Propose opaque backing; measured=false and contrast_unverified finding. Unknown is not accessible-by-proof. |
| Poor contrast / complex background | Backing preserves the palette's roles instead of guessing a scene emotion or random color. |
| Channel inheritance | Profile id/version and palette are plan-hashed; modifications require a new accepted hash. |

**Complete:** palette roles, override provenance, relevant samples and unverified cases are explicit. **Blocked/review:** missing source coverage, contradictory color constraints or unreadable actual preview. A mean-luminance threshold is a screening heuristic, not a per-pixel WCAG/accessibility certification. Verify stroke, backing, late scene changes and effect peaks in real frames. A pleasing proposed palette does not establish playback, listening, platform or rights acceptance.
