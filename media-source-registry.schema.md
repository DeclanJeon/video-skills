# media-source-registry.csv — schema

One row per source (site / library / lab / open project). **Not** per asset and **not** license proof: item-level rights go in the project rights ledger (`rights-ledger.schema.md`, validated by `scripts/rights_ledger.py`); ledger/manifest rows link back here with `source_id`. Check with `python3 scripts/check_source_registry.py`.

| column | values |
|---|---|
| source_id | `SRC-NNN`, unique |
| catalog_no_legacy | row number in `free_commercial_media_resources_50.csv`, or empty |
| name, url, terms_url | `http(s)` URLs; `terms_url` is the page actually read for verification |
| category | `;`-joined: BGM OST SFX AMB VOC VFX PLATE 3D TEXTURE FONT IMAGE VIDEO |
| origin_type | commercial_free public_domain_archive research_lab gov_institution open_source_project community_cc game_asset_pack |
| license_model | CC0 PD CC-BY CC-BY-SA CC-BY-NC CC-other GPL site_license per_item unknown |
| commercial_use | yes conditional no per_item n/a unverified |
| attribution | none required conditional per_item unverified |
| monetization_contentid_risk | low medium high unknown |
| redistribution_in_project | ok restricted unknown |
| access_method | manual api bulk_archive git |
| login_required | y n |
| genre_mood_tags | `;`-joined free tags (controlled list below) |
| strengths, watchouts, notes | free text |
| terms_checked_at | ISO date or empty |
| terms_status | verified partial closed unverified conflict (stale is derived, never stored) |

## Rules
- `partial`: terms page read and license_model/commercial_use stated, but attribution (or other field) still unverified.
- `closed`: source is offline/discontinued (watchouts must say CLOSED).
- `verified` needs `terms_checked_at`, `terms_url`, and no `unverified`/`unknown` in license_model, commercial_use, attribution. Anything not read stays `unverified`.
- `terms_checked_at` older than 180 days = derived `stale` (computed, never stored; storing `terms_status=stale` is an error, future dates and empty `name` are errors). Stale rows surface as warnings and are excluded from monetized selection.
- Selection: `python3 scripts/check_source_registry.py --category SFX --monetized [--json]` excludes NC / commercial `no|unverified|per_item` / non-verified / closed / stale and marks `attribution_required`.
- `per_item` / `conditional` mean the source page itself says rights vary: still clear each item.
- NC (`CC-BY-NC`, NC subsets) and closed/dead sources are flagged in `watchouts`/`notes`; never pick them for monetized output.
- Evidence snippets: `docs/research/media-source-registry-2026-12-01/terms-evidence.json`.

## Tag vocabulary (genre_mood_tags, suggested)
cinematic orchestral ambient electronic acoustic piano choral sacred emotional upbeat tension horror fantasy scifi space retro vintage nature birds animals urban foley impact ui speech narration instrument loops soundfont overlays particles compositing animation props pbr noise
