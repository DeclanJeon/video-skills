# Caption Direction — Postproduction Integration & Style Upgrade Design (Option A)

**Date:** 2026-11-28  
**Scope:** `video-skills/video-postproduction-skills/` (`caption-direction`, `caption-editor`, `postproduction` package contract) and `_sale/video-skills/` packaging.

## 1. Intent & QA Problems Solved

Previous integration copied `subtitle-direction-skill/03_스킬` into `video-postproduction-skills/caption-direction/` and bolted on standalone `profiles/*.json` + `scripts/build_ass.py` + `scripts/render_caption_pngs.py`. Full QA uncovered 7 concrete defects:

1. **Package contract failure:** `manifest.json` added `caption-direction` + `profiles` + `captions`, failing `scripts/check_package.py` and `tests/test_package.py` (`extra_forbidden` and fixed 8-role check).
2. **Role & redistribution violations:** `caption-direction/SKILL.md` had mismatched `name: shortform-subtitle-direction`, missing `disable-model-invocation: true`, raw font binary `assets/fonts/WantedSans-Black.ttf` inside a role folder, 3 broken `../../04_검증/...` links, wrong `../README.md` target, and stale `03_스킬/assets` paths across 6 sub-skills and references.
3. **Engine split:** `caption_design` v2.1 engine (`planner.py` hardcoded `1080×1920`), `scripts/` (`cues.json`), and `postproduction/captions.py` (`CaptionCue`) did not share profiles, validators, or data models.
4. **False libass diagnosis:** Documentation claimed local `ffmpeg` cannot render ASS. Verification proved `ffmpeg` has `libass` + `HarfBuzz` + `fontconfig` and renders `build_ass.py` output cleanly (22,763px at `t=1.0`; `t=0` was transparent due to `\fad(150,0)`).
5. **`build_ass.py` bugs:** `cps_with_vo` ignored (all VO Shorts hard-failed above 6.9 CPS), missing `&` on inline ASS color tags (`{\c&H00BBGGRR}` instead of `&H00BBGGRR&`), undocumented lack of Korean particle/ending emphasis check, single-emphasis cap, no `{}\` guard, hardcoded `Style: Short`.
6. **`render_caption_pngs.py` bugs:** Never called `validate()`, hardcoded `FADE=0.15`, hardcoded `"NanumSquare Neo"`, ignored outline color/shadow/backing, emitted incomplete `filters.txt` missing `-loop 1` and `[base0]`.
7. **Unverified & monolithic style presets:** Only 1 Shorts style was measured; Longform was unverified guesswork.

## 2. Chosen Approach (Option A: Unified Engine + Official 9th Role)

- **Role separation inside `video-postproduction-skills` (9 roles):**
  - `caption-editor`: owns approved literal text/speaker/kind, source→master timeline mapping (`SourceCaption → CaptionCue`), stale revision detection, and burned/clean/sidecar delivery boundaries.
  - `caption-direction`: official 9th postproduction role (`name: caption-direction`, `disable-model-invocation: true`), owning video visual analysis, measured style profile selection (Shorts 9:16 & Longform 16:9), typography/color/motion/graphics orchestration, quick ASS/PNG compilation, and caption visual QA.
- **Unified `caption_design` architecture:**
  - `ChannelProfile` gains `reference_width: int = 1080` and `reference_height: int = 1920` (backward-compatible defaults) so `planner.scaled_profile()` scales 9:16 and 16:9 profiles cleanly without aspect distortion. Runtime schemas (`schemas/*.schema.json`) and `catalogs/neutral-shortform-v1.json` are regenerated from runtime models to eliminate contract drift.
  - New `caption_design/profiles.py` defines `CaptionStyleProfile` (Pydantic frozen model), loads all presets from `caption-direction/profiles/*.json`, converts any preset to `ChannelProfile`, and provides the **single shared `validate_pages()`** used by both `scripts/build_ass.py` and `scripts/render_caption_pngs.py`.
  - New `caption_design/post_bridge.py` bridges approved `postproduction` `CaptionCue` records to `caption_design` `DesignRequest` / `cues.json` without modifying literal text or fabricating word timestamps.
- **Measured non-duplicate style library (11 presets from Flucto audit of 13 videos):**
  - **9:16 Shorts (6):** `shorts-ko-impact-vo`, `shorts-ko-silent-story`, `shorts-ko-drama-split`, `shorts-ko-variety-speaker`, `shorts-ko-horizon-review`, `shorts-ko-clean-bilingual` (plus alias `shorts-ko-1080x1920` → `shorts-ko-impact-vo`).
  - **16:9 Longform (5):** `longform-ko-explainer-bar`, `longform-ko-tech-scrim`, `longform-ko-cozy-vlog`, `longform-ko-news-ticker`, `longform-ko-rapid-impact` (plus alias `longform-ko-1920x1080` → `longform-ko-tech-scrim`).
- **Font redistribution hygiene:**
  - Remove `caption-direction/assets/fonts/WantedSans-Black.ttf` so `package_checks.py` passes `no raw template/font redistribution in role` cleanly.
  - Tests resolve an installed system font (`CAPTION_TEST_FONT` env var or `fc-match` for Wanted Sans Black / NanumSquare Neo Bold / Pretendard / Noto Sans CJK KR).

## 3. Non-Goals

- Do not delete or rewrite `/home/declan/Documents/Projects/Products/04_Skills/Skills-and-Automation/subtitle-direction-skill/` (kept untouched as standalone archive; `video-skills/video-postproduction-skills/caption-direction/` is self-contained canonical inside `video-skills`).
- Do not install external fonts, packages, or upload to Latpeed automatically.

## 4. Verification Gates

1. `video-postproduction-skills/scripts/check_package.py --json` returns `ok: true, roles: 9`.
2. `pytest tests/test_package.py tests/test_captions.py` passes 100%.
3. `caption-direction/assets/tests/` (including new profile, 16:9 scaling, `build_ass.py`, `render_caption_pngs.py`, `post_bridge`, and catalog schema tests) passes 100%, plus legacy `test_paginator.py` (10/10) and `test_orchestrator.py` (9/9).
4. Live `ffmpeg` render verification of both ASS primary path (Shorts VO + Longform bar/scrim) and PNG fallback path confirms non-zero pixels, valid accent colors, and target y-band bounds.
5. `_sale/video-skills/build.py` rebuilds the distributable zip and `check_package.py` passes inside the built copy with 0 personal path leaks.
