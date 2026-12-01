# Media source registry (BGM/OST/SFX/AMB/VOC/VFX) — design (draft for approval)

**Goal:** A CSV registry of free/open sources the sound-designer, vfx-supervisor and post sound-editor-mixer can search from, with enough license metadata to filter candidates *before* item-level clearance.

**Non-goals:** No crawler, no bulk download, no per-asset rows, no license-proof claims. Item-level rights stay in the project `audio-source-manifest`. Existing `free_commercial_media_resources_50.csv` is kept byte-for-byte (paths in SKILL/SND/recipe point at it); the registry is a new sibling file that supersedes it for filtering.

## Files
- `media-source-registry.csv` — one row per source (site/library/lab/open project).
- `media-source-registry.schema.md` — column definitions + controlled vocab.
- `scripts/check_source_registry.py` + test — schema, vocab, URL format, stale-date check.
- Pointer added from `sound-designer/references/stock-audio-sourcing.md` (one line) — only after registry passes checks.

## Columns
`source_id` (SRC-001…), `catalog_no_legacy` (link to old CSV row or empty), `name`, `url`, `terms_url`, `category` (BGM|OST|SFX|AMB|VOC|VFX|PLATE|3D|TEXTURE; `;`-joined), `origin_type` (commercial_free|public_domain_archive|research_lab|gov_institution|open_source_project|community_cc|game_asset_pack), `license_model` (CC0|PD|CC-BY|CC-BY-SA|CC-BY-NC|site_license|per_item|unknown), `commercial_use` (yes|conditional|no|per_item|unverified), `attribution` (none|required|per_item|unverified), `monetization_contentid_risk` (low|medium|high|unknown), `redistribution_in_project` (ok|restricted|unknown), `access_method` (manual|api|bulk_archive|git), `login_required` (y/n), `genre_mood_tags` (controlled vocab, `;`), `strengths`, `watchouts`, `terms_checked_at` (ISO date or empty), `terms_status` (verified|stale|unverified|conflict), `notes`.

## Rules
- `terms_status=verified` requires `terms_checked_at` and a `terms_url` actually opened this run; otherwise `unverified`. Default is `unverified`.
- `commercial_use` is never inferred from marketing text; unknown stays `unverified`.
- CC-BY-NC / non-commercial rows are kept but flagged, never recommended for monetized output.
- Stale = `terms_checked_at` older than 180 days.
- Tag vocabulary is fixed in the schema file so cue briefs map 1:1 to registry filters.

## Research plan (this task)
Expand 50 → target ~100–120 sources: add research labs/institutions (e.g. NASA, BBC archive, Library of Congress, Internet Archive, Europeana), open-source/PD projects (Freesound CC0 filter, OpenGameArt, Musopen, IMSLP, Kenney, Blender/Poly Haven), VOC/ambience banks and VFX plates. Open each `terms_url`, record only what the page states, mark the rest `unverified`. Dropped/dead links are recorded in notes, not deleted silently.

## Verification
Checker passes; row count/links table; sample of ≥10 rows hand-compared to live terms pages; legacy CSV hash unchanged.
