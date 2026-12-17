# rights-ledger — project rights ledger (round 15)

One row per asset actually used (audio / video / image / font / 3d / generated /
reference / identity / voice). This is the per-asset rights canon; the
site-level survey stays in `media-source-registry.csv` and a row links back
with `source_id` (FK) or records a free `origin` (own recording, client
supply, generated output). It supersedes the audio-only
`audio-source-manifest` for rights purposes (that manifest keeps cue/audition
detail and now also carries `source_id`).

Check: `python3 scripts/rights_ledger.py <ledger.csv|json>` — **warning mode
by default** (exit 0; legacy projects without a ledger are never
retro-forced). `--delivery-gate` right before delivery/publish exits 1 on
unverified / blocked / expired / NC-on-commercial-use / consent-missing rows.
`--strict` also fails on structural errors.

| column | values |
|---|---|
| asset_id | unique per project (cue/asset id) |
| asset_kind | audio video image font 3d generated reference identity voice other |
| source_id | `SRC-NNN` in media-source-registry.csv, or empty with `origin` set |
| origin | own_work / client / generated:<model> / free text provenance |
| intended_use | `;`-joined: personal monetized ad client_delivery internal |
| license | CC0 PD CC-BY CC-BY-SA CC-BY-NC CC-BY-NC-SA CC-other GPL site_license per_item own_work client_supplied generated_output unknown |
| license_evidence | pin/path/URL/hash of the terms actually read (raw text stays here; the vocabulary is for judgement) |
| attribution_text / attribution_placement | exact credit wording; description on_screen credits metadata none |
| consent_status / consent_evidence | n/a granted unverified denied; evidence is a pin/hash only — consent originals stay project-local, out of git |
| expiry / territory | ISO date or empty; territory free text (e.g. worldwide, KR) |
| status | cleared conditional unverified blocked — unverified terms are recorded honestly, never as cleared |
| notes | free text |

Rules enforced by the validator: NC license + monetized/ad/client use,
expired license, identity/voice without granted consent, and
unverified/blocked status surface as delivery-block candidates;
`cleared` with `license=unknown` is a structural error.
