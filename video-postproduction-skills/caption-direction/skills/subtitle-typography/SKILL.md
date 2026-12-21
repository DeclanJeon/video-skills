---
name: subtitle-typography
description: Use when selecting an exact caption font, preserving Korean phrase spacing, protecting semantic spans, wrapping lines, or checking animated text bounds.
disable-model-invocation: true
---

# Subtitle typography — reference module

**Input:** complete text, character-based protected/reveal spans, exact font request, source-pixel region, font size, line count and maximum scale. **Output:** FontRef and PhraseLayout; unfit meaning is LayoutConflict.

[v2 reference](../../references/caption-v2.md), [shared schema](../../schemas/direction-v2.schema.json), [neutral profile](../../catalogs/neutral-shortform-v1.json), and measured Shorts/Longform profiles in `../../profiles/*.json` ([실측 스타일 카탈로그](../../references/스타일_실측카탈로그.md)). Runtime interfaces: `resolve_font(FontRequest) → FontRef`; `layout_phrase(LayoutRequest) → PhraseLayout` in `../../assets/caption_design/typography.py`.

| Contract | Meaning |
|---|---|
| FontRequest | Concrete path, license_ref, optional expected family/style. Resolve actual identity and fontconfig charset; bind exact file SHA256. |
| LayoutRequest | text/font/region, font_px, max_lines, max_scale, protected spans. Units are source pixels. |
| PhraseLayout | Original logical text, planned lines, font/line metrics, static and peak animated bounds. Native spaces are shaped with Pillow RAQM and checked in the real backend. |
| protected | Character start/end; keep negation/qualifier/name together. An unfit protected span blocks rather than being fragmented. |
| reveals | Ordered disjoint ranges cover all non-space characters. word_reveal accumulates visibility; karaoke_highlight keeps the full phrase visible and replaces the active color batch. Both preserve earlier glyph positions; read [motion2.1 cue semantics](../../references/caption-motion-v2.1.md) for same-frame batches. |

Example source phrase: `전설이 아니라 새로운 방식`. Protect `전설이 아니라` as one semantic span and fit the entire phrase before revealing it. Color or animate ranges within that phrase, not separately positioned/scaled words or artificial wide spaces.

**Complete:** actual font identity/coverage, native-space measurements, line limits and peak bounds pass; real preview checks renderer shaping and clipping. **Blocked:** missing/changed font, unapproved fallback, unsupported glyph or unfit span. ASS literal braces/backslashes return UnsupportedCapability; use native output without rewriting user text. License metadata is not rights clearance. A measured plan alone is not renderer or playback verification.
