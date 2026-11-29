# Tier M Hybrid (`hybrid_still_i2v`) Design

**Date:** 2026-11-30
**Status:** Design Specification (`active`)
**Scope:** `/home/declan/Documents/Projects/Products/04_Skills/Skills-and-Automation/video-skills`

---

## 1. Goal & Zero-Loss Principles

Add an opt-in **Tier M Hybrid (`hybrid_still_i2v`)** path to `video-skills` where high-impact cuts (opening hooks, climax action) use AI video generation (`i2v`) and narrative/bridging cuts use local panel-to-motion clips (`still_motion` via `build_hybrid_clips.py`).

### Zero-Loss Invariants
- Exact 20 skills in `video-preproduction-skills/` (`manifest.json` and `check_skills.py` `SK01`–`SK07` intact).
- Zero modifications to `video-production-skills/production/models.py`, `video-production-skills/schemas/*.schema.json`, `video-postproduction-skills/postproduction/*.py`, or `video-preproduction-skills/scripts/build_animatic.py`.
- Opt-in only: default `studio_full` projects without `production_tier` or `render_mode` behave identically to baseline.
- `audio_path` 3 principles (`native` priority → `separate`/`hybrid` fallback; `MUS` `post_only`) and P2/P5 Reference-First Gate remain binding.

---

## 2. File Map

- `video-preproduction-skills/docs/design/16-hybrid-still-i2v-contract.md` (`DES-16`)
- `video-preproduction-skills/scripts/index_lint.py` (`production_tier`, `render_mode`, `IX12`)
- `video-preproduction-skills/scripts/cp2/prompt_batch.py` (`still_motion` timeline partition support)
- `video-preproduction-skills/scripts/build_hybrid_clips.py`
- Surgical doc updates in `SKILL.md`, `references/phase-contract.md`, `production-director/SKILL.md`, `concept-benchmark/SKILL.md`, `concept-benchmark/assets/BRF-template.md`, `video-prompt-engineer/SKILL.md`.
- Tests: `video-preproduction-skills/tests/test_hybrid_tier.py`.
