# DES-79 Acceptance Report — Cue-Sheet Unification, SoundCraft Multi-FPS & Doc Sync

- Date: 2026-12-20
- Design doc: [79-cuesheet-unification-soundcraft-multifps-and-doc-sync.md](../../video-preproduction-skills/docs/design/79-cuesheet-unification-soundcraft-multifps-and-doc-sync.md)

## Changes
1. **Cue-Sheet Unification:** Added optional W8-1 creative metadata (`reference_profile`, `sampled_reference`, `sync_point_s`, `perceptual_peak_s`, `duck_dialogue`, `under_dialogue`) and validators to [cue_sheet_models.py](../../video-postproduction-skills/postproduction/cue_sheet_models.py), regenerated [cue-sheet.schema.json](../../video-postproduction-skills/schemas/cue-sheet.schema.json), and unified [cue_sheet.py](../../scripts/cue_sheet.py) across `09_delivery/cue-sheet.json`, `08_post/cue-sheet.json`, `09_delivery/cue-sheet.draft.json`, and legacy `<project>/cue-sheet.json`.
2. **Wave 2 Stem Authority Binding (no self-approval):** Updated [project_pro_to_post.py](../../scripts/project_pro_to_post.py) to emit `09_delivery/edit-authority.stems-patch.json` (`status: draft_unapproved`) and warnings whenever auto-packed Wave 2 stems are not yet pinned in `edit-authority.json`, plus explicit promotion metadata on `cue-sheet.draft.json`.
3. **SoundCraft Multi-FPS, Bus Grouping & Stem Decode Cache:** Updated [sound_native.py](../../video-postproduction-skills/postproduction/backends/sound_native.py) (`SUPPORTED_FPS` 23.976/24/25/29.97/30/50/60, `format_frame_rate()`, `bus_groups()`), [soundcraft.py](../../video-postproduction-skills/postproduction/backends/soundcraft.py), and [sound_readback.py](../../video-postproduction-skills/postproduction/backends/sound_readback.py) (per-stem decode cache in `compare_waveform()`).
4. **Legacy Doc Reconciliation:** Updated [phase-contract.md](../../references/phase-contract.md) and [postproduction-supervisor/SKILL.md](../../video-postproduction-skills/postproduction-supervisor/SKILL.md) to match `DES-77`/`DES-78` (`ace-music` Priority 1 in Production Wave 2, `gemflow` legacy fallback, pure post mixing).

## Verification
- [test_des79_cuesheet_and_soundcraft.py](../../tests/test_des79_cuesheet_and_soundcraft.py) + `test_des78` + `test_des77` + `test_rights_ledger` + `test_orchestrator_connectivity`: **41 passed** (`7.90s`)
- `video-postproduction-skills` (`test_cue_sheet`, `test_soundcraft`, `test_audio`, `test_authority`): **34 passed** (`80.14s`), `check_package.py`: `ok: true, roles: 9, issues: []`
- `basedpyright-post`: **0 errors, 0 warnings, 0 notes** (`14.3s`)
- `check-skills`: **PASS**, `check-package-post`: **PASS**
- `check_md_links.py`: **0 broken link(s)**, `lint_code_registry.py`: **0 error(s)**
